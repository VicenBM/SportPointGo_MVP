import sqlite3
from datetime import date, timedelta

from spg.db import db_session, ensure_schema, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.validation import ValidationError, clean_text, parse_float, parse_int, parse_iso_date

NUTRITION_DAY_TEMPLATES = [
    {
        "id": "custom",
        "label": "Personalizada",
        "description": "Usa tus propios datos sin aplicar ningún preset.",
        "accent": "#6fe3ff",
        "defaults": {},
    },
    {
        "id": "steady_day",
        "label": "Día estable",
        "description": "Rutina normal, sin incidencias especiales ni comidas fuera del plan.",
        "accent": "#c0e22a",
        "defaults": {
            "day_context": "Casa",
            "adherence_score": 4,
            "water_liters": 2.0,
            "hunger_level": 3,
            "meals_out": 0,
            "protein_target_met": False,
        },
    },
    {
        "id": "post_workout",
        "label": "Post-entreno",
        "description": "Para días con sesión y una ventana de comida más estructurada.",
        "accent": "#1af0a0",
        "defaults": {
            "day_context": "Post-entreno",
            "adherence_score": 4,
            "water_liters": 2.5,
            "hunger_level": 4,
            "meals_out": 0,
            "protein_target_met": True,
        },
    },
    {
        "id": "restaurant",
        "label": "Comida fuera",
        "description": "Para comidas en restaurante o eventos sociales con menos control.",
        "accent": "#ff8a4c",
        "defaults": {
            "day_context": "Restaurante",
            "adherence_score": 3,
            "water_liters": 1.8,
            "hunger_level": 3,
            "meals_out": 1,
            "protein_target_met": False,
        },
    },
    {
        "id": "travel",
        "label": "Viaje",
        "description": "Pensada para jornadas con horarios raros, trayectos o poco margen.",
        "accent": "#9fc7ff",
        "defaults": {
            "day_context": "Viaje",
            "adherence_score": 2,
            "water_liters": 1.5,
            "hunger_level": 4,
            "meals_out": 2,
            "protein_target_met": False,
        },
    },
    {
        "id": "weekend",
        "label": "Fin de semana",
        "description": "Menos estructura, pero sin dramatizar ni convertirlo en un castigo.",
        "accent": "#ffb347",
        "defaults": {
            "day_context": "Fin de semana",
            "adherence_score": 3,
            "water_liters": 2.0,
            "hunger_level": 3,
            "meals_out": 1,
            "protein_target_met": False,
        },
    },
    {
        "id": "long_shift",
        "label": "Turno largo",
        "description": "Útil para días de trabajo largo donde comer bien requiere anticipación.",
        "accent": "#a58dff",
        "defaults": {
            "day_context": "Turno largo",
            "adherence_score": 3,
            "water_liters": 2.0,
            "hunger_level": 4,
            "meals_out": 1,
            "protein_target_met": False,
        },
    },
]


def get_nutrition_day_templates():
    return [dict(template) for template in NUTRITION_DAY_TEMPLATES]


def get_nutrition_day_template(template_id):
    normalized_id = str(template_id or "").strip()
    template = next((item for item in NUTRITION_DAY_TEMPLATES if item["id"] == normalized_id), None)
    return dict(template) if template else None


def _nutrition_attention(item):
    return _nutrition_attention_score(item) > 0


def _nutrition_attention_reasons(item):
    reasons = []
    adherence_score = item.get("adherence_score")
    water_liters = item.get("water_liters")
    hunger_level = item.get("hunger_level")
    meals_out = item.get("meals_out")

    if adherence_score is not None and adherence_score <= 2:
        reasons.append("Adherencia baja")
    if water_liters is not None and water_liters < 1.5:
        reasons.append("Agua baja")
    if hunger_level is not None and hunger_level >= 4:
        reasons.append("Hambre alta")
    if meals_out is not None and meals_out >= 2:
        reasons.append("Muchas comidas fuera")
    return reasons


def _nutrition_attention_score(item):
    score = 0
    adherence_score = item.get("adherence_score")
    water_liters = item.get("water_liters")
    hunger_level = item.get("hunger_level")
    meals_out = item.get("meals_out")

    if adherence_score is not None and adherence_score <= 2:
        score += 2
    if water_liters is not None and water_liters < 1.5:
        score += 2
    if hunger_level is not None and hunger_level >= 4:
        score += 1
    if meals_out is not None and meals_out >= 2:
        score += 1
    return score


def _nutrition_priority_label(score):
    if score >= 4:
        return "Alta"
    if score >= 2:
        return "Media"
    if score > 0:
        return "Baja"
    return "Rutinaria"


def _normalize_bool(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "si", "sí", "on"}:
            return 1
        if normalized in {"0", "false", "no", "off"}:
            return 0
    return int(bool(value))


def _nutrition_timestamp_value(item):
    return item.get("updated_at") or item.get("created_at") or f"{item.get('date')} 00:00:00"


def _needs_review(item):
    reviewed_at = item.get("reviewed_at")
    if not reviewed_at:
        return True
    updated_at = _nutrition_timestamp_value(item)
    if not updated_at:
        return False
    return str(updated_at) > str(reviewed_at)


def _serialize_nutrition_log(row):
    if not row:
        return None
    item = dict(row)
    raw_context = item.get("day_context")
    if raw_context is None:
        item["day_context"] = None
    else:
        normalized_context = " ".join(str(raw_context).split()).strip()
        item["day_context"] = normalized_context[:120] or None
    if item.get("protein_target_met") is None:
        item["protein_target_met"] = None
    else:
        item["protein_target_met"] = bool(_normalize_bool(item["protein_target_met"]))
    item["needs_review"] = _needs_review(item)
    item["attention_reasons"] = _nutrition_attention_reasons(item)
    item["attention_score"] = _nutrition_attention_score(item)
    item["attention_priority_label"] = _nutrition_priority_label(item["attention_score"])
    item["attention_reason_label"] = " · ".join(item["attention_reasons"]) if item["attention_reasons"] else "Revisión rutinaria"
    item["needs_attention"] = _nutrition_attention(item)
    item["has_feedback"] = bool((item.get("coach_comment") or "").strip())
    item["context_label"] = item.get("day_context") or "Sin contexto"
    item["adherence_label"] = (
        f"{item['adherence_score']}/5" if item.get("adherence_score") is not None else "N/D"
    )
    item["hunger_label"] = f"{item['hunger_level']}/5" if item.get("hunger_level") is not None else "N/D"
    item["water_label"] = f"{item['water_liters']:.1f} L" if item.get("water_liters") is not None else "N/D"
    item["protein_target_label"] = {
        True: "Sí",
        False: "No",
        None: "N/D",
    }[item["protein_target_met"]]
    item["review_status_label"] = "Pendiente" if item["needs_review"] else "Revisado"
    return item


def log_nutrition(
    client_id,
    calories,
    protein,
    carbs,
    fats,
    notes=None,
    entry_date=None,
    *,
    day_context=None,
    adherence_score=None,
    water_liters=None,
    hunger_level=None,
    meals_out=None,
    protein_target_met=None,
):
    """Logs a daily nutrition check-in for a client."""
    try:
        entry_date = parse_iso_date(entry_date, field_label="La fecha del registro", default=date.today())
        calories = parse_int(calories, field_label="Las calorías", minimum=0, maximum=20000, required=False)
        protein = parse_float(protein, field_label="La proteína", minimum=0, maximum=2000, decimals=1, required=False)
        carbs = parse_float(carbs, field_label="Los carbohidratos", minimum=0, maximum=2000, decimals=1, required=False)
        fats = parse_float(fats, field_label="Las grasas", minimum=0, maximum=1000, decimals=1, required=False)
        day_context = clean_text(day_context, field_label="El contexto del día", max_length=120)
        adherence_score = parse_int(
            adherence_score,
            field_label="La adherencia",
            minimum=1,
            maximum=5,
            required=False,
        )
        water_liters = parse_float(
            water_liters,
            field_label="El agua",
            minimum=0,
            maximum=20,
            decimals=1,
            required=False,
        )
        hunger_level = parse_int(
            hunger_level,
            field_label="El hambre",
            minimum=1,
            maximum=5,
            required=False,
        )
        meals_out = parse_int(
            meals_out,
            field_label="Las comidas fuera de plan",
            minimum=0,
            maximum=20,
            required=False,
        )
        protein_target_met = _normalize_bool(protein_target_met)
        notes = clean_text(notes, field_label="Las notas", multiline=True, max_length=800)
    except ValidationError:
        return False

    try:
        with db_session(write=True) as cursor:
            cursor.execute(
                """
                INSERT INTO nutrition_logs (
                    client_id,
                    date,
                    calories,
                    protein,
                    carbs,
                    fats,
                    day_context,
                    adherence_score,
                    water_liters,
                    hunger_level,
                    meals_out,
                    protein_target_met,
                    notes,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (
                    client_id,
                    entry_date,
                    calories,
                    protein,
                    carbs,
                    fats,
                    day_context,
                    adherence_score,
                    water_liters,
                    hunger_level,
                    meals_out,
                    protein_target_met,
                    notes,
                ),
            )
        detail_bits = []
        if day_context:
            detail_bits.append(day_context)
        if adherence_score is not None:
            detail_bits.append(f"adherencia {adherence_score}/5")
        if water_liters is not None:
            detail_bits.append(f"{water_liters:.1f} L agua")
        detail = " · ".join(detail_bits) if detail_bits else "Check-in nutricional diario."
        log_audit_event(
            "log_nutrition",
            actor_user_id=client_id,
            target_user_id=client_id,
            detail=detail,
        )
        return True
    except sqlite3.DatabaseError as e:
        print(f"Error logging nutrition: {e}")
        return False


def review_nutrition_log(nutrition_id, coach_id, coach_comment=None):
    """Stores coach feedback on a nutrition check-in."""
    try:
        nutrition_id = parse_int(nutrition_id, field_label="El registro nutricional", minimum=1)
        coach_comment = clean_text(
            coach_comment,
            field_label="El comentario del coach",
            required=True,
            multiline=True,
            max_length=800,
        )
    except ValidationError:
        return False

    row = fetch_one(
        """
        SELECT n.id, n.client_id, n.date, u.full_name AS client_name
        FROM nutrition_logs n
        JOIN users u ON u.id = n.client_id
        JOIN coach_clients cc ON cc.client_id = n.client_id
        WHERE n.id = ? AND cc.coach_id = ? AND cc.status != 'inactive'
        LIMIT 1
        """,
        (nutrition_id, coach_id),
    )
    if not row:
        return False

    try:
        with db_session(write=True) as cursor:
            cursor.execute(
                """
                UPDATE nutrition_logs
                SET coach_comment = ?, reviewed_at = CURRENT_TIMESTAMP, reviewed_by = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (coach_comment, coach_id, nutrition_id),
            )
        detail = f"Feedback nutricional para {row['client_name']} ({str(row['date'])[:10]})."
        if coach_comment:
            detail += f" {coach_comment[:120]}"
        log_audit_event(
            "review_nutrition_log",
            actor_user_id=coach_id,
            target_user_id=row["client_id"],
            coach_id=coach_id,
            detail=detail,
        )
        return True
    except sqlite3.DatabaseError as exc:
        print(f"Error reviewing nutrition log: {exc}")
        return False


def get_nutrition_history(client_id, limit=30):
    """Retrieves nutrition history for a client."""
    rows = fetch_all(
        """
        SELECT *
        FROM nutrition_logs
        WHERE client_id = ?
        ORDER BY date DESC, COALESCE(updated_at, created_at, date || ' 00:00:00') DESC, id DESC
        LIMIT ?
        """,
        (client_id, limit),
    )
    return [_serialize_nutrition_log(row) for row in rows]


def get_pending_nutrition_reviews(coach_id, *, limit=6):
    ensure_schema()
    rows = fetch_all(
        """
        SELECT
            n.*,
            u.full_name AS client_name,
            u.goal AS client_goal,
            (
                CASE
                    WHEN n.adherence_score IS NOT NULL AND n.adherence_score <= 2 THEN 2 ELSE 0
                END
                + CASE
                    WHEN n.water_liters IS NOT NULL AND n.water_liters < 1.5 THEN 2 ELSE 0
                END
                + CASE
                    WHEN n.hunger_level IS NOT NULL AND n.hunger_level >= 4 THEN 1 ELSE 0
                END
                + CASE
                    WHEN n.meals_out IS NOT NULL AND n.meals_out >= 2 THEN 1 ELSE 0
                END
            ) AS attention_score
        FROM nutrition_logs n
        JOIN coach_clients cc ON cc.client_id = n.client_id
        JOIN users u ON u.id = n.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
          AND (
            n.reviewed_at IS NULL
            OR datetime(COALESCE(n.updated_at, n.created_at, n.date || ' 00:00:00')) > datetime(n.reviewed_at)
          )
        ORDER BY
            attention_score DESC,
            n.date DESC,
            COALESCE(n.updated_at, n.created_at, n.date || ' 00:00:00') DESC,
            n.id DESC
        LIMIT ?
        """,
        (coach_id, limit),
    )
    return [_serialize_nutrition_log(row) for row in rows]


def get_coach_nutrition_review_summary(coach_id):
    ensure_schema()
    row = fetch_one(
        """
        SELECT
            COUNT(*) AS total_recent,
            SUM(
                CASE
                    WHEN n.reviewed_at IS NULL
                    OR datetime(COALESCE(n.updated_at, n.created_at, n.date || ' 00:00:00')) > datetime(n.reviewed_at)
                    THEN 1 ELSE 0
                END
            ) AS pending_reviews,
            SUM(
                CASE
                    WHEN (n.adherence_score IS NOT NULL AND n.adherence_score <= 2)
                    OR (n.water_liters IS NOT NULL AND n.water_liters < 1.5)
                    OR (n.hunger_level IS NOT NULL AND n.hunger_level >= 4)
                    OR (n.meals_out IS NOT NULL AND n.meals_out >= 2)
                    THEN 1 ELSE 0
                END
            ) AS attention_needed,
            SUM(
                CASE
                    WHEN n.reviewed_at IS NOT NULL AND date(n.reviewed_at) >= date('now', '-7 day')
                    THEN 1 ELSE 0
                END
            ) AS reviewed_last_7d
        FROM nutrition_logs n
        JOIN coach_clients cc ON cc.client_id = n.client_id
        WHERE cc.coach_id = ? AND cc.status != 'inactive'
          AND date(n.date) >= date('now', '-35 day')
        """,
        (coach_id,),
    )
    row = dict(row) if row else {}
    return {
        "total_recent": row.get("total_recent") or 0,
        "pending_reviews": row.get("pending_reviews") or 0,
        "attention_needed": row.get("attention_needed") or 0,
        "reviewed_last_7d": row.get("reviewed_last_7d") or 0,
    }


def get_nutrition_weekly_guidance(client_id, days=7):
    summary = get_nutrition_summary(client_id, days=days)
    lines = []

    if summary["entry_count"] == 0:
        lines = [
            "Empieza con un check-in sencillo; no hace falta registrar todo a la vez.",
            "Con contexto, adherencia y agua ya tienes una lectura útil para tu coach.",
        ]
        accent = "#9fc7ff"
    else:
        if summary["logged_days"] < 3:
            lines.append(
                f"Llevas {summary['logged_days']} día(s) con registro. Con 3-4 ya aparece un patrón útil."
            )
        else:
            lines.append(
                f"Ya hay {summary['logged_days']} día(s) registrados. Se puede leer tendencia, no perfección."
            )

        avg_adherence = summary.get("avg_adherence") or 0
        avg_water_liters = summary.get("avg_water_liters") or 0

        if avg_adherence <= 2.5:
            lines.append("Simplifica una decisión al día; no hace falta corregir todo a la vez.")
        elif avg_adherence >= 4:
            lines.append("La adherencia es buena. Mantén la base y evita añadir complejidad innecesaria.")

        if avg_water_liters < 1.8:
            lines.append("La hidratación va por detrás. Prioriza agua antes de tocar más variables.")

        if summary["protein_target_hits"] == 0 and summary["logged_days"] >= 3:
            lines.append("Asegura proteína en 2-3 comidas clave para hacer el plan más sólido.")
        elif summary["protein_target_hits"] > 0:
            lines.append(
                f"Has cerrado el objetivo de proteína en {summary['protein_target_hits']} check-in(s)."
            )

        if summary["pending_reviews"] > 0:
            lines.append(f"Tu entrenador tiene {summary['pending_reviews']} check-in(s) por revisar.")

        if not lines:
            lines.append("Vas en buen camino. Mantén el registro simple y repetible.")

        if avg_adherence >= 4 and avg_water_liters >= 2:
            accent = "#1af0a0"
        elif avg_adherence <= 2.5 or avg_water_liters < 1.8:
            accent = "#ff8a4c"
        else:
            accent = "#6fe3ff"

    return {
        "title": "Tu foco esta semana",
        "lines": lines[:4],
        "accent": accent,
        "summary": summary,
    }


def get_daily_stats(client_id, entry_date=None):
    """Gets totals for a specific day."""
    if entry_date is None:
        entry_date = date.today().isoformat()

    row = fetch_one(
        """
        SELECT
            COUNT(*) AS entry_count,
            COALESCE(SUM(calories), 0) AS total_cal,
            COALESCE(SUM(protein), 0) AS total_prot,
            COALESCE(SUM(carbs), 0) AS total_carb,
            COALESCE(SUM(fats), 0) AS total_fat,
            ROUND(AVG(adherence_score), 1) AS avg_adherence,
            COALESCE(SUM(water_liters), 0) AS total_water_liters,
            SUM(CASE WHEN protein_target_met = 1 THEN 1 ELSE 0 END) AS protein_target_hits
        FROM nutrition_logs
        WHERE client_id = ? AND date = ?
        """,
        (client_id, entry_date),
    )

    row = dict(row) if row else {}
    return {
        "entry_count": row.get("entry_count") or 0,
        "total_cal": row.get("total_cal") or 0,
        "total_prot": row.get("total_prot") or 0,
        "total_carb": row.get("total_carb") or 0,
        "total_fat": row.get("total_fat") or 0,
        "avg_adherence": row.get("avg_adherence") or 0,
        "total_water_liters": row.get("total_water_liters") or 0,
        "protein_target_hits": row.get("protein_target_hits") or 0,
        "date": entry_date,
    }


def get_nutrition_summary(client_id, days=7):
    period_start = (date.today() - timedelta(days=max(days - 1, 0))).isoformat()
    row = fetch_one(
        """
        SELECT
            COUNT(*) AS entry_count,
            COUNT(DISTINCT date) AS logged_days,
            COALESCE(SUM(calories), 0) AS total_calories,
            COALESCE(SUM(protein), 0) AS total_protein,
            COALESCE(SUM(carbs), 0) AS total_carbs,
            COALESCE(SUM(fats), 0) AS total_fats,
            ROUND(AVG(adherence_score), 1) AS avg_adherence,
            ROUND(AVG(water_liters), 1) AS avg_water_liters,
            SUM(CASE WHEN protein_target_met = 1 THEN 1 ELSE 0 END) AS protein_target_hits,
            SUM(
                CASE
                    WHEN reviewed_at IS NULL OR datetime(COALESCE(updated_at, created_at, date || ' 00:00:00')) > datetime(reviewed_at)
                    THEN 1 ELSE 0
                END
            ) AS pending_reviews
        FROM nutrition_logs
        WHERE client_id = ? AND date >= ?
        """,
        (client_id, period_start),
    )
    row = dict(row) if row else {}

    logged_days = row.get("logged_days") or 0
    total_calories = row.get("total_calories") or 0
    return {
        "entry_count": row.get("entry_count") or 0,
        "logged_days": logged_days,
        "total_calories": total_calories,
        "avg_daily_calories": round(total_calories / logged_days, 1) if logged_days else 0,
        "total_protein": row.get("total_protein") or 0,
        "total_carbs": row.get("total_carbs") or 0,
        "total_fats": row.get("total_fats") or 0,
        "avg_adherence": row.get("avg_adherence") or 0,
        "avg_water_liters": row.get("avg_water_liters") or 0,
        "protein_target_hits": row.get("protein_target_hits") or 0,
        "pending_reviews": row.get("pending_reviews") or 0,
        "days": days,
    }
