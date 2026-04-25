import unittest
from unittest.mock import patch

from spg.ui.auth import _build_auth_brand_html, _resolve_auth_preferences


class AuthUiTests(unittest.TestCase):
    def test_build_auth_brand_html_embeds_transparent_logo_as_primary_visual(self):
        html = _build_auth_brand_html(
            "La marca primero",
            "El acceso queda debajo con una jerarquía visual clara.",
        )

        self.assertIn("data:image/png;base64,", html)
        self.assertIn("spg-auth-logo", html)
        self.assertIn("spg-auth-title", html)
        self.assertIn("spg-auth-stat-grid", html)
        self.assertIn("spg-auth-proof-strip", html)
        self.assertIn("La marca primero", html)

    def test_build_auth_brand_html_accepts_custom_logo_source(self):
        html = _build_auth_brand_html(
            "Víctor Performance",
            "Acceso de marca activo.",
            kicker="Acceso de entrenador",
            logo_data_uri="data:image/png;base64,brand123",
        )

        self.assertIn("data:image/png;base64,brand123", html)
        self.assertIn("Víctor Performance", html)
        self.assertIn("Acceso de entrenador", html)

    def test_resolve_auth_preferences_reads_query_params(self):
        with patch("spg.ui.auth.st.query_params", {"auth": ["register"], "role": "client"}):
            preferences = _resolve_auth_preferences()

        self.assertEqual(preferences["auth_mode"], "register")
        self.assertEqual(preferences["role"], "client")

    def test_resolve_auth_preferences_ignores_invalid_values(self):
        with patch("spg.ui.auth.st.query_params", {"auth": "panel", "role": "admin"}):
            preferences = _resolve_auth_preferences()

        self.assertIsNone(preferences["auth_mode"])
        self.assertIsNone(preferences["role"])


if __name__ == "__main__":
    unittest.main()
