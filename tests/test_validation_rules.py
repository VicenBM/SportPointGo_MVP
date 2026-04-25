import os
import tempfile
import unittest
from unittest.mock import patch

from spg.db import get_connection, init_db
from spg.services_refactor.checkins import get_current_week_checkin, save_weekly_checkin
from spg.services_refactor.followups import create_followup
from spg.services_refactor.nutrition import log_nutrition
from spg.services_refactor.planning import save_workout_session_bundle
from spg.services_refactor.user import add_measurement, update_user_profile


class ValidationRulesTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "validation.sqlite3")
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
        cursor.execute(
            "INSERT INTO exercises (id, name, category, level) VALUES (?, ?, ?, ?)",
            (1, "Sentadilla", "Piernas", "Principiante"),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_save_weekly_checkin_rejects_scores_outside_domain(self):
        ok, message = save_weekly_checkin(2, 6, 4, 4, 2, actor_user_id=2)

        self.assertFalse(ok)
        self.assertIn("igual o menor que 5", message)
        self.assertIsNone(get_current_week_checkin(2))

    def test_log_nutrition_rejects_negative_values(self):
        ok = log_nutrition(2, -100, 30, 40, 10)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM nutrition_logs WHERE client_id = ?", (2,))
        count = cursor.fetchone()[0]
        conn.close()

        self.assertFalse(ok)
        self.assertEqual(count, 0)

    def test_save_workout_session_bundle_is_atomic_when_any_log_is_invalid(self):
        result = save_workout_session_bundle(
            2,
            [
                {"exercise_id": 1, "reps": 8, "weight": 40},
                {"exercise_id": 1, "reps": 0, "weight": 20},
            ],
            name="Sesión test",
            duration_mins=60,
        )

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM workout_sessions WHERE client_id = ?", (2,))
        session_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM workout_logs")
        log_count = cursor.fetchone()[0]
        conn.close()

        self.assertFalse(result.ok)
        self.assertIn("repeticiones", result.message.lower())
        self.assertEqual(session_count, 0)
        self.assertEqual(log_count, 0)

    def test_create_followup_rejects_invalid_due_date(self):
        ok, message = create_followup(1, 2, "Revisar bloque", "2026-99-01")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM client_followups")
        count = cursor.fetchone()[0]
        conn.close()

        self.assertFalse(ok)
        self.assertIn("fecha objetivo", message.lower())
        self.assertEqual(count, 0)

    def test_add_measurement_rejects_impossible_body_fat(self):
        result = add_measurement(2, 82.0, waist=84.0, hip=96.0, fat_pct=140.0)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM measurements WHERE client_id = ?", (2,))
        count = cursor.fetchone()[0]
        conn.close()

        self.assertFalse(result.ok)
        self.assertIn("porcentaje de grasa", result.message.lower())
        self.assertEqual(count, 0)

    def test_update_user_profile_rejects_invalid_brand_color(self):
        result = update_user_profile(1, brand_accent_color="verde-lima")

        self.assertFalse(result.ok)
        self.assertIn("color hexadecimal", result.message.lower())


if __name__ == "__main__":
    unittest.main()
