import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import spg.db
from spg.db import SQLITE_BUSY_TIMEOUT_MS, db_session, get_connection, init_db, seed_data
from spg.services_refactor.checkins import (
    COACH_FOCUS_LABELS,
    get_coach_checkin_review_summary,
    get_checkin_summary,
    get_current_week_checkin,
    get_pending_checkin_reviews,
    get_recent_checkins,
    get_week_start,
    review_weekly_checkin,
    save_weekly_checkin,
)
from spg.services_refactor.library import (
    add_exercise,
    get_exercise_categories,
    get_exercises,
    update_exercise,
)
from spg.services_refactor.habits import (
    get_coach_habit_support_list,
    get_daily_habits,
    get_habit_summary,
    get_recent_habits,
    save_daily_habits,
)
from spg.services_refactor.planning import get_active_plan, get_plan_history, restore_plan, save_plan


class CheckinsPlansAndLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "feature-tests.sqlite3")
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
                (3, "other@example.com", "hash", "coach", "Otro Coach"),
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

    def test_services_auto_migrate_legacy_database(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

        legacy_dir = tempfile.TemporaryDirectory()
        self.temp_dir = legacy_dir
        self.db_path = os.path.join(legacy_dir.name, "legacy.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        spg.db._SCHEMA_READY = False

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                full_name TEXT NOT NULL,
                parq_data TEXT,
                goal TEXT,
                physical_data TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE coach_clients (
                coach_id INTEGER,
                client_id INTEGER,
                status TEXT DEFAULT 'active',
                linked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (coach_id, client_id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER,
                coach_id INTEGER,
                type TEXT,
                content TEXT,
                is_active INTEGER DEFAULT 1,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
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

        self.assertEqual(get_recent_checkins(2, coach_id=1, limit=3), [])
        self.assertTrue(save_plan(2, 1, "workout", "# Plan legado\n- Press 3x10"))

        migrated_conn = sqlite3.connect(self.db_path)
        migrated_cursor = migrated_conn.cursor()
        migrated_cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'weekly_checkins'")
        self.assertIsNotNone(migrated_cursor.fetchone())
        migrated_cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'daily_habits'")
        self.assertIsNotNone(migrated_cursor.fetchone())
        migrated_cursor.execute("PRAGMA table_info(plans)")
        columns = [row[1] for row in migrated_cursor.fetchall()]
        migrated_cursor.execute("PRAGMA table_info(weekly_checkins)")
        weekly_columns = [row[1] for row in migrated_cursor.fetchall()]
        migrated_conn.close()
        self.assertIn("source_plan_id", columns)
        self.assertIn("coach_comment", weekly_columns)
        self.assertIn("coach_focus", weekly_columns)

    def test_services_detect_db_path_switch_without_manual_schema_reset(self):
        self.assertEqual(get_recent_checkins(2, coach_id=1, limit=3), [])

        self.db_patcher.stop()
        self.temp_dir.cleanup()

        switched_dir = tempfile.TemporaryDirectory()
        self.temp_dir = switched_dir
        self.db_path = os.path.join(switched_dir.name, "switched.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()

        self.assertEqual(get_recent_checkins(2, coach_id=1, limit=3), [])

        migrated_conn = sqlite3.connect(self.db_path)
        migrated_cursor = migrated_conn.cursor()
        migrated_cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'weekly_checkins'")
        self.assertIsNotNone(migrated_cursor.fetchone())
        migrated_conn.close()

    def test_database_connections_enable_pragmas_for_integrity_and_contention(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys")
        foreign_keys = cursor.fetchone()[0]
        cursor.execute("PRAGMA busy_timeout")
        busy_timeout = cursor.fetchone()[0]
        cursor.execute("PRAGMA journal_mode")
        journal_mode = cursor.fetchone()[0]
        conn.close()

        self.assertEqual(foreign_keys, 1)
        self.assertEqual(busy_timeout, SQLITE_BUSY_TIMEOUT_MS)
        self.assertEqual(journal_mode.lower(), "wal")

    def test_database_enforces_foreign_keys(self):
        conn = get_connection()
        cursor = conn.cursor()

        with self.assertRaises(sqlite3.IntegrityError):
            cursor.execute(
                "INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)",
                (999, 2, "Mensaje inválido"),
            )

        conn.close()

    def test_db_session_rolls_back_on_write_error(self):
        with self.assertRaises(RuntimeError):
            with db_session(write=True) as cursor:
                cursor.execute(
                    "INSERT INTO nutrition_logs (client_id, date, calories, protein, carbs, fats, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (2, date.today().isoformat(), 2100, 150, 180, 60, "transacción fallida"),
                )
                raise RuntimeError("boom")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM nutrition_logs WHERE client_id = ?", (2,))
        count = cursor.fetchone()[0]
        conn.close()

        self.assertEqual(count, 0)

    def test_init_db_creates_scalability_indexes_for_hot_queries(self):
        conn = get_connection()
        cursor = conn.cursor()

        expected_indexes = {
            "coach_clients": {
                "idx_coach_clients_coach_status_client",
                "idx_coach_clients_client_status_coach",
            },
            "messages": {
                "idx_messages_receiver_read_sender_sent",
                "idx_messages_sender_receiver_sent",
            },
            "workout_sessions": {"idx_workout_sessions_client_date"},
            "nutrition_logs": {"idx_nutrition_logs_client_date"},
            "client_followups": {
                "idx_client_followups_coach_client_status_due",
                "idx_client_followups_due_queue",
            },
            "audit_logs": {
                "idx_audit_logs_coach_created",
                "idx_audit_logs_target_created",
            },
        }

        for table_name, index_names in expected_indexes.items():
            cursor.execute(f"PRAGMA index_list({table_name})")
            current_indexes = {row[1] for row in cursor.fetchall()}
            self.assertTrue(index_names.issubset(current_indexes), f"Faltan índices en {table_name}: {index_names - current_indexes}")

        conn.close()

    def test_save_weekly_checkin_upserts_same_week(self):
        week_start = get_week_start().isoformat()

        ok_create, _ = save_weekly_checkin(
            2,
            4,
            3,
            2,
            2,
            sleep_hours=7.5,
            notes="Primera versión",
            actor_user_id=2,
        )
        ok_update, _ = save_weekly_checkin(
            2,
            5,
            4,
            4,
            3,
            sleep_hours=8.0,
            notes="Versión final",
            actor_user_id=2,
        )

        current = get_current_week_checkin(2)
        summary = get_checkin_summary(2, limit=4)

        self.assertTrue(ok_create)
        self.assertTrue(ok_update)
        self.assertEqual(current["week_start"], week_start)
        self.assertEqual(current["energy_level"], 5)
        self.assertEqual(current["notes"], "Versión final")
        self.assertEqual(summary["count"], 1)
        self.assertEqual(summary["avg_sleep_hours"], 8.0)
        self.assertEqual(summary["pending_reviews"], 1)

    def test_recent_checkins_require_active_link_for_coach(self):
        save_weekly_checkin(2, 4, 4, 3, 2, sleep_hours=7.0, actor_user_id=2)

        authorized = get_recent_checkins(2, coach_id=1, limit=3)
        unauthorized = get_recent_checkins(2, coach_id=3, limit=3)

        self.assertEqual(len(authorized), 1)
        self.assertEqual(unauthorized, [])

    def test_coach_can_review_checkin_and_clear_pending_status(self):
        save_weekly_checkin(
            2,
            2,
            2,
            3,
            4,
            sleep_hours=6.5,
            notes="Semana dura",
            actor_user_id=2,
        )
        current = get_current_week_checkin(2, coach_id=1)

        ok, _ = review_weekly_checkin(
            current["id"],
            1,
            "Bajamos carga esta semana y priorizamos recuperación.",
            coach_focus="prioritize_recovery",
        )

        reviewed = get_current_week_checkin(2, coach_id=1)
        pending = get_pending_checkin_reviews(1, limit=5)
        summary = get_coach_checkin_review_summary(1)

        self.assertTrue(ok)
        self.assertEqual(reviewed["coach_focus"], "prioritize_recovery")
        self.assertEqual(reviewed["coach_focus_label"], COACH_FOCUS_LABELS["prioritize_recovery"])
        self.assertFalse(reviewed["needs_review"])
        self.assertTrue(reviewed["has_feedback"])
        self.assertEqual(pending, [])
        self.assertEqual(summary["pending_reviews"], 0)
        self.assertEqual(summary["attention_needed"], 1)

    def test_client_update_after_review_marks_checkin_pending_again(self):
        save_weekly_checkin(2, 4, 4, 4, 2, sleep_hours=8.0, actor_user_id=2)
        current = get_current_week_checkin(2, coach_id=1)
        self.assertTrue(review_weekly_checkin(current["id"], 1, "Seguimos igual", coach_focus="maintain")[0])

        ok, _ = save_weekly_checkin(
            2,
            3,
            2,
            3,
            4,
            sleep_hours=6.0,
            notes="Dormí peor",
            actor_user_id=2,
        )
        updated = get_current_week_checkin(2, coach_id=1)
        pending = get_pending_checkin_reviews(1, limit=5)
        summary = get_checkin_summary(2, limit=4, coach_id=1)

        self.assertTrue(ok)
        self.assertTrue(updated["needs_review"])
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["client_name"], "Client")
        self.assertEqual(summary["pending_reviews"], 1)

    def test_daily_habits_upsert_and_summary(self):
        ok_create, _ = save_daily_habits(
            2,
            hydration_ok=True,
            protein_ok=True,
            steps_ok=False,
            sleep_routine_ok=True,
            mobility_ok=False,
            notes="Buen día",
            actor_user_id=2,
        )
        ok_update, _ = save_daily_habits(
            2,
            hydration_ok=True,
            protein_ok=True,
            steps_ok=True,
            sleep_routine_ok=True,
            mobility_ok=True,
            notes="Cerrado completo",
            actor_user_id=2,
        )

        current = get_daily_habits(2)
        summary = get_habit_summary(2, days=7)

        self.assertTrue(ok_create)
        self.assertTrue(ok_update)
        self.assertEqual(current["score"], 5)
        self.assertEqual(current["notes"], "Cerrado completo")
        self.assertEqual(summary["logged_days"], 1)
        self.assertEqual(summary["avg_score"], 5.0)
        self.assertEqual(summary["low_days"], 0)

    def test_coach_habit_support_list_returns_low_adherence_days(self):
        save_daily_habits(
            2,
            hydration_ok=False,
            protein_ok=True,
            steps_ok=False,
            sleep_routine_ok=False,
            mobility_ok=True,
            notes="Día flojo",
            actor_user_id=2,
        )
        save_daily_habits(
            2,
            hydration_ok=True,
            protein_ok=True,
            steps_ok=True,
            sleep_routine_ok=True,
            mobility_ok=True,
            habit_date=(date.today() - timedelta(days=1)).isoformat(),
            actor_user_id=2,
        )

        support = get_coach_habit_support_list(1, limit=5, days=7)
        recent = get_recent_habits(2, coach_id=1, limit=5)

        self.assertEqual(len(support), 1)
        self.assertEqual(support[0]["client_name"], "Client")
        self.assertTrue(support[0]["needs_attention"])
        self.assertEqual(recent[0]["score"], 2)

    def test_restore_plan_creates_new_active_version_and_keeps_history(self):
        self.assertTrue(save_plan(2, 1, "workout", "# Plan A\n- Sentadilla 3x8"))
        first_plan = get_active_plan(2, "workout")
        self.assertTrue(save_plan(2, 1, "workout", "# Plan B\n- Peso muerto 4x5"))

        result = restore_plan(first_plan["id"], 1)

        active_plan = get_active_plan(2, "workout")
        history = get_plan_history(2, "workout", limit=5)

        self.assertTrue(result.ok)
        self.assertEqual(active_plan["content"], first_plan["content"])
        self.assertEqual(active_plan["source_plan_id"], first_plan["id"])
        self.assertEqual(len(history), 3)
        self.assertTrue(history[0]["is_active"])
        self.assertTrue(history[0]["is_restored"])

    def test_update_exercise_persists_changes_and_categories(self):
        added = add_exercise(
            "Remo en punta",
            "Espalda",
            "Intermedio",
            "Barra",
            instructions="Apoya el torso y controla la fase excéntrica.",
            actor_user_id=1,
        )
        created = next(exercise for exercise in get_exercises() if exercise["name"] == "Remo en punta")

        updated = update_exercise(
            created["id"],
            "Remo en punta con pausa",
            "Espalda",
            "Avanzado",
            "Barra T",
            video_url="https://example.com/remo",
            instructions="Pausa un segundo en la contracción.",
            actor_user_id=1,
        )
        exercise = next(exercise for exercise in get_exercises(query="pausa") if exercise["id"] == created["id"])
        categories = get_exercise_categories()

        self.assertTrue(added)
        self.assertTrue(updated)
        self.assertEqual(exercise["name"], "Remo en punta con pausa")
        self.assertEqual(exercise["level"], "Avanzado")
        self.assertEqual(exercise["equipment"], "Barra T")
        self.assertEqual(exercise["video_url"], "https://example.com/remo")
        self.assertIn("Espalda", categories)

    def test_seed_data_populates_extended_catalog_without_duplicates(self):
        seed_data()
        first_pass = get_exercises()
        seed_data()
        second_pass = get_exercises()

        names = {exercise["name"] for exercise in second_pass}
        categories = get_exercise_categories()

        self.assertGreaterEqual(len(first_pass), 30)
        self.assertEqual(len(first_pass), len(second_pass))
        self.assertIn("Hip Thrust", names)
        self.assertIn("Bird Dog", names)
        self.assertIn("Remo Ergómetro", names)
        self.assertIn("Glúteos", categories)
        self.assertIn("Movilidad", categories)
        self.assertIn("Cardio", categories)

    def test_get_exercises_supports_level_resource_and_equipment_search(self):
        seed_data()
        added = add_exercise(
            "Press Pallof",
            "Core",
            "Intermedio",
            "Polea",
            video_url="https://example.com/pallof",
            instructions="Mantén el tronco estable y evita la rotación.",
            actor_user_id=1,
        )

        filtered = get_exercises(
            query="polea",
            category="Core",
            level="Intermedio",
            resource_filter="video",
        )

        self.assertTrue(added)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["name"], "Press Pallof")


if __name__ == "__main__":
    unittest.main()
