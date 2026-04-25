import streamlit as st
from spg.db import SCHEMA_VERSION, init_db, seed_data
from spg.state import init_state, logout
from spg.services_refactor.user import get_user_data
from spg.ui.navigation import normalize_current_page
from spg.ui.styles import apply_styles
from spg.ui.auth import show_auth
from spg.ui.components import navigation_bar

# Set page config FIRST
st.set_page_config(
    page_title="Sport Point Go",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed"
)


@st.cache_resource
def bootstrap_app(_schema_version):
    """Prepare the local database and seed base catalog data once per process."""
    init_db()
    seed_data()


bootstrap_app(SCHEMA_VERSION)

# Initialize Session State
init_state()

# Apply Global Styles
apply_styles()


def sync_authenticated_user():
    user_id = (st.session_state.user or {}).get("id")
    if not user_id:
        logout()
        return False

    fresh_user = get_user_data(user_id)
    if not fresh_user:
        logout()
        return False

    st.session_state.user = fresh_user
    st.session_state.role = fresh_user.get("role", st.session_state.role)
    return True


def main():
    if not st.session_state.authenticated:
        show_auth()
    else:
        if not sync_authenticated_user():
            return

        if st.session_state.user.get("password_reset_required"):
            from spg.ui.security import show_forced_password_reset
            show_forced_password_reset(st.session_state.user["id"])
            return

        # User is authenticated, show navigation and content
        role = st.session_state.role
        normalized_page = normalize_current_page(role, st.session_state.current_page)
        if normalized_page != st.session_state.current_page:
            st.session_state.current_page = normalized_page
        navigation_bar(role)
        
        page = st.session_state.current_page
        
        if role in ['admin', 'coach']:
            from spg.ui.coach import show_coach_dashboard
            show_coach_dashboard(page)
        else:
            # Client Onboarding Check
            user_data = st.session_state.user
            if not user_data.get('parq_data'):
                from spg.ui.onboarding import show_onboarding
                show_onboarding()
            else:
                from spg.ui.client import show_client_dashboard
                show_client_dashboard(page)

if __name__ == "__main__":
    main()
