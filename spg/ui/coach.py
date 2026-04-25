import streamlit as st
import re
from datetime import date
from urllib.parse import urlencode

from spg.config import APP_PUBLIC_URL
from spg.services_refactor.audit import get_client_audit_logs, get_coach_audit_logs
from spg.services_refactor.auth import set_temporary_password
from spg.services_refactor.dossier import (
    NOTE_CATEGORY_LABELS,
    NOTE_PRIORITY_LABELS,
    add_client_note,
    build_client_summary_markdown,
    get_client_dossier_data,
    get_client_notes,
    register_client_summary_export,
    set_client_note_archived,
    update_client_note,
)
from spg.services_refactor.followups import (
    FOLLOWUP_PRIORITY_LABELS,
    FOLLOWUP_STATUS_LABELS,
    create_followup,
    get_client_followups,
    get_client_followup_summary,
    get_coach_followup_summary,
    get_upcoming_followups,
    set_followup_status,
    update_followup,
)
from spg.services_refactor.user import (
    add_measurement,
    create_client_for_coach,
    get_coach_activity,
    get_coach_clients,
    get_coach_dashboard_stats,
    get_measurements,
    get_user_data,
    link_client_to_coach,
    set_client_link_status,
)
from spg.ui.components import build_exercise_catalog_card_html, describe_exercise_video, empty_state, glass_panel, info_pill, metric_card, pill_row, render_dataframe, render_exercise_thumbnail, render_exercise_video_panel, render_metric_cards, render_page_header, render_user_avatar, section_header, visual_story
from spg.ui.iconography import streamlit_icon
from spg.ui.navigation import normalize_current_page
from spg.ui.nutrition import build_nutrition_entry_snapshot
from spg.ui.messages import show_messages_page
from spg.ui.profile import show_profile_page


def _build_export_filename(client_name):
    safe = "".join(char.lower() if char.isalnum() else "_" for char in client_name.strip())
    while "__" in safe:
        safe = safe.replace("__", "_")
    safe = safe.strip("_") or "cliente"
    return f"expediente_{safe}.md"


def _build_assessment_export_filename(client_name):
    safe = "".join(char.lower() if char.isalnum() else "_" for char in client_name.strip())
    while "__" in safe:
        safe = safe.replace("__", "_")
    safe = safe.strip("_") or "cliente"
    return f"valoracion_{safe}.md"


def _parse_iso_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _format_metric_value(value, decimals=2):
    if value is None:
        return "N/D"
    return f"{value:.{decimals}f}"


def _format_form_input_value(value, decimals=1):
    if value is None or value == "":
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if decimals == 0 or number.is_integer():
        return str(int(number))
    return f"{number:.{decimals}f}".rstrip("0").rstrip(".")


def _format_metric_text(value, decimals=1, suffix=""):
    if value is None or value == "":
        return "N/D"
    try:
        number = float(value)
    except (TypeError, ValueError):
        text = str(value)
    else:
        text = f"{number:.{decimals}f}".rstrip("0").rstrip(".")
    return f"{text}{suffix}"


def _split_assessment_notes(notes):
    sections = {
        "observations": "",
        "short_term": "",
        "long_term": "",
        "action_plan": "",
    }
    raw_notes = str(notes or "").strip()
    if not raw_notes:
        return sections

    pattern = re.compile(r"^###\s+(?P<title>.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(raw_notes))
    if not matches:
        sections["observations"] = raw_notes
        return sections

    title_map = {
        "Observaciones clínicas / posturales": "observations",
        "Objetivos a corto plazo": "short_term",
        "Objetivos a largo plazo": "long_term",
        "Plan de acción y recomendaciones": "action_plan",
    }
    for index, match in enumerate(matches):
        title = match.group("title").strip()
        key = title_map.get(title)
        if not key:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw_notes)
        sections[key] = raw_notes[start:end].strip()
    return sections


def _compose_assessment_notes(observations, short_term, long_term, action_plan):
    blocks = []
    entries = [
        ("Observaciones clínicas / posturales", observations),
        ("Objetivos a corto plazo", short_term),
        ("Objetivos a largo plazo", long_term),
        ("Plan de acción y recomendaciones", action_plan),
    ]
    for title, value in entries:
        cleaned = str(value or "").strip()
        if cleaned:
            blocks.append(f"### {title}\n{cleaned}")
    return "\n\n".join(blocks)


def _reset_assessment_form_state(client_id):
    form_prefix = f"assessment_form_{client_id}_"
    for key in list(st.session_state.keys()):
        if key.startswith(form_prefix):
            del st.session_state[key]


def _normalize_equipment_option(label):
    normalized = " ".join(str(label or "").strip().split())
    if not normalized:
        return None
    lowered = normalized.lower()
    if "ninguno" in lowered:
        return "Peso corporal"
    if "mancuer" in lowered:
        return "Mancuerna"
    if "barra" in lowered:
        return "Barra"
    if "banda" in lowered or "goma" in lowered:
        return "Goma"
    if "máquina" in lowered or "maquina" in lowered:
        return "Máquina"
    if "polea" in lowered:
        return "Polea"
    if "banco" in lowered:
        return "Banco"
    if "paralela" in lowered:
        return "Paralelas"
    if "disco" in lowered:
        return "Disco"
    if "foam" in lowered:
        return "Foam roller"
    return normalized


def _collect_equipment_options(exercises):
    options = []
    for exercise in exercises:
        raw_equipment = str(exercise.get("equipment") or "")
        for part in re.split(r"[/,]", raw_equipment):
            normalized = _normalize_equipment_option(part)
            if normalized and normalized not in options:
                options.append(normalized)
    return ["Todos"] + sorted(options)


def _exercise_matches_equipment(exercise, selected_equipment):
    if not selected_equipment or selected_equipment == "Todos":
        return True
    normalized_selected = selected_equipment.lower()
    normalized_equipment = _normalize_equipment_option(exercise.get("equipment") or "")
    if normalized_equipment and normalized_selected == normalized_equipment.lower():
        return True
    return normalized_selected in str(exercise.get("equipment") or "").lower()


def _exercise_instruction_lines(instructions):
    content = str(instructions or "").strip()
    if not content:
        return ["Sin guía técnica cargada todavía."]
    lines = []
    for block in re.split(r"[\n\r]+|[·•]|(?<=\.)\s+", content):
        cleaned = block.strip(" -")
        if cleaned:
            lines.append(cleaned)
    return lines[:6] or ["Sin guía técnica cargada todavía."]


def _build_client_signup_link(brand_slug):
    normalized_slug = str(brand_slug or "").strip()
    if not normalized_slug:
        return None
    return f"{APP_PUBLIC_URL}?{urlencode({'brand': normalized_slug, 'auth': 'register', 'role': 'client'})}"


def _extract_plan_preview_lines(content, limit=3):
    preview = []
    for line in (content or "").splitlines():
        stripped = line.strip().lstrip("-").strip()
        if not stripped or stripped.startswith("#"):
            continue
        preview.append(stripped)
        if len(preview) >= limit:
            break
    return preview or ["Sin resumen disponible."]


def _format_week_range(value):
    if not value:
        return "N/D"
    start = _parse_iso_date(value)
    end = start.fromordinal(start.toordinal() + 6)
    return f"{start.strftime('%d/%m')} - {end.strftime('%d/%m')}"


def _checkin_focus_accent(focus):
    accent_map = {
        "maintain": "#6fe3ff",
        "adjust_training": "#c0e22a",
        "adjust_nutrition": "#1af0a0",
        "prioritize_recovery": "#ff8a4c",
    }
    return accent_map.get(focus, "#6fe3ff")


def _build_habit_panel_lines(habit):
    if not habit:
        return []
    lines = [
        f"Puntuación: {habit.get('score', 0)}/{habit.get('max_score', 5)}",
    ]
    if habit.get("completed_labels"):
        lines.append("Completado: " + ", ".join(habit["completed_labels"]))
    if habit.get("missing_labels"):
        lines.append("Pendiente: " + ", ".join(habit["missing_labels"]))
    if habit.get("notes"):
        lines.append(f"Nota: {habit['notes']}")
    return lines


def _format_exercise_option_label(exercise):
    return f"{exercise['name']} · {exercise['category']} · {exercise['level']}"


def _operational_tone(state_key):
    tone_map = {
        "access_pending": "info",
        "followup_overdue": "danger",
        "checkin_review": "warning",
        "attention": "danger",
        "followup_open": "highlight",
        "messages": "success",
        "stable": "success",
        "archived": "muted",
    }
    return tone_map.get(state_key, "default")


def _readiness_tone(score):
    if score is None:
        return "muted"
    if score < 50:
        return "danger"
    if score < 62:
        return "warning"
    if score >= 78:
        return "success"
    return "info"


def _render_assessment_input_grid(fields, defaults, prefix, columns=3):
    values = {}
    column_refs = st.columns(columns)
    for index, field in enumerate(fields):
        key = field["key"]
        label = field["label"]
        placeholder = field.get("placeholder", "")
        decimals = field.get("decimals", 1)
        with column_refs[index % columns]:
            values[key] = st.text_input(
                label,
                value=_format_form_input_value(defaults.get(key), decimals=decimals),
                placeholder=placeholder,
                key=f"{prefix}_{key}",
            )
    return values


def _build_assessment_defaults(client_user, latest_assessment):
    from spg.services_refactor.metrics import normalize_gender

    physical = client_user.get("physical_data") or {}
    metrics = (latest_assessment or {}).get("metrics", {})
    defaults = dict(metrics)
    defaults["sex"] = (latest_assessment or {}).get("sex") or normalize_gender(physical.get("gender")) or ""
    defaults["birth_date"] = (latest_assessment or {}).get("birth_date") or physical.get("birth_date") or ""
    defaults["objective_main"] = (latest_assessment or {}).get("objective_main") or client_user.get("goal") or ""
    defaults["habitual_activity"] = (latest_assessment or {}).get("habitual_activity") or ""
    defaults["pathologies"] = (latest_assessment or {}).get("pathologies") or ""
    defaults["medications"] = (latest_assessment or {}).get("medications") or ""
    defaults["next_review_at"] = (latest_assessment or {}).get("next_review_at") or ""
    defaults["notes"] = (latest_assessment or {}).get("notes") or ""
    if defaults.get("height_cm") is None and physical.get("height") is not None:
        defaults["height_cm"] = physical.get("height")
    if defaults.get("age_years") is None and physical.get("age") is not None:
        defaults["age_years"] = physical.get("age")
    return defaults


def _render_quick_measurement_form(client_id):
    st.markdown("##### Medición rápida")
    with st.form(f"coach_measurement_{client_id}"):
        mcol1, mcol2 = st.columns(2)
        weight = mcol1.number_input("Peso (kg)", min_value=30.0, max_value=300.0, value=75.0, step=0.1, key=f"coach_weight_{client_id}")
        fat_pct = mcol2.number_input("% Grasa", min_value=3.0, max_value=60.0, value=20.0, step=0.1, key=f"coach_fat_{client_id}")
        waist = mcol1.number_input("Cintura (cm)", min_value=40.0, max_value=200.0, value=80.0, step=0.5, key=f"coach_waist_{client_id}")
        hip = mcol2.number_input("Cadera (cm)", min_value=40.0, max_value=200.0, value=90.0, step=0.5, key=f"coach_hip_{client_id}")
        if st.form_submit_button("Guardar medición", width="stretch"):
            result = add_measurement(
                client_id,
                weight,
                waist=waist,
                hip=hip,
                fat_pct=fat_pct,
                actor_user_id=st.session_state.user["id"],
                coach_id=st.session_state.user["id"],
            )
            if result:
                st.success(result.message)
                st.rerun()
            else:
                st.error(result.message)


def _render_client_overview_tab(client_id, client_user, readiness):
    from spg.services_refactor.planning import get_workout_history

    data = get_measurements(client_id)

    insight_col1, insight_col2 = st.columns([1.2, 1])
    with insight_col1:
        glass_panel(
            "Lectura rápida del cliente",
            readiness["summary_lines"],
            accent=readiness["accent"],
        )
    with insight_col2:
        glass_panel(
            "Siguiente foco operativo",
            (readiness["priority_lines"] or readiness["win_lines"])[:3],
            accent=readiness["accent"],
        )

    if client_user and client_user.get("password_reset_required"):
        st.warning("Este cliente tiene una contraseña temporal pendiente de actualización.")

    if not data:
        st.info("Este cliente todavía no tiene mediciones registradas.")
    else:
        import pandas as pd
        import plotly.express as px

        df = pd.DataFrame(data)
        df["date"] = pd.to_datetime(df["date"])

        fig = px.line(
            df,
            x="date",
            y="weight",
            title="Evolución del peso",
            markers=True,
            template="plotly_dark",
        )
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")

        st.markdown("##### Registro de mediciones")
        render_dataframe(df.sort_values("date", ascending=False), width="stretch", hide_index=True)

    st.markdown("##### Últimos entrenamientos")
    sessions = get_workout_history(client_id, limit=5)
    if not sessions:
        st.info("Sin entrenamientos registrados.")
    else:
        for session in sessions:
            with st.expander(f"{session['date'][:10]} · {session['name']}"):
                if session["logs"]:
                    for log in session["logs"]:
                        st.write(
                            f"Serie {log['set_number']} — **{log['exercise_name']}**: {log['reps']} reps @ {log['weight']} kg"
                        )
                else:
                    st.caption("Sin series registradas.")


def _render_client_lifestyle_tab(client_id):
    from spg.services_refactor.checkins import (
        COACH_FOCUS_LABELS,
        get_checkin_summary,
        get_recent_checkins,
        review_weekly_checkin,
    )
    from spg.services_refactor.habits import get_habit_summary, get_recent_habits
    from spg.services_refactor.nutrition import get_nutrition_history, get_nutrition_summary, review_nutrition_log

    st.markdown("##### Seguimiento nutricional")
    nutrition_summary = get_nutrition_summary(client_id, days=7)
    render_metric_cards(
        [
            {"label": "Check-ins", "value": nutrition_summary["entry_count"], "color": "#c0e22a"},
            {"label": "Adherencia", "value": _format_metric_value(nutrition_summary["avg_adherence"], 1), "unit": "/5", "color": "#1af0a0"},
            {"label": "Agua", "value": _format_metric_value(nutrition_summary["avg_water_liters"], 1), "unit": "L", "color": "#6fe3ff"},
            {"label": "Pendientes", "value": nutrition_summary["pending_reviews"], "color": "#ff8a4c"},
        ],
        wrap_at=4,
    )
    st.caption("Los check-ins muestran contexto, adherencia y quedan listos para feedback directo del entrenador.")

    nutrition_logs = get_nutrition_history(client_id, limit=5)
    if not nutrition_logs:
        st.info("Sin check-ins nutricionales todavía.")
    else:
        for entry in nutrition_logs:
            snapshot = build_nutrition_entry_snapshot(entry)
            with st.expander(
                f"{snapshot['headline']} · {snapshot['status_label']}",
                expanded=entry.get("needs_review", False),
            ):
                glass_panel(
                    "Auto-reporte del cliente",
                    snapshot["detail_lines"],
                    accent="#6fe3ff",
                )
                if snapshot["feedback_lines"]:
                    glass_panel(
                        "Feedback actual del coach",
                        snapshot["feedback_lines"],
                        accent="#ff8a4c",
                    )
                else:
                    st.caption("Todavía no tiene feedback del coach.")

                with st.form(f"nutrition_review_form_{entry['id']}"):
                    coach_comment = st.text_area(
                        "Comentario del coach",
                        value=entry.get("coach_comment") or "",
                        placeholder="Ej: ajustamos proteína y simplificamos cenas esta semana.",
                        height=140,
                        key=f"nutrition_comment_{entry['id']}",
                    )
                    if st.form_submit_button("Guardar feedback", width="stretch", type="primary"):
                        if not coach_comment.strip():
                            st.error("Escribe un comentario antes de guardar el feedback.")
                        elif review_nutrition_log(entry["id"], st.session_state.user["id"], coach_comment):
                            st.success("Feedback nutricional guardado.")
                            st.rerun()
                        else:
                            st.error("No se ha podido guardar el feedback nutricional.")

    st.markdown("##### Check-ins semanales")
    recent_checkins = get_recent_checkins(client_id, limit=6, coach_id=st.session_state.user["id"])
    checkin_summary = get_checkin_summary(client_id, limit=6, coach_id=st.session_state.user["id"])
    if not recent_checkins:
        st.info("El cliente todavía no ha enviado check-ins semanales.")
    else:
        ck_col1, ck_col2, ck_col3, ck_col4 = st.columns(4)
        with ck_col1:
            metric_card("Semanas", checkin_summary["count"], color="#c0e22a")
        with ck_col2:
            metric_card("Energía", _format_metric_value(checkin_summary["avg_energy"], 1), unit="/5", color="#ff8a4c")
        with ck_col3:
            metric_card("Entreno", _format_metric_value(checkin_summary["avg_training"], 1), unit="/5", color="#1af0a0")
        with ck_col4:
            metric_card("Pendientes", checkin_summary["pending_reviews"], color="#ffb347")

        for index, item in enumerate(recent_checkins):
            status_label = "Pendiente de revisar" if item.get("needs_review") else "Revisado"
            attention_label = "Atención" if item.get("needs_attention") else "Estable"
            with st.expander(
                f"{_format_week_range(item.get('week_start'))} · {status_label} · {attention_label}",
                expanded=index == 0,
            ):
                info_col1, info_col2 = st.columns([1.15, 1])
                with info_col1:
                    glass_panel(
                        "Auto-reporte del cliente",
                        [
                            f"Energía {item.get('energy_level', 'N/D')}/5",
                            f"Entreno {item.get('adherence_training', 'N/D')}/5",
                            f"Nutrición {item.get('adherence_nutrition', 'N/D')}/5",
                            f"Estrés {item.get('stress_level', 'N/D')}/5",
                            f"Sueño {item.get('sleep_hours', 'N/D')} h",
                            f"Nota: {item['notes']}" if item.get("notes") else "Sin nota adicional.",
                        ],
                        accent="#6fe3ff",
                    )
                    if item.get("has_feedback"):
                        glass_panel(
                            "Feedback actual del coach",
                            [
                                f"Enfoque: {item.get('coach_focus_label', 'Mantener rumbo')}",
                                item.get("coach_comment") or "Sin comentario",
                                f"Revisado: {str(item.get('reviewed_at') or '')[:16]}" if item.get("reviewed_at") else "Sin revisar todavía",
                            ],
                            accent=_checkin_focus_accent(item.get("coach_focus")),
                        )
                with info_col2:
                    if item.get("needs_attention"):
                        st.warning("Este check-in muestra baja adherencia, baja energía o estrés alto.")
                    elif item.get("needs_review"):
                        st.info("El cliente espera revisión en esta semana.")
                    else:
                        st.success("Check-in revisado y al día.")

                    with st.form(f"review_checkin_form_{item['id']}"):
                        coach_focus = st.selectbox(
                            "Enfoque de respuesta",
                            options=list(COACH_FOCUS_LABELS.keys()),
                            index=list(COACH_FOCUS_LABELS.keys()).index(item.get("coach_focus", "maintain")),
                            format_func=lambda value: COACH_FOCUS_LABELS[value],
                            key=f"coach_focus_{item['id']}",
                        )
                        coach_comment = st.text_area(
                            "Feedback del coach",
                            value=item.get("coach_comment") or "",
                            placeholder="Ej: bajamos carga esta semana y priorizamos sueño + adherencia básica.",
                            height=140,
                            key=f"coach_comment_{item['id']}",
                        )
                        if st.form_submit_button("Guardar feedback", width="stretch", type="primary"):
                            ok, message = review_weekly_checkin(
                                item["id"],
                                st.session_state.user["id"],
                                coach_comment,
                                coach_focus=coach_focus,
                            )
                            if ok:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)

    st.markdown("##### Hábitos diarios")
    habit_summary = get_habit_summary(client_id, days=7, coach_id=st.session_state.user["id"])
    recent_habits = get_recent_habits(client_id, limit=6, coach_id=st.session_state.user["id"])
    if not recent_habits:
        st.info("El cliente todavía no ha registrado hábitos diarios.")
    else:
        hb_col1, hb_col2, hb_col3, hb_col4 = st.columns(4)
        with hb_col1:
            metric_card("Días 7d", habit_summary["logged_days"], color="#c0e22a")
        with hb_col2:
            metric_card("Media", _format_metric_value(habit_summary["avg_score"], 1), unit="/5", color="#1af0a0")
        with hb_col3:
            metric_card("Mejor día", habit_summary["best_score"], unit="/5", color="#6fe3ff")
        with hb_col4:
            metric_card("Días flojos", habit_summary["low_days"], color="#ff8a4c")

        latest_habit = recent_habits[0]
        habits_detail_col1, habits_detail_col2 = st.columns([1.15, 1])
        with habits_detail_col1:
            glass_panel(
                f"Último checklist · {latest_habit['habit_date']}",
                _build_habit_panel_lines(latest_habit),
                accent="#1af0a0" if latest_habit["score"] >= 4 else "#ff8a4c",
            )
        with habits_detail_col2:
            import pandas as pd

            habits_df = pd.DataFrame(recent_habits)
            habits_df["completed"] = habits_df["completed_labels"].apply(lambda values: ", ".join(values))
            habits_df["missing"] = habits_df["missing_labels"].apply(lambda values: ", ".join(values))
            render_dataframe(
                habits_df[["habit_date", "score", "completed", "missing", "notes"]],
                width="stretch",
                hide_index=True,
                column_config={
                    "habit_date": st.column_config.TextColumn("Fecha"),
                    "score": st.column_config.NumberColumn("Score", format="%d/5"),
                    "completed": st.column_config.TextColumn("Completado"),
                    "missing": st.column_config.TextColumn("Pendiente"),
                    "notes": st.column_config.TextColumn("Notas"),
                },
            )


def _render_client_dossier_followup_tab(client_id, client_name):
    st.markdown("##### Expediente del cliente")
    dossier_tabs = st.tabs(["Resumen ejecutivo", "Notas internas"])

    with dossier_tabs[0]:
        dossier = get_client_dossier_data(st.session_state.user["id"], client_id)
        if not dossier:
            st.error("No se ha podido cargar el expediente de este cliente.")
            return
        counts = dossier["counts"]
        latest_measurement = dossier["latest_measurement"] or {}
        followup_summary = dossier["followup_summary"]
        body_metrics = dossier["body_metrics"]
        col_d1, col_d2, col_d3, col_d4, col_d5 = st.columns(5)
        with col_d1:
            metric_card("Mediciones", counts.get("measurement_count", 0), color="#c0e22a")
        with col_d2:
            metric_card("Entrenamientos", counts.get("workout_count", 0), color="#9fc7ff")
        with col_d3:
            metric_card("Nutricion", counts.get("nutrition_count", 0), color="#1af0a0")
        with col_d4:
            metric_card("Notas internas", counts.get("note_count", 0), color="#d8b4ff")
        with col_d5:
            metric_card("Seguimientos abiertos", followup_summary.get("open_count", 0), color="#ff7a59")

        summary_markdown = build_client_summary_markdown(st.session_state.user["id"], client_id)
        if latest_measurement:
            st.caption(
                "Ultima medicion: "
                f"{latest_measurement.get('date', 'N/D')} · "
                f"{latest_measurement.get('weight', 'N/D')} kg · "
                f"{latest_measurement.get('fat_pct', 'N/D')} % grasa"
            )

        risk_col1, risk_col2, risk_col3 = st.columns(3)
        with risk_col1:
            metric_card("IMC", _format_metric_value(body_metrics["bmi"]), color="#1af0a0")
        with risk_col2:
            metric_card("ICC", _format_metric_value(body_metrics["whr"]), body_metrics["whr_risk"] or "Sin dato", color="#ffb347")
        with risk_col3:
            metric_card("ICE", _format_metric_value(body_metrics["whtr"]), body_metrics["whtr_status"] or "Sin dato", color="#6fe3ff")

        if dossier["parq_requires_clearance"]:
            st.warning("El PAR-Q del cliente contiene respuestas afirmativas. Conviene validar seguridad y progresión antes de subir carga.")
        elif body_metrics["has_central_risk"]:
            st.info("Las medidas centrales del cliente sugieren vigilar el riesgo cardiometabólico.")

        downloaded = st.download_button(
            "Descargar resumen del expediente",
            data=summary_markdown,
            file_name=_build_export_filename(client_name),
            mime="text/markdown",
            key=f"dossier_download_{client_id}",
        )
        if downloaded:
            register_client_summary_export(st.session_state.user["id"], client_id)
            st.success("Resumen preparado para descarga.")

        with st.expander("Previsualizar resumen", expanded=False):
            st.markdown(summary_markdown)

    with dossier_tabs[1]:
        with st.form(f"new_client_note_{client_id}"):
            ncol1, ncol2, ncol3 = st.columns([2, 1, 1])
            note_title = ncol1.text_input("Titulo")
            note_category = ncol2.selectbox(
                "Categoria",
                options=list(NOTE_CATEGORY_LABELS.keys()),
                format_func=lambda key: NOTE_CATEGORY_LABELS[key],
                key=f"note_category_{client_id}",
            )
            note_priority = ncol3.selectbox(
                "Prioridad",
                options=list(NOTE_PRIORITY_LABELS.keys()),
                format_func=lambda key: NOTE_PRIORITY_LABELS[key],
                key=f"note_priority_{client_id}",
            )
            note_content = st.text_area(
                "Contenido",
                placeholder="Observaciones internas, riesgos, decisiones y siguientes pasos.",
                height=140,
            )
            note_pinned = st.checkbox("Destacar nota", value=False)
            if st.form_submit_button("Guardar nota", width="stretch"):
                ok, message = add_client_note(
                    st.session_state.user["id"],
                    client_id,
                    note_title,
                    note_content,
                    category=note_category,
                    priority=note_priority,
                    is_pinned=note_pinned,
                )
                if ok:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

        show_archived_notes = st.toggle("Mostrar archivadas", key=f"show_archived_notes_{client_id}")
        notes = get_client_notes(
            st.session_state.user["id"],
            client_id,
            include_archived=show_archived_notes,
            limit=30,
        )
        if not notes:
            st.info("Todavia no hay notas internas para este cliente.")
        else:
            for note in notes:
                category_label = NOTE_CATEGORY_LABELS.get(note["category"], note["category"])
                priority_label = NOTE_PRIORITY_LABELS.get(note["priority"], note["priority"])
                pin_marker = " · destacada" if note["is_pinned"] else ""
                archive_marker = " · archivada" if note["is_archived"] else ""
                with st.expander(
                    f"{note['title']} · {category_label} · {priority_label}{pin_marker}{archive_marker}",
                    expanded=bool(note["is_pinned"]),
                ):
                    st.caption(
                        f"Creada {str(note['created_at'])[:16]} · Actualizada {str(note['updated_at'])[:16]}"
                    )
                    with st.form(f"edit_note_{note['id']}"):
                        edit_title = st.text_input("Titulo", value=note["title"])
                        edit_cols = st.columns(3)
                        edit_category = edit_cols[0].selectbox(
                            "Categoria",
                            options=list(NOTE_CATEGORY_LABELS.keys()),
                            index=list(NOTE_CATEGORY_LABELS.keys()).index(note["category"])
                            if note["category"] in NOTE_CATEGORY_LABELS
                            else 0,
                            format_func=lambda key: NOTE_CATEGORY_LABELS[key],
                            key=f"edit_note_category_{note['id']}",
                        )
                        edit_priority = edit_cols[1].selectbox(
                            "Prioridad",
                            options=list(NOTE_PRIORITY_LABELS.keys()),
                            index=list(NOTE_PRIORITY_LABELS.keys()).index(note["priority"])
                            if note["priority"] in NOTE_PRIORITY_LABELS
                            else 0,
                            format_func=lambda key: NOTE_PRIORITY_LABELS[key],
                            key=f"edit_note_priority_{note['id']}",
                        )
                        edit_pinned = edit_cols[2].checkbox(
                            "Destacada",
                            value=bool(note["is_pinned"]),
                            key=f"edit_note_pinned_{note['id']}",
                        )
                        edit_content = st.text_area("Contenido", value=note["content"], height=160)
                        save_note = st.form_submit_button("Guardar cambios", width="stretch")
                        if save_note:
                            ok, message = update_client_note(
                                note["id"],
                                st.session_state.user["id"],
                                edit_title,
                                edit_content,
                                category=edit_category,
                                priority=edit_priority,
                                is_pinned=edit_pinned,
                            )
                            if ok:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)

                    action_label = "Reactivar nota" if note["is_archived"] else "Archivar nota"
                    if st.button(action_label, key=f"archive_note_{note['id']}", width="stretch"):
                        ok, message = set_client_note_archived(
                            note["id"],
                            st.session_state.user["id"],
                            archived=not bool(note["is_archived"]),
                        )
                        if ok:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

    st.markdown("##### Seguimiento operativo")
    followup_tabs = st.tabs(["Pendientes", "Completados"])

    with followup_tabs[0]:
        with st.form(f"new_followup_{client_id}"):
            fcol1, fcol2 = st.columns([2, 1])
            followup_title = fcol1.text_input("Titulo del seguimiento")
            followup_due_date = fcol2.date_input("Fecha objetivo")
            fcol3, fcol4 = st.columns([1, 3])
            followup_priority = fcol3.selectbox(
                "Prioridad",
                options=list(FOLLOWUP_PRIORITY_LABELS.keys()),
                format_func=lambda key: FOLLOWUP_PRIORITY_LABELS[key],
                key=f"followup_priority_{client_id}",
            )
            followup_description = fcol4.text_area(
                "Descripcion",
                placeholder="Que hay que revisar, validar o desbloquear.",
                height=110,
            )
            if st.form_submit_button("Crear seguimiento", width="stretch"):
                ok, message = create_followup(
                    st.session_state.user["id"],
                    client_id,
                    followup_title,
                    followup_due_date,
                    description=followup_description,
                    priority=followup_priority,
                )
                if ok:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

        client_followup_summary = get_client_followup_summary(st.session_state.user["id"], client_id)
        st.caption(
            f"Abiertos: {client_followup_summary['open_count']} · "
            f"Vencidos: {client_followup_summary['overdue_count']} · "
            f"Proximo hito: {client_followup_summary.get('next_due_date') or 'N/D'}"
        )

        open_followups = get_client_followups(st.session_state.user["id"], client_id, include_completed=False, limit=30)
        if not open_followups:
            st.info("No hay seguimientos pendientes.")
        else:
            for followup in open_followups:
                priority_label = FOLLOWUP_PRIORITY_LABELS.get(followup["priority"], followup["priority"])
                overdue_label = " · vencido" if followup.get("is_overdue") else ""
                with st.expander(
                    f"{followup['title']} · {priority_label} · {followup['due_date']}{overdue_label}",
                    expanded=bool(followup.get("is_overdue")),
                ):
                    if followup.get("description"):
                        st.write(followup["description"])
                    st.caption(f"Creado {str(followup['created_at'])[:16]} · Actualizado {str(followup['updated_at'])[:16]}")
                    with st.form(f"edit_followup_{followup['id']}"):
                        efcol1, efcol2 = st.columns([2, 1])
                        edit_followup_title = efcol1.text_input("Titulo", value=followup["title"])
                        edit_followup_due_date = efcol2.date_input(
                            "Fecha objetivo",
                            value=_parse_iso_date(followup["due_date"]),
                            key=f"edit_followup_due_date_{followup['id']}",
                        )
                        efcol3, efcol4 = st.columns([1, 3])
                        edit_followup_priority = efcol3.selectbox(
                            "Prioridad",
                            options=list(FOLLOWUP_PRIORITY_LABELS.keys()),
                            index=list(FOLLOWUP_PRIORITY_LABELS.keys()).index(followup["priority"])
                            if followup["priority"] in FOLLOWUP_PRIORITY_LABELS
                            else 0,
                            format_func=lambda key: FOLLOWUP_PRIORITY_LABELS[key],
                            key=f"edit_followup_priority_{followup['id']}",
                        )
                        edit_followup_description = efcol4.text_area(
                            "Descripcion",
                            value=followup.get("description") or "",
                            height=110,
                            key=f"edit_followup_description_{followup['id']}",
                        )
                        save_followup = st.form_submit_button("Guardar seguimiento", width="stretch")
                        if save_followup:
                            ok, message = update_followup(
                                followup["id"],
                                st.session_state.user["id"],
                                edit_followup_title,
                                edit_followup_due_date,
                                description=edit_followup_description,
                                priority=edit_followup_priority,
                            )
                            if ok:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)

                    if st.button("Marcar completado", key=f"complete_followup_{followup['id']}", width="stretch"):
                        ok, message = set_followup_status(
                            followup["id"],
                            st.session_state.user["id"],
                            "completed",
                        )
                        if ok:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

    with followup_tabs[1]:
        completed_followups = [
            followup
            for followup in get_client_followups(st.session_state.user["id"], client_id, include_completed=True, limit=30)
            if followup["status"] == "completed"
        ]
        if not completed_followups:
            st.info("No hay seguimientos completados.")
        else:
            for followup in completed_followups:
                status_label = FOLLOWUP_STATUS_LABELS.get(followup["status"], followup["status"])
                with st.container(border=True):
                    st.write(f"**{followup['title']}** · {status_label}")
                    st.caption(
                        f"Objetivo {followup['due_date']} · Completado {str(followup.get('completed_at') or '')[:16]}"
                    )
                    if followup.get("description"):
                        st.write(followup["description"])
                    if st.button("Reabrir", key=f"reopen_followup_{followup['id']}", width="stretch"):
                        ok, message = set_followup_status(
                            followup["id"],
                            st.session_state.user["id"],
                            "open",
                        )
                        if ok:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

    st.markdown("##### Trazabilidad del cliente")
    audit_logs = get_client_audit_logs(client_id, limit=8)
    if not audit_logs:
        st.info("Sin eventos registrados todavía.")
    else:
        for entry in audit_logs:
            actor = entry.get("actor_name") or "Sistema"
            detail = entry.get("detail") or entry["action"]
            st.caption(f"{str(entry['created_at'])[:16]} · {actor}")
            st.write(detail)


def _render_client_plans_and_security_tab(client_id, client_user):
    from spg.services_refactor.planning import get_active_plan, save_plan
    from spg.services_refactor.templates import get_plan_template_content, get_plan_templates

    st.markdown("##### Asignar planes")
    plan_tabs = st.tabs(["Entrenamiento", "Nutrición"])
    client_goal = (client_user or {}).get("goal") or "el objetivo del cliente"

    with plan_tabs[0]:
        current_plan = get_active_plan(client_id, "workout")
        if current_plan:
            with st.expander("Ver plan actual"):
                st.markdown(current_plan["content"])

        workout_template_key = f"workout_template_{client_id}"
        workout_plan_key = f"workout_plan_content_{client_id}"
        workout_templates = get_plan_templates("workout")
        workout_options = {template["id"]: template for template in workout_templates}
        wtpl_col1, wtpl_col2 = st.columns([2, 1])
        selected_workout_template = wtpl_col1.selectbox(
            "Plantilla rápida",
            options=[""] + list(workout_options.keys()),
            format_func=lambda value: "Selecciona una plantilla" if not value else workout_options[value]["label"],
            key=workout_template_key,
        )
        if selected_workout_template:
            glass_panel(
                workout_options[selected_workout_template]["label"],
                [workout_options[selected_workout_template]["description"], f"Objetivo actual: {client_goal}"],
                accent="#c0e22a",
            )
        if wtpl_col2.button("Cargar plantilla", key=f"load_workout_template_{client_id}", width="stretch"):
            content = get_plan_template_content("workout", selected_workout_template, goal=client_goal)
            if content:
                st.session_state[workout_plan_key] = content
                st.success("Plantilla de entrenamiento cargada en el editor.")
            else:
                st.error("Selecciona una plantilla antes de cargarla.")

        _render_assisted_workout_builder(client_id, client_goal, workout_plan_key)
        _render_plan_history(client_id, "workout", workout_plan_key, "#c0e22a")

        new_plan_content = st.text_area(
            "Nuevo plan de entrenamiento (Markdown)",
            placeholder="Ej: # Rutina A\n- Sentadillas 3x10...",
            height=200,
            key=workout_plan_key,
        )
        if st.button("Guardar plan de entrenamiento", key=f"save_workout_plan_{client_id}", type="primary"):
            if new_plan_content.strip():
                result = save_plan(client_id, st.session_state.user["id"], "workout", new_plan_content.strip())
                if result:
                    st.success(result.message)
                    st.rerun()
                else:
                    st.error(result.message)
            else:
                st.error("El contenido del plan no puede estar vacío")

    with plan_tabs[1]:
        current_nutrition_plan = get_active_plan(client_id, "nutrition")
        if current_nutrition_plan:
            with st.expander("Ver plan nutricional actual"):
                st.markdown(current_nutrition_plan["content"])

        nutrition_template_key = f"nutrition_template_{client_id}"
        nutrition_plan_key = f"nutrition_plan_content_{client_id}"
        nutrition_templates = get_plan_templates("nutrition")
        nutrition_options = {template["id"]: template for template in nutrition_templates}
        ntpl_col1, ntpl_col2 = st.columns([2, 1])
        selected_nutrition_template = ntpl_col1.selectbox(
            "Plantilla rápida",
            options=[""] + list(nutrition_options.keys()),
            format_func=lambda value: "Selecciona una plantilla" if not value else nutrition_options[value]["label"],
            key=nutrition_template_key,
        )
        if selected_nutrition_template:
            glass_panel(
                nutrition_options[selected_nutrition_template]["label"],
                [nutrition_options[selected_nutrition_template]["description"], f"Objetivo actual: {client_goal}"],
                accent="#1af0a0",
            )
        if ntpl_col2.button("Cargar plantilla", key=f"load_nutrition_template_{client_id}", width="stretch"):
            content = get_plan_template_content("nutrition", selected_nutrition_template, goal=client_goal)
            if content:
                st.session_state[nutrition_plan_key] = content
                st.success("Plantilla nutricional cargada en el editor.")
            else:
                st.error("Selecciona una plantilla antes de cargarla.")

        _render_plan_history(client_id, "nutrition", nutrition_plan_key, "#1af0a0")

        new_nutrition_plan = st.text_area(
            "Nuevo plan de nutrición (Markdown)",
            placeholder="Ej: # Objetivo diario\n- 2200 kcal\n- 160 g proteína",
            height=200,
            key=nutrition_plan_key,
        )
        if st.button("Guardar plan de nutrición", key=f"save_nutrition_plan_{client_id}", type="primary"):
            if new_nutrition_plan.strip():
                result = save_plan(client_id, st.session_state.user["id"], "nutrition", new_nutrition_plan.strip())
                if result:
                    st.success(result.message)
                    st.rerun()
                else:
                    st.error(result.message)
            else:
                st.error("El contenido del plan no puede estar vacío")

    st.markdown("##### Seguridad de la cuenta")
    with st.form(f"reset_password_{client_id}"):
        temp_password = st.text_input(
            "Nueva contraseña temporal para el cliente",
            type="password",
            help="El cliente deberá cambiarla en su siguiente acceso.",
        )
        submitted = st.form_submit_button("Restablecer contraseña", width="stretch")
        if submitted:
            if not temp_password:
                st.error("Introduce una contraseña temporal.")
            else:
                result = set_temporary_password(
                    client_id,
                    temp_password,
                    actor_user_id=st.session_state.user["id"],
                    coach_id=st.session_state.user["id"],
                )
                if result:
                    st.success(f"{result.message} El cliente tendrá que actualizarla al iniciar sesión.")
                else:
                    st.error(result.message)


def _render_assessment_module(client_id, client_name, client_user):
    import pandas as pd

    from spg.services_refactor.assessments import (
        build_assessment_preview,
        build_assessment_summary_markdown,
        get_assessment_history,
        get_assessment_tracking_rows,
        get_latest_assessment,
        save_assessment,
    )

    st.markdown("#### Valoración física")

    latest_assessment = get_latest_assessment(client_id, coach_id=st.session_state.user["id"])
    assessment_history = get_assessment_history(client_id, coach_id=st.session_state.user["id"], limit=12)
    next_assessment_number = ((assessment_history[0]["assessment_number"] or 0) + 1) if assessment_history else 1

    if latest_assessment:
        render_metric_cards(
            [
                {"label": "Peso", "value": _format_metric_value(latest_assessment["metrics"].get("weight_kg"), 1), "unit": "kg", "color": "#c0e22a"},
                {"label": "IMC", "value": _format_metric_value(latest_assessment["metrics"].get("bmi"), 2), "color": "#1af0a0"},
                {"label": "% Grasa", "value": _format_metric_value(latest_assessment["metrics"].get("body_fat_pct_jp7"), 1), "unit": "%", "color": "#ffb347"},
                {"label": "VO2max", "value": _format_metric_value(latest_assessment["metrics"].get("vo2max_cooper"), 1), "color": "#6fe3ff"},
                {"label": "FC reposo", "value": latest_assessment["metrics"].get("resting_hr_bpm") or "N/D", "unit": "ppm", "color": "#ff8a4c"},
                {
                    "label": "ICC",
                    "value": _format_metric_value(latest_assessment["metrics"].get("whr"), 2),
                    "unit": latest_assessment["metric_details"].get("whr", {}).get("classification") or "",
                    "color": "#d8b4ff",
                },
            ],
            wrap_at=3,
        )

        summary_col1, summary_col2 = st.columns([1.1, 1])
        with summary_col1:
            glass_panel(
                "Última valoración",
                [
                    f"Fecha: {latest_assessment.get('assessed_at') or 'N/D'}",
                    f"Nº valoración: {latest_assessment.get('assessment_number') or 'N/D'}",
                    f"Objetivo: {latest_assessment.get('objective_main') or 'N/D'}",
                    f"Actividad habitual: {latest_assessment.get('habitual_activity') or 'N/D'}",
                    f"Próxima revisión: {latest_assessment.get('next_review_at') or 'N/D'}",
                ],
                accent="#6fe3ff",
            )
        with summary_col2:
            glass_panel(
                "Riesgos y contexto",
                [
                    f"Patologías/lesiones: {latest_assessment.get('pathologies') or 'Sin registrar'}",
                    f"Medicación: {latest_assessment.get('medications') or 'Sin registrar'}",
                    f"Nota: {latest_assessment.get('notes') or 'Sin observaciones'}",
                ],
                accent="#ff8a4c",
            )

        assessment_summary = build_assessment_summary_markdown(
            st.session_state.user["id"],
            client_id,
            assessment_id=latest_assessment["id"],
        )
        downloaded = st.download_button(
            "Descargar resumen de valoración",
            data=assessment_summary,
            file_name=_build_assessment_export_filename(client_name),
            mime="text/markdown",
            key=f"assessment_download_{client_id}",
        )
        if downloaded:
            st.success("Resumen de valoración preparado para descarga.")
    else:
        st.info("Todavía no hay valoraciones físicas registradas para este cliente.")

    assessment_tabs = st.tabs(["Nueva valoración PRO", "Histórico"])
    defaults = _build_assessment_defaults(client_user, latest_assessment)
    note_defaults = _split_assessment_notes(defaults.get("notes"))
    form_prefix = f"assessment_form_{client_id}"

    with assessment_tabs[0]:
        st.caption(
            "La nueva valoración mantiene el guardado real de la app, pero organiza la captura por bloques con resumen calculado en vivo."
        )

        step_tabs = st.tabs(
            [
                "1. Básicos",
                "2. Composición",
                "3. Cardio",
                "4. Funcional",
                "5. Fuerza",
                "6. Plan",
            ]
        )

        with step_tabs[0]:
            meta_col1, meta_col2, meta_col3 = st.columns([1, 1, 1.1])
            assessed_at = meta_col1.date_input(
                "Fecha de valoración",
                value=date.today(),
                key=f"{form_prefix}_assessed_at",
            )
            assessment_number = meta_col2.text_input(
                "Nº valoración",
                value=str(next_assessment_number),
                key=f"{form_prefix}_assessment_number",
            )
            sex_options = ["", "female", "male", "other"]
            sex_labels = {"": "Sin especificar", "female": "Femenino", "male": "Masculino", "other": "Otro"}
            default_sex = defaults.get("sex") if defaults.get("sex") in sex_options else ""
            sex = meta_col3.selectbox(
                "Sexo",
                options=sex_options,
                index=sex_options.index(default_sex),
                format_func=lambda value: sex_labels[value],
                key=f"{form_prefix}_sex",
            )

            meta_col4, meta_col5 = st.columns([1, 1])
            birth_date = meta_col4.text_input(
                "Fecha nacimiento",
                value=str(defaults.get("birth_date") or ""),
                placeholder="AAAA-MM-DD",
                key=f"{form_prefix}_birth_date",
            )
            next_review_at = meta_col5.text_input(
                "Fecha próx. rev.",
                value=str(defaults.get("next_review_at") or ""),
                placeholder="AAAA-MM-DD",
                key=f"{form_prefix}_next_review_at",
            )

            objective_main = st.text_input(
                "Objetivo principal",
                value=defaults.get("objective_main") or "",
                key=f"{form_prefix}_objective_main",
            )
            habitual_activity = st.text_input(
                "Actividad habitual",
                value=defaults.get("habitual_activity") or "",
                key=f"{form_prefix}_habitual_activity",
            )
            pathologies = st.text_area(
                "Patologías / lesiones",
                value=defaults.get("pathologies") or "",
                height=110,
                key=f"{form_prefix}_pathologies",
            )
            medications = st.text_area(
                "Medicación",
                value=defaults.get("medications") or "",
                height=110,
                key=f"{form_prefix}_medications",
            )

        with step_tabs[1]:
            st.markdown("###### Antropometría")
            composition_inputs = _render_assessment_input_grid(
                [
                    {"key": "weight_kg", "label": "Peso corporal (kg)", "placeholder": "78.4", "decimals": 1},
                    {"key": "height_cm", "label": "Talla (cm)", "placeholder": "176", "decimals": 1},
                    {"key": "waist_cm", "label": "Cintura (cm)", "placeholder": "84", "decimals": 1},
                    {"key": "hip_cm", "label": "Cadera (cm)", "placeholder": "98", "decimals": 1},
                ],
                defaults,
                form_prefix,
                columns=4,
            )

            st.markdown("###### Pliegues JP7")
            skinfold_inputs = _render_assessment_input_grid(
                [
                    {"key": "chest_mm", "label": "Pectoral (mm)", "placeholder": "12", "decimals": 1},
                    {"key": "triceps_mm", "label": "Tríceps (mm)", "placeholder": "14", "decimals": 1},
                    {"key": "suprailiac_mm", "label": "Suprailiaco (mm)", "placeholder": "16", "decimals": 1},
                    {"key": "abdominal_mm", "label": "Abdominal (mm)", "placeholder": "18", "decimals": 1},
                    {"key": "subscapular_mm", "label": "Subescapular (mm)", "placeholder": "11", "decimals": 1},
                    {"key": "midaxillary_mm", "label": "Axilar medio (mm)", "placeholder": "10", "decimals": 1},
                    {"key": "thigh_mm", "label": "Muslo medial (mm)", "placeholder": "20", "decimals": 1},
                ],
                defaults,
                form_prefix,
                columns=4,
            )

        with step_tabs[2]:
            cardio_inputs = _render_assessment_input_grid(
                [
                    {"key": "resting_hr_bpm", "label": "FC reposo (ppm)", "placeholder": "58", "decimals": 0},
                    {"key": "systolic_bp_mmhg", "label": "TA sistólica (mmHg)", "placeholder": "118", "decimals": 0},
                    {"key": "diastolic_bp_mmhg", "label": "TA diastólica (mmHg)", "placeholder": "72", "decimals": 0},
                ],
                defaults,
                form_prefix,
                columns=3,
            )
            st.caption("Las zonas de entrenamiento se calculan automáticamente a partir de FC reposo y FC máx teórica.")

        with step_tabs[3]:
            fitness_inputs = _render_assessment_input_grid(
                [
                    {"key": "push_ups_60_reps", "label": "Push-ups 60\"", "placeholder": "32", "decimals": 0},
                    {"key": "sit_and_reach_cm", "label": "Sit and Reach (cm)", "placeholder": "8", "decimals": 1},
                    {"key": "cooper_km", "label": "Test Cooper (km)", "placeholder": "2.45", "decimals": 2},
                    {"key": "step_test_3min_hr", "label": "Step Test 3 min (ppm)", "placeholder": "104", "decimals": 0},
                    {"key": "handgrip_right_kg", "label": "Handgrip dcho (kg)", "placeholder": "42", "decimals": 1},
                    {"key": "handgrip_left_kg", "label": "Handgrip izdo (kg)", "placeholder": "40", "decimals": 1},
                    {"key": "single_leg_balance_s", "label": "Equilibrio monopodal (s)", "placeholder": "31", "decimals": 1},
                    {"key": "y_balance_cm", "label": "Y-Balance Test (cm)", "placeholder": "88", "decimals": 1},
                ],
                defaults,
                form_prefix,
                columns=4,
            )

        with step_tabs[4]:
            strength_inputs = _render_assessment_input_grid(
                [
                    {"key": "squat_5rm_kg", "label": "Sentadilla 5RM (kg)", "placeholder": "90", "decimals": 1},
                    {"key": "bench_press_5rm_kg", "label": "Press banca 5RM (kg)", "placeholder": "65", "decimals": 1},
                    {"key": "lat_pulldown_5rm_kg", "label": "Jalón supino 5RM (kg)", "placeholder": "55", "decimals": 1},
                    {"key": "shoulder_press_5rm_kg", "label": "Press hombro 5RM (kg)", "placeholder": "35", "decimals": 1},
                ],
                defaults,
                form_prefix,
                columns=4,
            )
            st.caption("La estimación 1RM se calcula con Epley y se relaciona con el peso corporal cuando ese dato existe.")

        with step_tabs[5]:
            observations = st.text_area(
                "Observaciones clínicas / posturales",
                value=note_defaults["observations"],
                placeholder="Postura, asimetrías, tolerancia de carga, limitaciones o compensaciones.",
                height=120,
                key=f"{form_prefix}_notes_observations",
            )
            goals_col1, goals_col2 = st.columns(2)
            short_term = goals_col1.text_area(
                "Objetivos a corto plazo",
                value=note_defaults["short_term"],
                placeholder="Foco de las próximas 4-8 semanas.",
                height=120,
                key=f"{form_prefix}_notes_short_term",
            )
            long_term = goals_col2.text_area(
                "Objetivos a largo plazo",
                value=note_defaults["long_term"],
                placeholder="Meta de 3-6 meses.",
                height=120,
                key=f"{form_prefix}_notes_long_term",
            )
            action_plan = st.text_area(
                "Plan de acción y recomendaciones",
                value=note_defaults["action_plan"],
                placeholder="Frecuencia, progresión, prioridades técnicas y recordatorios de adherencia.",
                height=140,
                key=f"{form_prefix}_notes_action_plan",
            )

        notes = _compose_assessment_notes(observations, short_term, long_term, action_plan)
        payload = {
            "assessed_at": assessed_at.isoformat(),
            "assessment_number": assessment_number,
            "sex": sex,
            "birth_date": birth_date,
            "next_review_at": next_review_at,
            "objective_main": objective_main,
            "habitual_activity": habitual_activity,
            "pathologies": pathologies,
            "medications": medications,
            "notes": notes,
        }
        payload.update(composition_inputs)
        payload.update(skinfold_inputs)
        payload.update(cardio_inputs)
        payload.update(fitness_inputs)
        payload.update(strength_inputs)

        st.divider()
        st.markdown("##### Resumen en vivo")

        preview_result = build_assessment_preview(
            payload,
            physical_data=(client_user or {}).get("physical_data"),
        )
        preview_metrics = {}
        preview_classifications = {}
        preview_zones = {}
        preview_strength = {}
        if preview_result:
            preview_metrics = preview_result.data["metrics"]
            preview_classifications = preview_result.data["classifications"]
            preview_zones = preview_result.data["zones"]
            preview_strength = preview_result.data["strength"]
            render_metric_cards(
                [
                    {
                        "label": "IMC",
                        "value": _format_metric_text(preview_metrics.get("bmi"), 2),
                        "delta": preview_classifications.get("bmi") or "Sin clasificar",
                        "color": "#c0e22a",
                    },
                    {
                        "label": "% Grasa",
                        "value": _format_metric_text(preview_metrics.get("body_fat_pct_jp7"), 1),
                        "unit": "%",
                        "delta": preview_classifications.get("body_fat_pct_jp7") or "JP7",
                        "color": "#ffb347",
                    },
                    {
                        "label": "VO2max",
                        "value": _format_metric_text(preview_metrics.get("vo2max_cooper"), 1),
                        "delta": preview_classifications.get("vo2max_cooper") or "Sin dato",
                        "color": "#6fe3ff",
                    },
                    {
                        "label": "FC reposo",
                        "value": _format_metric_text(preview_metrics.get("resting_hr_bpm"), 0),
                        "unit": "ppm",
                        "delta": preview_classifications.get("resting_hr_bpm") or "Sin dato",
                        "color": "#ff8a4c",
                    },
                ],
                wrap_at=4,
            )

            summary_col1, summary_col2 = st.columns([1.05, 1])
            with summary_col1:
                composition_lines = [
                    f"Peso: {_format_metric_text(preview_metrics.get('weight_kg'), 1, ' kg')}",
                    f"Talla: {_format_metric_text(preview_metrics.get('height_cm'), 1, ' cm')}",
                    f"ICC: {_format_metric_text(preview_metrics.get('whr'), 2)} · {preview_classifications.get('whr') or 'Sin dato'}",
                    f"ICE: {_format_metric_text(preview_metrics.get('whtr'), 2)} · {preview_classifications.get('whtr') or 'Sin dato'}",
                    f"Masa grasa: {_format_metric_text(preview_metrics.get('fat_mass_kg'), 1, ' kg')}",
                    f"Masa magra: {_format_metric_text(preview_metrics.get('lean_mass_kg'), 1, ' kg')}",
                    f"Σ 7 pliegues: {_format_metric_text(preview_metrics.get('jp7_sum_mm'), 1, ' mm')}",
                ]
                glass_panel("Composición corporal", composition_lines, accent="#c0e22a")
            with summary_col2:
                cardio_lines = [
                    f"FC máx teórica: {_format_metric_text(preview_metrics.get('hr_max_theoretical'), 0, ' ppm')}",
                    f"Reserva FC: {_format_metric_text(preview_metrics.get('heart_rate_reserve'), 0, ' ppm')}",
                    (
                        "Tensión arterial: "
                        f"{_format_metric_text(preview_metrics.get('systolic_bp_mmhg'), 0)}/"
                        f"{_format_metric_text(preview_metrics.get('diastolic_bp_mmhg'), 0)} mmHg"
                        f" · {preview_classifications.get('blood_pressure') or 'Sin dato'}"
                    ),
                ]
                for zone_key in ("z1", "z2", "z3", "z4"):
                    zone = preview_zones.get(zone_key)
                    if zone:
                        cardio_lines.append(
                            f"{zone_key.upper()} {zone['label']}: {zone['low']}-{zone['high']} ppm"
                        )
                glass_panel("Cardio y zonas", cardio_lines, accent="#ff8a4c")

            fitness_col1, fitness_col2 = st.columns([1, 1])
            with fitness_col1:
                fitness_lines = [
                    f"Push-ups 60\": {_format_metric_text(preview_metrics.get('push_ups_60_reps'), 0)} · {preview_classifications.get('push_ups_60_reps') or 'Sin dato'}",
                    f"Sit and Reach: {_format_metric_text(preview_metrics.get('sit_and_reach_cm'), 1, ' cm')} · {preview_classifications.get('sit_and_reach_cm') or 'Sin dato'}",
                    f"Cooper: {_format_metric_text(preview_metrics.get('cooper_km'), 2, ' km')}",
                    f"Step Test: {_format_metric_text(preview_metrics.get('step_test_3min_hr'), 0, ' ppm')}",
                    f"Handgrip dcho: {_format_metric_text(preview_metrics.get('handgrip_right_kg'), 1, ' kg')}",
                    f"Handgrip izdo: {_format_metric_text(preview_metrics.get('handgrip_left_kg'), 1, ' kg')}",
                    f"Equilibrio monopodal: {_format_metric_text(preview_metrics.get('single_leg_balance_s'), 1, ' s')}",
                    f"Y-Balance: {_format_metric_text(preview_metrics.get('y_balance_cm'), 1, ' cm')}",
                ]
                glass_panel("Condición física", fitness_lines, accent="#6fe3ff")
            with fitness_col2:
                strength_lines = []
                labels = {
                    "squat": "Sentadilla",
                    "bench_press": "Press banca",
                    "lat_pulldown": "Jalón supino",
                    "shoulder_press": "Press hombro",
                }
                for key, label in labels.items():
                    block = preview_strength.get(key) or {}
                    strength_lines.append(
                        f"{label}: 5RM {_format_metric_text(block.get('five_rm'), 1, ' kg')} · "
                        f"1RM {_format_metric_text(block.get('one_rm'), 1, ' kg')} · "
                        f"Ratio {_format_metric_text(block.get('ratio_bodyweight'), 2)} x PC"
                    )
                glass_panel("Fuerza estimada", strength_lines, accent="#1af0a0")
        else:
            st.warning(preview_result.message)

        action_col1, action_col2 = st.columns([1.2, 1])
        if action_col1.button(
            "Guardar valoración",
            key=f"{form_prefix}_save",
            type="primary",
            width="stretch",
        ):
            result = save_assessment(st.session_state.user["id"], client_id, payload)
            if result:
                _reset_assessment_form_state(client_id)
                st.success(result.message)
                st.rerun()
            else:
                st.error(result.message)
        if action_col2.button(
            "Limpiar formulario",
            key=f"{form_prefix}_reset",
            width="stretch",
        ):
            _reset_assessment_form_state(client_id)
            st.rerun()

    with assessment_tabs[1]:
        tracking_rows = get_assessment_tracking_rows(client_id, coach_id=st.session_state.user["id"], limit=12)
        if not tracking_rows:
            st.info("Todavía no hay histórico de valoración.")
        else:
            import plotly.express as px

            latest_row = tracking_rows[0]
            render_metric_cards(
                [
                    {"label": "Valoraciones", "value": len(tracking_rows), "color": "#c0e22a"},
                    {
                        "label": "Último peso",
                        "value": _format_metric_text(latest_row.get("Peso (kg)"), 1),
                        "unit": "kg",
                        "color": "#6fe3ff",
                    },
                    {
                        "label": "% Grasa",
                        "value": _format_metric_text(latest_row.get("% Grasa"), 1),
                        "unit": "%",
                        "color": "#ffb347",
                    },
                    {
                        "label": "VO2max",
                        "value": _format_metric_text(latest_row.get("VO2max"), 1),
                        "color": "#1af0a0",
                    },
                ],
                wrap_at=4,
            )

            tracking_df = pd.DataFrame(tracking_rows)
            tracking_df["Fecha_sort"] = pd.to_datetime(tracking_df["Fecha"])
            chart_df = tracking_df.sort_values("Fecha_sort", ascending=True).copy()
            trend_options = {
                "Peso corporal": "Peso (kg)",
                "% Grasa": "% Grasa",
                "VO2max": "VO2max",
                "FC reposo": "FC reposo",
                "IMC": "IMC",
                "Cooper": "Cooper (km)",
                "Sit & Reach": "Sit & Reach",
            }
            available_trends = {
                label: column
                for label, column in trend_options.items()
                if column in chart_df.columns and chart_df[column].notna().any()
            }
            if available_trends:
                trend_choice = st.selectbox(
                    "Tendencia principal",
                    options=list(available_trends.keys()),
                    key=f"assessment_history_metric_{client_id}",
                )
                selected_column = available_trends[trend_choice]
                fig = px.line(
                    chart_df,
                    x="Fecha_sort",
                    y=selected_column,
                    markers=True,
                    template="plotly_dark",
                    title=f"Evolución · {trend_choice}",
                )
                fig.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis_title="Fecha",
                    yaxis_title=trend_choice,
                    margin=dict(l=20, r=20, t=50, b=20),
                )
                st.plotly_chart(fig, width="stretch")

            tracking_df = tracking_df.sort_values("Fecha_sort", ascending=False).drop(columns=["Fecha_sort"])
            render_dataframe(tracking_df, width="stretch", hide_index=True)

            for item in assessment_history:
                with st.expander(
                    f"{item.get('assessed_at') or 'N/D'} · Valoración #{item.get('assessment_number') or 'N/D'}",
                    expanded=False,
                ):
                    detail_col1, detail_col2 = st.columns([1.05, 1])
                    with detail_col1:
                        glass_panel(
                            "Contexto",
                            [
                                f"Sexo: {item.get('sex_label') or 'Sin especificar'}",
                                f"Edad: {item.get('age_years') or 'N/D'} años",
                                f"Objetivo: {item.get('objective_main') or 'N/D'}",
                                f"Actividad habitual: {item.get('habitual_activity') or 'N/D'}",
                                f"Próxima revisión: {item.get('next_review_at') or 'N/D'}",
                            ],
                            accent="#6fe3ff",
                        )
                        if item.get("notes"):
                            st.code(item["notes"])
                    with detail_col2:
                        glass_panel(
                            "Composición y rendimiento",
                            [
                                f"Peso: {_format_metric_value(item['metrics'].get('weight_kg'), 1)} kg",
                                f"IMC: {_format_metric_value(item['metrics'].get('bmi'), 2)}",
                                f"% Grasa: {_format_metric_value(item['metrics'].get('body_fat_pct_jp7'), 1)} %",
                                f"VO2max: {_format_metric_value(item['metrics'].get('vo2max_cooper'), 1)}",
                                f"FC reposo: {item['metrics'].get('resting_hr_bpm') or 'N/D'} ppm",
                                f"ICC: {_format_metric_value(item['metrics'].get('whr'), 2)}",
                            ],
                            accent="#c0e22a",
                        )

                    grouped = item.get("grouped_results", {})
                    for section_key in ("skinfolds", "cardio", "fitness", "strength"):
                        rows = grouped.get(section_key) or []
                        if not rows:
                            continue
                        section_lines = []
                        for current in rows:
                            value = current["value"]
                            if value is None:
                                continue
                            if isinstance(value, float):
                                value_text = _format_metric_value(value, 2).rstrip("0").rstrip(".")
                            else:
                                value_text = str(value)
                            if current.get("unit"):
                                value_text = f"{value_text} {current['unit']}".strip()
                            if current.get("classification"):
                                value_text = f"{value_text} · {current['classification']}"
                            section_lines.append(f"{current['metric_label']}: {value_text}")
                        if section_lines:
                            glass_panel(
                                {
                                    "skinfolds": "Pliegues",
                                    "cardio": "Cardiovascular",
                                    "fitness": "Condición física",
                                    "strength": "Fuerza",
                                }.get(section_key, section_key.title()),
                                section_lines,
                                accent="#ff8a4c" if section_key == "cardio" else "#1af0a0",
                            )


def _render_assisted_workout_builder(client_id, client_goal, editor_key):
    from spg.services_refactor.library import get_exercises
    from spg.services_refactor.plan_builder import build_workout_plan_draft

    with st.expander("Editor asistido", expanded=False):
        st.caption("Genera un borrador claro desde la librería y luego ajusta el Markdown solo si hace falta.")

        exercises = get_exercises()
        if not exercises:
            empty_state(
                "Sin ejercicios en la librería",
                "Añade ejercicios primero para poder construir un borrador asistido.",
            )
            return

        builder_prefix = f"workout_builder_{client_id}"
        exercise_options = {exercise["id"]: exercise for exercise in exercises}
        exercise_ids = list(exercise_options.keys())
        st.caption(f"Librería disponible para el editor: {len(exercise_ids)} ejercicios.")

        setup_col1, setup_col2 = st.columns([1, 2])
        session_count = setup_col1.selectbox(
            "Sesiones por semana",
            options=[1, 2, 3, 4, 5],
            index=2,
            key=f"{builder_prefix}_session_count",
        )
        plan_title = setup_col2.text_input(
            "Título del plan",
            key=f"{builder_prefix}_plan_title",
            placeholder="Ej: Plan de entrenamiento personalizado",
        )
        include_base_guidelines = st.checkbox(
            "Añadir indicaciones base",
            value=True,
            key=f"{builder_prefix}_include_guidelines",
        )
        general_notes = st.text_area(
            "Indicaciones extra",
            key=f"{builder_prefix}_general_notes",
            placeholder="Ej: priorizar técnica, dejar 1-2 repeticiones en reserva, caminar más en días de descanso",
            height=80,
        )

        session_payloads = []
        for session_index in range(session_count):
            with st.container(border=True):
                session_col1, session_col2 = st.columns([2, 1.2])
                session_title = session_col1.text_input(
                    f"Sesión {session_index + 1}",
                    value=f"Día {session_index + 1}",
                    key=f"{builder_prefix}_title_{session_index}",
                )
                session_focus = session_col2.text_input(
                    f"Foco {session_index + 1}",
                    key=f"{builder_prefix}_focus_{session_index}",
                    placeholder="Ej: Full body, torso o recuperación",
                )

                header_cols = st.columns([2.2, 1.1, 0.9, 1.4])
                header_cols[0].caption("Ejercicio")
                header_cols[1].caption("Series x reps")
                header_cols[2].caption("Descanso")
                header_cols[3].caption("Nota")

                exercises_payload = []
                for row_index in range(4):
                    row_cols = st.columns([2.2, 1.1, 0.9, 1.4])
                    selected_exercise_id = row_cols[0].selectbox(
                        f"Ejercicio {session_index + 1}-{row_index + 1}",
                        options=[""] + exercise_ids,
                        format_func=lambda value, options=exercise_options: (
                            "Selecciona ejercicio"
                            if not value
                            else _format_exercise_option_label(options[value])
                        ),
                        key=f"{builder_prefix}_exercise_{session_index}_{row_index}",
                        label_visibility="collapsed",
                    )
                    prescription = row_cols[1].text_input(
                        f"Series x reps {session_index + 1}-{row_index + 1}",
                        key=f"{builder_prefix}_prescription_{session_index}_{row_index}",
                        placeholder="4x8",
                        label_visibility="collapsed",
                    )
                    rest_seconds = row_cols[2].number_input(
                        f"Descanso {session_index + 1}-{row_index + 1}",
                        min_value=0,
                        max_value=300,
                        value=0,
                        step=15,
                        key=f"{builder_prefix}_rest_{session_index}_{row_index}",
                        label_visibility="collapsed",
                    )
                    notes = row_cols[3].text_input(
                        f"Nota {session_index + 1}-{row_index + 1}",
                        key=f"{builder_prefix}_notes_{session_index}_{row_index}",
                        placeholder="Opcional",
                        label_visibility="collapsed",
                    )
                    if selected_exercise_id:
                        exercise = exercise_options[selected_exercise_id]
                        exercises_payload.append(
                            {
                                "name": exercise["name"],
                                "prescription": prescription,
                                "rest_seconds": rest_seconds,
                                "notes": notes,
                            }
                        )

                session_payloads.append(
                    {
                        "title": session_title,
                        "focus": session_focus,
                        "exercises": exercises_payload,
                    }
                )

        if st.button("Generar borrador en el editor", key=f"{builder_prefix}_generate", width="stretch"):
            content = build_workout_plan_draft(
                goal=client_goal,
                plan_title=plan_title,
                sessions=session_payloads,
                general_notes=general_notes,
                include_base_guidelines=include_base_guidelines,
            )
            if not content:
                st.error("Añade al menos un ejercicio para generar el borrador.")
            else:
                st.session_state[editor_key] = content
                st.success("Borrador generado en el editor de entrenamiento.")
                st.rerun()


def _render_plan_history(client_id, plan_type, editor_key, accent):
    from spg.services_refactor.planning import get_plan_history, restore_plan

    history = get_plan_history(client_id, plan_type, limit=6)
    if not history:
        return

    with st.expander("Historial de versiones", expanded=False):
        for item in history:
            with st.container(border=True):
                badge_col1, badge_col2, badge_col3 = st.columns([1, 1, 3])
                with badge_col1:
                    info_pill("Estado", "Activo" if item["is_active"] else "Histórico", tone="highlight")
                with badge_col2:
                    if item.get("is_restored"):
                        info_pill("Origen", f"#{item['source_plan_id']}")
                with badge_col3:
                    st.caption(f"Versión #{item['id']} · {str(item['created_at'])[:16]}")

                glass_panel(
                    f"Plan {plan_type}",
                    _extract_plan_preview_lines(item.get("content")),
                    accent=accent,
                )
                action_col1, action_col2 = st.columns(2)
                if action_col1.button("Cargar en editor", key=f"load_plan_history_{plan_type}_{item['id']}", width="stretch"):
                    st.session_state[editor_key] = item.get("content") or ""
                    st.rerun()
                if not item["is_active"]:
                    if action_col2.button("Restaurar versión", key=f"restore_plan_{plan_type}_{item['id']}", width="stretch"):
                        result = restore_plan(item["id"], st.session_state.user["id"])
                        if result:
                            st.success(result.message)
                            st.rerun()
                        else:
                            st.error(result.message)


def _client_matches_filters(client, search_term, action_filter, focus_filter, access_filter):
    haystack = (
        f"{client.get('full_name', '')} "
        f"{client.get('email', '')} "
        f"{client.get('goal', '')} "
        f"{client.get('operational_state_label', '')} "
        f"{client.get('focus_label', '')} "
        f"{client.get('readiness_status', '')}"
    ).lower()
    if search_term and search_term not in haystack:
        return False

    password_reset_required = bool(client.get("password_reset_required"))
    if action_filter != "Todos" and client.get("operational_state_label") != action_filter:
        return False
    if focus_filter != "Todos" and client.get("focus_label") != focus_filter:
        return False

    if access_filter == "Pendiente de acceso" and not password_reset_required:
        return False
    if access_filter == "Operativo" and password_reset_required:
        return False

    return True


def _sort_clients(clients, sort_by):
    if sort_by == "Prioridad operativa":
        return sorted(
            clients,
            key=lambda client: (
                -(client.get("queue_score", 0) or 0),
                client["full_name"].lower(),
            ),
        )
    if sort_by == "Readiness más bajo":
        return sorted(
            clients,
            key=lambda client: (
                client.get("readiness_score") if client.get("readiness_score") is not None else 999,
                -(client.get("queue_score", 0) or 0),
                client["full_name"].lower(),
            ),
        )
    if sort_by == "Más seguimientos":
        return sorted(
            clients,
            key=lambda client: (
                -(client.get("overdue_followups", 0) or 0),
                -(client.get("open_followups", 0) or 0),
                client["full_name"].lower(),
            ),
        )
    if sort_by == "Pendientes de acceso":
        return sorted(
            clients,
            key=lambda client: (
                not bool(client.get("password_reset_required")),
                client["full_name"].lower(),
            ),
        )
    return sorted(clients, key=lambda client: client["full_name"].lower())


def _show_overview():
    from spg.services_refactor.checkins import get_coach_checkin_review_summary, get_pending_checkin_reviews
    from spg.services_refactor.habits import get_coach_habit_support_list
    from spg.services_refactor.insights import build_coach_operational_roster, get_coach_operational_summary
    from spg.services_refactor.nutrition import get_coach_nutrition_review_summary, get_pending_nutrition_reviews

    coach_id = st.session_state.user["id"]
    render_page_header("Panel del Entrenador", f"Bienvenido, {st.session_state.user['full_name']}", icon="dashboard")

    stats = get_coach_dashboard_stats(coach_id)
    followup_stats = get_coach_followup_summary(coach_id)
    checkin_review_summary = get_coach_checkin_review_summary(coach_id)
    operational_summary = get_coach_operational_summary(coach_id)
    render_metric_cards(
        [
            {"label": "Clientes Activos", "value": stats["active_clients"], "color": "#c0e22a", "icon": "group"},
            {"label": "En atención", "value": operational_summary["attention_clients"], "color": "#ff8a4c", "icon": "monitoring"},
            {"label": "Mensajes", "value": stats["unread_messages"], "delta": "Sin leer", "color": "#1af0a0", "icon": "forum"},
            {"label": "Seguimientos Vencidos", "value": followup_stats["overdue_count"], "color": "#ff7a59", "icon": "edit_note"},
            {"label": "Check-ins por revisar", "value": checkin_review_summary["pending_reviews"], "color": "#ffb347", "icon": "checklist"},
        ],
        wrap_at=5,
    )

    st.divider()
    st.markdown("### Clientes prioritarios")
    priority_feed = build_coach_operational_roster(coach_id, limit=6)
    if not priority_feed:
        st.info("No hay clientes que requieran atención prioritaria ahora mismo.")
    else:
        st.caption(
            f"Atención: {operational_summary['attention_clients']} · "
            f"Pendientes de revisión: {operational_summary['review_clients']} · "
            f"Acceso pendiente: {operational_summary['access_pending']} · "
            f"Estables: {operational_summary['stable_clients']}"
        )
        for item in priority_feed:
            with st.container(border=True):
                line_col1, line_col2 = st.columns([4, 1])
                with line_col1:
                    st.write(f"**{item['full_name']}**")
                    st.caption(item.get("goal") or "Sin objetivo definido")
                    pill_row(
                        [
                            {"label": "Acción", "value": item["operational_state_label"], "tone": _operational_tone(item["operational_state_key"])},
                            {"label": "Score", "value": f"{item['readiness_score']}/100", "tone": _readiness_tone(item["readiness_score"])},
                            {"label": "Foco", "value": item["focus_label"], "tone": "highlight"},
                            {"label": "Estado", "value": item["readiness_status"], "tone": "default"},
                        ]
                    )
                    st.write(item["next_step"])
                with line_col2:
                    if st.button("Abrir cliente", key=f"priority_client_{item['id']}", width="stretch"):
                        st.session_state.monitor_client_id = item["id"]
                        st.session_state.monitor_client_name = item["full_name"]
                        st.session_state.current_page = "clientes"
                        st.rerun()

    col_h1, col_h2 = st.columns([3, 1])
    with col_h1:
        st.markdown("### Actividad de Clientes")
    with col_h2:
        if st.button("Ir a Clientes", width="stretch"):
            st.session_state.current_page = "clientes"
            st.rerun()

    activities = get_coach_activity(coach_id)
    if not activities:
        st.info("No hay actividad reciente para mostrar.")
    else:
        for act in activities:
            icon = "📏" if act["type"] == "measurement" else "🏋️" if act["type"] == "workout" else "🍎"
            st.write(f"{icon} **{act['client_name']}** - {act['detail']} ({act['activity_date']})")

    st.divider()
    st.markdown("### Seguimientos próximos")
    upcoming_followups = get_upcoming_followups(coach_id, limit=6)
    if not upcoming_followups:
        st.info("No hay seguimientos abiertos.")
    else:
        st.caption(
            f"Abiertos: {followup_stats['open_count']} · "
            f"Vencidos: {followup_stats['overdue_count']} · "
            f"Esta semana: {followup_stats['due_this_week']}"
        )
        for item in upcoming_followups:
            urgency = "Vencido" if item.get("is_overdue") else f"Vence {item['due_date']}"
            priority = FOLLOWUP_PRIORITY_LABELS.get(item["priority"], item["priority"])
            st.write(f"**{item['client_name']}** · {item['title']} · {priority} · {urgency}")

    st.divider()
    st.markdown("### Check-ins por revisar")
    pending_checkins = get_pending_checkin_reviews(coach_id, limit=6)
    if not pending_checkins:
        st.info("No hay check-ins pendientes de revisión.")
    else:
        st.caption(
            f"Pendientes: {checkin_review_summary['pending_reviews']} · "
            f"Con señales de atención: {checkin_review_summary['attention_needed']} · "
            f"Revisados en 7 días: {checkin_review_summary['reviewed_last_7d']}"
        )
        for item in pending_checkins:
            with st.container(border=True):
                line_col1, line_col2 = st.columns([4, 1])
                with line_col1:
                    st.write(
                        f"**{item['client_name']}** · {_format_week_range(item['week_start'])} · "
                        f"E {item['energy_level']}/5 · T {item['adherence_training']}/5 · N {item['adherence_nutrition']}/5 · S {item['stress_level']}/5"
                    )
                    st.caption(item.get("client_goal") or "Sin objetivo definido")
                with line_col2:
                    if st.button("Abrir cliente", key=f"open_checkin_client_{item['id']}", width="stretch"):
                        st.session_state.monitor_client_id = item["client_id"]
                        st.session_state.monitor_client_name = item["client_name"]
                        st.session_state.current_page = "clientes"
                        st.rerun()

    st.divider()
    st.markdown("### Nutrición por revisar")
    nutrition_review_summary = get_coach_nutrition_review_summary(coach_id)
    pending_nutrition = get_pending_nutrition_reviews(coach_id, limit=6)
    if not pending_nutrition:
        st.info("No hay check-ins nutricionales pendientes.")
    else:
        st.caption(
            f"Pendientes: {nutrition_review_summary['pending_reviews']} · "
            f"Con atención: {nutrition_review_summary['attention_needed']} · "
            f"Revisados en 7 días: {nutrition_review_summary['reviewed_last_7d']}"
        )
        st.caption("La cola está ordenada por prioridad nutricional y frescura del registro, para abrir primero lo que más cambia la semana.")
        render_metric_cards(
            [
                {"label": "Pendientes", "value": nutrition_review_summary["pending_reviews"], "color": "#ffb347", "icon": "schedule"},
                {"label": "Atención", "value": nutrition_review_summary["attention_needed"], "color": "#ff8a4c", "icon": "warning"},
                {"label": "Revisados 7d", "value": nutrition_review_summary["reviewed_last_7d"], "color": "#1af0a0", "icon": "checklist"},
                {"label": "Total recientes", "value": nutrition_review_summary["total_recent"], "color": "#6fe3ff", "icon": "restaurant"},
            ],
            wrap_at=4,
        )
        for item in pending_nutrition:
            snapshot = build_nutrition_entry_snapshot(item)
            with st.container(border=True):
                line_col1, line_col2 = st.columns([4, 1])
                with line_col1:
                    st.write(
                        f"**{item['client_name']}** · {snapshot['headline']}"
                    )
                    st.caption(snapshot["meta_line"])
                    pill_row(
                        [
                            {"label": "Prioridad", "value": item.get("attention_priority_label", "Rutinaria"), "tone": snapshot["priority_tone"]},
                            {"label": "Motivo", "value": item.get("attention_reason_label", "Revisión rutinaria"), "tone": snapshot["priority_tone"]},
                        ]
                    )
                    if snapshot["note"]:
                        st.write(snapshot["note"])
                    elif item.get("day_context"):
                        st.caption(f"Contexto breve: {item['day_context']}")
                    if item.get("coach_comment"):
                        st.info(f"Feedback ya añadido: {item['coach_comment']}")
                with line_col2:
                    if st.button("Abrir cliente", key=f"open_nutrition_client_{item['id']}", width="stretch"):
                        st.session_state.monitor_client_id = item["client_id"]
                        st.session_state.monitor_client_name = item["client_name"]
                        st.session_state.current_page = "clientes"
                        st.rerun()

    st.divider()
    st.markdown("### Hábitos con baja adherencia")
    low_habit_days = get_coach_habit_support_list(coach_id, limit=6, days=7)
    if not low_habit_days:
        st.info("No hay días de hábitos especialmente flojos esta semana.")
    else:
        for item in low_habit_days:
            with st.container(border=True):
                text_col, action_col = st.columns([4, 1])
                with text_col:
                    st.write(
                        f"**{item['client_name']}** · {item['habit_date']} · "
                        f"{item['score']}/{item['max_score']} hábitos"
                    )
                    st.caption(
                        "Pendiente: "
                        + (", ".join(item["missing_labels"]) if item["missing_labels"] else "Nada")
                    )
                with action_col:
                    if st.button("Abrir cliente", key=f"open_habit_client_{item['id']}", width="stretch"):
                        st.session_state.monitor_client_id = item["client_id"]
                        st.session_state.monitor_client_name = item["client_name"]
                        st.session_state.current_page = "clientes"
                        st.rerun()

    st.divider()
    st.markdown("### Gestión reciente")
    audit_logs = get_coach_audit_logs(coach_id, limit=8)
    if not audit_logs:
        st.info("Todavía no hay acciones de gestión registradas.")
    else:
        for entry in audit_logs:
            detail = entry["detail"] or entry["action"]
            timestamp = str(entry["created_at"])[:16]
            actor = entry.get("actor_name") or "Sistema"
            st.write(f"**{timestamp}** · {actor} · {detail}")


def _show_client_monitor():
    from spg.services_refactor.insights import build_client_readiness
    from spg.services_refactor.assessments import get_assessment_history, get_latest_assessment

    client_id = st.session_state.get("monitor_client_id")
    client_name = st.session_state.get("monitor_client_name")
    if not client_id or not client_name:
        return

    client_user = get_user_data(client_id)
    assessment_history = get_assessment_history(
        client_id,
        coach_id=st.session_state.user["id"],
        limit=12,
    )
    latest_assessment = get_latest_assessment(
        client_id,
        coach_id=st.session_state.user["id"],
    )
    measurements = get_measurements(client_id)
    latest_measurement = measurements[-1] if measurements else None
    followup_summary = get_client_followup_summary(st.session_state.user["id"], client_id)
    readiness = build_client_readiness(client_id)

    st.divider()
    hero_col1, hero_col2 = st.columns([4, 1])
    with hero_col1:
        avatar_col, title_col = st.columns([0.55, 3.45])
        with avatar_col:
            render_user_avatar(
                {"full_name": client_name, "profile_image": (client_user or {}).get("profile_image")},
                size=68,
            )
        with title_col:
            st.markdown(f"### {client_name}")
            if client_user and client_user.get("email"):
                st.caption(client_user["email"])
            pill_row(
                [
                    {
                        "label": "Objetivo",
                        "value": (client_user or {}).get("goal") or "Sin definir",
                        "tone": "highlight",
                    },
                    {
                        "label": "Estado",
                        "value": readiness.get("status") or "Sin dato",
                        "tone": "default",
                    },
                    {
                        "label": "Foco",
                        "value": readiness.get("focus_label") or "Sin foco",
                        "tone": "info",
                    },
                ]
            )
            st.caption(
                "Ficha operativa del cliente: resumen, valoración, hábitos, expediente y planes en un solo contexto."
            )
    with hero_col2:
        if st.button("Cerrar ✖", key="close_monitor", width="stretch"):
            st.session_state.pop("monitor_client_id", None)
            st.session_state.pop("monitor_client_name", None)
            st.rerun()
    render_metric_cards(
        [
            {
                "label": "Valoraciones",
                "value": len(assessment_history),
                "color": "#c0e22a",
            },
            {
                "label": "Último peso",
                "value": _format_metric_text((latest_measurement or {}).get("weight"), 1),
                "unit": "kg",
                "color": "#6fe3ff",
            },
            {
                "label": "VO2max",
                "value": _format_metric_text(
                    (latest_assessment or {}).get("metrics", {}).get("vo2max_cooper"),
                    1,
                ),
                "color": "#1af0a0",
            },
            {
                "label": "Seguimientos",
                "value": followup_summary["open_count"],
                "delta": f"Vencidos: {followup_summary['overdue_count']}",
                "color": "#ff8a4c",
            },
        ],
        wrap_at=4,
    )

    monitor_tabs = st.tabs(
        ["Resumen", "Valoración", "Nutrición y hábitos", "Expediente y seguimiento", "Planes y acceso"]
    )

    with monitor_tabs[0]:
        _render_client_overview_tab(client_id, client_user, readiness)

    with monitor_tabs[1]:
        _render_assessment_module(client_id, client_name, client_user)
        st.divider()
        _render_quick_measurement_form(client_id)

    with monitor_tabs[2]:
        _render_client_lifestyle_tab(client_id)

    with monitor_tabs[3]:
        _render_client_dossier_followup_tab(client_id, client_name)

    with monitor_tabs[4]:
        _render_client_plans_and_security_tab(client_id, client_user)


def _show_clients_page():
    from spg.services_refactor.insights import build_coach_operational_roster, get_coach_operational_summary

    render_page_header("Clientes", "Abre una ficha simple por pestañas para trabajar cada cliente sin perderte.", icon="group")
    coach_id = st.session_state.user["id"]
    all_clients = build_coach_operational_roster(coach_id, include_inactive=True)
    operational_summary = get_coach_operational_summary(coach_id)
    active_clients = [client for client in all_clients if client["status"] != "inactive"]
    archived_clients = [client for client in all_clients if client["status"] == "inactive"]

    monitor_client_name = st.session_state.get("monitor_client_name")
    if monitor_client_name:
        st.info(
            f"Ficha abierta: {monitor_client_name}. Usa las pestañas de abajo para resumen, valoración, hábitos, seguimiento y planes."
        )

    tabs = st.tabs(["Activos", "Archivados", "Vincular existente", "Alta rápida"])

    with tabs[0]:
        render_metric_cards(
            [
                {"label": "Activos", "value": len(active_clients), "color": "#c0e22a", "icon": "group"},
                {"label": "En atención", "value": operational_summary["attention_clients"], "color": "#ff8a4c", "icon": "monitoring"},
                {"label": "Revisión", "value": operational_summary["review_clients"], "color": "#ffb347", "icon": "checklist"},
                {"label": "Acceso pendiente", "value": operational_summary["access_pending"], "color": "#9fc7ff", "icon": "schedule"},
            ],
            wrap_at=4,
        )

        action_options = ["Todos"] + sorted({client["operational_state_label"] for client in active_clients})
        focus_options = ["Todos"] + sorted(
            {client["focus_label"] for client in active_clients if client.get("focus_label")}
        )
        filter_col1, filter_col2, filter_col3, filter_col4 = st.columns([2, 1, 1, 1])
        search_term = filter_col1.text_input(
            "Buscar cliente",
            placeholder="Nombre, email, objetivo o foco",
            key="coach_client_search",
        ).strip().lower()
        action_filter = filter_col2.selectbox(
            "Estado operativo",
            action_options,
            key="coach_action_filter",
        )
        focus_filter = filter_col3.selectbox(
            "Foco",
            focus_options,
            key="coach_focus_filter",
        )
        access_filter = filter_col4.selectbox(
            "Acceso",
            ["Todos", "Pendiente de acceso", "Operativo"],
            key="coach_access_filter",
        )
        sort_by = st.selectbox(
            "Ordenar por",
            ["Prioridad operativa", "Readiness más bajo", "Más seguimientos", "Pendientes de acceso", "Nombre"],
            key="coach_client_sort",
        )

        filtered_clients = [
            client
            for client in active_clients
            if _client_matches_filters(client, search_term, action_filter, focus_filter, access_filter)
        ]
        filtered_clients = _sort_clients(filtered_clients, sort_by)

        if not active_clients:
            empty_state(
                "Aún no tienes clientes asignados",
                "Crea un alta rápida o vincula una cuenta existente para empezar a trabajar desde este panel.",
            )
        elif not filtered_clients:
            empty_state(
                "No hay clientes que coincidan con el filtro",
                "Prueba otro texto de búsqueda o relaja los filtros de seguimiento y acceso.",
            )
        else:
            for client in filtered_clients:
                with st.container(border=True):
                    content_col, col3, col4, col5 = st.columns([4.5, 1, 1, 1])
                    with content_col:
                        avatar_col, body_col = st.columns([0.6, 4.4])
                        with avatar_col:
                            render_user_avatar(client, size=58)
                        with body_col:
                            st.markdown(f"**{client['full_name']}**")
                            st.caption(client["email"])
                            st.write(client["goal"] or "No definido")
                            pill_row(
                                [
                                    {"label": "Acción", "value": client["operational_state_label"], "tone": _operational_tone(client["operational_state_key"])},
                                    {"label": "Score", "value": f"{client['readiness_score']}/100", "tone": _readiness_tone(client["readiness_score"])},
                                    {"label": "Foco", "value": client["focus_label"], "tone": "highlight"},
                                    {"label": "Acceso", "value": "Pendiente" if client.get("password_reset_required") else "Operativo", "tone": "info" if client.get("password_reset_required") else "success"},
                                ]
                            )
                            st.write(client["next_step"])
                            st.caption(
                                f"Seguimientos: {client.get('open_followups', 0)} abiertos · "
                                f"{client.get('overdue_followups', 0)} vencidos · "
                                f"Mensajes pendientes: {client.get('unread_messages', 0)}"
                            )
                    with col3:
                        message_label = "Escribir"
                        if client.get("unread_messages"):
                            message_label = f"Escribir ({client['unread_messages']})"
                        if st.button(message_label, key=f"msg_{client['id']}", width="stretch", icon=streamlit_icon("forum")):
                            st.session_state.active_conversation = client["id"]
                            st.session_state.active_conv_name = client["full_name"]
                            st.session_state.current_page = "mensajes"
                            st.rerun()
                    with col4:
                        if st.button("Abrir ficha", key=f"view_{client['id']}", width="stretch", icon=streamlit_icon("monitoring")):
                            st.session_state.monitor_client_id = client["id"]
                            st.session_state.monitor_client_name = client["full_name"]
                            st.rerun()
                    with col5:
                        if st.button("Archivar", key=f"archive_{client['id']}", width="stretch", type="secondary"):
                            result = set_client_link_status(coach_id, client["id"], "inactive")
                            if result:
                                st.success(result.message)
                                if st.session_state.get("monitor_client_id") == client["id"]:
                                    st.session_state.pop("monitor_client_id", None)
                                    st.session_state.pop("monitor_client_name", None)
                                st.rerun()
                            else:
                                st.error(result.message)

    with tabs[1]:
        if not archived_clients:
            st.info("No tienes clientes archivados.")
        else:
            for client in archived_clients:
                with st.container(border=True):
                    content_col, col3 = st.columns([4.5, 1])
                    with content_col:
                        avatar_col, body_col = st.columns([0.6, 4.4])
                        with avatar_col:
                            render_user_avatar(client, size=56)
                        with body_col:
                            st.markdown(f"**{client['full_name']}**")
                            st.caption(client["email"])
                            st.write(client["goal"] or "No definido")
                            pill_row(
                                [
                                    {"label": "Estado", "value": "Archivado", "tone": "muted"},
                                    {"label": "Seguimientos", "value": client.get("open_followups", 0), "tone": "default"},
                                    {"label": "Mensajes", "value": client.get("unread_messages", 0), "tone": "default"},
                                ]
                            )
                            st.caption(
                                "Cliente fuera del seguimiento activo. Reactívalo cuando vuelva a estar en trabajo operativo."
                            )
                    with col3:
                        if st.button("Reactivar", key=f"reactivate_{client['id']}", width="stretch", icon=streamlit_icon("group")):
                            result = set_client_link_status(coach_id, client["id"], "active")
                            if result:
                                st.success(result.message)
                                st.rerun()
                            else:
                                st.error(result.message)

    with tabs[2]:
        st.markdown("#### Alta compartible para clientes")
        signup_link = _build_client_signup_link(st.session_state.user.get("brand_slug"))
        if signup_link:
            st.caption("Comparte este enlace para que el cliente se registre ya dentro de tu entorno.")
            st.code(signup_link)
            st.caption(
                "El cliente verá tu acceso de marca y al crear su cuenta quedará vinculado automáticamente contigo."
            )
        else:
            st.info(
                "Define primero un slug de marca en Perfil para activar un enlace de alta compartible y branded."
            )

        st.divider()
        st.markdown("#### Vincular cliente ya registrado")
        with st.form("link_existing_client_form"):
            client_email = st.text_input("Email del cliente", placeholder="cliente@email.com")
            if st.form_submit_button("Vincular cliente", width="stretch"):
                if not client_email.strip():
                    st.error("El email es obligatorio")
                else:
                    result = link_client_to_coach(coach_id, client_email)
                    if result:
                        st.success(result.message)
                        st.rerun()
                    else:
                        st.error(result.message)

    with tabs[3]:
        st.markdown("#### Crear cliente y vincularlo")
        with st.form("create_client_form"):
            full_name = st.text_input("Nombre completo")
            email = st.text_input("Email")
            password = st.text_input("Contraseña temporal", type="password")
            goal = st.text_input("Objetivo inicial", placeholder="Ej: Ganar masa muscular")
            if st.form_submit_button("Crear cliente", width="stretch"):
                if not full_name.strip() or not email.strip() or not password:
                    st.error("Nombre, email y contraseña son obligatorios")
                else:
                    result = create_client_for_coach(
                        coach_id,
                        full_name,
                        email,
                        password,
                        goal=goal.strip() or None,
                    )
                    if result:
                        st.success(result.message)
                        st.rerun()
                    else:
                        st.error(result.message)

    _show_client_monitor()


def _show_exercises_page():
    render_page_header("Librería de ejercicios", "Catálogo visual para planificar, revisar recursos y editar sin salir del flujo.", icon="exercise")
    from spg.services_refactor.library import (
        DEFAULT_EXERCISE_CATEGORIES,
        EXERCISE_LEVELS,
        RESOURCE_FILTER_OPTIONS,
        add_exercise,
        delete_exercise,
        get_exercise_categories,
        get_exercises,
        update_exercise,
    )

    tabs = st.tabs(["Listado", "Añadir Nuevo"])
    all_exercises = get_exercises()
    category_options = []
    for category in DEFAULT_EXERCISE_CATEGORIES + get_exercise_categories():
        if category not in category_options:
            category_options.append(category)
    equipment_options = _collect_equipment_options(all_exercises)

    with tabs[0]:
        visual_story(
            kicker="Biblioteca operativa",
            title="Ejercicios listos para programar",
            description="Busca por nombre, grupo, nivel o equipamiento y abre una ficha centrada con miniatura, vídeo y edición del recurso.",
            accent="#6fe3ff",
            pills=[
                {"label": "Total", "value": len(all_exercises), "tone": "highlight"},
                {"label": "Con vídeo", "value": sum(1 for exercise in all_exercises if exercise.get("video_url")), "tone": "info"},
                {"label": "Categorías", "value": len({exercise["category"] for exercise in all_exercises}), "tone": "success"},
                {"label": "Equipos", "value": len(equipment_options) - 1, "tone": "warning"},
            ],
        )

        col_s1, col_s2 = st.columns([3, 1.1])
        search = col_s1.text_input(
            "Buscar ejercicio",
            placeholder="Nombre, grupo muscular, equipamiento o guía técnica",
            key="ex_search",
        )
        resource_label = col_s2.selectbox(
            "Recursos",
            list(RESOURCE_FILTER_OPTIONS.keys()),
            key="ex_resource",
        )

        filter_col1, filter_col2, filter_col3 = st.columns(3)
        cat = filter_col1.selectbox(
            "Grupo muscular",
            ["Todos"] + category_options,
            key="ex_cat",
        )
        equipment = filter_col2.selectbox(
            "Equipamiento",
            equipment_options,
            key="ex_equipment",
        )
        level = filter_col3.selectbox(
            "Nivel",
            ["Todos"] + EXERCISE_LEVELS,
            key="ex_level",
        )

        exercises = get_exercises(
            query=search,
            category=cat,
            level=level,
            resource_filter=RESOURCE_FILTER_OPTIONS[resource_label],
        )
        exercises = [exercise for exercise in exercises if _exercise_matches_equipment(exercise, equipment)]

        active_filters = []
        if search.strip():
            active_filters.append({"label": "Búsqueda", "value": search.strip(), "tone": "highlight"})
        if cat != "Todos":
            active_filters.append({"label": "Grupo", "value": cat, "tone": "info"})
        if equipment != "Todos":
            active_filters.append({"label": "Equipo", "value": equipment, "tone": "warning"})
        if level != "Todos":
            active_filters.append({"label": "Nivel", "value": level, "tone": "default"})
        if resource_label != "Todos":
            active_filters.append({"label": "Recursos", "value": resource_label, "tone": "success"})
        if active_filters:
            pill_row(active_filters)

        render_metric_cards(
            [
                {"label": "Resultados", "value": len(exercises), "color": "#c0e22a"},
                {"label": "Con vídeo", "value": sum(1 for exercise in exercises if exercise.get("video_url")), "color": "#6fe3ff"},
                {"label": "Con guía", "value": sum(1 for exercise in exercises if exercise.get("instructions")), "color": "#1af0a0"},
                {
                    "label": "Grupos visibles",
                    "value": len({exercise["category"] for exercise in exercises}),
                    "color": "#ff8a4c",
                },
            ],
            wrap_at=4,
        )

        focused_exercise_id = st.session_state.get("exercise_focus_id")
        focused_exercise = next((exercise for exercise in all_exercises if exercise["id"] == focused_exercise_id), None)
        if focused_exercise_id and not focused_exercise:
            st.session_state.pop("exercise_focus_id", None)
        elif focused_exercise:
            video_meta = describe_exercise_video(focused_exercise)
            focus_head1, focus_head2 = st.columns([4, 1])
            with focus_head1:
                st.markdown(
                    "<div class='spg-exercise-focus-shell'>"
                    f"<div class='spg-exercise-focus-title'>{focused_exercise['name']}</div>"
                    f"<div class='spg-exercise-focus-copy'>Recurso seleccionado para revisar vídeo, guía y edición del catálogo.</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                pill_row(
                    [
                        {"label": "ID", "value": focused_exercise["id"], "tone": "highlight"},
                        {"label": "Grupo", "value": focused_exercise["category"], "tone": "info"},
                        {"label": "Nivel", "value": focused_exercise["level"], "tone": "warning"},
                        {"label": "Equipo", "value": focused_exercise.get("equipment") or "Sin equipo", "tone": "default"},
                    ]
                )
            with focus_head2:
                if st.button("Cerrar ficha", key="close_exercise_focus", width="stretch", type="secondary"):
                    st.session_state.pop("exercise_focus_id", None)
                    st.rerun()

            focus_tabs = st.tabs(["Ficha", "Editar"])
            with focus_tabs[0]:
                detail_col1, detail_col2 = st.columns([1.05, 1])
                with detail_col1:
                    render_exercise_thumbnail(focused_exercise)
                    if focused_exercise.get("video_url"):
                        render_exercise_video_panel(focused_exercise, title="Vídeo del ejercicio")
                with detail_col2:
                    glass_panel(
                        "Guía técnica",
                        _exercise_instruction_lines(focused_exercise.get("instructions")),
                        accent="#6fe3ff",
                    )
                    glass_panel(
                        "Cobertura del recurso",
                        [
                            f"Vídeo: {'Disponible' if video_meta['has_video'] else 'No disponible'}",
                            f"Origen vídeo: {video_meta['source_label']}",
                            f"Guía: {'Disponible' if focused_exercise.get('instructions') else 'Pendiente'}",
                            f"Categoría: {focused_exercise['category']}",
                            f"Nivel: {focused_exercise['level']}",
                            f"Equipamiento: {focused_exercise.get('equipment') or 'Sin equipo'}",
                        ],
                        accent="#ff8a4c",
                    )

            with focus_tabs[1]:
                with st.form(f"edit_exercise_focus_{focused_exercise['id']}"):
                    edit_col1, edit_col2 = st.columns(2)
                    edit_name = edit_col1.text_input("Nombre", value=focused_exercise["name"])
                    edit_category = edit_col2.selectbox(
                        "Categoría",
                        options=category_options,
                        index=category_options.index(focused_exercise["category"]) if focused_exercise["category"] in category_options else 0,
                        key=f"edit_category_focus_{focused_exercise['id']}",
                    )
                    edit_level = edit_col1.select_slider(
                        "Nivel",
                        options=EXERCISE_LEVELS,
                        value=focused_exercise["level"],
                        key=f"edit_level_focus_{focused_exercise['id']}",
                    )
                    edit_equipment = edit_col2.text_input("Equipamiento", value=focused_exercise.get("equipment") or "")
                    edit_video_url = st.text_input(
                        "URL del vídeo",
                        value=focused_exercise.get("video_url") or "",
                        key=f"edit_video_focus_{focused_exercise['id']}",
                    )
                    edit_instructions = st.text_area(
                        "Guía técnica",
                        value=focused_exercise.get("instructions") or "",
                        height=180,
                        key=f"edit_instructions_focus_{focused_exercise['id']}",
                    )
                    save_col, delete_col = st.columns(2)
                    save_focus = save_col.form_submit_button("Guardar cambios", width="stretch", type="primary")
                    delete_focus = delete_col.form_submit_button("Eliminar ejercicio", width="stretch")

                    if save_focus:
                        if update_exercise(
                            focused_exercise["id"],
                            edit_name,
                            edit_category,
                            edit_level,
                            edit_equipment,
                            video_url=edit_video_url,
                            instructions=edit_instructions,
                            actor_user_id=st.session_state.user["id"],
                        ):
                            st.success("Ejercicio actualizado.")
                            st.rerun()
                        else:
                            st.error("No se ha podido actualizar. Revisa nombre y URL.")
                    if delete_focus:
                        delete_exercise(focused_exercise["id"], actor_user_id=st.session_state.user["id"])
                        st.session_state.pop("exercise_focus_id", None)
                        st.success("Ejercicio eliminado.")
                        st.rerun()

        if not exercises:
            empty_state(
                "No hay ejercicios para ese filtro",
                "Prueba otra búsqueda o añade nuevos ejercicios a la librería.",
            )
        else:
            st.caption("Abre una ficha para revisar recursos y editar el ejercicio sin expanders repetidos.")
            grid_cols = st.columns(3)
            for index, exercise in enumerate(exercises):
                with grid_cols[index % 3]:
                    st.markdown(
                        build_exercise_catalog_card_html(
                            exercise,
                            active=focused_exercise_id == exercise["id"],
                        ),
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Abrir ficha",
                        key=f"focus_exercise_{exercise['id']}",
                        width="stretch",
                        type="secondary" if focused_exercise_id == exercise["id"] else "primary",
                    ):
                        st.session_state.exercise_focus_id = exercise["id"]
                        st.rerun()

    with tabs[1]:
        visual_story(
            kicker="Alta de recurso",
            title="Añadir nuevo ejercicio",
            description="Crea una entrada limpia con nombre, categoría, nivel, equipamiento y recursos de apoyo.",
            accent="#1af0a0",
            pills=[
                {"label": "Categorías", "value": len(category_options), "tone": "highlight"},
                {"label": "Niveles", "value": len(EXERCISE_LEVELS), "tone": "info"},
            ],
        )
        with st.form("new_exercise"):
            name = st.text_input("Nombre del Ejercicio")
            category = st.selectbox("Categoría", category_options)
            level = st.select_slider("Nivel", options=["Principiante", "Intermedio", "Avanzado"])
            equipment = st.text_input("Equipamiento")
            video_url = st.text_input("URL del vídeo")
            instr = st.text_area("Instrucciones")

            if st.form_submit_button("Guardar Ejercicio"):
                if not name.strip():
                    st.error("El nombre es obligatorio")
                elif add_exercise(
                    name.strip(),
                    category,
                    level,
                    equipment,
                    video_url=video_url.strip() or None,
                    instructions=instr.strip() or None,
                    actor_user_id=st.session_state.user["id"],
                ):
                    st.success("Ejercicio añadido")
                    st.rerun()
                else:
                    st.error("Error al añadir (posible nombre duplicado)")


def show_coach_dashboard(page):
    page = normalize_current_page("coach", page)
    if page == "panel":
        _show_overview()
    elif page == "clientes":
        _show_clients_page()
    elif page == "ejercicios":
        _show_exercises_page()
    elif page == "mensajes":
        show_messages_page(st.session_state.user["id"])
    elif page == "perfil":
        show_profile_page(st.session_state.user["id"], st.session_state.role)
    else:
        st.warning(f"La página '{page}' aún está en desarrollo.")
