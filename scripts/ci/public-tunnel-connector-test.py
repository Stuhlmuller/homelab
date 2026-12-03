#!/usr/bin/env python3
"""Verify that the shared connector keeps the retained ingress rules."""
import json
from pathlib import Path
import runpy
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "clusters/homelab/apps"
RETAINED = {
    "bazel-cache.stinkyboi.com",
    "fleet.stinkyboi.com",
    "mastodon.stinkyboi.com",
    "n8n-webhook.stinkyboi.com",
    "openwiki.stinkyboi.com",
    "policy-bot-hook.stinkyboi.com",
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

    def test_both_connectors_pass_native_cutover_route_check(self):
        check = runpy.run_path(str(ROOT / "scripts/tailscale-private-dns-check.py"))
        check["verify_shared_connector_routes"](ingress("octelium-public"), ingress("public-tunnel"))

    def test_both_connectors_share_one_cache_origin(self):
        host = "bazel-cache.stinkyboi.com"
        for connector in ("octelium-public", "public-tunnel"):
            with self.subTest(connector=connector):
                self.assertEqual([route for route in ingress(connector)
                                  if route.get("hostname") == host], [{
                    "hostname": host,
                    "path": "^/(ac|cas)/[a-f0-9]{64}$",
                    "service": "http://bazel-cache.public-tunnel.svc.cluster.local:8080",
                }, {"hostname": host, "service": "http_status:404"}])

    def test_shared_connector_has_two_replicas(self):
        replicas = subprocess.check_output([
            "yq", ".spec.replicas", str(APPS / "public-tunnel/deployment.yaml"),
        ], text=True).strip()
        self.assertEqual(replicas, "2")


if __name__ == "__main__":
    unittest.main()
