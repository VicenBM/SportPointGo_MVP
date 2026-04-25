import streamlit as st
from spg.ui.navigation import get_default_page


TRANSIENT_SESSION_KEYS = (
    "active_conversation",
    "active_conv_name",
    "auth_mode",
    "current_session_logs",
    "monitor_client_id",
    "monitor_client_name",
    "onboarding_step",
    "parq_data",
)


def _clear_transient_session_state():
    for key in TRANSIENT_SESSION_KEYS:
        st.session_state.pop(key, None)


def init_state():
    """Initializes the Streamlit session state variables."""
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user' not in st.session_state:
        st.session_state.user = None
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "inicio" # Default startup page
    if 'role' not in st.session_state:
        st.session_state.role = None


def set_user(user_data):
    _clear_transient_session_state()
    st.session_state.authenticated = True
    st.session_state.user = user_data
    st.session_state.role = user_data.get('role', 'client')
    # Redirect to home based on role
    st.session_state.current_page = get_default_page(st.session_state.role)


def logout():
    _clear_transient_session_state()
    st.session_state.authenticated = False
    st.session_state.user = None
    st.session_state.role = None
    st.session_state.auth_mode = "login"
    st.session_state.current_page = "login"
    st.rerun()
