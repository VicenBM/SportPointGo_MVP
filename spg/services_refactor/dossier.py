from datetime import datetime

from spg.db import get_connection
from spg.services_refactor.audit import get_client_audit_logs, log_audit_event
from spg.services_refactor.checkins import get_checkin_summary, get_recent_checkins
from spg.services_refactor.followups import get_client_followups, get_client_followup_summary
from spg.services_refactor.habits import get_habit_summary, get_recent_habits
from spg.services_refactor.metrics import build_body_composition_snapshot, parse_parq
from spg.services_refactor.nutrition import get_nutrition_history
from spg.services_refactor.planning import get_active_plan, get_workout_history
from spg.services_refactor.user import get_measurements, get_user_data, has_coach_client_link

NOTE_CATEGORY_LABELS = {
    "general": "General",
    "follow_up": "Seguimiento",
    "training": "Entrenamiento",
    "nutrition": "Nutricion",
    "risk": "Riesgo",
    "admin": "Administrativo",
}

NOTE_PRIORITY_LABELS = {
    "normal": "Normal",
    "high": "Alta",
    "critical": "Critica",
}


def _normalize_text(value):
    return " ".join((value or "").strip().split())


def _normalize_multiline(value):
    return (value or "").strip()


def _coerce_note_category(category):
    return category if category in NOTE_CATEGORY_LABELS else "general"


def _coerce_note_priority(priority):
    return priority if priority in NOTE_PRIORITY_LABELS else "normal"


def _format_date(value):
    if not value:
        return "N/D"
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return str(value)


def _format_number(value, suffix="", decimals=1):
    if value is None:
        return "N/D"
    return f"{value:.{decimals}f}{suffix}"


def _trim_block(text, max_len=700):
    text = (text or "").strip()
    if not text:
        return "_Sin contenido_"
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


def get_client_notes(coach_id, client_id, include_archived=False, limit=50):
    if not has_coach_client_link(coach_id, client_id):
        return []

    conn = get_connection()
    cursor = conn.cursor()
    sql = """
        SELECT *
        FROM client_notes
        WHERE coach_id = ? AND client_id = ?
    """
    params = [coach_id, client_id]
    if not include_archived:
        sql += " AND is_archived = 0"
    sql += " ORDER BY is_pinned DESC, updated_at DESC, id DESC LIMIT ?"
    params.append(limit)
    cursor.execute(sql, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def add_client_note(coach_id, client_id, title, content, category="general", priority="normal", is_pinned=False):
    if not has_coach_client_link(coach_id, client_id):
        return False, "No tienes acceso a este cliente."

    title = _normalize_text(title)
    content = _normalize_multiline(content)
    if not title:
        return False, "El titulo de la nota es obligatorio."
    if not content:
        return False, "El contenido de la nota es obligatorio."

    category = _coerce_note_category(category)
    priority = _coerce_note_priority(priority)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO client_notes (coach_id, client_id, title, content, category, priority, is_pinned)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (coach_id, client_id, title, content, category, priority, int(bool(is_pinned))),
    )
    conn.commit()
    conn.close()

    log_audit_event(
        "create_client_note",
        actor_user_id=coach_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"Nota interna creada: {title}.",
    )
    return True, "Nota guardada correctamente."


def update_client_note(note_id, coach_id, title, content, category="general", priority="normal", is_pinned=False):
    title = _normalize_text(title)
    content = _normalize_multiline(content)
    if not title:
        return False, "El titulo de la nota es obligatorio."
    if not content:
        return False, "El contenido de la nota es obligatorio."

    category = _coerce_note_category(category)
    priority = _coerce_note_priority(priority)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT client_id FROM client_notes WHERE id = ? AND coach_id = ?",
        (note_id, coach_id),
    )
    note = cursor.fetchone()
    if not note:
        conn.close()
        return False, "No se ha encontrado la nota."
    if not has_coach_client_link(coach_id, note["client_id"]):
        conn.close()
        return False, "No tienes acceso a este cliente."

    cursor.execute(
        """
        UPDATE client_notes
        SET title = ?, content = ?, category = ?, priority = ?, is_pinned = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND coach_id = ?
        """,
        (title, content, category, priority, int(bool(is_pinned)), note_id, coach_id),
    )
    changed = cursor.rowcount
    conn.commit()
    conn.close()

    if not changed:
        return False, "No se ha encontrado la nota."

    log_audit_event(
        "update_client_note",
        actor_user_id=coach_id,
        target_user_id=note["client_id"],
        coach_id=coach_id,
        detail=f"Nota interna actualizada: {title}.",
    )
    return True, "Nota actualizada correctamente."


def set_client_note_archived(note_id, coach_id, archived=True):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT client_id, title FROM client_notes WHERE id = ? AND coach_id = ?",
        (note_id, coach_id),
    )
    note = cursor.fetchone()
    if not note:
        conn.close()
        return False, "No se ha encontrado la nota."
    if not has_coach_client_link(coach_id, note["client_id"]):
        conn.close()
        return False, "No tienes acceso a este cliente."

    cursor.execute(
        """
        UPDATE client_notes
        SET is_archived = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND coach_id = ?
        """,
        (int(bool(archived)), note_id, coach_id),
    )
    conn.commit()
    conn.close()

    action = "archive_client_note" if archived else "restore_client_note"
    detail_prefix = "Nota archivada" if archived else "Nota reactivada"
    log_audit_event(
        action,
        actor_user_id=coach_id,
        target_user_id=note["client_id"],
        coach_id=coach_id,
        detail=f"{detail_prefix}: {note['title']}.",
    )
    return True, "Estado de la nota actualizado correctamente."


def register_client_summary_export(coach_id, client_id):
    if not has_coach_client_link(coach_id, client_id):
        return False

    log_audit_event(
        "export_client_summary",
        actor_user_id=coach_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail="Se ha exportado el resumen del expediente del cliente.",
    )
    return True


def get_client_dossier_data(coach_id, client_id):
    if not has_coach_client_link(coach_id, client_id):
        return None

    client = get_user_data(client_id)
    if not client:
        return None

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT status, linked_at
        FROM coach_clients
        WHERE coach_id = ? AND client_id = ?
        """,
        (coach_id, client_id),
    )
    link = cursor.fetchone()
    cursor.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM measurements WHERE client_id = ?) AS measurement_count,
            (SELECT COUNT(*) FROM workout_sessions WHERE client_id = ?) AS workout_count,
            (SELECT COUNT(*) FROM nutrition_logs WHERE client_id = ?) AS nutrition_count,
            (SELECT COUNT(*) FROM client_notes WHERE coach_id = ? AND client_id = ? AND is_archived = 0) AS note_count
        """,
        (client_id, client_id, client_id, coach_id, client_id),
    )
    counts = dict(cursor.fetchone())
    conn.close()

    measurements = get_measurements(client_id)
    active_workout_plan = get_active_plan(client_id, "workout")
    active_nutrition_plan = get_active_plan(client_id, "nutrition")
    workouts = get_workout_history(client_id, limit=5)
    nutrition_logs = get_nutrition_history(client_id, limit=5)
    recent_checkins = get_recent_checkins(client_id, coach_id=coach_id, limit=4)
    checkin_summary = get_checkin_summary(client_id, coach_id=coach_id, limit=4)
    recent_habits = get_recent_habits(client_id, coach_id=coach_id, limit=5)
    habit_summary = get_habit_summary(client_id, coach_id=coach_id, days=7)
    notes = get_client_notes(coach_id, client_id, limit=10)
    followups = get_client_followups(coach_id, client_id, include_completed=True, limit=10)
    followup_summary = get_client_followup_summary(coach_id, client_id)
    audit_logs = get_client_audit_logs(client_id, limit=8)

    latest_measurement = measurements[-1] if measurements else None
    first_measurement = measurements[0] if measurements else None
    weight_delta = None
    fat_delta = None
    if latest_measurement and first_measurement:
        if latest_measurement.get("weight") is not None and first_measurement.get("weight") is not None:
            weight_delta = latest_measurement["weight"] - first_measurement["weight"]
        if latest_measurement.get("fat_pct") is not None and first_measurement.get("fat_pct") is not None:
            fat_delta = latest_measurement["fat_pct"] - first_measurement["fat_pct"]

    body_metrics = build_body_composition_snapshot(latest_measurement, client.get("physical_data") or {})
    parq_requires_clearance = parse_parq(client.get("parq_data"))

    return {
        "client": client,
        "link": dict(link) if link else {},
        "counts": counts,
        "measurements": measurements,
        "latest_measurement": latest_measurement,
        "first_measurement": first_measurement,
        "weight_delta": weight_delta,
        "fat_delta": fat_delta,
        "active_workout_plan": active_workout_plan,
        "active_nutrition_plan": active_nutrition_plan,
        "workouts": workouts,
        "nutrition_logs": nutrition_logs,
        "recent_checkins": recent_checkins,
        "checkin_summary": checkin_summary,
        "recent_habits": recent_habits,
        "habit_summary": habit_summary,
        "notes": notes,
        "followups": followups,
        "followup_summary": followup_summary,
        "audit_logs": audit_logs,
        "body_metrics": body_metrics,
        "parq_requires_clearance": parq_requires_clearance,
    }


def build_client_summary_markdown(coach_id, client_id):
    dossier = get_client_dossier_data(coach_id, client_id)
    if not dossier:
        return "# Expediente no disponible\n\nNo se ha encontrado el cliente."

    client = dossier["client"]
    physical = client.get("physical_data") or {}
    latest = dossier["latest_measurement"] or {}
    counts = dossier["counts"]
    body_metrics = dossier["body_metrics"]
    lines = [
        f"# Expediente de {client['full_name']}",
        "",
        f"_Generado el {_format_date(datetime.now().isoformat())}_",
        "",
        "## Perfil del cliente",
        f"- Email: {client['email']}",
        f"- Objetivo: {client.get('goal') or 'No definido'}",
        f"- Estado de la vinculacion: {dossier['link'].get('status', 'N/D')}",
        f"- Vinculado desde: {_format_date(dossier['link'].get('linked_at'))}",
        f"- Altura: {physical.get('height', 'N/D')} cm",
        f"- Edad: {physical.get('age', 'N/D')}",
        f"- Nivel declarado: {physical.get('experience', 'N/D')}",
        "",
        "## Indicadores clave",
        f"- Mediciones registradas: {counts.get('measurement_count', 0)}",
        f"- Peso actual: {_format_number(latest.get('weight'), ' kg')}",
        f"- Variacion de peso desde la primera medicion: {_format_number(dossier['weight_delta'], ' kg')}",
        f"- Grasa corporal actual: {_format_number(latest.get('fat_pct'), ' %')}",
        f"- Variacion de grasa corporal: {_format_number(dossier['fat_delta'], ' pts')}",
        f"- IMC estimado: {_format_number(body_metrics.get('bmi'), '', 2)}",
        f"- ICC (cintura/cadera): {_format_number(body_metrics.get('whr'), '', 2)}",
        f"- Riesgo por ICC: {body_metrics.get('whr_risk') or 'N/D'}",
        f"- ICE (cintura/altura): {_format_number(body_metrics.get('whtr'), '', 2)}",
        f"- Riesgo por ICE: {body_metrics.get('whtr_status') or 'N/D'}",
        f"- PAR-Q con respuestas afirmativas: {'Si' if dossier['parq_requires_clearance'] else 'No'}",
        f"- Entrenamientos registrados: {counts.get('workout_count', 0)}",
        f"- Registros de nutricion: {counts.get('nutrition_count', 0)}",
        f"- Notas internas activas: {counts.get('note_count', 0)}",
        f"- Seguimientos abiertos: {dossier['followup_summary'].get('open_count', 0)}",
        f"- Seguimientos vencidos: {dossier['followup_summary'].get('overdue_count', 0)}",
        f"- Check-ins semanales recientes: {dossier['checkin_summary'].get('count', 0)}",
        f"- Energía media reciente: {_format_number(dossier['checkin_summary'].get('avg_energy'), '', 1)} / 5",
        f"- Adherencia media al entreno: {_format_number(dossier['checkin_summary'].get('avg_training'), '', 1)} / 5",
        f"- Adherencia media a nutrición: {_format_number(dossier['checkin_summary'].get('avg_nutrition'), '', 1)} / 5",
        f"- Hábitos registrados en 7 días: {dossier['habit_summary'].get('logged_days', 0)}",
        f"- Score medio de hábitos: {_format_number(dossier['habit_summary'].get('avg_score'), '', 1)} / 5",
        f"- Días de hábitos flojos: {dossier['habit_summary'].get('low_days', 0)}",
        "",
        "## Planes activos",
        "### Entrenamiento",
        _trim_block(dossier["active_workout_plan"]["content"]) if dossier["active_workout_plan"] else "_Sin plan activo_",
        "",
        "### Nutricion",
        _trim_block(dossier["active_nutrition_plan"]["content"]) if dossier["active_nutrition_plan"] else "_Sin plan activo_",
        "",
        "## Ultimos entrenamientos",
    ]

    if dossier["workouts"]:
        for workout in dossier["workouts"]:
            lines.append(
                f"- {str(workout['date'])[:10]} · {workout['name']} · {len(workout['logs'])} registros"
            )
    else:
        lines.append("- Sin entrenamientos registrados")

    lines.extend(["", "## Ultimos registros de nutricion"])
    if dossier["nutrition_logs"]:
        for entry in dossier["nutrition_logs"]:
            note_suffix = f" · Nota: {_trim_block(entry.get('notes'), 100)}" if entry.get("notes") else ""
            coach_suffix = f" · Feedback coach: {_trim_block(entry.get('coach_comment'), 100)}" if entry.get("coach_comment") else ""
            context_suffix = f" · Contexto: {entry.get('context_label', 'Sin contexto')}"
            adherence_suffix = f" · Adherencia: {entry.get('adherence_label', 'N/D')}"
            water_suffix = f" · Agua: {entry.get('water_label', 'N/D')}"
            protein_suffix = f" · Proteína: {entry.get('protein_target_label', 'N/D')}"
            calories_label = _format_number(entry.get("calories"), " kcal", 0)
            protein_label = _format_number(entry.get("protein"), " g", 1)
            carbs_label = _format_number(entry.get("carbs"), " g", 1)
            fats_label = _format_number(entry.get("fats"), " g", 1)
            lines.append(
                f"- {entry['date']}{context_suffix}{adherence_suffix}{water_suffix}{protein_suffix}"
                f" · {calories_label} · P {protein_label} · C {carbs_label} · G {fats_label}"
                f"{note_suffix}{coach_suffix}"
            )
    else:
        lines.append("- Sin registros de nutricion")

    lines.extend(["", "## Check-ins semanales"])
    if dossier["recent_checkins"]:
        for item in dossier["recent_checkins"]:
            note_suffix = f" · Nota: {_trim_block(item.get('notes'), 100)}" if item.get("notes") else ""
            coach_suffix = ""
            if item.get("coach_comment"):
                coach_suffix = (
                    f" · Feedback coach ({item.get('coach_focus_label', 'Mantener rumbo')}): "
                    f"{_trim_block(item.get('coach_comment'), 120)}"
                )
            lines.append(
                f"- Semana {item['week_start']} · Energía {item['energy_level']}/5 · "
                f"Entreno {item['adherence_training']}/5 · Nutrición {item['adherence_nutrition']}/5 · "
                f"Estrés {item['stress_level']}/5 · Sueño {_format_number(item.get('sleep_hours'), ' h')}{note_suffix}{coach_suffix}"
            )
    else:
        lines.append("- Sin check-ins semanales registrados")

    lines.extend(["", "## Hábitos diarios"])
    if dossier["recent_habits"]:
        for item in dossier["recent_habits"]:
            completed = ", ".join(item.get("completed_labels") or []) or "Nada"
            missing = ", ".join(item.get("missing_labels") or []) or "Nada"
            note_suffix = f" · Nota: {_trim_block(item.get('notes'), 100)}" if item.get("notes") else ""
            lines.append(
                f"- {item['habit_date']} · Score {item['score']}/{item['max_score']} · "
                f"Hecho: {completed} · Pendiente: {missing}{note_suffix}"
            )
    else:
        lines.append("- Sin hábitos diarios registrados")

    lines.extend(["", "## Seguimiento operativo"])
    if dossier["followups"]:
        for followup in dossier["followups"][:5]:
            status = "Completado" if followup["status"] == "completed" else "Abierto"
            overdue = " · Vencido" if followup.get("is_overdue") else ""
            lines.append(
                f"- {followup['due_date']} · {status}{overdue} · {followup['title']}"
            )
    else:
        lines.append("- Sin seguimientos registrados")

    lines.extend(["", "## Notas internas destacadas"])
    if dossier["notes"]:
        for note in dossier["notes"][:5]:
            category = NOTE_CATEGORY_LABELS.get(note["category"], note["category"])
            priority = NOTE_PRIORITY_LABELS.get(note["priority"], note["priority"])
            lines.extend(
                [
                    f"### {note['title']}",
                    f"- Categoria: {category}",
                    f"- Prioridad: {priority}",
                    f"- Actualizada: {_format_date(note['updated_at'])}",
                    f"- Contenido: {_trim_block(note['content'], 250)}",
                    "",
                ]
            )
    else:
        lines.append("- Sin notas internas activas")

    lines.extend(["## Auditoria reciente"])
    if dossier["audit_logs"]:
        for entry in dossier["audit_logs"][:6]:
            actor = entry.get("actor_name") or "Sistema"
            detail = entry.get("detail") or entry["action"]
            lines.append(f"- {_format_date(entry['created_at'])} · {actor} · {detail}")
    else:
        lines.append("- Sin eventos recientes")

    return "\n".join(lines).strip() + "\n"
