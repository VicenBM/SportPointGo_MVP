import unittest

from spg.ui.navigation import (
    get_default_page,
    get_navigation_items,
    get_page_guide,
    normalize_current_page,
)


class NavigationCatalogTests(unittest.TestCase):
    def test_coach_navigation_items_are_centralized(self):
        items = get_navigation_items("coach")

        self.assertEqual([item["id"] for item in items], ["panel", "clientes", "ejercicios", "mensajes", "perfil"])
        self.assertTrue(all(item["summary"] for item in items))

    def test_client_invalid_page_falls_back_to_default(self):
        self.assertEqual(normalize_current_page("client", "unknown"), "inicio")
        self.assertEqual(get_default_page("admin"), "panel")

    def test_page_guides_provide_action_shortcuts(self):
        guide = get_page_guide("client", "inicio")

        self.assertEqual(guide["title"], "Resumen de hoy")
        self.assertEqual([action["page"] for action in guide["actions"]], ["entreno", "nutricion", "progreso"])


if __name__ == "__main__":
    unittest.main()
