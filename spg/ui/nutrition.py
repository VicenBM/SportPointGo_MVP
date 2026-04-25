from datetime import date, datetime


def _format_date_label(value):
    if not value:
        return "N/D"
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def build_nutrition_summary_metrics(summary):
    summary = summary or {}
    return [
        {
            "label": "Días con registro",
            "value": summary.get("logged_days", 0),
            "color": "#c0e22a",
            "icon": "restaurant",
        },
        {
            "label": "Adherencia media",
            "value": _format_metric_value(summary.get("avg_adherence"), 1),
            "unit": "/5",
            "color": "#1af0a0",
            "icon": "insights",
        },
        {
            "label": "Agua media",
            "value": _format_metric_value(summary.get("avg_water_liters"), 1),
            "unit": "L",
            "color": "#6fe3ff",
            "icon": "water_drop",
        },
        {
            "label": "Por revisar",
            "value": summary.get("pending_reviews", 0),
            "color": "#ff8a4c",
            "icon": "schedule",
        },
    ]


def build_nutrition_today_metrics(stats):
    stats = stats or {}
    return [
        {
            "label": "Calorías",
            "value": stats.get("total_cal", 0),
            "color": "#c0e22a",
            "icon": "local_fire_department",
        },
        {
            "label": "Proteína",
            "value": f"{stats.get('total_prot', 0)}",
            "unit": "g",
            "color": "#ff8a4c",
            "icon": "restaurant",
        },
        {
            "label": "Agua",
            "value": _format_metric_value(stats.get("total_water_liters", 0), 1),
            "unit": "L",
            "color": "#6fe3ff",
            "icon": "water_drop",
        },
        {
            "label": "Adherencia",
            "value": _format_metric_value(stats.get("avg_adherence"), 1),
            "unit": "/5",
            "color": "#1af0a0",
            "icon": "insights",
        },
    ]


def build_nutrition_entry_snapshot(entry):
    entry = dict(entry or {})
    date_label = _format_date_label(entry.get("date"))
    context_label = entry.get("context_label") or "Sin contexto"
    adherence_label = entry.get("adherence_label") or "N/D"
    status_label = "Pendiente de revisar" if entry.get("needs_review") else "Revisado"
    priority_score = entry.get("attention_score") or 0
    priority_tone = "danger" if priority_score >= 4 else "warning" if priority_score >= 2 else "info"

    meta_bits = [
        f"Agua {entry.get('water_label', 'N/D')}",
        f"Hambre {entry.get('hunger_label', 'N/D')}",
        f"Proteína {entry.get('protein_target_label', 'N/D')}",
    ]
    if entry.get("meals_out") is not None:
        meta_bits.append(f"{entry['meals_out']} comidas fuera")
    if entry.get("calories") is not None:
        meta_bits.append(f"{entry['calories']} kcal")

    calories_label = f"{entry['calories']} kcal" if entry.get("calories") is not None else "N/D"
    protein_label = f"{entry['protein']} g" if entry.get("protein") is not None else "N/D"
    carbs_label = f"{entry['carbs']} g" if entry.get("carbs") is not None else "N/D"
    fats_label = f"{entry['fats']} g" if entry.get("fats") is not None else "N/D"
    detail_lines = [
        f"Fecha: {date_label}",
        f"Contexto: {context_label}",
        f"Adherencia: {adherence_label}",
        f"Agua: {entry.get('water_label', 'N/D')}",
        f"Hambre/saciedad: {entry.get('hunger_label', 'N/D')}",
        f"Proteína objetivo: {entry.get('protein_target_label', 'N/D')}",
        (
            f"Comidas fuera del plan: {entry['meals_out']}"
            if entry.get("meals_out") is not None
            else "Comidas fuera del plan: N/D"
        ),
        (
            f"Macros: {calories_label} · P {protein_label} · C {carbs_label} · G {fats_label}"
            if entry.get("calories") is not None
            else "Macros: no registrados"
        ),
        f"Notas: {entry['notes']}" if entry.get("notes") else "Sin notas adicionales.",
    ]

    if entry.get("coach_comment"):
        feedback_lines = [entry["coach_comment"]]
        if entry.get("reviewed_at"):
            feedback_lines.append(f"Revisado: {str(entry['reviewed_at'])[:16]}")
    else:
        feedback_lines = []

    return {
        "headline": f"{date_label} · {context_label} · {adherence_label}",
        "meta_line": " · ".join(meta_bits),
        "detail_lines": detail_lines,
        "status_label": status_label,
        "status_caption": (
            "Pendiente de revisión por tu entrenador."
            if entry.get("needs_review")
            else "Revisado por tu entrenador."
        ),
        "priority_tone": priority_tone,
        "feedback_lines": feedback_lines,
        "note": entry.get("notes"),
    }


def normalize_nutrition_checkin_payload(
    *,
    day_context_choice,
    day_context_detail,
    calories,
    protein,
    carbs,
    fats,
):
    detail = str(day_context_detail or "").strip()
    if day_context_choice == "Otro":
        day_context = detail or "Otro"
    else:
        day_context = day_context_choice

    macro_values = [float(calories), float(protein), float(carbs), float(fats)]
    if all(value == 0 for value in macro_values):
        calories_value = protein_value = carbs_value = fats_value = None
    else:
        calories_value, protein_value, carbs_value, fats_value = macro_values

    return {
        "day_context": day_context,
        "calories": calories_value,
        "protein": protein_value,
        "carbs": carbs_value,
        "fats": fats_value,
    }


def _format_metric_value(value, decimals=2):
    if value is None:
        return "N/D"
    return f"{value:.{decimals}f}"
