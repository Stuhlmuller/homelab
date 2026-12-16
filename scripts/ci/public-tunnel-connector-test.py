#!/usr/bin/env python3
"""Verify that the shared connector keeps the retained ingress rules."""
import json
from pathlib import Path
import subprocess
import unittest

APP = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/public-tunnel"
RETAINED = {
    "bazel-cache.stinkyboi.com",
    "fleet.stinkyboi.com",
    "mastodon.stinkyboi.com",
    "n8n-webhook.stinkyboi.com",
    "openwiki.stinkyboi.com",
    "policy-bot-hook.stinkyboi.com",
}


def ingress():
    return json.loads(subprocess.check_output([
        "yq", "-o=json", ".data.\"config.yaml\" | from_yaml | .ingress",
        str(APP / "configmap.yaml"),
    ], text=True))


class ConnectorTest(unittest.TestCase):
    def test_tunnel_config_contains_only_retained_hosts(self):
        routes = ingress()
        self.assertEqual(routes[-1], {"service": "http_status:404"})
        self.assertEqual({route["hostname"] for route in routes[:-1]}, RETAINED)

    def test_public_cache_path_uses_the_shared_origin(self):
        host = "bazel-cache.stinkyboi.com"
        self.assertEqual([route for route in ingress() if route.get("hostname") == host], [{
            "hostname": host,
            "path": "^/(ac|cas)/[a-f0-9]{64}$",
            "service": "http://bazel-cache.public-tunnel.svc.cluster.local:8080",
        }, {"hostname": host, "service": "http_status:404"}])

    def test_shared_connector_has_two_replicas(self):
        replicas = subprocess.check_output([
            "yq", ".spec.replicas", str(APP / "deployment.yaml"),
        ], text=True).strip()
        self.assertEqual(replicas, "2")

    def test_cloudflared_uses_authenticated_harbor_proxy_without_unavailable_rollout(self):
        deployment = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(APP / "deployment.yaml"),
        ], text=True))
        pod_spec = deployment["spec"]["template"]["spec"]
        image = pod_spec["containers"][0]["image"]
        self.assertRegex(
            image,
            r"^harbor\.stinkyboi\.com/proxy-dockerhub/cloudflare/cloudflared:"
            r"\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(pod_spec["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])
        self.assertEqual(deployment["spec"]["strategy"], {
            "type": "RollingUpdate",
            "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1},
        })


if __name__ == "__main__":
    unittest.main()
