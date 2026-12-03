#!/usr/bin/env python3
"""Verify that staging the shared connector keeps the retained ingress rules."""
import json
from pathlib import Path
import subprocess
import unittest

APPS = Path(__file__).resolve().parents[2] / "clusters/homelab/apps"
RETAINED = {
    "fleet.stinkyboi.com",
    "mastodon.stinkyboi.com",
    "n8n-webhook.stinkyboi.com",
    "policy-bot-hook.stinkyboi.com",
    "stinkyboi.com",
}


def ingress(app):
    return json.loads(subprocess.check_output([
        "yq", "-o=json", ".data.\"config.yaml\" | from_yaml | .ingress",
        str(APPS / app / "configmap.yaml"),
    ], text=True))


class ConnectorTest(unittest.TestCase):
    def test_retained_routes_match_existing_connector(self):
        old_routes = ingress("octelium-public")
        new_routes = ingress("public-tunnel")
        expected = [route for route in old_routes if route.get("hostname") in RETAINED]
        self.assertEqual(new_routes, expected + [{"service": "http_status:404"}])
        self.assertEqual({route["hostname"] for route in new_routes[:-1]}, RETAINED)

    def test_staged_connector_cannot_receive_traffic(self):
        replicas = subprocess.check_output([
            "yq", ".spec.replicas", str(APPS / "public-tunnel/deployment.yaml"),
        ], text=True).strip()
        self.assertEqual(replicas, "0")


if __name__ == "__main__":
    unittest.main()
