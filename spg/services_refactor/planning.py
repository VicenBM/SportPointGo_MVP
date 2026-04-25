import json
from datetime import date, timedelta
from spg.db import db_session, ensure_schema, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.common import ServiceResult
from spg.services_refactor.user import has_coach_client_link
from spg.services_refactor.validation import ValidationError, clean_text, parse_float, parse_int


def _normalize_plan_content(content):
    return clean_text(content, field_label="El contenido del plan", multiline=True, max_length=20000)


def _normalize_session_name(name):
    return clean_text(name, field_label="El nombre de la sesión", max_length=120)


def _normalize_session_notes(notes):
    return clean_text(notes, field_label="Las notas de la sesión", multiline=True, max_length=1000)


def _normalize_session_duration(duration_mins):
    return parse_int(
        duration_mins,
        field_label="La duración de la sesión",
        minimum=1,
        maximum=480,
        required=False,
    )


def _normalize_workout_log(log, *, default_set_number):
    exercise_id = parse_int(log.get("exercise_id"), field_label="El ejercicio", minimum=1)
    set_number = parse_int(log.get("set_number", default_set_number), field_label="La serie", minimum=1, maximum=100)
    reps = parse_int(log.get("reps"), field_label="Las repeticiones", minimum=1, maximum=1000)
    weight = parse_float(log.get("weight", 0), field_label="El peso", minimum=0, maximum=5000, decimals=2)
    rpe = parse_int(log.get("rpe"), field_label="El RPE", minimum=1, maximum=10, required=False)
    rest = parse_int(log.get("rest_seconds"), field_label="El descanso", minimum=0, maximum=3600, required=False)
    return {
        "exercise_id": exercise_id,
        "set_number": set_number,
        "reps": reps,
        "weight": weight,
        "rpe": rpe,
        "rest_seconds": rest,
    }


def _build_plan_preview(content, limit=180):
    preview_lines = []
    for line in (_normalize_plan_content(content) or "").splitlines():
        stripped = line.strip().lstrip("-").strip()
        if not stripped or stripped.startswith("#"):
            continue
        preview_lines.append(stripped)
        if len(" · ".join(preview_lines)) >= limit:
            break
    preview = " · ".join(preview_lines)
    if preview and len(preview) > limit:
        return preview[: limit - 3].rstrip() + "..."
    return preview or "Sin resumen disponible."


def _persist_plan(client_id, coach_id, plan_type, content, *, source_plan_id=None, audit_action="save_plan", audit_detail=None):
    ensure_schema()
    try:
        normalized_content = _normalize_plan_content(content)
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))
    if not normalized_content:
        return ServiceResult.failure("El contenido del plan no puede estar vacío.")

    with db_session(write=True) as cursor:
        cursor.execute(
            "UPDATE plans SET is_active = 0 WHERE client_id = ? AND type = ?",
            (client_id, plan_type)
        )
        cursor.execute(
            """
            INSERT INTO plans (client_id, coach_id, type, content, source_plan_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (client_id, coach_id, plan_type, normalized_content, source_plan_id)
        )
        plan_id = cursor.lastrowid
    log_audit_event(
        audit_action,
        actor_user_id=coach_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=audit_detail or f"Plan de tipo '{plan_type}' actualizado.",
    )
    return ServiceResult.success("Plan actualizado correctamente.", data=plan_id)


def save_plan(client_id, coach_id, plan_type, content):
    return _persist_plan(client_id, coach_id, plan_type, content)

def get_active_plan(client_id, plan_type):
    ensure_schema()
    plan = fetch_one(
        """
        SELECT *
        FROM plans
        WHERE client_id = ? AND type = ? AND is_active = 1
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (client_id, plan_type)
    )
    return dict(plan) if plan else None

def get_all_plans(client_id):
    """Retrieves all plans for a specific client."""
    ensure_schema()
    plans = fetch_all(
        "SELECT * FROM plans WHERE client_id = ? ORDER BY is_active DESC, created_at DESC, id DESC",
        (client_id,),
    )
    return [dict(p) for p in plans]


def get_plan_history(client_id, plan_type, limit=8):
    ensure_schema()
    rows = fetch_all(
        """
        SELECT *
        FROM plans
        WHERE client_id = ? AND type = ?
        ORDER BY is_active DESC, created_at DESC, id DESC
        LIMIT ?
        """,
        (client_id, plan_type, limit),
    )
    rows = [dict(row) for row in rows]

    for index, row in enumerate(rows, start=1):
        row["history_index"] = index
        row["content_preview"] = _build_plan_preview(row.get("content"))
        row["is_restored"] = bool(row.get("source_plan_id"))
    return rows


def restore_plan(plan_id, coach_id):
    ensure_schema()
    plan = fetch_one(
        "SELECT * FROM plans WHERE id = ? LIMIT 1",
        (plan_id,),
    )

    if not plan:
        return ServiceResult.failure("No se ha encontrado la versión solicitada.")

    plan = dict(plan)
    if not has_coach_client_link(coach_id, plan["client_id"]):
        return ServiceResult.failure("No tienes acceso a este cliente.")

    result = _persist_plan(
        plan["client_id"],
        coach_id,
        plan["type"],
        plan["content"],
        source_plan_id=plan["id"],
        audit_action="restore_plan",
        audit_detail=f"Plan de tipo '{plan['type']}' restaurado desde la versión {plan['id']}.",
    )
    if not result:
        return ServiceResult.failure(result.message)
    return ServiceResult.success("Versión restaurada y activada correctamente.", data=result.data)


def start_workout_session(client_id, plan_id=None, name="Sesión de Entrenamiento", duration_mins=None, notes=None):
    """Creates a new workout session."""
    ensure_schema()
    try:
        normalized_name = _normalize_session_name(name) or "Sesión de Entrenamiento"
        normalized_notes = _normalize_session_notes(notes)
        normalized_duration = _normalize_session_duration(duration_mins)
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))

    with db_session(write=True) as cursor:
        cursor.execute("""
            INSERT INTO workout_sessions (client_id, plan_id, name, duration_mins, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (client_id, plan_id, normalized_name, normalized_duration, normalized_notes))
        session_id = cursor.lastrowid
    log_audit_event(
        "start_workout_session",
        actor_user_id=client_id,
        target_user_id=client_id,
        detail=f"Entrenamiento iniciado: {normalized_name}.",
    )
    return ServiceResult.success("Entrenamiento iniciado correctamente.", data=session_id)

def log_exercise_performance(session_id, exercise_id, set_number, reps, weight, rpe=None, rest=None):
    """Logs a single set of an exercise in a session."""
    ensure_schema()
    try:
        normalized = _normalize_workout_log(
            {
                "exercise_id": exercise_id,
                "set_number": set_number,
                "reps": reps,
                "weight": weight,
                "rpe": rpe,
                "rest_seconds": rest,
            },
            default_set_number=set_number,
        )
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))
    with db_session(write=True) as cursor:
        cursor.execute("""
            INSERT INTO workout_logs (session_id, exercise_id, set_number, reps, weight, rpe, rest_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            normalized["exercise_id"],
            normalized["set_number"],
            normalized["reps"],
            normalized["weight"],
            normalized["rpe"],
            normalized["rest_seconds"],
        ))
    return ServiceResult.success("Serie registrada correctamente.")


def save_workout_session_bundle(client_id, logs, *, plan_id=None, name="Sesión de Entrenamiento", duration_mins=None, notes=None):
    ensure_schema()
    try:
        normalized_name = _normalize_session_name(name) or "Sesión de Entrenamiento"
        normalized_notes = _normalize_session_notes(notes)
        normalized_duration = _normalize_session_duration(duration_mins)
        normalized_logs = [
            _normalize_workout_log(log, default_set_number=index)
            for index, log in enumerate(logs or [], start=1)
        ]
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))

    if not normalized_logs:
        return ServiceResult.failure("Debes añadir al menos una serie antes de guardar la sesión.")

    with db_session(write=True) as cursor:
        cursor.execute(
            """
            INSERT INTO workout_sessions (client_id, plan_id, name, duration_mins, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (client_id, plan_id, normalized_name, normalized_duration, normalized_notes),
        )
        session_id = cursor.lastrowid
        cursor.executemany(
            """
            INSERT INTO workout_logs (session_id, exercise_id, set_number, reps, weight, rpe, rest_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    session_id,
                    item["exercise_id"],
                    item["set_number"],
                    item["reps"],
                    item["weight"],
                    item["rpe"],
                    item["rest_seconds"],
                )
                for item in normalized_logs
            ],
        )

    log_audit_event(
        "save_workout_session_bundle",
        actor_user_id=client_id,
        target_user_id=client_id,
        detail=f"Entrenamiento guardado: {normalized_name} con {len(normalized_logs)} series.",
    )
    return ServiceResult.success("Entrenamiento guardado correctamente.", data=session_id)

def get_workout_history(client_id, limit=10):
    """Retrieves recent workout sessions for a client."""
    ensure_schema()
    sessions = [
        dict(row)
        for row in fetch_all(
            """
            SELECT * FROM workout_sessions 
            WHERE client_id = ? 
            ORDER BY date DESC, id DESC
            LIMIT ?
            """,
            (client_id, limit),
        )
    ]

    if not sessions:
        return []

    session_ids = [session["id"] for session in sessions]
    placeholders = ", ".join("?" for _ in session_ids)
    logs_by_session = {session_id: [] for session_id in session_ids}

    for row in fetch_all(
        f"""
        SELECT l.*, e.name as exercise_name
        FROM workout_logs l
        JOIN exercises e ON l.exercise_id = e.id
        WHERE l.session_id IN ({placeholders})
        ORDER BY l.session_id ASC, l.set_number ASC, l.id ASC
        """,
        tuple(session_ids),
    ):
        log = dict(row)
        logs_by_session.setdefault(log["session_id"], []).append(log)

    for session in sessions:
        session["logs"] = logs_by_session.get(session["id"], [])
    return sessions


def get_workout_summary(client_id, days=7):
    ensure_schema()
    period_start = (date.today() - timedelta(days=max(days - 1, 0))).isoformat()
    row = fetch_one(
        """
        SELECT
            COUNT(DISTINCT s.id) AS session_count,
            COALESCE(SUM(COALESCE(log_counts.set_count, 0)), 0) AS set_count,
            MAX(s.date) AS last_session_at
        FROM workout_sessions s
        LEFT JOIN (
            SELECT session_id, COUNT(*) AS set_count
            FROM workout_logs
            GROUP BY session_id
        ) log_counts ON log_counts.session_id = s.id
        WHERE s.client_id = ? AND date(s.date) >= ?
        """,
        (client_id, period_start),
    )
    row = dict(row)
    return {
        "session_count": row.get("session_count") or 0,
        "set_count": row.get("set_count") or 0,
        "last_session_at": row.get("last_session_at"),
        "days": days,
    }
