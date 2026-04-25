import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from spg.db import get_connection, init_db
from spg.services_refactor.checkins import save_weekly_checkin
from spg.services_refactor.habits import save_daily_habits
from spg.services_refactor.insights import (
    build_client_readiness,
    build_client_readiness_from_signals,
    build_coach_operational_roster,
    build_coach_priority_feed,
    get_coach_operational_summary,
    get_coach_priority_summary,
)
from spg.services_refactor.planning import save_plan


class InsightsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "insights.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO users (id, email, password_hash, role, full_name, goal) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, "coach@example.com", "hash", "coach", "Coach", None),
                (2, "solid@example.com", "hash", "client", "Cliente Sólido", "Mantener forma"),
                (3, "risk@example.com", "hash", "client", "Cliente Riesgo", "Perder grasa"),
            ],
        )
        cursor.executemany(
            "INSERT INTO coach_clients (coach_id, client_id, status) VALUES (?, ?, ?)",
            [
                (1, 2, "active"),
                (1, 3, "active"),
            ],
        )

        for days_back in range(4):
            entry_date = (date.today() - timedelta(days=days_back)).isoformat()
            cursor.execute(
                "INSERT INTO nutrition_logs (client_id, date, calories, protein, carbs, fats) VALUES (?, ?, ?, ?, ?, ?)",
                (2, entry_date, 2100, 150, 210, 60),
            )
        cursor.execute(
            "INSERT INTO nutrition_logs (client_id, date, calories, protein, carbs, fats) VALUES (?, ?, ?, ?, ?, ?)",
            (3, date.today().isoformat(), 1400, 80, 120, 45),
        )

        cursor.executemany(
            "INSERT INTO workout_sessions (client_id, name, date) VALUES (?, ?, ?)",
            [
                (2, "Sesión A", date.today().isoformat()),
                (2, "Sesión B", (date.today() - timedelta(days=2)).isoformat()),
            ],
        )
        conn.commit()
        conn.close()

        save_plan(2, 1, "workout", "# Plan sólido\n- Sentadilla 3x8")
        save_plan(2, 1, "nutrition", "# Plan sólido\n- 4 comidas simples")

        save_weekly_checkin(2, 4, 4, 4, 2, sleep_hours=8.0, actor_user_id=2)
        save_weekly_checkin(3, 2, 1, 2, 5, sleep_hours=5.5, actor_user_id=3)

        for days_back in range(3):
            save_daily_habits(
                2,
                habit_date=(date.today() - timedelta(days=days_back)).isoformat(),
                hydration_ok=True,
                protein_ok=True,
                steps_ok=True,
                sleep_routine_ok=True,
                mobility_ok=days_back != 0,
                actor_user_id=2,
            )
        save_daily_habits(
            3,
            hydration_ok=False,
            protein_ok=True,
            steps_ok=False,
            sleep_routine_ok=False,
            mobility_ok=False,
            notes="Semana desordenada",
            actor_user_id=3,
        )

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_build_client_readiness_from_signals_prioritizes_recovery_and_structure(self):
        insight = build_client_readiness_from_signals(
            workout_summary={"session_count": 0, "set_count": 0},
            nutrition_summary={"logged_days": 1},
            habit_summary={"logged_days": 1, "avg_score": 1.5, "low_days": 1, "max_score": 5},
            current_checkin={
                "stress_level": 5,
                "sleep_hours": 5.5,
                "adherence_training": 1,
                "adherence_nutrition": 2,
            },
            today_habits={"missing_labels": ["Hidratación", "Pasos", "Rutina de sueño"]},
            has_workout_plan=False,
            has_nutrition_plan=False,
        )

        self.assertLess(insight["readiness_score"], 45)
        self.assertEqual(insight["primary_focus"], "structure")
        self.assertTrue(insight["priority_lines"])

    def test_build_client_readiness_uses_real_project_data(self):
        solid = build_client_readiness(2)
        risk = build_client_readiness(3)

        self.assertGreaterEqual(solid["readiness_score"], 70)
        self.assertIn(solid["status"], {"Muy sólido", "Estable"})
        self.assertLess(risk["readiness_score"], solid["readiness_score"])
        self.assertTrue(risk["priority_lines"])

    def test_build_coach_priority_feed_orders_most_at_risk_first(self):
        feed = build_coach_priority_feed(1, limit=5)
        summary = get_coach_priority_summary(1)

        self.assertEqual(feed[0]["client_name"], "Cliente Riesgo")
        self.assertGreater(feed[0]["priority_score"], feed[1]["priority_score"])
        self.assertEqual(summary["feed_size"], 2)
        self.assertGreaterEqual(summary["clients_needing_attention"], 1)

    def test_operational_roster_adds_action_state_and_summary(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO client_followups (coach_id, client_id, title, due_date, priority, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (1, 3, "Revisar adherencia", (date.today() - timedelta(days=1)).isoformat(), "critical", "open"),
        )
        cursor.execute(
            "UPDATE users SET password_reset_required = 1 WHERE id = ?",
            (2,),
        )
        cursor.execute(
            "INSERT INTO messages (sender_id, receiver_id, content, is_read) VALUES (?, ?, ?, ?)",
            (3, 1, "Necesito ayuda con la semana", 0),
        )
        conn.commit()
        conn.close()

        roster = build_coach_operational_roster(1)
        summary = get_coach_operational_summary(1)

        self.assertEqual(roster[0]["full_name"], "Cliente Riesgo")
        self.assertEqual(roster[0]["operational_state_key"], "followup_overdue")
        self.assertIn("seguimiento", roster[0]["next_step"].lower())
        self.assertEqual(roster[1]["operational_state_key"], "access_pending")
        self.assertEqual(summary["attention_clients"], 1)
        self.assertEqual(summary["access_pending"], 1)


if __name__ == "__main__":
    unittest.main()
