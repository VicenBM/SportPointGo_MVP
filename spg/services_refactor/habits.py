from datetime import date, timedelta

from spg.db import db_session, ensure_schema, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.user import has_coach_client_link
from spg.services_refactor.validation import ValidationError, clean_text, parse_iso_date

HABIT_FIELDS = [
    ("hydration_ok", "Hidratación"),
    ("protein_ok", "Proteína"),
    ("steps_ok", "Pasos"),
    ("sleep_routine_ok", "Rutina de sueño"),
    ("mobility_ok", "Movilidad"),
]


def _normalize_habit_date(value=None):
    return parse_iso_date(value, field_label="La fecha del hábito", default=date.today())


def _normalize_notes(value):
    return clean_text(value, field_label="Las notas", multiline=True, max_length=600)


def _serialize_habit(row):
    if not row:
        return None
    item = dict(row)
    item["score"] = sum(int(bool(item.get(field))) for field, _ in HABIT_FIELDS)
    item["max_score"] = len(HABIT_FIELDS)
    item["completion_pct"] = round((item["score"] / item["max_score"]) * 100) if item["max_score"] else 0
    item["completed_labels"] = [label for field, label in HABIT_FIELDS if item.get(field)]
    item["missing_labels"] = [label for field, label in HABIT_FIELDS if not item.get(field)]
    item["needs_attention"] = item["score"] <= 2
    return item


def save_daily_habits(
    client_id,
    *,
    hydration_ok=False,
    protein_ok=False,
    steps_ok=False,
    sleep_routine_ok=False,
    mobility_ok=False,
    notes=None,
    habit_date=None,
    actor_user_id=None,
    coach_id=None,
):
    ensure_schema()
    if coach_id is not None and not has_coach_client_link(coach_id, client_id):
        return False, "No tienes acceso a este cliente."

    try:
        normalized_habit_date = _normalize_habit_date(habit_date)
        normalized_notes = _normalize_notes(notes)
    except ValidationError as exc:
        return False, str(exc)
    payload = {
        "hydration_ok": int(bool(hydration_ok)),
        "protein_ok": int(bool(protein_ok)),
        "steps_ok": int(bool(steps_ok)),
        "sleep_routine_ok": int(bool(sleep_routine_ok)),
        "mobility_ok": int(bool(mobility_ok)),
    }

    existing = fetch_one(
        "SELECT id FROM daily_habits WHERE client_id = ? AND habit_date = ?",
        (client_id, normalized_habit_date),
    )
    with db_session(write=True) as cursor:
        cursor.execute(
            """
            INSERT INTO daily_habits (
                client_id,
                habit_date,
                hydration_ok,
                protein_ok,
                steps_ok,
                sleep_routine_ok,
                mobility_ok,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(client_id, habit_date) DO UPDATE SET
                hydration_ok = excluded.hydration_ok,
                protein_ok = excluded.protein_ok,
                steps_ok = excluded.steps_ok,
                sleep_routine_ok = excluded.sleep_routine_ok,
                mobility_ok = excluded.mobility_ok,
                notes = excluded.notes,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                client_id,
                normalized_habit_date,
                payload["hydration_ok"],
                payload["protein_ok"],
                payload["steps_ok"],
                payload["sleep_routine_ok"],
                payload["mobility_ok"],
                normalized_notes,
            ),
        )

    detail = "Hábitos diarios actualizados" if existing else "Hábitos diarios registrados"
    log_audit_event(
        "save_daily_habits",
        actor_user_id=actor_user_id or client_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"{detail} para {normalized_habit_date}.",
    )
    return True, "Checklist diario guardado correctamente."


def get_daily_habits(client_id, habit_date=None, coach_id=None):
    ensure_schema()
    if coach_id is not None and not has_coach_client_link(coach_id, client_id):
        return None

    normalized_habit_date = _normalize_habit_date(habit_date)
    row = fetch_one(
        """
        SELECT *
        FROM daily_habits
        WHERE client_id = ? AND habit_date = ?
        LIMIT 1
        """,
        (client_id, normalized_habit_date),
    )
    return _serialize_habit(row)


def get_recent_habits(client_id, *, limit=7, coach_id=None):
    ensure_schema()
    if coach_id is not None and not has_coach_client_link(coach_id, client_id):
        return []

    rows = fetch_all(
        """
        SELECT *
        FROM daily_habits
        WHERE client_id = ?
        ORDER BY habit_date DESC, id DESC
        LIMIT ?
        """,
        (client_id, limit),
    )
    return [_serialize_habit(row) for row in rows]


def get_habit_summary(client_id, *, days=7, coach_id=None):
    ensure_schema()
    if coach_id is not None and not has_coach_client_link(coach_id, client_id):
        return {
            "logged_days": 0,
            "avg_score": 0,
            "best_score": 0,
            "latest_date": None,
            "low_days": 0,
        }

    period_start = (date.today() - timedelta(days=max(days - 1, 0))).isoformat()
    row = fetch_one(
        """
        SELECT
            COUNT(*) AS logged_days,
            ROUND(AVG(
                COALESCE(hydration_ok, 0) +
                COALESCE(protein_ok, 0) +
                COALESCE(steps_ok, 0) +
                COALESCE(sleep_routine_ok, 0) +
                COALESCE(mobility_ok, 0)
            ), 1) AS avg_score,
            MAX(
                COALESCE(hydration_ok, 0) +
                COALESCE(protein_ok, 0) +
                COALESCE(steps_ok, 0) +
                COALESCE(sleep_routine_ok, 0) +
                COALESCE(mobility_ok, 0)
            ) AS best_score,
            MAX(habit_date) AS latest_date,
            SUM(
                CASE
                    WHEN (
                        COALESCE(hydration_ok, 0) +
                        COALESCE(protein_ok, 0) +
                        COALESCE(steps_ok, 0) +
                        COALESCE(sleep_routine_ok, 0) +
                        COALESCE(mobility_ok, 0)
                    ) <= 2
                    THEN 1 ELSE 0
                END
            ) AS low_days
        FROM daily_habits
        WHERE client_id = ? AND habit_date >= ?
        """,
        (client_id, period_start),
    )
    row = dict(row)
    return {
        "logged_days": row.get("logged_days") or 0,
        "avg_score": row.get("avg_score") or 0,
        "best_score": row.get("best_score") or 0,
        "latest_date": row.get("latest_date"),
        "low_days": row.get("low_days") or 0,
        "days": days,
        "max_score": len(HABIT_FIELDS),
    }


def get_coach_habit_support_list(coach_id, *, limit=6, days=7):
    ensure_schema()
    period_start = (date.today() - timedelta(days=max(days - 1, 0))).isoformat()
    rows = fetch_all(
        """
        SELECT
            dh.*,
            u.full_name AS client_name,
            u.goal AS client_goal
        FROM daily_habits dh
        JOIN coach_clients cc ON cc.client_id = dh.client_id
        JOIN users u ON u.id = dh.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive' AND dh.habit_date >= ?
          AND (
            COALESCE(dh.hydration_ok, 0) +
            COALESCE(dh.protein_ok, 0) +
            COALESCE(dh.steps_ok, 0) +
            COALESCE(dh.sleep_routine_ok, 0) +
            COALESCE(dh.mobility_ok, 0)
          ) <= 2
        ORDER BY dh.habit_date DESC, dh.updated_at DESC, dh.id DESC
        LIMIT ?
        """,
        (coach_id, period_start, limit),
    )
    return [_serialize_habit(row) for row in rows]
