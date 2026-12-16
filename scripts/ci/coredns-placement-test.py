#!/usr/bin/env python3
"""Check rendered DNS availability constraints; live traffic remains a rollout gate."""

import json
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]


class CoreDNSPlacement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rendered = subprocess.check_output([
            "kubectl", "kustomize", str(ROOT / "clusters/homelab/platform/dns")], text=True)
        cls.resources = json.loads(subprocess.run(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered,
            text=True, capture_output=True, check=True).stdout)
        cls.deployment = next(obj for obj in cls.resources if obj["kind"] == "Deployment")
        cls.service = next(obj for obj in cls.resources if obj["kind"] == "Service")

    def test_replacement_preserves_two_available_replicas_with_one_surge(self):
        spec = self.deployment["spec"]
        self.assertEqual(spec["replicas"], 2)
        self.assertEqual(spec["strategy"], {
            "type": "RollingUpdate", "rollingUpdate": {"maxSurge": 1, "maxUnavailable": 0}})
        self.assertGreaterEqual(spec["minReadySeconds"], 30)
        self.assertGreater(spec["progressDeadlineSeconds"], spec["minReadySeconds"])

    def test_old_and_new_replicas_cannot_share_a_host(self):
        spec = self.deployment["spec"]["template"]["spec"]
        self.assertEqual(spec["affinity"]["podAntiAffinity"], {
            "requiredDuringSchedulingIgnoredDuringExecution": [{
                "labelSelector": {"matchLabels": self.service["spec"]["selector"]},
                "topologyKey": "kubernetes.io/hostname",
            }],
        })
        self.assertEqual(self.deployment["metadata"]["namespace"], self.service["metadata"]["namespace"])

    def test_larger_node_pool_is_preferred_without_excluding_recovery_hosts(self):
        pod = self.deployment["spec"]["template"]["spec"]
        self.assertEqual(pod["nodeSelector"], {"kubernetes.io/os": "linux"})
        self.assertEqual(pod["affinity"]["nodeAffinity"], {
            "preferredDuringSchedulingIgnoredDuringExecution": [{
                "weight": 100,
                "preference": {"matchExpressions": [{
                    "key": "homelab.stuhlmuller.dev/batch-memory", "operator": "In", "values": ["6gi-plus"],
                }]},
            }],
        })
        self.assertNotIn("nodeName", pod)

    def test_dns_keeps_catalogued_bootstrap_provenance_and_resource_ownership(self):
        pod = self.deployment["spec"]["template"]["spec"]
        image = next(container["image"] for container in pod["containers"] if container["name"] == "coredns")
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertTrue(image.startswith("harbor.stinkyboi.com/mirror/"))
        source = image.removeprefix("harbor.stinkyboi.com/mirror/")
        self.assertIn(source, {entry["source"] for entry in catalog["images"]})
        self.assertRegex(source, r"^registry\.k8s\.io/coredns/coredns:[^@]+@sha256:[0-9a-f]{64}$")
        self.assertNotIn("imagePullSecrets", pod)
        self.assertEqual({(obj["kind"], obj["metadata"]["name"]) for obj in self.resources}, {
            ("ServiceAccount", "coredns"), ("ClusterRole", "system:coredns"),
            ("ClusterRoleBinding", "system:coredns"), ("ConfigMap", "coredns"),
            ("Deployment", "coredns"), ("Service", "kube-dns"),
        })
        for resource in self.resources:
            self.assertEqual(resource["metadata"]["annotations"]["argocd.argoproj.io/sync-options"],
                             "Prune=false,Delete=false")


if __name__ == "__main__":
    unittest.main()
