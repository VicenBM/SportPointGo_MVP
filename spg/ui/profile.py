import base64
from datetime import date
import streamlit as st
from spg.ui.components import render_dataframe, render_page_header, render_user_avatar
from spg.services_refactor.auth import change_user_password
from spg.services_refactor.metrics import parse_parq
from spg.services_refactor.user import (
    BILLING_CYCLE_LABELS,
    SUBSCRIPTION_STATUS_LABELS,
    add_measurement,
    build_coach_subscription_snapshot,
    get_client_coaches,
    update_user_profile,
    get_user_data,
)
from spg.state import logout
from spg.ui.iconography import streamlit_icon

PROFILE_IMAGE_ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp"}
PROFILE_IMAGE_MAX_BYTES = 2 * 1024 * 1024


def _encode_image_asset(uploaded_file, *, label):
    if uploaded_file is None:
        return None, None

    mime_type = uploaded_file.type or ""
    if mime_type not in PROFILE_IMAGE_ALLOWED_TYPES:
        return None, f"{label} debe ser PNG, JPG o WEBP."

    image_bytes = uploaded_file.getvalue()
    if not image_bytes:
        return None, f"No se ha podido leer {label.lower()}."
    if len(image_bytes) > PROFILE_IMAGE_MAX_BYTES:
        return None, f"{label} supera 2 MB. Usa una imagen más ligera."

    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}", None

def show_profile_page(user_id, role):
    render_page_header("Tu Perfil", "Gestiona tu información personal", icon="person")

    # Refresh user data from DB
    user = get_user_data(user_id)
    physical = user.get('physical_data') or {}
    gender_labels = ["Femenino", "Masculino", "Otro"]
    legacy_gender_map = {
        "Mujer": "Femenino",
        "Hombre": "Masculino",
    }
    stored_gender = legacy_gender_map.get(physical.get('gender'), physical.get('gender', 'Femenino'))

    tabs = st.tabs(["👤 Datos Personales", "📏 Mediciones", "🔒 Cuenta"])

    # ── TAB 1: Personal Data ─────────────────────────────────────────
    with tabs[0]:
        identity_col1, identity_col2 = st.columns([0.85, 3.15])
        with identity_col1:
            render_user_avatar(user, size=110)
        with identity_col2:
            st.markdown("#### Información Personal")
            st.caption("La foto se reutiliza en la cabecera, mensajería y paneles de trabajo.")
        with st.form("profile_form"):
            col1, col2 = st.columns(2)
            name     = col1.text_input("Nombre Completo", value=user.get('full_name', ''))
            goal     = col2.text_input("Objetivo", value=user.get('goal', '') or '')
            height   = col1.number_input("Altura (cm)", value=int(physical.get('height', 170)), min_value=100, max_value=250)
            age      = col2.number_input("Edad", value=int(physical.get('age', 25)), min_value=10, max_value=100)

            media_col1, media_col2 = st.columns([1.15, 1.85])
            with media_col1:
                uploaded_photo = st.file_uploader(
                    "Foto de perfil",
                    type=["png", "jpg", "jpeg", "webp"],
                    help="PNG, JPG o WEBP. Máximo 2 MB.",
                )
                remove_photo = st.checkbox(
                    "Eliminar foto actual",
                    value=False,
                    disabled=not bool(user.get("profile_image")),
                )
            with media_col2:
                if uploaded_photo is not None:
                    st.image(uploaded_photo.getvalue(), width=180)
                elif user.get("profile_image"):
                    st.markdown("Foto actual")
                    render_user_avatar(user, size=120)
                else:
                    st.caption("Sin foto. Se mostrará un avatar con iniciales hasta que subas una.")

            brand_name = user.get("brand_name") or ""
            brand_slug = user.get("brand_slug") or ""
            brand_tagline = user.get("brand_tagline") or ""
            brand_accent_color = user.get("brand_accent_color") or "#c0e22a"
            uploaded_brand_logo = None
            remove_brand_logo = False
            if role in ['coach', 'admin']:
                st.markdown("#### Marca del acceso")
                st.caption("Define aquí la capa white-label: nombre comercial, slug y logo del login para compartir un acceso de marca.")
                brand_col1, brand_col2 = st.columns(2)
                brand_name = brand_col1.text_input(
                    "Nombre comercial",
                    value=brand_name,
                    help="Es el nombre que verán en la pantalla de acceso de tu marca.",
                )
                brand_slug = brand_col2.text_input(
                    "Slug de acceso",
                    value=brand_slug,
                    help="Se usa en la URL del login: ?brand=tu-slug",
                )
                brand_col3, brand_col4 = st.columns([2.2, 1])
                brand_tagline = brand_col3.text_input(
                    "Claim de marca",
                    value=brand_tagline,
                    help="Frase corta para explicar el valor de tu servicio en login y cabecera.",
                    placeholder="Ej: Seguimiento claro para clientes que entrenan en serio",
                )
                brand_accent_color = brand_col4.text_input(
                    "Color de marca",
                    value=brand_accent_color,
                    help="Color hexadecimal. Ej: #c0e22a",
                    placeholder="#c0e22a",
                )
                brand_media_col1, brand_media_col2 = st.columns([1.15, 1.85])
                with brand_media_col1:
                    uploaded_brand_logo = st.file_uploader(
                        "Logo del login",
                        type=["png", "jpg", "jpeg", "webp"],
                        help="PNG, JPG o WEBP. Máximo 2 MB. Ideal si tiene fondo transparente.",
                    )
                    remove_brand_logo = st.checkbox(
                        "Eliminar logo de marca",
                        value=False,
                        disabled=not bool(user.get("brand_logo")),
                    )
                with brand_media_col2:
                    if uploaded_brand_logo is not None:
                        st.image(uploaded_brand_logo.getvalue(), width=240)
                    elif user.get("brand_logo"):
                        st.markdown("Logo actual del acceso")
                        st.image(user["brand_logo"], width=240)
                    else:
                        st.caption("Si no subes logo, el login usará la marca general de Sport Point Go.")
                    st.markdown(
                        f"<div style='display:inline-flex;align-items:center;gap:0.5rem;margin-top:0.35rem;'>"
                        f"<span style='display:inline-block;width:1rem;height:1rem;border-radius:999px;background:{brand_accent_color};border:1px solid rgba(0,0,0,0.12);'></span>"
                        f"<span>Color activo: <code>{brand_accent_color}</code></span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if brand_slug.strip():
                        st.caption(f"Acceso de marca: `?brand={brand_slug.strip()}`")

            if role == 'client':
                gender = st.selectbox(
                    "Género",
                    gender_labels,
                    index=gender_labels.index(stored_gender) if stored_gender in gender_labels else 0
                )
                experience = st.select_slider("Nivel de experiencia",
                                             options=["Principiante","Intermedio","Avanzado"],
                                             value=physical.get('experience','Principiante'))
            
            if st.form_submit_button("Guardar Cambios", width="stretch"):
                if not name.strip():
                    st.error("El nombre es obligatorio")
                    return
                if uploaded_photo is not None and remove_photo:
                    st.error("No puedes subir y eliminar la foto a la vez.")
                    return
                if uploaded_brand_logo is not None and remove_brand_logo:
                    st.error("No puedes subir y eliminar el logo de marca a la vez.")
                    return
                new_physical = {**physical, "height": height, "age": age}
                if role == 'client':
                    new_physical['gender'] = gender
                    new_physical['experience'] = experience

                image_kwargs = {}
                if uploaded_photo is not None:
                    profile_image, image_error = _encode_image_asset(uploaded_photo, label="La foto")
                    if image_error:
                        st.error(image_error)
                        return
                    image_kwargs["profile_image"] = profile_image
                elif remove_photo:
                    image_kwargs["clear_profile_image"] = True

                brand_kwargs = {}
                if role in ['coach', 'admin']:
                    brand_kwargs["brand_name"] = brand_name
                    brand_kwargs["brand_slug"] = brand_slug
                    brand_kwargs["brand_tagline"] = brand_tagline
                    brand_kwargs["brand_accent_color"] = brand_accent_color
                    if uploaded_brand_logo is not None:
                        brand_logo, brand_error = _encode_image_asset(uploaded_brand_logo, label="El logo de marca")
                        if brand_error:
                            st.error(brand_error)
                            return
                        brand_kwargs["brand_logo"] = brand_logo
                    elif remove_brand_logo:
                        brand_kwargs["clear_brand_logo"] = True

                updated = update_user_profile(
                    user_id,
                    full_name=name,
                    physical_data=new_physical,
                    goal=goal,
                    **image_kwargs,
                    **brand_kwargs,
                )
                if updated:
                    st.session_state.user = get_user_data(user_id)
                    st.success(f"✅ {updated.message}")
                else:
                    st.error(updated.message)

    # ── TAB 2: Measurements ─────────────────────────────────────────
    with tabs[1]:
        if role == 'client':
            st.markdown("#### Registrar Nueva Medición")
            with st.form("measurement_form"):
                col1, col2 = st.columns(2)
                weight  = col1.number_input("Peso (kg)", min_value=30.0, max_value=300.0, value=75.0, step=0.1)
                fat_pct = col2.number_input("% Grasa Corporal", min_value=3.0, max_value=60.0, value=20.0, step=0.1)
                waist   = col1.number_input("Cintura (cm)", min_value=40.0, max_value=200.0, value=80.0, step=0.5)
                hip     = col2.number_input("Cadera (cm)", min_value=40.0, max_value=200.0, value=90.0, step=0.5)
                
                if st.form_submit_button("Guardar Medición", width="stretch"):
                    result = add_measurement(user_id, weight, waist, hip, fat_pct)
                    if result:
                        st.success(f"✅ {result.message}")
                        st.rerun()
                    else:
                        st.error(result.message)

            st.markdown("#### Historial de Mediciones")
            from spg.services_refactor.user import get_measurements
            import pandas as pd
            measurements = get_measurements(user_id)
            if measurements:
                df = pd.DataFrame(measurements)
                df['date_sort'] = pd.to_datetime(df['date'])
                df = df.sort_values('date_sort', ascending=False)
                df['date'] = df['date_sort'].dt.strftime('%d/%m/%Y')
                render_dataframe(
                    df[['date', 'weight', 'fat_pct', 'waist', 'hip']],
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "date":    st.column_config.TextColumn("Fecha"),
                        "weight":  st.column_config.NumberColumn("Peso (kg)", format="%.1f"),
                        "fat_pct": st.column_config.NumberColumn("Grasa (%)", format="%.1f"),
                        "waist":   st.column_config.NumberColumn("Cintura (cm)", format="%.1f"),
                        "hip":     st.column_config.NumberColumn("Cadera (cm)", format="%.1f"),
                    }
                )
            else:
                st.info("Aún no tienes mediciones registradas.")

        elif role in ['coach', 'admin']:
            st.info("Las mediciones se registran desde la vista 'Clientes'.")

    # ── TAB 3: Account ──────────────────────────────────────────────
    with tabs[2]:
        st.markdown("#### Información de Cuenta")
        st.markdown(f"**Email:** `{user['email']}`")
        st.markdown(f"**Rol:** `{user['role']}`")
        st.markdown(f"**Miembro desde:** `{str(user.get('created_at',''))[:10]}`")
        if user.get("password_changed_at"):
            st.markdown(f"**Último cambio de contraseña:** `{str(user.get('password_changed_at'))[:16]}`")
        if user.get("password_reset_required"):
            st.warning("Tienes una contraseña temporal pendiente de actualizar.")
        if role in ['coach', 'admin']:
            st.divider()
            st.markdown("#### Cuenta comercial")
            subscription = build_coach_subscription_snapshot(user)
            if subscription:
                sub_col1, sub_col2, sub_col3 = st.columns(3)
                with sub_col1:
                    st.metric("Estado", subscription["status_label"])
                with sub_col2:
                    st.metric("Ciclo", subscription["billing_cycle_label"])
                with sub_col3:
                    remaining_label = "N/D" if subscription["days_left"] is None else subscription["days_left"]
                    suffix = " días" if isinstance(remaining_label, int) else ""
                    st.metric("Trial restante", f"{remaining_label}{suffix}")
                st.caption(subscription["headline"])

            with st.form("coach_business_profile_form"):
                business_col1, business_col2 = st.columns(2)
                subscription_status = business_col1.selectbox(
                    "Estado de suscripción",
                    options=list(SUBSCRIPTION_STATUS_LABELS.keys()),
                    index=list(SUBSCRIPTION_STATUS_LABELS.keys()).index(user.get("subscription_status") or "active"),
                    format_func=lambda key: SUBSCRIPTION_STATUS_LABELS[key],
                )
                billing_cycle = business_col2.selectbox(
                    "Ciclo de cobro",
                    options=list(BILLING_CYCLE_LABELS.keys()),
                    index=list(BILLING_CYCLE_LABELS.keys()).index(user.get("billing_cycle") or "monthly"),
                    format_func=lambda key: BILLING_CYCLE_LABELS[key],
                )
                business_col3, business_col4 = st.columns(2)
                trial_default = user.get("trial_ends_at")
                renew_default = user.get("subscription_renews_at")
                trial_ends_at = business_col3.date_input(
                    "Fin de prueba",
                    value=date.fromisoformat(trial_default) if trial_default else date.today(),
                )
                subscription_renews_at = business_col4.date_input(
                    "Próxima renovación",
                    value=date.fromisoformat(renew_default) if renew_default else date.today(),
                )
                st.caption("Mientras no conectes la pasarela de pago, esta sección te deja simular el ciclo comercial del coach.")
                if st.form_submit_button("Guardar cuenta comercial", width="stretch"):
                    updated = update_user_profile(
                        user_id,
                        subscription_status=subscription_status,
                        billing_cycle=billing_cycle,
                        trial_ends_at=trial_ends_at.isoformat() if trial_ends_at else None,
                        subscription_renews_at=subscription_renews_at.isoformat() if subscription_renews_at else None,
                    )
                    if updated:
                        st.session_state.user = get_user_data(user_id)
                        st.success(f"✅ {updated.message}")
                        st.rerun()
                    else:
                        st.error(updated.message)
        if role == 'client' and parse_parq(user.get('parq_data')):
            st.warning("Tu PAR-Q tiene respuestas afirmativas. Mantén seguimiento profesional antes de incrementar la exigencia.")

        if role == 'client':
            st.divider()
            st.markdown("#### Entrenadores vinculados")
            coaches = get_client_coaches(user_id)
            if not coaches:
                st.info("Todavía no tienes ningún entrenador vinculado.")
            else:
                for coach in coaches:
                    col0, col1, col2 = st.columns([0.6, 2.4, 1])
                    with col0:
                        render_user_avatar(coach, size=54)
                    with col1:
                        st.write(f"**{coach['full_name']}**")
                        st.caption(coach['email'])
                        st.caption(f"Mensajes pendientes: {coach.get('unread_messages', 0)}")
                    with col2:
                        message_label = "Mensaje"
                        if coach.get("unread_messages"):
                            message_label = f"Mensaje ({coach['unread_messages']})"
                        if st.button(message_label, key=f"profile_msg_{coach['id']}", width="stretch", icon=streamlit_icon("forum")):
                            st.session_state.active_conversation = coach['id']
                            st.session_state.active_conv_name = coach['full_name']
                            st.session_state.current_page = "mensajes"
                            st.rerun()

        st.divider()
        st.markdown("#### Cambiar contraseña")
        with st.form("change_password_form"):
            current_password = st.text_input("Contraseña actual", type="password")
            new_password = st.text_input("Nueva contraseña", type="password")
            confirm_password = st.text_input("Repite la nueva contraseña", type="password")
            submitted = st.form_submit_button("Actualizar contraseña", width="stretch")

            if submitted:
                if not current_password or not new_password or not confirm_password:
                    st.error("Todos los campos son obligatorios.")
                elif new_password != confirm_password:
                    st.error("La nueva contraseña y la confirmación no coinciden.")
                else:
                    result = change_user_password(user_id, current_password, new_password)
                    if result:
                        st.session_state.user = get_user_data(user_id)
                        st.success(result.message)
                        st.rerun()
                    else:
                        st.error(result.message)

        st.divider()
        if st.button("Cerrar Sesión", type="primary", icon=streamlit_icon("logout")):
            logout()
