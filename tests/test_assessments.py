import os
import tempfile
import unittest
from unittest.mock import patch

from spg.db import get_connection, init_db
from spg.services_refactor.assessments import (
    build_assessment_preview,
    build_assessment_summary_markdown,
    get_assessment_history,
    get_assessment_tracking_rows,
    get_latest_assessment,
    save_assessment,
)
from spg.services_refactor.user import get_measurements, get_user_data


class AssessmentServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "assessments.sqlite3")
        self.db_patcher = patch("spg.db.DB_PATH", self.db_path)
        self.db_patcher.start()
        init_db()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO users (id, email, password_hash, role, full_name) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "coach@example.com", "hash", "coach", "Coach Demo"),
                (2, "client@example.com", "hash", "client", "Client Demo"),
                (3, "other@example.com", "hash", "coach", "Other Coach"),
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

    def test_save_assessment_persists_results_and_syncs_measurements(self):
        result = save_assessment(
            1,
            2,
            {
                "assessed_at": "2026-04-14",
                "birth_date": "1992-06-18",
                "sex": "Masculino",
                "objective_main": "Bajar grasa y mejorar capacidad aeróbica",
                "habitual_activity": "Trabajo de oficina y 3 sesiones semanales",
                "pathologies": "Molestia leve en hombro derecho",
                "medications": "Ninguna",
                "next_review_at": "2026-05-14",
                "weight_kg": "82.4",
                "height_cm": "178",
                "waist_cm": "88",
                "hip_cm": "101",
                "chest_mm": "11",
                "triceps_mm": "15",
                "suprailiac_mm": "14",
                "abdominal_mm": "19",
                "subscapular_mm": "12",
                "midaxillary_mm": "10",
                "thigh_mm": "21",
                "resting_hr_bpm": "57",
                "systolic_bp_mmhg": "118",
                "diastolic_bp_mmhg": "73",
                "push_ups_60_reps": "34",
                "sit_and_reach_cm": "7.5",
                "cooper_km": "2.48",
                "handgrip_right_kg": "43.5",
                "handgrip_left_kg": "41.2",
                "single_leg_balance_s": "29.4",
                "y_balance_cm": "86",
                "squat_5rm_kg": "92.5",
                "bench_press_5rm_kg": "67.5",
                "lat_pulldown_5rm_kg": "58",
                "shoulder_press_5rm_kg": "36",
                "notes": "Buena tolerancia general. Subir volumen aeróbico progresivamente.",
            },
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.data["assessment_number"], 1)

        latest = get_latest_assessment(2, coach_id=1)
        self.assertIsNotNone(latest)
        self.assertEqual(latest["assessment_number"], 1)
        self.assertEqual(latest["objective_main"], "Bajar grasa y mejorar capacidad aeróbica")
        self.assertEqual(latest["age_years"], 33)
        self.assertAlmostEqual(latest["metrics"]["bmi"], 26.01, places=2)
        self.assertAlmostEqual(latest["metrics"]["whr"], 0.87, places=2)
        self.assertEqual(latest["metric_details"]["whr"]["classification"], "Bajo")
        self.assertAlmostEqual(latest["metrics"]["vo2max_cooper"], 44.16, places=2)
        self.assertAlmostEqual(latest["metrics"]["squat_1rm_est"], 107.9, places=1)
        self.assertGreater(latest["metrics"]["body_fat_pct_jp7"], 0)

        measurements = get_measurements(2)
        self.assertEqual(len(measurements), 1)
        self.assertEqual(measurements[0]["date"], "2026-04-14")
        self.assertAlmostEqual(measurements[0]["weight"], 82.4, places=1)
        self.assertAlmostEqual(measurements[0]["waist"], 88.0, places=1)
        self.assertAlmostEqual(measurements[0]["hip"], 101.0, places=1)

        client = get_user_data(2)
        self.assertEqual(client["goal"], "Bajar grasa y mejorar capacidad aeróbica")
        self.assertEqual(client["physical_data"]["height"], 178.0)
        self.assertEqual(client["physical_data"]["age"], 33)
        self.assertEqual(client["physical_data"]["gender"], "Masculino")
        self.assertEqual(client["physical_data"]["birth_date"], "1992-06-18")

        summary = build_assessment_summary_markdown(1, 2, assessment_id=latest["id"])
        self.assertIn("Valoración física", summary)
        self.assertIn("Client Demo", summary)
        self.assertIn("VO2max (Cooper)", summary)

    def test_save_assessment_auto_numbers_history_and_builds_tracking_rows(self):
        first = save_assessment(
            1,
            2,
            {
                "assessed_at": "2026-04-14",
                "sex": "Masculino",
                "birth_date": "1992-06-18",
                "weight_kg": "82",
                "height_cm": "178",
                "cooper_km": "2.40",
            },
        )
        second = save_assessment(
            1,
            2,
            {
                "assessed_at": "2026-05-14",
                "sex": "Masculino",
                "birth_date": "1992-06-18",
                "weight_kg": "79.8",
                "height_cm": "178",
                "cooper_km": "2.62",
            },
        )

        self.assertTrue(first.ok)
        self.assertTrue(second.ok)
        self.assertEqual(second.data["assessment_number"], 2)

        history = get_assessment_history(2, coach_id=1, limit=5)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["assessment_number"], 2)
        self.assertEqual(history[1]["assessment_number"], 1)

        tracking_rows = get_assessment_tracking_rows(2, coach_id=1, limit=5)
        self.assertEqual(len(tracking_rows), 2)
        self.assertEqual(tracking_rows[0]["Valoración"], 2)
        self.assertAlmostEqual(tracking_rows[0]["Peso (kg)"], 79.8, places=1)
        self.assertAlmostEqual(tracking_rows[1]["Peso (kg)"], 82.0, places=1)

    def test_build_assessment_preview_calculates_live_metrics_and_zones(self):
        preview = build_assessment_preview(
            {
                "assessed_at": "2026-04-14",
                "birth_date": "1992-06-18",
                "sex": "Masculino",
                "weight_kg": "82.4",
                "height_cm": "178",
                "waist_cm": "88",
                "hip_cm": "101",
                "chest_mm": "11",
                "triceps_mm": "15",
                "suprailiac_mm": "14",
                "abdominal_mm": "19",
                "subscapular_mm": "12",
                "midaxillary_mm": "10",
                "thigh_mm": "21",
                "resting_hr_bpm": "57",
                "systolic_bp_mmhg": "118",
                "diastolic_bp_mmhg": "73",
                "push_ups_60_reps": "34",
                "sit_and_reach_cm": "7.5",
                "cooper_km": "2.48",
                "squat_5rm_kg": "92.5",
            }
        )

        self.assertTrue(preview.ok)
        self.assertEqual(preview.data["age_years"], 33)
        self.assertAlmostEqual(preview.data["metrics"]["bmi"], 26.01, places=2)
        self.assertEqual(preview.data["classifications"]["whr"], "Bajo")
        self.assertEqual(preview.data["classifications"]["blood_pressure"], "Óptima")
        self.assertEqual(preview.data["classifications"]["vo2max_cooper"], "Bueno")
        self.assertEqual(preview.data["zones"]["z1"]["low"], 122)
        self.assertEqual(preview.data["zones"]["z1"]["high"], 135)
        self.assertAlmostEqual(preview.data["strength"]["squat"]["one_rm"], 107.9, places=1)
        self.assertAlmostEqual(preview.data["strength"]["squat"]["ratio_bodyweight"], 1.31, places=2)

    def test_build_assessment_preview_returns_validation_error_for_invalid_dates(self):
        preview = build_assessment_preview(
            {
                "assessed_at": "2026-04-14",
                "birth_date": "2026-99-99",
                "sex": "Masculino",
            }
        )

        self.assertFalse(preview.ok)
        self.assertIn("fecha de nacimiento", preview.message.lower())

    def test_save_assessment_rejects_unlinked_coach(self):
        result = save_assessment(
            3,
            2,
            {
                "assessed_at": "2026-04-14",
                "weight_kg": "80",
            },
        )

        self.assertFalse(result.ok)
        self.assertIn("No tienes acceso", result.message)


if __name__ == "__main__":
    unittest.main()
