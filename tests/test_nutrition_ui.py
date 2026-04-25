import unittest

from spg.ui.nutrition import (
    build_nutrition_entry_snapshot,
    build_nutrition_summary_metrics,
    build_nutrition_today_metrics,
    normalize_nutrition_checkin_payload,
)


class NutritionUiHelpersTests(unittest.TestCase):
    def test_build_nutrition_summary_metrics_formats_operational_cards(self):
        metrics = build_nutrition_summary_metrics(
            {
                "logged_days": 4,
                "avg_adherence": 3.7,
                "avg_water_liters": 2.1,
                "pending_reviews": 2,
            }
        )

        self.assertEqual(metrics[0]["label"], "Días con registro")
        self.assertEqual(metrics[0]["value"], 4)
        self.assertEqual(metrics[1]["value"], "3.7")
        self.assertEqual(metrics[1]["unit"], "/5")
        self.assertEqual(metrics[2]["value"], "2.1")
        self.assertEqual(metrics[3]["value"], 2)

    def test_build_nutrition_today_metrics_formats_daily_snapshot(self):
        metrics = build_nutrition_today_metrics(
            {
                "total_cal": 2100,
                "total_prot": 165.0,
                "total_water_liters": 2.5,
                "avg_adherence": 4.0,
            }
        )

        self.assertEqual(metrics[0]["value"], 2100)
        self.assertEqual(metrics[1]["value"], "165.0")
        self.assertEqual(metrics[1]["unit"], "g")
        self.assertEqual(metrics[2]["value"], "2.5")
        self.assertEqual(metrics[3]["value"], "4.0")

    def test_build_nutrition_entry_snapshot_centralizes_history_and_feedback_copy(self):
        snapshot = build_nutrition_entry_snapshot(
            {
                "date": "2026-04-05",
                "context_label": "Restaurante",
                "adherence_label": "2/5",
                "water_label": "1.2 L",
                "hunger_label": "4/5",
                "protein_target_label": "No",
                "meals_out": 2,
                "calories": 2300,
                "protein": 130,
                "carbs": 250,
                "fats": 80,
                "notes": "Comida social y poco margen.",
                "needs_review": True,
                "attention_score": 4,
                "coach_comment": "Simplifica la siguiente cena.",
                "reviewed_at": "2026-04-05 18:30:00",
            }
        )

        self.assertEqual(snapshot["headline"], "05/04/2026 · Restaurante · 2/5")
        self.assertIn("Agua 1.2 L", snapshot["meta_line"])
        self.assertIn("2 comidas fuera", snapshot["meta_line"])
        self.assertEqual(snapshot["status_label"], "Pendiente de revisar")
        self.assertEqual(snapshot["priority_tone"], "danger")
        self.assertIn("Macros: 2300 kcal · P 130 g · C 250 g · G 80 g", snapshot["detail_lines"])
        self.assertEqual(snapshot["feedback_lines"][0], "Simplifica la siguiente cena.")
        self.assertIn("Revisado:", snapshot["feedback_lines"][1])

    def test_normalize_nutrition_checkin_payload_keeps_custom_context_and_optional_macros(self):
        payload = normalize_nutrition_checkin_payload(
            day_context_choice="Otro",
            day_context_detail="Cena de empresa",
            calories=0,
            protein=0,
            carbs=0,
            fats=0,
        )

        self.assertEqual(payload["day_context"], "Cena de empresa")
        self.assertIsNone(payload["calories"])
        self.assertIsNone(payload["protein"])
        self.assertIsNone(payload["carbs"])
        self.assertIsNone(payload["fats"])

    def test_normalize_nutrition_checkin_payload_preserves_named_context_and_macros(self):
        payload = normalize_nutrition_checkin_payload(
            day_context_choice="Viaje",
            day_context_detail="",
            calories=2200,
            protein=160,
            carbs=240,
            fats=70,
        )

        self.assertEqual(payload["day_context"], "Viaje")
        self.assertEqual(payload["calories"], 2200.0)
        self.assertEqual(payload["protein"], 160.0)
        self.assertEqual(payload["carbs"], 240.0)
        self.assertEqual(payload["fats"], 70.0)


if __name__ == "__main__":
    unittest.main()
