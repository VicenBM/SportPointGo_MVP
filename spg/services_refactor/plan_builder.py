DEFAULT_WORKOUT_GUIDELINES = [
    "Mantener 1-2 repeticiones en reserva salvo indicación contraria.",
    "Registrar cargas y sensaciones al terminar cada sesión.",
    "Priorizar técnica estable antes de subir volumen o carga.",
]


def _clean_text(value):
    return " ".join((value or "").strip().split())


def _split_notes(value):
    raw = (value or "").replace(";", "\n")
    lines = []
    for line in raw.splitlines():
        cleaned = _clean_text(line)
        if cleaned:
            lines.append(cleaned)
    return lines


def _normalize_exercise(entry):
    name = _clean_text((entry or {}).get("name"))
    if not name:
        return None

    prescription = _clean_text((entry or {}).get("prescription")) or "3x10"
    notes = _clean_text((entry or {}).get("notes"))

    rest_seconds = (entry or {}).get("rest_seconds")
    try:
        rest_seconds = int(rest_seconds) if rest_seconds else None
    except (TypeError, ValueError):
        rest_seconds = None
    if rest_seconds is not None and rest_seconds <= 0:
        rest_seconds = None

    return {
        "name": name,
        "prescription": prescription,
        "rest_seconds": rest_seconds,
        "notes": notes,
    }


def _normalize_session(entry, index):
    title = _clean_text((entry or {}).get("title")) or f"Día {index + 1}"
    focus = _clean_text((entry or {}).get("focus"))
    exercises = []
    for exercise in (entry or {}).get("exercises") or []:
        normalized = _normalize_exercise(exercise)
        if normalized:
            exercises.append(normalized)

    if not exercises:
        return None

    return {
        "title": title,
        "focus": focus,
        "exercises": exercises,
    }


def build_workout_plan_draft(*, goal=None, plan_title=None, sessions=None, general_notes=None, include_base_guidelines=True):
    normalized_sessions = []
    for index, session in enumerate(sessions or []):
        normalized = _normalize_session(session, index)
        if normalized:
            normalized_sessions.append(normalized)

    if not normalized_sessions:
        return None

    title = _clean_text(plan_title) or "Plan de entrenamiento"
    goal_line = _clean_text(goal) or "mejorar adherencia, rendimiento y ejecución"

    lines = [
        f"# {title}",
        "",
        "## Objetivo",
        f"- Prioridad actual: {goal_line}",
        "",
        "## Semana tipo",
    ]

    for session in normalized_sessions:
        lines.append(f"### {session['title']}")
        if session["focus"]:
            lines.append(f"- Foco: {session['focus']}")
        for exercise in session["exercises"]:
            detail_parts = [exercise["prescription"]]
            if exercise["rest_seconds"]:
                detail_parts.append(f"Descanso {exercise['rest_seconds']} s")
            if exercise["notes"]:
                detail_parts.append(exercise["notes"])
            lines.append(f"- {exercise['name']}: {' | '.join(detail_parts)}")
        lines.append("")

    indications = []
    if include_base_guidelines:
        indications.extend(DEFAULT_WORKOUT_GUIDELINES)
    indications.extend(_split_notes(general_notes))

    if indications:
        lines.extend(["## Indicaciones"])
        for note in indications:
            lines.append(f"- {note}")

    return "\n".join(lines).strip() + "\n"
