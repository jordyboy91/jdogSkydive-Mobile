import unittest

from windows import agent_bridge


class AgentBridgeTests(unittest.TestCase):
    def test_app_allowlist_has_only_fixed_targets(self):
        self.assertEqual(agent_bridge.ALLOWED_APPS["calculator"], "calc.exe")
        self.assertNotIn("powershell", agent_bridge.ALLOWED_APPS)
        self.assertNotIn("cmd", agent_bridge.ALLOWED_APPS)

    def test_hotkey_allowlist_rejects_unlisted_combinations(self):
        self.assertIn(("win", "d"), agent_bridge.ALLOWED_HOTKEYS)
        self.assertNotIn(("alt", "f4"), agent_bridge.ALLOWED_HOTKEYS)
        self.assertNotIn(("ctrl", "alt", "delete"), agent_bridge.ALLOWED_HOTKEYS)

    def test_voice_intent_unknown_phrase_is_rejected(self):
        with self.assertRaises(ValueError):
            agent_bridge.run_voice_intent("delete all my files")

    def test_voice_intent_open_maps_to_allowlisted_app(self):
        original = agent_bridge.open_allowed_app
        try:
            agent_bridge.open_allowed_app = lambda name: "launch:" + name
            self.assertEqual(agent_bridge.run_voice_intent("open calculator"), "launch:calculator")
        finally:
            agent_bridge.open_allowed_app = original

    def test_control_is_disabled_by_default(self):
        original = agent_bridge.CONTROL_ENABLED
        try:
            agent_bridge.CONTROL_ENABLED = False
            with self.assertRaises(PermissionError):
                agent_bridge._require_control()
        finally:
            agent_bridge.CONTROL_ENABLED = original


if __name__ == "__main__":
    unittest.main()
