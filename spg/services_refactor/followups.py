from datetime import date, timedelta

from spg.db import db_session, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.user import has_coach_client_link
from spg.services_refactor.validation import ValidationError, clean_text, parse_choice, parse_iso_date

FOLLOWUP_PRIORITY_LABELS = {
    "normal": "Normal",
    "high": "Alta",
    "critical": "Critica",
}

FOLLOWUP_STATUS_LABELS = {
    "open": "Abierto",
    "completed": "Completado",
}


def _normalize_text(value):
    return clean_text(value, field_label="El título", required=True, max_length=140)


def _normalize_multiline(value):
    return clean_text(value, field_label="La descripción", multiline=True, max_length=1200)


def _coerce_priority(priority):
    return parse_choice(priority, FOLLOWUP_PRIORITY_LABELS, field_label="La prioridad", default="normal")


def _coerce_status(status):
    return parse_choice(status, FOLLOWUP_STATUS_LABELS, field_label="El estado", default="open")


def _coerce_due_date(due_date):
    return parse_iso_date(due_date, field_label="La fecha objetivo", default=date.today())


def _priority_order_sql(column_name):
    return f"""
        CASE {column_name}
            WHEN 'critical' THEN 3
            WHEN 'high' THEN 2
            ELSE 1
        END
    """


def create_followup(coach_id, client_id, title, due_date, description=None, priority="normal"):
    if not has_coach_client_link(coach_id, client_id):
        return False, "No tienes acceso a este cliente."

    try:
        title = _normalize_text(title)
        normalized_due_date = _coerce_due_date(due_date)
        priority = _coerce_priority(priority)
        description = _normalize_multiline(description)
    except ValidationError as exc:
        return False, str(exc)

    with db_session(write=True) as cursor:
        cursor.execute(
            """
            INSERT INTO client_followups (coach_id, client_id, title, description, due_date, priority)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (coach_id, client_id, title, description, normalized_due_date, priority),
        )

    log_audit_event(
        "create_followup",
        actor_user_id=coach_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"Seguimiento creado: {title} ({normalized_due_date}).",
    )
    return True, "Seguimiento creado correctamente."


def update_followup(followup_id, coach_id, title, due_date, description=None, priority="normal"):
    try:
        title = _normalize_text(title)
        normalized_due_date = _coerce_due_date(due_date)
        priority = _coerce_priority(priority)
        description = _normalize_multiline(description)
    except ValidationError as exc:
        return False, str(exc)

    followup = fetch_one(
        "SELECT client_id FROM client_followups WHERE id = ? AND coach_id = ?",
        (followup_id, coach_id),
    )
    if not followup:
        return False, "No se ha encontrado el seguimiento."
    if not has_coach_client_link(coach_id, followup["client_id"]):
        return False, "No tienes acceso a este cliente."

    with db_session(write=True) as cursor:
        cursor.execute(
            """
            UPDATE client_followups
            SET title = ?, description = ?, due_date = ?, priority = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND coach_id = ?
            """,
            (title, description, normalized_due_date, priority, followup_id, coach_id),
        )
        changed = cursor.rowcount

    if not changed:
        return False, "No se ha encontrado el seguimiento."

    log_audit_event(
        "update_followup",
        actor_user_id=coach_id,
        target_user_id=followup["client_id"],
        coach_id=coach_id,
        detail=f"Seguimiento actualizado: {title} ({normalized_due_date}).",
    )
    return True, "Seguimiento actualizado correctamente."


def set_followup_status(followup_id, coach_id, status):
    try:
        normalized_status = _coerce_status(status)
    except ValidationError as exc:
        return False, str(exc)
    followup = fetch_one(
        "SELECT client_id, title FROM client_followups WHERE id = ? AND coach_id = ?",
        (followup_id, coach_id),
    )
    if not followup:
        return False, "No se ha encontrado el seguimiento."
    if not has_coach_client_link(coach_id, followup["client_id"]):
        return False, "No tienes acceso a este cliente."

    completed_at = "CURRENT_TIMESTAMP" if normalized_status == "completed" else "NULL"
    with db_session(write=True) as cursor:
        cursor.execute(
            f"""
            UPDATE client_followups
            SET status = ?, completed_at = {completed_at}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND coach_id = ?
            """,
            (normalized_status, followup_id, coach_id),
        )

    action = "complete_followup" if normalized_status == "completed" else "reopen_followup"
    detail_prefix = "Seguimiento completado" if normalized_status == "completed" else "Seguimiento reabierto"
    log_audit_event(
        action,
        actor_user_id=coach_id,
        target_user_id=followup["client_id"],
        coach_id=coach_id,
        detail=f"{detail_prefix}: {followup['title']}.",
    )
    return True, "Estado del seguimiento actualizado correctamente."


def get_client_followups(coach_id, client_id, include_completed=False, limit=50):
    if not has_coach_client_link(coach_id, client_id):
        return []

    sql = """
        SELECT *,
               CASE
                   WHEN status = 'open' AND due_date < date('now') THEN 1
                   ELSE 0
               END AS is_overdue
        FROM client_followups
        WHERE coach_id = ? AND client_id = ?
    """
    params = [coach_id, client_id]
    if not include_completed:
        sql += " AND status = 'open'"
    sql += f" ORDER BY is_overdue DESC, due_date ASC, {_priority_order_sql('priority')} DESC, id DESC LIMIT ?"
    params.append(limit)
    return [dict(row) for row in fetch_all(sql, params)]


def get_client_followup_summary(coach_id, client_id):
    if not has_coach_client_link(coach_id, client_id):
        return {
            "open_count": 0,
            "overdue_count": 0,
            "next_due_date": None,
        }

    row = fetch_one(
        """
        SELECT
            SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_count,
            SUM(CASE WHEN status = 'open' AND due_date < date('now') THEN 1 ELSE 0 END) AS overdue_count,
            MIN(CASE WHEN status = 'open' THEN due_date END) AS next_due_date
        FROM client_followups
        WHERE coach_id = ? AND client_id = ?
        """,
        (coach_id, client_id),
    )
    row = dict(row)
    return {
        "open_count": row.get("open_count") or 0,
        "overdue_count": row.get("overdue_count") or 0,
        "next_due_date": row.get("next_due_date"),
    }


def get_coach_followup_summary(coach_id):
    week_limit = (date.today() + timedelta(days=7)).isoformat()
    row = fetch_one(
        """
        SELECT
            SUM(CASE WHEN f.status = 'open' THEN 1 ELSE 0 END) AS open_count,
            SUM(CASE WHEN f.status = 'open' AND f.due_date < date('now') THEN 1 ELSE 0 END) AS overdue_count,
            SUM(CASE WHEN f.status = 'open' AND f.due_date BETWEEN date('now') AND ? THEN 1 ELSE 0 END) AS due_this_week
        FROM client_followups f
        JOIN coach_clients cc ON cc.coach_id = f.coach_id AND cc.client_id = f.client_id
        WHERE f.coach_id = ? AND cc.status != 'inactive'
        """,
        (week_limit, coach_id),
    )
    row = dict(row)
    return {
        "open_count": row.get("open_count") or 0,
        "overdue_count": row.get("overdue_count") or 0,
        "due_this_week": row.get("due_this_week") or 0,
    }


def get_upcoming_followups(coach_id, limit=8):
    rows = fetch_all(
        f"""
        SELECT
            f.*,
            u.full_name AS client_name,
            CASE
                WHEN f.status = 'open' AND f.due_date < date('now') THEN 1
                ELSE 0
            END AS is_overdue
        FROM client_followups f
        JOIN users u ON u.id = f.client_id
        JOIN coach_clients cc ON cc.coach_id = f.coach_id AND cc.client_id = f.client_id
        WHERE f.coach_id = ? AND f.status = 'open' AND cc.status != 'inactive'
        ORDER BY is_overdue DESC, f.due_date ASC, {_priority_order_sql('f.priority')} DESC, f.id DESC
        LIMIT ?
        """,
        (coach_id, limit),
    )
    return [dict(row) for row in rows]
