import streamlit as st
from datetime import date, datetime
from spg.ui.components import empty_state, glass_panel, metric_card, render_dataframe, render_exercise_thumbnail, render_exercise_video_panel, render_metric_cards, render_page_header, section_header, visual_story
from spg.ui.iconography import streamlit_icon
from spg.ui.navigation import normalize_current_page
from spg.ui.nutrition import (
    build_nutrition_entry_snapshot,
    build_nutrition_summary_metrics,
    build_nutrition_today_metrics,
    normalize_nutrition_checkin_payload,
)


def _format_metric_value(value, decimals=2):
    if value is None:
        return "N/D"
    return f"{value:.{decimals}f}"


def _extract_plan_highlights(content, limit=4):
    highlights = []
    for line in (content or "").splitlines():
        stripped = line.strip().lstrip("-").strip()
        if not stripped or stripped.startswith("#"):
            continue
        highlights.append(stripped)
        if len(highlights) >= limit:
            break
    return highlights

def _format_week_label(value):
    if not value:
        return "N/D"
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def _build_checkin_lines(checkin):
    if not checkin:
        return []
    lines = [
        f"Semana del {_format_week_label(checkin.get('week_start'))}",
        f"Energía: {checkin.get('energy_level', 'N/D')}/5",
        f"Adherencia al entreno: {checkin.get('adherence_training', 'N/D')}/5",
        f"Adherencia a la nutrición: {checkin.get('adherence_nutrition', 'N/D')}/5",
        f"Estrés percibido: {checkin.get('stress_level', 'N/D')}/5",
    ]
    if checkin.get("sleep_hours") is not None:
        lines.append(f"Sueño medio: {checkin['sleep_hours']} h")
    if checkin.get("notes"):
        lines.append(f"Nota clave: {checkin['notes']}")
    return lines


def _build_recent_checkin_focus_lines(checkins, limit=3):
    lines = []
    for item in checkins[:limit]:
        lines.append(
            f"{_format_week_label(item.get('week_start'))}: energía {item.get('energy_level', 'N/D')}/5 · "
            f"entreno {item.get('adherence_training', 'N/D')}/5 · nutrición {item.get('adherence_nutrition', 'N/D')}/5"
        )
    return lines


NUTRITION_CONTEXT_OPTIONS = [
    "Casa",
    "Trabajo",
    "Restaurante",
    "Viaje",
    "Fin de semana",
    "Post-entreno",
    "Turno largo",
    "Otro",
]

def _coach_status_label(status):
    if status == "active":
        return "Activo"
    if status == "pending":
        return "Pendiente"
    return "Sin vínculo"


def _render_client_support_story(
    *,
    kicker,
    user,
    linked_coaches,
    description,
    accent="#6fe3ff",
    extra_pills=None,
):
    visible_coaches = [coach for coach in linked_coaches if coach.get("status") != "inactive"]
    extra_pills = [pill for pill in (extra_pills or []) if pill]

    if len(visible_coaches) == 1:
        coach = visible_coaches[0]
        brand_name = coach.get("brand_name") or coach.get("full_name") or "Tu coach"
        visual_story(
            kicker=kicker,
            title=brand_name,
            description=description or coach.get("brand_tagline") or "Seguimiento activo con una referencia visual clara.",
            accent=coach.get("brand_accent_color") or accent,
            logo_src=coach.get("brand_logo"),
            logo_name=brand_name,
            avatars=[coach, user],
            pills=[
                {"label": "Coach", "value": _coach_status_label(coach.get("status")), "tone": "default"},
                *extra_pills,
            ],
        )
        return

    if visible_coaches:
        visual_story(
            kicker=kicker,
            title=f"{len(visible_coaches)} entrenadores vinculados",
            description=description or "Mantén tus registros simples para que cualquier coach lea lo esencial en segundos.",
            accent=accent,
            avatars=[user] + visible_coaches[:2],
            pills=[
                {"label": "Entorno", "value": "Multi-coach", "tone": "default"},
                *extra_pills,
            ],
        )
        return

    visual_story(
        kicker=kicker,
        title=user.get("full_name") or "Tu espacio",
        description=description or "La experiencia sigue siendo simple aunque todavía no tengas un coach vinculado.",
        accent=accent,
        avatars=[user],
        pills=[
            {"label": "Coach", "value": "Aún no vinculado", "tone": "warning"},
            *extra_pills,
        ],
    )


def _nutrition_form_state_defaults():
    return {
        "nutrition_template_choice": "custom",
        "nutrition_form_date": date.today(),
        "nutrition_form_context_choice": "Casa",
        "nutrition_form_context_detail": "",
        "nutrition_form_notes": "",
        "nutrition_form_adherence": 3,
        "nutrition_form_hunger": 3,
        "nutrition_form_water": 2.0,
        "nutrition_form_meals_out": 0,
        "nutrition_form_protein_target_met": False,
        "nutrition_form_calories": 0,
        "nutrition_form_protein": 0.0,
        "nutrition_form_carbs": 0.0,
        "nutrition_form_fats": 0.0,
    }


def _ensure_nutrition_form_state():
    for key, value in _nutrition_form_state_defaults().items():
        st.session_state.setdefault(key, value)


def _apply_nutrition_template():
    from spg.services_refactor.nutrition import get_nutrition_day_template

    template_id = st.session_state.get("nutrition_template_choice", "custom")
    template = get_nutrition_day_template(template_id) or get_nutrition_day_template("custom")
    defaults = dict(_nutrition_form_state_defaults())
    if template:
        defaults.update({
            "nutrition_form_context_choice": template["defaults"].get("day_context", "Casa"),
            "nutrition_form_context_detail": template["defaults"].get("day_context_detail", ""),
            "nutrition_form_adherence": template["defaults"].get("adherence_score", 3),
            "nutrition_form_water": template["defaults"].get("water_liters", 2.0),
            "nutrition_form_hunger": template["defaults"].get("hunger_level", 3),
            "nutrition_form_meals_out": template["defaults"].get("meals_out", 0),
            "nutrition_form_protein_target_met": template["defaults"].get("protein_target_met", False),
            "nutrition_form_notes": template["defaults"].get("notes", ""),
        })
    for key, value in defaults.items():
        if key == "nutrition_form_date":
            continue
        st.session_state[key] = value


def _nutrition_template_lines(template):
    if not template or template.get("id") == "custom":
        return [
            "Empieza desde cero si hoy no encaja en ningún patrón.",
            "El formulario sigue siendo corto: contexto, adherencia, agua y hambre.",
        ]

    defaults = template.get("defaults") or {}
    filled = []
    if defaults.get("day_context"):
        filled.append(f"Contexto: {defaults['day_context']}")
    if defaults.get("adherence_score") is not None:
        filled.append(f"Adherencia: {defaults['adherence_score']}/5")
    if defaults.get("water_liters") is not None:
        filled.append(f"Agua: {defaults['water_liters']:.1f} L")
    if defaults.get("hunger_level") is not None:
        filled.append(f"Hambre/saciedad: {defaults['hunger_level']}/5")
    if defaults.get("meals_out") is not None:
        filled.append(f"Comidas fuera: {defaults['meals_out']}")
    if defaults.get("protein_target_met") is True:
        filled.append("Proteína: marcada como cumplida")
    elif defaults.get("protein_target_met") is False:
        filled.append("Proteína: se confirma manualmente")
    return [template["description"], "Se precompleta:"] + filled


def _render_nutrition_overview_tab(user, stats, nutrition_summary, nutrition_guidance, nutrition_plan, linked_coaches):
    render_metric_cards(build_nutrition_summary_metrics(nutrition_summary), wrap_at=4)
    glass_panel(
        nutrition_guidance["title"],
        nutrition_guidance["lines"],
        accent=nutrition_guidance["accent"],
    )
    st.caption("Es una lectura operativa, no una auditoría. Guarda lo mínimo útil y sigue con tu día.")

    coach_col1, coach_col2 = st.columns(2)
    with coach_col1:
        section_header("Quién revisa tu nutrición")
        _render_client_support_story(
            kicker="Soporte nutricional",
            user=user,
            linked_coaches=linked_coaches,
            description="Tus check-ins quedan listos para feedback sin añadir fricción al registro diario.",
            accent="#6fe3ff",
            extra_pills=[
                {
                    "label": "Pendientes",
                    "value": nutrition_summary["pending_reviews"],
                    "tone": "warning" if nutrition_summary["pending_reviews"] else "default",
                }
            ],
        )
        if len([coach for coach in linked_coaches if coach.get("status") != "inactive"]) > 1:
            st.caption("Si tienes varios entrenadores activos, todos pueden ver el contexto de nutrición según su vínculo.")

    with coach_col2:
        section_header("Plan nutricional activo")
        if nutrition_plan:
            glass_panel(
                "Marco nutricional",
                _extract_plan_highlights(nutrition_plan["content"], limit=5),
                accent="#1af0a0",
            )
            st.caption("Este marco ayuda a interpretar tus check-ins, desviaciones y ajustes semanales.")
        else:
            empty_state(
                "Sin plan nutricional activo",
                "Puedes seguir registrando check-ins; cuando el entrenador publique un plan, se mostrará aquí.",
            )

    st.divider()
    section_header("Hoy hasta ahora")
    render_metric_cards(build_nutrition_today_metrics(stats), wrap_at=4)
    st.caption(
        f"Hoy llevas {stats['entry_count']} check-in(s) y {stats['protein_target_hits']} registro(s) con objetivo de proteína cumplido."
    )


def _render_nutrition_register_tab(user_id, linked_coaches, nutrition_templates, log_nutrition):
    template_col1, template_col2 = st.columns([1.1, 1.4])
    with template_col1:
        st.selectbox(
            "Plantilla rápida",
            options=list(nutrition_templates.keys()),
            format_func=lambda value: nutrition_templates[value]["label"],
            key="nutrition_template_choice",
            on_change=_apply_nutrition_template,
        )
    with template_col2:
        selected_template = nutrition_templates.get(
            st.session_state.get("nutrition_template_choice", "custom"),
            nutrition_templates["custom"],
        )
        glass_panel(
            selected_template["label"],
            _nutrition_template_lines(selected_template),
            accent=selected_template.get("accent", "#6fe3ff"),
        )
        if selected_template["id"] == "custom":
            st.caption("Si hoy no encajas en una plantilla, sigue con el modo personalizado. No añade trabajo extra.")
        else:
            st.caption("La plantilla sólo precompleta los campos útiles. Puedes ajustar cualquier valor sin romper el flujo.")

    st.divider()
    section_header("Check-in nutricional de hoy")
    st.caption("Registra el contexto del día con la mínima fricción posible. Si estás vinculado a un entrenador, podrá revisarlo y dejar feedback.")

    with st.form("nutrition_checkin_form"):
        form_col1, form_col2 = st.columns([1.15, 0.85])
        with form_col1:
            entry_date = st.date_input("Fecha", value=st.session_state.nutrition_form_date, key="nutrition_form_date", format="DD/MM/YYYY")
            day_context_choice = st.selectbox("Contexto del día", NUTRITION_CONTEXT_OPTIONS, key="nutrition_form_context_choice")
            day_context_detail = ""
            if day_context_choice == "Otro":
                day_context_detail = st.text_input(
                    "Especifica el contexto",
                    key="nutrition_form_context_detail",
                    placeholder="Ej: cena de empresa, viaje, reunión larga, comida fuera...",
                )
                st.caption("Opcional: si no quieres concretar más, guarda el check-in y sigue. El coach verá el contexto básico.")
        with form_col2:
            adherence_score = st.slider("Adherencia al plan", min_value=1, max_value=5, value=st.session_state.nutrition_form_adherence, key="nutrition_form_adherence")
            hunger_level = st.slider("Hambre / saciedad", min_value=1, max_value=5, value=st.session_state.nutrition_form_hunger, key="nutrition_form_hunger")
            water_liters = st.number_input("Agua (L)", min_value=0.0, max_value=20.0, value=st.session_state.nutrition_form_water, step=0.25, key="nutrition_form_water")
            protein_target_met = st.checkbox("¿Llegaste al objetivo de proteína?", value=st.session_state.nutrition_form_protein_target_met, key="nutrition_form_protein_target_met")

        with st.expander("Más detalle opcional"):
            st.caption("Estos campos no son obligatorios. Úsalos sólo si añaden contexto real para ti y tu entrenador.")
            detail_col1, detail_col2 = st.columns(2)
            with detail_col1:
                meals_out = st.number_input(
                    "Comidas fuera del plan",
                    min_value=0,
                    max_value=20,
                    value=st.session_state.nutrition_form_meals_out,
                    step=1,
                    key="nutrition_form_meals_out",
                )
                notes = st.text_area(
                    "Nota breve para tu coach",
                    key="nutrition_form_notes",
                    placeholder="Ej: cena de empresa, viaje, horarios apretados, antojos, comida improvisada...",
                    height=120,
                )
            with detail_col2:
                st.markdown("**Macros aproximados**")
                macro_col1, macro_col2, macro_col3, macro_col4 = st.columns(4)
                calories = macro_col1.number_input("Calorías", min_value=0, max_value=20000, value=st.session_state.nutrition_form_calories, step=50, key="nutrition_form_calories")
                protein = macro_col2.number_input("Proteína (g)", min_value=0.0, max_value=2000.0, value=st.session_state.nutrition_form_protein, step=5.0, key="nutrition_form_protein")
                carbs = macro_col3.number_input("Carbohidratos (g)", min_value=0.0, max_value=2000.0, value=st.session_state.nutrition_form_carbs, step=5.0, key="nutrition_form_carbs")
                fats = macro_col4.number_input("Grasas (g)", min_value=0.0, max_value=1000.0, value=st.session_state.nutrition_form_fats, step=2.5, key="nutrition_form_fats")
                st.caption("Si no quieres detallar macros, deja todo en cero y el check-in seguirá siendo útil.")

        if day_context_choice == "Otro" and not day_context_detail.strip():
            st.caption("Puedes guardar el check-in ahora mismo. Si más adelante quieres precisar el contexto, lo tendrás a mano.")
        submitted = st.form_submit_button("Guardar check-in", type="primary", width="stretch")
        if submitted:
            payload = normalize_nutrition_checkin_payload(
                day_context_choice=day_context_choice,
                day_context_detail=day_context_detail,
                calories=calories,
                protein=protein,
                carbs=carbs,
                fats=fats,
            )
            if log_nutrition(
                user_id,
                payload["calories"],
                payload["protein"],
                payload["carbs"],
                payload["fats"],
                notes=notes.strip() or None,
                entry_date=entry_date,
                day_context=payload["day_context"],
                adherence_score=adherence_score,
                water_liters=water_liters,
                hunger_level=hunger_level,
                meals_out=meals_out,
                protein_target_met=protein_target_met,
            ):
                if linked_coaches:
                    st.success("Check-in guardado. Tu entrenador vinculado ya puede revisarlo.")
                else:
                    st.success("Check-in guardado.")
                st.rerun()
            else:
                st.error("No se ha podido guardar el check-in nutricional.")


def _render_nutrition_history_tab(history):
    if not history:
        empty_state(
            "Aún no has registrado check-ins",
            "Haz tu primer registro y tu entrenador podrá comentarlo desde su panel.",
        )
        return

    for index, entry in enumerate(history):
        snapshot = build_nutrition_entry_snapshot(entry)
        with st.expander(
            f"{snapshot['headline']} · {snapshot['status_label']}",
            expanded=index == 0,
        ):
            glass_panel("Resumen del check-in", snapshot["detail_lines"], accent="#6fe3ff")
            if snapshot["feedback_lines"]:
                glass_panel("Feedback del coach", snapshot["feedback_lines"], accent="#ff8a4c")
            else:
                st.caption(snapshot["status_caption"])


def _get_focus_accent(focus):
    accent_map = {
        "maintain": "#6fe3ff",
        "adjust_training": "#c0e22a",
        "adjust_nutrition": "#1af0a0",
        "prioritize_recovery": "#ff8a4c",
    }
    return accent_map.get(focus, "#6fe3ff")


def _format_exercise_option_label(exercise):
    return f"{exercise['name']} · {exercise['category']} · {exercise['level']}"


def _build_session_draft_summary(logs):
    return {
        "exercise_count": len({log["exercise_id"] for log in logs}),
        "set_count": len(logs),
        "total_volume": sum((log.get("reps") or 0) * (log.get("weight") or 0) for log in logs),
    }


def _build_habit_lines(habit):
    if not habit:
        return []
    lines = [
        f"Fecha: {_format_week_label(habit.get('habit_date'))}",
        f"Puntuación: {habit.get('score', 0)}/{habit.get('max_score', 5)}",
    ]
    if habit.get("completed_labels"):
        lines.append("Completado: " + ", ".join(habit["completed_labels"]))
    if habit.get("missing_labels"):
        lines.append("Pendiente: " + ", ".join(habit["missing_labels"]))
    if habit.get("notes"):
        lines.append(f"Nota: {habit['notes']}")
    return lines


def _build_habit_focus_lines(summary, recent_habits):
    if summary["logged_days"] == 0:
        return ["No has registrado hábitos esta semana. Empieza por lo básico y mide consistencia."]

    lines = [
        f"Llevas {summary['logged_days']} días registrados con una media de {summary['avg_score']}/{summary['max_score']}.",
    ]
    if summary["low_days"] > 0:
        lines.append(f"Has tenido {summary['low_days']} días flojos. Ahí suele estar el cuello de botella real.")
    else:
        lines.append("No hay días flojos recientes. La consistencia está siendo sólida.")

    if recent_habits:
        latest = recent_habits[0]
        lines.append(
            f"Último registro: {latest['score']}/{latest['max_score']} con foco pendiente en "
            + (", ".join(latest["missing_labels"]) if latest["missing_labels"] else "mantener el ritmo")
            + "."
        )
    return lines


def show_client_dashboard(page):
    page = normalize_current_page("client", page)
    if page == "inicio":
        from spg.services_refactor.checkins import (
            get_checkin_summary,
            get_current_week_checkin,
            get_recent_checkins,
            get_week_start,
            save_weekly_checkin,
        )
        from spg.services_refactor.habits import (
            HABIT_FIELDS,
            get_daily_habits,
            get_habit_summary,
            get_recent_habits,
            save_daily_habits,
        )
        from spg.services_refactor.insights import build_client_readiness_from_signals
        from spg.services_refactor.planning import get_active_plan, get_workout_summary
        from spg.services_refactor.nutrition import get_daily_stats, get_nutrition_summary
        from spg.services_refactor.user import get_client_coaches
        
        user_id = st.session_state.user["id"]
        workout_plan = get_active_plan(user_id, "workout")
        nutrition_plan = get_active_plan(user_id, "nutrition")
        workout_summary = get_workout_summary(user_id, days=7)
        nutrition_summary = get_nutrition_summary(user_id, days=7)
        today_stats = get_daily_stats(user_id)
        current_checkin = get_current_week_checkin(user_id)
        recent_checkins = get_recent_checkins(user_id, limit=4)
        checkin_summary = get_checkin_summary(user_id, limit=4)
        today_habits = get_daily_habits(user_id)
        recent_habits = get_recent_habits(user_id, limit=5)
        habit_summary = get_habit_summary(user_id, days=7)
        linked_coaches = get_client_coaches(user_id)
        current_week_start = get_week_start().isoformat()
        readiness = build_client_readiness_from_signals(
            workout_summary=workout_summary,
            nutrition_summary=nutrition_summary,
            habit_summary=habit_summary,
            current_checkin=current_checkin,
            today_habits=today_habits,
            has_workout_plan=bool(workout_plan),
            has_nutrition_plan=bool(nutrition_plan),
        )

        render_page_header(
            "Tu Plan de Hoy",
            f"¡Hola, {st.session_state.user['full_name']}!",
            icon="home",
            metrics=[
                {"label": "Sesiones 7d", "value": workout_summary["session_count"], "color": "#c0e22a", "icon": "fitness_center"},
                {"label": "Series 7d", "value": workout_summary["set_count"], "color": "#ff8a4c", "icon": "bar_chart"},
                {"label": "Nutrición 7d", "value": nutrition_summary["logged_days"], "delta": "días registrados", "color": "#1af0a0", "icon": "restaurant"},
                {"label": "Kcal hoy", "value": today_stats["total_cal"], "color": "#9fc7ff", "icon": "local_fire_department"},
            ],
            wrap_at=4,
        )

        _render_client_support_story(
            kicker="Tu entorno",
            user=st.session_state.user,
            linked_coaches=linked_coaches,
            description="Tienes una lectura rápida del estado semanal y una referencia visual clara para saber quién acompaña el proceso.",
            accent=readiness["accent"],
            extra_pills=[
                {"label": "Estado", "value": readiness["status"], "tone": "highlight"},
                {
                    "label": "Objetivo",
                    "value": (st.session_state.user.get("goal") or "Definir objetivo"),
                    "tone": "default",
                },
            ],
        )
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Próximo Entrenamiento")
            if workout_plan:
                glass_panel(
                    "Plan activo",
                    _extract_plan_highlights(workout_plan["content"], limit=5),
                    accent="#c0e22a",
                )
            else:
                empty_state(
                    "Sin plan de entrenamiento activo",
                    "Todavía no tienes una rutina asignada. Mientras tanto puedes registrar sesiones manuales en la pestaña de entreno.",
                )
            if st.button("Empezar Entreno", width="stretch", icon=streamlit_icon("fitness_center")):
                st.toast("¡A darle duro! 💪")
                
        with col2:
            st.markdown("### Nutrición hoy")
            goal_cal = 2500
            progress = min(today_stats['total_cal'] / goal_cal, 1.0) if today_stats['total_cal'] else 0
            st.write(f"Objetivo: {goal_cal} kcal")
            st.progress(progress, text=f"{today_stats['total_cal']} / {goal_cal} kcal")
            if progress >= 1.0:
                st.success("¡Objetivo de calorías alcanzado! 🎯")
            if nutrition_plan:
                glass_panel(
                    "Marco nutricional",
                    _extract_plan_highlights(nutrition_plan["content"], limit=4),
                    accent="#1af0a0",
                )
            else:
                empty_state(
                    "Sin plan nutricional activo",
                    "Puedes seguir registrando tus ingestas y pedir después un plan base para ordenar mejor tus decisiones.",
                )

        st.divider()
        focus_col1, focus_col2 = st.columns([1.2, 1])
        with focus_col1:
            glass_panel("Foco de la semana", readiness["summary_lines"], accent=readiness["accent"])
        with focus_col2:
            action_lines = readiness["priority_lines"] or readiness["win_lines"]
            glass_panel(
                "Qué conviene hacer ahora",
                action_lines[:3],
                accent=readiness["accent"],
            )

        st.divider()
        st.markdown("### Check-in semanal")
        checkin_col1, checkin_col2 = st.columns([1.15, 1])

        with checkin_col1:
            if current_checkin:
                glass_panel("Semana actual", _build_checkin_lines(current_checkin), accent="#ff8a4c")
            else:
                empty_state(
                    "Sin check-in esta semana",
                    "Completa cómo te sientes para que el seguimiento no dependa solo de peso y calorías.",
                )

            with st.form(f"weekly_checkin_form_{user_id}"):
                week_label = _format_week_label(current_week_start)
                st.caption(f"Semana activa: {week_label}")
                form_col1, form_col2 = st.columns(2)
                energy_level = form_col1.slider(
                    "Energía",
                    min_value=1,
                    max_value=5,
                    value=int((current_checkin or {}).get("energy_level") or 3),
                )
                adherence_training = form_col2.slider(
                    "Adherencia al entreno",
                    min_value=1,
                    max_value=5,
                    value=int((current_checkin or {}).get("adherence_training") or 3),
                )
                adherence_nutrition = form_col1.slider(
                    "Adherencia a la nutrición",
                    min_value=1,
                    max_value=5,
                    value=int((current_checkin or {}).get("adherence_nutrition") or 3),
                )
                stress_level = form_col2.slider(
                    "Estrés percibido",
                    min_value=1,
                    max_value=5,
                    value=int((current_checkin or {}).get("stress_level") or 3),
                )
                sleep_hours = st.number_input(
                    "Horas medias de sueño",
                    min_value=0.0,
                    max_value=12.0,
                    value=float((current_checkin or {}).get("sleep_hours") or 7.5),
                    step=0.5,
                )
                notes = st.text_area(
                    "Nota semanal",
                    value=(current_checkin or {}).get("notes") or "",
                    placeholder="Ej: me noto bien de energía, pero me cuesta llegar a proteína.",
                    height=110,
                )
                if st.form_submit_button("Guardar check-in semanal", width="stretch", type="primary"):
                    ok, message = save_weekly_checkin(
                        user_id,
                        energy_level,
                        adherence_training,
                        adherence_nutrition,
                        stress_level,
                        sleep_hours=sleep_hours,
                        notes=notes,
                        actor_user_id=user_id,
                    )
                    if ok:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

        with checkin_col2:
            summary_col1, summary_col2 = st.columns(2)
            with summary_col1:
                metric_card("Energía media", _format_metric_value(checkin_summary["avg_energy"], 1), unit="/5", color="#ff8a4c")
            with summary_col2:
                metric_card("Entreno medio", _format_metric_value(checkin_summary["avg_training"], 1), unit="/5", color="#c0e22a")

            summary_col3, summary_col4 = st.columns(2)
            with summary_col3:
                metric_card("Nutrición media", _format_metric_value(checkin_summary["avg_nutrition"], 1), unit="/5", color="#1af0a0")
            with summary_col4:
                metric_card("Sueño medio", _format_metric_value(checkin_summary["avg_sleep_hours"], 1), unit="h", color="#6fe3ff")

            if recent_checkins:
                glass_panel(
                    "Tendencia reciente",
                    _build_recent_checkin_focus_lines(recent_checkins),
                    accent="#6fe3ff",
                )
            else:
                empty_state(
                    "Todavía no hay tendencia",
                    "En cuanto registres varias semanas verás una lectura rápida de adherencia y energía.",
                )

            if current_checkin and current_checkin.get("coach_comment"):
                feedback_lines = [
                    f"Enfoque del coach: {current_checkin.get('coach_focus_label', 'Mantener rumbo')}",
                    current_checkin["coach_comment"],
                ]
                if current_checkin.get("reviewed_at"):
                    feedback_lines.append(f"Revisado: {str(current_checkin['reviewed_at'])[:16]}")
                glass_panel(
                    "Feedback del coach",
                    feedback_lines,
                    accent=_get_focus_accent(current_checkin.get("coach_focus")),
                )
                if current_checkin.get("needs_review"):
                    st.caption("Tu check-in cambió después del último feedback del coach. Esa revisión puede estar desactualizada.")

        st.divider()
        st.markdown("### Hábitos del día")
        habits_col1, habits_col2 = st.columns([1.15, 1])
        with habits_col1:
            if today_habits:
                glass_panel("Checklist de hoy", _build_habit_lines(today_habits), accent="#1af0a0")
            else:
                empty_state(
                    "Sin checklist de hoy",
                    "Marca hábitos clave para que la semana no dependa solo de intención y memoria.",
                )

            with st.form(f"daily_habits_form_{user_id}"):
                st.caption(f"Registro diario: {date.today().strftime('%d/%m/%Y')}")
                habit_cols = st.columns(2)
                habit_values = {}
                default_habit = today_habits or {}
                for index, (field, label) in enumerate(HABIT_FIELDS):
                    with habit_cols[index % 2]:
                        habit_values[field] = st.checkbox(
                            label,
                            value=bool(default_habit.get(field)),
                            key=f"habit_{field}_{user_id}",
                        )
                habit_notes = st.text_area(
                    "Notas del día",
                    value=default_habit.get("notes") or "",
                    placeholder="Ej: hoy bien con hidratación, pero llegué justo de pasos.",
                    height=100,
                )
                if st.form_submit_button("Guardar hábitos del día", width="stretch", type="primary"):
                    ok, message = save_daily_habits(
                        user_id,
                        notes=habit_notes,
                        actor_user_id=user_id,
                        **habit_values,
                    )
                    if ok:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

        with habits_col2:
            hcol1, hcol2, hcol3 = st.columns(3)
            with hcol1:
                metric_card("Días 7d", habit_summary["logged_days"], color="#c0e22a")
            with hcol2:
                metric_card("Media", _format_metric_value(habit_summary["avg_score"], 1), unit="/5", color="#1af0a0")
            with hcol3:
                metric_card("Días flojos", habit_summary["low_days"], color="#ff8a4c")

            glass_panel(
                "Lectura de adherencia",
                _build_habit_focus_lines(habit_summary, recent_habits),
                accent="#c0e22a",
            )

    elif page == "entreno":
        render_page_header("Tu Entrenamiento", icon="fitness_center")
        from spg.services_refactor.planning import get_active_plan
        from spg.services_refactor.ai_assistant import generate_workout_plan, format_workout_markdown
        from spg.services_refactor.menstrual import predict_cycle_phase
        
        # Check for active plan
        plan = get_active_plan(st.session_state.user['id'], "workout")
        
        if plan:
            st.success("Tienes un plan activo asignado:")
            st.markdown(plan['content'])
            st.divider()
            st.markdown("¿Quieres probar algo nuevo?")
        
        # Workout Logger
        st.divider()
        st.markdown("### Registrar Entrenamiento")
        with st.expander("📝 Nueva Sesión", expanded=True):
            from spg.services_refactor.library import get_exercise_categories, get_exercises
            from spg.services_refactor.planning import save_workout_session_bundle

            session_col1, session_col2 = st.columns([2, 1])
            session_name = session_col1.text_input("Nombre de la sesión", "Entrenamiento del Día")
            session_duration = session_col2.number_input("Duración (min)", min_value=0, max_value=240, value=0, step=5)
            session_notes = st.text_area(
                "Notas de la sesión",
                placeholder="Ej: buena energía, últimas series duras pero con técnica sólida.",
                height=90,
            )

            # Temporary state for tracking sets in the UI
            if 'current_session_logs' not in st.session_state:
                st.session_state.current_session_logs = []

            logger_filter_col1, logger_filter_col2 = st.columns([1.2, 2])
            logger_category = logger_filter_col1.selectbox(
                "Filtrar librería",
                ["Todas"] + get_exercise_categories(),
                key="logger_category_filter",
            )
            exercises = get_exercises(category=logger_category)
            exercise_options = {exercise["id"]: exercise for exercise in exercises}
            exercise_ids = list(exercise_options.keys())

            if not exercise_ids:
                empty_state(
                    "No hay ejercicios disponibles",
                    "Cambia el filtro o añade más ejercicios desde la librería del entrenador.",
                )
            else:
                logger_filter_col2.caption(f"{len(exercise_ids)} ejercicios disponibles para registrar.")
                selected_exercise_id = st.selectbox(
                    "Añadir ejercicio",
                    options=[""] + exercise_ids,
                    format_func=lambda value, options=exercise_options: (
                        "Selecciona ejercicio"
                        if not value
                        else _format_exercise_option_label(options[value])
                    ),
                    key="logger_exercise_selector",
                )
                selected_exercise = exercise_options.get(selected_exercise_id)
                if selected_exercise:
                    preview_col1, preview_col2 = st.columns([1.05, 1.25])
                    with preview_col1:
                        render_exercise_thumbnail(selected_exercise, compact=True)
                    with preview_col2:
                        glass_panel(
                            "Ejercicio seleccionado",
                            [
                                f"Categoría: {selected_exercise['category']}",
                                f"Nivel: {selected_exercise['level']}",
                                f"Equipamiento: {selected_exercise.get('equipment') or 'Sin equipo'}",
                                (
                                    "Tiene vídeo de referencia"
                                    if selected_exercise.get("video_url")
                                    else "Miniatura generada automáticamente"
                                ),
                            ],
                            accent="#6fe3ff",
                        )
                    if selected_exercise.get("video_url"):
                        with st.expander("Ver técnica del ejercicio", expanded=False):
                            render_exercise_video_panel(selected_exercise, title="Referencia en vídeo")

                col_l1, col_l2, col_l3 = st.columns(3)
                reps = col_l1.number_input("Reps", min_value=1, value=10, key="reps_input")
                weight = col_l2.number_input("Peso (kg)", min_value=0.0, value=0.0, step=0.5, key="weight_input")
                if col_l3.button("Añadir Serie", width="stretch", disabled=not selected_exercise_id):
                    exercise = exercise_options[selected_exercise_id]
                    st.session_state.current_session_logs.append({
                        "exercise_id": exercise["id"],
                        "exercise_name": exercise["name"],
                        "exercise_category": exercise["category"],
                        "exercise_level": exercise["level"],
                        "reps": reps,
                        "weight": weight,
                    })
                    st.rerun()

            if st.session_state.current_session_logs:
                draft_summary = _build_session_draft_summary(st.session_state.current_session_logs)
                summary_col1, summary_col2, summary_col3 = st.columns(3)
                with summary_col1:
                    metric_card("Ejercicios", draft_summary["exercise_count"], color="#c0e22a", icon="exercise")
                with summary_col2:
                    metric_card("Series", draft_summary["set_count"], color="#6fe3ff", icon="checklist")
                with summary_col3:
                    metric_card("Volumen", f"{draft_summary['total_volume']:.1f}", unit="kg", color="#1af0a0", icon="insights")

                st.markdown("#### Series Registradas")
                for i, log in enumerate(st.session_state.current_session_logs):
                    row_col1, row_col2 = st.columns([5, 1])
                    row_col1.write(
                        f"{i+1}. **{log['exercise_name']}** · {log.get('exercise_category', 'N/D')} · "
                        f"{log['reps']} reps @ {log['weight']} kg"
                    )
                    if row_col2.button("Quitar", key=f"remove_log_{i}", width="stretch"):
                        st.session_state.current_session_logs.pop(i)
                        st.rerun()

                action_col1, action_col2 = st.columns(2)
                if action_col1.button("Vaciar borrador", width="stretch"):
                    st.session_state.current_session_logs = []
                    st.rerun()

                if action_col2.button("Finalizar y guardar sesión", type="primary", width="stretch"):
                    if not session_name.strip():
                        st.error("Pon un nombre a la sesión antes de guardarla.")
                    else:
                        result = save_workout_session_bundle(
                            st.session_state.user['id'],
                            st.session_state.current_session_logs,
                            plan_id=plan["id"] if plan else None,
                            name=session_name.strip(),
                            duration_mins=session_duration or None,
                            notes=session_notes.strip() or None,
                        )
                        if result:
                            st.session_state.current_session_logs = []
                            st.success(result.message)
                            st.rerun()
                        else:
                            st.error(result.message)

        if st.button("Generar Rutina con IA ✨", width="stretch", icon=streamlit_icon("fitness_center")):
            user_data = st.session_state.user
            physical_data = user_data.get('physical_data') or {}
            phase = predict_cycle_phase(physical_data.get('last_period_date'))
            
            ai_plan = generate_workout_plan(
                user_data.get('goal', 'Salud general'),
                physical_data,
                menstrual_phase=phase if phase != "Unknown" else None
            )
            st.markdown(format_workout_markdown(ai_plan))
            if phase != "Unknown":
                st.info(f"Rutina generada considerando tu fase: **{phase}**.")

    elif page == "progreso":
        render_page_header("Tu Evolución", icon="monitoring")
        from spg.services_refactor.checkins import get_checkin_summary, get_recent_checkins
        from spg.services_refactor.user import get_measurements
        from spg.services_refactor.metrics import build_body_composition_snapshot, parse_parq
        import pandas as pd
        import plotly.express as px
        
        data = get_measurements(st.session_state.user['id'])
        
        if not data:
            st.info("Aún no tienes mediciones registradas. ¡Empieza hoy!")
        else:
            df = pd.DataFrame(data)
            df['date'] = pd.to_datetime(df['date'])
            
            current = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else current
            user_data = st.session_state.user
            body_metrics = build_body_composition_snapshot(current.to_dict(), user_data.get('physical_data'))
            
            diff_weight = round(current['weight'] - prev['weight'], 1)
            diff_fat = round(current['fat_pct'] - prev['fat_pct'], 1)
            render_metric_cards(
                [
                    {"label": "Peso", "value": f"{current['weight']}", "delta": f"{'+' if diff_weight > 0 else ''}{diff_weight} kg", "color": "#c0e22a", "icon": "monitoring"},
                    {"label": "Grasa", "value": f"{current['fat_pct']}", "delta": f"{'+' if diff_fat > 0 else ''}{diff_fat}%", "color": "#9fc7ff", "icon": "insights"},
                    {"label": "IMC", "value": _format_metric_value(body_metrics["bmi"]), "delta": "Índice de masa corporal", "color": "#1af0a0", "icon": "insights"},
                    {"label": "ICC", "value": _format_metric_value(body_metrics["whr"]), "delta": body_metrics["whr_risk"] or "Sin dato", "color": "#ffb347", "icon": "monitoring"},
                    {"label": "ICE", "value": _format_metric_value(body_metrics["whtr"]), "delta": body_metrics["whtr_status"] or "Sin dato", "color": "#6fe3ff", "icon": "monitoring"},
                ],
                wrap_at=5,
            )

            if parse_parq(user_data.get('parq_data')):
                st.warning("Tu PAR-Q contiene respuestas afirmativas. Conviene mantener supervisión profesional antes de aumentar la carga.")
            elif body_metrics["has_central_risk"]:
                st.warning("Las medidas centrales sugieren vigilar el riesgo cardiometabólico. Revisa cintura, cadera y altura con tu entrenador.")
            elif body_metrics["whr"] is not None or body_metrics["whtr"] is not None:
                st.info("Tus indicadores centrales están dentro de rangos de referencia razonables con los datos actuales.")

            st.markdown("### Histórico de Peso")
            fig = px.line(df, x='date', y='weight', markers=True, 
                         template="plotly_dark", color_discrete_sequence=["#c0e22a"])
            fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig, width="stretch")

        # Workout history regardless of measurements
        st.divider()
        st.markdown("### Historial de Entrenamientos")
        from spg.services_refactor.planning import get_workout_history
        sessions = get_workout_history(st.session_state.user['id'])
        if not sessions:
            st.info("Aún no has registrado ningún entrenamiento.")
        else:
            for s in sessions:
                with st.expander(f"🏋️ **{s['name']}** — {s['date'][:10]}"):
                    meta = []
                    if s.get("duration_mins"):
                        meta.append(f"Duración: {s['duration_mins']} min")
                    if s.get("notes"):
                        meta.append(f"Nota: {s['notes']}")
                    if meta:
                        st.caption(" · ".join(meta))
                    if s['logs']:
                        for log in s['logs']:
                            st.write(f"Series {log['set_number']} — **{log['exercise_name']}**: {log['reps']} reps @ {log['weight']} kg")
                    else:
                        st.caption("Sin series registradas")

        st.divider()
        st.markdown("### Check-ins semanales")
        recent_checkins = get_recent_checkins(st.session_state.user["id"], limit=8)
        checkin_summary = get_checkin_summary(st.session_state.user["id"], limit=8)
        if not recent_checkins:
            empty_state(
                "Aún no has registrado check-ins",
                "Completa el bloque semanal desde Inicio para medir energía, adherencia y descanso con algo más de contexto.",
            )
        else:
            render_metric_cards(
                [
                    {"label": "Semanas", "value": checkin_summary["count"], "color": "#c0e22a"},
                    {"label": "Energía media", "value": _format_metric_value(checkin_summary["avg_energy"], 1), "unit": "/5", "color": "#ff8a4c"},
                    {"label": "Entreno medio", "value": _format_metric_value(checkin_summary["avg_training"], 1), "unit": "/5", "color": "#1af0a0"},
                    {"label": "Estrés medio", "value": _format_metric_value(checkin_summary["avg_stress"], 1), "unit": "/5", "color": "#6fe3ff"},
                ],
                wrap_at=4,
            )

            checkin_df = pd.DataFrame(recent_checkins)
            trend_df = checkin_df.copy()
            trend_df["week_start"] = pd.to_datetime(trend_df["week_start"]).dt.strftime("%d/%m")
            melted_df = trend_df.rename(
                columns={
                    "week_start": "Semana",
                    "energy_level": "Energía",
                    "adherence_training": "Entreno",
                    "adherence_nutrition": "Nutrición",
                }
            )[["Semana", "Energía", "Entreno", "Nutrición"]].melt(
                id_vars="Semana",
                var_name="Métrica",
                value_name="Valor",
            )
            fig = px.line(
                melted_df,
                x="Semana",
                y="Valor",
                color="Métrica",
                markers=True,
                template="plotly_dark",
                color_discrete_map={
                    "Energía": "#ff8a4c",
                    "Entreno": "#c0e22a",
                    "Nutrición": "#1af0a0",
                },
            )
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")

            checkin_df["week_start"] = pd.to_datetime(checkin_df["week_start"]).dt.strftime("%d/%m/%Y")
            checkin_df["coach_feedback"] = checkin_df["coach_comment"].fillna("")
            checkin_df["coach_focus_label"] = checkin_df["coach_focus_label"].fillna("")
            render_dataframe(
                checkin_df[["week_start", "energy_level", "adherence_training", "adherence_nutrition", "sleep_hours", "stress_level", "coach_focus_label", "coach_feedback", "notes"]],
                width="stretch",
                hide_index=True,
                column_config={
                    "week_start": st.column_config.TextColumn("Semana"),
                    "energy_level": st.column_config.NumberColumn("Energía", format="%d/5"),
                    "adherence_training": st.column_config.NumberColumn("Entreno", format="%d/5"),
                    "adherence_nutrition": st.column_config.NumberColumn("Nutrición", format="%d/5"),
                    "sleep_hours": st.column_config.NumberColumn("Sueño (h)", format="%.1f"),
                    "stress_level": st.column_config.NumberColumn("Estrés", format="%d/5"),
                    "coach_focus_label": st.column_config.TextColumn("Enfoque coach"),
                    "coach_feedback": st.column_config.TextColumn("Feedback coach"),
                    "notes": st.column_config.TextColumn("Notas"),
                },
            )

    elif page == "nutricion":
        render_page_header("Tu Nutrición", "Check-ins diarios, contexto y revisión con tu entrenador", icon="restaurant")
        from spg.services_refactor.nutrition import (
            get_daily_stats,
            get_nutrition_day_templates,
            get_nutrition_history,
            get_nutrition_summary,
            get_nutrition_weekly_guidance,
            log_nutrition,
        )
        from spg.services_refactor.planning import get_active_plan
        from spg.services_refactor.user import get_client_coaches

        user_id = st.session_state.user["id"]
        _ensure_nutrition_form_state()
        nutrition_templates = {template["id"]: template for template in get_nutrition_day_templates()}
        stats = get_daily_stats(user_id)
        nutrition_summary = get_nutrition_summary(user_id, days=7)
        nutrition_guidance = get_nutrition_weekly_guidance(user_id, days=7)
        nutrition_plan = get_active_plan(user_id, "nutrition")
        linked_coaches = get_client_coaches(user_id)
        history = get_nutrition_history(user_id, limit=12)

        nutrition_tabs = st.tabs(["Visión general", "Registrar check-in", "Historial y feedback"])
        with nutrition_tabs[0]:
            _render_nutrition_overview_tab(
                st.session_state.user,
                stats,
                nutrition_summary,
                nutrition_guidance,
                nutrition_plan,
                linked_coaches,
            )
        with nutrition_tabs[1]:
            _render_nutrition_register_tab(
                user_id,
                linked_coaches,
                nutrition_templates,
                log_nutrition,
            )
        with nutrition_tabs[2]:
            _render_nutrition_history_tab(history)

    elif page == "recursos":
        render_page_header("Librería de Ejercicios", icon="library_books")
        from spg.services_refactor.library import EXERCISE_LEVELS, RESOURCE_FILTER_OPTIONS, get_exercise_categories, get_exercises

        search_col, category_col, level_col, resource_col = st.columns([2, 1, 1, 1])
        search = search_col.text_input("Buscar ejercicio...", placeholder="Ej: jalón, mancuerna o core")
        cat = category_col.selectbox("Categoría", ["Todos"] + get_exercise_categories())
        level = level_col.selectbox("Nivel", ["Todos"] + EXERCISE_LEVELS)
        resource_label = resource_col.selectbox("Recursos", list(RESOURCE_FILTER_OPTIONS.keys()))

        exercises = get_exercises(
            query=search,
            category=cat,
            level=level,
            resource_filter=RESOURCE_FILTER_OPTIONS[resource_label],
        )

        render_metric_cards(
            [
                {"label": "Resultados", "value": len(exercises), "color": "#c0e22a", "icon": "exercise"},
                {"label": "Con vídeo", "value": sum(1 for exercise in exercises if exercise.get("video_url")), "color": "#6fe3ff", "icon": "monitoring"},
                {"label": "Con guía", "value": sum(1 for exercise in exercises if exercise.get("instructions")), "color": "#1af0a0", "icon": "library_books"},
                {"label": "Categorías", "value": len({exercise["category"] for exercise in exercises}), "color": "#ff8a4c", "icon": "folder"},
            ],
            wrap_at=4,
        )

        if not exercises:
            empty_state(
                "No hay ejercicios con ese filtro",
                "Prueba con otra categoría, nivel o una búsqueda más amplia.",
            )

        for ex in exercises:
            with st.expander(f"**{ex['name']}** - {ex['level']}"):
                preview_col, body_col = st.columns([1.05, 1.55])
                with preview_col:
                    render_exercise_thumbnail(ex)
                with body_col:
                    st.write(f"**Categoría:** {ex['category']}")
                    st.write(f"**Equipamiento:** {ex['equipment'] or 'Sin equipo'}")
                    if ex.get('instructions'):
                        st.write(f"**Instrucciones:** {ex['instructions']}")
                    if ex.get('video_url'):
                        st.caption("Vídeo disponible debajo.")
                    else:
                        st.caption("Sin vídeo disponible todavía. La miniatura se genera automáticamente.")
                if ex.get("video_url"):
                    with st.expander("Ver demostración", expanded=False):
                        render_exercise_video_panel(ex, title="Vídeo de referencia")

    elif page == "mensajes":
        from spg.ui.messages import show_messages_page
        show_messages_page(st.session_state.user['id'])

    elif page == "perfil":
        from spg.ui.profile import show_profile_page
        show_profile_page(st.session_state.user['id'], st.session_state.role)
    else:
        st.warning(f"La página '{page}' aún está en desarrollo.")
