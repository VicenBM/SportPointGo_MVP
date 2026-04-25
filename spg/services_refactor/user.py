import json
import sqlite3
from datetime import date
from spg.db import db_session, fetch_all, fetch_one
from spg.services_refactor.common import ServiceResult, hydrate_user_record
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.auth import (
    hash_password,
    is_strong_password,
    is_valid_email,
    normalize_email,
    normalize_full_name,
)
from spg.services_refactor.validation import ValidationError, clean_text, ensure_json_object, parse_choice, parse_float, parse_hex_color, parse_iso_date, parse_profile_image, parse_slug

BILLING_CYCLE_LABELS = {
    "monthly": "Mensual",
    "semiannual": "Semestral",
    "annual": "Anual",
}

SUBSCRIPTION_STATUS_LABELS = {
    "trialing": "Prueba gratis",
    "active": "Activa",
    "past_due": "Pendiente de pago",
    "canceled": "Cancelada",
}


def _normalize_optional_iso_date(value, *, field_label):
    if value is None or str(value).strip() == "":
        return None
    return parse_iso_date(value, field_label=field_label)

def update_user_profile(
    user_id,
    full_name=None,
    physical_data=None,
    goal=None,
    parq_data=None,
    profile_image=None,
    clear_profile_image=False,
    brand_name=None,
    brand_slug=None,
    brand_logo=None,
    clear_brand_logo=False,
    brand_tagline=None,
    brand_accent_color=None,
    subscription_status=None,
    billing_cycle=None,
    trial_ends_at=None,
    subscription_renews_at=None,
):
    updates = []
    params = []

    if full_name is not None:
        try:
            normalized_name = clean_text(full_name, field_label="El nombre completo", required=True, max_length=120)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("full_name = ?")
        params.append(normalized_name)
    if physical_data is not None:
        try:
            physical_data = ensure_json_object(physical_data, field_label="Los datos físicos")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("physical_data = ?")
        params.append(json.dumps(physical_data))
    if goal is not None:
        try:
            goal = clean_text(goal, field_label="El objetivo", max_length=240)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("goal = ?")
        params.append(goal)
    if brand_name is not None:
        try:
            brand_name = clean_text(brand_name, field_label="El nombre de marca", max_length=120)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("brand_name = ?")
        params.append(brand_name)
    if brand_tagline is not None:
        try:
            brand_tagline = clean_text(brand_tagline, field_label="El claim de marca", max_length=180)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("brand_tagline = ?")
        params.append(brand_tagline)
    if brand_slug is not None:
        try:
            brand_slug = parse_slug(brand_slug, field_label="El slug de marca", required=False, max_length=60)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("brand_slug = ?")
        params.append(brand_slug)
    if brand_accent_color is not None:
        try:
            brand_accent_color = parse_hex_color(brand_accent_color, field_label="El color de marca", required=False)
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("brand_accent_color = ?")
        params.append(brand_accent_color)
    if subscription_status is not None:
        try:
            subscription_status = parse_choice(
                subscription_status,
                set(SUBSCRIPTION_STATUS_LABELS),
                field_label="El estado de suscripción",
            )
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("subscription_status = ?")
        params.append(subscription_status)
    if billing_cycle is not None:
        try:
            billing_cycle = parse_choice(
                billing_cycle,
                set(BILLING_CYCLE_LABELS),
                field_label="El ciclo de cobro",
            )
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("billing_cycle = ?")
        params.append(billing_cycle)
    if trial_ends_at is not None:
        try:
            trial_ends_at = _normalize_optional_iso_date(trial_ends_at, field_label="La fecha fin de prueba")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("trial_ends_at = ?")
        params.append(trial_ends_at)
    if subscription_renews_at is not None:
        try:
            subscription_renews_at = _normalize_optional_iso_date(subscription_renews_at, field_label="La fecha de renovación")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("subscription_renews_at = ?")
        params.append(subscription_renews_at)
    if parq_data is not None:
        try:
            parq_data = ensure_json_object(parq_data, field_label="El PAR-Q")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("parq_data = ?")
        params.append(json.dumps(parq_data))
    if clear_profile_image:
        updates.append("profile_image = NULL")
    elif profile_image is not None:
        try:
            profile_image = parse_profile_image(profile_image, field_label="La imagen de perfil")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("profile_image = ?")
        params.append(profile_image)
    if clear_brand_logo:
        updates.append("brand_logo = NULL")
    elif brand_logo is not None:
        try:
            brand_logo = parse_profile_image(brand_logo, field_label="El logo de marca")
        except ValidationError as exc:
            return ServiceResult.failure(str(exc))
        updates.append("brand_logo = ?")
        params.append(brand_logo)
        
    if not updates:
        return ServiceResult.failure("No hay cambios para guardar.")

    if not fetch_one("SELECT 1 FROM users WHERE id = ?", (user_id,)):
        return ServiceResult.failure("No se ha encontrado el usuario.")

    params.append(user_id)
    try:
        with db_session(write=True) as cursor:
            cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
    except sqlite3.IntegrityError as exc:
        if "brand_slug" in str(exc).lower():
            return ServiceResult.failure("Ese slug de marca ya está en uso.")
        return ServiceResult.failure("No se han podido guardar los cambios.")
    return ServiceResult.success("Perfil actualizado correctamente.")

def get_user_data(user_id):
    user = fetch_one("SELECT * FROM users WHERE id = ?", (user_id,))
    return hydrate_user_record(user)


def get_user_by_email(email):
    user = fetch_one("SELECT * FROM users WHERE email = ?", (normalize_email(email),))
    return hydrate_user_record(user)


def get_coach_branding_by_slug(brand_slug):
    try:
        normalized_slug = parse_slug(brand_slug, field_label="El slug de marca", required=False, max_length=60)
    except ValidationError:
        return None
    if not normalized_slug:
        return None
    coach = fetch_one(
        """
        SELECT id, full_name, brand_name, brand_slug, brand_logo, brand_tagline, brand_accent_color
        FROM users
        WHERE role = 'coach' AND brand_slug = ?
        LIMIT 1
        """,
        (normalized_slug,),
    )
    if not coach:
        return None
    branding = dict(coach)
    branding["coach_id"] = branding["id"]
    branding["display_name"] = branding.get("brand_name") or branding.get("full_name") or "Sport Point Go"
    return branding


def build_coach_subscription_snapshot(user):
    if not user or user.get("role") not in {"coach", "admin"}:
        return None

    status = user.get("subscription_status") or "active"
    billing_cycle = user.get("billing_cycle") or "monthly"
    trial_ends_at = user.get("trial_ends_at")
    renews_at = user.get("subscription_renews_at")

    days_left = None
    if trial_ends_at:
        try:
            days_left = (date.fromisoformat(str(trial_ends_at)) - date.today()).days
        except ValueError:
            days_left = None
    if status != "trialing":
        days_left = None

    summary = {
        "status": status,
        "status_label": SUBSCRIPTION_STATUS_LABELS.get(status, status),
        "billing_cycle": billing_cycle,
        "billing_cycle_label": BILLING_CYCLE_LABELS.get(billing_cycle, billing_cycle),
        "trial_ends_at": trial_ends_at,
        "subscription_renews_at": renews_at,
        "days_left": days_left,
        "headline": "",
    }

    if status == "trialing":
        if days_left is None:
            summary["headline"] = "Prueba activa."
        elif days_left < 0:
            summary["headline"] = "La prueba gratuita ha expirado. Conviene mover esta cuenta a un ciclo de pago."
        elif days_left == 0:
            summary["headline"] = "La prueba gratuita termina hoy."
        else:
            summary["headline"] = f"Quedan {days_left} días de prueba gratuita."
    elif status == "active":
        if renews_at:
            summary["headline"] = f"Suscripción operativa. Próxima renovación prevista: {renews_at}."
        else:
            summary["headline"] = "Suscripción operativa."
    elif status == "past_due":
        summary["headline"] = "Suscripción pendiente de pago. Conviene resolverlo para evitar fricción con el coach."
    else:
        summary["headline"] = "Cuenta sin ciclo activo. Puedes reactivarla cuando quieras."
    return summary

def get_coach_clients(coach_id, include_inactive=False):
    sql = """
        SELECT
            u.*,
            cc.status,
            cc.linked_at,
            COALESCE(f.open_followups, 0) AS open_followups,
            COALESCE(f.overdue_followups, 0) AS overdue_followups,
            COALESCE(msg.unread_messages, 0) AS unread_messages
        FROM users u
        JOIN coach_clients cc ON u.id = cc.client_id
        LEFT JOIN (
            SELECT
                client_id,
                coach_id,
                SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_followups,
                SUM(CASE WHEN status = 'open' AND due_date < date('now') THEN 1 ELSE 0 END) AS overdue_followups
            FROM client_followups
            GROUP BY client_id, coach_id
        ) f ON f.client_id = u.id AND f.coach_id = cc.coach_id
        LEFT JOIN (
            SELECT
                receiver_id AS coach_id,
                sender_id AS client_id,
                COUNT(*) AS unread_messages
            FROM messages
            WHERE is_read = 0
            GROUP BY receiver_id, sender_id
        ) msg ON msg.coach_id = cc.coach_id AND msg.client_id = u.id
        WHERE cc.coach_id = ?
    """
    if not include_inactive:
        sql += " AND cc.status != 'inactive'"
    sql += " ORDER BY cc.status ASC, u.full_name ASC"
    clients = fetch_all(sql, (coach_id,))
    return [dict(c) for c in clients]


def get_client_coaches(client_id):
    coaches = fetch_all("""
        SELECT
            u.*,
            cc.status,
            cc.linked_at,
            COALESCE(msg.unread_messages, 0) AS unread_messages
        FROM users u
        JOIN coach_clients cc ON u.id = cc.coach_id
        LEFT JOIN (
            SELECT
                receiver_id AS client_id,
                sender_id AS coach_id,
                COUNT(*) AS unread_messages
            FROM messages
            WHERE is_read = 0
            GROUP BY receiver_id, sender_id
        ) msg ON msg.client_id = cc.client_id AND msg.coach_id = u.id
        WHERE cc.client_id = ? AND cc.status != 'inactive'
        ORDER BY u.full_name ASC
    """, (client_id,))
    return [dict(c) for c in coaches]


def has_coach_client_link(coach_id, client_id, include_inactive=False):
    sql = """
        SELECT 1
        FROM coach_clients
        WHERE coach_id = ? AND client_id = ?
    """
    params = [coach_id, client_id]
    if not include_inactive:
        sql += " AND status != 'inactive'"
    sql += " LIMIT 1"
    link = fetch_one(sql, params)
    return bool(link)


def link_client_to_coach(coach_id, client_email):
    if not is_valid_email(client_email):
        return ServiceResult.failure("El email del cliente no es válido.")
    client = get_user_by_email(client_email)
    if not client:
        return ServiceResult.failure("No existe ningún usuario con ese email.")
    if client["role"] != "client":
        return ServiceResult.failure("Ese email pertenece a un usuario que no es cliente.")

    existing = fetch_one(
        "SELECT status FROM coach_clients WHERE coach_id = ? AND client_id = ?",
        (coach_id, client["id"])
    )

    if existing:
        current_status = existing["status"]
        if current_status == "active":
            return ServiceResult.failure("Ese cliente ya está vinculado a este entrenador.")
        with db_session(write=True) as cursor:
            cursor.execute("""
                UPDATE coach_clients
                SET status = 'active', linked_at = CURRENT_TIMESTAMP
                WHERE coach_id = ? AND client_id = ?
            """, (coach_id, client["id"]))
    else:
        with db_session(write=True) as cursor:
            cursor.execute("""
                INSERT INTO coach_clients (coach_id, client_id, status)
                VALUES (?, ?, 'active')
            """, (coach_id, client["id"]))
    log_audit_event(
        "link_client",
        actor_user_id=coach_id,
        target_user_id=client["id"],
        coach_id=coach_id,
        detail=f"Cliente vinculado: {client['full_name']}.",
    )
    return ServiceResult.success(f"Cliente vinculado correctamente: {client['full_name']}.")


def create_client_for_coach(coach_id, full_name, email, password, goal=None):
    normalized_email = normalize_email(email)
    normalized_name = normalize_full_name(full_name)
    if not normalized_name:
        return ServiceResult.failure("El nombre del cliente es obligatorio.")
    if not is_valid_email(normalized_email):
        return ServiceResult.failure("El email del cliente no es válido.")
    if not is_strong_password(password):
        return ServiceResult.failure("La contraseña temporal debe tener al menos 8 caracteres.")
    if get_user_by_email(normalized_email):
        return ServiceResult.failure("Ya existe una cuenta con ese email.")

    try:
        with db_session(write=True) as cursor:
            cursor.execute("""
                INSERT INTO users (email, password_hash, full_name, role, goal, password_reset_required, password_changed_at)
                VALUES (?, ?, ?, 'client', ?, 1, CURRENT_TIMESTAMP)
            """, (normalized_email, hash_password(password), normalized_name, goal))
            client_id = cursor.lastrowid
            cursor.execute("""
                INSERT INTO coach_clients (coach_id, client_id, status)
                VALUES (?, ?, 'active')
            """, (coach_id, client_id))
        log_audit_event(
            "create_client",
            actor_user_id=coach_id,
            target_user_id=client_id,
            coach_id=coach_id,
            detail=f"Cliente creado y vinculado: {normalized_name}.",
        )
        return ServiceResult.success(
            "Cliente creado y vinculado correctamente. La contraseña queda marcada como temporal.",
            data=client_id,
        )
    except sqlite3.DatabaseError as exc:
        print(f"Create client error: {exc}")
        return ServiceResult.failure("No se ha podido crear el cliente.")

def get_measurements(client_id):
    rows = fetch_all("""
        SELECT * FROM measurements 
        WHERE client_id = ? 
        ORDER BY date ASC
    """, (client_id,))
    return [dict(r) for r in rows]


def set_client_link_status(coach_id, client_id, status):
    try:
        status = parse_choice(status, {"active", "inactive"}, field_label="El estado")
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))

    with db_session(write=True) as cursor:
        cursor.execute("""
            UPDATE coach_clients
            SET status = ?
            WHERE coach_id = ? AND client_id = ?
        """, (status, coach_id, client_id))
        changed = cursor.rowcount

    if not changed:
        return ServiceResult.failure("No se ha encontrado la relación entrenador-cliente.")

    action = "reactivate_client" if status == "active" else "archive_client"
    detail = "Cliente reactivado." if status == "active" else "Cliente archivado."
    log_audit_event(action, actor_user_id=coach_id, target_user_id=client_id, coach_id=coach_id, detail=detail)
    return ServiceResult.success("Estado del cliente actualizado correctamente.")

def get_coach_activity(coach_id, limit=10):
    """Retrieves recent activities across all clients for a coach."""
    # Combined activity from measurements, workouts, and nutrition
    # This is a bit simplified for now
    activities = fetch_all("""
        SELECT 'measurement' as type, u.full_name as client_name, m.date as activity_date, 'Nueva medición de peso' as detail
        FROM measurements m
        JOIN users u ON m.client_id = u.id
        JOIN coach_clients cc ON u.id = cc.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
        UNION ALL
        SELECT 'workout' as type, u.full_name as client_name, s.date as activity_date, 'Entrenamiento: ' || s.name as detail
        FROM workout_sessions s
        JOIN users u ON s.client_id = u.id
        JOIN coach_clients cc ON u.id = cc.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
        UNION ALL
        SELECT
            'nutrition' as type,
            u.full_name as client_name,
            n.date as activity_date,
            'Check-in nutricional'
            || CASE WHEN n.day_context IS NOT NULL AND n.day_context != '' THEN ' · ' || n.day_context ELSE '' END
            || CASE WHEN n.adherence_score IS NOT NULL THEN ' · adherencia ' || n.adherence_score || '/5' ELSE '' END
            || CASE WHEN n.water_liters IS NOT NULL THEN ' · ' || n.water_liters || ' L agua' ELSE '' END
            as detail
        FROM nutrition_logs n
        JOIN users u ON n.client_id = u.id
        JOIN coach_clients cc ON u.id = cc.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
        ORDER BY activity_date DESC
        LIMIT ?
    """, (coach_id, coach_id, coach_id, limit))
    return [dict(a) for a in activities]


def get_coach_dashboard_stats(coach_id):
    """Aggregate headline counts for the coach overview."""
    counts = fetch_one("""
        SELECT
            SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_clients,
            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending_clients
        FROM coach_clients
        WHERE coach_id = ?
    """, (coach_id,))
    counts = dict(counts)

    unread = fetch_one("""
        SELECT COUNT(*) AS unread_messages
        FROM messages m
        JOIN coach_clients cc ON cc.client_id = m.sender_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive' AND m.receiver_id = ? AND m.is_read = 0
    """, (coach_id, coach_id))
    unread = dict(unread)

    return {
        "active_clients": counts.get("active_clients") or 0,
        "pending_clients": counts.get("pending_clients") or 0,
        "unread_messages": unread.get("unread_messages") or 0,
    }


def add_measurement(client_id, weight, waist=None, hip=None, fat_pct=None, actor_user_id=None, coach_id=None):
    try:
        weight = parse_float(weight, field_label="El peso", minimum=20, maximum=400, decimals=1)
        waist = parse_float(waist, field_label="La cintura", minimum=20, maximum=300, required=False, decimals=1)
        hip = parse_float(hip, field_label="La cadera", minimum=20, maximum=300, required=False, decimals=1)
        fat_pct = parse_float(fat_pct, field_label="El porcentaje de grasa", minimum=0, maximum=100, required=False, decimals=1)
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))
    with db_session(write=True) as cursor:
        cursor.execute(
            "INSERT INTO measurements (client_id, weight, waist, hip, fat_pct) VALUES (?, ?, ?, ?, ?)",
            (client_id, weight, waist, hip, fat_pct)
        )
    log_audit_event(
        "add_measurement",
        actor_user_id=actor_user_id or client_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"Medición registrada: {weight} kg.",
    )
    return ServiceResult.success("Medición registrada correctamente.")
