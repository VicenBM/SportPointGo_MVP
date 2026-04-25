import os
import tempfile
import unittest
from unittest.mock import patch

from spg.db import get_connection, init_db
from spg.services_refactor.nutrition import get_nutrition_summary
from spg.services_refactor.planning import get_workout_history, get_workout_summary, start_workout_session
from spg.services_refactor.templates import get_plan_template_content, get_plan_templates


class TemplatesAndSummariesTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "summary.sqlite3")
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
            "INSERT INTO exercises (id, name, category, level) VALUES (?, ?, ?, ?)",
            (1, "Sentadilla", "Piernas", "Principiante"),
        )
        cursor.execute(
            "INSERT INTO workout_sessions (id, client_id, name, date) VALUES (?, ?, ?, datetime('now'))",
            (1, 2, "Sesión A"),
        )
        cursor.execute(
            "INSERT INTO workout_sessions (id, client_id, name, date) VALUES (?, ?, ?, datetime('now', '-1 day'))",
            (2, 2, "Sesión B"),
        )
        cursor.executemany(
            "INSERT INTO workout_logs (session_id, exercise_id, set_number, reps, weight) VALUES (?, ?, ?, ?, ?)",
            [
                (1, 1, 1, 8, 40),
                (1, 1, 2, 8, 40),
                (2, 1, 1, 10, 30),
            ],
        )
        cursor.executemany(
            "INSERT INTO nutrition_logs (client_id, date, calories, protein, carbs, fats) VALUES (?, date('now'), ?, ?, ?, ?)",
            [
                (2, 2100, 140, 220, 60),
                (2, 500, 25, 50, 12),
            ],
        )
        cursor.execute(
            "INSERT INTO nutrition_logs (client_id, date, calories, protein, carbs, fats) VALUES (?, date('now', '-1 day'), ?, ?, ?, ?)",
            (2, 1800, 130, 190, 55),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_get_plan_templates_returns_expected_options(self):
        workout_templates = get_plan_templates("workout")
        nutrition_templates = get_plan_templates("nutrition")

        self.assertGreaterEqual(len(workout_templates), 3)
        self.assertGreaterEqual(len(nutrition_templates), 3)
        self.assertIn("label", workout_templates[0])
        self.assertIn("description", nutrition_templates[0])

    def test_get_plan_template_content_formats_goal(self):
        content = get_plan_template_content("workout", "full_body_base", goal="ganar masa muscular")

        self.assertIn("ganar masa muscular", content)
        self.assertIn("Plan de entrenamiento", content)

    def test_plan_templates_reject_unknown_plan_type(self):
        self.assertEqual(get_plan_templates("mobility"), [])
        self.assertIsNone(get_plan_template_content("mobility", "full_body_base"))

    def test_get_workout_summary_counts_sessions_and_sets(self):
        summary = get_workout_summary(2, days=7)

        self.assertEqual(summary["session_count"], 2)
        self.assertEqual(summary["set_count"], 3)
        self.assertIsNotNone(summary["last_session_at"])

    def test_get_nutrition_summary_counts_days_and_totals(self):
        summary = get_nutrition_summary(2, days=7)

        self.assertEqual(summary["entry_count"], 3)
        self.assertEqual(summary["logged_days"], 2)
        self.assertEqual(summary["total_calories"], 4400)
        self.assertEqual(summary["avg_daily_calories"], 2200.0)

    def test_start_workout_session_persists_duration_and_notes_in_history(self):
        result = start_workout_session(
            2,
            name="  Pierna técnica  ",
            duration_mins=55,
            notes="  Buen ritmo y técnica sólida en básicos.  ",
        )
        session_id = result.data

        history = get_workout_history(2, limit=5)
        created = next(session for session in history if session["id"] == session_id)

        self.assertTrue(result.ok)
        self.assertEqual(created["name"], "Pierna técnica")
        self.assertEqual(created["duration_mins"], 55)
        self.assertEqual(created["notes"], "Buen ritmo y técnica sólida en básicos.")

    def test_get_workout_history_orders_logs_by_set_number(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO workout_sessions (id, client_id, name, date) VALUES (?, ?, ?, datetime('now', '+1 minute'))",
            (3, 2, "Sesión ordenada"),
        )
        cursor.executemany(
            "INSERT INTO workout_logs (session_id, exercise_id, set_number, reps, weight) VALUES (?, ?, ?, ?, ?)",
            [
                (3, 1, 3, 8, 50),
                (3, 1, 1, 10, 40),
                (3, 1, 2, 9, 45),
            ],
        )
        conn.commit()
        conn.close()

        history = get_workout_history(2, limit=5)
        created = next(session for session in history if session["id"] == 3)

        self.assertEqual([log["set_number"] for log in created["logs"]], [1, 2, 3])
        self.assertEqual([log["exercise_name"] for log in created["logs"]], ["Sentadilla", "Sentadilla", "Sentadilla"])


if __name__ == "__main__":
    unittest.main()
