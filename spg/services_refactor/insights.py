from spg.services_refactor.checkins import get_current_week_checkin
from spg.services_refactor.habits import get_daily_habits, get_habit_summary
from spg.services_refactor.nutrition import get_nutrition_summary
from spg.services_refactor.planning import get_active_plan, get_workout_summary
from spg.services_refactor.user import get_coach_clients

OPERATIONAL_STATE_META = {
    "access_pending": ("Acceso pendiente", "#9fc7ff"),
    "followup_overdue": ("Seguimiento vencido", "#ff7a59"),
    "checkin_review": ("Revisar check-in", "#ffb347"),
    "attention": ("Atención inmediata", "#ff8a4c"),
    "followup_open": ("Seguimiento operativo", "#c0e22a"),
    "messages": ("Mensajes pendientes", "#1af0a0"),
    "stable": ("Operativo", "#6fe3ff"),
    "archived": ("Archivado", "#7d8794"),
}


def _normalize_score(value, scale_max):
    if not scale_max:
        return 0.0
    return max(0.0, min(float(value or 0) / float(scale_max), 1.0))


def _score_sleep(sleep_hours):
    if sleep_hours is None:
        return 0.55
    if sleep_hours >= 8:
        return 1.0
    if sleep_hours >= 7:
        return 0.82
    if sleep_hours >= 6:
        return 0.55
    return 0.25


def _score_stress(stress_level):
    if stress_level is None:
        return 0.55
    return max(0.0, min((6 - float(stress_level)) / 5.0, 1.0))


def _determine_primary_focus(
    *,
    workout_summary,
    nutrition_summary,
    habit_summary,
    current_checkin,
    has_workout_plan,
    has_nutrition_plan,
):
    if not has_workout_plan or not has_nutrition_plan:
        return "structure"
    if current_checkin and (((current_checkin.get("stress_level") or 0) >= 4) or ((current_checkin.get("sleep_hours") or 0) and (current_checkin.get("sleep_hours") or 0) < 6.5)):
        return "recovery"
    if (habit_summary.get("low_days") or 0) >= 2 or (habit_summary.get("avg_score") or 0) < 3:
        return "habits"
    if current_checkin and (current_checkin.get("adherence_nutrition") or 0) <= 2:
        return "nutrition"
    if current_checkin and (current_checkin.get("adherence_training") or 0) <= 2:
        return "training"
    if (nutrition_summary.get("logged_days") or 0) < 4:
        return "nutrition"
    if (workout_summary.get("session_count") or 0) == 0:
        return "training"
    return "momentum"


def _focus_meta(primary_focus):
    mapping = {
        "structure": ("Estructura base", "#9fc7ff"),
        "recovery": ("Recuperación", "#ff8a4c"),
        "habits": ("Hábitos base", "#c0e22a"),
        "nutrition": ("Nutrición", "#1af0a0"),
        "training": ("Entreno", "#6fe3ff"),
        "momentum": ("Mantener impulso", "#6fe3ff"),
    }
    return mapping.get(primary_focus, mapping["momentum"])


def _determine_operational_state(client, readiness):
    if client.get("status") == "inactive":
        return "archived"
    if client.get("password_reset_required"):
        return "access_pending"
    if (client.get("overdue_followups") or 0) > 0:
        return "followup_overdue"
    if readiness.get("needs_review"):
        return "checkin_review"
    if readiness.get("readiness_score", 100) < 50:
        return "attention"
    if (client.get("open_followups") or 0) > 0:
        return "followup_open"
    if (client.get("unread_messages") or 0) > 0:
        return "messages"
    return "stable"


def _build_operational_next_step(client, readiness, state_key):
    unread_messages = client.get("unread_messages") or 0
    overdue_followups = client.get("overdue_followups") or 0
    open_followups = client.get("open_followups") or 0

    if state_key == "access_pending":
        return "Cierra el acceso inicial: el cliente sigue con contraseña temporal pendiente."
    if state_key == "followup_overdue":
        plural = "s" if overdue_followups != 1 else ""
        return f"Hay {overdue_followups} seguimiento{plural} vencido{plural}. Conviene cerrar o reprogramar hoy."
    if state_key == "checkin_review":
        return "Revisa el check-in semanal y devuelve una indicación concreta para la semana."
    if state_key == "messages":
        plural = "s" if unread_messages != 1 else ""
        return f"Tienes {unread_messages} mensaje{plural} pendiente{plural}. Mantén la cadencia de respuesta."
    if state_key == "followup_open":
        plural = "s" if open_followups != 1 else ""
        return f"Hay {open_followups} seguimiento{plural} abierto{plural}. Mantén el cierre operativo."

    guidance_pool = readiness.get("priority_lines") or readiness.get("win_lines") or []
    if guidance_pool:
        return guidance_pool[0]
    return "Sin señales urgentes ahora mismo. Mantén consistencia y seguimiento."


def _build_queue_score(client, readiness, state_key):
    score = 100 - (readiness.get("readiness_score") or 0)
    score += min((client.get("unread_messages") or 0) * 4, 16)
    score += min((client.get("open_followups") or 0) * 5, 15)
    score += min((client.get("overdue_followups") or 0) * 12, 24)
    if client.get("password_reset_required"):
        score += 16
    if readiness.get("needs_review"):
        score += 15
    if state_key == "attention":
        score += 10
    if state_key == "followup_overdue":
        score += 8
    if state_key == "archived":
        score = 0
    return round(score, 1)


def build_client_operational_snapshot(client):
    if client.get("status") == "inactive":
        return {
            **client,
            "readiness_score": None,
            "readiness_status": "Archivado",
            "focus_label": "Sin seguimiento activo",
            "focus_key": None,
            "focus_accent": "#7d8794",
            "priority_lines": [],
            "win_lines": [],
            "needs_review": False,
            "operational_state_key": "archived",
            "operational_state_label": OPERATIONAL_STATE_META["archived"][0],
            "operational_accent": OPERATIONAL_STATE_META["archived"][1],
            "queue_score": 0,
            "next_step": "Cliente archivado. Reactívalo cuando vuelva a estar en seguimiento activo.",
        }

    readiness = build_client_readiness(client["id"])
    state_key = _determine_operational_state(client, readiness)
    state_label, state_accent = OPERATIONAL_STATE_META[state_key]
    return {
        **client,
        "readiness_score": readiness["readiness_score"],
        "readiness_status": readiness["status"],
        "focus_label": readiness["focus_label"],
        "focus_key": readiness["primary_focus"],
        "focus_accent": readiness["accent"],
        "priority_lines": readiness["priority_lines"],
        "win_lines": readiness["win_lines"],
        "needs_review": readiness["needs_review"],
        "operational_state_key": state_key,
        "operational_state_label": state_label,
        "operational_accent": state_accent,
        "queue_score": _build_queue_score(client, readiness, state_key),
        "next_step": _build_operational_next_step(client, readiness, state_key),
    }


def build_coach_operational_roster(coach_id, *, include_inactive=False, limit=None):
    clients = get_coach_clients(coach_id, include_inactive=include_inactive)
    roster = [build_client_operational_snapshot(client) for client in clients]
    roster.sort(
        key=lambda item: (
            -item["queue_score"],
            item["full_name"].lower(),
        )
    )
    if limit is not None:
        return roster[:limit]
    return roster


def get_coach_operational_summary(coach_id):
    roster = build_coach_operational_roster(coach_id, include_inactive=False)
    return {
        "attention_clients": sum(1 for item in roster if item["operational_state_key"] in {"attention", "followup_overdue"}),
        "review_clients": sum(1 for item in roster if item["operational_state_key"] == "checkin_review"),
        "access_pending": sum(1 for item in roster if item.get("password_reset_required")),
        "stable_clients": sum(1 for item in roster if item["operational_state_key"] == "stable"),
        "roster_size": len(roster),
    }


def build_client_readiness_from_signals(
    *,
    workout_summary,
    nutrition_summary,
    habit_summary,
    current_checkin,
    today_habits,
    has_workout_plan,
    has_nutrition_plan,
):
    workout_score = _normalize_score(min(workout_summary.get("session_count", 0), 3), 3)
    nutrition_score = _normalize_score(min(nutrition_summary.get("logged_days", 0), 5), 5)
    habit_score = _normalize_score(habit_summary.get("avg_score", 0), habit_summary.get("max_score", 5))
    energy_score = _normalize_score((current_checkin or {}).get("energy_level", 3), 5)
    training_adherence_score = _normalize_score((current_checkin or {}).get("adherence_training", 3), 5)
    nutrition_adherence_score = _normalize_score((current_checkin or {}).get("adherence_nutrition", 3), 5)
    stress_score = _score_stress((current_checkin or {}).get("stress_level"))
    sleep_score = _score_sleep((current_checkin or {}).get("sleep_hours"))
    plan_score = 1.0 if has_workout_plan and has_nutrition_plan else 0.5 if has_workout_plan or has_nutrition_plan else 0.0

    readiness_score = round(
        (
            workout_score * 0.18
            + nutrition_score * 0.15
            + habit_score * 0.22
            + energy_score * 0.12
            + training_adherence_score * 0.1
            + nutrition_adherence_score * 0.08
            + stress_score * 0.07
            + sleep_score * 0.04
            + plan_score * 0.04
        )
        * 100
    )

    if readiness_score >= 78:
        status = "Muy sólido"
    elif readiness_score >= 62:
        status = "Estable"
    elif readiness_score >= 45:
        status = "Con margen"
    else:
        status = "Atención"

    primary_focus = _determine_primary_focus(
        workout_summary=workout_summary,
        nutrition_summary=nutrition_summary,
        habit_summary=habit_summary,
        current_checkin=current_checkin,
        has_workout_plan=has_workout_plan,
        has_nutrition_plan=has_nutrition_plan,
    )
    focus_label, accent = _focus_meta(primary_focus)

    priority_lines = []
    if not has_workout_plan:
        priority_lines.append("No tienes plan de entrenamiento activo. Conviene ordenar la semana desde una estructura base.")
    if not has_nutrition_plan:
        priority_lines.append("Falta un marco nutricional activo. Te ayudará a decidir mejor durante la semana.")
    if not current_checkin:
        priority_lines.append("Aún no has enviado el check-in semanal. Sin eso el seguimiento pierde contexto.")
    else:
        if (current_checkin.get("stress_level") or 0) >= 4:
            priority_lines.append("Tu estrés está alto. Ajusta carga y protege el descanso antes de apretar más.")
        if (current_checkin.get("sleep_hours") or 0) and (current_checkin.get("sleep_hours") or 0) < 6.5:
            priority_lines.append("Estás durmiendo poco. La recuperación es el primer cuello de botella.")
        if (current_checkin.get("adherence_training") or 0) <= 2:
            priority_lines.append("La adherencia al entreno está baja. Busca dos sesiones realistas antes que más ambición.")
        if (current_checkin.get("adherence_nutrition") or 0) <= 2:
            priority_lines.append("La adherencia nutricional está baja. Simplifica decisiones y repite básicos.")

    if (habit_summary.get("logged_days") or 0) == 0:
        priority_lines.append("No has registrado hábitos diarios esta semana. Empieza por una señal mínima al día.")
    elif (habit_summary.get("low_days") or 0) >= 2:
        priority_lines.append("Has acumulado varios días flojos en hábitos base. Ahí está la mayor palanca de mejora.")
    elif today_habits and today_habits.get("missing_labels"):
        priority_lines.append("Hoy todavía quedan hábitos clave pendientes: " + ", ".join(today_habits["missing_labels"]) + ".")

    if (workout_summary.get("session_count") or 0) == 0:
        priority_lines.append("Todavía no has entrenado en 7 días. Haz una sesión simple antes de pensar en volumen.")
    if (nutrition_summary.get("logged_days") or 0) < 4:
        priority_lines.append("Tu registro nutricional aún es corto. Cuatro días ya cambian mucho la calidad del seguimiento.")

    win_lines = []
    if has_workout_plan:
        win_lines.append("Tienes una estructura de entrenamiento activa.")
    if has_nutrition_plan:
        win_lines.append("Tienes una referencia nutricional activa.")
    if (workout_summary.get("session_count") or 0) >= 2:
        win_lines.append(f"Llevas {workout_summary['session_count']} sesiones en la última semana.")
    if (nutrition_summary.get("logged_days") or 0) >= 4:
        win_lines.append(f"Ya has registrado nutrición {nutrition_summary['logged_days']} días esta semana.")
    if (habit_summary.get("avg_score") or 0) >= 4:
        win_lines.append(f"Tus hábitos base están en una media alta: {habit_summary['avg_score']}/{habit_summary.get('max_score', 5)}.")
    if current_checkin and (current_checkin.get("coach_comment") or "").strip():
        win_lines.append("Ya tienes feedback reciente del coach para orientar la semana.")

    if not win_lines:
        win_lines.append("Todavía no hay una base sólida esta semana. Empieza por una acción simple y repetible.")

    summary_lines = [
        f"Estado general: {status} · score {readiness_score}/100.",
        f"Foco principal: {focus_label}.",
    ]
    summary_lines.extend(priority_lines[:2] if priority_lines else win_lines[:2])

    return {
        "readiness_score": readiness_score,
        "status": status,
        "primary_focus": primary_focus,
        "focus_label": focus_label,
        "accent": accent,
        "priority_lines": priority_lines[:4],
        "win_lines": win_lines[:4],
        "summary_lines": summary_lines,
        "needs_attention": readiness_score < 50 or bool(priority_lines),
        "needs_review": bool((current_checkin or {}).get("needs_review")),
        "low_habit_days": habit_summary.get("low_days") or 0,
        "missing_plans": int(not has_workout_plan) + int(not has_nutrition_plan),
    }


def build_client_readiness(client_id):
    workout_summary = get_workout_summary(client_id, days=7)
    nutrition_summary = get_nutrition_summary(client_id, days=7)
    habit_summary = get_habit_summary(client_id, days=7)
    current_checkin = get_current_week_checkin(client_id)
    today_habits = get_daily_habits(client_id)
    has_workout_plan = bool(get_active_plan(client_id, "workout"))
    has_nutrition_plan = bool(get_active_plan(client_id, "nutrition"))
    return build_client_readiness_from_signals(
        workout_summary=workout_summary,
        nutrition_summary=nutrition_summary,
        habit_summary=habit_summary,
        current_checkin=current_checkin,
        today_habits=today_habits,
        has_workout_plan=has_workout_plan,
        has_nutrition_plan=has_nutrition_plan,
    )


def build_coach_priority_feed(coach_id, *, limit=8):
    roster = build_coach_operational_roster(coach_id, include_inactive=False, limit=limit)
    return [
        {
            "client_id": item["id"],
            "client_name": item["full_name"],
            "goal": item.get("goal") or "Sin objetivo definido",
            "status": item["readiness_status"],
            "focus_label": item["focus_label"],
            "accent": item["focus_accent"],
            "readiness_score": item["readiness_score"],
            "priority_score": item["queue_score"],
            "needs_review": item["needs_review"],
            "priority_lines": item["priority_lines"][:2],
            "win_lines": item["win_lines"][:1],
            "operational_state_label": item["operational_state_label"],
            "next_step": item["next_step"],
        }
        for item in roster
    ]


def get_coach_priority_summary(coach_id):
    feed = build_coach_priority_feed(coach_id, limit=50)
    return {
        "clients_needing_attention": sum(1 for item in feed if item["readiness_score"] < 50),
        "clients_pending_review": sum(1 for item in feed if item["needs_review"]),
        "clients_stable": sum(1 for item in feed if item["readiness_score"] >= 62),
        "feed_size": len(feed),
    }
