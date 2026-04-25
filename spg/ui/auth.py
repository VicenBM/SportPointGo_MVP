import base64
from functools import lru_cache
import html
import os
import streamlit as st
from spg.services_refactor.auth import is_strong_password, is_valid_email, login_user, register_user
from spg.services_refactor.user import get_coach_branding_by_slug
from spg.state import set_user
from spg.config import COACH_FREE_TRIAL_DAYS, COACH_INVITE_CODE

# Path to logo - relative to project root
LOGO_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logo.png")


@lru_cache(maxsize=1)
def _get_logo_data_uri():
    with open(LOGO_PATH, "rb") as logo_file:
        encoded = base64.b64encode(logo_file.read()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _normalize_query_param(value):
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return str(value or "").strip()


def _resolve_auth_branding():
    brand_slug = ""
    query_params = getattr(st, "query_params", None)
    if query_params is not None:
        try:
            brand_slug = _normalize_query_param(query_params.get("brand", ""))
        except Exception:
            brand_slug = ""

    branding = get_coach_branding_by_slug(brand_slug)
    if branding:
        return {
            "kicker": "Acceso de entrenador",
            "title": branding["display_name"],
            "subtitle": branding.get("brand_tagline") or "Una entrada limpia y lista para clientes y seguimiento operativo.",
            "logo_src": branding.get("brand_logo") or _get_logo_data_uri(),
            "brand_slug": branding.get("brand_slug"),
            "coach_id": branding.get("coach_id"),
            "accent_color": branding.get("brand_accent_color") or "#c0e22a",
            "is_custom": True,
        }

    return {
        "kicker": "Sport Point Go",
        "title": "Operativa clara para entrenadores que venden servicio.",
        "subtitle": "Seguimiento, planes, clientes y comunicación en un acceso más limpio y más serio.",
        "logo_src": _get_logo_data_uri(),
        "brand_slug": None,
        "coach_id": None,
        "accent_color": "#c0e22a",
        "is_custom": False,
    }


def _resolve_auth_preferences():
    preferences = {"auth_mode": None, "role": None}
    query_params = getattr(st, "query_params", None)
    if query_params is None:
        return preferences

    try:
        requested_mode = _normalize_query_param(query_params.get("auth", "")).lower()
    except Exception:
        requested_mode = ""
    if requested_mode in {"login", "register"}:
        preferences["auth_mode"] = requested_mode

    try:
        requested_role = _normalize_query_param(query_params.get("role", "")).lower()
    except Exception:
        requested_role = ""
    if requested_role in {"client", "coach"}:
        preferences["role"] = requested_role
    return preferences


def _build_auth_brand_html(title, subtitle, *, kicker="Sport Point Go", logo_data_uri=None, accent_color="#c0e22a"):
    logo_src = logo_data_uri or _get_logo_data_uri()
    return f"""
    <section class="spg-auth-brand-panel" style="--auth-accent:{html.escape(accent_color)};">
        <div class="spg-auth-brand-orb spg-auth-brand-orb-a"></div>
        <div class="spg-auth-brand-orb spg-auth-brand-orb-b"></div>
        <div class="spg-auth-hero-badge">Plataforma para entrenadores</div>
        <div class="spg-auth-logo-wrap">
            <img src="{logo_src}" alt="Sport Point Go" class="spg-auth-logo" />
        </div>
        <div class="spg-auth-copy">
            <div class="spg-auth-kicker">{html.escape(kicker)}</div>
            <h1 class="spg-auth-title">{html.escape(title)}</h1>
            <p class="spg-auth-subtitle">{html.escape(subtitle)}</p>
            <div class="spg-auth-pill-row">
                <span class="spg-auth-pill">Marca propia</span>
                <span class="spg-auth-pill">Clientes</span>
                <span class="spg-auth-pill">Seguimiento</span>
            </div>
        </div>
        <div class="spg-auth-stat-grid">
            <article class="spg-auth-stat-card">
                <strong>Un acceso serio</strong>
                <span>Logo visible, copy claro y entrada limpia para coach y cliente.</span>
            </article>
            <article class="spg-auth-stat-card">
                <strong>Operativa centralizada</strong>
                <span>Planes, mensajes y control diario sin saltar entre herramientas.</span>
            </article>
            <article class="spg-auth-stat-card">
                <strong>Listo para vender</strong>
                <span>White label desde perfil, con slug compartible para cada entrenador.</span>
            </article>
        </div>
        <div class="spg-auth-proof-strip">
            <span>Sin hojas de cálculo</span>
            <span>Sin ruido visual</span>
            <span>Más confianza al entrar</span>
        </div>
        <div class="spg-auth-shell-note">
            <span class="spg-auth-shell-note-dot"></span>
            <span>Inspirado en la jerarquía comercial de TrueCoach, adaptado a tu marca.</span>
        </div>
        <div class="spg-auth-anchor-copy">
            <div class="spg-auth-anchor-label">Pensado para entrenadores que quieren vender mejor</div>
            <div class="spg-auth-anchor-text">Más claridad en el acceso, más percepción de producto y menos aspecto de herramienta improvisada.</div>
        </div>
    </section>
    """


def _render_auth_card_header(card_title, card_caption):
    st.markdown(
        f"""
        <div class="spg-auth-card-head">
            <div class="spg-auth-card-title">{html.escape(card_title)}</div>
            <div class="spg-auth-card-caption">{html.escape(card_caption)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_auth_brand_stage(branding, *, title=None, subtitle=None, note=None):
    _, center_col, _ = st.columns([0.08, 0.84, 0.08])
    with center_col:
        st.markdown(
            _build_auth_brand_html(
                title or branding["title"],
                subtitle or branding["subtitle"],
                kicker=branding["kicker"],
                logo_data_uri=branding["logo_src"],
                accent_color=branding.get("accent_color") or "#c0e22a",
            ),
            unsafe_allow_html=True,
        )
        if note:
            st.markdown(f"<div class='spg-auth-brand-note'>{note}</div>", unsafe_allow_html=True)
    st.markdown("<div class='spg-auth-stage-gap'></div>", unsafe_allow_html=True)


def login_page():
    branding = _resolve_auth_branding()
    brand_note = (
        f"Acceso de marca activo con <code>?brand={html.escape(branding['brand_slug'])}</code>."
        if branding["is_custom"] and branding.get("brand_slug")
        else "Listo para white label. Cada entrenador podrá entrar con su propia marca."
    )
    _render_auth_brand_stage(branding, note=brand_note)

    _, form_col, _ = st.columns([0.2, 0.6, 0.2])
    with form_col:
        with st.container(border=True):
            _render_auth_card_header("Accede a tu panel", "Correo y contraseña. Flujo corto y claro.")
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="tu@email.com")
                password = st.text_input("Contraseña", type="password")
                submit = st.form_submit_button("Entrar", width="stretch")

                if submit:
                    if not email.strip() or not password:
                        st.error("Introduce email y contraseña")
                    else:
                        user = login_user(email, password)
                        if user:
                            set_user(user)
                            st.success("Acceso concedido")
                            st.rerun()
                        else:
                            st.error("Email o contraseña incorrectos")

            st.markdown('<div class="spg-auth-footer">¿Todavía no tienes acceso?</div>', unsafe_allow_html=True)
            if st.button("Crear cuenta", key="go_to_register", width="stretch", type="secondary"):
                try:
                    st.query_params["auth"] = "register"
                except Exception:
                    pass
                st.session_state.auth_mode = "register"
                st.rerun()


def register_page():
    branding = _resolve_auth_branding()
    preferences = _resolve_auth_preferences()
    forced_client_signup = preferences["role"] == "client" and bool(branding.get("coach_id"))
    _render_auth_brand_stage(
        branding,
        title=branding["title"] if branding["is_custom"] else "Prepara una entrada de marca para tu negocio.",
        subtitle=(
            "Cada entrenador podrá tener su logo y su acceso propio con un slug compartible."
            if branding["is_custom"]
            else "Da de alta la cuenta y después define logo, nombre de marca y slug para compartir un acceso propio."
        ),
        note=(
            "Alta guiada para clientes. Al terminar quedarán vinculados automáticamente a este entrenador."
            if forced_client_signup
            else "El entrenador define su marca en el perfil y comparte su acceso sin tocar el código."
        ),
    )

    _, form_col, _ = st.columns([0.2, 0.6, 0.2])
    with form_col:
        with st.container(border=True):
            _render_auth_card_header("Crea tu cuenta", "Alta rápida y sin pasos innecesarios.")
            with st.form("register_form"):
                full_name = st.text_input("Nombre Completo")
                email = st.text_input("Email")
                password = st.text_input("Contraseña", type="password")
                if forced_client_signup:
                    role = st.selectbox("Acceso previsto", ["Cliente"], disabled=True)
                    st.caption("Este enlace crea acceso de cliente dentro del entorno del entrenador.")
                else:
                    role = st.selectbox(
                        "Eres...",
                        ["Cliente", "Entrenador"],
                        index=1 if preferences["role"] == "coach" else 0,
                    )

                invite_code = ""
                if role == "Entrenador":
                    invite_code = st.text_input("Código de Invitación para Entrenadores", type="password")
                    st.caption(f"Las cuentas de entrenador arrancan con una prueba gratuita de {COACH_FREE_TRIAL_DAYS} días.")

                submit = st.form_submit_button("Crear cuenta", width="stretch")

                if submit:
                    if not full_name.strip() or not email.strip() or not password:
                        st.error("Todos los campos son obligatorios")
                    elif not is_valid_email(email):
                        st.error("Introduce un email válido")
                    elif not is_strong_password(password):
                        st.error("La contraseña debe tener al menos 8 caracteres")
                    elif role == "Entrenador" and invite_code != COACH_INVITE_CODE:
                        st.error("Código de invitación inválido")
                    else:
                        role_db = "coach" if role == "Entrenador" else "client"
                        linked_coach_id = branding.get("coach_id") if role_db == "client" and branding.get("coach_id") else None
                        result = register_user(
                            email,
                            password,
                            full_name,
                            role_db,
                            linked_coach_id=linked_coach_id,
                        )
                        if result:
                            st.success(result.message + " ¡Ya puedes entrar!")
                            try:
                                st.query_params["auth"] = "login"
                            except Exception:
                                pass
                            st.session_state.auth_mode = "login"
                            st.rerun()
                        else:
                            st.error(result.message)

            st.markdown('<div class="spg-auth-footer">¿Ya tienes cuenta activa?</div>', unsafe_allow_html=True)
            if st.button("Volver al login", key="back_to_login", width="stretch", type="secondary"):
                try:
                    st.query_params["auth"] = "login"
                except Exception:
                    pass
                st.session_state.auth_mode = "login"
                st.rerun()

def show_auth():
    st.markdown('<div class="spg-auth-shell-flag"></div>', unsafe_allow_html=True)
    preferences = _resolve_auth_preferences()
    if 'auth_mode' not in st.session_state:
        st.session_state.auth_mode = preferences["auth_mode"] or "login"
    elif preferences["auth_mode"] in {"login", "register"} and st.session_state.auth_mode != preferences["auth_mode"]:
        st.session_state.auth_mode = preferences["auth_mode"]
        
    if st.session_state.auth_mode == "login":
        login_page()
    else:
        register_page()
