import os
import tempfile
import unittest
from unittest.mock import patch

from spg.db import get_connection, init_db
from spg.services_refactor.nutrition import (
    get_coach_nutrition_review_summary,
    get_nutrition_day_template,
    get_nutrition_day_templates,
    get_nutrition_history,
    get_nutrition_summary,
    get_nutrition_weekly_guidance,
    get_pending_nutrition_reviews,
    log_nutrition,
    review_nutrition_log,
)


class NutritionCheckinTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "nutrition.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO users (id, email, password_hash, role, full_name) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "coach@example.com", "hash", "coach", "Coach"),
                (2, "client@example.com", "hash", "client", "Client"),
            ],
        )
        cursor.execute(
            "INSERT INTO coach_clients (coach_id, client_id, status) VALUES (?, ?, ?)",
            (1, 2, "active"),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_log_nutrition_persists_realistic_checkin_fields(self):
        ok = log_nutrition(
            2,
            None,
            None,
            None,
            None,
            notes="Cena fuera de casa y poco tiempo para comer.",
            entry_date="2026-04-04",
            day_context="Restaurante",
            adherence_score=4,
            water_liters=2.5,
            hunger_level=2,
            meals_out=1,
            protein_target_met=True,
        )

        history = get_nutrition_history(2, limit=1)
        summary = get_nutrition_summary(2, days=7)

        self.assertTrue(ok)
        self.assertEqual(summary["entry_count"], 1)
        self.assertEqual(summary["logged_days"], 1)
        self.assertEqual(summary["avg_adherence"], 4.0)
        self.assertEqual(summary["avg_water_liters"], 2.5)
        self.assertEqual(summary["protein_target_hits"], 1)
        self.assertEqual(summary["pending_reviews"], 1)
        self.assertEqual(history[0]["context_label"], "Restaurante")
        self.assertEqual(history[0]["adherence_label"], "4/5")
        self.assertEqual(history[0]["water_label"], "2.5 L")
        self.assertEqual(history[0]["protein_target_label"], "Sí")
        self.assertTrue(history[0]["needs_review"])

    def test_review_nutrition_log_marks_entry_as_reviewed(self):
        ok = log_nutrition(
            2,
            2100,
            140,
            220,
            60,
            notes="Día bastante sólido.",
            entry_date="2026-04-04",
            day_context="Casa",
            adherence_score=3,
            water_liters=1.8,
            hunger_level=3,
            meals_out=0,
            protein_target_met=False,
        )
        self.assertTrue(ok)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM nutrition_logs WHERE client_id = ? ORDER BY id DESC LIMIT 1", (2,))
        nutrition_id = cursor.fetchone()[0]
        conn.close()

        reviewed = review_nutrition_log(nutrition_id, 1, "Ajusta una cena alta en proteína.")
        history = get_nutrition_history(2, limit=1)

        self.assertTrue(reviewed)
        self.assertFalse(history[0]["needs_review"])
        self.assertEqual(history[0]["coach_comment"], "Ajusta una cena alta en proteína.")
        self.assertTrue(history[0]["has_feedback"])

    def test_nutrition_day_templates_are_realistic_and_actionable(self):
        templates = get_nutrition_day_templates()
        template_ids = {template["id"] for template in templates}

        travel = get_nutrition_day_template("travel")
        steady = get_nutrition_day_template("steady_day")

        self.assertIn("custom", template_ids)
        self.assertIn("travel", template_ids)
        self.assertIn("restaurant", template_ids)
        self.assertEqual(travel["defaults"]["day_context"], "Viaje")
        self.assertEqual(travel["defaults"]["adherence_score"], 2)
        self.assertEqual(steady["defaults"]["day_context"], "Casa")
        self.assertEqual(steady["defaults"]["water_liters"], 2.0)

    def test_weekly_nutrition_guidance_is_supportive_and_low_friction(self):
        guidance = get_nutrition_weekly_guidance(2, days=7)

        self.assertEqual(guidance["title"], "Tu foco esta semana")
        self.assertEqual(guidance["accent"], "#9fc7ff")
        self.assertGreaterEqual(len(guidance["lines"]), 2)
        self.assertIn("check-in sencillo", guidance["lines"][0])
        self.assertIn("agua", guidance["lines"][1].lower())

    def test_pending_nutrition_reviews_queue_tracks_only_unreviewed_items(self):
        ok1 = log_nutrition(
            2,
            None,
            None,
            None,
            None,
            notes="Día de viaje, desayuno y cena improvisados.",
            entry_date="2026-04-04",
            day_context="Viaje",
            adherence_score=2,
            water_liters=1.3,
            hunger_level=4,
            meals_out=2,
            protein_target_met=False,
        )
        ok2 = log_nutrition(
            2,
            None,
            None,
            None,
            None,
            notes="Día estable.",
            entry_date="2026-04-03",
            day_context="Casa",
            adherence_score=4,
            water_liters=2.1,
            hunger_level=3,
            meals_out=0,
            protein_target_met=True,
        )
        self.assertTrue(ok1)
        self.assertTrue(ok2)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM nutrition_logs WHERE client_id = ? ORDER BY id DESC LIMIT 1", (2,))
        reviewed_id = cursor.fetchone()[0]
        conn.close()
        self.assertTrue(review_nutrition_log(reviewed_id, 1, "Buen control del día estable."))

        pending = get_pending_nutrition_reviews(1, limit=10)
        summary = get_coach_nutrition_review_summary(1)

        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["day_context"], "Viaje")
        self.assertTrue(pending[0]["needs_attention"])
        self.assertEqual(pending[0]["attention_score"], 6)
        self.assertIn("Adherencia baja", pending[0]["attention_reason_label"])
        self.assertIn("Agua baja", pending[0]["attention_reason_label"])
        self.assertEqual(summary["pending_reviews"], 1)
        self.assertGreaterEqual(summary["attention_needed"], 1)


if __name__ == "__main__":
    unittest.main()
