import bcrypt
import re
import secrets
from datetime import date, datetime, timedelta
import sqlite3
from spg.db import db_session, fetch_one
from spg.services_refactor.common import ServiceResult, hydrate_user_record
from spg.services_refactor.audit import log_audit_event
from spg.config import COACH_FREE_TRIAL_DAYS

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_full_name(full_name: str) -> str:
    return " ".join(full_name.strip().split())


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(normalize_email(email)))


def is_strong_password(password: str) -> bool:
    return len(password) >= 8

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def register_user(email, password, full_name, role, *, linked_coach_id=None):
    email = normalize_email(email)
    full_name = normalize_full_name(full_name)
    if not full_name:
        return ServiceResult.failure("El nombre completo es obligatorio.")
    if not is_valid_email(email):
        return ServiceResult.failure("El email no es válido.")
    if not is_strong_password(password):
        return ServiceResult.failure("La contraseña debe tener al menos 8 caracteres.")
    if role not in {"admin", "coach", "client"}:
        return ServiceResult.failure("El rol indicado no es válido.")
    linked_coach = None
    if linked_coach_id is not None:
        if role != "client":
            return ServiceResult.failure("Solo los clientes pueden quedar vinculados automáticamente a un entrenador.")
        linked_coach = fetch_one(
            "SELECT id, full_name FROM users WHERE id = ? AND role = 'coach'",
            (linked_coach_id,),
        )
        if not linked_coach:
            return ServiceResult.failure("No se ha encontrado el entrenador para completar el alta.")
    hashed = hash_password(password)
    trial_start = date.today().isoformat()
    trial_end = (date.today() + timedelta(days=COACH_FREE_TRIAL_DAYS)).isoformat()
    try:
        with db_session(write=True) as cursor:
            if role == "coach":
                cursor.execute(
                    """
                    INSERT INTO users (
                        email,
                        password_hash,
                        full_name,
                        role,
                        subscription_status,
                        billing_cycle,
                        trial_started_at,
                        trial_ends_at,
                        subscription_renews_at,
                        brand_accent_color
                    ) VALUES (?, ?, ?, ?, 'trialing', 'monthly', ?, ?, ?, '#c0e22a')
                    """,
                    (email, hashed, full_name, role, trial_start, trial_end, trial_end),
                )
            else:
                cursor.execute(
                    "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                    (email, hashed, full_name, role)
                )
            user_id = cursor.lastrowid
            if linked_coach:
                cursor.execute(
                    """
                    INSERT INTO coach_clients (coach_id, client_id, status)
                    VALUES (?, ?, 'active')
                    """,
                    (linked_coach["id"], user_id),
                )
        if linked_coach:
            log_audit_event(
                "client_self_register",
                actor_user_id=user_id,
                target_user_id=user_id,
                coach_id=linked_coach["id"],
                detail=f"Cliente registrado desde acceso de marca y vinculado a {linked_coach['full_name']}.",
            )
            return ServiceResult.success(
                f"Cuenta creada y vinculada correctamente a {linked_coach['full_name']}.",
                data=user_id,
            )
        if role == "coach":
            return ServiceResult.success(
                f"Cuenta creada correctamente. Se ha activado una prueba gratuita de {COACH_FREE_TRIAL_DAYS} días.",
                data=user_id,
            )
        return ServiceResult.success("Cuenta creada correctamente.", data=user_id)
    except sqlite3.DatabaseError as e:
        print(f"Registration error: {e}")
        return ServiceResult.failure("El email ya está registrado.")

def login_user(email, password):
    email = normalize_email(email)
    user = fetch_one("SELECT * FROM users WHERE email = ?", (email,))

    if user and verify_password(password, user['password_hash']):
        return hydrate_user_record(user)
    return None


def change_user_password(user_id, current_password, new_password):
    if not is_strong_password(new_password):
        return ServiceResult.failure("La nueva contraseña debe tener al menos 8 caracteres.")

    user = fetch_one("SELECT password_hash FROM users WHERE id = ?", (user_id,))
    if not user or not verify_password(current_password, user["password_hash"]):
        return ServiceResult.failure("La contraseña actual no es correcta.")

    with db_session(write=True) as cursor:
        cursor.execute("""
            UPDATE users
            SET password_hash = ?, password_reset_required = 0, password_changed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (hash_password(new_password), user_id))
        cursor.execute("DELETE FROM login_tokens WHERE user_id = ?", (user_id,))
    log_audit_event("change_password", actor_user_id=user_id, target_user_id=user_id, detail="Contraseña actualizada por el usuario.")
    return ServiceResult.success("Contraseña actualizada correctamente.")


def set_temporary_password(user_id, new_password, actor_user_id=None, coach_id=None):
    if not is_strong_password(new_password):
        return ServiceResult.failure("La contraseña temporal debe tener al menos 8 caracteres.")

    with db_session(write=True) as cursor:
        cursor.execute("""
            UPDATE users
            SET password_hash = ?, password_reset_required = 1, password_changed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (hash_password(new_password), user_id))
        if not cursor.rowcount:
            return ServiceResult.failure("No se ha encontrado el usuario.")
        cursor.execute("DELETE FROM login_tokens WHERE user_id = ?", (user_id,))
    log_audit_event(
        "set_temporary_password",
        actor_user_id=actor_user_id or user_id,
        target_user_id=user_id,
        coach_id=coach_id,
        detail="Se ha establecido una contraseña temporal.",
    )
    return ServiceResult.success("Contraseña temporal actualizada.")

def create_session_token(user_id, days=7):
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now() + timedelta(days=days)

    with db_session(write=True) as cursor:
        cursor.execute(
            "INSERT INTO login_tokens (user_id, token, expires_at) VALUES (?, ?, ?)",
            (user_id, token, expires_at.isoformat())
        )
    return token

def verify_session_token(token):
    result = fetch_one(
        "SELECT user_id FROM login_tokens WHERE token = ? AND expires_at > ?",
        (token, datetime.now().isoformat())
    )

    if result:
        return result['user_id']
    return None
