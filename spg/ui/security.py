import streamlit as st

from spg.services_refactor.auth import change_user_password
from spg.services_refactor.user import get_user_data
from spg.state import logout
from spg.ui.components import section_header


def show_forced_password_reset(user_id):
    section_header("Actualiza tu contraseña", "Esta cuenta tiene una contraseña temporal y debes cambiarla para continuar.")
    st.warning("Por seguridad, cambia tu contraseña antes de acceder al resto de la aplicación.")

    with st.form("forced_password_reset_form"):
        current_password = st.text_input("Contraseña actual", type="password")
        new_password = st.text_input("Nueva contraseña", type="password")
        confirm_password = st.text_input("Repite la nueva contraseña", type="password")
        submitted = st.form_submit_button("Guardar nueva contraseña", width="stretch")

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

    if st.button("Cerrar sesión", type="secondary", width="stretch"):
        logout()
