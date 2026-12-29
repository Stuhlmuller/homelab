"""Verify the private Matrix channel without a live device."""
import json
import unittest

from assistant.install_sections import configure_matrix, configure_telegram


class MatrixChecks(unittest.TestCase):
    def test_paired_dms_only(self):
        config = {
            "channels": {"discord": {"enabled": True}},
            "plugins": {"allow": ["discord"]},
            "commands": {"ownerAllowFrom": ["discord:123"]},
        }
        configure_telegram(config, "telegram-token")
        before = json.dumps(config)
        for token in ("", "  ", "REPLACE_ME"):
            configure_matrix(config, token)
            self.assertEqual(before, json.dumps(config))
        for _ in range(2):
            configure_matrix(config, "device-token")
        self.assertNotIn("device-token", json.dumps(config))
        self.assertEqual(config["plugins"]["allow"], ["discord", "telegram", "matrix"])
        self.assertEqual(config["commands"]["ownerAllowFrom"], ["discord:123"])
        self.assertEqual(config["session"]["dmScope"], "per-channel-peer")
        channel = config["channels"]["matrix"]
        self.assertEqual(channel["accessToken"]["id"], "OPENCLAW_MATRIX_TOKEN")
        self.assertTrue(channel["encryption"])
        self.assertEqual(channel["dm"], {"policy": "pairing"})
        self.assertEqual(channel["groupPolicy"], "disabled")
        self.assertFalse(channel["joinIntro"])
        self.assertFalse(channel["configWrites"])
        configure_matrix(config, "REPLACE_ME")
        self.assertEqual(config["channels"]["matrix"], {"enabled": False})
        self.assertFalse(config["plugins"]["entries"]["matrix"]["enabled"])
        self.assertTrue(config["channels"]["discord"]["enabled"])
        self.assertTrue(config["channels"]["telegram"]["enabled"])
