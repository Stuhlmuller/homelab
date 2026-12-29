"""Check the managed channel configuration without connecting to a bot."""
import json
import unittest

from assistant.install_sections import configure_telegram


class TelegramChecks(unittest.TestCase):
    def setUp(self):
        self.config = {
            "channels": {"discord": {"enabled": True, "allowFrom": ["user:123"]}},
            "plugins": {"allow": ["discord"], "entries": {"discord": {"enabled": True}}},
            "commands": {"ownerAllowFrom": ["discord:123"]},
        }

    def test_placeholder_keeps_discord_only(self):
        original = json.dumps(self.config)
        for token in ("", "REPLACE_ME", "  "):
            configure_telegram(self.config, token)
            self.assertEqual(json.dumps(self.config), original)

    def test_private_and_idempotent(self):
        for _ in range(2):
            configure_telegram(self.config, "test-secret")
        self.assertNotIn("test-secret", json.dumps(self.config))
        self.assertEqual(self.config["plugins"]["allow"], ["discord", "telegram"])
        self.assertEqual(self.config["channels"]["discord"]["allowFrom"], ["user:123"])
        self.assertEqual(self.config["commands"]["ownerAllowFrom"], ["discord:123"])
        channel = self.config["channels"]["telegram"]
        self.assertEqual(channel["dmPolicy"], "pairing")
        self.assertEqual(channel["groupPolicy"], "disabled")
        self.assertEqual(channel["botToken"]["id"], "OPENCLAW_TELEGRAM_TOKEN")
        self.assertFalse(channel["configWrites"])
        self.assertEqual(self.config["session"]["dmScope"], "per-channel-peer")

    def test_remove_stale_reference(self):
        configure_telegram(self.config, "test-secret")
        configure_telegram(self.config, "REPLACE_ME")
        self.assertEqual(self.config["channels"]["telegram"], {"enabled": False})
        self.assertFalse(self.config["plugins"]["entries"]["telegram"]["enabled"])
        self.assertTrue(self.config["plugins"]["entries"]["discord"]["enabled"])
