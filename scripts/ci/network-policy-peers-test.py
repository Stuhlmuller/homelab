#!/usr/bin/env python3
"""Keep source NetworkPolicy peers aligned with the declared routes."""

import copy
import hashlib
import importlib.util
import ipaddress
import json
import shutil
import subprocess
import tempfile
import unittest
from functools import cache
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "clusters/homelab/apps"

INVENTORY_SPEC = importlib.util.spec_from_file_location(
    "inventory", ROOT / "scripts/network-policy-inventory.py"
)
inventory = importlib.util.module_from_spec(INVENTORY_SPEC)
INVENTORY_SPEC.loader.exec_module(inventory)


def documents(path):
    return json.loads(subprocess.check_output([
        "yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])",
        str(path),
    ], text=True))


def nested_yaml(source):
    return json.loads(subprocess.run(
        ["yq", "-o=json", "."], input=source, text=True,
        capture_output=True, check=True,
    ).stdout)


@cache
def kagent_resources():
    """Render the read-only Kagent fixture once for the peer tests."""
    rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "kagent")])
    resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
    policies = {(item["kind"], item["metadata"]["name"]): item["spec"]
                for item in resources if item["metadata"].get("namespace") == "kagent"
                and item["kind"] in ("AuthorizationPolicy", "NetworkPolicy", "PeerAuthentication")}
    return resources, policies


def policy(app, name):
    return next(item["spec"] for item in documents(APPS / app / "networkpolicy.yaml")
                if item["metadata"]["name"] == name)


def peer(namespace, labels=None, expression=None):
    result = {"namespaceSelector": {"matchLabels": {
        "kubernetes.io/metadata.name": namespace}}}
    if labels:
        result["podSelector"] = {"matchLabels": labels}
    if expression:
        result["podSelector"] = {"matchExpressions": [expression]}
    return result


def sure_postgres_network_errors(resources):
    """Require Sure PostgreSQL and its scheduled backup to use scoped HBONE."""
    namespace = "sure"
    db_labels = {"app.kubernetes.io/name": "sure-postgres"}
    backup_labels = {"app.kubernetes.io/name": "sure-backup"}
    db_cilium_labels = {**db_labels, "io.cilium.k8s.policy.serviceaccount": "sure-postgres"}
    backup_cilium_labels = {**backup_labels, "io.cilium.k8s.policy.serviceaccount": "sure-backup"}
    db_endpoint = {**db_cilium_labels, "k8s:io.kubernetes.pod.namespace": namespace}
    backup_endpoint = {**backup_cilium_labels, "k8s:io.kubernetes.pod.namespace": namespace}
    app_endpoint = {"app.kubernetes.io/name": "sure",
                    "io.cilium.k8s.policy.serviceaccount": "sure",
                    "k8s:io.kubernetes.pod.namespace": namespace}
    dns_endpoint = {"k8s:io.kubernetes.pod.namespace": "kube-system",
                    "k8s:k8s-app": "kube-dns", "io.cilium.k8s.policy.serviceaccount": "coredns"}

    networks = [item for item in resources if item.get("kind") == "NetworkPolicy"
                and item.get("metadata", {}).get("namespace") == namespace]
    cilium = [item for item in resources if item.get("kind") == "CiliumNetworkPolicy"
              and item.get("metadata", {}).get("namespace") == namespace]
    errors = []
    for target, expected_names in ((db_labels, {"sure-postgres"}),
                                   (backup_labels, {"sure-backup"})):
        actual = {item["metadata"]["name"] for item in networks
                  if inventory.selector_matches(item["spec"].get("podSelector", {}), target)}
        if actual != expected_names:
            errors.append("Overlapping NetworkPolicy broadens Sure PostgreSQL or backup access")
    for target, expected_names in ((db_endpoint, {"sure-postgres-ambient"}),
                                   (backup_endpoint, {"sure-backup-egress"})):
        actual = {item["metadata"]["name"] for item in cilium
                  if inventory.selector_matches(item["spec"].get("endpointSelector", {}), target)}
        if actual != expected_names:
            errors.append("Overlapping Cilium policy broadens Sure PostgreSQL or backup access")

    contracts = {
        "NetworkPolicy": {
            name: {"podSelector": {"matchLabels": {"app.kubernetes.io/name": name}},
                   "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": []}
            for name in ("sure-postgres", "sure-backup")
        },
        "CiliumNetworkPolicy": {
            "sure-postgres-ambient": {"endpointSelector": {"matchLabels": db_endpoint},
                "ingress": [{"fromEndpoints": [{"matchLabels": app_endpoint},
                                                  {"matchLabels": backup_endpoint}],
                             "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]}]},
            "sure-backup-egress": {"endpointSelector": {"matchLabels": backup_endpoint},
                "egress": [
                    {"toEndpoints": [{"matchLabels": dns_endpoint}],
                     "toPorts": [{"ports": [{"port": "53", "protocol": "UDP"},
                                              {"port": "53", "protocol": "TCP"}]}]},
                    {"toEndpoints": [{"matchLabels": db_endpoint}],
                     "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
                ]},
        },
        "PeerAuthentication": {
            "sure-postgres-strict-mtls": {"selector": {"matchLabels": db_labels},
                                            "mtls": {"mode": "STRICT"}},
        },
        "AuthorizationPolicy": {
            "sure-postgres": {"selector": {"matchLabels": db_labels}, "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": [
                    "cluster.local/ns/sure/sa/sure", "cluster.local/ns/sure/sa/sure-backup"]}}],
                    "to": [{"operation": {"ports": ["5432"]}}]}]},
        },
    }
    for kind, expected in contracts.items():
        for name, spec in expected.items():
            matches = [item for item in resources if item.get("kind") == kind
                       and item.get("metadata", {}).get("namespace") == namespace
                       and item.get("metadata", {}).get("name") == name]
            if len(matches) != 1 or matches[0].get("spec") != spec:
                errors.append(f"Expected exact Sure {kind} {name}")
    return errors


def sure_web_redis_network_errors(resources):
    """Require the paused Rails app and Redis to have distinct exact policies."""
    namespace = "sure"
    component = "app.kubernetes.io/name"
    account = "io.cilium.k8s.policy.serviceaccount"
    namespace_label = "k8s:io.kubernetes.pod.namespace"
    web = {component: "sure", account: "sure", namespace_label: namespace}
    redis = {component: "sure-redis", account: "sure-redis", namespace_label: namespace}
    dns = {namespace_label: "kube-system", "k8s:k8s-app": "kube-dns",
           account: "coredns"}
    postgres = {namespace_label: namespace, component: "sure-postgres",
                account: "sure-postgres"}

    networks = [item for item in resources if item.get("kind") == "NetworkPolicy"
                and item.get("metadata", {}).get("namespace") == namespace]
    cilium = [item for item in resources if item.get("kind") == "CiliumNetworkPolicy"
              and item.get("metadata", {}).get("namespace") == namespace]
    errors = []
    for endpoint, name in ((web, "sure-web"), (redis, "sure-redis")):
        selected_networks = [item for item in networks if inventory.selector_matches(
            item["spec"].get("podSelector", {}), endpoint)]
        selected = [item for item in cilium if inventory.selector_matches(
            item["spec"].get("endpointSelector", {}), endpoint)]
        if len(selected_networks) != 1 or selected_networks[0]["metadata"]["name"] != "sure-runtime":
            errors.append(f"Expected only the deny baseline for Sure {name}")
        if len(selected) != 1 or selected[0]["metadata"]["name"] != name:
            errors.append(f"Expected one workload-scoped Cilium policy for Sure {name}")

    web_ingress = [
        {"fromEndpoints": [{"matchLabels": {
            namespace_label: "traefik", "app.kubernetes.io/name": "traefik", account: "traefik",
        }}], "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
        {"fromCIDR": ["169.254.7.127/32"],
         "toPorts": [{"ports": [{"port": "3000", "protocol": "TCP"}]}]},
    ]
    contracts = {
        "NetworkPolicy": {
            "sure-runtime": {
                "podSelector": {"matchExpressions": [
                    {"key": component, "operator": "In", "values": ["sure", "sure-redis"]}]},
                "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": [],
            },
        },
        "AuthorizationPolicy": {
            name: {
                "selector": {"matchLabels": {component: label}},
                "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": [principal]}}],
                           "to": [{"operation": {"ports": [port]}}]}],
            }
            for name, label, principal, port in (
                ("sure-ingress", "sure", "cluster.local/ns/traefik/sa/traefik", "3000"),
                ("sure-redis", "sure-redis", "cluster.local/ns/sure/sa/sure", "6379"),
            )
        },
        "CiliumNetworkPolicy": {
            "sure-web": {
                "endpointSelector": {"matchLabels": web},
                "enableDefaultDeny": {"ingress": True, "egress": True},
                "ingress": web_ingress,
                "egress": [
                    {"toEndpoints": [{"matchLabels": dns}], "toPorts": [{"ports": [
                        {"port": "53", "protocol": "UDP"},
                        {"port": "53", "protocol": "TCP"},
                    ]}]},
                    {"toEndpoints": [{"matchLabels": postgres}], "toPorts": [{"ports": [
                        {"port": "15008", "protocol": "TCP"},
                    ]}]},
                    {"toEndpoints": [{"matchLabels": {namespace_label: namespace,
                        component: "sure-redis", account: "sure-redis"}}],
                     "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
                ],
            },
            "sure-redis": {
                "endpointSelector": {"matchLabels": redis},
                "enableDefaultDeny": {"ingress": True, "egress": True},
                "ingress": [{"fromEndpoints": [{"matchLabels": web}],
                             "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]}],
            },
        },
        "PeerAuthentication": {
            "sure-web-strict-mtls": {"selector": {"matchLabels": {component: "sure"}},
                                      "mtls": {"mode": "STRICT"}},
            "sure-redis-strict-mtls": {"selector": {"matchLabels": {component: "sure-redis"}},
                                        "mtls": {"mode": "STRICT"}},
        },
    }
    for kind, expected in contracts.items():
        for name, spec in expected.items():
            matches = [item for item in resources if item.get("kind") == kind
                       and item.get("metadata", {}).get("namespace") == namespace
                       and item.get("metadata", {}).get("name") == name]
            if len(matches) != 1 or matches[0].get("spec") != spec:
                errors.append(f"Expected exact Sure {kind} {name}")
    return errors


def policy_bot_identity_errors(resources):
    """Require the Policy Bot identity and its exact ambient ingress grants."""
    errors = []
    accounts = [item for item in resources if item.get("kind") == "ServiceAccount"
                and item.get("metadata", {}).get("name") == "policy-bot"
                and item.get("metadata", {}).get("namespace") == "automation"]
    if len(accounts) != 1 or accounts[0].get("automountServiceAccountToken") is not False:
        errors.append("Policy Bot requires one tokenless policy-bot ServiceAccount")

    deployments = [item for item in resources if item.get("kind") == "Deployment"
                   and item.get("metadata", {}).get("name") == "policy-bot"]
    if (len(deployments) != 1
            or deployments[0].get("spec", {}).get("template", {}).get("spec", {}).get(
                "serviceAccountName") != "policy-bot"):
        errors.append("Policy Bot Deployment must use the dedicated policy-bot identity")

    expected_selector = {"matchLabels": {"app.kubernetes.io/name": "policy-bot"}}
    expected_auth = {
        "selector": expected_selector,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": [
                "cluster.local/ns/istio-system/sa/istio-ingressgateway",
                "cluster.local/ns/traefik/sa/traefik",
            ]}}],
            "to": [{"operation": {"ports": ["8080"]}}],
        }],
    }
    authorizations = [item for item in resources if item.get("kind") == "AuthorizationPolicy"
                      and item.get("metadata", {}).get("namespace") == "automation"]
    if (len(authorizations) != 1
            or authorizations[0].get("metadata", {}).get("name") != "policy-bot-allow-required-clients"
            or authorizations[0].get("spec") != expected_auth):
        errors.append("Policy Bot ALLOW must admit only the gateway and Traefik on TCP 8080")

    expected_peer_auth = {"selector": expected_selector, "mtls": {"mode": "STRICT"}}
    peer_auths = [item for item in resources if item.get("kind") == "PeerAuthentication"
                  and item.get("metadata", {}).get("namespace") == "automation"]
    if (len(peer_auths) != 1
            or peer_auths[0].get("metadata", {}).get("name") != "policy-bot-strict-mtls"
            or peer_auths[0].get("spec") != expected_peer_auth):
        errors.append("Policy Bot requires one workload-selected STRICT PeerAuthentication")
    return errors


class MediaMeshPeerTests(unittest.TestCase):
    account = "io.cilium.k8s.policy.serviceaccount"
    namespace = "k8s:io.kubernetes.pod.namespace"

    def rendered(self, path):
        raw = subprocess.check_output(["kubectl", "kustomize", str(path)])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        return {(d["kind"], d["metadata"]["name"]): d["spec"] for d in docs
                if d.get("kind") in ("AuthorizationPolicy", "CiliumNetworkPolicy",
                                     "NetworkPolicy", "PeerAuthentication")}

    @staticmethod
    def ports(port):
        return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

    def peers(self, direction, peers, port):
        return {direction: [{"matchLabels": {
            self.namespace: ns, "k8s:app.kubernetes.io/name": sa, self.account: sa,
        }} for ns, sa in peers], "toPorts": self.ports(port)}

    def mesh(self, app, port, sources, exceptions=None):
        docs = self.rendered(APPS / app)
        controller = documents(APPS / app / "values.yaml")[0]["controllers"][app]
        self.assertEqual(controller["serviceAccount"], {"identifier": app})
        self.assertEqual(controller["pod"]["labels"]["istio.io/dataplane-mode"], "ambient")
        labels = {"app.kubernetes.io/name": app, "app.kubernetes.io/controller": app}
        selector = {"matchLabels": labels}
        auth, = [v for (k, _), v in docs.items() if k == "PeerAuthentication"]
        self.assertEqual(auth, {"selector": selector, "mtls": {"mode": "STRICT"}, **(exceptions or {})})
        self.assertEqual(docs["AuthorizationPolicy", app + "-clients"], {
            "selector": selector, "action": "ALLOW",
            "rules": [{"from": [{"source": s} for s in sources],
                       "to": [{"operation": {"ports": [str(port)]}}]}],
        })
        backup = app + ("-backup" if app == "seerr" else "-config-backup")
        isolation = docs["NetworkPolicy", backup]
        self.assertEqual(isolation["podSelector"]["matchLabels"]["app.kubernetes.io/name"], backup)
        self.assertEqual(set(isolation), {"podSelector", "policyTypes"})
        self.assertEqual(isolation["policyTypes"], ["Ingress", "Egress"])
        return docs

    def test_arr_transport_and_metadata(self):
        callers = [("traefik", "traefik"), ("monitoring", "uptime-kuma"),
                   ("media", "prowlarr"), ("media", "seerr")]
        for app, port, names in [
            ("radarr", 7878, ["api.radarr.video", "api.themoviedb.org",
                              "image.tmdb.org", "radarr.servarr.com"]),
            ("sonarr", 8989, ["artworks.thetvdb.com", "services.sonarr.tv",
                              "skyhook.sonarr.tv", "thexem.info"]),
        ]:
            with self.subTest(app=app):
                docs = self.mesh(app, port, [{"principals": [
                    f"cluster.local/ns/{ns}/sa/{sa}" for ns, sa in callers]}])
                rule = docs["CiliumNetworkPolicy", app]
                self.assertEqual(rule["endpointSelector"], {"matchLabels": {
                    self.namespace: "media", self.account: app,
                    "k8s:app.kubernetes.io/controller": app, "k8s:app.kubernetes.io/name": app}})
                self.assertEqual(rule["enableDefaultDeny"], {"ingress": True, "egress": True})
                self.assertEqual(rule["ingress"], [self.peers("fromEndpoints", callers, 15008)])
                hosts = [{"matchName": name} for name in names]
                search = [{"matchPattern": "*." * n + "cluster.local"} for n in range(2, 8)]
                self.assertEqual(rule["egress"], [
                    {"toEndpoints": [{"matchLabels": {
                        self.namespace: "kube-system", "k8s:k8s-app": "kube-dns", self.account: "coredns"}}],
                     "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                  "rules": {"dns": search + hosts}}]},
                    self.peers("toEndpoints", [("media", "media-postgres"), ("media", "prowlarr")], 15008),
                    self.peers("toEndpoints", [("media", "deluge")], 8112),
                    {"toFQDNs": hosts, "toPorts": self.ports(443)},
                ])

    def test_seerr_proxy_and_mesh_are_distinct(self):
        docs = self.mesh("seerr", 5055, [
            {"principals": ["cluster.local/ns/traefik/sa/traefik"]}, {"notPrincipals": ["*"]}],
            {"portLevelMtls": {"5055": {"mode": "PERMISSIVE"}}})
        rule = docs["CiliumNetworkPolicy", "seerr-egress"]
        self.assertEqual(rule["endpointSelector"], {"matchLabels": {
            self.account: "seerr", "app.kubernetes.io/name": "seerr"}})
        self.assertEqual(docs["NetworkPolicy", "seerr"], {
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": "seerr"}},
            "policyTypes": ["Ingress", "Egress"]})
        proxy = {"gateway.envoyproxy.io/owning-gateway-name": "seerr",
                 "gateway.envoyproxy.io/owning-gateway-namespace": "media"}
        sa = "envoy-media-seerr-c67500b0"
        self.assertEqual(rule["ingress"], [
            self.peers("fromEndpoints", [("traefik", "traefik")], 15008),
            {"fromCIDR": ["169.254.7.127/32"], "toPorts": self.ports(5055)},
            {"fromEndpoints": [{"matchLabels": {
                self.namespace: "envoy-gateway-system", self.account: sa,
                **{"k8s:" + k: v for k, v in proxy.items()}}}], "toPorts": self.ports(5055)}])
        self.assertEqual(len(rule["egress"]), 5)
        self.assertEqual(rule["egress"][-1], self.peers(
            "toEndpoints", [("media", "radarr"), ("media", "sonarr")], 15008))
        policies = self.rendered(APPS.parent / "platform/envoy-gateway")
        self.assertEqual(policies["NetworkPolicy", "seerr-tailnet"], {
            "podSelector": {"matchLabels": proxy}, "policyTypes": ["Ingress", "Egress"]})
        plane = policies["CiliumNetworkPolicy", "seerr-tailnet"]
        self.assertEqual(plane["endpointSelector"], {"matchLabels": {**proxy, self.account: sa}})
        self.assertEqual(plane["ingress"], [{"fromEndpoints": [{"matchLabels": {
            self.namespace: "tailscale", self.account: "proxies", "k8s:tailscale.com/managed": "true",
            "k8s:tailscale.com/parent-resource-type": "svc",
            "k8s:tailscale.com/parent-resource-ns": "envoy-gateway-system",
            "k8s:tailscale.com/parent-resource": "seerr-tailnet"}}], "toPorts": self.ports(10443)}])
        self.assertEqual(plane["egress"], [
            {"toEndpoints": [{"matchLabels": {
                self.namespace: "kube-system", "k8s:k8s-app": "kube-dns", self.account: "coredns"}}],
             "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")]}]},
            {"toEndpoints": [{"matchLabels": {
                "app.kubernetes.io/name": "gateway-helm", "control-plane": "envoy-gateway",
                self.account: "envoy-gateway"}}], "toPorts": self.ports(18000)},
            self.peers("toEndpoints", [("media", "seerr")], 5055),
        ])


class IstioSystemPeerTests(unittest.TestCase):
    targets: ClassVar = {
        "istiod": ("k8s:app", "istiod"),
        "istio-ingressgateway": ("k8s:istio", "ingressgateway"),
        "istio-cni": ("k8s:k8s-app", "istio-cni-node"),
        "ztunnel": ("k8s:app", "ztunnel"),
    }

    @classmethod
    def setUpClass(cls):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "istio")])
        resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        cls.policies = [item for item in resources if item["kind"] == "CiliumNetworkPolicy"]

    def test_istio_policies_select_both_directions_per_workload(self):
        self.assertCountEqual([item["metadata"]["name"] for item in self.policies], self.targets)
        for item in self.policies:
            name = item["metadata"]["name"]
            label, value = self.targets[name]
            with self.subTest(policy=name):
                self.assertEqual(item["metadata"]["namespace"], "istio-system")
                self.assertEqual(item["spec"]["endpointSelector"], {"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "istio-system",
                    label: value, "io.cilium.k8s.policy.serviceaccount": name,
                }})
                self.assertEqual(set(item["spec"]), {
                    "endpointSelector", "ingress", "egress",
                })

    def test_istio_policies_allow_only_declared_peers_and_ports(self):
        def endpoint(namespace, account, labels=None):
            return {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": namespace,
                "io.cilium.k8s.policy.serviceaccount": account,
                **(labels or {}),
            }}

        def allow(peer_key, peers, *ports):
            return {peer_key: peers, "toPorts": [{"ports": [
                {"port": str(port), "protocol": protocol} for port, protocol in ports
            ]}]}

        gateway = endpoint("istio-system", "istio-ingressgateway", {"k8s:istio": "ingressgateway"})
        ztunnel = endpoint("istio-system", "ztunnel", {"k8s:app": "ztunnel"})
        istiod = endpoint("istio-system", "istiod", {"k8s:app": "istiod"})
        prometheus = endpoint("monitoring", "prometheus-kube-prometheus-prometheus")
        dns = allow("toEndpoints", [endpoint("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"})],
                    (53, "UDP"), (53, "TCP"))
        api = allow("toEntities", ["kube-apiserver"], (6443, "TCP"))
        xds = allow("toEndpoints", [istiod], (15012, "TCP"))
        mastodon = [endpoint("mastodon", name, {"k8s:app.kubernetes.io/name": name})
                    for name in ("mastodon-web", "mastodon-streaming")]
        contracts = {
            "istiod": {
                "ingress": [
                    allow("fromEndpoints", [gateway, ztunnel], (15012, "TCP")),
                    allow("fromEntities", ["kube-apiserver", "host"], (15017, "TCP")),
                    allow("fromNodes", [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                          (15017, "TCP")),
                    allow("fromEntities", ["host"], (8080, "TCP")),
                    allow("fromEndpoints", [prometheus], (15014, "TCP")),
                ],
                "egress": [api, dns],
            },
            "istio-ingressgateway": {
                "ingress": [
                    allow("fromEndpoints", [
                        endpoint("public-tunnel", "cloudflared", {"k8s:app.kubernetes.io/name": "cloudflared"}),
                        endpoint("traefik", "traefik", {"k8s:app.kubernetes.io/name": "traefik"}),
                    ], (443, "TCP")),
                    allow("fromEntities", ["host"], (15021, "TCP")),
                    allow("fromEndpoints", [prometheus], (15090, "TCP")),
                ],
                "egress": [
                    xds, dns,
                    allow("toEndpoints", [
                        endpoint("automation", "n8n", {"k8s:app.kubernetes.io/name": "n8n"}),
                        endpoint("automation", "policy-bot", {"k8s:app.kubernetes.io/name": "policy-bot"}),
                        endpoint("fleet", "fleet", {"k8s:app.kubernetes.io/name": "fleet",
                                                    "k8s:app.kubernetes.io/component": "server"}),
                        *mastodon,
                    ], (15008, "TCP")),
                ],
            },
            "istio-cni": {
                "ingress": [allow("fromEntities", ["host"], (8000, "TCP"))],
                "egress": [api],
            },
            "ztunnel": {
                "ingress": [
                    allow("fromEntities", ["host"], (15021, "TCP")),
                    allow("fromEndpoints", [prometheus], (15020, "TCP")),
                ],
                "egress": [xds, dns],
            },
        }
        for item in self.policies:
            name = item["metadata"]["name"]
            for direction, expected in contracts[name].items():
                with self.subTest(policy=name, direction=direction):
                    self.assertEqual(inventory.canonical(item["spec"][direction]),
                                     inventory.canonical(expected))


class OpenClawOfflinePeerTests(unittest.TestCase):
    def test_staged_openclaw_volume_jobs_have_only_offline_identities(self):
        active_path = APPS / "openclaw"
        staged_path = APPS / "openclaw-cilium-offline"
        stack = (ROOT / "IaC/homelab/us-west-2/apps/openclaw/stack.hcl").read_text()
        self.assertRegex(stack, r'path\s*=\s*"clusters/homelab/apps/openclaw"')
        self.assertNotIn(staged_path.name, stack)

        rendered = []
        for app in (active_path, staged_path):
            manifest = subprocess.check_output(["kubectl", "kustomize", str(app)])
            items = json.loads(subprocess.check_output(
                ["yq", "ea", "-o=json", "[.]", "-"], input=manifest))
            by_kind_and_name = {(item["kind"], item["metadata"]["name"]): item for item in items}
            self.assertEqual(len(by_kind_and_name), len(items))
            rendered.append(by_kind_and_name)
        active, staged = rendered

        wave = "argocd.argoproj.io/sync-wave"
        jobs = (("CronJob", "openclaw-runtime-backup"), ("Deployment", "openclaw-retirement-reader"))
        for kind, name in jobs:
            with self.subTest(workload=name):
                workload = staged[kind, name]
                self.assertEqual(workload["metadata"]["namespace"], "ai")
                workload_wave = int(workload["metadata"].get("annotations", {}).get(wave, "0"))
                self.assertGreater(workload_wave, -1)

                metadata = {"namespace": "ai", "annotations": {wave: "-1"}}
                self.assertEqual(staged.pop(("ServiceAccount", name)), {
                    "apiVersion": "v1",
                    "kind": "ServiceAccount",
                    "metadata": {**metadata, "name": name},
                    "automountServiceAccountToken": False,
                })
                offline = name + "-offline"
                self.assertEqual(staged.pop(("CiliumNetworkPolicy", offline)), {
                    "apiVersion": "cilium.io/v2",
                    "kind": "CiliumNetworkPolicy",
                    "metadata": {**metadata, "name": offline},
                    "spec": {
                        "endpointSelector": {"matchLabels": {
                            "app.kubernetes.io/name": name,
                            "io.cilium.k8s.policy.serviceaccount": name,
                        }},
                        "enableDefaultDeny": {"ingress": True, "egress": True},
                        "ingressDeny": [{"fromEntities": ["all"]}],
                        "egressDeny": [{"toEntities": ["all"]}],
                    },
                })

                spec = workload["spec"]
                if kind == "CronJob":
                    self.assertIs(spec["suspend"], True)
                    spec = spec["jobTemplate"]["spec"]
                else:
                    self.assertEqual(spec["replicas"], 0)
                template = spec["template"]
                labels = template["metadata"]["labels"]
                self.assertEqual(labels.pop("istio.io/dataplane-mode"), "none")
                self.assertEqual(labels, {"app.kubernetes.io/name": name})
                annotations = template["metadata"]["annotations"]
                self.assertEqual(annotations["sidecar.istio.io/inject"], "false")
                self.assertNotIn("k8s.v1.cni.cncf.io/networks", annotations)
                pod_spec = template["spec"]
                self.assertEqual(pod_spec.pop("serviceAccountName"), name)
                self.assertIs(pod_spec["automountServiceAccountToken"], False)
                self.assertFalse(pod_spec.get("hostNetwork", False))

        self.assertEqual(staged, active)


class PeerTests(unittest.TestCase):
    def assert_mirrored_source(self, image, repository, project="mirror"):
        prefix = f"harbor.stinkyboi.com/{project}/"
        if project == "proxy-dockerhub":
            self.assertTrue(image.startswith(prefix))
            image = prefix + "docker.io/" + image.removeprefix(prefix)
        self.assertTrue(image.startswith(prefix + repository + ":"))
        self.assertRegex(image, r"@sha256:[0-9a-f]{64}$")
        inventory = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertIn(image.removeprefix(prefix), {row["source"] for row in inventory["images"]})

    def public_hosts(self, hosts, count, digest):
        addresses = [str(ipaddress.IPv4Interface(host).ip) for host in hosts]
        self.assertEqual(hosts, [f"{a}/32" for a in sorted(set(addresses))])
        self.assertEqual(len(addresses), count)
        self.assertTrue(all(ipaddress.IPv4Address(a).is_global for a in addresses))
        self.assertEqual(hashlib.sha256(("\n".join(addresses) + "\n").encode()).hexdigest(), digest)
        return hosts

    def test_deluge_only_uses_public_provider_wireguard_peers(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "deluge")])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        policy, = [o for o in resources if o["kind"] == "CiliumNetworkPolicy" and "egress" in o["spec"]]
        self.assertEqual(policy["apiVersion"], "cilium.io/v2")
        self.assertEqual(policy["metadata"], {"name": "deluge-wireguard-egress", "namespace": "media"})
        hosts = self.public_hosts(policy["spec"]["egress"][0]["toCIDR"], 255,
                                  "0126cabf863f4f92726f3f917b5a60284e74e92b14bc2d0d8c113abd097b35fd")
        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "media", "io.cilium.k8s.policy.serviceaccount": "deluge",
                "app.kubernetes.io/name": "deluge", "app.kubernetes.io/instance": "deluge",
                "app.kubernetes.io/controller": "deluge",
            }},
            "enableDefaultDeny": {"egress": True},
            "egress": [{"toCIDR": hosts, "toPorts": [{"ports": [{"port": "1637", "protocol": "UDP"}]}]}],
        })

    def test_tailscale_internal_grants_follow_exact_proxy_parents(self):
        directory = APPS / "tailscale"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(directory)])
        resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        policies = [item for item in resources if item.get("kind") == "CiliumNetworkPolicy"]
        namespace = "k8s:io.kubernetes.pod.namespace"
        account = "io.cilium.k8s.policy.serviceaccount"
        parent = "k8s:tailscale.com/parent-resource"

        def ports(*pairs):
            return [{"ports": [{"port": str(port), "protocol": proto}
                               for port, proto in pairs]}]

        def backend(owner, service_account, labels, port_rules):
            return {"toEndpoints": [{"matchLabels": {
                namespace: owner, account: service_account, **labels,
            }}], "toPorts": port_rules}

        common = [
            {"toCIDR": ["192.200.0.0/24"], "toPorts": ports((80, "TCP"), (443, "TCP"))},
            {"toCIDR": ["199.165.136.0/24"], "toPorts": ports((443, "TCP"))},
            {"toEntities": ["kube-apiserver"], "toPorts": ports((6443, "TCP"))},
            backend("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"},
                    ports((53, "UDP"), (53, "TCP"))),
        ]

        def selector(service_account, labels):
            return {"matchLabels": {namespace: "tailscale", account: service_account, **labels}}

        def proxy(kind, parent_namespace=None, name=None):
            labels = {"k8s:tailscale.com/managed": "true", f"{parent}-type": kind}
            if parent_namespace:
                labels[f"{parent}-ns"] = parent_namespace
            if name:
                labels[parent] = name
            return labels

        traefik = documents(APPS / "traefik/values.yaml")[0]
        private = traefik["service"]["private"]
        self.assertEqual(private["loadBalancerClass"], "tailscale")
        self.assertEqual(private["controller"], "traefik")
        private_ports = ports(*[(private["ports"][name]["targetPort"], "TCP")
                                for name in ("http", "https")])
        funnels = documents(APPS / "traefik/funnel.yaml")
        funnel_port = traefik["service"]["funnel"]["ports"]["http"]
        for ingress in funnels:
            self.assertEqual(ingress["spec"]["ingressClassName"], "tailscale")
            self.assertTrue(ingress["spec"]["tls"])
            self.assertEqual(ingress["metadata"]["annotations"]["tailscale.com/funnel"], "true")
            self.assertEqual(ingress["spec"]["defaultBackend"]["service"],
                             {"name": "traefik-funnel", "port": {"number": funnel_port["port"]}})
        adguard = [item for file in ("service.yaml", "secondary.yaml")
                   for item in documents(APPS / "adguard" / file)
                   if item["spec"].get("loadBalancerClass") == "tailscale"]
        tailnet_dns = ROOT / "clusters/homelab/platform/tailnet-dns"
        gateway = documents(tailnet_dns / "values.yaml")[0]
        gateway_ports = [(item["targetPort"], item["protocol"])
                         for item in documents(tailnet_dns / "secondary.yaml")[0]["spec"]["ports"]]
        self.assertEqual(gateway["servers"][0]["port"], gateway_ports[0][0])
        self.assertEqual({item["targetPort"] for service in adguard
                          for item in service["spec"]["ports"]}, {"dns-udp", "dns-tcp"})

        connector, = [o for o in resources if o["kind"] == "Connector"]
        self.assertEqual(connector["metadata"]["name"], "homelab-exit-node")
        self.assertIs(connector["spec"]["exitNode"], True)
        self.assertEqual(connector["spec"]["subnetRouter"]["advertiseRoutes"], ["10.1.0.0/24"])
        names = {
            "operator": (selector("operator", {"k8s:app": "operator"}), []),
            "exit-node": (selector("proxies", proxy("connector", name="homelab-exit-node")),
                          [{"toEntities": ["host", "remote-node", "kube-apiserver"],
                            "toPorts": ports((50000, "TCP"))}]),
            "ci-api": (selector("kube-apiserver-auth-proxy", proxy("proxygroup", name="homelab-ci-api")), []),
            "private-ingress": (selector("proxies", proxy("svc", "traefik", "traefik-private")),
                                [backend("traefik", "traefik", {"k8s:app.kubernetes.io/name": "traefik"},
                                         private_ports)]),
        }
        envoy_namespace = "envoy-gateway-system"
        names["seerr"] = (selector("proxies", proxy("svc", envoy_namespace, "seerr-tailnet")), [{
            "toEndpoints": [{"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": envoy_namespace,
                "k8s:gateway.envoyproxy.io/owning-gateway-name": "seerr",
                "k8s:gateway.envoyproxy.io/owning-gateway-namespace": "media",
            }}],
            "toPorts": ports((10443, "TCP")),
        }])
        for ingress in funnels:
            name = ingress["metadata"]["name"]
            names[name] = (selector("proxies", proxy("ingress", "traefik", name)), [
                backend("traefik", "traefik", {"k8s:app.kubernetes.io/name": "traefik"},
                        ports((funnel_port["targetPort"], "TCP")))])
        for service in adguard:
            name = service["metadata"]["name"]
            names[name] = (selector("proxies", proxy("svc", "automation", name)), [
                backend("automation", "adguard", {"k8s:app.kubernetes.io/name": "adguard"},
                        ports((53, "UDP"), (53, "TCP")))])
        for name in (gateway["service"]["name"], documents(tailnet_dns / "secondary.yaml")[0]["metadata"]["name"]):
            names[name] = (selector("proxies", proxy("svc", "tailnet-dns", name)), [
                backend("tailnet-dns", "tailnet-dns-k8s-gateway", {
                    "k8s:app.kubernetes.io/instance": "tailnet-dns", "k8s:app.kubernetes.io/name": "k8s-gateway",
                }, ports(*gateway_ports))])
        connector, = [o for o in policies if o["metadata"]["name"] == "tailscale-exit-node-internal"]
        hosts = self.public_hosts(connector["spec"]["egress"][-1]["toCIDR"], 93,
                                  "b1a9272802e91453ad0120167e597d41bc70b553b3e719a8095ba837eb5b3b69")
        relay = {"toCIDR": hosts, "toPorts": ports((443, "TCP"), (3478, "UDP"))}
        operator_relay = {"toCIDR": hosts, "toPorts": ports((443, "TCP"))}
        operator_values = documents(directory / "values.yaml")[0]
        self.assertEqual(operator_values["apiServerProxyConfig"]["mode"], "true")
        api_chart = directory / "ci-api-proxy"
        self.assertIs(documents(api_chart / "values.yaml")[0]["enabled"], False)
        api_render = subprocess.check_output([
            "helm", "template", "tailscale-ci-api-proxy", str(api_chart), "-n", "tailscale",
            "--set", "enabled=true", "--set-string", f"image.digest=sha256:{'a' * 64}",
        ])
        api_resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=api_render))
        api_group, = [item for item in api_resources if item["kind"] == "ProxyGroup"]
        self.assertEqual((api_group["spec"]["type"], api_group["spec"]["kubeAPIServer"]["mode"]),
                         ("kube-apiserver", "auth"))
        renewers = {"operator", "ci-api", *(ingress["metadata"]["name"] for ingress in funnels)}
        acme = {"toFQDNs": [{"matchName": "acme-v02.api.letsencrypt.org"}], "toPorts": ports((443, "TCP"))}

        def expected_egress(name, destinations):
            rules = common + destinations + [operator_relay if name == "operator" else relay]
            if name in renewers:
                rules = copy.deepcopy(rules)
                rules[3]["toPorts"][0]["rules"] = {"dns": [{"matchPattern": "*"}]}
                rules.append(acme)
            return rules

        self.assertEqual(len(policies), len(names))
        self.assertEqual({item["metadata"]["namespace"] for item in policies}, {"tailscale"})
        self.assertEqual(inventory.canonical({item["metadata"]["name"]: item["spec"] for item in policies}),
                         inventory.canonical({f"tailscale-{name}-internal": {
                             "endpointSelector": endpoint, "enableDefaultDeny": {"ingress": True, "egress": True},
                             "ingress": [{"fromEntities": ["none"]}],
                             "egress": expected_egress(name, destinations),
                         } for name, (endpoint, destinations) in names.items()}))

    def test_automation_and_model_gateway_transport_matches_istio(self):
        gateways = {"istio-system/istio-ingressgateway", "traefik/traefik"}
        workloads = {
            "policy-bot": ("automation", 8080, gateways),
            "n8n": ("automation", 5678, gateways | {"automation/n8n", "monitoring/uptime-kuma"}),
            "litellm": ("ai", 4000, gateways | {"ai/agentbox-inference", "ai/openclaw",
                                               "nofx/nofx", "kagent/kagent-homelab-assistant",
                                               "kagent/kagent-pr-conflict-resolver", "automation/n8n"}),
        }
        for app, (namespace, port, allowed) in workloads.items():
            with self.subTest(app=app):
                if app == "policy-bot":
                    docs = self.policy_bot_resources()
                else:
                    rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / app)])
                    docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
                label = {"app.kubernetes.io/name": app}
                selector = {"matchLabels": label}
                policies = [d for d in docs if d["metadata"].get("namespace") == namespace]

                def specs(kind, policies=policies):
                    return [d["spec"] for d in policies if d["kind"] == kind]

                strict, = [p for p in specs("PeerAuthentication") if p.get("selector") == selector]
                self.assertEqual(strict["mtls"], {"mode": "STRICT"})
                principals = set()
                for auth in specs("AuthorizationPolicy"):
                    if auth.get("selector") != selector:
                        continue
                    self.assertEqual(auth["action"], "ALLOW")
                    for rule in auth["rules"]:
                        self.assertEqual(rule["to"], [{"operation": {"ports": [str(port)]}}])
                        source, = rule["from"]
                        principals.update(source["source"]["principals"])
                self.assertEqual(principals, {"cluster.local/ns/" + item.replace("/", "/sa/")
                                              for item in allowed})
                cnp, = [p for p in specs("CiliumNetworkPolicy")
                        if p["endpointSelector"].get("matchLabels", {}).get("app.kubernetes.io/name") == app]
                self.assertEqual(cnp["endpointSelector"], {"matchLabels": {
                    **label, "io.cilium.k8s.policy.serviceaccount": app}})
                ingress, = cnp["ingress"]
                self.assertEqual(set(ingress), {"fromEndpoints", "toPorts"})
                agent_labels = {
                    "kagent-homelab-assistant": {"k8s:app": "kagent", "k8s:kagent": "homelab-assistant"},
                    "kagent-pr-conflict-resolver": {"k8s:app": "kagent", "k8s:kagent": "pr-conflict-resolver"},
                }
                self.assertCountEqual(ingress["fromEndpoints"], [
                    {"matchLabels": {"k8s:io.kubernetes.pod.namespace": ns,
                                     "io.cilium.k8s.policy.serviceaccount": account,
                                     **(agent_labels.get(account, {}) if ns == "kagent" else {})}}
                    for ns, account in (peer.split("/") for peer in allowed)])
                self.assertEqual(ingress["toPorts"], [{"ports": [{"port": "15008", "protocol": "TCP"}]}])
                policy, = [p for p in specs("NetworkPolicy") if p["podSelector"] == selector]
                self.assertEqual(policy["ingress"], [{"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                                                      "ports": [{"protocol": "TCP", "port": port}]}])
                if app == "n8n":
                    self.assertEqual(cnp["egress"], [
                        {
                            "toEndpoints": [{"matchLabels": {
                                "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
                                "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
                            "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                         "rules": {"dns": [{"matchPattern": "*"}]}}],
                        },
                        {
                            "toEndpoints": [{"matchLabels": {
                                "k8s:io.kubernetes.pod.namespace": ns, "app.kubernetes.io/name": name,
                                "io.cilium.k8s.policy.serviceaccount": name}}
                                for ns, name in (("automation", "n8n-postgres"), ("automation", "n8n"),
                                                 ("ai", "litellm"))],
                            "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}],
                        },
                        {
                            "toFQDNs": [{"matchName": "api.github.com"}, {"matchName": "github.com"}],
                            "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}],
                        },
                    ])
                if app in ("policy-bot", "litellm"):
                    self.assertEqual(policy["policyTypes"], ["Ingress", "Egress"])
                    self.assertFalse(policy.get("egress"))
                    dns, *internal, public = cnp["egress"]
                    self.assertEqual(dns, {
                        "toEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": "kube-system",
                                                          "k8s:k8s-app": "kube-dns",
                                                          "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
                        "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                     "rules": {"dns": [{"matchPattern": "*"}]}}],
                    })
                    if app == "policy-bot":
                        self.assertEqual(internal, [])
                        names = ("api.github.com", "github.com")
                    else:
                        names = ("openrouter.ai", "bedrock-runtime.us-west-2.amazonaws.com")
                        waypoint, = documents(ROOT / "clusters/homelab/platform/istio-egress/waypoint.yaml")
                        self.assertEqual(waypoint["metadata"]["namespace"], "istio-egress")
                        self.assertEqual(waypoint["metadata"]["name"], "waypoint")
                        self.assertNotIn("gateway.istio.io/service-account",
                                         waypoint["metadata"].get("annotations", {}))
                        self.assertEqual(waypoint["spec"]["listeners"], [
                            {"name": "mesh", "port": 15008, "protocol": "HBONE"},
                        ])
                        self.assertEqual(internal, [{
                            "toEndpoints": [
                                {"matchLabels": {"app.kubernetes.io/name": "litellm-postgres",
                                                 "io.cilium.k8s.policy.serviceaccount": "litellm-postgres"}},
                                {"matchLabels": {"k8s:io.kubernetes.pod.namespace": "langfuse",
                                                 "app.kubernetes.io/name": "langfuse",
                                                 "app.kubernetes.io/component": "web",
                                                 "io.cilium.k8s.policy.serviceaccount": "langfuse"}},
                                {"matchLabels": {"k8s:io.kubernetes.pod.namespace": "istio-egress",
                                                 "gateway.networking.k8s.io/gateway-name": "waypoint",
                                                 "io.cilium.k8s.policy.serviceaccount": "waypoint"}},
                            ],
                            "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}],
                        }])
                    self.assertEqual(public, {
                        "toFQDNs": [{"matchName": host} for host in names],
                        "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}],
                    })

    def test_prometheus_server_identity_and_scrape_transports(self):
        raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / "prometheus")])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        namespace = "monitoring"
        pod_namespace = "k8s:io.kubernetes.pod.namespace"
        account = "io.cilium.k8s.policy.serviceaccount"
        app = "app.kubernetes.io/name"
        instance = "app.kubernetes.io/instance"
        controller = "app.kubernetes.io/controller"
        component = "app.kubernetes.io/component"
        prom = "prometheus-kube-prometheus-prometheus"
        server = {app: "prometheus", "operator.prometheus.io/name": prom}

        def endpoint(ns, sa, labels):
            return {"matchLabels": {pod_namespace: ns, account: sa, **labels}}

        def ports(*numbers):
            return [{"ports": [{"port": str(port), "protocol": "TCP"} for port in numbers]}]

        def direct(port, *peers):
            return {"toEndpoints": list(peers), "toPorts": ports(port)}

        prometheus = endpoint(namespace, prom, server)
        grafana = endpoint(namespace, "grafana", {app: "grafana", instance: "grafana"})
        kuma = endpoint(namespace, "uptime-kuma", {app: "uptime-kuma", controller: "uptime-kuma"})
        alertmanager = "prometheus-kube-prometheus-alertmanager"
        selected, = [o for o in docs if o["kind"] == "CiliumNetworkPolicy"
                     and o["metadata"].get("namespace") == namespace
                     and inventory.selector_matches(o["spec"]["endpointSelector"], prometheus["matchLabels"])]
        self.assertEqual(selected["metadata"]["name"], "prometheus-server")
        self.assertEqual(selected["spec"], {
            "endpointSelector": {"matchLabels": {**server, account: prom}},
            "ingress": [
                {"fromEndpoints": [grafana, kuma, prometheus], "toPorts": ports(15008)},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": ports(9090)},
            ],
            "egress": [
                {"toEndpoints": [endpoint("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"})],
                 "toPorts": [{"ports": [{"port": "53", "protocol": "UDP"},
                                        {"port": "53", "protocol": "TCP"},
                                        {"port": "9153", "protocol": "TCP"}]}]},
                {"toEntities": ["kube-apiserver"], "toPorts": ports(6443)},
                {"toEntities": ["host", "remote-node", "kube-apiserver"], "toPorts": ports(10250)},
                direct(15008, grafana,
                       endpoint(namespace, alertmanager, {app: "alertmanager", "alertmanager": alertmanager}),
                       endpoint(namespace, "prometheus-kube-prometheus-operator", {
                           app: "kube-prometheus-stack-prometheus-operator", instance: "prometheus",
                           component: "prometheus-operator",
                       }),
                       endpoint(namespace, "prometheus-kube-state-metrics", {
                           app: "kube-state-metrics", instance: "prometheus",
                       }),
                       prometheus),
                *[direct(port, endpoint("argocd", name, {app: name, instance: "argocd"}))
                  for name, port in (("argocd-application-controller", 8082),
                                     ("argocd-repo-server", 8084), ("argocd-server", 8083))],
                direct(8001, *[endpoint("harbor", f"harbor-{name}", {
                    app: "harbor", instance: "harbor", component: name,
                }) for name in ("core", "exporter", "jobservice", "registry")]),
                direct(8080, endpoint("harbor", "harbor-vulnerability-exporter", {
                    app: "harbor-vulnerability-exporter",
                })),
                direct(15090, endpoint("istio-system", "istio-ingressgateway", {
                    "app": "istio-ingressgateway", "istio": "ingressgateway",
                })),
                direct(15014, endpoint("istio-system", "istiod", {"app": "istiod", "istio": "pilot"})),
                direct(15020, endpoint("istio-system", "ztunnel", {"app": "ztunnel"})),
                direct(9797, endpoint("media", "deluge", {app: "deluge", controller: "deluge"})),
            ],
        })

        # HBONE carries multiple application ports. Verify their exact bound at Istio.
        policies = [o["spec"] for o in docs if o["kind"] == "AuthorizationPolicy"
                    and o["metadata"].get("namespace") == namespace
                    and inventory.selector_matches(o["spec"]["selector"], server)]
        self.assertEqual(len(policies), 2)
        self.assertTrue(all(spec["action"] == "ALLOW" for spec in policies))
        self.assertCountEqual(
            [rule for spec in policies for rule in spec["rules"]],
            [{"from": [{"source": {"principals": [f"cluster.local/ns/{namespace}/sa/{sa}"]}}],
              "to": [{"operation": {"ports": numbers}}]}
             for sa, numbers in (("grafana", ["9090"]), (prom, ["8080", "9090"]),
                                 ("uptime-kuma", ["9090"]))],
        )

    def test_paused_bulldozer_requires_the_traefik_principal_on_8080(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "bulldozer.yaml"
            rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "bulldozer")], text=True)
            manifest.write_text(rendered)
            base = documents(manifest)
            rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "bulldozer-staged")], text=True)
            manifest.write_text(rendered)
            resources = documents(manifest)

        external, = [item for item in base if item["kind"] == "ExternalSecret"]
        spec = external["spec"]
        self.assertEqual((spec["refreshPolicy"], spec["refreshInterval"]), ("OnChange", "1h0m0s"))
        self.assertEqual(spec["target"]["template"]["mergePolicy"], "Replace")
        self.assertEqual(len(spec["data"]), 3)
        for entry in spec["data"]:
            ref = entry["remoteRef"]
            self.assertEqual((ref["conversionStrategy"], ref["decodingStrategy"], ref["metadataPolicy"]),
                             ("Default", "None", "None"))
        self.assertIn(external, resources)
        base_deployment, = [item for item in base if item["kind"] == "Deployment"]
        self.assertEqual(base_deployment["spec"]["replicas"], 0)
        self.assertNotIn("serviceAccountName", base_deployment["spec"]["template"]["spec"])
        staged_kinds = {"AuthorizationPolicy", "PeerAuthentication", "ServiceAccount", "CiliumNetworkPolicy"}
        self.assertFalse(any(item["kind"] in staged_kinds for item in base))
        self.assertTrue(all(item["metadata"]["namespace"] == "automation" for item in resources))
        self.assertFalse(any(item["kind"] == "NetworkPolicy" for item in resources))

        deployment, = [item for item in resources if item["kind"] == "Deployment"]
        self.assertEqual(deployment["spec"]["replicas"], 0)
        pod = deployment["spec"]["template"]
        self.assertFalse(pod["spec"]["automountServiceAccountToken"])
        self.assertEqual(pod["spec"]["serviceAccountName"], "bulldozer")
        original, = base_deployment["spec"]["template"]["spec"]["containers"]
        staged, = pod["spec"]["containers"]
        self.assertEqual(staged["image"], "harbor.stinkyboi.com/proxy-dockerhub/" + original["image"])
        self.assert_mirrored_source(staged["image"].replace("/proxy-dockerhub/", "/mirror/docker.io/"),
                                    "docker.io/palantirtechnologies/bulldozer")
        self.assertEqual(pod["spec"]["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])
        account, = [item for item in resources if item["kind"] == "ServiceAccount"]
        self.assertEqual(account["metadata"]["name"], "bulldozer")
        self.assertFalse(account["automountServiceAccountToken"])
        labels = {
            "app.kubernetes.io/name": "bulldozer",
            "app.kubernetes.io/part-of": "homelab-automation",
        }
        selector = {"matchLabels": labels}
        self.assertEqual({key: pod["metadata"]["labels"][key] for key in labels}, labels)
        self.assertEqual(pod["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")

        cilium, = [item for item in resources if item["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(cilium["spec"], {
            "endpointSelector": {"matchLabels": {**labels, "io.cilium.k8s.policy.serviceaccount": "bulldozer"}},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingress": [
                {"fromEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "traefik",
                    "io.cilium.k8s.policy.serviceaccount": "traefik",
                }}], "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": [{"ports": [{"port": "8080", "protocol": "TCP"}]}]},
            ],
            "egress": [
                {"toEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "kube-system",
                    "k8s:k8s-app": "kube-dns",
                    "io.cilium.k8s.policy.serviceaccount": "coredns",
                }}], "toPorts": [{
                    "ports": [{"port": "53", "protocol": "UDP"}, {"port": "53", "protocol": "TCP"}],
                    "rules": {"dns": [{"matchPattern": "*"}]},
                }]},
                {"toFQDNs": [{"matchName": "api.github.com"}, {"matchName": "github.com"}],
                 "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}]},
            ],
        })
        strict, = [item for item in resources if item["kind"] == "PeerAuthentication"]
        self.assertEqual(strict["metadata"]["namespace"], "automation")
        self.assertEqual(strict["spec"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        allowed, = [item for item in resources if item["kind"] == "AuthorizationPolicy"]
        self.assertEqual(allowed["metadata"]["namespace"], "automation")
        self.assertEqual(allowed["spec"], {
            "selector": selector,
            "action": "ALLOW",
            "rules": [{
                "from": [{"source": {"principals": ["cluster.local/ns/traefik/sa/traefik"]}}],
                "to": [{"operation": {"ports": ["8080"]}}],
            }],
        })

    def test_prometheus_server_strict_mtls_matches_only_its_existing_authorizations(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "prometheus")], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "prometheus.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)

        strict, = [item for item in resources if item["kind"] == "PeerAuthentication"
                   and item["metadata"]["name"] == "prometheus-server"]
        self.assertEqual(strict["metadata"]["namespace"], "monitoring")
        selector = {"matchLabels": {
            "app.kubernetes.io/name": "prometheus",
            "operator.prometheus.io/name": "prometheus-kube-prometheus-prometheus",
        }}
        self.assertEqual(strict["spec"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        policies = [item for item in resources if item["kind"] == "AuthorizationPolicy"
                    and item["spec"].get("selector") == selector]
        self.assertEqual({item["metadata"]["name"] for item in policies},
                         {"prometheus-allow-grafana", "uptime-kuma-9090"})
        self.assertTrue(all(item["spec"]["action"] == "ALLOW" for item in policies))

    def test_alertmanager_singleton_scrapes_and_delivery(self):
        raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / "prometheus")])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        selected = [o for o in docs if o["metadata"]["name"] in ("alertmanager", "alertmanager-allow-monitoring-clients")]
        self.assertEqual(len(selected), 4)
        self.assertTrue(all(o["metadata"]["namespace"] == "monitoring" for o in selected))
        specs = {o["kind"]: o["spec"] for o in selected}
        am = "prometheus-kube-prometheus-alertmanager"
        prom = "prometheus-kube-prometheus-prometheus"
        selector = {"matchLabels": {"app.kubernetes.io/name": "alertmanager", "alertmanager": am}}
        self.assertEqual(specs["NetworkPolicy"], {
            "podSelector": selector, "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": []})
        self.assertEqual(specs["PeerAuthentication"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        self.assertEqual(specs["AuthorizationPolicy"], {
            "selector": selector, "action": "ALLOW",
            "rules": [{"from": [{"source": {"principals": [f"cluster.local/ns/monitoring/sa/{sa}"]}}],
                       "to": [{"operation": {"ports": ports}}]}
                      for sa, ports in (("grafana", ["9093"]), (prom, ["9093", "8080"]))]})

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        def endpoint(ns, sa, labels):
            return {"matchLabels": {"k8s:io.kubernetes.pod.namespace": ns,
                                    "io.cilium.k8s.policy.serviceaccount": sa, **labels}}

        adapter = "kagent-alert-adapter"
        self.assertEqual(specs["CiliumNetworkPolicy"], {
            "endpointSelector": {"matchLabels": {**selector["matchLabels"], "io.cilium.k8s.policy.serviceaccount": am}},
            "ingress": [
                {"fromEndpoints": [
                    endpoint("monitoring", prom, {"app.kubernetes.io/name": "prometheus",
                                                  "operator.prometheus.io/name": prom}),
                    endpoint("monitoring", "grafana", {"app.kubernetes.io/name": "grafana",
                                                       "app.kubernetes.io/instance": "grafana"})],
                 "toPorts": tcp(15008)},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": tcp(9093)}],
            "egress": [
                {"toEndpoints": [endpoint("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"})],
                 "toPorts": [{"ports": [{"port": "53", "protocol": proto} for proto in ("UDP", "TCP")],
                              "rules": {"dns": [{"matchPattern": "*"}]}}]},
                {"toFQDNs": [{"matchName": "discord.com"}], "toPorts": tcp(443)},
                {"toEndpoints": [endpoint("kagent", adapter, {"app.kubernetes.io/name": adapter})],
                 "toPorts": tcp(15008)}],
        })
        values = documents(APPS / "prometheus/values.yaml")[0]["alertmanager"]["alertmanagerSpec"]
        self.assertEqual(values.get("replicas", 1), 1)
        self.assertFalse(values.get("forceEnableClusterMode", False))

    def test_kube_state_metrics_only_allows_the_prometheus_scrape(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "prometheus")], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "resources.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        name = "kube-state-metrics"
        labels = {"app.kubernetes.io/name": name, "app.kubernetes.io/instance": "prometheus"}
        prom = "prometheus-kube-prometheus-prometheus"
        selected = [o for o in resources if o["metadata"]["name"] in (name, name + "-allow-prometheus")]
        self.assertEqual(len(selected), 4)
        self.assertTrue(all(o["metadata"]["namespace"] == "monitoring" for o in selected))
        policies = {o["kind"]: o["spec"] for o in selected}
        self.assertEqual(policies["NetworkPolicy"], {
            "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
            "ingress": [], "egress": []})
        self.assertEqual(policies["PeerAuthentication"], {
            "selector": {"matchLabels": labels}, "mtls": {"mode": "STRICT"}})
        self.assertEqual(policies["AuthorizationPolicy"], {
            "selector": {"matchLabels": labels}, "action": "ALLOW",
            "rules": [{"from": [{"source": {"principals": [f"cluster.local/ns/monitoring/sa/{prom}"]}}],
                       "to": [{"operation": {"ports": ["8080"]}}]}]})

        def tcp(*ports):
            return [{"ports": [{"port": str(port), "protocol": "TCP"} for port in ports]}]

        self.assertEqual(policies["CiliumNetworkPolicy"], {
            "endpointSelector": {"matchLabels": {
                **labels, "io.cilium.k8s.policy.serviceaccount": "prometheus-kube-state-metrics"}},
            "ingress": [
                {"fromEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "monitoring",
                    "app.kubernetes.io/name": "prometheus", "operator.prometheus.io/name": prom,
                    "io.cilium.k8s.policy.serviceaccount": prom}}], "toPorts": tcp(15008)},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": tcp(8080, 8081)},
            ],
            "egress": [{"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)}],
        })

    def test_prometheus_operator_separates_admission_hooks_and_metrics(self):
        raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / "prometheus")])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        op = "prometheus-operator"
        hook = "prometheus-admission"
        selected = [o for o in docs if o["metadata"]["name"] in (op, hook)]
        self.assertTrue(all(o["metadata"]["namespace"] == "monitoring" for o in selected))
        self.assertEqual(len(selected), 4)
        policies = {(o["kind"], o["metadata"]["name"]): o["spec"] for o in selected}
        common = {"app.kubernetes.io/name": "kube-prometheus-stack-prometheus-operator",
                  "app.kubernetes.io/instance": "prometheus"}
        labels = {**common, "app.kubernetes.io/component": op}
        self.assertEqual(policies["NetworkPolicy", op], {
            "podSelector": {"matchLabels": common}, "policyTypes": ["Ingress", "Egress"],
            "ingress": [], "egress": []})

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        prom = "prometheus-kube-prometheus-prometheus"
        sa = "io.cilium.k8s.policy.serviceaccount"
        api = [{"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)}]
        self.assertEqual(policies["CiliumNetworkPolicy", hook], {
            "endpointSelector": {"matchLabels": {
                **common, "app.kubernetes.io/component": op + "-webhook",
                sa: "prometheus-kube-prometheus-admission"}}, "egress": api})
        self.assertEqual(policies["CiliumNetworkPolicy", op], {
            "endpointSelector": {"matchLabels": {**labels, sa: "prometheus-kube-prometheus-operator"}},
            "ingress": [
                {"fromEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "monitoring",
                    "app.kubernetes.io/name": "prometheus", "operator.prometheus.io/name": prom,
                    sa: prom}}], "toPorts": tcp(15008)},
                {"fromEntities": ["kube-apiserver"], "toPorts": tcp(10250)},
                {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                 "toPorts": tcp(10250)},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": tcp(10250)},
            ], "egress": api})
        self.assertEqual(policies["AuthorizationPolicy", op], {
            "selector": {"matchLabels": labels}, "action": "ALLOW",
            "rules": [{"from": [{"source": {"principals": [f"cluster.local/ns/monitoring/sa/{prom}"]}},
                                {"source": {"notPrincipals": ["*"]}}],
                       "to": [{"operation": {"ports": ["10250"]}}]}]})

    def test_workload_boundary_is_manual_and_selects_only_qualified_namespaces(self):
        root = ROOT / "clusters/homelab/argocd/self-management"

        def render(path):
            raw = subprocess.check_output(["kubectl", "kustomize", str(path)])
            return json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))

        name = "workload-boundary"
        resources = [d for d in render(root) if d["metadata"]["name"] == name]
        self.assertEqual(sorted(d["kind"] for d in resources), ["AppProject", "Application"])
        for doc in resources:
            self.assertEqual(doc["metadata"]["namespace"], "argocd")
            self.assertNotIn("finalizers", doc["metadata"])
        by_kind = {d["kind"]: d["spec"] for d in resources}
        repo = "https://github.com/Stuhlmuller/homelab.git"
        path = "clusters/homelab/platform/cilium/workload-policy"
        destination = {"server": "https://kubernetes.default.svc", "namespace": "kube-system"}
        restriction = {"group": "cilium.io", "kind": "CiliumClusterwideNetworkPolicy",
                       "name": "workload-default-deny"}
        project = by_kind["AppProject"]
        self.assertEqual(project["sourceRepos"], [repo])
        self.assertEqual(project["destinations"], [destination])
        self.assertEqual(project["clusterResourceWhitelist"], [restriction])
        self.assertEqual(project["namespaceResourceBlacklist"], [{"group": "*", "kind": "*"}])
        self.assertEqual(by_kind["Application"], {
            "project": name, "destination": destination,
            "source": {"path": path, "repoURL": repo, "targetRevision": "main"},
            "syncPolicy": {"automated": {"enabled": False, "prune": False, "selfHeal": False},
                           "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"],
                           "retry": {"limit": 0}},
        })
        policy_doc, = render(ROOT / path)
        self.assertEqual(policy_doc, {
            "apiVersion": "cilium.io/v2", "kind": restriction["kind"],
            "metadata": {"name": restriction["name"]},
            "spec": {
                "endpointSelector": {"matchExpressions": [{
                    "key": "k8s:io.kubernetes.pod.namespace", "operator": "In",
                    "values": [
                        "home-assistant", "affine", "langfuse", "public-tunnel", "tailnet-dns", "traefik",
                        "openwiki", "immich", "fleet", "cert-manager", "external-secrets",
                        "sure", "storage", "harbor", "envoy-gateway-system", "media",
                    ],
                }]},
                "enableDefaultDeny": {"ingress": True, "egress": True},
                "ingress": [{"fromEntities": ["none"]}], "egress": [{"toEntities": ["none"]}],
            },
        })

    def test_argocd_controller_cache_and_updater_boundaries(self):
        root = ROOT / "clusters/homelab/argocd/self-management"
        raw = subprocess.check_output(["kubectl", "kustomize", str(root)])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        root_app, = [d for d in docs if d["kind"] == "Application"
                     and d["metadata"]["name"] == "argocd-self-management"]
        self.assertEqual(root_app["spec"]["source"], {
            "repoURL": "https://github.com/Stuhlmuller/homelab.git",
            "path": "clusters/homelab/argocd/self-management",
            "targetRevision": "main",
        })
        policies = {d["metadata"]["name"]: d for d in docs
                    if d["kind"] in ("CiliumNetworkPolicy", "NetworkPolicy")}
        controller, redis, updater = "argocd-application-controller", "argocd-redis", "argocd-image-updater"
        appset, redis_init = "argocd-applicationset-controller", "argocd-redis-secret-init"
        notifications = "argocd-notifications-controller"
        server, dex, renderer = "argocd-server", "argocd-dex-server", "argocd-repo-server"
        self.assertEqual(policies["argocd-renderer-ingress"]["spec"], {
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": renderer}},
            "policyTypes": ["Ingress"], "ingress": []})
        baseline = policies["argocd-runtime"]["spec"]
        self.assertEqual(baseline, {"podSelector": {"matchExpressions": [{
            "key": "app.kubernetes.io/name", "operator": "In", "values": [controller, redis, updater, appset, notifications, server, dex]}]},
            "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": []})

        def peer(name, ns="argocd", sa=None):
            return {"matchLabels": {"k8s:io.kubernetes.pod.namespace": ns,
                                    "app.kubernetes.io/name": name, "app.kubernetes.io/instance": ns,
                                    "io.cilium.k8s.policy.serviceaccount": sa or name}}

        def ports(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        dns = {"toEndpoints": [{"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
            "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
            "toPorts": [{"ports": [{"port": "53", "protocol": proto} for proto in ("UDP", "TCP")]}]}
        api = {"toEntities": ["kube-apiserver"], "toPorts": ports(6443)}
        prom = {"matchLabels": {"k8s:io.kubernetes.pod.namespace": "monitoring",
                                "app.kubernetes.io/name": "prometheus",
                                "io.cilium.k8s.policy.serviceaccount": "prometheus-kube-prometheus-prometheus"}}
        repo = peer(renderer)
        gateway = peer("istio-ingressgateway", "istio-system")
        gateway["matchLabels"]["app.kubernetes.io/instance"] = "istio-ingressgateway"
        dex_dns = copy.deepcopy(dns)
        dex_dns["toPorts"][0]["rules"] = {"dns": [{"matchPattern": "*"}]}
        expected = {
            renderer: {
                "enableDefaultDeny": {"egress": True},
                "ingress": [
                    {"fromEntities": ["host"], "toPorts": ports(8084)},
                    {"fromEndpoints": [prom], "toPorts": ports(8084)},
                    {"fromEndpoints": [peer(controller), peer(server)], "toPorts": ports(8081)},
                ],
                "egress": [
                    dex_dns,
                    {"toEndpoints": [peer(redis)], "toPorts": ports(6379)},
                    {"toEndpoints": [peer("traefik", "traefik")], "toPorts": ports(8443)},
                    {"toFQDNs": [{"matchName": "github.com"}], "toPorts": ports(443)},
                ],
            },
            server: {
                "ingress": [{"fromEntities": ["host"], "toPorts": ports(8080)},
                            {"fromEndpoints": [prom], "toPorts": ports(8083)},
                            {"fromEndpoints": [peer("traefik", "traefik"), gateway], "toPorts": ports(8080)}],
                "egress": [dns, api, {"toEndpoints": [repo], "toPorts": ports(8081)},
                           {"toEndpoints": [peer(redis)], "toPorts": ports(6379)},
                           {"toEndpoints": [peer(dex)], "toPorts": ports(5556)}],
            },
            dex: {"ingress": [{"fromEndpoints": [peer(server)], "toPorts": ports(5556)}],
                  "egress": [dex_dns, api, {"toFQDNs": [{"matchName": "login.microsoftonline.com"}],
                                            "toPorts": ports(443)}]},
            appset: {"egress": [api]},
            redis_init: {"egress": [api]},
            notifications: {"egress": [api]},
            controller: {"ingress": [{"fromEntities": ["host"], "toPorts": ports(8082)},
                                     {"fromEndpoints": [prom], "toPorts": ports(8082)}],
                         "egress": [dns, api, {"toEndpoints": [repo], "toPorts": ports(8081)},
                                    {"toEndpoints": [peer(redis)], "toPorts": ports(6379)}]},
            redis: {"ingress": [{"fromEndpoints": [peer(controller), repo, peer("argocd-server")],
                                 "toPorts": ports(6379)}]},
            updater: {"ingress": [{"fromCIDR": ["169.254.7.127/32"], "toPorts": ports(8081)}],
                      "egress": [dns, api, {"toEndpoints": [peer("traefik", "traefik")],
                                           "toPorts": ports(15008)}]},
        }
        self.assertEqual(documents(APPS / updater / "values.yaml")[0]["podLabels"],
                         {"istio.io/dataplane-mode": "ambient"})
        self.assertIn("controller-access.yaml", documents(APPS / updater / "kustomization.yaml")[0]["resources"])
        selector = {"selector": {"matchLabels": {
            "app.kubernetes.io/name": updater, "app.kubernetes.io/instance": updater}}}
        access = documents(APPS / updater / "controller-access.yaml")
        self.assertEqual([(item["kind"], item["metadata"]["namespace"], item["spec"]) for item in access], [
            ("PeerAuthentication", "argocd", {**selector, "mtls": {"mode": "STRICT"}}),
            ("AuthorizationPolicy", "argocd", {**selector, "action": "DENY", "rules": [{}]}),
        ])
        enrollment = documents(APPS / "argocd-image-updater/canary-enrollment.yaml")
        canary, = [o for o in enrollment if o["kind"] == "ApplicationSet"]
        self.assertEqual([set(item) for item in canary["spec"]["generators"]], [{"list"}])
        self.assertEqual(set(policies), set(expected) | {"argocd-runtime", "argocd-renderer-ingress"})
        for name, spec in expected.items():
            d = policies[name]
            self.assertEqual(d["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"], "-1")
            self.assertEqual(d["metadata"]["namespace"], "argocd")
            spec["endpointSelector"] = {"matchLabels": {
                "app.kubernetes.io/name": name, "app.kubernetes.io/instance": updater if name == updater else "argocd",
                "io.cilium.k8s.policy.serviceaccount": name}}
            if name == redis_init:
                spec["endpointSelector"]["matchLabels"]["app.kubernetes.io/component"] = "redis-secret-init"
            self.assertEqual(d["spec"], spec)

    def test_controller_mesh_keeps_admission_on_api_server_tls(self):
        ambient = {"istio.io/dataplane-mode": "ambient"}
        for ns, file, children in (
            ("cert-manager", "values-v1.20.3.yaml", ["cainjector", "startupapicheck"]),
            ("external-secrets", "values.yaml", ["certController"]),
        ):
            with self.subTest(namespace=ns):
                values = nested_yaml((APPS / ns / file).read_text())
                for component in [values, *(values[key] for key in children)]:
                    self.assertEqual(component["podLabels"], ambient)
                self.assertNotIn("istio.io/dataplane-mode", values["webhook"].get("podLabels", {}))
                rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / ns)])
                resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
                namespace, = [o for o in resources if o["kind"] == "Namespace" and o["metadata"]["name"] == ns]
                self.assertNotIn("istio.io/dataplane-mode", namespace["metadata"]["labels"])
                selector = {"matchLabels": {"app.kubernetes.io/instance": ns, **ambient}}
                for kind, rule in (("PeerAuthentication", {"mtls": {"mode": "STRICT"}}),
                                   ("AuthorizationPolicy", {"action": "DENY", "rules": [{}]})):
                    policy, = [o for o in resources if o["kind"] == kind and o["metadata"]["namespace"] == ns]
                    self.assertEqual(policy["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"], "-1")
                    self.assertEqual(policy["spec"], {"selector": selector, **rule})

    def test_external_secrets_separates_store_access_from_admission(self):
        ns = "external-secrets"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / ns)], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "resources.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        stores = {o["metadata"]["name"]: o["spec"] for o in resources if o["kind"] == "ClusterSecretStore"}
        store = stores.pop("aws-ssm")["provider"]["aws"]
        expected_readers = {
            "dockerhub": {"agentbox-storage", "cordium-storage", "nix-builder", "openwiki", "storage", "traefik"},
            "ghcr": {"home-assistant"},
        }
        for project, namespaces in expected_readers.items():
            secret = f"harbor-proxy-{project}-pull"
            name = "eso-" + secret
            spec = stores.pop(name)
            self.assertEqual(spec["conditions"], [{"namespaces": sorted(namespaces)}])
            provider = spec["provider"]["kubernetes"]
            self.assertEqual(provider["remoteNamespace"], "argocd")
            self.assertEqual(provider["auth"], {"serviceAccount": {"namespace": "argocd", "name": name}})
            role, = [o for o in resources if o["kind"] == "Role" and o["metadata"]["name"] == name]
            self.assertEqual(role["rules"], [{"apiGroups": [""], "resources": ["secrets"],
                                               "resourceNames": [secret], "verbs": ["get"]}])
            foundation = documents(APPS / "agentbox-foundation/harbor-pull.yaml")
            copies = [o for o in resources + foundation if o["kind"] == "ExternalSecret"
                      and o["spec"]["secretStoreRef"]["name"] == name]
            self.assertEqual({o["metadata"]["namespace"] for o in copies}, namespaces)
            self.assertTrue(all(o["spec"]["target"]["name"] == secret for o in copies))
        self.assertFalse(stores)
        self.assertEqual((store["service"], store["region"]), ("ParameterStore", "us-west-2"))
        generator, = [obj for obj in documents(APPS / "harbor/core-bootstrap-pull.yaml")
                      if obj["kind"] == "ECRAuthorizationToken"]
        self.assertEqual(generator["metadata"]["name"], "harbor-core-ecr-pull")
        region = generator["spec"]["region"]
        self.assertEqual(region, "us-west-2")
        policies = [o for o in resources if o["kind"] in {"NetworkPolicy", "CiliumNetworkPolicy"}]
        self.assertEqual(len(policies), 4)
        self.assertTrue(all(o["metadata"]["namespace"] == ns for o in policies))
        baseline, = [o for o in policies if o["kind"] == "NetworkPolicy"]
        self.assertEqual(baseline["spec"], {"podSelector": {}, "policyTypes": ["Ingress", "Egress"],
                                            "ingress": [], "egress": []})

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        for name in (ns, "external-secrets-cert-controller", "external-secrets-webhook"):
            policy, = [o for o in policies if o["kind"] == "CiliumNetworkPolicy"
                       and o["metadata"]["name"] == name]
            expected = {
                "endpointSelector": {"matchLabels": {
                    "app.kubernetes.io/instance": ns, "app.kubernetes.io/name": name,
                    "io.cilium.k8s.policy.serviceaccount": name}},
                "egress": [{"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)}],
            }
            if name == ns:
                expected["egress"].extend([
                    {"toEndpoints": [{"matchLabels": {
                        "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
                        "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
                     "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                  "rules": {"dns": [{"matchPattern": "*"}]}}]},
                    {"toFQDNs": [{"matchName": f"ssm.{store['region']}.amazonaws.com"},
                                 {"matchName": f"api.ecr.{region}.amazonaws.com"}],
                     "toPorts": tcp(443)},
                ])
            if name == "external-secrets-cert-controller":
                expected["ingress"] = [{"fromCIDR": ["169.254.7.127/32"], "toPorts": tcp(8081)}]
            if name == "external-secrets-webhook":
                expected["ingress"] = [
                    {"fromEntities": ["kube-apiserver"], "toPorts": tcp(10250)},
                    {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                     "toPorts": tcp(10250)},
                ]
            self.assertEqual(policy["spec"], expected)

    def test_cert_manager_isolates_admission_dns01_and_startup_check(self):
        ns = "cert-manager"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / ns)], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "resources.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        policies = [o for o in resources if o["kind"] in {"NetworkPolicy", "CiliumNetworkPolicy"}]
        self.assertEqual(len(policies), 5)
        self.assertTrue(all(o["metadata"]["namespace"] == ns for o in policies))
        baseline, = [o for o in policies if o["kind"] == "NetworkPolicy"]
        self.assertEqual(baseline["spec"], {"podSelector": {}, "policyTypes": ["Ingress", "Egress"],
                                            "ingress": [], "egress": []})
        acme, = [o["spec"]["acme"] for o in resources if o["kind"] == "ClusterIssuer" and "acme" in o["spec"]]
        self.assertEqual(acme["server"], "https://acme-v02.api.letsencrypt.org/directory")
        solver, = acme["solvers"]
        self.assertIn("cloudflare", solver["dns01"])
        values, = documents(APPS / ns / "values-v1.20.3.yaml")
        self.assertIn("--dns01-recursive-nameservers-only", values["extraArgs"])
        self.assertIs(values["startupapicheck"]["enabled"], True)
        self.assertEqual(values["global"]["imagePullSecrets"], [{"name": "harbor-proxy-quay-pull"}])
        for image, project in (("acmesolver", "mirror/quay.io"), ("startupapicheck", "proxy-quay")):
            self.assertEqual(values[image]["image"]["repository"],
                             f"harbor.stinkyboi.com/{project}/jetstack/cert-manager-{image}")

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        for component in ("controller", "cainjector", "webhook", "startupapicheck"):
            name = f"cert-manager-{component}"
            policy, = [o for o in policies if o["kind"] == "CiliumNetworkPolicy"
                       and o["metadata"]["name"] == name]
            self.assertEqual(policy["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"], "-1")
            expected = {
                "endpointSelector": {"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": ns,
                    "app.kubernetes.io/name": ns if component == "controller" else component,
                    "app.kubernetes.io/instance": ns,
                    "app.kubernetes.io/component": component,
                    "io.cilium.k8s.policy.serviceaccount": ns if component == "controller" else name}},
                "egress": [{"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)}],
            }
            if component == "controller":
                expected["ingress"] = [
                    {"fromEntities": ["host"], "toPorts": tcp(9403)},
                    {"fromCIDR": ["169.254.7.127/32"], "toPorts": tcp(9403)},
                ]
                expected["egress"].insert(0, {
                    "toEndpoints": [{"matchLabels": {
                        "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
                        "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
                    "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                 "rules": {"dns": [{"matchPattern": "*"}]}}]})
                expected["egress"].append({
                    "toFQDNs": [{"matchName": urlparse(acme["server"]).hostname}, {"matchName": "api.cloudflare.com"}],
                    "toPorts": tcp(443)})
            if component == "webhook":
                expected["ingress"] = [
                    {"fromEntities": ["kube-apiserver"], "toPorts": tcp(10250)},
                    {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                     "toPorts": tcp(10250)},
                    {"fromEntities": ["host"], "toPorts": tcp(6080)},
                ]
            self.assertEqual(policy["spec"], expected)

    def test_metrics_server_limits_aggregation_probes_and_kubelet_collection(self):
        rendered = subprocess.check_output(
            ["kubectl", "kustomize", str(APPS / "metrics-server")], text=True,
        )
        policy = nested_yaml(rendered)
        self.assertEqual(policy["apiVersion"], "cilium.io/v2")
        self.assertEqual(policy["kind"], "CiliumNetworkPolicy")
        self.assertEqual(policy["metadata"], {
            "name": "metrics-server",
            "namespace": "kube-system",
            "annotations": {"argocd.argoproj.io/sync-wave": "-1"},
        })

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "kube-system",
                "app.kubernetes.io/name": "metrics-server",
                "app.kubernetes.io/instance": "metrics-server",
                "io.cilium.k8s.policy.serviceaccount": "metrics-server",
            }},
            "ingress": [
                {"fromEntities": ["host"], "toPorts": tcp(10250)},
                {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
                 "toPorts": tcp(10250)},
            ],
            "egress": [
                {"toEntities": ["kube-apiserver"], "toPorts": tcp(6443)},
                {"toEntities": ["host", "remote-node", "kube-apiserver"], "toPorts": tcp(10250)},
            ],
        })

    def test_descheduler_only_needs_kubelet_health_and_api(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "descheduler")], text=True)
        policy = nested_yaml(rendered)
        self.assertEqual(policy["apiVersion"], "cilium.io/v2")
        self.assertEqual(policy["kind"], "CiliumNetworkPolicy")
        self.assertEqual(policy["metadata"], {
            "name": "descheduler", "namespace": "kube-system",
            "annotations": {"argocd.argoproj.io/sync-wave": "-1"},
        })
        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "kube-system",
                "app.kubernetes.io/name": "descheduler",
                "app.kubernetes.io/instance": "descheduler",
                "io.cilium.k8s.policy.serviceaccount": "descheduler",
            }},
            "ingress": [{"fromEntities": ["host"], "toPorts": [{"ports": [{"port": "10258", "protocol": "TCP"}]}]}],
            "egress": [{"toEntities": ["kube-apiserver"],
                        "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}]}],
        })

    def test_sure_web_and_redis_have_exact_workload_scoped_policies(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "sure")], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "sure.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        workloads = {item["metadata"]["name"]: item for item in resources
                     if item.get("kind") == "Deployment"
                     and item.get("metadata", {}).get("name") in {"sure", "sure-redis"}}
        self.assertEqual(workloads["sure"]["spec"]["replicas"], 0)
        self.assertEqual(workloads["sure-redis"]["spec"]["replicas"], 1)
        self.assertEqual(workloads["sure-redis"]["spec"]["strategy"]["type"], "Recreate")
        self.assertEqual(sure_web_redis_network_errors(resources), [])

        for name, workload in workloads.items():
            pod = workload["spec"]["template"]["spec"]
            self.assertEqual(pod["serviceAccountName"], name)
        for kind, name, field in (("NetworkPolicy", "sure-runtime", "egress"),
                                  ("CiliumNetworkPolicy", "sure-web", "egress"),
                                  ("CiliumNetworkPolicy", "sure-redis", "ingress"),
                                  ("AuthorizationPolicy", "sure-redis", "rules")):
            changed = copy.deepcopy(resources)
            obj, = [o for o in changed if o["kind"] == kind and o["metadata"]["name"] == name]
            obj["spec"][field] = [{}]
            self.assertTrue(sure_web_redis_network_errors(changed), name)

        broad = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
                 "metadata": {"name": "test-broad-sure-ingress", "namespace": "sure"},
                 "spec": {"podSelector": {}, "policyTypes": ["Ingress"], "ingress": [{}]}}
        self.assertTrue(sure_web_redis_network_errors([*resources, broad]))

    def test_sure_postgres_and_backup_use_exact_ambient_hbone(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "sure")], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "sure.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        self.assertEqual(sure_postgres_network_errors(resources), [])

        def mutate(kind, name, change):
            changed = copy.deepcopy(resources)
            target, = [item for item in changed if item.get("kind") == kind
                       and item.get("metadata", {}).get("name") == name]
            change(target["spec"])
            self.assertTrue(sure_postgres_network_errors(changed), f"{kind} {name}")

        mutate("CiliumNetworkPolicy", "sure-postgres-ambient",
               lambda spec: spec["ingress"][0]["fromEndpoints"][1]["matchLabels"].pop(
                   "io.cilium.k8s.policy.serviceaccount"))
        mutate("CiliumNetworkPolicy", "sure-postgres-ambient",
               lambda spec: spec["ingress"][0]["toPorts"][0]["ports"].append(
                   {"port": "5432", "protocol": "TCP"}))
        mutate("CiliumNetworkPolicy", "sure-postgres-ambient",
               lambda spec: spec.update(egress=[{}]))
        mutate("CiliumNetworkPolicy", "sure-backup-egress",
               lambda spec: spec["egress"][1]["toPorts"][0]["ports"].append(
                   {"port": "5432", "protocol": "TCP"}))
        mutate("CiliumNetworkPolicy", "sure-backup-egress",
               lambda spec: spec["egress"].pop(1))
        mutate("NetworkPolicy", "sure-backup", lambda spec: spec.update(egress=[{}]))
        mutate("CiliumNetworkPolicy", "sure-backup-egress",
               lambda spec: spec["egress"][0]["toEndpoints"][0]["matchLabels"].pop(
                   "io.cilium.k8s.policy.serviceaccount"))
        mutate("PeerAuthentication", "sure-postgres-strict-mtls",
               lambda spec: spec["mtls"].update(mode="PERMISSIVE"))
        mutate("AuthorizationPolicy", "sure-postgres",
               lambda spec: spec["rules"][0]["from"][0]["source"]["principals"].pop())

        broad = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
                 "metadata": {"name": "overlap", "namespace": "sure"},
                 "spec": {"podSelector": {"matchLabels": {"app.kubernetes.io/name": "sure-postgres"}},
                          "policyTypes": ["Ingress"], "ingress": [{}]}}
        self.assertTrue(sure_postgres_network_errors([*resources, broad]))

    def test_n8n_postgres_identity_storage_and_ambient_transport(self):
        rendered = subprocess.check_output(
            ["kubectl", "kustomize", str(APPS / "n8n-postgres")], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "n8n-postgres.yaml"
            manifest.write_text(rendered)
            resources = documents(manifest)
        by_kind_name = {
            (item.get("kind"), item.get("metadata", {}).get("name")): item
            for item in resources
        }
        account = by_kind_name["ServiceAccount", "n8n-postgres"]
        self.assertEqual(account["metadata"]["namespace"], "automation")
        self.assertIs(account["automountServiceAccountToken"], False)
        self.assertFalse(account.get("secrets"))
        self.assertFalse(account.get("imagePullSecrets"))

        statefulset = by_kind_name["StatefulSet", "n8n-postgres"]
        pod = statefulset["spec"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], "n8n-postgres")
        self.assertIs(pod["automountServiceAccountToken"], False)
        self.assertFalse(any(item["kind"] in (
            "Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding")
            for item in resources))

        self.assertEqual(statefulset["spec"]["volumeClaimTemplates"][0]["spec"], {
            "accessModes": ["ReadWriteOnce"],
            "storageClassName": "nfs-default",
            "resources": {"requests": {"storage": "20Gi"}},
        })
        pvc = by_kind_name["PersistentVolumeClaim", "data-n8n-postgres-0"]
        self.assertEqual(pvc["spec"]["storageClassName"], "nfs-default")
        self.assertEqual(pvc["spec"]["resources"]["requests"]["storage"], "20Gi")
        self.assertEqual(pvc["metadata"]["annotations"][
            "argocd.argoproj.io/sync-options"], "Prune=false")

        network = by_kind_name["NetworkPolicy", "n8n-postgres"]
        self.assertEqual(network["spec"], {
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": "n8n-postgres"}},
            "policyTypes": ["Ingress", "Egress"],
        })
        selector = network["spec"]["podSelector"]
        cilium = by_kind_name["CiliumNetworkPolicy", "n8n-postgres-ambient"]
        self.assertEqual(cilium["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "n8n-postgres",
                "io.cilium.k8s.policy.serviceaccount": "n8n-postgres",
            }},
            "ingress": [{
                "fromEndpoints": [{"matchLabels": {
                    "app.kubernetes.io/name": "n8n",
                    "io.cilium.k8s.policy.serviceaccount": "n8n",
                    "k8s:io.kubernetes.pod.namespace": "automation",
                }}],
                "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}],
            }],
        })
        peer = by_kind_name["PeerAuthentication", "n8n-postgres-strict-mtls"]
        self.assertEqual(peer["spec"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        auth = by_kind_name["AuthorizationPolicy", "n8n-postgres-allow-n8n"]
        self.assertEqual(auth["spec"], {
            "selector": selector,
            "action": "ALLOW",
            "rules": [{
                "from": [{"source": {"principals": ["cluster.local/ns/automation/sa/n8n"]}}],
                "to": [{"operation": {"ports": ["5432"]}}],
            }],
        })
        service = by_kind_name["Service", "n8n-postgres"]
        self.assertEqual(service["spec"]["selector"], {
            "app.kubernetes.io/name": "n8n-postgres"})

    def test_policy_bot_runtime_digest_gate_and_proxy_reader(self):
        app = APPS / "policy-bot"
        command = ["helm", "template", "policy-bot", str(app), "--namespace", "automation"]
        mirror = "harbor.stinkyboi.com/mirror/docker.io/palantirtechnologies/policy-bot"
        proxy = "harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot"
        digest = "@sha256:" + "1" * 64
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "policy-bot.yaml"
            manifest.write_text(subprocess.check_output(command, text=True))
            unseeded = [item for item in documents(manifest) if item]
            self.assertFalse(any(item["kind"] == "Deployment" for item in unseeded))
            self.assertTrue(any(item["kind"] == "Service" for item in unseeded))

            pod_specs = []
            for image, reader in ((mirror + ":1.0.0" + digest, None),
                                  (proxy + ":latest" + digest, "harbor-proxy-dockerhub-pull")):
                manifest.write_text(subprocess.check_output(
                    [*command, "--set-string", f"image.ref={image}"], text=True))
                seeded = [item for item in documents(manifest) if item]
                self.assertEqual(unseeded, [item for item in seeded if item["kind"] != "Deployment"])
                deployment, = [item for item in seeded if item["kind"] == "Deployment"]
                self.assertNotIn("argocd.argoproj.io/sync-options", deployment["metadata"]["annotations"])
                pod = deployment["spec"]["template"]["spec"]
                self.assertEqual(pod["containers"][0].pop("image"), image)
                self.assertEqual(pod.pop("imagePullSecrets", None),
                                 [{"name": reader}] if reader else None)
                pod_specs.append(pod)
            self.assertEqual(*pod_specs)

        for image in (proxy + ":latest", proxy + ":snapshot" + digest, mirror + ":latest" + digest,
                      "docker.io/palantirtechnologies/policy-bot" + digest):
            denied = subprocess.run([*command, "--set-string", f"image.ref={image}"],
                                    text=True, capture_output=True, check=False)
            self.assertNotEqual(denied.returncode, 0, image)
            self.assertIn("image.ref must be an immutable Policy Bot image", denied.stderr)

    @staticmethod
    def policy_bot_resources():
        image = "harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot:latest@sha256:" + "0" * 64
        rendered = subprocess.check_output([
            "helm", "template", "policy-bot", str(APPS / "policy-bot"), "--namespace", "automation",
            "--set-string", f"image.ref={image}",
        ])
        return json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[select(. != null)]", "-"],
                                                  input=rendered))

    def test_policy_bot_identity_has_exact_clients_port_and_strict_mtls(self):
        resources = self.policy_bot_resources()
        policy, = [item for item in resources if item["kind"] == "NetworkPolicy"]
        self.assertEqual(policy["spec"]["podSelector"], {
            "matchLabels": {"app.kubernetes.io/name": "policy-bot"},
        })
        probe_grants = [(source, rule["ports"]) for rule in policy["spec"]["ingress"]
                        for source in rule.get("from", []) if "ipBlock" in source]
        self.assertEqual(probe_grants, [
            ({"ipBlock": {"cidr": "169.254.7.127/32"}}, [{"protocol": "TCP", "port": 8080}]),
        ])
        self.assertEqual(policy_bot_identity_errors(resources), [])

        mutations = []
        default_identity = copy.deepcopy(resources)
        next(item for item in default_identity if item.get("kind") == "Deployment"
             and item.get("metadata", {}).get("name") == "policy-bot")[
                 "spec"]["template"]["spec"]["serviceAccountName"] = "default"
        mutations.append(default_identity)
        token_mounted = copy.deepcopy(resources)
        next(item for item in token_mounted if item.get("kind") == "ServiceAccount"
             and item.get("metadata", {}).get("name") == "policy-bot")[
                 "automountServiceAccountToken"] = True
        mutations.append(token_mounted)
        broad_clients = copy.deepcopy(resources)
        next(item for item in broad_clients if item.get("kind") == "AuthorizationPolicy")[
            "spec"]["rules"][0].pop("from")
        mutations.append(broad_clients)
        broad_port = copy.deepcopy(resources)
        next(item for item in broad_port if item.get("kind") == "AuthorizationPolicy")[
            "spec"]["rules"][0].pop("to")
        mutations.append(broad_port)
        permissive_mtls = copy.deepcopy(resources)
        next(item for item in permissive_mtls if item.get("kind") == "PeerAuthentication")[
            "spec"]["mtls"]["mode"] = "PERMISSIVE"
        mutations.append(permissive_mtls)
        for changed in mutations:
            with self.subTest(resources=changed):
                self.assertTrue(policy_bot_identity_errors(changed))

    def test_immich_ambient_data_and_backup_peers(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "immich")])
        objects = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))

        def specs(kind):
            return {o["metadata"]["name"]: o["spec"] for o in objects if o["kind"] == kind}

        def peer(name):
            return {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "traefik" if name == "traefik" else "immich",
                "app.kubernetes.io/name": name,
                "io.cilium.k8s.policy.serviceaccount": name,
            }}

        def ports(number):
            return [{"ports": [{"port": str(number), "protocol": "TCP"}]}]

        def tunnel(direction, *names):
            return {direction + "Endpoints": [peer(name) for name in names], "toPorts": ports(15008)}

        dns = {"toEndpoints": [{"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
            "io.cilium.k8s.policy.serviceaccount": "coredns",
        }}], "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")]}]}
        web, pg, valkey, backup = "immich", "immich-postgres", "immich-valkey", "immich-backup"
        self.assertEqual(specs("NetworkPolicy"), {"immich-ingress": {
            "podSelector": {}, "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": []}})
        self.assertEqual(specs("PeerAuthentication"), {"immich-strict": {"mtls": {"mode": "STRICT"}}})
        self.assertEqual(specs("CiliumNetworkPolicy"), {
            web: {"endpointSelector": peer(web),
                  "ingress": [tunnel("from", "traefik"),
                              {"fromCIDR": ["169.254.7.127/32"], "toPorts": ports(2283)}],
                  "egress": [dns, tunnel("to", pg, valkey)]},
            pg: {"endpointSelector": peer(pg), "ingress": [tunnel("from", web, backup)]},
            valkey: {"endpointSelector": peer(valkey), "ingress": [tunnel("from", web)]},
            backup: {"endpointSelector": peer(backup), "egress": [dns, tunnel("to", pg)]},
        })
        templates = [v["template"] for k in ("Deployment", "StatefulSet") for v in specs(k).values()]
        templates.append(specs("CronJob")["immich-postgres-backup"]["jobTemplate"]["spec"]["template"])
        self.assertEqual({t["metadata"]["labels"]["app.kubernetes.io/name"]: t["spec"]["serviceAccountName"]
                          for t in templates}, {name: name for name in (web, pg, valkey, backup)})
        auth = specs("AuthorizationPolicy")
        self.assertEqual(auth.pop("immich-default-deny"), {})
        for target, port, callers in ((web, 2283, ["traefik"]), (pg, 5432, [web, backup]), (valkey, 6379, [web])):
            principals = [f"cluster.local/ns/{'traefik' if c == 'traefik' else 'immich'}/sa/{c}" for c in callers]
            self.assertEqual(auth.pop("immich-ingress" if target == web else target), {
                "selector": {"matchLabels": {"app.kubernetes.io/name": target}}, "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": principals}}],
                           "to": [{"operation": {"ports": [str(port)]}}]}],
            })
        self.assertEqual(auth, {})

    def test_affine_ambient_probe_is_limited_to_the_health_port(self):
        spec = policy("affine", "affine-server")
        self.assertEqual(spec["podSelector"], {"matchLabels": {
            "app.kubernetes.io/name": "affine",
            "app.kubernetes.io/component": "server",
        }})
        grants = [(source, rule["ports"]) for rule in spec["ingress"]
                  for source in rule.get("from", []) if "ipBlock" in source]
        self.assertEqual(grants, [
            ({"ipBlock": {"cidr": "169.254.7.127/32"}}, [{"protocol": "TCP", "port": 3010}]),
        ])

    def test_paused_nofx_stages_only_declared_network_paths(self):
        def rendered(path):
            manifest = subprocess.check_output(["kubectl", "kustomize", str(APPS / path)])
            items = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=manifest))
            return {(item["kind"], item["metadata"].get("namespace"), item["metadata"]["name"]): item["spec"]
                    for item in items if "spec" in item}

        def endpoint(namespace, service_account, app=None, **labels):
            return {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": namespace,
                "io.cilium.k8s.policy.serviceaccount": service_account,
                **({"k8s:app.kubernetes.io/name": app} if app else {}),
                **labels,
            }}

        def transport(direction, peers, port="15008"):
            return {direction + "Endpoints": peers, "toPorts": [{"ports": [{"port": port, "protocol": "TCP"}]}]}

        def dns(*names):
            return {"toEndpoints": [endpoint("kube-system", "coredns", **{"k8s:k8s-app": "kube-dns"})],
                    "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                                 "rules": {"dns": [{"matchName": name} for name in names]}}]}

        def local_selector(peer):
            return {"matchLabels": {
                key: value for key, value in peer["matchLabels"].items()
                if key != "k8s:io.kubernetes.pod.namespace"}}

        frontend = endpoint("nofx", "nofx-frontend", "nofx", **{"k8s:app.kubernetes.io/component": "frontend"})
        backend = endpoint("nofx", "nofx", "nofx", **{"k8s:app.kubernetes.io/component": "backend"})
        traefik = endpoint("traefik", "traefik", "traefik", **{"k8s:app.kubernetes.io/instance": "traefik"})
        gateway = endpoint("istio-system", "istio-ingressgateway", **{"k8s:istio": "ingressgateway"})
        kuma = endpoint("monitoring", "uptime-kuma", "uptime-kuma")
        litellm = endpoint("ai", "litellm", "litellm")

        active = rendered("nofx")
        staged = rendered("nofx-staged-network")
        self.assertEqual({key for key in active if key[0] == "NetworkPolicy"}, {
            ("NetworkPolicy", "nofx", name)
            for name in ("nofx-frontend", "nofx-backend", "uptime-kuma-80", "uptime-kuma-8080")})
        self.assertFalse(any(key[0] == "CiliumNetworkPolicy" for key in active))
        self.assertFalse(any(key[0] == "NetworkPolicy" for key in staged))
        unchanged = {key: spec for key, spec in active.items() if key[0] != "NetworkPolicy"}
        backend_pod = unchanged["Deployment", "nofx", "nofx-backend"]["template"]["spec"]
        self.assertNotIn("dnsConfig", backend_pod)
        backend_pod["dnsConfig"] = {"options": [{"name": "ndots", "value": "1"}]}
        self.assertEqual({key: spec for key, spec in staged.items() if key[0] != "CiliumNetworkPolicy"}, unchanged)
        self.assertEqual(staged["ResourceQuota", "nofx", "nofx-maintenance"]["hard"]["pods"], "0")
        for name, workload in (("nofx-frontend", frontend), ("nofx-backend", backend)):
            deployment = staged["Deployment", "nofx", name]
            self.assertEqual(deployment["replicas"], 0)
            self.assertEqual(deployment["template"]["spec"]["serviceAccountName"],
                             workload["matchLabels"]["io.cilium.k8s.policy.serviceaccount"])

        expected = {
            ("CiliumNetworkPolicy", "nofx", "nofx-frontend"): {
                "endpointSelector": local_selector(frontend),
                "ingress": [transport("from", [traefik, gateway, kuma])],
                "egress": [dns("nofx.nofx.svc.cluster.local"), transport("to", [backend])],
            },
            ("CiliumNetworkPolicy", "nofx", "nofx-backend"): {
                "endpointSelector": local_selector(backend),
                "ingress": [transport("from", [frontend, kuma]),
                            {"fromCIDR": ["169.254.7.127/32"],
                             "toPorts": [{"ports": [{"port": "8080", "protocol": "TCP"}]}]}],
                "egress": [dns("litellm.ai.svc.cluster.local", "us.okx.com"), transport("to", [litellm]),
                           {"toFQDNs": [{"matchName": "us.okx.com"}],
                            "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}]}],
            },
        }
        for namespace, sender in (("traefik", traefik), ("istio-system", gateway)):
            expected["CiliumNetworkPolicy", namespace, "nofx-frontend-egress"] = {
                "endpointSelector": local_selector(sender), "enableDefaultDeny": {"egress": False},
                "egress": [transport("to", [frontend])],
            }
        self.assertEqual({key: spec for key, spec in staged.items() if key[0] == "CiliumNetworkPolicy"}, expected)

        mesh = {key[2]: value for key, value in staged.items() if key[0] == "AuthorizationPolicy"}
        self.assertEqual(staged["PeerAuthentication", "nofx", "nofx-strict-mtls"]["mtls"], {"mode": "STRICT"})
        for name, port, principals in (
            ("nofx-frontend-allow-required-clients", "80", [("istio-system", "istio-ingressgateway"),
                                                          ("traefik", "traefik")]),
            ("nofx-backend-allow-frontend", "8080", [("nofx", "nofx-frontend")]),
            ("uptime-kuma-80", "80", [("monitoring", "uptime-kuma")]),
            ("uptime-kuma-8080", "8080", [("monitoring", "uptime-kuma")]),
        ):
            self.assertEqual(mesh[name]["action"], "ALLOW")
            self.assertEqual(mesh[name]["rules"], [{
                "from": [{"source": {"principals": [f"cluster.local/ns/{ns}/sa/{sa}" for ns, sa in principals]}}],
                "to": [{"operation": {"ports": [port]}}],
            }])

        kuma_egress = policy("uptime-kuma", "uptime-kuma")["egress"]
        for component, port in (("frontend", 80), ("backend", 8080)):
            self.assertIn({
                "to": [peer("nofx", {"app.kubernetes.io/name": "nofx", "app.kubernetes.io/component": component})],
                "ports": [{"port": value, "protocol": "TCP"} for value in (port, 15008)],
            }, kuma_egress)
        litellm_network = next(item["spec"] for item in documents(APPS / "litellm/server-networkpolicy.yaml")
                               if item["kind"] == "CiliumNetworkPolicy")
        self.assertIn(endpoint("nofx", "nofx"), litellm_network["ingress"][0]["fromEndpoints"])
        self.assertEqual(litellm_network["ingress"][0]["toPorts"], [{"ports": [{"port": "15008", "protocol": "TCP"}]}])
        litellm_auth = next(item["spec"] for item in documents(APPS / "litellm/authorizationpolicy.yaml")
                            if item["metadata"]["name"] == "litellm-allow-required-clients")
        self.assertIn("cluster.local/ns/nofx/sa/nofx", litellm_auth["rules"][0]["from"][0]["source"]["principals"])
        self.assertEqual(litellm_auth["rules"][0]["to"], [{"operation": {"ports": ["4000"]}}])

    def test_paused_media_reconcile_hooks_stage_only_named_ambient_peers(self):
        def endpoint(name):
            return {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "media",
                "app.kubernetes.io/name": name,
                "io.cilium.k8s.policy.serviceaccount": name,
            }}

        def tunnel(direction, targets):
            return {direction + "Endpoints": [endpoint(t) for t in targets],
                    "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]}

        dns = {"toEndpoints": [{"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
            "io.cilium.k8s.policy.serviceaccount": "coredns",
        }}], "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")]}]}
        for app, targets in {
            "bazarr": {"bazarr": 6767, "sonarr": 8989, "radarr": 7878},
            "cleanuparr": {"cleanuparr": 11011, "media-postgres": 5432},
            "maintainerr": {"maintainerr": 6246},
        }.items():
            with self.subTest(app=app):
                name = app + "-reconcile"
                job, = documents(APPS / app / "reconcile-job.yaml")
                self.assertEqual((job["kind"], job["metadata"]["name"], job["metadata"]["namespace"]),
                                 ("Job", name, "media"))
                self.assertEqual(job["metadata"]["annotations"]["argocd.argoproj.io/hook"], "PostSync")
                template = job["spec"]["template"]
                self.assertEqual(template["metadata"]["labels"]["app.kubernetes.io/name"], name)
                self.assertEqual(template["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")
                self.assertEqual(template["spec"]["serviceAccountName"], name)
                self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                sa, *policies = documents(APPS / app / "reconcile-access.yaml")
                self.assertEqual(sa, {"apiVersion": "v1", "kind": "ServiceAccount",
                                      "metadata": {"name": name, "namespace": "media"},
                                      "automountServiceAccountToken": False})
                expected = {("CiliumNetworkPolicy", name): {
                    "endpointSelector": endpoint(name), "egress": [dns, tunnel("to", targets)]}}
                for target, port in targets.items():
                    grant = name + "-to-" + target
                    expected["CiliumNetworkPolicy", grant] = {
                        "endpointSelector": endpoint(target), "ingress": [tunnel("from", [name])]}
                    expected["AuthorizationPolicy", grant] = {
                        "selector": {"matchLabels": {"app.kubernetes.io/name": target}}, "action": "ALLOW",
                        "rules": [{"from": [{"source": {"principals": ["cluster.local/ns/media/sa/" + name]}}],
                                   "to": [{"operation": {"ports": [str(port)]}}]}]}
                for obj in policies:
                    self.assertEqual(obj["metadata"]["namespace"], "media")
                    self.assertEqual(set(obj), {"apiVersion", "kind", "metadata", "spec"})
                    self.assertEqual(obj["spec"], expected.pop((obj["kind"], obj["metadata"]["name"])))
                self.assertFalse(expected)
                self.assertEqual(policy(app, name), {"podSelector": {"matchLabels": {
                    "app.kubernetes.io/name": name}}, "policyTypes": ["Ingress"]})
                rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / app)])
                active = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
                self.assertEqual([(o["kind"], o["metadata"]["name"]) for o in active
                                  if o["metadata"]["name"].startswith(name)], [("NetworkPolicy", name)])
                self.assertEqual(documents(APPS / app / "values.yaml")[0]["controllers"][app]["replicas"], 0)

    def test_media_storage_jobs_have_dedicated_tokenless_identities_and_policies(self):
        jobs_by_app = {
            "radarr": (("CronJob", "radarr-config-backup"), ("Job", "media-movies-directories")),
            "sonarr": (("CronJob", "sonarr-config-backup"), ("Job", "media-tv-directories")),
            "deluge": (
                ("CronJob", "deluge-config-backup"),
                ("CronJob", "deluge-config-restore-verification"),
                ("Job", "media-downloads-directories"),
            ),
        }
        for app, jobs in jobs_by_app.items():
            with self.subTest(app=app):
                rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / app)])
                resources = json.loads(subprocess.check_output(
                    ["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
                by_type_name = {(item["kind"], item["metadata"]["name"]): item for item in resources}
                api_groups = {item["apiVersion"].partition("/")[0] for item in resources}
                self.assertNotIn("rbac.authorization.k8s.io", api_groups)
                for kind, name in jobs:
                    with self.subTest(kind=kind, name=name):
                        account = by_type_name["ServiceAccount", name]
                        workload = by_type_name[kind, name]
                        network = by_type_name["NetworkPolicy", name]
                        for item in (account, workload, network):
                            self.assertEqual(item["metadata"]["namespace"], "media")
                        self.assertIs(account["automountServiceAccountToken"], False)
                        self.assertFalse(account.get("imagePullSecrets"))
                        self.assertFalse(account.get("secrets"))
                        wave = "argocd.argoproj.io/sync-wave"
                        self.assertLess(int(account["metadata"]["annotations"][wave]),
                                        int(workload["metadata"]["annotations"][wave]))
                        self.assertLess(int(network["metadata"]["annotations"][wave]),
                                        int(workload["metadata"]["annotations"][wave]))
                        template_spec = workload["spec"]
                        if kind == "CronJob":
                            template_spec = template_spec["jobTemplate"]["spec"]
                        template = template_spec["template"]
                        self.assertEqual(template["spec"]["serviceAccountName"], name)
                        self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                        readers = [{"name": "harbor-proxy-dockerhub-pull"}]
                        if name == "deluge-config-restore-verification":
                            readers.append({"name": "harbor-proxy-ghcr-pull"})
                        self.assertEqual(template["spec"]["imagePullSecrets"], readers)
                        labels = {"app.kubernetes.io/name": name}
                        if name != "deluge-config-restore-verification":
                            labels["app.kubernetes.io/part-of"] = "homelab-media"
                        selector = {"matchLabels": labels}
                        self.assertEqual(network["spec"], {
                            "podSelector": selector, "policyTypes": ["Ingress", "Egress"],
                        })
                        self.assertTrue(inventory.selector_matches(selector, template["metadata"]["labels"]))

    def test_uptime_kuma_ambient_probe_is_limited_to_the_health_port(self):
        spec = policy("uptime-kuma", "uptime-kuma")
        self.assertEqual(spec["podSelector"], {"matchLabels": {
            "app.kubernetes.io/name": "uptime-kuma",
        }})
        grants = [(source, rule["ports"]) for rule in spec["ingress"]
                  for source in rule.get("from", []) if "ipBlock" in source]
        self.assertEqual(grants, [
            ({"ipBlock": {"cidr": "169.254.7.127/32"}}, [{"protocol": "TCP", "port": 3001}]),
        ])

    def test_grafana_egress_matches_configured_clients_and_provisioning(self):
        raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / "grafana")])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        policy, = [item for item in docs if item["kind"] == "CiliumNetworkPolicy"
                   and item["metadata"]["name"] == "grafana-egress"]
        self.assertEqual(policy["metadata"]["namespace"], "monitoring")
        service_account = "io.cilium.k8s.policy.serviceaccount"
        prometheus = "prometheus-kube-prometheus-prometheus"
        alertmanager = "prometheus-kube-prometheus-alertmanager"

        def endpoint(namespace, account, labels):
            return {"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": namespace, service_account: account, **labels,
            }}

        def tcp(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "grafana", "app.kubernetes.io/instance": "grafana",
                service_account: "grafana",
            }},
            "enableDefaultDeny": {"egress": True},
            "egress": [
                {"toEndpoints": [endpoint("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"})],
                 "toPorts": [{"ports": [{"port": "53", "protocol": "UDP"},
                                        {"port": "53", "protocol": "TCP"}],
                              "rules": {"dns": [{"matchPattern": "*"}]}}]},
                {"toEndpoints": [
                    endpoint("monitoring", prometheus, {
                        "app.kubernetes.io/name": "prometheus", "operator.prometheus.io/name": prometheus,
                    }),
                    endpoint("monitoring", alertmanager, {
                        "app.kubernetes.io/name": "alertmanager", "alertmanager": alertmanager,
                    }),
                ], "toPorts": tcp(15008)},
                {"toFQDNs": [{"matchName": host} for host in (
                    "api.github.com", "login.microsoftonline.com", "grafana.com", "storage.googleapis.com",
                )], "toPorts": tcp(443)},
            ],
        })
        values, = documents(APPS / "grafana/values.yaml")
        self.assertIs(values["automountServiceAccountToken"], False)
        self.assertIs(values["grafana.ini"]["auth.azuread"]["allow_assign_grafana_admin"], False)
        datasources = {item["uid"]: item for item in values["datasources"]["datasources.yaml"]["datasources"]}
        self.assertEqual(datasources["prometheus"]["url"], f"http://{prometheus}.monitoring:9090")
        self.assertEqual(datasources["alertmanager"]["url"], f"http://{alertmanager}.monitoring:9093")
        self.assertEqual(datasources["github"]["jsonData"]["allowedHosts"], ["https://api.github.com"])
        receivers = [receiver for point in values["alerting"]["contactpoints.yaml"]["contactPoints"]
                     for receiver in point["receivers"]]
        contact, = [receiver for receiver in receivers if receiver["type"] == "prometheus-alertmanager"]
        self.assertEqual(contact["settings"]["url"], datasources["alertmanager"]["url"])

    def test_monitoring_listeners_match_tunnel_identities_and_application_ports(self):
        traefik = ("traefik", "traefik")
        for name, port, clients in [
            ("grafana", 3000, [("ai", "openclaw"), ("istio-system", "istio-ingressgateway"),
                               traefik, ("monitoring", "prometheus-kube-prometheus-prometheus")]),
            ("uptime-kuma", 3001, [traefik]),
        ]:
            with self.subTest(app=name):
                raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / name)])
                docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
                specs = {o["kind"]: o["spec"] for o in docs if o["metadata"].get("namespace") == "monitoring"
                         and o["kind"] in ("CiliumNetworkPolicy", "PeerAuthentication", "AuthorizationPolicy",
                                           "NetworkPolicy") and o["metadata"]["name"] in
                         (name, name + "-strict-mtls", "grafana-allow-required-clients")}
                labels = {"app.kubernetes.io/name": name}
                selector = {"matchLabels": labels}
                probe = specs["NetworkPolicy"]
                self.assertEqual(probe["podSelector"], selector)
                self.assertIn("Ingress", probe["policyTypes"])
                self.assertEqual(probe["ingress"], [{
                    "from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                    "ports": [{"protocol": "TCP", "port": port}],
                }])
                self.assertEqual(specs["PeerAuthentication"], {"selector": selector, "mtls": {"mode": "STRICT"}})
                self.assertEqual(specs["AuthorizationPolicy"], {
                    "selector": selector, "action": "ALLOW", "rules": [{
                        "from": [{"source": {"principals": [f"cluster.local/ns/{ns}/sa/{sa}" for ns, sa in clients]}}],
                        "to": [{"operation": {"ports": [str(port)]}}],
                    }],
                })
                account = "io.cilium.k8s.policy.serviceaccount"
                cilium = specs["CiliumNetworkPolicy"]
                self.assertEqual(cilium["endpointSelector"], {"matchLabels": {**labels, account: name}})
                ingress, = cilium["ingress"]
                self.assertEqual(set(ingress), {"fromEndpoints", "toPorts"})
                self.assertCountEqual(ingress["fromEndpoints"], [
                    {"matchLabels": {"k8s:io.kubernetes.pod.namespace": ns, account: sa}} for ns, sa in clients
                ])
                self.assertEqual(ingress["toPorts"], [{"ports": [{"port": "15008", "protocol": "TCP"}]}])

    def test_storage_mesh_denies_inbound_and_preserves_only_controller_egress(self):
        platform = ROOT / "clusters/homelab/platform/storage"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(platform)])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        for ns, controller in (("storage", "nfs-subdir-external-provisioner"),
                               ("cordium-storage", "cordium-local-path-provisioner")):
            with self.subTest(namespace=ns):
                namespace, = [obj for obj in resources if obj["kind"] == "Namespace"
                              and obj["metadata"]["name"] == ns]
                self.assertEqual(namespace["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")
                scoped = [obj for obj in resources if obj["metadata"].get("namespace") == ns]
                for kind, spec in (
                    ("PeerAuthentication", {"mtls": {"mode": "STRICT"}}),
                    ("AuthorizationPolicy", {"action": "DENY", "rules": [{}]}),
                ):
                    self.assertEqual([obj["spec"] for obj in scoped if obj["kind"] == kind], [spec])
                policies = [obj["spec"] for obj in scoped if obj["kind"] == "NetworkPolicy"]
                self.assertIn({"podSelector": {}, "policyTypes": ["Ingress", "Egress"]}, policies)
                self.assertFalse(any(p.get("ingress") or p.get("egress") for p in policies))
                grant, = [obj["spec"] for obj in scoped if obj["kind"] == "CiliumNetworkPolicy"]
                labels = grant["endpointSelector"]["matchLabels"]
                self.assertEqual(labels["io.cilium.k8s.policy.serviceaccount"], controller)
                self.assertNotIn("ingress", grant)
                self.assertEqual(grant["egress"], [{"toEntities": ["kube-apiserver"],
                                 "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}]}])

    def test_nfs_provisioner_uses_only_the_translated_api(self):
        platform = ROOT / "clusters/homelab/platform/storage"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(platform)])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        name = "nfs-subdir-external-provisioner"
        specs = {(obj["kind"], obj["metadata"]["name"]): obj["spec"] for obj in resources
                 if obj["metadata"].get("namespace") == "storage" and obj["kind"] in
                 ("NetworkPolicy", "CiliumNetworkPolicy")}
        labels = {"app": name, "release": name}
        self.assertEqual(specs["NetworkPolicy", name], {
            "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
            "ingress": [], "egress": [],
        })
        self.assertEqual(specs["CiliumNetworkPolicy", name + "-api"], {
            "endpointSelector": {"matchLabels": {**labels, "io.cilium.k8s.policy.serviceaccount": name}},
            "egress": [{"toEntities": ["kube-apiserver"],
                        "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}]}],
        })

    def test_cordium_local_path_provisioner_uses_only_the_translated_api(self):
        platform = ROOT / "clusters/homelab/platform/storage"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(platform)])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        self.assert_local_path_provisioner_policy(resources, "cordium-storage", "cordium")

    def assert_local_path_provisioner_policy(self, resources, namespace, owner):
        instance = f"{owner}-local-path-provisioner"
        helper = f"{owner}-local-path-helper"
        account, = [obj for obj in resources if obj["kind"] == "ServiceAccount"
                    and obj["metadata"]["name"] == helper and obj["metadata"]["namespace"] == namespace]
        self.assertIs(account["automountServiceAccountToken"], False)
        app, = [obj for obj in resources if obj["kind"] == "Application"
                and obj["metadata"]["name"] == instance]
        values = nested_yaml(app["spec"]["source"]["helm"]["values"])
        self.assertEqual(values["extraArgs"], [f"--service-account-name={helper}"])
        self.assertFalse(any(subject.get("name") == helper for obj in resources
                             if obj["kind"] in ("RoleBinding", "ClusterRoleBinding")
                             for subject in obj.get("subjects", [])))
        labels = {"app.kubernetes.io/name": "local-path-provisioner",
                  "app.kubernetes.io/instance": instance}
        specs = {(obj["kind"], obj["metadata"]["name"]): obj["spec"] for obj in resources
                 if obj["metadata"].get("namespace") == namespace and obj["kind"] in
                 ("NetworkPolicy", "CiliumNetworkPolicy")}
        self.assertEqual(specs["NetworkPolicy", instance], {
            "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
            "ingress": [], "egress": [],
        })
        self.assertEqual(specs["CiliumNetworkPolicy", instance + "-api"], {
            "endpointSelector": {"matchLabels": {
                **labels, "io.cilium.k8s.policy.serviceaccount": instance,
            }},
            "egress": [{"toEntities": ["kube-apiserver"],
                        "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}]}],
        })

        grants = specs["CiliumNetworkPolicy", instance + "-api"]["endpointSelector"]
        for identity in (instance, helper):
            target = {**labels, "io.cilium.k8s.policy.serviceaccount": identity}
            self.assertTrue(inventory.selector_matches(specs["NetworkPolicy", instance]["podSelector"], target))
            self.assertEqual(inventory.selector_matches(grants, target), identity == instance)

    def test_agentbox_storage_policy_isolated_to_its_controller_namespace(self):
        foundation = APPS / "agentbox-foundation"
        rendered = subprocess.check_output(["kubectl", "kustomize", str(foundation)])
        foundation_resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        applications = {item["metadata"]["name"]: item for item in foundation_resources
                        if item["kind"] == "Application"}

        cilium_app = applications["agentbox-storage-api-policy"]
        self.assertEqual(cilium_app["spec"]["destination"], {
            "server": "https://kubernetes.default.svc", "namespace": "agentbox-storage",
        })
        self.assertEqual(cilium_app["spec"]["source"]["repoURL"],
                         "https://github.com/Stuhlmuller/homelab.git")
        self.assertEqual(cilium_app["spec"]["source"]["targetRevision"], "main")
        self.assertEqual(cilium_app["spec"]["syncPolicy"]["automated"], {
            "enabled": False, "prune": False, "selfHeal": False,
        })
        self.assertEqual(cilium_app["spec"]["project"], "agentbox-storage-policy")
        self.assertEqual(cilium_app["spec"]["source"]["path"],
                         "clusters/homelab/apps/agentbox-storage-cilium")

        project = documents(ROOT / "clusters/homelab/argocd/self-management/"
                            "agentbox-storage-policy-appproject.yaml")[0]
        self_management = (ROOT / "clusters/homelab/argocd/self-management/kustomization.yaml").read_text()
        self.assertIn("agentbox-storage-policy-appproject.yaml", self_management)
        self.assertEqual(project["spec"]["sourceRepos"],
                         ["https://github.com/Stuhlmuller/homelab.git"])
        self.assertEqual(project["spec"]["destinations"], [{
            "server": "https://kubernetes.default.svc", "namespace": "agentbox-storage",
        }])
        self.assertEqual(project["spec"]["clusterResourceWhitelist"], [])
        self.assertEqual(project["spec"]["namespaceResourceWhitelist"], [
            {"group": "cilium.io", "kind": "CiliumNetworkPolicy"},
            {"group": "security.istio.io", "kind": "PeerAuthentication"},
            {"group": "security.istio.io", "kind": "AuthorizationPolicy"},
        ])

        pilot = documents(ROOT / "clusters/homelab/argocd/self-management/"
                          "agentbox-pilot-appproject.yaml")[0]
        self.assertEqual([item["namespace"] for item in pilot["spec"]["destinations"]], [
            "agentbox-pilot-a", "agentbox-pilot-b", "agentbox-storage", "argocd",
        ])
        self.assertNotIn({"group": "cilium.io", "kind": "CiliumNetworkPolicy"},
                         pilot["spec"]["namespaceResourceWhitelist"])

        baseline = [item for item in foundation_resources
                    if item["metadata"].get("namespace") == "agentbox-storage"]
        helper, = [item for item in baseline if item["kind"] == "ServiceAccount"]
        self.assertEqual(helper["metadata"], {
            "name": "agentbox-local-path-helper", "namespace": "agentbox-storage",
        })
        self.assertIs(helper["automountServiceAccountToken"], False)
        self.assertFalse(any(subject.get("name") == helper["metadata"]["name"]
                             for item in foundation_resources
                             if item["kind"] in ("RoleBinding", "ClusterRoleBinding")
                             for subject in item.get("subjects", [])))
        network, = [item for item in baseline if item["kind"] == "NetworkPolicy"]
        labels = {"app.kubernetes.io/name": "local-path-provisioner",
                  "app.kubernetes.io/instance": "agentbox-local-path-provisioner"}
        self.assertEqual(network["spec"], {
            "podSelector": {}, "policyTypes": ["Ingress", "Egress"],
            "ingress": [], "egress": [],
        })
        storage, = [item for item in foundation_resources if item["kind"] == "Namespace"
                    and item["metadata"]["name"] == "agentbox-storage"]
        self.assertEqual(storage["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")

        cilium_path = ROOT / "clusters/homelab/apps/agentbox-storage-cilium"
        cilium_render = subprocess.check_output(["kubectl", "kustomize", str(cilium_path)])
        rendered_policies = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=cilium_render))
        self.assertCountEqual([obj["kind"] for obj in rendered_policies],
                              ["CiliumNetworkPolicy", "PeerAuthentication", "AuthorizationPolicy"])
        for obj in rendered_policies:
            self.assertEqual(obj["metadata"]["namespace"], "agentbox-storage")
        policies = {obj["kind"]: obj for obj in rendered_policies}
        self.assertEqual(policies["PeerAuthentication"]["spec"], {"mtls": {"mode": "STRICT"}})
        self.assertEqual(policies["AuthorizationPolicy"]["spec"], {"action": "DENY", "rules": [{}]})
        cilium = policies["CiliumNetworkPolicy"]
        self.assertEqual(cilium["metadata"]["namespace"], "agentbox-storage")
        self.assertEqual(cilium["spec"], {
            "endpointSelector": {"matchLabels": {
                **labels, "io.cilium.k8s.policy.serviceaccount": "agentbox-local-path-provisioner",
            }},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "egress": [{"toEntities": ["kube-apiserver"],
                        "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}]}],
        })

        controller = {**labels,
                      "io.cilium.k8s.policy.serviceaccount": "agentbox-local-path-provisioner"}
        helper_labels = {**labels,
                         "io.cilium.k8s.policy.serviceaccount": "agentbox-local-path-helper"}
        self.assertTrue(inventory.selector_matches(network["spec"]["podSelector"], controller))
        self.assertTrue(inventory.selector_matches(network["spec"]["podSelector"], helper_labels))
        self.assertTrue(inventory.selector_matches(cilium["spec"]["endpointSelector"], controller))
        self.assertFalse(inventory.selector_matches(cilium["spec"]["endpointSelector"], helper_labels))

        provisioner = applications["agentbox-local-path-provisioner"]
        values = provisioner["spec"]["source"]["helm"]["valuesObject"]
        self.assertEqual(values["extraArgs"], [
            "--service-account-name=agentbox-local-path-helper",
        ])
        cordium = documents(ROOT / "clusters/homelab/platform/storage/"
                            "cordium-local-path-provisioner-application.yaml")[0]
        self.assertEqual(provisioner["spec"]["source"]["targetRevision"],
                         cordium["spec"]["source"]["targetRevision"])

    def test_homepage_bootstrap_keeps_native_networkpolicy_default_closed(self):
        rendered = subprocess.check_output(
            ["helm", "template", "compass", str(APPS / "homepage"), "--namespace", "monitoring"], text=True)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "homepage.yaml"
            manifest.write_text(rendered)
            resources = [item for item in documents(manifest) if item is not None]
        self.assertNotIn("Deployment", [item["kind"] for item in resources])
        network = next(item for item in resources
                       if item["kind"] == "NetworkPolicy"
                       and item["metadata"]["name"] == "homepage-ingress")
        self.assertEqual(network["spec"]["podSelector"]["matchLabels"], {
            "app.kubernetes.io/name": "homepage",
            "app.kubernetes.io/instance": "compass",
        })
        self.assertEqual(network["spec"]["policyTypes"], ["Ingress", "Egress"])
        self.assertEqual(network["spec"]["ingress"], [])
        self.assertEqual(network["spec"]["egress"], [])

        auth = next(item for item in resources
                    if item["kind"] == "AuthorizationPolicy"
                    and item["metadata"]["name"] == "homepage-allow-required-clients")
        self.assertEqual(auth["spec"]["selector"]["matchLabels"], {
            "app.kubernetes.io/name": "homepage",
            "app.kubernetes.io/instance": "compass",
        })
        self.assertEqual(auth["spec"]["rules"], [{
            "from": [{"source": {"principals": [
                "cluster.local/ns/istio-system/sa/istio-ingressgateway",
                "cluster.local/ns/traefik/sa/traefik",
            ]}}],
            "to": [{"operation": {"ports": ["3000"]}}],
        }])
        peer_auth = next(item for item in resources
                         if item["kind"] == "PeerAuthentication"
                         and item["metadata"]["name"] == "homepage-strict-mtls")
        self.assertEqual(peer_auth["spec"]["selector"]["matchLabels"],
                         auth["spec"]["selector"]["matchLabels"])
        self.assertEqual(peer_auth["spec"]["mtls"]["mode"], "STRICT")

    def test_homepage_cilium_policy_is_chart_owned_and_digest_independent(self):
        policy_file = APPS / "homepage/cilium-networkpolicy.yaml"
        self.assertTrue(policy_file.is_file())
        self.assertFalse((ROOT / "clusters/homelab/platform/cilium/homepage-policy.yaml").exists())
        expected = {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "homepage",
                "app.kubernetes.io/instance": "compass",
                "io.cilium.k8s.policy.serviceaccount": "homepage",
                "k8s:io.kubernetes.pod.namespace": "monitoring",
            }},
            "ingress": [{
                "fromEndpoints": [
                    {"matchLabels": {
                        "k8s:io.kubernetes.pod.namespace": "istio-system",
                        "io.cilium.k8s.policy.serviceaccount": "istio-ingressgateway",
                        "k8s:istio": "ingressgateway",
                    }},
                    {"matchLabels": {
                        "k8s:io.kubernetes.pod.namespace": "traefik",
                        "io.cilium.k8s.policy.serviceaccount": "traefik",
                        "app.kubernetes.io/name": "traefik",
                        "app.kubernetes.io/instance": "traefik",
                    }},
                ],
                "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}],
            }, {
                "fromCIDR": ["169.254.7.127/32"],
                "toPorts": [{"ports": [{"port": "3000", "protocol": "TCP"}]}],
            }],
            "egress": [{
                "toEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "kube-system",
                    "io.cilium.k8s.policy.serviceaccount": "coredns",
                    "k8s:k8s-app": "kube-dns",
                }}],
                "toPorts": [{"ports": [
                    {"port": "53", "protocol": "UDP"},
                    {"port": "53", "protocol": "TCP"},
                ]}],
            }, {
                "toEntities": ["kube-apiserver"],
                "toPorts": [{"ports": [{"port": "6443", "protocol": "TCP"}]}],
            }],
            "enableDefaultDeny": {"ingress": True, "egress": True},
        }
        digest = "harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage@sha256:" + "a" * 64
        for image_ref in (None, digest):
            command = ["helm", "template", "compass", str(APPS / "homepage"),
                       "--namespace", "monitoring"]
            if image_ref:
                command.extend(["--set-string", f"image.ref={image_ref}"])
            rendered = subprocess.check_output(command, text=True)
            with tempfile.TemporaryDirectory() as directory:
                manifest = Path(directory) / "homepage.yaml"
                manifest.write_text(rendered)
                resources = [item for item in documents(manifest) if item is not None]
            cilium, = [item for item in resources
                       if item.get("kind") == "CiliumNetworkPolicy"
                       and item.get("metadata", {}).get("name") == "homepage-isolation"]
            self.assertEqual(cilium["metadata"]["namespace"], "monitoring")
            self.assertEqual(cilium["spec"], expected)
            deployments = [item for item in resources if item.get("kind") == "Deployment"]
            if image_ref:
                self.assertEqual(len(deployments), 1)
                self.assertEqual(deployments[0]["spec"]["template"]["spec"][
                    "containers"][0]["image"], image_ref)
            else:
                self.assertEqual(deployments, [])

    def test_kagent_ui_requires_traefik_identity_and_hbone(self):
        resources, policies = kagent_resources()

        # The UI and controller labels come from the separate upstream Helm source.
        chart_labels = {"app.kubernetes.io/name": "kagent", "app.kubernetes.io/instance": "kagent"}
        ui = {**chart_labels, "app.kubernetes.io/component": "ui"}
        controller = {**chart_labels, "app.kubernetes.io/component": "controller"}
        traefik = "cluster.local/ns/traefik/sa/traefik"

        self.assertEqual(policies["PeerAuthentication", "kagent-ui-strict-mtls"], {
            "selector": {"matchLabels": ui},
            "mtls": {"mode": "STRICT"},
        })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-ui-traefik"], {
            "selector": {"matchLabels": ui},
            "action": "ALLOW",
            "rules": [{
                "from": [{"source": {"principals": [traefik]}}],
                "to": [{"operation": {"ports": ["8080"]}}],
            }],
        })
        # Both mismatches must be independently denied ahead of the broader ALLOW.
        self.assertEqual(policies["AuthorizationPolicy", "kagent-ui-deny"], {
            "selector": {"matchLabels": ui},
            "action": "DENY",
            "rules": [
                {"from": [{"source": {"notPrincipals": [traefik]}}]},
                {"to": [{"operation": {"notPorts": ["8080"]}}]},
            ],
        })

        ui_network_policies = {name: spec for (kind, name), spec in policies.items()
                               if kind == "NetworkPolicy"
                               and inventory.selector_matches(spec["podSelector"], ui)}
        self.assertEqual(ui_network_policies, {"kagent-ui-traefik": {
            "podSelector": {"matchLabels": ui},
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [
                {"from": [peer("traefik", {"app.kubernetes.io/name": "traefik"})],
                 "ports": [{"protocol": "TCP", "port": 15008}]},
                {"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                 "ports": [{"protocol": "TCP", "port": 8080}]},
            ],
            "egress": [
                {"to": [{"podSelector": {"matchLabels": controller}}],
                 "ports": [{"protocol": "TCP", "port": 15008}]},
                {"to": [peer("kube-system", {"k8s-app": "kube-dns"})],
                 "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]},
            ],
        }})

        private_network = policies["NetworkPolicy", "kagent-private"]
        self.assertEqual(private_network["policyTypes"], ["Ingress", "Egress"])
        self.assertEqual(private_network["ingress"], [])
        self.assertEqual(private_network["egress"], [])
        self.assertEqual(policies["AuthorizationPolicy", "kagent-private"], {"action": "ALLOW", "rules": []})
        self.assertTrue(inventory.selector_matches(private_network["podSelector"], controller))
        self.assertTrue(inventory.selector_matches(private_network["podSelector"], {}))
        for item in resources:
            if item["kind"] != "Deployment" or item["metadata"].get("namespace") != "kagent":
                continue
            name = item["metadata"]["name"]
            labels = item["spec"]["template"]["metadata"]["labels"]
            with self.subTest(deployment=name):
                self.assertEqual(inventory.selector_matches(private_network["podSelector"], labels),
                                 name not in ("kagent-alert-adapter", "kagent-postgres"))

    def test_paused_kagent_controller_and_agents_have_paired_native_grants(self):
        resources, policies = kagent_resources()
        ac = "io.cilium.k8s.policy.serviceaccount"
        ns = "k8s:io.kubernetes.pod.namespace"
        labels = {"app.kubernetes.io/name": "kagent", "app.kubernetes.io/instance": "kagent"}
        controller = {**labels, "app.kubernetes.io/component": "controller"}
        ui = {**labels, "app.kubernetes.io/component": "ui"}
        publisher = {"app.kubernetes.io/name": "kagent-pr-publisher"}
        adapter = {"app.kubernetes.io/name": "kagent-alert-adapter"}

        def endpoint(namespace, service_account, labels):
            return {"matchLabels": {ns: namespace, ac: service_account, **labels}}

        def ports(*pairs):
            return [{"ports": [{"port": str(port), "protocol": proto} for port, proto in pairs]}]

        def mesh_rule(callers, port):
            return [{"from": [{"source": {"principals": callers}}],
                     "to": [{"operation": {"ports": [str(port)]}}]}]

        def source(service_account, labels):
            return {"matchLabels": {ac: service_account, **labels}}

        agents = {item["metadata"]["name"]: item for item in resources if item["kind"] == "Agent"}
        self.assertEqual(set(agents), {"homelab-assistant", "pr-conflict-resolver"})
        values = documents(APPS / "kagent/values.yaml")[0]
        self.assertEqual(values["controller"]["replicas"], 0)
        self.assertEqual(values["ui"]["replicas"], 0)
        identities = {
            "homelab-assistant": "kagent-homelab-assistant",
            "pr-conflict-resolver": "kagent-pr-conflict-resolver",
        }
        accounts = {item["metadata"]["name"]: item for item in resources
                    if item["kind"] == "ServiceAccount" and item["metadata"]["namespace"] == "kagent"}
        for name, agent in agents.items():
            declarative = agent["spec"]["declarative"]
            self.assertEqual(declarative["tools"], [])
            self.assertEqual(declarative["runtime"], "go")
            self.assertEqual(declarative["deployment"]["replicas"], 0)
            self.assertEqual(declarative["deployment"]["serviceAccountName"], identities[name])
            self.assertNotIn("serviceAccountConfig", declarative["deployment"])
            self.assertNotEqual(identities[name], name)
            self.assertIs(accounts[identities[name]]["automountServiceAccountToken"], False)
        fallback = values["controller"]["agentDeployment"]["serviceAccountName"]
        self.assertNotIn(fallback, identities.values())
        self.assertIs(accounts[fallback]["automountServiceAccountToken"], False)
        postgres, = [item for item in resources if item["kind"] == "Deployment"
                     and item["metadata"]["name"] == "kagent-postgres"]
        pg_pod = postgres["spec"]["template"]["spec"]
        self.assertEqual(pg_pod["serviceAccountName"], "kagent-postgres")
        self.assertEqual(postgres["spec"]["replicas"], 0)
        database, = pg_pod["containers"]
        self.assert_mirrored_source(database["image"], "docker.io/library/postgres", "proxy-dockerhub")
        self.assertIs(pg_pod["automountServiceAccountToken"], False)
        self.assertIs(accounts["kagent-postgres"]["automountServiceAccountToken"], False)

        native = {(item["metadata"]["namespace"], item["metadata"]["name"]): item["spec"]
                  for item in resources if item["kind"] == "CiliumNetworkPolicy"}
        self.assertEqual(set(native), {("kagent", name) for name in (*agents, "kagent-controller")}
                         | {("automation", "kagent-pr-publisher")})
        agent_labels = {name: {"app": "kagent", "kagent": name} for name in agents}
        hbone = ports((15008, "TCP"))
        dns = {"toEndpoints": [endpoint("kube-system", "coredns", {"k8s:k8s-app": "kube-dns"})],
               "toPorts": ports((53, "UDP"), (53, "TCP"))}
        ctr = endpoint("kagent", "kagent-controller", controller)
        authored_order = ("homelab-assistant", "pr-conflict-resolver")
        callers = [endpoint("kagent", identities[name], agent_labels[name]) for name in authored_order]
        self.assertEqual(native["kagent", "kagent-controller"], {
            "endpointSelector": source("kagent-controller", controller),
            "ingress": [
                {"fromEndpoints": [
                    endpoint("kagent", "kagent-ui", ui),
                    endpoint("kagent", "kagent-alert-adapter", adapter),
                    endpoint("automation", "kagent-pr-publisher", publisher), *callers,
                ], "toPorts": hbone},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": ports((8083, "TCP"))},
            ],
            "egress": [
                {"toEndpoints": [endpoint("kagent", "kagent-postgres", {"app.kubernetes.io/name": "kagent-postgres"}),
                                 *callers], "toPorts": hbone},
                dns, {"toEntities": ["kube-apiserver"], "toPorts": ports((6443, "TCP"))},
            ],
        })
        for name, labels in agent_labels.items():
            self.assertEqual(native["kagent", name], {
                "endpointSelector": source(identities[name], labels),
                "ingress": [{"fromEndpoints": [ctr], "toPorts": hbone},
                            {"fromCIDR": ["169.254.7.127/32"], "toPorts": ports((8080, "TCP"))}],
                "egress": [
                    {"toEndpoints": [ctr, endpoint("ai", "litellm", {"app.kubernetes.io/name": "litellm"})],
                     "toPorts": hbone}, dns,
                ],
            })
            self.assertEqual(policies["PeerAuthentication", name], {
                "selector": {"matchLabels": labels}, "mtls": {"mode": "STRICT"},
            })
            self.assertEqual(policies["AuthorizationPolicy", name], {
                "selector": {"matchLabels": labels}, "action": "ALLOW",
                "rules": mesh_rule(["cluster.local/ns/kagent/sa/kagent-controller"], 8080),
            })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-controller"], {
            "selector": {"matchLabels": controller}, "action": "ALLOW",
            "rules": mesh_rule([f"cluster.local/ns/kagent/sa/{name}"
                                for name in ("kagent-ui", "kagent-alert-adapter", *identities.values())], 8083),
        })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-pr-publisher"], {
            "selector": {"matchLabels": controller}, "action": "ALLOW",
            "rules": mesh_rule(["cluster.local/ns/automation/sa/kagent-pr-publisher"], 8083),
        })
        for item in resources:
            if item["kind"] == "Deployment":
                self.assertEqual(item["spec"]["replicas"], 0)
        pub_dns = {**dns, "toPorts": [{**dns["toPorts"][0], "rules": {"dns": [{"matchPattern": "*"}]}}]}
        self.assertEqual(native["automation", "kagent-pr-publisher"], {
            "endpointSelector": source("kagent-pr-publisher", publisher),
            "egress": [
                {"toEndpoints": [ctr], "toPorts": hbone}, pub_dns,
                {"toFQDNs": [{"matchName": "api.github.com"}, {"matchName": "github.com"}],
                 "toPorts": ports((443, "TCP"))},
            ],
        })
        legacy = [item["spec"] for item in resources if item["kind"] == "NetworkPolicy"
                  and item["metadata"]["name"] == "kagent-pr-publisher"]
        self.assertEqual(len(legacy), 2)
        self.assertFalse(any(spec.get("ingress") or spec.get("egress") for spec in legacy))

    def test_kagent_alert_adapter_requires_alertmanager_identity_and_hbone(self):
        resources, policies = kagent_resources()
        adapter = next(item for item in resources if item["kind"] == "Deployment"
                       and item["metadata"]["name"] == "kagent-alert-adapter")
        template = adapter["spec"]["template"]
        labels = template["metadata"]["labels"]
        selector = {"matchLabels": {"app.kubernetes.io/name": "kagent-alert-adapter"}}
        alertmanager = "cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-alertmanager"

        self.assertEqual(policies["PeerAuthentication", "kagent-alert-adapter-strict-mtls"], {
            "selector": selector,
            "mtls": {"mode": "STRICT"},
        })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-alert-adapter-allow"], {
            "selector": selector,
            "action": "ALLOW",
            "rules": [{
                "from": [{"source": {"principals": [alertmanager]}}],
                "to": [{"operation": {"ports": ["8080"]}}],
            }],
        })
        # A wrong principal (including a missing identity) and a wrong port
        # independently override the broader kagent-private ALLOW.
        self.assertEqual(policies["AuthorizationPolicy", "kagent-alert-adapter-deny"], {
            "selector": selector,
            "action": "DENY",
            "rules": [
                {"from": [{"source": {"notPrincipals": [alertmanager]}}]},
                {"to": [{"operation": {"notPorts": ["8080"]}}]},
            ],
        })

        adapter_network_policies = {name: spec for (kind, name), spec in policies.items()
                                    if kind == "NetworkPolicy"
                                    and inventory.selector_matches(spec["podSelector"], labels)}
        self.assertEqual(adapter_network_policies, {"kagent-alert-adapter": {
            "podSelector": selector,
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [
                {"from": [peer("monitoring", {
                    "app.kubernetes.io/name": "alertmanager",
                    "alertmanager": "prometheus-kube-prometheus-alertmanager",
                })], "ports": [{"protocol": "TCP", "port": 15008}]},
                {"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                 "ports": [{"protocol": "TCP", "port": 8080}]},
            ],
            "egress": [
                {"to": [{"podSelector": {"matchLabels": {
                    "app.kubernetes.io/name": "kagent",
                    "app.kubernetes.io/instance": "kagent",
                    "app.kubernetes.io/component": "controller",
                }}}], "ports": [{"protocol": "TCP", "port": 15008}]},
                {"to": [peer("kube-system", {"k8s-app": "kube-dns"})],
                 "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]},
            ],
        }})

    def test_kagent_postgres_requires_controller_identity_and_hbone(self):
        resources, policies = kagent_resources()
        postgres = next(item for item in resources if item["kind"] == "Deployment"
                        and item["metadata"]["name"] == "kagent-postgres")
        labels = postgres["spec"]["template"]["metadata"]["labels"]
        postgres_selector = {"matchLabels": {"app.kubernetes.io/name": "kagent-postgres"}}
        self.assertEqual(policies["PeerAuthentication", "kagent-postgres-strict-mtls"], {
            "selector": postgres_selector,
            "mtls": {"mode": "STRICT"},
        })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-postgres-allow"], {
            "selector": postgres_selector,
            "action": "ALLOW",
            "rules": [{
                "from": [{"source": {"principals": ["cluster.local/ns/kagent/sa/kagent-controller"]}}],
                "to": [{"operation": {"ports": ["5432"]}}],
            }],
        })
        self.assertEqual(policies["AuthorizationPolicy", "kagent-postgres-deny"], {
            "selector": postgres_selector,
            "action": "DENY",
            "rules": [
                {"from": [{"source": {"notPrincipals": ["cluster.local/ns/kagent/sa/kagent-controller"]}}]},
                {"to": [{"operation": {"notPorts": ["5432"]}}]},
            ],
        })

        db_network_policies = {name: spec for (kind, name), spec in policies.items()
                               if kind == "NetworkPolicy"
                               and inventory.selector_matches(spec["podSelector"], labels)}
        self.assertEqual(db_network_policies, {"kagent-postgres": {
            "podSelector": postgres_selector,
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [{
                "from": [{"podSelector": {"matchLabels": {
                    "app.kubernetes.io/name": "kagent",
                    "app.kubernetes.io/instance": "kagent",
                    "app.kubernetes.io/component": "controller",
                }}}],
                "ports": [{"protocol": "TCP", "port": 15008}],
            }],
            "egress": [],
        }})

    def test_workload_egress_component_has_namespace_deny_and_narrow_dns(self):
        source = APPS.parent / "components" / "workload-egress"
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            shutil.copytree(source, base / "workload-egress")
            app = base / "app"
            app.mkdir()
            (app / "kustomization.yaml").write_text(
                "apiVersion: kustomize.config.k8s.io/v1beta1\n"
                "kind: Kustomization\n"
                "namespace: fixture\n"
                "components: [../workload-egress]\n"
            )
            rendered = subprocess.check_output(["kubectl", "kustomize", str(app)], text=True)
            resources = base / "rendered.yaml"
            resources.write_text(rendered)
            policies = {item["metadata"]["name"]: item for item in documents(resources)}
        self.assertEqual(set(policies), {"workload-egress-default-deny", "workload-egress-allow-cluster-dns"})
        for item in policies.values():
            self.assertEqual(item["kind"], "NetworkPolicy")
            self.assertEqual(item["metadata"]["namespace"], "fixture")
            self.assertEqual(item["spec"]["policyTypes"], ["Egress"])
            self.assertNotIn("ingress", item["spec"])
        deny = policies["workload-egress-default-deny"]["spec"]
        self.assertEqual(deny["podSelector"], {})
        self.assertEqual(deny["egress"], [])
        dns = policies["workload-egress-allow-cluster-dns"]["spec"]
        self.assertEqual(dns["podSelector"], {"matchLabels": {"homelab.stuhlmuller.dev/egress-dns": "true"}})
        self.assertEqual(dns["egress"], [{
            "to": [peer("kube-system", labels={"k8s-app": "kube-dns"})],
            "ports": [{"protocol": "TCP", "port": 53}, {"protocol": "UDP", "port": 53}],
        }])

    def test_langfuse_ambient_ingress_and_store_egress(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "langfuse")])
        items = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        specs = {(o["kind"], o["metadata"]["name"]): o["spec"] for o in items
                 if o["kind"] in {"CiliumNetworkPolicy", "NetworkPolicy", "AuthorizationPolicy", "PeerAuthentication"}}
        app = {"app.kubernetes.io/name": "langfuse", "app.kubernetes.io/instance": "langfuse"}
        component = "app.kubernetes.io/component"
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        ports = {"postgresql": ["5432"], "valkey": ["6379"], "clickhouse": ["8123", "9000"]}
        stores = [{"key": component, "operator": "In", "values": list(ports)}]
        self.assertEqual(specs["NetworkPolicy", "langfuse-ingress"],
                         {"podSelector": {}, "policyTypes": ["Ingress"]})
        self.assertEqual(specs["NetworkPolicy", "langfuse-datastore-egress"],
                         {"podSelector": {"matchExpressions": stores}, "policyTypes": ["Egress"]})
        self.assertEqual(specs["PeerAuthentication", "langfuse-strict-mtls"], {"mtls": {"mode": "STRICT"}})
        self.assertEqual(specs["AuthorizationPolicy", "langfuse-default-deny"], {})
        self.assertEqual(len(specs), 19)
        identities = ["cluster.local/ns/langfuse/sa/langfuse",
                      "cluster.local/ns/langfuse/sa/langfuse-worker"]
        for name, allowed in ports.items():
            self.assertEqual(specs["AuthorizationPolicy", f"langfuse-{name}-allow"], {
                "selector": {"matchLabels": {**app, component: name}}, "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": identities}}],
                           "to": [{"operation": {"ports": allowed}}]}],
            })
        hbone = [{"ports": [{"port": "15008", "protocol": "TCP"}]}]
        identities = {"postgresql": "langfuse-postgres", "valkey": "langfuse-valkey",
                      "clickhouse": "langfuse-clickhouse"}
        resources = {(o["kind"], o["metadata"]["name"]): o for o in items}
        wave = "argocd.argoproj.io/sync-wave"
        worker_sa = resources["ServiceAccount", "langfuse-worker"]
        self.assertIs(worker_sa["automountServiceAccountToken"], False)
        self.assertEqual(worker_sa["metadata"]["annotations"][wave], "-2")
        dns_policy, = [item for item in documents(ROOT / "clusters/homelab/platform/dns/networkpolicy.yaml")
                       if item["kind"] == "CiliumNetworkPolicy" and item["metadata"]["name"] == "coredns"]
        dns_query, = [rule for rule in dns_policy["spec"]["ingress"]
                      if any(any(port.get("port") == "53" for port in grant.get("ports", []))
                             for grant in rule.get("toPorts", []))]
        self.assertIn({"matchLabels": {namespace: "langfuse", account: "langfuse"}},
                      dns_query["fromEndpoints"])
        self.assertIn({"matchLabels": {namespace: "langfuse", account: "langfuse-worker"}},
                      dns_query["fromEndpoints"])
        for store, identity in identities.items():
            deploy = resources["Deployment", identity]
            pod = deploy["spec"]["template"]
            sa = resources["ServiceAccount", identity]
            self.assertEqual(pod["metadata"]["labels"][component], store)
            self.assertEqual(pod["spec"]["serviceAccountName"], identity)
            self.assertIs(pod["spec"]["automountServiceAccountToken"], False)
            self.assertIs(sa["automountServiceAccountToken"], False)
            self.assertLess(int(sa["metadata"]["annotations"][wave]),
                            int(deploy["metadata"]["annotations"][wave]))
            self.assertEqual(deploy["spec"]["strategy"]["type"], "Recreate")
            self.assertEqual(deploy["spec"]["replicas"], 1)
            callers = [
                {"matchLabels": {**app, namespace: "langfuse", component: "web", account: "langfuse"}},
                {"matchLabels": {**app, namespace: "langfuse", component: "worker", account: "langfuse-worker"}},
            ]
            self.assertEqual(specs["CiliumNetworkPolicy", identity], {
                "endpointSelector": {"matchLabels": {**app, component: store, account: identity}},
                "ingress": [{"fromEndpoints": callers, "toPorts": hbone}],
            })
        clients = [("ai", "litellm"), ("monitoring", "uptime-kuma"),
                   ("traefik", "traefik"), ("istio-system", "istio-ingressgateway")]
        self.assertEqual(specs["CiliumNetworkPolicy", "langfuse-web"], {
            "endpointSelector": {"matchLabels": {**app, account: "langfuse", component: "web"}},
            "ingress": [{"fromEndpoints": [{"matchLabels": {
                namespace: ns, account: name, "app.kubernetes.io/name": name, "app.kubernetes.io/instance": name,
            }} for ns, name in clients], "toPorts": hbone}],
        })
        for policy, component_name, service_account in (
            ("langfuse-runtime-egress", "web", "langfuse"),
            ("langfuse-worker-runtime-egress", "worker", "langfuse-worker"),
        ):
            expected_egress = [
                {"toEndpoints": [{"matchLabels": {
                    namespace: "kube-system", account: "coredns", "k8s:k8s-app": "kube-dns",
                }}], "toPorts": [{"ports": [
                    {"port": "53", "protocol": "UDP"}, {"port": "53", "protocol": "TCP"},
                ], "rules": {"dns": [{"matchPattern": "*"}]}}]},
                {"toEndpoints": [{"matchLabels": {
                    namespace: "langfuse", **app, component: store, account: identity,
                }} for store, identity in identities.items()], "toPorts": hbone},
                {"toFQDNs": [{
                    "matchName": "homelab-langfuse-716182248480-us-west-2.s3.us-west-2.amazonaws.com",
                }], "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}]},
            ]
            self.assertEqual(specs["CiliumNetworkPolicy", policy], {
                "endpointSelector": {"matchLabels": {**app, component: component_name,
                                                      account: service_account}},
                "enableDefaultDeny": {"ingress": False, "egress": True},
                "egress": expected_egress,
            })
        for policy_name, expected in [("langfuse-allow-ui-and-ingestion", [clients[i] for i in (3, 2, 0)]),
                                      ("uptime-kuma-3000", [clients[1]])]:
            principals = [f"cluster.local/ns/{ns}/sa/{name}" for ns, name in expected]
            self.assertEqual(specs["AuthorizationPolicy", policy_name], {
                "selector": {"matchLabels": {**app, component: "web"}}, "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": principals}}],
                           "to": [{"operation": {"ports": ["3000"]}}]}],
            })

    def test_langfuse_probe_grants_are_exact_and_component_selected(self):
        expected = {
            "langfuse-web-probe": ("web", 3000),
            "langfuse-worker-probe": ("worker", 3030),
            "langfuse-valkey-probe": ("valkey", 6379),
            "langfuse-clickhouse-probe": ("clickhouse", 8123),
        }
        resources = documents(APPS / "langfuse/networkpolicy.yaml")
        actual = {item["metadata"]["name"]: item["spec"] for item in resources
                  if item["metadata"]["name"] in expected}
        self.assertEqual(set(actual), set(expected))
        for name, (component, port) in expected.items():
            with self.subTest(policy=name):
                self.assertEqual(actual[name], {
                    "podSelector": {"matchLabels": {
                        "app.kubernetes.io/name": "langfuse",
                        "app.kubernetes.io/instance": "langfuse",
                        "app.kubernetes.io/component": component,
                    }},
                    "policyTypes": ["Ingress"],
                    "ingress": [{
                        "from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                        "ports": [{"protocol": "TCP", "port": port}],
                    }],
                })

    def assert_tunnel_mesh(self, docs, namespace, components):
        mesh = [d for d in docs if d["kind"] in ("PeerAuthentication", "AuthorizationPolicy")]
        self.assertEqual(len(mesh), 2 * len(components))
        for component in components:
            deployment, = [d for d in docs if d["kind"] == "Deployment" and d["metadata"]["name"] == component]
            template = deployment["spec"]["template"]
            self.assertEqual(template["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")
            labels = {"app.kubernetes.io/name": component}
            if component == "cloudflared":
                labels["app.kubernetes.io/part-of"] = "public-tunnel"
            self.assertLessEqual(labels.items(), template["metadata"]["labels"].items())
            selector = {"matchLabels": labels}
            policies = [d for d in mesh if d["spec"].get("selector") == selector]
            self.assertEqual(len(policies), 2)
            for policy_doc in policies:
                self.assertEqual(policy_doc["metadata"]["namespace"], namespace)
                self.assertEqual(policy_doc["apiVersion"], "security.istio.io/v1")
            peer, = [d["spec"] for d in policies if d["kind"] == "PeerAuthentication"]
            self.assertEqual(peer, {"selector": selector, "mtls": {"mode": "STRICT"}})
            auth, = [d["spec"] for d in policies if d["kind"] == "AuthorizationPolicy"]
            if component == "cloudflared":
                self.assertEqual(auth, {"selector": selector, "action": "DENY", "rules": [{}]})
            else:
                self.assertEqual(auth, {
                    "selector": selector, "action": "ALLOW", "rules": [{
                        "from": [{"source": {"principals": ["cluster.local/ns/public-tunnel/sa/cloudflared"]}}],
                        "to": [{"operation": {"ports": ["8080"]}}],
                    }],
                })

    def test_cloudflared_targets_only_declared_cluster_services(self):
        app = APPS / "public-tunnel"
        digest = "harbor.stinkyboi.com/proxy-dockerhub/cloudflare/cloudflared@sha256:" + "a" * 64
        rendered = subprocess.check_output([
            "helm", "template", "public-tunnel", str(app), "--namespace", "public-tunnel",
            "--set-string", f"image.ref={digest}",
        ])
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "public-tunnel.yaml"
            manifest.write_bytes(rendered)
            docs = [item for item in documents(manifest) if item is not None]
        self.assertEqual(len(docs), 18)
        self.assert_tunnel_mesh(docs, "public-tunnel", {"cloudflared", "bazel-cache"})
        policies = [doc for doc in docs if doc["kind"] in ("NetworkPolicy", "CiliumNetworkPolicy")]
        self.assertEqual(len(policies), 4)
        self.assertTrue(all(doc["metadata"]["namespace"] == "public-tunnel" for doc in policies))
        specs = {(doc["kind"], doc["metadata"]["name"]): doc["spec"] for doc in policies}
        ns = "k8s:io.kubernetes.pod.namespace"
        sa = "io.cilium.k8s.policy.serviceaccount"
        name = "k8s:app.kubernetes.io/name"
        part = "k8s:app.kubernetes.io/part-of"
        tunnel = {"matchLabels": {ns: "public-tunnel", sa: "cloudflared",
                                  name: "cloudflared", part: "public-tunnel"}}
        cache = {"matchLabels": {ns: "public-tunnel", sa: "bazel-cache", name: "bazel-cache"}}
        for component, isolation in (("cloudflared", "cloudflared-egress"), ("bazel-cache", "bazel-cache")):
            deployment, = [d for d in docs if d["kind"] == "Deployment" and d["metadata"]["name"] == component]
            template = deployment["spec"]["template"]
            labels = {"app.kubernetes.io/name": component}
            if component == "cloudflared":
                labels["app.kubernetes.io/part-of"] = "public-tunnel"
            self.assertLessEqual(labels.items(), template["metadata"]["labels"].items())
            self.assertEqual(template["spec"]["serviceAccountName"], component)
            self.assertEqual(specs["NetworkPolicy", isolation], {
                "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
            })

        def ports(number, protocols=("TCP",)):
            return [{"ports": [{"port": str(number), "protocol": protocol} for protocol in protocols]}]

        regions = {192: [7, 27, 37, 47, 57, 67, 77, 107, 167, 227],
                   200: [13, 23, 33, 43, 53, 63, 73, 113, 193, 233]}
        edges = [f"198.41.{region}.{host}/32" for region, hosts in regions.items() for host in hosts]
        self.assertEqual(specs["CiliumNetworkPolicy", "cloudflared"], {
            "endpointSelector": tunnel,
            "ingress": [{"fromCIDR": ["169.254.7.127/32"], "toPorts": ports(2000)}],
            "egress": [
                {"toCIDR": edges, "toPorts": ports(7844, ("UDP", "TCP"))},
                {"toEndpoints": [{"matchLabels": {ns: "kube-system", sa: "coredns", "k8s:k8s-app": "kube-dns"}}],
                 "toPorts": ports(53, ("UDP", "TCP"))},
                {"toEndpoints": [{"matchLabels": {ns: "istio-system", sa: "istio-ingressgateway",
                                                  "k8s:istio": "ingressgateway"}}], "toPorts": ports(443)},
                {"toEndpoints": [{"matchLabels": {ns: "openwiki", sa: "openwiki-viewer", name: "openwiki"}}, cache],
                 "toPorts": ports(15008)},
            ],
        })
        self.assertEqual(specs["CiliumNetworkPolicy", "bazel-cache"], {
            "endpointSelector": cache,
            "ingress": [{"fromEndpoints": [tunnel], "toPorts": ports(15008)},
                        {"fromCIDR": ["169.254.7.127/32"], "toPorts": ports(8080)}],
        })

        config = nested_yaml(documents(APPS / "public-tunnel/configmap.yaml")[0]
                             ["data"]["config.yaml"])
        origins = {urlparse(route["service"]).netloc for route in config["ingress"]
                   if not route["service"].startswith("http_status:")}
        self.assertEqual(origins, {
            "istio-ingressgateway.istio-system.svc.cluster.local:443",
            "openwiki.openwiki.svc.cluster.local:8080",
            "bazel-cache.public-tunnel.svc.cluster.local:8080",
        })
        self.assertEqual([route for route in config["ingress"]
                          if route.get("hostname") == "openwiki.stinkyboi.com"], [{
            "hostname": "openwiki.stinkyboi.com",
            "service": "http://openwiki.openwiki.svc.cluster.local:8080",
        }])
        self.assertEqual(documents(APPS / "istio/tailnet-gateway.yaml")[0]
                         ["spec"]["selector"], {"istio": "ingressgateway"})

    def test_openwiki_allows_only_the_declared_tunnel_peers(self):
        app = APPS / "openwiki"
        account, = documents(app / "serviceaccount.yaml")
        self.assertEqual(account["kind"], "ServiceAccount")
        self.assertEqual(account["metadata"]["namespace"], "openwiki")
        self.assertEqual(account["metadata"]["name"], "openwiki-viewer")
        self.assertFalse(account["automountServiceAccountToken"])
        pod = documents(app / "deployment.yaml")[0]["spec"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], "openwiki-viewer")
        self.assertFalse(pod["automountServiceAccountToken"])
        viewer = policy("openwiki", "openwiki")
        self.assertEqual(set(viewer["policyTypes"]), {"Ingress", "Egress"})
        self.assertEqual(viewer.get("egress", []), [])
        self.assertFalse(viewer.get("ingress"))
        self.assertEqual(viewer["podSelector"], {"matchLabels": {"app.kubernetes.io/name": "openwiki"}})
        rendered = subprocess.check_output(["kubectl", "kustomize", str(app)])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        self.assert_tunnel_mesh(resources, "openwiki", {"openwiki"})
        cilium, = [o for o in resources if o["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(cilium["metadata"]["namespace"], "openwiki")
        self.assertEqual(cilium["metadata"]["name"], "openwiki-viewer")
        spec = cilium["spec"]
        endpoint_selector = {"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "openwiki",
            "io.cilium.k8s.policy.serviceaccount": "openwiki-viewer",
            "k8s:app.kubernetes.io/name": "openwiki",
        }}
        tunnel = {"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "public-tunnel",
            "io.cilium.k8s.policy.serviceaccount": "cloudflared",
            "k8s:app.kubernetes.io/name": "cloudflared",
            "k8s:app.kubernetes.io/part-of": "public-tunnel",
        }}
        self.assertEqual(spec, {
            "endpointSelector": endpoint_selector,
            "ingress": [
                {"fromEndpoints": [tunnel], "toPorts": [{"ports": [
                    {"port": "15008", "protocol": "TCP"}]}]},
                {"fromCIDR": ["169.254.7.127/32"], "toPorts": [{"ports": [
                    {"port": "8080", "protocol": "TCP"}]}]},
            ],
            "enableDefaultDeny": {"ingress": True, "egress": True},
        })
        server = pod["containers"][0]
        self.assertEqual(server["readinessProbe"]["httpGet"]["port"], "http")
        self.assertEqual(server["livenessProbe"]["httpGet"]["port"], "http")
        self.assertEqual([p["containerPort"] for p in server["ports"] if p["name"] == "http"], [8080])
        self.assertNotIn("proxy_pass", (app / "nginx.conf").read_text())

    def test_bazel_cache_public_boundary(self):
        config = nested_yaml(documents(APPS / "public-tunnel/configmap.yaml")[0]
                             ["data"]["config.yaml"])
        host = "bazel-cache.stinkyboi.com"
        self.assertEqual([route for route in config["ingress"]
                          if route.get("hostname") == host], [{
            "hostname": host,
            "path": "^/(ac|cas)/[a-f0-9]{64}$",
            "service": "http://bazel-cache.public-tunnel.svc.cluster.local:8080",
        }, {"hostname": host, "service": "http_status:404"}])
        docs = documents(APPS / "public-tunnel/bazel-cache/resources.yaml")
        self.assertCountEqual([doc["kind"] for doc in docs], [
            "ExternalSecret", "Deployment", "ServiceAccount", "Service", "NetworkPolicy",
        ])
        resources = {item["kind"]: item["spec"] for item in docs if item["kind"] != "ServiceAccount"}
        net = resources["NetworkPolicy"]
        self.assertEqual(set(net["policyTypes"]), {"Ingress", "Egress"})
        self.assertEqual(net.get("egress", []), [])
        self.assertEqual(net.get("ingress", []), [])
        pod = resources["Deployment"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], "bazel-cache")
        self.assertFalse(pod["automountServiceAccountToken"])
        service_account, = [item for item in docs if item["kind"] == "ServiceAccount"]
        self.assertEqual(service_account["metadata"]["name"], "bazel-cache")
        self.assertEqual(service_account["metadata"]["namespace"], "public-tunnel")
        self.assertFalse(service_account["automountServiceAccountToken"])
        self.assertEqual(pod["containers"][0]["args"], [
            "--dir=/data", "--max_size=2", "--http_address=0.0.0.0:8080",
            "--grpc_address=none", "--profile_address=none", "--htpasswd_file=/auth/htpasswd",
            "--allow_unauthenticated_reads",
        ])
        self.assertEqual(resources["ExternalSecret"]["data"], [{
            "secretKey": "writerPassword",
            "remoteRef": {
                "key": "/homelab/public-tunnel/bazel-cache-writer-password",
                "conversionStrategy": "Default",
                "decodingStrategy": "None",
                "metadataPolicy": "None",
            },
        }])

    def test_affine_and_fleet_datastores_only_admit_paired_ambient_clients(self):
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        name = "app.kubernetes.io/name"
        role = "app.kubernetes.io/component"
        hbone = [{"ports": [{"port": "15008", "protocol": "TCP"}]}]
        for app, stores in {
            "affine": [("postgres", "database", 5432), ("redis", "cache", 6379)],
            "fleet": [("mysql", "mysql", 3306), ("redis", "redis", 6379)],
        }.items():
            root = APPS / app
            self.assertIn("cilium-networkpolicy.yaml", documents(root / "kustomization.yaml")[0]["resources"])
            cnps = {o["metadata"]["name"]: o["spec"] for o in documents(root / "cilium-networkpolicy.yaml")}
            auth = {o["metadata"]["name"]: o["spec"] for o in documents(root / "authorizationpolicy.yaml")}
            self.assertEqual(auth[app + "-default-deny"], {})
            self.assertEqual(auth[app + "-strict"], {"mtls": {"mode": "STRICT"}})
            self.assertNotIn("affine-allow-internal", auth)
            self.assertNotIn("fleet-datastores", auth)
            accounts = {o["metadata"]["name"]: o for o in documents(root / "serviceaccount.yaml")}
            nets = {o["metadata"]["name"]: o["spec"] for o in documents(root / "networkpolicy.yaml")}
            self.assertNotIn("fleet-ambient", nets)
            self.assertNotIn("affine-data-services", nets)
            self.assertNotIn("fleet-datastores", nets)
            servers = [("traefik", "traefik"), ("istio-system", "istio-ingressgateway")]
            if app == "fleet":
                servers.extend([("fleet", "fleet-bootstrap"), ("monitoring", "uptime-kuma")])
            self.assertEqual(cnps[app], {
                "endpointSelector": {"matchLabels": {name: app, role: "server", account: app}},
                "ingress": [{"fromEndpoints": [{"matchLabels": {namespace: ns, name: n, account: n}}
                                               for ns, n in servers], "toPorts": hbone}],
            })
            self.assertNotIn("uptime-kuma-8080", nets)
            self.assertEqual(nets[app + "-server"]["ingress"], [{
                "from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                "ports": [{"protocol": "TCP", "port": 8080 if app == "fleet" else 3010}],
            }])
            for store, component, port in stores:
                identity = f"{app}-{store}"
                template, = [o["spec"]["template"] for o in documents(root / f"{store}.yaml")
                             if o["kind"] == "StatefulSet"]
                labels = {name: "fleet" if app == "fleet" else identity, role: component}
                self.assertEqual({k: template["metadata"]["labels"][k] for k in labels}, labels)
                self.assertEqual(template["spec"]["serviceAccountName"], identity)
                self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                self.assertIs(accounts[identity]["automountServiceAccountToken"], False)
                expected = {"podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"]}
                if identity == "fleet-redis":
                    expected["ingress"] = [{"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                                            "ports": [{"protocol": "TCP", "port": 6379}]}]
                self.assertEqual(nets[identity], expected)
                callers = [{namespace: app, account: app, name: app, role: "server"}]
                if store == "mysql":
                    callers.append({namespace: app, account: "fleet-backup", name: "fleet-backup"})
                self.assertEqual(cnps[identity], {
                    "endpointSelector": {"matchLabels": {**labels, account: identity}},
                    "ingress": [{"fromEndpoints": [{"matchLabels": c} for c in callers], "toPorts": hbone}],
                })
                principals = [f"cluster.local/ns/{app}/sa/{c[account]}" for c in callers]
                self.assertEqual(auth[identity], {
                    "selector": {"matchLabels": labels}, "action": "ALLOW",
                    "rules": [{"from": [{"source": {"principals": principals}}],
                               "to": [{"operation": {"ports": [str(port)]}}]}],
                })
            if app == "fleet":
                self.assertEqual(cnps["fleet-backup"], {
                    "endpointSelector": {"matchLabels": {name: "fleet-backup", account: "fleet-backup"}},
                    "egress": [
                        {"toEndpoints": [{"matchLabels": {
                            namespace: "kube-system", "k8s:k8s-app": "kube-dns", account: "coredns"}}],
                         "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ["UDP", "TCP"]]}]},
                        {"toEndpoints": [{"matchLabels": {
                            namespace: "fleet", name: "fleet", role: "mysql", account: "fleet-mysql"}}],
                         "toPorts": hbone},
                    ],
                })

    def test_affine_and_fleet_server_egress_is_limited_to_required_dependencies(self):
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        name = "app.kubernetes.io/name"
        component = "app.kubernetes.io/component"
        cases = {
            "affine": (("affine-postgres", "affine-postgres", "database"),
                       ("affine-redis", "affine-redis", "cache")),
            "fleet": (("fleet-mysql", "fleet", "mysql"), ("fleet-redis", "fleet", "redis")),
        }

        def ports(*pairs):
            return [{"ports": [{"port": str(port), "protocol": proto}
                               for port, proto in pairs]}]

        for app, stores in cases.items():
            with self.subTest(app=app):
                rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / app)])
                resources = json.loads(subprocess.check_output(
                    ["yq", "ea", "-o=json", "[.]", "-"], input=rendered))

                def resource(kind, resource_name, resources=resources):
                    match, = [item for item in resources if item["kind"] == kind
                              and item["metadata"]["name"] == resource_name]
                    return match

                server = resource("Deployment", app)
                server_template = server["spec"]["template"]
                self.assertEqual(server_template["spec"]["serviceAccountName"], app)
                self.assertEqual(server_template["metadata"]["labels"][name], app)
                self.assertEqual(server_template["metadata"]["labels"][component], "server")

                peer_selectors = []
                for store, store_name, role in stores:
                    labels = {name: store_name, component: role}
                    template = resource("StatefulSet", store)["spec"]["template"]
                    self.assertEqual(template["spec"]["serviceAccountName"], store)
                    self.assertEqual({key: template["metadata"]["labels"][key] for key in labels}, labels)
                    peer_selectors.append({"matchLabels": {namespace: app, account: store, **labels}})

                dns = {"toEndpoints": [{"matchLabels": {
                    namespace: "kube-system", account: "coredns", "k8s:k8s-app": "kube-dns",
                }}], "toPorts": ports((53, "UDP"), (53, "TCP"))}
                expected = [dns, {"toEndpoints": peer_selectors, "toPorts": ports((15008, "TCP"))}]
                if app == "fleet":
                    dns["toPorts"][0]["rules"] = {"dns": [{"matchPattern": "*"}]}
                    expected.append({
                        "toFQDNs": [{"matchName": "api.push.apple.com"}, {"matchName": "fleetdm.com"}],
                        "toPorts": ports((443, "TCP")),
                    })
                grant = resource("CiliumNetworkPolicy", f"{app}-server-egress")
                self.assertEqual(grant["metadata"]["namespace"], app)
                self.assertEqual(grant["spec"], {
                    "endpointSelector": {"matchLabels": {
                        namespace: app, name: app, component: "server", account: app,
                    }},
                    "enableDefaultDeny": {"ingress": False, "egress": True},
                    "egress": expected,
                })

    def test_fleet_ambient_probe_is_limited_to_the_health_port(self):
        spec = policy("fleet", "fleet-server")
        self.assertEqual(spec["podSelector"], {"matchLabels": {
            "app.kubernetes.io/name": "fleet",
            "app.kubernetes.io/component": "server",
        }})
        grants = [(source, rule["ports"]) for rule in spec["ingress"]
                  for source in rule.get("from", []) if "ipBlock" in source]
        self.assertEqual(grants, [
            ({"ipBlock": {"cidr": "169.254.7.127/32"}}, [{"protocol": "TCP", "port": 8080}]),
        ])

    def test_home_assistant_uses_tokenless_identity_and_scoped_dns_egress(self):
        name = "home-assistant"
        root = APPS / name
        manifest = subprocess.check_output(["kubectl", "kustomize", str(root)])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=manifest))
        account, = [item for item in docs if item["kind"] == "ServiceAccount"]
        self.assertEqual(account["metadata"]["name"], name)
        self.assertEqual(account["metadata"]["namespace"], name)
        self.assertIs(account["automountServiceAccountToken"], False)

        values, = documents(root / "values.yaml")
        controller = values["controllers"][name]
        self.assertEqual(controller["serviceAccount"], {"name": name})
        self.assertIs(controller["pod"]["automountServiceAccountToken"], False)
        self.assertEqual(values["persistence"]["config"]["existingClaim"], "home-assistant-config")
        self.assertEqual(values["persistence"]["config"]["globalMounts"], [{"path": "/config"}])

        self.assertEqual(controller["pod"]["labels"]["istio.io/dataplane-mode"], "ambient")
        self.assertEqual(controller["strategy"], "Recreate")
        selector = {"matchLabels": {f"app.kubernetes.io/{key}": name
                                    for key in ("name", "instance", "controller")}}
        peer, = [item for item in docs if item["kind"] == "PeerAuthentication"]
        deny, = [item for item in docs if item["kind"] == "AuthorizationPolicy"]
        for item in (peer, deny):
            self.assertEqual(item["metadata"]["namespace"], name)
        self.assertEqual(peer["spec"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        self.assertEqual(deny["spec"], {"selector": selector, "action": "DENY", "rules": [{}]})
        probes = controller["containers"]["app"]["probes"]
        for probe in ("startup", "readiness", "liveness"):
            self.assertEqual(probes[probe]["spec"]["httpGet"]["port"], 8123)

        cilium, = [item for item in docs if item["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(cilium["metadata"]["namespace"], name)
        service_account = "io.cilium.k8s.policy.serviceaccount"
        self.assertEqual(cilium["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": name,
                "app.kubernetes.io/instance": name,
                "app.kubernetes.io/controller": name,
                service_account: name,
            }},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingress": [{
                "fromCIDR": ["169.254.7.127/32"],
                "toPorts": [{"ports": [{"port": "8123", "protocol": "TCP"}]}],
            }],
            "egress": [{
                "toEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "kube-system",
                    "k8s:k8s-app": "kube-dns",
                    service_account: "coredns",
                }}],
                "toPorts": [{"ports": [{"port": "53", "protocol": protocol} for protocol in ("UDP", "TCP")]}],
            }],
        })
        ingress, = [item for item in docs if item["kind"] == "NetworkPolicy"]
        self.assertEqual(ingress["spec"], {
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": name}},
            "policyTypes": ["Ingress"], "ingress": [],
        })

        dns, = [item for item in documents(ROOT / "clusters/homelab/platform/dns/networkpolicy.yaml")
                if item["kind"] == "CiliumNetworkPolicy" and item["metadata"]["name"] == "coredns"]
        query, = [grant for grant in dns["spec"]["ingress"]
                  if grant.get("toPorts") == cilium["spec"]["egress"][0]["toPorts"]]
        self.assertIn({"matchLabels": {"k8s:io.kubernetes.pod.namespace": name, service_account: name}},
                      query["fromEndpoints"])

    def test_offline_renovate_jobs_have_separate_denied_identities_and_mirrored_images(self):
        root = APPS / "renovate"
        files = {
            "acceptance-ledger-cleanup-job": "postgres",
            "acceptance-ledger-init-job": "postgres",
            "acceptance-schedule-assemble-job": "python",
            "cache-capacity-drill-fill": "busybox",
            "cache-capacity-drill-restore": "busybox",
            "dedicated-cache-claim-probe": "busybox",
        }
        inventory_path = ROOT / "scripts/config/harbor-images.json"
        sources = {entry["source"] for entry in json.loads(inventory_path.read_text())["images"]}
        declared = (root / "kustomization.yaml").read_text()
        identities = set()
        for filename, repository in files.items():
            self.assertNotIn(filename + ".yaml", declared)
            job, = [d for d in documents(root / (filename + ".yaml")) if d["kind"] == "Job"]
            self.assertIs(job["spec"]["suspend"], True)
            self.assertEqual(job["metadata"]["namespace"], "automation")
            pod = job["spec"]["template"]["spec"]
            account = pod["serviceAccountName"]
            self.assertEqual(account, job["metadata"]["name"])
            self.assertNotIn(account, {"default", "renovate"})
            self.assertIs(pod["automountServiceAccountToken"], False)
            identities.add(account)
            container, = pod.get("initContainers", []) + pod["containers"]
            image = container["image"]
            prefix = "harbor.stinkyboi.com/proxy-dockerhub/"
            self.assertEqual(pod["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])
            self.assertTrue(image.startswith(prefix + "library/" + repository + ":"))
            reference = "docker.io/" + image.removeprefix(prefix)
            if repository == "python":
                tag, digest = reference.split("@sha256:")
                self.assertEqual(tag.split(":")[-1], digest)
                reference = "docker.io/library/python@sha256:" + digest
            self.assertIn(reference, sources)

        self.assertEqual(len(identities), len(files))
        self.assertNotIn("offline-job-isolation.yaml", declared)
        policy, *accounts = documents(root / "offline-job-isolation.yaml")
        self.assertEqual(len(accounts), len(identities))
        self.assertEqual({a["metadata"]["name"] for a in accounts}, identities)
        for sa in accounts:
            self.assertEqual(sa["kind"], "ServiceAccount")
            self.assertEqual(sa["metadata"]["namespace"], "automation")
            self.assertIs(sa["automountServiceAccountToken"], False)
        self.assertEqual(policy["kind"], "CiliumNetworkPolicy")
        self.assertEqual(policy["metadata"]["namespace"], "automation")
        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchExpressions": [{
                "key": "io.cilium.k8s.policy.serviceaccount", "operator": "In",
                "values": sorted(identities),
            }]},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingressDeny": [{"fromEntities": ["all"]}],
            "egressDeny": [{"toEntities": ["all"]}],
        })

    def test_scheduled_renovate_uses_scoped_core_dns_git_and_harbor(self):
        root = APPS / "renovate"
        raw = subprocess.check_output(["kubectl", "kustomize", str(root)])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        ingress, = [item["spec"] for item in docs if item["kind"] == "NetworkPolicy"
                    and item["metadata"]["name"] == "renovate"]
        self.assertEqual(ingress["policyTypes"], ["Ingress"])
        self.assertEqual(ingress["ingress"], [])
        cnp, = [item for item in docs if item["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(cnp["metadata"]["namespace"], "automation")
        spec = cnp["spec"]
        self.assertEqual(spec["endpointSelector"], {"matchLabels": {
            "app.kubernetes.io/name": "renovate", "app.kubernetes.io/part-of": "homelab-automation",
            "app.kubernetes.io/component": "primary", account: "renovate",
        }})
        selected = set()
        for item in docs:
            if item["kind"] == "CronJob":
                template = item["spec"]["jobTemplate"]["spec"]["template"]
                labels = {**template["metadata"]["labels"], account: template["spec"]["serviceAccountName"]}
                if inventory.selector_matches(spec["endpointSelector"], labels):
                    selected.add(item["metadata"]["name"])
                    self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                    self.assertFalse(item["spec"].get("suspend", False))
                    self.assertEqual(item["spec"]["schedule"], "0 * * * *")
        self.assertEqual(selected, {"renovate"})
        traefik, = documents(APPS / "traefik/values.yaml")
        harbor = traefik["service"]["registry"]["ports"]["https"]
        self.assertEqual(harbor, {"port": 443, "targetPort": 9443})
        auth, = documents(APPS / "traefik/authorizationpolicy.yaml")
        self.assertIn({
            "from": [{"source": {"principals": ["cluster.local/ns/automation/sa/renovate"]}}],
            "to": [{"operation": {"ports": [str(harbor["targetPort"])]}}],
        }, auth["spec"]["rules"])
        self.assertEqual(spec["enableDefaultDeny"], {"egress": True})
        self.assertEqual(spec["egress"], [
            {"toEndpoints": [{"matchLabels": {
                namespace: "kube-system", "k8s:k8s-app": "kube-dns", account: "coredns",
            }}], "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")],
                             "rules": {"dns": [{"matchPattern": "*"}]}}]},
            {"toEndpoints": [{"matchLabels": {
                namespace: "traefik", "app.kubernetes.io/name": "traefik",
                "app.kubernetes.io/instance": "traefik", "app.kubernetes.io/controller": "traefik",
                account: "traefik",
            }}], "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
            {"toFQDNs": [{"matchName": host} for host in (
                "api.github.com", "github.com", "release-assets.githubusercontent.com",
                "tuf-repo-cdn.sigstore.dev",
            )],
             "toPorts": [{"ports": [{"port": "443", "protocol": "TCP"}]}]},
        ])

    def test_bootstrap_egress_matches_job_identity_and_private_receiver(self):
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        dns, = [item["spec"] for item in documents(
            ROOT / "clusters/homelab/platform/dns/networkpolicy.yaml")
            if item["kind"] == "CiliumNetworkPolicy" and item["metadata"]["name"] == "coredns"]
        dns_ports = [{"ports": [{"port": "53", "protocol": protocol} for protocol in ("UDP", "TCP")]}]

        for app, source, endpoint, port, wave in (
            ("harbor", {"app.kubernetes.io/name": "harbor", "app.kubernetes.io/component": "bootstrap"},
             "harbor-core", "8080", "-4"),
            ("fleet", {"app.kubernetes.io/name": "fleet-bootstrap"}, "fleet", "15008", "-2"),
        ):
            with self.subTest(app=app):
                root = APPS / app
                name = f"{app}-bootstrap"
                raw = subprocess.check_output(["kubectl", "kustomize", str(root)])
                rendered = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
                jobs = [item for item in rendered if item["kind"] == "Job" and item["metadata"]["name"] == name]
                if app == "harbor":
                    job, = jobs
                    self.assertEqual(job["metadata"]["annotations"]["argocd.argoproj.io/hook"], "PostSync")
                else:
                    self.assertEqual(jobs, [])
                    job, = documents(root / "bootstrap-job.yaml")
                    self.assertNotIn("argocd.argoproj.io/hook", job["metadata"].get("annotations", {}))
                    space, = [item for item in rendered if item["kind"] == "Namespace"]
                    self.assertEqual(space["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")

                template = job["spec"]["template"]
                self.assertEqual(job["metadata"]["namespace"], app)
                self.assertEqual(template["spec"]["serviceAccountName"], name)
                self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                self.assertEqual({key: template["metadata"]["labels"].get(key) for key in source}, source)
                source[account] = name

                policies = {item["metadata"]["name"]: item for item in rendered
                            if item["kind"] == "CiliumNetworkPolicy" and item["metadata"]["namespace"] == app}
                target = policies[endpoint]["spec"]
                receiver = target["endpointSelector"]["matchLabels"]
                self.assertEqual(receiver[account], endpoint)
                receiver_ports = [{"ports": [{"port": port, "protocol": "TCP"}]}]
                self.assertTrue(any(rule.get("toPorts") == receiver_ports
                                    and {"matchLabels": {namespace: app, **source}} in rule["fromEndpoints"]
                                    for rule in target["ingress"]))
                self.assertTrue(any(rule.get("toPorts") == dns_ports
                                    and any(inventory.selector_matches(peer, {namespace: app, **source})
                                            for peer in rule["fromEndpoints"])
                                    for rule in dns["ingress"]))
                grant = policies[f"{name}-egress"]
                self.assertEqual(grant["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"], wave)
                self.assertEqual(grant["spec"], {
                    "endpointSelector": {"matchLabels": source},
                    "enableDefaultDeny": {"ingress": True, "egress": True},
                    "ingress": [{"fromEntities": ["none"]}],
                    "egress": [
                        {"toEndpoints": [dns["endpointSelector"]], "toPorts": dns_ports},
                        {"toEndpoints": [{"matchLabels": {namespace: app, **receiver}}], "toPorts": receiver_ports},
                    ],
                })

    def test_harbor_signer_has_only_the_traefik_mesh_path(self):
        signer = "harbor-image-signer"
        job, = documents(APPS / "harbor/signing-job.yaml")
        template = job["spec"]["template"]
        self.assertEqual(template["metadata"]["labels"]["app.kubernetes.io/name"], signer)
        self.assertEqual(template["metadata"]["labels"]["istio.io/dataplane-mode"], "ambient")
        pod = template["spec"]
        self.assertEqual(pod["serviceAccountName"], signer)
        self.assertIs(pod["automountServiceAccountToken"], False)
        self.assertEqual(pod["hostAliases"], [{"ip": "10.96.0.50", "hostnames": ["harbor.stinkyboi.com"]}])
        containers = pod["initContainers"] + pod["containers"]
        self.assertEqual(len(containers), 3)
        image, = {c["image"] for c in containers}
        self.assertEqual(pod["imagePullSecrets"], [{"name": "harbor-proxy-ghcr-pull"}])
        prefix = "harbor.stinkyboi.com/proxy-ghcr/"
        self.assertTrue(image.startswith(prefix + "sigstore/cosign/cosign:"))
        source = "ghcr.io/" + image.removeprefix(prefix)
        inventory = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertIn(source, {row["source"] for row in inventory["images"]})

        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "harbor.yaml"
            manifest.write_text(subprocess.check_output(["kubectl", "kustomize", str(APPS / "harbor")], text=True))
            resources = [doc for doc in documents(manifest) if doc["metadata"]["name"] == signer]
        self.assertEqual(len(resources), 4)
        self.assertTrue(all(obj["metadata"]["namespace"] == "harbor" for obj in resources))
        objects = {obj["kind"]: obj for obj in resources}
        account = objects["ServiceAccount"]
        self.assertIs(account["automountServiceAccountToken"], False)
        self.assertNotIn("secrets", account)
        label = {"app.kubernetes.io/name": signer}
        selector = {"matchLabels": label}
        self.assertEqual(objects["PeerAuthentication"]["spec"], {"selector": selector, "mtls": {"mode": "STRICT"}})
        self.assertEqual(objects["AuthorizationPolicy"]["spec"], {
            "selector": selector, "action": "DENY", "rules": [{}]})
        sa = "io.cilium.k8s.policy.serviceaccount"
        self.assertEqual(objects["CiliumNetworkPolicy"]["spec"], {
            "endpointSelector": {"matchLabels": {**label, sa: signer}},
            "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingress": [],
            "egress": [{"toEndpoints": [{"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "traefik", sa: "traefik",
                "app.kubernetes.io/name": "traefik", "app.kubernetes.io/instance": "traefik",
                "app.kubernetes.io/controller": "traefik"}}],
                "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]}],
        })
        legacy = policy("harbor", "harbor-image-signing")
        self.assertEqual(legacy["podSelector"]["matchLabels"], {"app.kubernetes.io/name": "harbor-image-signing"})
        self.assertNotIn("harbor-image-signing", json.dumps(policy("traefik", "traefik")))

    def test_scheduled_harbor_backfill_egress_matches_core_receiver(self):
        raw = subprocess.check_output(["kubectl", "kustomize", str(APPS / "harbor")])
        docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        name = "harbor-scan-backfill"
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        cron, = [item for item in docs if item["kind"] == "CronJob" and item["metadata"]["name"] == name]
        template = cron["spec"]["jobTemplate"]["spec"]["template"]
        self.assertFalse(cron["spec"].get("suspend", False))
        self.assertEqual(template["spec"]["serviceAccountName"], name)
        self.assertIs(template["spec"]["automountServiceAccountToken"], False)
        cnp = {item["metadata"]["name"]: item["spec"] for item in docs
               if item["kind"] == "CiliumNetworkPolicy" and item["metadata"]["namespace"] == "harbor"}
        source = {"app.kubernetes.io/name": "harbor", "app.kubernetes.io/component": "scan-backfill",
                  account: name}
        receiver = {"app.kubernetes.io/name": "harbor", "app.kubernetes.io/instance": "harbor",
                    "app.kubernetes.io/component": "core", account: "harbor-core"}
        core_port = [{"ports": [{"port": "8080", "protocol": "TCP"}]}]
        self.assertEqual(cnp["harbor-core"]["endpointSelector"], {"matchLabels": receiver})
        self.assertTrue(any(rule["toPorts"] == core_port
                            and {"matchLabels": {namespace: "harbor", **source}} in rule["fromEndpoints"]
                            for rule in cnp["harbor-core"]["ingress"]))
        self.assertEqual(cnp[f"{name}-egress"], {
            "endpointSelector": {"matchLabels": source}, "enableDefaultDeny": {"egress": True},
            "egress": [
                {"toEndpoints": [{"matchLabels": {
                    namespace: "kube-system", "k8s:k8s-app": "kube-dns", account: "coredns",
                }}], "toPorts": [{"ports": [{"port": "53", "protocol": p} for p in ("UDP", "TCP")]}]},
                {"toEndpoints": [{"matchLabels": {namespace: "harbor", **receiver}}], "toPorts": core_port},
            ],
        })

    def test_harbor_backends_require_exact_callers_and_closed_egress(self):
        root = APPS / "harbor"
        self.assertIn("cilium-networkpolicy.yaml", documents(root / "kustomization.yaml")[0]["resources"])
        raw = subprocess.check_output(["kubectl", "kustomize", str(root)])
        rendered = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=raw))
        grants = [item for item in rendered if item["kind"] == "CiliumNetworkPolicy"]
        self.assertEqual(len(grants), 14)
        self.assertTrue(all(g["kind"] == "CiliumNetworkPolicy" and g["metadata"]["namespace"] == "harbor"
                            and g["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] == "-4"
                            for g in grants))
        specs = {g["metadata"]["name"]: g["spec"] for g in grants}
        for name in ("harbor-postgres", "harbor-postgres-backup", "harbor-backends",
                     "harbor-nginx", "harbor-exporter", "harbor-vulnerability-exporter", "harbor-image-signing"):
            rule = policy("harbor", name)
            self.assertEqual(rule["policyTypes"], ["Ingress", "Egress"])
            self.assertFalse(rule.get("ingress") or rule.get("egress"))
        names = {doc["metadata"]["name"] for doc in documents(root / "networkpolicy.yaml")}
        self.assertFalse(names & {"harbor-components", "harbor-core-bootstrap"})
        self.assertEqual(policy("harbor", "harbor-backends")["podSelector"]["matchExpressions"], [
            {"key": "app.kubernetes.io/component", "operator": "In", "values": ["redis", "portal"]}])

        def labels(role):
            sa = "harbor-" + role
            result = {"io.cilium.k8s.policy.serviceaccount": sa}
            if role in ("postgres", "postgres-backup"):
                result["app.kubernetes.io/name"] = sa
            else:
                result.update({"app.kubernetes.io/name": "harbor", "app.kubernetes.io/instance": "harbor",
                               "app.kubernetes.io/component": "redis" if role == "valkey" else role})
            return result

        def peer_for(role):
            return {"matchLabels": {"k8s:io.kubernetes.pod.namespace": "harbor", **labels(role)}}

        def ports(port):
            return [{"ports": [{"port": str(port), "protocol": "TCP"}]}]

        for target, port, callers in (
            ("postgres", 5432, ["core", "exporter", "jobservice", "postgres-backup"]),
            ("valkey", 6379, ["core", "exporter", "jobservice", "registry", "trivy"]),
            ("portal", 8080, ["core", "nginx"]),
        ):
            self.assertEqual(specs["harbor-" + target], {
                "endpointSelector": {"matchLabels": labels(target)},
                "ingress": [{"fromEndpoints": [peer_for(c) for c in callers], "toPorts": ports(port)}]})
        self.assertEqual(specs["harbor-postgres-backup-egress"], {
            "endpointSelector": {"matchLabels": labels("postgres-backup")},
            "egress": [{"toEndpoints": [peer_for("postgres")], "toPorts": ports(5432)},
                       {"toEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": "kube-system",
                                        "k8s:k8s-app": "kube-dns", "io.cilium.k8s.policy.serviceaccount": "coredns"}}],
                        "toPorts": [{"ports": [{"port": "53", "protocol": proto} for proto in ("UDP", "TCP")]}]}]})

        dns = specs["harbor-postgres-backup-egress"]["egress"][1]
        proxy_dns = {
            **dns,
            "toPorts": [{**dns["toPorts"][0], "rules": {"dns": [{"matchPattern": "*"}]}}],
        }

        def internal(port, *roles):
            return {"toEndpoints": [peer_for(role) for role in roles], "toPorts": ports(port)}

        def external(*hosts):
            return {"toFQDNs": [{"matchName": host} for host in hosts], "toPorts": ports(443)}

        ghcr = ("ghcr.io", "pkg-containers.githubusercontent.com")
        egress = {
            "core": [
                proxy_dns, internal(8080, "jobservice", "portal", "registry", "trivy"),
                internal(5000, "registry"), internal(5432, "postgres"), internal(6379, "valkey"),
                external("hub.docker.com", "registry-1.docker.io", "auth.docker.io",
                         "production.cloudfront.docker.com", *ghcr, "quay.io", "cdn.quay.io",
                         *(f"cdn0{i}.quay.io" for i in range(1, 7)), "cgr.dev"),
            ],
            "jobservice": [
                proxy_dns, internal(8080, "core", "registry", "trivy"), internal(5000, "registry"),
                internal(5432, "postgres"), internal(6379, "valkey"),
                external("cgr.dev", "9236a389bd48b984df91adc1bc924620.r2.cloudflarestorage.com"),
            ],
            "trivy": [
                proxy_dns, internal(8080, "core"), internal(6379, "valkey"),
                external("mirror.gcr.io", *ghcr, "repo.maven.apache.org"),
            ],
            "registry": [dns, internal(6379, "valkey")],
        }

        traefik = {"k8s:io.kubernetes.pod.namespace": "traefik", "app.kubernetes.io/name": "traefik",
                   "io.cilium.k8s.policy.serviceaccount": "traefik"}
        gateway = {"k8s:io.kubernetes.pod.namespace": "istio-system", "istio": "ingressgateway",
                   "app.kubernetes.io/name": "istio-ingressgateway",
                   "io.cilium.k8s.policy.serviceaccount": "istio-ingressgateway"}
        bootstrap = {"k8s:io.kubernetes.pod.namespace": "harbor", "app.kubernetes.io/name": "harbor",
                     "app.kubernetes.io/component": "bootstrap",
                     "io.cilium.k8s.policy.serviceaccount": "harbor-bootstrap"}
        monitor = {"k8s:io.kubernetes.pod.namespace": "monitoring", "app.kubernetes.io/name": "prometheus",
                   "io.cilium.k8s.policy.serviceaccount": "prometheus-kube-prometheus-prometheus"}
        self.assertEqual(specs["harbor-nginx"], {
            "endpointSelector": {"matchLabels": labels("nginx")},
            "ingress": [{"fromEndpoints": [{"matchLabels": source} for source in (traefik, gateway, bootstrap)],
                         "toPorts": ports(8080)}],
            "egress": [dns, {"toEndpoints": [peer_for("core"), peer_for("portal")], "toPorts": ports(8080)}]})
        self.assertEqual(specs["harbor-exporter"], {
            "endpointSelector": {"matchLabels": labels("exporter")},
            "ingress": [{"fromEndpoints": [{"matchLabels": monitor}], "toPorts": ports(8001)}],
            "egress": [dns, {"toEndpoints": [peer_for("core")], "toPorts": ports(8080)},
                       {"toEndpoints": [peer_for("postgres")], "toPorts": ports(5432)},
                       {"toEndpoints": [peer_for("valkey")], "toPorts": ports(6379)}]})

        scan = {**bootstrap, "app.kubernetes.io/component": "scan-backfill",
                "io.cilium.k8s.policy.serviceaccount": "harbor-scan-backfill"}
        collector = {"app.kubernetes.io/name": "harbor-vulnerability-exporter",
                     "io.cilium.k8s.policy.serviceaccount": "harbor-vulnerability-exporter"}
        metrics = {"k8s:io.kubernetes.pod.namespace": "harbor", **collector}
        self.assertEqual(specs["harbor-vulnerability-exporter"], {
            "endpointSelector": {"matchLabels": collector},
            "ingress": [{"fromEndpoints": [{"matchLabels": monitor}], "toPorts": ports(8080)}],
            "egress": [dns, internal(8080, "core")]})
        for name, callers in (
            ("core", ["nginx", "exporter", "jobservice", "registry", "trivy"]),
            ("jobservice", ["core"]), ("trivy", ["core", "jobservice"]), ("registry", ["core", "jobservice"]),
        ):
            peers = [peer_for(c) for c in callers]
            if name == "core":
                peers.extend({"matchLabels": item} for item in (bootstrap, scan, metrics))
            allowed = ports(8080)
            if name == "registry":
                allowed[0]["ports"].append({"port": "5000", "protocol": "TCP"})
            ingress = [{"fromEndpoints": peers, "toPorts": allowed}]
            if name != "trivy":
                ingress.append({"fromEndpoints": [{"matchLabels": monitor}], "toPorts": ports(8001)})
            self.assertEqual(specs["harbor-" + name], {
                "endpointSelector": {"matchLabels": labels(name)}, "ingress": ingress,
                "egress": egress[name],
            })

    def test_harbor_metrics_accept_only_prometheus(self):
        name = "harbor-vulnerability-exporter"
        deployment, = [item for item in documents(APPS / "harbor/vulnerability-exporter.yaml")
                       if item["kind"] == "Deployment"]
        template = deployment["spec"]["template"]
        self.assertEqual(template["spec"]["serviceAccountName"], name)
        self.assertEqual(template["metadata"]["labels"]["app.kubernetes.io/name"], name)
        self.assertEqual(policy("harbor", name)["podSelector"], {"matchLabels": {"app.kubernetes.io/name": name}})
        self.assertTrue(documents(APPS / "harbor/values.yaml")[0]
                        ["metrics"]["serviceMonitor"]["enabled"])
        vulnerability = next(item for item in documents(APPS / "harbor/vulnerability-exporter.yaml")
                             if item["kind"] == "ServiceMonitor")
        self.assertEqual(vulnerability["metadata"]["labels"]["release"], "prometheus")
        self.assertEqual(vulnerability["spec"]["endpoints"][0]["port"], "metrics")
        namespaces = documents(APPS / "prometheus/values.yaml")[0]["prometheus"]
        self.assertEqual(namespaces["prometheusSpec"]["serviceMonitorNamespaceSelector"]
                         ["matchExpressions"][0]["values"], ["monitoring", "harbor"])

    def test_harbor_and_mastodon_ingress_match_gateway_routes(self):
        gateway = peer("istio-system", labels={"istio": "ingressgateway"})
        nginx, = [rule["spec"] for rule in documents(APPS / "harbor/cilium-networkpolicy.yaml")
                  if rule["metadata"]["name"] == "harbor-nginx"]
        ingress, = nginx["ingress"]
        source, = [peer["matchLabels"] for peer in ingress["fromEndpoints"]
                   if peer["matchLabels"]["k8s:io.kubernetes.pod.namespace"] == "istio-system"]
        self.assertEqual(source["istio"], gateway["podSelector"]["matchLabels"]["istio"])
        self.assertEqual(ingress["toPorts"], [{"ports": [{"protocol": "TCP", "port": "8080"}]}])
        self.assertEqual(policy("mastodon", "mastodon-gateway-ingress")["ingress"], [])
        mastodon = {rule["metadata"]["name"]: rule["spec"]
                    for rule in documents(APPS / "mastodon/cilium-networkpolicy.yaml")}
        for name in ("mastodon-web", "mastodon-streaming"):
            self.assertEqual(mastodon[name]["ingress"][0], {
                "fromEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "istio-system",
                    "io.cilium.k8s.policy.serviceaccount": "istio-ingressgateway",
                    "k8s:istio": gateway["podSelector"]["matchLabels"]["istio"],
                }}],
                "toPorts": [{"ports": [{"protocol": "TCP", "port": "15008"}]}],
            })
        namespace = documents(APPS / "mastodon/namespace.yaml")[0]["metadata"]["labels"]
        self.assertEqual(namespace["istio.io/dataplane-mode"], "ambient")
        for app in ("harbor", "mastodon"):
            route = documents(APPS / app / "virtualservice.yaml")[0]["spec"]
            self.assertEqual(route["gateways"], ["istio-system/tailnet-gateway"])
            destinations = {(backend["destination"]["host"],
                             backend["destination"]["port"]["number"])
                            for rule in route["http"] for backend in rule["route"]}
            self.assertEqual(destinations, {
                "harbor": {("harbor.harbor.svc.cluster.local", 80)},
                "mastodon": {("mastodon-web.mastodon.svc.cluster.local", 3000),
                             ("mastodon-streaming.mastodon.svc.cluster.local", 4000)},
            }[app])
        self.assertEqual(documents(APPS / "istio/tailnet-gateway.yaml")[0]
                         ["spec"]["selector"], gateway["podSelector"]["matchLabels"])


if __name__ == "__main__":
    unittest.main()
