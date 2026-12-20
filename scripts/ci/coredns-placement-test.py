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

    def test_dns_clients_are_scoped_to_a_namespace_and_workload_identity(self):
        policy, = [x for x in self.resources if x["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(policy["metadata"]["namespace"], "kube-system")
        self.assertEqual(policy["apiVersion"], "cilium.io/v2")
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        dns_ports = [{"ports": [{"port": "53", "protocol": proto} for proto in ("UDP", "TCP")]}]
        clients, scrape, probes = policy["spec"]["ingress"]
        self.assertEqual(set(clients), {"fromEndpoints", "toPorts"})
        self.assertEqual(clients["toPorts"], dns_ports)
        allowed = set()
        for peer in clients["fromEndpoints"]:
            labels = peer["matchLabels"]
            owner = labels[namespace]
            if "matchExpressions" in peer:
                expression, = peer["matchExpressions"]
                names = expression["values"]
                self.assertEqual(peer, {
                    "matchLabels": {namespace: owner},
                    "matchExpressions": [{"key": account, "operator": "In", "values": names}],
                })
            else:
                names = [labels[account]]
                self.assertEqual(peer, {"matchLabels": {namespace: owner, account: names[0]}})
            self.assertTrue(names)
            for name in names:
                self.assertNotIn(name, ("", "default", "*"))
                self.assertNotIn((owner, name), allowed)
                allowed.add((owner, name))
        expected = {
            (line.split()[0], name)
            for line in """\
affine affine
agentbox-pilot-a agentbox-developer agentbox-runtime
agentbox-pilot-b agentbox-developer agentbox-runtime
ai agentbox-inference litellm openclaw
argocd argocd-application-controller argocd-applicationset-controller argocd-dex-server
argocd argocd-image-updater argocd-notifications-controller argocd-repo-server argocd-server
automation adguard bulldozer kagent-pr-publisher n8n policy-bot renovate
cert-manager cert-manager
envoy-gateway-system envoy-media-seerr-c67500b0
external-secrets external-secrets
fleet fleet fleet-backup fleet-bootstrap
harbor harbor-bootstrap harbor-core harbor-core-bootstrap harbor-exporter harbor-jobservice
harbor harbor-nginx harbor-postgres-backup harbor-registry harbor-scan-backfill harbor-trivy
harbor harbor-vulnerability-exporter
home-assistant home-assistant
immich immich immich-backup
istio-system istio-cni istio-ingressgateway istiod ztunnel
kagent kagent-alert-adapter kagent-controller kagent-homelab-assistant
kagent kagent-postgres-backup kagent-pr-conflict-resolver kagent-ui
kube-system coredns
langfuse langfuse langfuse-worker
mastodon mastodon-migrate mastodon-owner-bootstrap mastodon-sidekiq mastodon-streaming mastodon-web
media bazarr cleanuparr deluge dispatcharr maintainerr media-postgres-backup prowlarr radarr seerr sonarr
monitoring grafana homepage prometheus-kube-prometheus-alertmanager
monitoring prometheus-kube-prometheus-prometheus uptime-kuma
nofx nofx nofx-frontend
public-tunnel cloudflared
sure sure sure-backup
tailscale kube-apiserver-auth-proxy operator proxies
traefik traefik
""".splitlines() for name in line.split()[1:]
        }
        self.assertEqual(allowed, expected)

        def tcp(*ports):
            return [{"ports": [{"port": str(port), "protocol": "TCP"} for port in ports]}]

        self.assertEqual(scrape, {
            "fromEndpoints": [{"matchLabels": {
                namespace: "monitoring", "app.kubernetes.io/name": "prometheus",
                account: "prometheus-kube-prometheus-prometheus",
            }}],
            "toPorts": tcp(9153),
        })
        self.assertEqual(probes, {"fromEntities": ["host"], "toPorts": tcp(8080, 8181)})
        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                namespace: "kube-system", "k8s:k8s-app": "kube-dns", account: "coredns",
            }},
            "ingress": [clients, scrape, probes],
            "egress": [
                {"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)},
                {"toCIDR": ["1.1.1.1/32", "1.0.0.1/32"], "toPorts": dns_ports},
            ],
        })
        config, = [x for x in self.resources if x["kind"] == "ConfigMap"]
        forwards = [line.split() for line in config["data"]["Corefile"].splitlines()
                    if line.strip().startswith("forward ")]
        self.assertEqual(forwards, [["forward", ".", "1.1.1.1", "1.0.0.1", "{"]])
        self.assertEqual(self.deployment["spec"]["template"]["spec"]["serviceAccountName"], "coredns")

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
            ("Deployment", "coredns"), ("Service", "kube-dns"), ("CiliumNetworkPolicy", "coredns"),
        })
        for resource in self.resources:
            self.assertEqual(resource["metadata"]["annotations"]["argocd.argoproj.io/sync-options"],
                             "Prune=false,Delete=false")


if __name__ == "__main__":
    unittest.main()
