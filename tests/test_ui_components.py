import unittest
from unittest.mock import Mock, patch

try:
    import pandas as pd
except Exception:  # pragma: no cover - local environment may lack a working pandas/numpy wheel
    pd = None

from spg.ui import components
from spg.ui import iconography


class UiComponentsTests(unittest.TestCase):
    def test_material_icon_html_renders_class_based_icon(self):
        html = iconography.material_icon_html("dashboard", size=22)

        self.assertIn("spg-icon-dashboard", html)
        self.assertIn("--icon-size:22px", html)
        self.assertIn("spg-inline-icon", html)

    def test_build_icon_css_rules_embed_svg_masks(self):
        css = iconography.build_icon_css_rules()

        self.assertIn(".spg-icon-dashboard", css)
        self.assertIn("data:image/svg+xml;utf8,", css)
        self.assertIn("--icon-mask:", css)

    def test_build_user_avatar_html_uses_uploaded_image_when_present(self):
        html = components.build_user_avatar_html(
            {"full_name": "Juan Cliente", "profile_image": "data:image/png;base64,abc123"},
            size=64,
        )

        self.assertIn("data:image/png;base64,abc123", html)
        self.assertIn("--avatar-size:64px", html)
        self.assertIn("<img", html)

    def test_build_user_avatar_html_falls_back_to_initials(self):
        html = components.build_user_avatar_html({"full_name": "Juan Cliente"}, size=48)

        self.assertIn("JC", html)
        self.assertIn("spg-avatar-fallback", html)

    def test_build_metric_card_html_keeps_single_complete_block(self):
        html = components.build_metric_card_html(
            "Con vídeo",
            30,
            unit="items",
            color="#6fe3ff",
            icon="monitoring",
        )

        self.assertTrue(html.startswith("<div class=\"spg-card\""))
        self.assertIn("spg-card-label\">Con vídeo<", html)
        self.assertIn("spg-card-value\">30 <span class=\"spg-card-unit\">items</span>", html)
        self.assertIn("spg-inline-icon", html)
        self.assertNotIn("data:image", html)

    def test_build_pill_row_html_groups_multiple_pills(self):
        html = components.build_pill_row_html(
            [
                {"label": "Acción", "value": "Atención inmediata", "tone": "danger"},
                {"label": "Score", "value": "42/100", "tone": "warning"},
            ]
        )

        self.assertIn("spg-pill-row", html)
        self.assertIn("spg-pill-danger", html)
        self.assertIn("Atención inmediata", html)
        self.assertIn("42/100", html)

    def test_render_metric_cards_wraps_rows_without_manual_columns(self):
        class _FakeColumn:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        class _FakeStreamlit:
            def __init__(self):
                self.column_calls = []

            def columns(self, count):
                self.column_calls.append(count)
                return [_FakeColumn() for _ in range(count)]

        fake_st = _FakeStreamlit()
        metric_calls = []

        def fake_metric_card(*args, **kwargs):
            metric_calls.append((args, kwargs))

        with patch.object(components, "_get_streamlit", return_value=fake_st):
            with patch.object(components, "metric_card", side_effect=fake_metric_card):
                components.render_metric_cards(
                    [
                        {"label": "A", "value": 1},
                        {"label": "B", "value": 2},
                        {"label": "C", "value": 3},
                        {"label": "D", "value": 4},
                        {"label": "E", "value": 5},
                    ],
                    wrap_at=4,
                )

        self.assertEqual(fake_st.column_calls, [4, 1])
        self.assertEqual(len(metric_calls), 5)

    def test_build_navigation_branding_prefers_coach_brand(self):
        branding = components.build_navigation_branding(
            {
                "full_name": "Víctor Coach",
                "brand_name": "Víctor Performance",
                "brand_logo": "data:image/png;base64,brand123",
                "brand_tagline": "Seguimiento premium",
                "brand_accent_color": "#34c759",
            },
            "coach",
        )

        self.assertEqual(branding["kicker"], "Marca activa")
        self.assertEqual(branding["name"], "Víctor Performance")
        self.assertEqual(branding["logo_src"], "data:image/png;base64,brand123")
        self.assertEqual(branding["tagline"], "Seguimiento premium")
        self.assertEqual(branding["accent_color"], "#34c759")
        self.assertTrue(branding["is_custom"])

    def test_build_navigation_branding_uses_single_client_coach_branding(self):
        with patch.object(components, "_get_logo_data_uri", return_value="data:image/png;base64,default123"):
            branding = components.build_navigation_branding(
                {"full_name": "Lucía Cliente"},
                "client",
                linked_coaches=[
                    {
                        "full_name": "Víctor Coach",
                        "brand_name": "Víctor Performance",
                        "brand_logo": "data:image/png;base64,brand123",
                        "brand_tagline": "Seguimiento premium",
                        "brand_accent_color": "#34c759",
                        "status": "active",
                    }
                ],
            )

        self.assertEqual(branding["kicker"], "Tu entrenador")
        self.assertEqual(branding["name"], "Víctor Performance")
        self.assertEqual(branding["subtitle"], "Lucía Cliente")
        self.assertEqual(branding["tagline"], "Seguimiento premium")
        self.assertEqual(branding["accent_color"], "#34c759")
        self.assertEqual(branding["logo_src"], "data:image/png;base64,brand123")

    def test_build_navigation_shell_html_renders_brand_and_user_context(self):
        html = components.build_navigation_shell_html(
            {"full_name": "Lucía Cliente", "profile_image": "data:image/png;base64,avatar123"},
            "client",
            "Cliente",
            "Inicio",
            "home",
            branding={
                "kicker": "Tu entrenador",
                "name": "Víctor Performance",
                "subtitle": "Lucía Cliente",
                "tagline": "Seguimiento premium",
                "accent_color": "#34c759",
                "logo_src": "data:image/png;base64,brand123",
            },
        )

        self.assertIn("Víctor Performance", html)
        self.assertIn("Tu entrenador", html)
        self.assertIn("data:image/png;base64,brand123", html)
        self.assertIn("data:image/png;base64,avatar123", html)
        self.assertIn("spg-shell-subtitle", html)
        self.assertIn("Seguimiento premium", html)
        self.assertIn("--shell-accent:#34c759", html)

    def test_build_visual_story_html_renders_logo_avatars_and_pills(self):
        html = components.build_visual_story_html(
            kicker="Tu entorno",
            title="Víctor Performance",
            description="Seguimiento claro con una sola referencia visual.",
            accent="#34c759",
            logo_src="data:image/png;base64,brand123",
            logo_name="Víctor Performance",
            avatars=[
                {"full_name": "Víctor Coach", "profile_image": "data:image/png;base64,coach123"},
                {"full_name": "Lucía Cliente", "profile_image": "data:image/png;base64,client123"},
            ],
            pills=[
                {"label": "Estado", "value": "Estable", "tone": "highlight"},
                {"label": "Coach", "value": "Activo", "tone": "default"},
            ],
        )

        self.assertIn("spg-visual-story", html)
        self.assertIn("Víctor Performance", html)
        self.assertIn("Seguimiento claro con una sola referencia visual.", html)
        self.assertIn("data:image/png;base64,brand123", html)
        self.assertIn("data:image/png;base64,coach123", html)
        self.assertIn("data:image/png;base64,client123", html)
        self.assertIn("spg-pill-row", html)
        self.assertIn("--story-accent:#34c759", html)

    def test_build_exercise_thumbnail_src_uses_youtube_preview_when_available(self):
        src = components.build_exercise_thumbnail_src(
            {
                "name": "Remo en polea",
                "video_url": "https://www.youtube.com/watch?v=abc123XYZ89",
            }
        )

        self.assertEqual(src, "https://img.youtube.com/vi/abc123XYZ89/hqdefault.jpg")

    def test_build_exercise_thumbnail_src_falls_back_to_generated_svg(self):
        src = components.build_exercise_thumbnail_src(
            {
                "name": "Sentadilla búlgara",
                "category": "Piernas",
                "level": "Intermedio",
                "equipment": "Banco / Mancuernas",
                "video_url": "https://example.com/video",
            }
        )

        self.assertTrue(src.startswith("data:image/svg+xml;utf8,"))
        self.assertIn("Sentadilla", src)

    def test_build_exercise_thumbnail_html_wraps_thumbnail_image(self):
        html = components.build_exercise_thumbnail_html(
            {
                "name": "Hip Thrust",
                "category": "Glúteos",
                "level": "Intermedio",
            },
            compact=True,
        )

        self.assertIn("spg-exercise-thumb", html)
        self.assertIn("spg-exercise-thumb-compact", html)
        self.assertIn("<img", html)
        self.assertIn("Hip Thrust", html)

    def test_build_exercise_catalog_card_html_renders_video_level_and_meta(self):
        html = components.build_exercise_catalog_card_html(
            {
                "id": "E010",
                "name": "Remo & control escapular",
                "category": "Espalda",
                "equipment": "Polea",
                "level": "Intermedio",
                "instructions": "Tira con codos y controla la vuelta.",
                "video_url": "https://youtu.be/abc123XYZ89",
            },
            active=True,
        )

        self.assertIn("spg-exercise-card", html)
        self.assertIn("spg-exercise-card-active", html)
        self.assertIn("E010", html)
        self.assertIn("Remo &amp; control escapular", html)
        self.assertIn("spg-exercise-card-video-flag", html)
        self.assertIn("YouTube", html)
        self.assertIn("spg-exercise-card-level-warning", html)
        self.assertIn("Grupo <strong>Espalda</strong>", html)
        self.assertIn("Equipo <strong>Polea</strong>", html)

    def test_describe_exercise_video_marks_youtube_as_embeddable(self):
        meta = components.describe_exercise_video(
            {"video_url": "https://youtu.be/abc123XYZ89"}
        )

        self.assertTrue(meta["has_video"])
        self.assertTrue(meta["can_embed"])
        self.assertEqual(meta["source_label"], "YouTube")

    def test_describe_exercise_video_marks_direct_file_as_embeddable(self):
        meta = components.describe_exercise_video(
            {"video_url": "https://cdn.example.com/demo/video.mp4"}
        )

        self.assertTrue(meta["has_video"])
        self.assertTrue(meta["can_embed"])
        self.assertEqual(meta["source_label"], "Archivo")

    def test_describe_exercise_video_falls_back_to_external_link(self):
        meta = components.describe_exercise_video(
            {"video_url": "https://example.com/landing-page"}
        )

        self.assertTrue(meta["has_video"])
        self.assertFalse(meta["can_embed"])
        self.assertEqual(meta["source_label"], "Enlace externo")

    def test_render_html_block_prefers_streamlit_html(self):
        fake_st = Mock()
        fake_st.html = Mock()
        fake_st.markdown = Mock()

        with patch.object(components, "_get_streamlit", return_value=fake_st):
            components._render_html_block("<div>ok</div>")

        fake_st.html.assert_called_once_with("<div>ok</div>")
        fake_st.markdown.assert_not_called()

    @unittest.skipIf(pd is None, "pandas no está disponible en este entorno")
    def test_apply_dataframe_fallback_formatting_renames_and_formats_columns(self):
        dataframe = pd.DataFrame(
            [
                {"date": "01/04/2026", "weight": 82.25, "notes": None},
            ]
        )

        formatted = components._apply_dataframe_fallback_formatting(
            dataframe,
            column_config={
                "date": {"label": "Fecha", "type_config": {"type": "text"}},
                "weight": {"label": "Peso", "type_config": {"type": "number", "format": "%.1f"}},
                "notes": {"label": "Notas", "type_config": {"type": "text"}},
            },
        )

        self.assertEqual(list(formatted.columns), ["Fecha", "Peso", "Notas"])
        self.assertEqual(formatted.iloc[0]["Peso"], "82.2")

    @unittest.skipIf(pd is None, "pandas no está disponible en este entorno")
    def test_render_dataframe_falls_back_to_html_when_pyarrow_is_missing(self):
        dataframe = pd.DataFrame([{"value": 1}])
        pyarrow_error = ModuleNotFoundError("No module named 'pyarrow.lib'")
        pyarrow_error.name = "pyarrow.lib"
        fake_st = Mock()
        fake_st.dataframe.side_effect = pyarrow_error
        fake_st.caption = Mock()
        fake_st.html = None
        fake_st.markdown = Mock()

        with patch.object(components, "_get_streamlit", return_value=fake_st):
            components.render_dataframe(dataframe, hide_index=True)

        fake_st.caption.assert_called_once()
        fake_st.markdown.assert_called_once()
        html = fake_st.markdown.call_args.args[0]
        self.assertIn("<table", html)
        self.assertIn("value", html)


if __name__ == "__main__":
    unittest.main()
