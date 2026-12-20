#!/usr/bin/env python3
"""Check Envoy Gateway CRD ownership, image pins and controller policy."""

import json
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "clusters/homelab/platform/envoy-gateway"
IMAGES = {
    "envoyGateway": ("gateway", "9d67017c442a70e6ae9f1a358e6c80eb653c67c2e40823d9a991e0daf37ba926"),
    "envoyProxy": ("envoy", "7369b033550a14997e5d698677b7b51f0210a80754f5d084c5caa1a78268267b"),
    "ratelimit": ("ratelimit", "5fdd8e3ae335ab6d64316f8d2fd9a886830075cbbb40a1d8065c869275909162"),
}


class EnvoyGatewayPrerequisiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [SOURCE / name for name in ("crds-values.yaml", "values.yaml", "gatewayclass.yaml")]
        result = subprocess.run(
            ["yq", "ea", "-o=json", "-I=0", '[{"index": fileIndex, "document": .}]',
             *map(str, paths)],
            capture_output=True, text=True, check=True, timeout=15,
        )
        indexed = json.loads(result.stdout)
        if [item["index"] for item in indexed] != list(range(len(paths))):
            raise ValueError("Expected exactly one document per Envoy Gateway fixture")
        cls.crds, cls.values, cls.gateway_class = (item["document"] for item in indexed)

    def test_single_crd_owner_and_private_class(self):
        crds, controller, gateway_class = self.crds, self.values, self.gateway_class
        self.assertEqual(crds, {"crds": {"gatewayAPI": {
            "enabled": True, "channel": "experimental"},
            "envoyGateway": {"enabled": True}}})
        self.assertEqual(controller["crds"], {"enabled": False})
        self.assertEqual(controller["service"], {"type": "ClusterIP"})
        self.assertEqual(controller["deployment"]["annotations"], {
            "argocd.argoproj.io/sync-wave": "1"})
        self.assertEqual(gateway_class["kind"], "GatewayClass")
        self.assertEqual(gateway_class["metadata"]["name"], "envoy-gateway")
        self.assertEqual(gateway_class["metadata"]["annotations"], {
            "argocd.argoproj.io/sync-wave": "2"})
        self.assertEqual(gateway_class["spec"], {
            "controllerName": "gateway.envoyproxy.io/gatewayclass-controller"})
        self.assertNotIn("listeners", gateway_class["spec"])

    def test_rendered_controller_policies_allow_only_declared_peers(self):
        rendered = subprocess.check_output(
            ["kubectl", "kustomize", str(SOURCE)], text=True, timeout=15)
        policies = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "-I=0", '[select(.kind == "CiliumNetworkPolicy")]', "-"],
            input=rendered, text=True, timeout=15,
        ))
        controller, certgen = (
            next(policy for policy in policies if policy["metadata"]["name"] == name)
            for name in ("envoy-gateway-controller", "envoy-gateway-certgen")
        )
        default_deny = {"ingress": True, "egress": True}

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        api = [{"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)}]
        for policy in (controller, certgen):
            self.assertEqual(policy["apiVersion"], "cilium.io/v2")
            self.assertEqual(policy["metadata"]["namespace"], "envoy-gateway-system")
            self.assertEqual(policy["metadata"]["annotations"], {
                "argocd.argoproj.io/sync-wave": "-1"})
        self.assertEqual(controller["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "gateway-helm",
                "app.kubernetes.io/instance": "envoy-gateway",
                "control-plane": "envoy-gateway",
                "io.cilium.k8s.policy.serviceaccount": "envoy-gateway",
            }},
            "enableDefaultDeny": default_deny,
            "ingress": [
                {"fromEntities": ["host"], "toPorts": tcp(8081)},
                {"fromEntities": ["kube-apiserver", "host"], "toPorts": tcp(9443)},
                {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                 "toPorts": tcp(9443)},
                {"fromEndpoints": [
                    {"matchLabels": {
                        "gateway.envoyproxy.io/owning-gateway-name": gateway,
                        "gateway.envoyproxy.io/owning-gateway-namespace": namespace,
                        "io.cilium.k8s.policy.serviceaccount": account,
                    }}
                    for namespace, gateway, account in (
                        ("media", "seerr", "envoy-media-seerr-c67500b0"),
                        ("openclaw-system", "oce-private-gateway",
                         "envoy-openclaw-system-oce-private-gateway-654a256b"),
                    )
                ], "toPorts": tcp(18000)},
            ],
            "egress": api,
        })
        self.assertEqual(certgen["spec"], {
            "endpointSelector": {"matchLabels": {
                "app": "certgen",
                "io.cilium.k8s.policy.serviceaccount": "envoy-gateway-gateway-helm-certgen",
            }},
            "enableDefaultDeny": default_deny,
            "ingress": [{"fromEntities": ["none"]}],
            "egress": api,
        })

    def test_every_chart_image_is_bound_to_catalog_digest(self):
        values = self.values
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        sources = {entry["source"] for entry in catalog["images"]}
        self.assertEqual(set(values["global"]["images"]), set(IMAGES))
        for key, (repository, digest) in IMAGES.items():
            image = values["global"]["images"][key]
            self.assertEqual(image, {"image": "harbor.stinkyboi.com/mirror/"
                              f"docker.io/envoyproxy/{repository}:{digest}@sha256:{digest}",
                              "pullPolicy": "IfNotPresent"})
            self.assertTrue(any(source.startswith(f"docker.io/envoyproxy/{repository}:")
                                and source.endswith(f"@sha256:{digest}") for source in sources))


if __name__ == "__main__":
    unittest.main()
