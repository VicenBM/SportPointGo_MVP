import os
import tempfile
import unittest
from unittest.mock import patch

import spg.db
from spg.db import get_connection, init_db
from spg.services_refactor.auth import login_user, register_user
from spg.services_refactor.common import hydrate_user_record
from spg.services_refactor.metrics import build_body_composition_snapshot, parse_parq
from spg.services_refactor.user import build_coach_subscription_snapshot, get_coach_branding_by_slug, get_user_data, update_user_profile


class _FakeCursor:
    def __init__(self, row):
        self._row = row

    def execute(self, _query, _params):
        return None

    def fetchone(self):
        return self._row


class _FakeConnection:
    def __init__(self, row):
        self._row = row

    def cursor(self):
        return _FakeCursor(self._row)

    def close(self):
        return None


class HydrateUserRecordTests(unittest.TestCase):
    def test_parses_json_fields_from_string_values(self):
        user = hydrate_user_record(
            {
                "id": 1,
                "email": "client@example.com",
                "physical_data": '{"height": 170, "gender": "Femenino"}',
                "parq_data": '{"q1": "Sí", "q2": "No"}',
            }
        )

        self.assertEqual(user["physical_data"]["height"], 170)
        self.assertEqual(user["physical_data"]["gender"], "Femenino")
        self.assertEqual(user["parq_data"]["q1"], "Sí")

    def test_leaves_missing_json_fields_as_is(self):
        user = hydrate_user_record({"id": 2, "physical_data": None, "parq_data": None})

        self.assertIsNone(user["physical_data"])
        self.assertIsNone(user["parq_data"])


class LoginUserTests(unittest.TestCase):
    def test_login_user_returns_hydrated_user_payload(self):
        row = {
            "id": 7,
            "email": "client@example.com",
            "password_hash": "hashed",
            "physical_data": '{"height": 172}',
            "parq_data": '{"q1": "No"}',
            "role": "client",
        }

        with patch("spg.services_refactor.auth.fetch_one", return_value=row):
            with patch("spg.services_refactor.auth.verify_password", return_value=True):
                user = login_user("CLIENT@example.com", "secret123")

        self.assertEqual(user["email"], "client@example.com")
        self.assertEqual(user["physical_data"]["height"], 172)
        self.assertEqual(user["parq_data"]["q1"], "No")


class MetricsTests(unittest.TestCase):
    def test_parse_parq_understands_spanish_yes_values(self):
        self.assertTrue(parse_parq({"q1": "Sí", "q2": "No"}))
        self.assertFalse(parse_parq({"q1": "No", "q2": "No"}))

    def test_body_composition_snapshot_handles_real_project_fields(self):
        snapshot = build_body_composition_snapshot(
            {"weight": 82, "waist": 92, "hip": 101},
            {"height": 178, "gender": "Masculino"},
        )

        self.assertEqual(snapshot["bmi"], 25.88)
        self.assertEqual(snapshot["whr"], 0.91)
        self.assertEqual(snapshot["whr_risk"], "Moderado")
        self.assertEqual(snapshot["whtr"], 0.52)
        self.assertEqual(snapshot["whtr_status"], "En riesgo")
        self.assertTrue(snapshot["has_central_risk"])


class UserProfilePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (id, email, password_hash, role, full_name) VALUES (?, ?, ?, ?, ?)",
            (1, "client@example.com", "hash", "client", "Juan Cliente"),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_update_user_profile_persists_profile_image(self):
        updated = update_user_profile(
            1,
            full_name="  Juan   Cliente  ",
            profile_image="data:image/png;base64,abc123",
        )
        user = get_user_data(1)

        self.assertTrue(updated.ok)
        self.assertEqual(updated.message, "Perfil actualizado correctamente.")
        self.assertEqual(user["full_name"], "Juan Cliente")
        self.assertEqual(user["profile_image"], "data:image/png;base64,abc123")

    def test_update_user_profile_can_clear_profile_image(self):
        update_user_profile(1, profile_image="data:image/png;base64,abc123")

        updated = update_user_profile(1, clear_profile_image=True)
        user = get_user_data(1)

        self.assertTrue(updated.ok)
        self.assertIsNone(user["profile_image"])


class AuthSchemaBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "fresh.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        spg.db._SCHEMA_READY = None

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_register_user_bootstraps_schema_on_fresh_database(self):
        created = register_user("fresh@example.com", "secret123", "  Fresh User  ", "client")
        logged_in = login_user("fresh@example.com", "secret123")

        self.assertTrue(created.ok)
        self.assertEqual(created.message, "Cuenta creada correctamente.")
        self.assertIsNotNone(logged_in)
        self.assertEqual(logged_in["full_name"], "Fresh User")

    def test_register_user_initializes_free_trial_for_coach(self):
        created = register_user("coach.trial@example.com", "secret123", "  Trial Coach  ", "coach")
        coach = login_user("coach.trial@example.com", "secret123")

        self.assertTrue(created.ok)
        self.assertIn("prueba gratuita", created.message.lower())
        self.assertEqual(coach["subscription_status"], "trialing")
        self.assertEqual(coach["billing_cycle"], "monthly")
        self.assertIsNotNone(coach["trial_started_at"])
        self.assertIsNotNone(coach["trial_ends_at"])
        self.assertEqual(coach["brand_accent_color"], "#c0e22a")


class CoachBrandingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "branding.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO users (id, email, password_hash, role, full_name)
            VALUES (?, ?, ?, ?, ?)
            """,
            (10, "coach@example.com", "hash", "coach", "Víctor Coach"),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_update_user_profile_persists_coach_branding(self):
        result = update_user_profile(
            10,
            brand_name="Víctor Performance",
            brand_slug="Victor Performance Madrid",
            brand_logo="data:image/png;base64,brand123",
            brand_tagline="Seguimiento claro para clientes que entrenan en serio.",
            brand_accent_color="#34c759",
        )
        coach = get_user_data(10)

        self.assertTrue(result.ok)
        self.assertEqual(coach["brand_name"], "Víctor Performance")
        self.assertEqual(coach["brand_slug"], "victor-performance-madrid")
        self.assertEqual(coach["brand_logo"], "data:image/png;base64,brand123")
        self.assertEqual(coach["brand_tagline"], "Seguimiento claro para clientes que entrenan en serio.")
        self.assertEqual(coach["brand_accent_color"], "#34c759")

    def test_get_coach_branding_by_slug_returns_brand_payload(self):
        update_user_profile(
            10,
            brand_name="Víctor Performance",
            brand_slug="victor-performance",
            brand_logo="data:image/png;base64,brand123",
            brand_tagline="Seguimiento claro",
            brand_accent_color="#34c759",
        )

        branding = get_coach_branding_by_slug("Víctor Performance")

        self.assertIsNotNone(branding)
        self.assertEqual(branding["coach_id"], 10)
        self.assertEqual(branding["brand_slug"], "victor-performance")
        self.assertEqual(branding["display_name"], "Víctor Performance")
        self.assertEqual(branding["brand_logo"], "data:image/png;base64,brand123")
        self.assertEqual(branding["brand_tagline"], "Seguimiento claro")
        self.assertEqual(branding["brand_accent_color"], "#34c759")

    def test_update_user_profile_persists_subscription_configuration(self):
        result = update_user_profile(
            10,
            subscription_status="active",
            billing_cycle="annual",
            trial_ends_at="2026-04-20",
            subscription_renews_at="2027-04-20",
        )
        coach = get_user_data(10)

        self.assertTrue(result.ok)
        self.assertEqual(coach["subscription_status"], "active")
        self.assertEqual(coach["billing_cycle"], "annual")
        self.assertEqual(coach["trial_ends_at"], "2026-04-20")
        self.assertEqual(coach["subscription_renews_at"], "2027-04-20")

    def test_register_user_can_link_client_to_coach_during_signup(self):
        created = register_user(
            "client.linked@example.com",
            "secret123",
            "Lucía Cliente",
            "client",
            linked_coach_id=10,
        )

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT cc.status, u.full_name
            FROM coach_clients cc
            JOIN users u ON u.id = cc.client_id
            WHERE cc.coach_id = ? AND u.email = ?
            """,
            (10, "client.linked@example.com"),
        )
        link = cursor.fetchone()
        conn.close()

        self.assertTrue(created.ok)
        self.assertIn("vinculada correctamente", created.message)
        self.assertIsNotNone(link)
        self.assertEqual(link["status"], "active")
        self.assertEqual(link["full_name"], "Lucía Cliente")

    def test_build_coach_subscription_snapshot_reports_trial_days(self):
        register_user("coach.snapshot@example.com", "secret123", "Coach Snapshot", "coach")
        coach = login_user("coach.snapshot@example.com", "secret123")

        snapshot = build_coach_subscription_snapshot(coach)

        self.assertEqual(snapshot["status"], "trialing")
        self.assertEqual(snapshot["billing_cycle"], "monthly")
        self.assertIsInstance(snapshot["days_left"], int)
        self.assertIn("prueba gratuita", snapshot["headline"].lower())


if __name__ == "__main__":
    unittest.main()
