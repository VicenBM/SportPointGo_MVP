import base64
import os
from functools import lru_cache
from html import escape
from urllib.parse import parse_qs, quote, urlparse
from spg.ui.iconography import get_page_icon, get_role_icon, material_icon_html, streamlit_icon
from spg.ui.navigation import get_navigation_item, get_navigation_items, get_page_guide, normalize_current_page

LOGO_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logo.png")
DEFAULT_BRAND_NAME = "Sport Point Go"
DEFAULT_BRAND_ACCENT = "#c0e22a"
ROLE_LABELS = {
    "admin": "Administrador",
    "coach": "Entrenador",
    "client": "Cliente",
}


def _get_streamlit():
    import streamlit as st

    return st


def _render_html_block(markup):
    st = _get_streamlit()
    html_renderer = getattr(st, "html", None)
    if callable(html_renderer):
        html_renderer(markup)
    else:
        st.markdown(markup, unsafe_allow_html=True)


@lru_cache(maxsize=1)
def _get_logo_data_uri():
    if not os.path.exists(LOGO_PATH):
        return None
    with open(LOGO_PATH, "rb") as logo_file:
        encoded = base64.b64encode(logo_file.read()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _apply_dataframe_fallback_formatting(dataframe, column_config=None):
    formatted = dataframe.copy()
    rename_map = {}
    column_config = column_config or {}

    for column_name, config in column_config.items():
        if column_name not in formatted.columns or not isinstance(config, dict):
            continue

        label = config.get("label")
        if label:
            rename_map[column_name] = label

        type_config = config.get("type_config") or {}
        number_format = type_config.get("format")
        if number_format:
            formatted[column_name] = formatted[column_name].map(
                lambda value: ""
                if value is None or value != value
                else number_format % value
            )

    if rename_map:
        formatted = formatted.rename(columns=rename_map)

    return formatted


def render_dataframe(dataframe, *, width="stretch", hide_index=True, column_config=None):
    st = _get_streamlit()
    try:
        st.dataframe(
            dataframe,
            width=width,
            hide_index=hide_index,
            column_config=column_config,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "pyarrow.lib":
            raise

        fallback_df = _apply_dataframe_fallback_formatting(dataframe, column_config=column_config)
        st.caption("Vista simplificada de tabla: pyarrow no está disponible en este entorno.")
        _render_html_block(
            f"<div class='spg-table-wrap'>{fallback_df.to_html(index=not hide_index, escape=True, classes=['spg-table'])}</div>"
        )


def build_info_pill_html(label, value=None, tone="default"):
    safe_label = escape(str(label))
    safe_value = escape(str(value)) if value is not None else ""
    tone_class = f"spg-pill-{escape(str(tone))}"
    value_html = f"<strong>{safe_value}</strong>" if safe_value else ""
    return f"<span class='spg-pill {tone_class}'>{safe_label} {value_html}</span>"


def info_pill(label, value=None, tone="default"):
    _render_html_block(build_info_pill_html(label, value=value, tone=tone))


def build_pill_row_html(items):
    parts = []
    for item in items:
        if not item:
            continue
        parts.append(
            build_info_pill_html(
                item.get("label", ""),
                value=item.get("value"),
                tone=item.get("tone", "default"),
            )
        )
    return f"<div class='spg-pill-row'>{''.join(parts)}</div>"


def pill_row(items):
    _render_html_block(build_pill_row_html(items))


def build_glass_panel_html(title, lines=None, accent="var(--primary)"):
    safe_title = escape(str(title))
    lines = lines or []
    body = "".join(f"<li>{escape(str(line))}</li>" for line in lines if str(line).strip())
    if body:
        body = f"<ul>{body}</ul>"
    else:
        body = "<p>Sin contenido disponible.</p>"
    return (
        f"<div class=\"spg-panel\" style=\"--panel-accent:{accent}\">"
        f"<div class=\"spg-panel-title\">{safe_title}</div>"
        f"<div class=\"spg-panel-body\">{body}</div>"
        f"</div>"
    )


def glass_panel(title, lines=None, accent="var(--primary)"):
    _render_html_block(build_glass_panel_html(title, lines=lines, accent=accent))


def build_empty_state_html(title, description):
    return (
        f"<div class=\"spg-empty-state\">"
        f"<div class=\"spg-empty-title\">{escape(str(title))}</div>"
        f"<div class=\"spg-empty-description\">{escape(str(description))}</div>"
        f"</div>"
    )


def empty_state(title, description):
    _render_html_block(build_empty_state_html(title, description))


def _build_initials(value):
    tokens = [token for token in str(value or "").strip().split() if token]
    if not tokens:
        return "SP"
    initials = "".join(token[0] for token in tokens[:2]).upper()
    return initials or "SP"


def build_user_avatar_html(user_or_name, *, size=56):
    if isinstance(user_or_name, dict):
        full_name = user_or_name.get("full_name") or user_or_name.get("email") or "Usuario"
        profile_image = user_or_name.get("profile_image")
    else:
        full_name = str(user_or_name or "Usuario")
        profile_image = None

    safe_name = escape(full_name, quote=True)
    if profile_image:
        media_html = f"<img src=\"{escape(str(profile_image), quote=True)}\" alt=\"{safe_name}\" />"
    else:
        media_html = f"<span class=\"spg-avatar-fallback\">{escape(_build_initials(full_name))}</span>"

    return (
        f"<div class=\"spg-avatar\" style=\"--avatar-size:{int(size)}px;\" aria-label=\"{safe_name}\">"
        f"{media_html}</div>"
    )


def render_user_avatar(user_or_name, *, size=56):
    _render_html_block(build_user_avatar_html(user_or_name, size=size))


def build_brand_logo_html(logo_src, brand_name, *, width=84, extra_class=""):
    resolved_logo = str(logo_src or _get_logo_data_uri() or "")
    if not resolved_logo:
        return ""
    safe_src = escape(resolved_logo, quote=True)
    safe_name = escape(str(brand_name or DEFAULT_BRAND_NAME), quote=True)
    safe_class = escape(extra_class, quote=True).strip()
    class_name = "spg-brand-logo"
    if safe_class:
        class_name = f"{class_name} {safe_class}"
    return (
        f"<div class=\"{class_name}\" style=\"--brand-logo-width:{int(width)}px;\">"
        f"<img src=\"{safe_src}\" alt=\"{safe_name}\" />"
        f"</div>"
    )


def _extract_youtube_video_id(video_url):
    if not video_url:
        return None

    parsed = urlparse(str(video_url).strip())
    host = (parsed.netloc or "").lower()
    path_parts = [part for part in (parsed.path or "").split("/") if part]

    if host.endswith("youtu.be") and path_parts:
        return path_parts[0]

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if parsed.path == "/watch":
            return (parse_qs(parsed.query).get("v") or [None])[0]
        if path_parts and path_parts[0] in {"embed", "shorts", "live", "v"} and len(path_parts) > 1:
            return path_parts[1]

    return None


def _is_direct_video_file_url(video_url):
    if not video_url:
        return False
    path = (urlparse(str(video_url).strip()).path or "").lower()
    return path.endswith((".mp4", ".webm", ".ogg", ".mov", ".m4v"))


def _exercise_thumbnail_palette(category):
    normalized = str(category or "").lower()
    if "pierna" in normalized or "glúte" in normalized or "glute" in normalized:
        return ("#ff8a4c", "#ffd4b5")
    if "espalda" in normalized:
        return ("#6fe3ff", "#c9f6ff")
    if "pecho" in normalized or "brazo" in normalized:
        return ("#1af0a0", "#bff7df")
    if "hombro" in normalized:
        return ("#a58dff", "#e1d9ff")
    if "core" in normalized or "movilidad" in normalized:
        return ("#c0e22a", "#f1f8c2")
    if "cardio" in normalized:
        return ("#ffb347", "#ffe2a8")
    return ("#9fc7ff", "#dce9ff")


def _split_exercise_name_lines(name, *, max_lines=2, max_chars=18):
    words = [word for word in str(name or "Ejercicio").split() if word]
    if not words:
        return ["Ejercicio"]

    lines = []
    current = []
    for word in words:
        candidate = " ".join(current + [word]).strip()
        if current and len(candidate) > max_chars and len(lines) < max_lines - 1:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)

    if current:
        lines.append(" ".join(current))

    if len(lines) > max_lines:
        lines = lines[:max_lines]

    if len(lines) == max_lines and len(lines[-1]) > max_chars:
        lines[-1] = lines[-1][: max_chars - 1].rstrip() + "…"

    return lines


def _build_generated_exercise_thumbnail_src(exercise):
    exercise = exercise or {}
    accent, soft = _exercise_thumbnail_palette(exercise.get("category"))
    name_lines = _split_exercise_name_lines(exercise.get("name"))
    title_tspans = []
    for index, line in enumerate(name_lines):
        y = 122 + (index * 30)
        title_tspans.append(f"<tspan x='36' y='{y}'>{escape(line)}</tspan>")
    title_markup = "".join(title_tspans)
    category = escape(str(exercise.get("category") or "General"))
    level = escape(str(exercise.get("level") or "N/D"))
    equipment = escape(str(exercise.get("equipment") or "Sin equipo"))
    svg_markup = f"""
    <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 270'>
      <defs>
        <linearGradient id='bg' x1='0%' y1='0%' x2='100%' y2='100%'>
          <stop offset='0%' stop-color='{accent}' stop-opacity='0.94'/>
          <stop offset='100%' stop-color='#111318' stop-opacity='1'/>
        </linearGradient>
      </defs>
      <rect width='480' height='270' rx='28' fill='url(#bg)'/>
      <circle cx='404' cy='54' r='80' fill='{soft}' opacity='0.16'/>
      <circle cx='92' cy='238' r='90' fill='{soft}' opacity='0.1'/>
      <rect x='28' y='24' width='146' height='34' rx='17' fill='rgba(255,255,255,0.18)'/>
      <text x='44' y='46' font-size='18' font-family='Arial, sans-serif' fill='white' opacity='0.96'>{category}</text>
      <text x='36' y='96' font-size='18' font-family='Arial, sans-serif' fill='white' opacity='0.72'>Miniatura automática</text>
      <text x='36' y='122' font-size='28' font-family='Arial, sans-serif' font-weight='700' fill='white'>{title_markup}</text>
      <text x='36' y='220' font-size='18' font-family='Arial, sans-serif' fill='white' opacity='0.88'>{level}</text>
      <text x='36' y='246' font-size='16' font-family='Arial, sans-serif' fill='white' opacity='0.7'>{equipment}</text>
    </svg>
    """.strip()
    return "data:image/svg+xml;utf8," + quote(svg_markup)


def build_exercise_thumbnail_src(exercise):
    youtube_id = _extract_youtube_video_id((exercise or {}).get("video_url"))
    if youtube_id:
        return f"https://img.youtube.com/vi/{youtube_id}/hqdefault.jpg"
    return _build_generated_exercise_thumbnail_src(exercise)


def build_exercise_thumbnail_html(exercise, *, compact=False):
    safe_alt = escape(str((exercise or {}).get("name") or "Ejercicio"), quote=True)
    class_name = "spg-exercise-thumb spg-exercise-thumb-compact" if compact else "spg-exercise-thumb"
    return (
        f"<div class=\"{class_name}\">"
        f"<img src=\"{escape(build_exercise_thumbnail_src(exercise), quote=True)}\" alt=\"{safe_alt}\" loading=\"lazy\" />"
        f"</div>"
    )


def render_exercise_thumbnail(exercise, *, compact=False):
    _render_html_block(build_exercise_thumbnail_html(exercise, compact=compact))


def _exercise_level_tone(level):
    mapping = {
        "Principiante": "success",
        "Intermedio": "warning",
        "Avanzado": "danger",
    }
    return mapping.get(level, "default")


def build_exercise_catalog_card_html(exercise, *, active=False):
    exercise = exercise or {}
    safe_id = escape(str(exercise.get("id") or "N/D"))
    safe_name = escape(str(exercise.get("name") or "Ejercicio"))
    category_label = str(exercise.get("category") or "General")
    equipment_label = str(exercise.get("equipment") or "Sin equipo")
    safe_level = escape(str(exercise.get("level") or "N/D"))
    video_meta = describe_exercise_video(exercise)
    preview = str(exercise.get("instructions") or "Sin guía técnica cargada todavía.").strip()
    if len(preview) > 120:
        preview = preview[:117].rstrip() + "…"
    preview_html = escape(preview)
    card_classes = "spg-exercise-card spg-card"
    if active:
        card_classes += " spg-exercise-card-active"
    video_badge = ""
    if video_meta["has_video"]:
        video_badge = (
            "<div class=\"spg-exercise-card-video-flag\">"
            f"{escape(video_meta['source_label'])}"
            "</div>"
        )
    return (
        f"<article class=\"{card_classes}\">"
        "<div class=\"spg-exercise-card-thumb-wrap\">"
        f"{build_exercise_thumbnail_html(exercise)}"
        f"<div class=\"spg-exercise-card-id\">{safe_id}</div>"
        f"<div class=\"spg-exercise-card-level spg-exercise-card-level-{_exercise_level_tone(exercise.get('level'))}\">{safe_level}</div>"
        f"{video_badge}"
        "</div>"
        "<div class=\"spg-exercise-card-body\">"
        f"<div class=\"spg-exercise-card-name\">{safe_name}</div>"
        f"<div class=\"spg-exercise-card-preview\">{preview_html}</div>"
        f"<div class=\"spg-exercise-card-meta\">"
        f"{build_info_pill_html('Grupo', category_label, tone='highlight')}"
        f"{build_info_pill_html('Equipo', equipment_label, tone='info')}"
        "</div>"
        "<div class=\"spg-exercise-card-stats\">"
        "<div class=\"spg-exercise-card-stat\">"
        "<span class=\"spg-exercise-card-stat-label\">Vídeo</span>"
        f"<span class=\"spg-exercise-card-stat-value\">{'Sí' if video_meta['has_video'] else 'No'}</span>"
        "</div>"
        "<div class=\"spg-exercise-card-stat\">"
        "<span class=\"spg-exercise-card-stat-label\">Guía</span>"
        f"<span class=\"spg-exercise-card-stat-value\">{'Sí' if exercise.get('instructions') else 'No'}</span>"
        "</div>"
        "<div class=\"spg-exercise-card-stat\">"
        "<span class=\"spg-exercise-card-stat-label\">Nivel</span>"
        f"<span class=\"spg-exercise-card-stat-value\">{safe_level}</span>"
        "</div>"
        "</div>"
        "</div>"
        "</article>"
    )


def render_exercise_catalog_card(exercise, *, active=False):
    _render_html_block(build_exercise_catalog_card_html(exercise, active=active))


def describe_exercise_video(exercise):
    video_url = (exercise or {}).get("video_url")
    if not video_url:
        return {
            "has_video": False,
            "url": None,
            "can_embed": False,
            "source_label": "Sin vídeo",
            "caption": "No hay vídeo disponible para este ejercicio.",
        }

    youtube_id = _extract_youtube_video_id(video_url)
    if youtube_id:
        return {
            "has_video": True,
            "url": video_url,
            "can_embed": True,
            "source_label": "YouTube",
            "caption": "Vista embebida desde YouTube.",
        }

    if _is_direct_video_file_url(video_url):
        return {
            "has_video": True,
            "url": video_url,
            "can_embed": True,
            "source_label": "Archivo",
            "caption": "Vista embebida desde un archivo de vídeo.",
        }

    return {
        "has_video": True,
        "url": video_url,
        "can_embed": False,
        "source_label": "Enlace externo",
        "caption": "Esta URL no se puede embeber aquí, pero puedes abrirla fuera.",
    }


def render_exercise_video_panel(exercise, *, title="Vídeo del ejercicio"):
    st = _get_streamlit()
    video_meta = describe_exercise_video(exercise)
    if not video_meta["has_video"]:
        st.caption(video_meta["caption"])
        return

    st.markdown(f"**{escape(str(title))}**")
    if video_meta["can_embed"]:
        st.video(video_meta["url"])
    else:
        link_button = getattr(st, "link_button", None)
        if callable(link_button):
            link_button("Abrir vídeo", video_meta["url"], use_container_width=True)
        else:
            st.markdown(f"[Abrir vídeo]({video_meta['url']})")
    st.caption(video_meta["caption"])


def build_visual_story_html(
    *,
    kicker,
    title,
    description,
    accent="#c0e22a",
    logo_src=None,
    logo_name=None,
    avatars=None,
    pills=None,
):
    safe_kicker = escape(str(kicker or ""))
    safe_title = escape(str(title or ""))
    safe_description = escape(str(description or ""))
    logo_html = build_brand_logo_html(
        logo_src,
        logo_name or title or DEFAULT_BRAND_NAME,
        width=90,
        extra_class="spg-visual-story-logo",
    )
    avatar_html = "".join(
        build_user_avatar_html(avatar, size=62)
        for avatar in (avatars or [])[:3]
    )
    media_html = ""
    if logo_html or avatar_html:
        media_html = (
            "<div class=\"spg-visual-story-media\">"
            f"{logo_html}"
            f"<div class=\"spg-visual-story-avatars\">{avatar_html}</div>"
            "</div>"
        )
    pills_html = build_pill_row_html(pills) if pills else ""
    return (
        f"<section class=\"spg-visual-story\" style=\"--story-accent:{escape(str(accent), quote=True)};\">"
        "<div class=\"spg-visual-story-copy\">"
        f"<div class=\"spg-visual-story-kicker\">{safe_kicker}</div>"
        f"<div class=\"spg-visual-story-title\">{safe_title}</div>"
        f"<div class=\"spg-visual-story-description\">{safe_description}</div>"
        f"{pills_html}"
        "</div>"
        f"{media_html}"
        "</section>"
    )


def visual_story(
    *,
    kicker,
    title,
    description,
    accent="#c0e22a",
    logo_src=None,
    logo_name=None,
    avatars=None,
    pills=None,
):
    _render_html_block(
        build_visual_story_html(
            kicker=kicker,
            title=title,
            description=description,
            accent=accent,
            logo_src=logo_src,
            logo_name=logo_name,
            avatars=avatars,
            pills=pills,
        )
    )


def build_navigation_branding(user, role, linked_coaches=None):
    role_label = ROLE_LABELS.get(role, "Usuario")
    has_custom_accent = bool(user.get("brand_accent_color") and user.get("brand_accent_color") != DEFAULT_BRAND_ACCENT)
    branding = {
        "kicker": DEFAULT_BRAND_NAME,
        "name": DEFAULT_BRAND_NAME,
        "subtitle": user.get("full_name") or role_label,
        "tagline": None,
        "accent_color": DEFAULT_BRAND_ACCENT,
        "logo_src": _get_logo_data_uri(),
        "is_custom": False,
    }

    if role in {"coach", "admin"}:
        brand_name = user.get("brand_name") or user.get("full_name") or DEFAULT_BRAND_NAME
        brand_logo = user.get("brand_logo") or branding["logo_src"]
        if user.get("brand_name") or user.get("brand_logo") or user.get("brand_tagline") or has_custom_accent:
            branding.update(
                {
                    "kicker": "Marca activa",
                    "name": brand_name,
                    "subtitle": f"{user.get('full_name') or role_label} · {role_label}",
                    "tagline": user.get("brand_tagline"),
                    "accent_color": user.get("brand_accent_color") or DEFAULT_BRAND_ACCENT,
                    "logo_src": brand_logo,
                    "is_custom": True,
                }
            )
        return branding

    active_coaches = [coach for coach in (linked_coaches or []) if coach.get("status") != "inactive"]
    if len(active_coaches) == 1:
        coach = active_coaches[0]
        coach_has_custom_accent = bool(coach.get("brand_accent_color") and coach.get("brand_accent_color") != DEFAULT_BRAND_ACCENT)
        brand_name = coach.get("brand_name") or coach.get("full_name") or DEFAULT_BRAND_NAME
        branding.update(
            {
                "kicker": "Tu entrenador",
                "name": brand_name,
                "subtitle": user.get("full_name") or role_label,
                "tagline": coach.get("brand_tagline"),
                "accent_color": coach.get("brand_accent_color") or DEFAULT_BRAND_ACCENT,
                "logo_src": coach.get("brand_logo") or branding["logo_src"],
                "is_custom": bool(coach.get("brand_name") or coach.get("brand_logo") or coach.get("brand_tagline") or coach_has_custom_accent),
            }
        )
    elif len(active_coaches) > 1:
        branding.update(
            {
                "kicker": "Entorno multi-coach",
                "name": DEFAULT_BRAND_NAME,
                "subtitle": f"{len(active_coaches)} entrenadores vinculados",
            }
        )
    return branding


def build_navigation_shell_html(user, role, role_label, current_page_label, current_page_icon, branding=None):
    branding = branding or build_navigation_branding(user, role)
    tagline_html = ""
    if branding.get("tagline"):
        tagline_html = f"<div class=\"spg-shell-tagline\">{escape(str(branding['tagline']))}</div>"
    return (
        f"<div class=\"spg-shell\" style=\"--shell-accent:{escape(str(branding.get('accent_color') or DEFAULT_BRAND_ACCENT), quote=True)};\">"
        f"<div class=\"spg-shell-user\">"
        f"{build_brand_logo_html(branding.get('logo_src'), branding.get('name'), width=72, extra_class='spg-shell-brand-mark')}"
        f"<div class=\"spg-shell-brand\">"
        f"<div class=\"spg-shell-kicker\">{escape(branding.get('kicker') or DEFAULT_BRAND_NAME)}</div>"
        f"<div class=\"spg-shell-title\">{escape(branding.get('name') or DEFAULT_BRAND_NAME)}</div>"
        f"{tagline_html}"
        f"<div class=\"spg-shell-subtitle\">{build_user_avatar_html(user, size=34)}<span>{escape(branding.get('subtitle') or (user.get('full_name') or role_label))}</span></div>"
        f"</div>"
        f"</div>"
        f"<div class=\"spg-shell-meta\">"
        f"<span class=\"spg-pill spg-pill-highlight\">{material_icon_html(get_role_icon(role), size=16)} {escape(role_label)}</span>"
        f"<span class=\"spg-pill spg-pill-default\">{material_icon_html(current_page_icon, size=16)} {escape(current_page_label)}</span>"
        f"</div>"
        f"</div>"
    )


def _render_page_command_bar(role, current_page_id, *, unread_messages=0):
    st = _get_streamlit()
    guide = get_page_guide(role, current_page_id)
    actions = guide.get("actions", [])

    with st.container(border=True):
        intro_col, status_col = st.columns([3, 1])
        with intro_col:
            st.caption(guide.get("eyebrow") or "Siguiente paso")
            st.markdown(f"**{guide.get('title') or current_page_id.title()}**")
            st.write(guide.get("summary") or "Sin descripción disponible.")
        with status_col:
            status_items = [{"label": "Página", "value": guide.get("title") or current_page_id.title(), "tone": "default"}]
            if unread_messages:
                status_items.append({"label": "Sin leer", "value": unread_messages, "tone": "warning"})
            pill_row(status_items)

        if actions:
            action_cols = st.columns(min(len(actions), 3))
            for col, action in zip(action_cols, actions[:3]):
                with col:
                    if st.button(
                        action["label"],
                        key=f"quick_{role}_{current_page_id}_{action['page']}",
                        width="stretch",
                        type="secondary",
                        icon=streamlit_icon(action["icon"]),
                        help=action.get("help"),
                    ):
                        if action["page"] != current_page_id:
                            st.session_state.current_page = action["page"]
                            st.rerun()


def navigation_bar(role='client'):
    """Custom navigation bar based on user role."""
    st = _get_streamlit()
    role = "coach" if role in {"coach", "admin"} else "client"
    items = get_navigation_items(role)

    user = st.session_state.get("user") or {}
    unread_messages = 0
    linked_coaches = []
    if user.get("id"):
        from spg.services_refactor.messaging import get_unread_message_count
        from spg.services_refactor.user import get_client_coaches

        unread_messages = get_unread_message_count(user["id"])
        if role == "client":
            linked_coaches = get_client_coaches(user["id"])
    role_label = ROLE_LABELS.get(role, "Usuario")
    current_page_id = normalize_current_page(role, st.session_state.current_page)
    if current_page_id != st.session_state.current_page:
        st.session_state.current_page = current_page_id
    current_page_item = get_navigation_item(role, current_page_id) or items[0]
    current_page_label = (current_page_item or {}).get("label", current_page_id.title())
    current_page_icon = (current_page_item or {}).get("icon", get_page_icon(current_page_id))
    branding = build_navigation_branding(user, role, linked_coaches=linked_coaches)
    _render_html_block(
        build_navigation_shell_html(user, role, role_label, current_page_label, current_page_icon, branding=branding)
    )

    nav_cols = st.columns([1] * len(items))
    for col, item in zip(nav_cols, items):
        with col:
            btn_type = "primary" if st.session_state.current_page == item['id'] else "secondary"
            label = item["label"]
            if item["id"] == "mensajes" and unread_messages:
                label = f"{label} ({unread_messages})"
            if st.button(
                label,
                key=f"nav_{item['id']}",
                width="stretch",
                type=btn_type,
                icon=streamlit_icon(item["icon"]),
            ):
                st.session_state.current_page = item['id']
                st.rerun()

    _render_page_command_bar(role, current_page_id, unread_messages=unread_messages)

def build_metric_card_html(label, value, delta=None, unit="", color="#c0e22a", icon=None):
    safe_label = escape(str(label))
    safe_value = escape(str(value))
    safe_unit = escape(str(unit))
    safe_delta = escape(str(delta)) if delta else None
    icon_html = material_icon_html(icon, size=26, extra_class="spg-card-icon") if icon else ""
    delta_html = (
        f"<div style=\"color: {color}; font-size: 0.85rem; margin-top: 4px;\">{safe_delta}</div>"
        if safe_delta
        else ""
    )
    return (
        f"<div class=\"spg-card\" style=\"border-top: 3px solid {color};\">"
        f"<div class=\"spg-card-head\">"
        f"<div class=\"spg-card-label\">{safe_label}</div>"
        f"{icon_html}"
        f"</div>"
        f"<div class=\"spg-card-value\">{safe_value} <span class=\"spg-card-unit\">{safe_unit}</span></div>"
        f"{delta_html}"
        f"</div>"
    )


def metric_card(label, value, delta=None, unit="", color="#c0e22a", icon=None):
    """Glassmorphic metric card."""
    _render_html_block(build_metric_card_html(label, value, delta=delta, unit=unit, color=color, icon=icon))


def render_metric_cards(cards, *, wrap_at=4):
    st = _get_streamlit()
    cards = [card for card in cards if card]
    if not cards:
        return

    max_columns = max(1, int(wrap_at or 4))
    for start in range(0, len(cards), max_columns):
        row = cards[start : start + max_columns]
        cols = st.columns(len(row))
        for col, card in zip(cols, row):
            with col:
                metric_card(
                    card.get("label"),
                    card.get("value"),
                    delta=card.get("delta"),
                    unit=card.get("unit", ""),
                    color=card.get("color", "#c0e22a"),
                    icon=card.get("icon"),
                )


def build_section_header_html(title, icon=None):
    icon_html = material_icon_html(icon, size=20, extra_class="spg-section-icon") if icon else "<span style='color: var(--primary, #c0e22a);'>|</span>"
    return f"<div class='spg-section-head'><span class='spg-section-icon-wrap'>{icon_html}</span><h2>{escape(str(title))}</h2></div>"


def build_section_subtitle_html(subtitle):
    return f"<p style='color: var(--text-muted, rgba(229,236,244,0.8)); margin-top: -8px; margin-left: 48px;'>{escape(str(subtitle))}</p>"


def section_header(title, subtitle=None, icon=None):
    _render_html_block(build_section_header_html(title, icon=icon))
    if subtitle:
        _render_html_block(build_section_subtitle_html(subtitle))


def render_page_header(title, subtitle=None, *, icon=None, metrics=None, wrap_at=4):
    section_header(title, subtitle, icon=icon)
    if metrics:
        render_metric_cards(metrics, wrap_at=wrap_at)
