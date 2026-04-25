import unittest

from spg.services_refactor.plan_builder import build_workout_plan_draft


class PlanBuilderTests(unittest.TestCase):
    def test_build_workout_plan_draft_formats_sessions_and_indications(self):
        content = build_workout_plan_draft(
            goal="mejorar fuerza y adherencia",
            plan_title="Plan fuerza base",
            sessions=[
                {
                    "title": "Día 1",
                    "focus": "Full body",
                    "exercises": [
                        {"name": "Sentadilla goblet", "prescription": "4x8", "rest_seconds": 90},
                        {"name": "Remo con mancuerna", "prescription": "3x10", "notes": "Controlar escápulas"},
                    ],
                },
                {
                    "title": "Día 2",
                    "exercises": [
                        {"name": "Peso muerto rumano", "prescription": "", "rest_seconds": 120},
                    ],
                },
            ],
            general_notes="Caminar 8.000 pasos; revisar técnica al final",
        )

        self.assertIn("# Plan fuerza base", content)
        self.assertIn("- Prioridad actual: mejorar fuerza y adherencia", content)
        self.assertIn("### Día 1", content)
        self.assertIn("- Foco: Full body", content)
        self.assertIn("- Sentadilla goblet: 4x8 | Descanso 90 s", content)
        self.assertIn("- Remo con mancuerna: 3x10 | Controlar escápulas", content)
        self.assertIn("- Peso muerto rumano: 3x10 | Descanso 120 s", content)
        self.assertIn("- Caminar 8.000 pasos", content)
        self.assertIn("- revisar técnica al final", content)

    def test_build_workout_plan_draft_requires_at_least_one_exercise(self):
        content = build_workout_plan_draft(
            goal="mantener rutina",
            sessions=[
                {"title": "Día 1", "exercises": [{"name": "   "}]},
                {"title": "Día 2", "exercises": []},
            ],
        )

        self.assertIsNone(content)


if __name__ == "__main__":
    unittest.main()
