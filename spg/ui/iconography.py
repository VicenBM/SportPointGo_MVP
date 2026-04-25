from html import escape
from urllib.parse import quote

PAGE_ICONS = {
    "inicio": "home",
    "entreno": "fitness_center",
    "nutricion": "restaurant",
    "progreso": "monitoring",
    "mensajes": "forum",
    "recursos": "library_books",
    "perfil": "person",
    "panel": "dashboard",
    "clientes": "group",
    "ejercicios": "exercise",
}

ROLE_ICONS = {
    "admin": "dashboard",
    "coach": "fitness_center",
    "client": "person",
}

INLINE_SVG_ICONS = {
    "home": """
        <path d="M3 10.5L12 3l9 7.5" />
        <path d="M5 9.5V21h14V9.5" />
    """,
    "fitness_center": """
        <path d="M4 10v4" />
        <path d="M7 8v8" />
        <path d="M17 8v8" />
        <path d="M20 10v4" />
        <path d="M7 12h10" />
    """,
    "restaurant": """
        <path d="M6 3v8" />
        <path d="M9 3v8" />
        <path d="M6 7h3" />
        <path d="M7.5 11v10" />
        <path d="M16 3c1.7 2.2 1.7 5.8 0 8" />
        <path d="M16 11v10" />
    """,
    "monitoring": """
        <path d="M4 20V10" />
        <path d="M10 20V6" />
        <path d="M16 20V13" />
        <path d="M22 20V4" />
    """,
    "forum": """
        <path d="M4 6h16v10H9l-5 4V6z" />
        <path d="M8 10h8" />
        <path d="M8 13h5" />
    """,
    "library_books": """
        <path d="M5 4h10a3 3 0 013 3v13H8a3 3 0 00-3 3V4z" />
        <path d="M8 7h8" />
        <path d="M8 11h8" />
    """,
    "person": """
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5 20a7 7 0 0114 0" />
    """,
    "dashboard": """
        <rect x="4" y="4" width="7" height="7" rx="1.5" />
        <rect x="13" y="4" width="7" height="4" rx="1.5" />
        <rect x="13" y="10" width="7" height="10" rx="1.5" />
        <rect x="4" y="13" width="7" height="7" rx="1.5" />
    """,
    "group": """
        <circle cx="9" cy="9" r="3" />
        <circle cx="17" cy="10" r="2.5" />
        <path d="M3.5 20a5.5 5.5 0 0111 0" />
        <path d="M14 20a4.5 4.5 0 018 0" />
    """,
    "exercise": """
        <path d="M5 6l3 3-2 2-3-3 2-2z" />
        <path d="M16 13l3 3-2 2-3-3 2-2z" />
        <path d="M9 8l6 6" />
        <path d="M7 12l5-5" />
        <path d="M12 17l5-5" />
    """,
    "schedule": """
        <circle cx="12" cy="12" r="8" />
        <path d="M12 7v5l3 2" />
    """,
    "bar_chart": """
        <path d="M5 20V11" />
        <path d="M12 20V6" />
        <path d="M19 20v-8" />
    """,
    "insights": """
        <path d="M4 18l5-6 4 3 6-8" />
        <path d="M17 7h2v2" />
        <path d="M4 20h16" />
    """,
    "local_fire_department": """
        <path d="M13.5 3c.5 2-1 3.5-1 5 0 1.2.8 2.2 2 2.7-.2-2.2 1.3-3.2 2.5-4.7 1.7 1.7 3 4 3 6.8A7 7 0 116.5 8.8C8.2 8 9.7 6.8 10.2 4.5 11 5.2 11.9 6.3 12 8c1-.9 1.4-2.6 1.5-5z" />
    """,
    "mail": """
        <rect x="4" y="6" width="16" height="12" rx="2" />
        <path d="M5 8l7 5 7-5" />
    """,
    "folder": """
        <path d="M3 7h6l2 2h10v9a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
    """,
    "edit_note": """
        <path d="M5 5h10" />
        <path d="M5 9h10" />
        <path d="M5 13h7" />
        <path d="M14 18l5-5 2 2-5 5-3 1 1-3z" />
    """,
    "checklist": """
        <path d="M9 6h10" />
        <path d="M9 12h10" />
        <path d="M9 18h10" />
        <path d="M4 6l1.5 1.5L7.5 5" />
        <path d="M4 12l1.5 1.5L7.5 11" />
        <path d="M4 18l1.5 1.5L7.5 17" />
    """,
    "logout": """
        <path d="M10 4H6a2 2 0 00-2 2v12a2 2 0 002 2h4" />
        <path d="M14 16l4-4-4-4" />
        <path d="M18 12H9" />
    """,
    "chat": """
        <path d="M4 6h16v9H8l-4 3V6z" />
        <path d="M8 10h8" />
    """,
}


def get_page_icon(page_id, default="dashboard"):
    return PAGE_ICONS.get(page_id, default)


def get_role_icon(role, default="person"):
    return ROLE_ICONS.get(role, default)


def streamlit_icon(icon_name):
    return f":material/{icon_name}:"


def _icon_class_name(icon_name):
    return f"spg-icon-{str(icon_name).replace('_', '-')}"


def _icon_data_uri(icon_name):
    svg_body = INLINE_SVG_ICONS.get(icon_name)
    if not svg_body:
        return None

    svg_markup = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
        "fill='none' stroke='currentColor' stroke-width='1.85' "
        "stroke-linecap='round' stroke-linejoin='round'>"
        f"{svg_body}"
        "</svg>"
    )
    return "data:image/svg+xml;utf8," + quote(svg_markup)


def build_icon_css_rules():
    rules = []
    for icon_name in INLINE_SVG_ICONS:
        data_uri = _icon_data_uri(icon_name)
        rules.append(f".{_icon_class_name(icon_name)} {{ --icon-mask: url(\"{data_uri}\"); }}")
    return "\n".join(rules)


def material_icon_html(icon_name, *, size=20, filled=False, extra_class=""):
    del filled
    data_uri = _icon_data_uri(icon_name)
    if not data_uri:
        return ""
    classes = " ".join(filter(None, ["spg-inline-icon", _icon_class_name(icon_name), extra_class]))
    return (
        f"<span class=\"{classes}\" style=\"--icon-size:{int(size)}px;\" aria-hidden=\"true\"></span>"
    )
