from datetime import date, timedelta

from spg.db import db_session, ensure_schema, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.user import has_coach_client_link
from spg.services_refactor.validation import ValidationError, clean_text, parse_choice, parse_float, parse_int

COACH_FOCUS_LABELS = {
    "maintain": "Mantener rumbo",
    "adjust_training": "Ajustar entreno",
    "adjust_nutrition": "Ajustar nutrición",
    "prioritize_recovery": "Priorizar recuperación",
}


def get_week_start(reference_date=None):
    if reference_date is None:
        target = date.today()
    elif isinstance(reference_date, date):
        target = reference_date
    else:
        target = date.fromisoformat(str(reference_date))
    return target - timedelta(days=target.weekday())


def _normalize_score(value, minimum=1, maximum=5):
    return parse_int(value, field_label="La puntuación", minimum=minimum, maximum=maximum)


def _normalize_sleep_hours(value):
    return parse_float(
        value,
        field_label="Las horas de sueño",
        minimum=0,
        maximum=24,
        required=False,
        decimals=1,
    )


def _normalize_notes(value):
    return clean_text(value, field_label="Las notas", multiline=True, max_length=800)


def _coerce_coach_focus(value):
    return value if value in COACH_FOCUS_LABELS else "maintain"


def _normalize_coach_focus(value):
    return parse_choice(value, COACH_FOCUS_LABELS, field_label="El enfoque del coach", default="maintain")


def _needs_attention(item):
    return (
        (item.get("energy_level") or 0) <= 2
        or (item.get("adherence_training") or 0) <= 2
        or (item.get("adherence_nutrition") or 0) <= 2
        or (item.get("stress_level") or 0) >= 4
    )


def _needs_review(item):
    reviewed_at = item.get("reviewed_at")
    updated_at = item.get("updated_at") or item.get("created_at")
    if not reviewed_at:
        return True
    if not updated_at:
        return False
    return str(updated_at) > str(reviewed_at)


def _serialize_checkin(row):
    if not row:
        return None
    item = dict(row)
    item["coach_focus"] = _coerce_coach_focus(item.get("coach_focus"))
    item["coach_focus_label"] = COACH_FOCUS_LABELS[item["coach_focus"]]
    item["needs_attention"] = _needs_attention(item)
    item["needs_review"] = _needs_review(item)
    item["has_feedback"] = bool((item.get("coach_comment") or "").strip())
    return item


def _coach_can_access(coach_id, client_id):
    return coach_id is None or has_coach_client_link(coach_id, client_id)


def save_weekly_checkin(
    client_id,
    energy_level,
    adherence_training,
    adherence_nutrition,
    stress_level,
    *,
    sleep_hours=None,
    notes=None,
    week_start=None,
    actor_user_id=None,
    coach_id=None,
):
    ensure_schema()
    if not _coach_can_access(coach_id, client_id):
        return False, "No tienes acceso a este cliente."

    try:
        normalized_week_start = get_week_start(week_start).isoformat()
        normalized_energy = _normalize_score(energy_level)
        normalized_training = _normalize_score(adherence_training)
        normalized_nutrition = _normalize_score(adherence_nutrition)
        normalized_stress = _normalize_score(stress_level)
        normalized_sleep = _normalize_sleep_hours(sleep_hours)
        normalized_notes = _normalize_notes(notes)
    except ValidationError as exc:
        return False, str(exc)

    existing = fetch_one(
        "SELECT id FROM weekly_checkins WHERE client_id = ? AND week_start = ?",
        (client_id, normalized_week_start),
    )
    with db_session(write=True) as cursor:
        cursor.execute(
            """
            INSERT INTO weekly_checkins (
                client_id,
                week_start,
                energy_level,
                adherence_training,
                adherence_nutrition,
                sleep_hours,
                stress_level,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(client_id, week_start) DO UPDATE SET
                energy_level = excluded.energy_level,
                adherence_training = excluded.adherence_training,
                adherence_nutrition = excluded.adherence_nutrition,
                sleep_hours = excluded.sleep_hours,
                stress_level = excluded.stress_level,
                notes = excluded.notes,
                reviewed_at = NULL,
                reviewed_by = NULL,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                client_id,
                normalized_week_start,
                normalized_energy,
                normalized_training,
                normalized_nutrition,
                normalized_sleep,
                normalized_stress,
                normalized_notes,
            ),
        )

    action = "update_weekly_checkin" if existing else "create_weekly_checkin"
    detail_prefix = "Check-in semanal actualizado" if existing else "Check-in semanal creado"
    log_audit_event(
        action,
        actor_user_id=actor_user_id or client_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"{detail_prefix} para la semana de {normalized_week_start}.",
    )
    return True, "Check-in semanal guardado correctamente."


def get_weekly_checkin(client_id, week_start=None, coach_id=None):
    ensure_schema()
    if not _coach_can_access(coach_id, client_id):
        return None

    normalized_week_start = get_week_start(week_start).isoformat()
    row = fetch_one(
        """
        SELECT *
        FROM weekly_checkins
        WHERE client_id = ? AND week_start = ?
        LIMIT 1
        """,
        (client_id, normalized_week_start),
    )
    return _serialize_checkin(row)


def get_current_week_checkin(client_id, coach_id=None):
    return get_weekly_checkin(client_id, coach_id=coach_id)


def get_recent_checkins(client_id, *, limit=6, coach_id=None):
    ensure_schema()
    if not _coach_can_access(coach_id, client_id):
        return []

    rows = fetch_all(
        """
        SELECT *
        FROM weekly_checkins
        WHERE client_id = ?
        ORDER BY week_start DESC, id DESC
        LIMIT ?
        """,
        (client_id, limit),
    )
    return [_serialize_checkin(row) for row in rows]


def get_checkin_summary(client_id, *, limit=4, coach_id=None):
    ensure_schema()
    if not _coach_can_access(coach_id, client_id):
        return {
            "count": 0,
            "avg_energy": 0,
            "avg_training": 0,
            "avg_nutrition": 0,
            "avg_stress": 0,
            "avg_sleep_hours": 0,
            "last_week_start": None,
            "pending_reviews": 0,
        }

    row = fetch_one(
        """
        SELECT
            COUNT(*) AS count,
            ROUND(AVG(energy_level), 1) AS avg_energy,
            ROUND(AVG(adherence_training), 1) AS avg_training,
            ROUND(AVG(adherence_nutrition), 1) AS avg_nutrition,
            ROUND(AVG(stress_level), 1) AS avg_stress,
            ROUND(AVG(sleep_hours), 1) AS avg_sleep_hours,
            MAX(week_start) AS last_week_start,
            SUM(
                CASE
                    WHEN reviewed_at IS NULL OR datetime(COALESCE(updated_at, created_at)) > datetime(reviewed_at)
                    THEN 1 ELSE 0
                END
            ) AS pending_reviews
        FROM (
            SELECT *
            FROM weekly_checkins
            WHERE client_id = ?
            ORDER BY week_start DESC, id DESC
            LIMIT ?
        )
        """,
        (client_id, limit),
    )
    row = dict(row)
    return {
        "count": row.get("count") or 0,
        "avg_energy": row.get("avg_energy") or 0,
        "avg_training": row.get("avg_training") or 0,
        "avg_nutrition": row.get("avg_nutrition") or 0,
        "avg_stress": row.get("avg_stress") or 0,
        "avg_sleep_hours": row.get("avg_sleep_hours") or 0,
        "last_week_start": row.get("last_week_start"),
        "pending_reviews": row.get("pending_reviews") or 0,
    }


def review_weekly_checkin(checkin_id, coach_id, coach_comment, coach_focus="maintain"):
    ensure_schema()
    try:
        normalized_comment = clean_text(
            coach_comment,
            field_label="El feedback del coach",
            required=True,
            multiline=True,
            max_length=1200,
        )
        normalized_focus = _normalize_coach_focus(coach_focus)
    except ValidationError as exc:
        return False, str(exc)
    if not normalized_comment:
        return False, "El feedback del coach no puede estar vacío."

    checkin = fetch_one(
        "SELECT * FROM weekly_checkins WHERE id = ? LIMIT 1",
        (checkin_id,),
    )
    if not checkin:
        return False, "No se ha encontrado el check-in."

    checkin = dict(checkin)
    if not has_coach_client_link(coach_id, checkin["client_id"]):
        return False, "No tienes acceso a este cliente."

    with db_session(write=True) as cursor:
        cursor.execute(
            """
            UPDATE weekly_checkins
            SET coach_comment = ?, coach_focus = ?, reviewed_at = CURRENT_TIMESTAMP, reviewed_by = ?
            WHERE id = ?
            """,
            (normalized_comment, normalized_focus, coach_id, checkin_id),
        )

    log_audit_event(
        "review_weekly_checkin",
        actor_user_id=coach_id,
        target_user_id=checkin["client_id"],
        coach_id=coach_id,
        detail=f"Check-in semanal revisado para la semana de {checkin['week_start']}.",
    )
    return True, "Feedback semanal guardado correctamente."


def get_pending_checkin_reviews(coach_id, *, limit=6):
    ensure_schema()
    rows = fetch_all(
        """
        SELECT
            wc.*,
            u.full_name AS client_name,
            u.goal AS client_goal
        FROM weekly_checkins wc
        JOIN coach_clients cc ON cc.client_id = wc.client_id
        JOIN users u ON u.id = wc.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
          AND (
            wc.reviewed_at IS NULL
            OR datetime(COALESCE(wc.updated_at, wc.created_at)) > datetime(wc.reviewed_at)
          )
        ORDER BY wc.week_start DESC, wc.updated_at DESC, wc.id DESC
        LIMIT ?
        """,
        (coach_id, limit),
    )
    return [_serialize_checkin(row) for row in rows]


def get_coach_checkin_review_summary(coach_id):
    ensure_schema()
    row = fetch_one(
        """
        SELECT
            COUNT(*) AS total_recent,
            SUM(
                CASE
                    WHEN wc.reviewed_at IS NULL
                    OR datetime(COALESCE(wc.updated_at, wc.created_at)) > datetime(wc.reviewed_at)
                    THEN 1 ELSE 0
                END
            ) AS pending_reviews,
            SUM(
                CASE
                    WHEN wc.energy_level <= 2
                    OR wc.adherence_training <= 2
                    OR wc.adherence_nutrition <= 2
                    OR wc.stress_level >= 4
                    THEN 1 ELSE 0
                END
            ) AS attention_needed,
            SUM(
                CASE
                    WHEN wc.reviewed_at IS NOT NULL AND date(wc.reviewed_at) >= date('now', '-7 day')
                    THEN 1 ELSE 0
                END
            ) AS reviewed_last_7d
        FROM weekly_checkins wc
        JOIN coach_clients cc ON cc.client_id = wc.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
          AND date(wc.week_start) >= date('now', '-35 day')
        """,
        (coach_id,),
    )
    row = dict(row)
    return {
        "total_recent": row.get("total_recent") or 0,
        "pending_reviews": row.get("pending_reviews") or 0,
        "attention_needed": row.get("attention_needed") or 0,
        "reviewed_last_7d": row.get("reviewed_last_7d") or 0,
    }
