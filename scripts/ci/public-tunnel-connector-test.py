#!/usr/bin/env python3
"""Verify that the shared connector keeps the retained ingress rules."""
import json
from pathlib import Path
import subprocess
import unittest

APP = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/public-tunnel"
IMAGE = "harbor.stinkyboi.com/proxy-dockerhub/cloudflare/cloudflared"
SEED = IMAGE + ":latest@sha256:" + "a" * 64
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

    @staticmethod
    def manifests(raw):
        items = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        return {(item["kind"], item["metadata"].get("namespace"), item["metadata"]["name"]): item
                for item in items if item}

    def test_helm_keeps_companion_manifests_when_cloudflared_is_unseeded(self):
        companion = subprocess.check_output(["kubectl", "kustomize", str(APP)])
        empty = subprocess.check_output(["helm", "template", "public-tunnel", str(APP),
                                         "--namespace", "public-tunnel"])
        self.assertEqual(self.manifests(empty), self.manifests(companion))
        self.assertNotIn(("Deployment", "public-tunnel", "cloudflared"), self.manifests(empty))

    def test_cloudflared_uses_authenticated_harbor_proxy_without_unavailable_rollout(self):
        rendered = subprocess.check_output(["helm", "template", "public-tunnel", str(APP),
                                            "--namespace", "public-tunnel",
                                            "--set-string", f"image.ref={SEED}"])
        resources = self.manifests(rendered)
        deployment = resources.pop(("Deployment", "public-tunnel", "cloudflared"))
        companion = subprocess.check_output(["kubectl", "kustomize", str(APP)])
        self.assertEqual(resources, self.manifests(companion))
        pod_spec = deployment["spec"]["template"]["spec"]
        self.assertEqual(deployment["metadata"]["annotations"]["argocd.argoproj.io/sync-options"],
                         "Prune=false")
        self.assertEqual(deployment["spec"]["replicas"], 2)
        self.assertEqual(pod_spec["containers"][0]["image"], SEED)
        self.assertEqual(pod_spec["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])
        self.assertEqual(deployment["spec"]["strategy"], {
            "type": "RollingUpdate",
            "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1},
        })

    def test_helm_refuses_unapproved_cloudflared_images(self):
        for image in (IMAGE + ":latest", IMAGE + ":unstable@sha256:" + "a" * 64,
                      "docker.io/cloudflare/cloudflared@sha256:" + "a" * 64, IMAGE + "@sha256:abc"):
            with self.subTest(image=image):
                result = subprocess.run(["helm", "template", "public-tunnel", str(APP),
                                         "--namespace", "public-tunnel",
                                         "--set-string", f"image.ref={image}"],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("image.ref must be an immutable Cloudflared image", result.stderr)


if __name__ == "__main__":
    unittest.main()
