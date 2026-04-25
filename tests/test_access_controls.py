import os
import tempfile
import unittest
from unittest.mock import patch
from datetime import date, timedelta

from spg.db import get_connection, init_db
from spg.services_refactor.dossier import add_client_note, get_client_dossier_data
from spg.services_refactor.followups import create_followup, get_coach_followup_summary, get_upcoming_followups
from spg.services_refactor.messaging import (
    get_conversations,
    get_messages,
    get_unread_message_count,
    mark_read,
    send_message,
)
from spg.services_refactor.user import (
    get_client_coaches,
    get_coach_activity,
    get_coach_dashboard_stats,
    get_coach_clients,
    has_coach_client_link,
)


class AccessControlTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()

        users = [
            (1, "coach@example.com", "hash", "coach", "Coach Uno"),
            (2, "client@example.com", "hash", "client", "Cliente Activo"),
            (3, "client2@example.com", "hash", "client", "Cliente Archivado"),
            (4, "coach2@example.com", "hash", "coach", "Coach Dos"),
        ]
        cursor.executemany(
            "INSERT INTO users (id, email, password_hash, role, full_name) VALUES (?, ?, ?, ?, ?)",
            users,
        )
        cursor.executemany(
            "INSERT INTO coach_clients (coach_id, client_id, status) VALUES (?, ?, ?)",
            [
                (1, 2, "active"),
                (1, 3, "inactive"),
            ],
        )
        cursor.execute(
            "INSERT INTO measurements (client_id, weight, waist, hip, fat_pct) VALUES (?, ?, ?, ?, ?)",
            (2, 80.0, 85.0, 100.0, 20.0),
        )
        cursor.execute(
            "INSERT INTO measurements (client_id, weight, waist, hip, fat_pct) VALUES (?, ?, ?, ?, ?)",
            (3, 75.0, 82.0, 95.0, 18.0),
        )
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        cursor.executemany(
            """
            INSERT INTO client_followups (coach_id, client_id, title, due_date, priority, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (1, 2, "Seguimiento activo", today, "high", "open"),
                (1, 3, "Seguimiento archivado", yesterday, "critical", "open"),
            ],
        )
        cursor.execute(
            "INSERT INTO messages (sender_id, receiver_id, content, is_read) VALUES (?, ?, ?, ?)",
            (4, 2, "mensaje colado", 0),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_has_coach_client_link_honors_inactive_flag(self):
        self.assertTrue(has_coach_client_link(1, 2))
        self.assertFalse(has_coach_client_link(1, 3))
        self.assertTrue(has_coach_client_link(1, 3, include_inactive=True))

    def test_dossier_requires_active_link(self):
        self.assertIsNotNone(get_client_dossier_data(1, 2))
        self.assertIsNone(get_client_dossier_data(4, 2))
        self.assertIsNone(get_client_dossier_data(1, 3))

    def test_note_and_followup_creation_reject_unauthorized_access(self):
        ok_note, _ = add_client_note(4, 2, "Riesgo", "Contenido")
        ok_followup, _ = create_followup(4, 2, "Revisar", "2026-04-05")
        archived_note, _ = add_client_note(1, 3, "Archivado", "Contenido")

        self.assertFalse(ok_note)
        self.assertFalse(ok_followup)
        self.assertFalse(archived_note)

    def test_messaging_requires_active_relationship(self):
        ok, _ = send_message(1, 2, "Hola")
        denied_archived, _ = send_message(1, 3, "Hola")
        denied_unrelated, _ = send_message(2, 4, "Hola")

        self.assertTrue(ok)
        self.assertFalse(denied_archived)
        self.assertFalse(denied_unrelated)

    def test_messaging_filters_unauthorized_rows_already_in_database(self):
        self.assertEqual(get_messages(2, 4), [])
        self.assertEqual(get_conversations(2), [])

    def test_conversations_include_preview_and_unread_metadata(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO messages (sender_id, receiver_id, content, is_read) VALUES (?, ?, ?, ?)",
            [
                (2, 1, "Necesito ajustar la rutina porque llego cargado a final de semana.", 0),
                (1, 2, "Perfecto, bajamos volumen el viernes y revisamos sensaciones.", 1),
            ],
        )
        conn.commit()
        conn.close()

        conversations = get_conversations(1)

        self.assertEqual(len(conversations), 1)
        conversation = conversations[0]
        self.assertEqual(conversation["id"], 2)
        self.assertEqual(conversation["unread_count"], 1)
        self.assertTrue(conversation["unread"])
        self.assertEqual(conversation["last_sender_id"], 1)
        self.assertTrue(conversation["last_message_is_mine"])
        self.assertIn("Perfecto", conversation["last_message_preview"])
        self.assertTrue(conversation["last_message_at"])

    def test_unread_counters_propagate_to_contact_queries_and_mark_read(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO messages (sender_id, receiver_id, content, is_read) VALUES (?, ?, ?, ?)",
            [
                (2, 1, "Tengo una duda del entreno.", 0),
                (1, 2, "Te dejo aquí el ajuste.", 0),
            ],
        )
        conn.commit()
        conn.close()

        coach_clients = get_coach_clients(1)
        client_coaches = get_client_coaches(2)

        self.assertEqual(get_unread_message_count(1), 1)
        self.assertEqual(get_unread_message_count(2), 1)
        self.assertEqual(coach_clients[0]["unread_messages"], 1)
        self.assertEqual(client_coaches[0]["unread_messages"], 1)

        self.assertTrue(mark_read(2, 1))

        refreshed_coach_clients = get_coach_clients(1)
        self.assertEqual(get_unread_message_count(1), 0)
        self.assertEqual(refreshed_coach_clients[0]["unread_messages"], 0)

    def test_coach_summaries_ignore_archived_clients(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO messages (sender_id, receiver_id, content, is_read) VALUES (?, ?, ?, ?)",
            (3, 1, "Seguimiento desde cliente archivado", 0),
        )
        conn.commit()
        conn.close()

        summary = get_coach_followup_summary(1)
        upcoming = get_upcoming_followups(1)
        activity = get_coach_activity(1)
        stats = get_coach_dashboard_stats(1)

        self.assertEqual(summary["open_count"], 1)
        self.assertEqual(summary["overdue_count"], 0)
        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0]["client_id"], 2)
        self.assertEqual(stats["unread_messages"], 0)
        self.assertTrue(activity)
        self.assertTrue(all(item["client_name"] != "Cliente Archivado" for item in activity))


if __name__ == "__main__":
    unittest.main()
