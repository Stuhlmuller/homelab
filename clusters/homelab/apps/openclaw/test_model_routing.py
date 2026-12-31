"""Check bootstrap convergence without any real credentials or delivery."""
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from assistant.install_sections import install

BUNDLE = Path(__file__).parent / "assistant"
CHAT = "openai/gpt-6-astra"
FREE = "openrouter/free"
OWNER = "123456789012345678"


class RoutingChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        self.path = self.state / "openclaw.json"

    def bootstrap(self, config, matrix="test-token"):
        self.path.write_text(json.dumps(config))
        with patch.dict(os.environ, OPENCLAW_MATRIX_TOKEN=matrix):
            install(BUNDLE, self.state, self.path)
        return json.loads(self.path.read_text())

    def test_private_routes_and_background_policy(self):
        config = self.bootstrap({
            "channels": {"discord": {"enabled": True}},
            "commands": {"ownerAllowFrom": ["discord:user:" + OWNER]},
            "auth": {"profiles": {"openai:test": {"mode": "oauth", "provider": "openai"}}},
            "plugins": {"allow": ["openrouter"], "entries": {"openai": {"enabled": False}}},
            "agents": {"defaults": {"thinkingDefault": "medium"}, "entries": {"main": {"model": CHAT, "heartbeat": {"model": CHAT}}}},
        })
        self.assertEqual(config, self.bootstrap(config))
        self.assertEqual(config["agents"]["defaults"]["thinkingDefault"], "off")
        self.assertEqual(config["channels"]["modelByChannel"], {
            "discord": {OWNER: CHAT}, "matrix": {"*": CHAT},
        })
        self.assertEqual(config["channels"]["matrix"]["groupPolicy"], "disabled")
        self.assertIn("openai:test", config["auth"]["profiles"])
        self.assertIn("openai", config["plugins"]["allow"])
        self.assertTrue(config["plugins"]["entries"]["openai"]["enabled"])
        self.assertFalse(config["plugins"]["entries"]["codex"]["enabled"])
        providers = config["models"]["providers"]
        self.assertEqual(providers["openai"]["api"], "openai-chatgpt-responses")
        self.assertEqual(providers["openrouter"]["baseUrl"], "http://litellm.ai.svc.cluster.local:4000/v1")
        for agent in (config["agents"]["defaults"], config["agents"]["entries"]["main"]):
            self.assertEqual(agent["model"], {"primary": FREE, "fallbacks": []})
            self.assertEqual(agent["modelPolicy"]["allow"], [FREE, CHAT])
            self.assertEqual(agent["models"][CHAT]["agentRuntime"]["id"], "openclaw")
            self.assertEqual(agent["heartbeat"]["model"], FREE)
            self.assertTrue(agent["heartbeat"]["isolatedSession"])

    def test_no_subscription_for_ambiguous_or_disabled_destinations(self):
        config = self.bootstrap({"channels": {"discord": {"enabled": True, "allowFrom": [OWNER]}}})
        config["channels"]["discord"]["allowFrom"].append("987654321098765432")
        updated = self.bootstrap(config, matrix="")
        self.assertEqual(updated["channels"]["modelByChannel"], {})
