import unittest
from unittest.mock import patch

from spg import state


class _FakeSessionState(dict):
    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value


class SessionStateTests(unittest.TestCase):
    def test_set_user_clears_transient_keys_and_routes_by_role(self):
        fake_session = _FakeSessionState({
            "active_conversation": 9,
            "active_conv_name": "Viejo chat",
            "current_session_logs": [{"exercise_id": 1}],
            "onboarding_step": 2,
        })

        with patch.object(state.st, "session_state", fake_session):
            state.set_user({"id": 1, "role": "coach", "full_name": "Coach"})

        self.assertTrue(fake_session["authenticated"])
        self.assertEqual(fake_session["current_page"], "panel")
        self.assertNotIn("active_conversation", fake_session)
        self.assertNotIn("current_session_logs", fake_session)
        self.assertNotIn("onboarding_step", fake_session)

    def test_logout_clears_transient_keys_and_resets_auth_mode(self):
        fake_session = _FakeSessionState({
            "authenticated": True,
            "user": {"id": 2},
            "role": "client",
            "auth_mode": "register",
            "monitor_client_id": 7,
            "parq_data": {"q1": "Sí"},
        })

        with patch.object(state.st, "session_state", fake_session):
            with patch.object(state.st, "rerun", return_value=None):
                state.logout()

        self.assertFalse(fake_session["authenticated"])
        self.assertIsNone(fake_session["user"])
        self.assertIsNone(fake_session["role"])
        self.assertEqual(fake_session["auth_mode"], "login")
        self.assertEqual(fake_session["current_page"], "login")
        self.assertNotIn("monitor_client_id", fake_session)
        self.assertNotIn("parq_data", fake_session)


if __name__ == "__main__":
    unittest.main()
