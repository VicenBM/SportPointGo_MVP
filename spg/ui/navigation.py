from spg.ui.iconography import get_page_icon

ROLE_DEFAULT_PAGE = {
    "admin": "panel",
    "coach": "panel",
    "client": "inicio",
}

ROLE_NAV_ITEMS = {
    "coach": [
        {"id": "panel", "label": "Panel", "icon": get_page_icon("panel"), "summary": "Prioriza clientes, alertas y decisiones operativas."},
        {"id": "clientes", "label": "Clientes", "icon": get_page_icon("clientes"), "summary": "Gestiona cartera, expedientes y seguimiento individual."},
        {"id": "ejercicios", "label": "Ejercicios", "icon": get_page_icon("ejercicios"), "summary": "Mantén el catálogo listo para construir planes sin fricción."},
        {"id": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "summary": "Responde conversaciones y coordina el seguimiento."},
        {"id": "perfil", "label": "Perfil", "icon": get_page_icon("perfil"), "summary": "Ajusta marca, suscripción y datos de cuenta."},
    ],
    "client": [
        {"id": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "summary": "Resumen diario con plan, check-in y foco de acción."},
        {"id": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "summary": "Registra sesiones y sigue el plan activo con claridad."},
        {"id": "nutricion", "label": "Nutrición", "icon": get_page_icon("nutricion"), "summary": "Anota ingestas y conecta alimentación con progreso."},
        {"id": "progreso", "label": "Progreso", "icon": get_page_icon("progreso"), "summary": "Revisa peso, check-ins y tendencias de evolución."},
        {"id": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "summary": "Habla con tu entrenador sin salir del contexto."},
        {"id": "recursos", "label": "Recursos", "icon": get_page_icon("recursos"), "summary": "Consulta ejercicios, variantes y material de apoyo."},
        {"id": "perfil", "label": "Perfil", "icon": get_page_icon("perfil"), "summary": "Actualiza datos, objetivos y foto de perfil."},
    ],
}

ROLE_PAGE_GUIDES = {
    "coach": {
        "panel": {
            "eyebrow": "Command center",
            "title": "Panel del entrenador",
            "summary": "Supervisa clientes con más fricción, responde rápido y salta a la siguiente acción sin perder contexto.",
            "actions": [
                {"page": "clientes", "label": "Clientes prioritarios", "icon": get_page_icon("clientes"), "help": "Abre la cartera y revisa alertas."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Responde conversaciones activas."},
                {"page": "ejercicios", "label": "Ejercicios", "icon": get_page_icon("ejercicios"), "help": "Actualiza la librería de ejercicios."},
            ],
        },
        "clientes": {
            "eyebrow": "Seguimiento",
            "title": "Cartera de clientes",
            "summary": "Abre fichas, revisa evolución y actúa sobre lo urgente antes de que escale.",
            "actions": [
                {"page": "panel", "label": "Volver al panel", "icon": get_page_icon("panel"), "help": "Recupera la vista de priorización."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Sigue la conversación con clientes."},
                {"page": "ejercicios", "label": "Ejercicios", "icon": get_page_icon("ejercicios"), "help": "Mantén la librería lista para planes."},
            ],
        },
        "ejercicios": {
            "eyebrow": "Catálogo",
            "title": "Biblioteca de ejercicios",
            "summary": "Mantén el catálogo limpio para escalar planes sin repetir trabajo manual.",
            "actions": [
                {"page": "clientes", "label": "Clientes", "icon": get_page_icon("clientes"), "help": "Vuelve a la gestión de cartera."},
                {"page": "panel", "label": "Panel", "icon": get_page_icon("panel"), "help": "Recupera la vista prioritaria."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Atiende conversaciones abiertas."},
            ],
        },
        "mensajes": {
            "eyebrow": "Comunicación",
            "title": "Mensajes",
            "summary": "Responde conversaciones y coordina el seguimiento sin salir del flujo.",
            "actions": [
                {"page": "clientes", "label": "Clientes", "icon": get_page_icon("clientes"), "help": "Abre el contexto de un cliente."},
                {"page": "panel", "label": "Panel", "icon": get_page_icon("panel"), "help": "Vuelve a la priorización diaria."},
                {"page": "perfil", "label": "Perfil", "icon": get_page_icon("perfil"), "help": "Revisa la marca y la cuenta."},
            ],
        },
        "perfil": {
            "eyebrow": "Marca y cuenta",
            "title": "Perfil profesional",
            "summary": "Ajusta marca, suscripción y presencia comercial sin tocar el código.",
            "actions": [
                {"page": "panel", "label": "Panel", "icon": get_page_icon("panel"), "help": "Vuelve a la vista operativa."},
                {"page": "clientes", "label": "Clientes", "icon": get_page_icon("clientes"), "help": "Revisa clientes y seguimiento."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Atiende conversaciones activas."},
            ],
        },
    },
    "client": {
        "inicio": {
            "eyebrow": "Tu día",
            "title": "Resumen de hoy",
            "summary": "Entreno, nutrición y check-in semanal en una sola vista para decidir qué conviene hacer ahora.",
            "actions": [
                {"page": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "help": "Registra tu sesión o abre el plan."},
                {"page": "nutricion", "label": "Nutrición", "icon": get_page_icon("nutricion"), "help": "Abre tus check-ins y feedback del coach."},
                {"page": "progreso", "label": "Progreso", "icon": get_page_icon("progreso"), "help": "Consulta evolución y tendencias."},
            ],
        },
        "entreno": {
            "eyebrow": "Sesión",
            "title": "Entrenamiento",
            "summary": "Registra sesiones y sigue el plan activo para mantener consistencia sin perder contexto.",
            "actions": [
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Vuelve al resumen diario."},
                {"page": "nutricion", "label": "Nutrición", "icon": get_page_icon("nutricion"), "help": "Conecta el entreno con el contexto del día."},
                {"page": "progreso", "label": "Progreso", "icon": get_page_icon("progreso"), "help": "Mira evolución y check-ins."},
            ],
        },
        "nutricion": {
            "eyebrow": "Nutrición",
            "title": "Check-in nutricional",
            "summary": "Registra check-ins diarios con contexto mínimo y feedback del coach sin perder el hilo del plan.",
            "actions": [
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Vuelve al resumen de hoy."},
                {"page": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "help": "Relaciona comida y entrenamiento."},
                {"page": "progreso", "label": "Progreso", "icon": get_page_icon("progreso"), "help": "Revisa cómo evolucionan tus check-ins."},
            ],
        },
        "progreso": {
            "eyebrow": "Evolución",
            "title": "Tu progreso",
            "summary": "Analiza peso, check-ins y tendencias para entender si el plan está funcionando.",
            "actions": [
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Recupera la visión diaria."},
                {"page": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "help": "Ve el bloque de sesiones."},
                {"page": "nutricion", "label": "Nutrición", "icon": get_page_icon("nutricion"), "help": "Revisa tu registro alimentario."},
            ],
        },
        "mensajes": {
            "eyebrow": "Soporte",
            "title": "Mensajes",
            "summary": "Habla con tu entrenador sin salir del contexto de tu seguimiento.",
            "actions": [
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Vuelve a la vista principal."},
                {"page": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "help": "Consulta el plan activo."},
                {"page": "perfil", "label": "Perfil", "icon": get_page_icon("perfil"), "help": "Revisa tus datos de cuenta."},
            ],
        },
        "recursos": {
            "eyebrow": "Aprendizaje",
            "title": "Librería de ejercicios",
            "summary": "Consulta variantes, equipamiento y vídeos para entrenar con menos fricción.",
            "actions": [
                {"page": "entreno", "label": "Entreno", "icon": get_page_icon("entreno"), "help": "Lleva recursos al entrenamiento."},
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Vuelve al resumen diario."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Pregunta a tu entrenador."},
            ],
        },
        "perfil": {
            "eyebrow": "Ajustes",
            "title": "Perfil",
            "summary": "Actualiza tus datos, objetivos y foto sin perder el hilo del seguimiento.",
            "actions": [
                {"page": "inicio", "label": "Inicio", "icon": get_page_icon("inicio"), "help": "Vuelve al resumen principal."},
                {"page": "progreso", "label": "Progreso", "icon": get_page_icon("progreso"), "help": "Comprueba tu evolución."},
                {"page": "mensajes", "label": "Mensajes", "icon": get_page_icon("mensajes"), "help": "Abre la conversación con tu coach."},
            ],
        },
    },
}


def _resolve_role(role):
    return "coach" if role in {"coach", "admin"} else "client"


def get_default_page(role):
    return ROLE_DEFAULT_PAGE.get(_resolve_role(role), ROLE_DEFAULT_PAGE["client"])


def get_navigation_items(role):
    resolved_role = _resolve_role(role)
    return [dict(item) for item in ROLE_NAV_ITEMS.get(resolved_role, ROLE_NAV_ITEMS["client"])]


def get_navigation_item(role, page_id):
    normalized_page = normalize_current_page(role, page_id)
    return next((item for item in get_navigation_items(role) if item["id"] == normalized_page), None)


def normalize_current_page(role, current_page):
    normalized_page = str(current_page or "").strip()
    if any(item["id"] == normalized_page for item in get_navigation_items(role)):
        return normalized_page
    return get_default_page(role)


def get_page_guide(role, page_id):
    resolved_role = _resolve_role(role)
    normalized_page = normalize_current_page(role, page_id)
    role_guides = ROLE_PAGE_GUIDES.get(resolved_role, ROLE_PAGE_GUIDES["client"])
    guide = role_guides.get(normalized_page) or role_guides[get_default_page(role)]
    return {
        "eyebrow": guide["eyebrow"],
        "title": guide["title"],
        "summary": guide["summary"],
        "actions": [dict(action) for action in guide.get("actions", [])],
    }
