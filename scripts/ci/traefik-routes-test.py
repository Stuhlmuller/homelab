#!/usr/bin/env python3
"""Offline inventory and access-boundary checks for the Traefik cutover."""
import ipaddress
from functools import cache
import json
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
APPS = {
    "uptime-kuma": "uptime-kuma.monitoring:3001",

    "adguard": "adguard-admin.automation:3000",
    "affine": "affine.affine:3010",
    "argocd": "argocd-server.argocd:80",
    "bazarr": "bazarr.media:6767",
    "cleanuparr": "cleanuparr.media:11011",
    "maintainerr": "maintainerr.media:6246",
    "compass": "compass.monitoring:8080",
    "deluge": "deluge.media:8112",
    "dispatcharr": "dispatcharr.media:9191",
    "fleet": "fleet.fleet:8080",
    "grafana": "grafana.monitoring:80",
    "harbor": "harbor.harbor:80",
    "immich": "immich.immich:2283",
    "sure": "sure.sure:3000",
    "kagent": "kagent-ui.kagent:8080",
    "langfuse": "langfuse-web.langfuse:3000",
    "litellm": "litellm.ai:4000",
    "n8n": "n8n.automation:5678",
    "nofx": "nofx-frontend.nofx:80",
    "openclaw": "openclaw.ai:8080",
    "policy-bot": "policy-bot.automation:8080",
    "prowlarr": "prowlarr.media:9696",
    "radarr": "radarr.media:7878",
    "seerr": "seerr.media:5055",
    "sonarr": "sonarr.media:8989",
}


NODE_REGISTRY_SOURCES = [
    "10.1.0.199/32", "10.1.0.200/32", "10.1.0.201/32", "10.1.0.202/32",
    "10.245.0.59/32", "10.245.1.101/32", "10.245.2.117/32", "10.245.3.92/32",
]


@cache
def read_yaml(relative):
    return json.loads(subprocess.check_output(
        ["yq", "-o=json", ".", str(ROOT / relative)], text=True))


HTTP = read_yaml("clusters/homelab/apps/traefik/routes.yaml")["http"]
ROUTERS = HTTP["routers"]


@cache
def traefik_resources():
    overlay = ROOT / "clusters/homelab/apps/traefik"
    rendered = subprocess.check_output(["kubectl", "kustomize", str(overlay)], text=True)
    return json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "[.]", "-"], input=rendered, text=True))


class EgressTests(unittest.TestCase):
    # Keep dormant routes visible in the inventory without authorizing them.
    held = {"bazarr", "bulldozer", "cleanuparr", "codex-cloud-signer", "dispatcharr",
            "kagent", "maintainerr", "nofx", "oce-api", "openclaw", "sure"}

    # Router service, Service host and port, Pod name label, account, wire port,
    # and optional Pod component and instance labels.
    origins = (
        ("adguard", "adguard-admin.automation:3000", "adguard", "adguard", 3000),
        ("affine", "affine.affine:3010", "affine", "affine", 15008, "server"),
        ("argocd", "argocd-server.argocd:80", "argocd-server", "argocd-server", 8080),
        ("bazarr", "bazarr.media:6767", "bazarr", "bazarr", 6767),
        ("bulldozer", "bulldozer.automation:8080", "bulldozer", "default", 15008),
        ("cleanuparr", "cleanuparr.media:11011", "cleanuparr", "cleanuparr", 11011),
        ("codex-cloud-signer", "codex-cloud-signer.automation:8080", "codex-cloud-signer", "default", 8080),
        ("compass", "compass.monitoring:8080", "homepage", "homepage", 15008, None, "compass"),
        ("deluge", "deluge.media:8112", "deluge", "deluge", 8112),
        ("dispatcharr", "dispatcharr.media:9191", "dispatcharr", "dispatcharr", 15008),
        ("fleet", "fleet.fleet:8080", "fleet", "fleet", 15008, "server"),
        ("grafana", "grafana.monitoring:80", "grafana", "grafana", 15008),
        ("harbor", "harbor.harbor:80", "harbor", "harbor-nginx", 8080, "nginx", "harbor"),
        ("immich", "immich.immich:2283", "immich", "immich", 15008),
        ("kagent", "kagent-ui.kagent:8080", "kagent", "kagent-ui", 15008, "ui", "kagent"),
        ("langfuse", "langfuse-web.langfuse:3000", "langfuse", "langfuse", 15008, "web", "langfuse"),
        ("litellm", "litellm.ai:4000", "litellm", "litellm", 15008),
        ("maintainerr", "maintainerr.media:6246", "maintainerr", "maintainerr", 6246),
        ("mastodon", "istio-ingressgateway.istio-system:443",
         "istio-ingressgateway", "istio-ingressgateway", 443),
        ("n8n", "n8n.automation:5678", "n8n", "n8n", 15008),
        ("nofx", "nofx-frontend.nofx:80", "nofx", "nofx-frontend", 15008, "frontend"),
        ("oce-api", "openclaw-enterprise-api.openclaw-system:8080",
         "openclaw-enterprise", "openclaw-enterprise-api", 8080, "api", "oce"),
        ("openclaw", "openclaw.ai:8080", "openclaw", "openclaw", 15008),
        ("policy-bot", "policy-bot.automation:8080", "policy-bot", "policy-bot", 15008),
        ("prowlarr", "prowlarr.media:9696", "prowlarr", "prowlarr", 15008),
        ("radarr", "radarr.media:7878", "radarr", "radarr", 15008),
        ("seerr", "seerr.media:5055", "seerr", "seerr", 15008),
        ("sonarr", "sonarr.media:8989", "sonarr", "sonarr", 15008),
        ("sure", "sure.sure:3000", "sure", "sure", 15008),
        ("uptime-kuma", "uptime-kuma.monitoring:3001", "uptime-kuma", "uptime-kuma", 15008),
    )

    @classmethod
    def setUpClass(cls):
        resources = traefik_resources()
        cls.policy, = [resource for resource in resources
                       if resource["kind"] == "CiliumNetworkPolicy"
                       and resource["metadata"]["name"] == "traefik-egress"]
        route_config, = [resource for resource in resources if resource["kind"] == "ConfigMap"
                         and resource["metadata"]["name"] == "traefik-routes"]
        cls.http = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".http", "-"], input=route_config["data"]["routes.yaml"], text=True))

    def test_routed_services_match_egress_inventory(self):
        services = self.http["services"]
        routed = {router["service"] for router in self.http["routers"].values()}
        self.assertEqual(routed, set(services))
        self.assertLessEqual(self.held, routed)
        self.assertCountEqual(routed, [origin[0] for origin in self.origins])
        for name, authority, *_ in self.origins:
            with self.subTest(service=name):
                host, port = authority.split(":")
                scheme = "https" if name == "mastodon" else "http"
                self.assertEqual(services[name]["loadBalancer"]["servers"],
                                 [{"url": f"{scheme}://{host}.svc.cluster.local:{port}"}])

    def test_audited_egress_is_only_for_traefik_to_exact_origins(self):
        self.assertEqual(self.policy["metadata"]["namespace"], "traefik")
        spec = self.policy["spec"]
        self.assertEqual(set(spec), {"endpointSelector", "enableDefaultDeny", "egress"})
        self.assertEqual(spec["endpointSelector"], {"matchLabels": {
            "k8s:app.kubernetes.io/name": "traefik",
            "k8s:app.kubernetes.io/instance": "traefik",
            "io.cilium.k8s.policy.serviceaccount": "traefik",
        }})
        self.assertEqual(spec["enableDefaultDeny"], {"ingress": False, "egress": True})
        expected = [
            ({"k8s:io.kubernetes.pod.namespace": "kube-system",
              "k8s:k8s-app": "kube-dns",
              "io.cilium.k8s.policy.serviceaccount": "coredns"}, {"port": "53", "protocol": protocol})
            for protocol in ("TCP", "UDP")
        ]
        for name, authority, app, account, port, *extra_labels in self.origins:
            if name in self.held:
                continue
            self.assertNotEqual(account, "default")
            labels = {
                "k8s:io.kubernetes.pod.namespace": authority.split(":")[0].split(".")[1],
                "k8s:app.kubernetes.io/name": app,
                "io.cilium.k8s.policy.serviceaccount": account,
            }
            for label, value in zip(("component", "instance"), extra_labels):
                if value:
                    labels[f"k8s:app.kubernetes.io/{label}"] = value
            if name == "mastodon":
                labels["k8s:istio"] = "ingressgateway"
            expected.append((labels, {"port": str(port), "protocol": "TCP"}))

        actual = []
        for rule in spec["egress"]:
            self.assertEqual(set(rule), {"toEndpoints", "toPorts"})
            for peer in rule["toEndpoints"]:
                self.assertEqual(set(peer), {"matchLabels"})
                for ports in rule["toPorts"]:
                    self.assertEqual(set(ports), {"ports"})
                    actual.extend((peer["matchLabels"], port) for port in ports["ports"])
        self.assertCountEqual(actual, expected)


class RouteTests(unittest.TestCase):
    def test_retired_multica_has_no_router_or_upstream(self):
        self.assertNotIn("multica", json.dumps(HTTP).lower())

    def test_funnel_proxy_classes_are_explicit_per_parent(self):
        manifest = ROOT / "clusters/homelab/apps/traefik/funnel.yaml"
        ingresses = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", str(manifest)], text=True))
        selected = {}
        for obj in ingresses:
            metadata = obj["metadata"]
            proxy = metadata.get("labels", {}).get("tailscale.com/proxy-class")
            if proxy is not None:
                self.assertEqual(obj["kind"], "Ingress")
                self.assertEqual(metadata["namespace"], "traefik")
                self.assertNotIn(metadata["name"], selected)
                selected[metadata["name"]] = proxy
        self.assertEqual(selected, {
            "codex-signer": "codex-signer",
            "n8n-webhook": "harbor-proxy",
            "bulldozer-hook": "harbor-proxy",
            "policy-bot-hook": "harbor-proxy",
        })

    def test_signer_proxy_class_uses_shared_digest_and_rejects_invalid_pins(self):
        chart = ROOT / "clusters/homelab/apps/tailscale/proxyclasses"
        values = ROOT / "clusters/homelab/apps/tailscale/values.yaml"
        command = ["helm", "template", "tailscale-proxyclasses", str(chart),
                   "--namespace", "tailscale", "--values", str(values)]
        rendered = subprocess.check_output(command, text=True)
        documents = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered, text=True))
        proxy, = [item for item in documents if item["metadata"]["name"] == "codex-signer"]
        self.assertEqual(proxy["kind"], "ProxyClass")
        self.assertEqual(proxy["metadata"], {"name": "codex-signer"})
        image = read_yaml(str(values))["proxyConfig"]["image"]
        proxy_image = f"harbor.stinkyboi.com/proxy-dockerhub/tailscale/tailscale@{image['digest']}"
        container = {"image": proxy_image, "imagePullPolicy": "Always"}
        self.assertEqual(proxy["spec"], {"statefulSet": {"pod": {
            "imagePullSecrets": [{"name": "harbor-proxy-dockerhub-pull"}],
            "nodeSelector": {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"},
            "tailscaleInitContainer": container,
            "tailscaleContainer": container}}})
        origin = "docker.io/tailscale/tailscale"
        mirror = "harbor.stinkyboi.com/mirror/" + origin
        for repository in (origin, mirror):
            rendered = subprocess.check_output(
                [*command, "--set-string", f"proxyConfig.image.repository={repository}"], text=True)
            self.assertIn(proxy_image, rendered)
            self.assertNotIn("/mirror/harbor.", rendered)
        invalid = subprocess.run(
            [*command, "--set-string", "proxyConfig.image.repository=docker.io/other/image"],
            capture_output=True, text=True, check=False)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("unexpected proxyConfig.image.repository", invalid.stderr)
        for digest in ("", "latest", "sha256:short", image["digest"].upper(),
                       image["digest"] + "extra"):
            with self.subTest(digest=digest):
                result = subprocess.run(
                    [*command, "--set-string", f"proxyConfig.image.digest={digest}"],
                    capture_output=True, text=True, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("proxyConfig.image.digest", result.stderr)
                self.assertFalse(result.stdout.strip())

    def test_controller_rolls_out_without_a_fixed_hostname(self):
        values = read_yaml("clusters/homelab/apps/traefik/values.yaml")
        controller = values["controllers"]["traefik"]
        self.assertNotIn("kubernetes.io/hostname", controller["pod"].get("nodeSelector", {}))
        self.assertEqual(controller["strategy"], "RollingUpdate")
        self.assertEqual(controller["rollingUpdate"]["surge"], 1)
        self.assertEqual(controller["rollingUpdate"]["unavailable"], "0%")

    def test_adguard_is_private_authenticated_backend_with_tls_coverage(self):
        self.assertEqual(ROUTERS["adguard"], {"entryPoints": ["websecure"],
                         "rule": "Host(`adguard.stinkyboi.com`)", "service": "adguard", "tls": {}})
        self.assertEqual([name for name, route in ROUTERS.items()
                          if route.get("service") == "adguard"], ["adguard"])
        cert = read_yaml("clusters/homelab/apps/traefik/certificate.yaml")["spec"]["dnsNames"]
        self.assertIn("*.stinkyboi.com", cert)

    def test_maintainerr_access_is_private_and_peer_scoped(self):
        self.assertEqual(ROUTERS["maintainerr"], {
            "entryPoints": ["websecure"], "rule": "Host(`maintainerr.stinkyboi.com`)",
            "service": "maintainerr", "tls": {}})
        self.assertEqual([name for name, route in ROUTERS.items()
                          if route.get("service") == "maintainerr"], ["maintainerr"])
        private = read_yaml("clusters/homelab/apps/traefik/values.yaml")["service"]["private"]
        self.assertEqual(private["loadBalancerClass"], "tailscale")
        self.assertEqual(private["annotations"]["tailscale.com/proxy-class"], "harbor-proxy")
        self.assertEqual(private["annotations"]["tailscale.com/tags"], "tag:homelab-ingress")
        policies = json.loads(subprocess.check_output([
            "yq", "ea", "-o=json", "[.]",
            str(ROOT / "clusters/homelab/apps/maintainerr/networkpolicy.yaml")], text=True))
        policy, = [item for item in policies if item["metadata"]["name"] == "maintainerr"]
        self.assertEqual(policy["spec"]["ingress"][0]["ports"], [{"port": 6246, "protocol": "TCP"}])
        self.assertEqual(policy["spec"]["ingress"][0]["from"], [
            {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "traefik"}},
             "podSelector": {"matchLabels": {"app.kubernetes.io/name": "traefik"}}},
            {"podSelector": {"matchLabels": {"app.kubernetes.io/name": "maintainerr"}}},
            {"podSelector": {"matchLabels": {"app.kubernetes.io/name": "maintainerr-reconcile"}}}])

    def test_complete_private_inventory_and_direct_backends(self):
        controls = {"oce-native-admin", "mastodon"}
        self.assertEqual(set(ROUTERS), set(APPS) | controls |
                         {"n8n-webhook", "policy-bot-hook", "bulldozer-hook", "codex-signer", "harbor-registry"})
        for app, backend in APPS.items():
            with self.subTest(app=app):
                router = ROUTERS[app]
                self.assertEqual(router["entryPoints"], ["websecure"])
                self.assertEqual(router["tls"], {})
                self.assertEqual(router["service"], app)
                host = f"Host(`{app}.stinkyboi.com`)"
                if app not in {"fleet", "immich", "cleanuparr", "sure"}:
                    self.assertEqual(router["rule"], host)
                service, port = backend.split(":")
                self.assertEqual(HTTP["services"][app]["loadBalancer"], {
                    "servers": [{"url": f"http://{service}.svc.cluster.local:{port}"}]})
        for name in controls:
            self.assertEqual(ROUTERS[name]["entryPoints"], ["websecure"])
            self.assertEqual(ROUTERS[name]["tls"], {})

    def test_private_harbor_transport_keeps_tls_service_and_full_route(self):
        private = read_yaml("clusters/homelab/apps/traefik/values.yaml")["service"]["private"]
        self.assertEqual(private["ports"]["https"], {"port": 443, "targetPort": 8443})
        self.assertEqual(ROUTERS["harbor"], {
            "entryPoints": ["websecure"],
            "rule": "Host(`harbor.stinkyboi.com`)",
            "service": "harbor",
            "tls": {},
        })

    def test_fleet_setup_has_no_router(self):
        rule = ROUTERS["fleet"]["rule"]
        self.assertEqual(rule, "Host(`fleet.stinkyboi.com`) && "
                         "!PathRegexp(`^/(api/(v1/)?)?setup(/|$)`)")
        self.assertEqual(ROUTERS["fleet"]["middlewares"], ["reject-ambiguous-paths"])
        self.assertEqual(HTTP["middlewares"]["reject-ambiguous-paths"],
                         {"encodedCharacters": {"allowEncodedSlash": False}})
        blocked = re.compile(re.search(r"PathRegexp\(`(.*)`\)", rule)[1])
        for base in ("/setup", "/api/setup", "/api/v1/setup"):
            for suffix in ("", "/", "/anything"):
                self.assertIsNotNone(blocked.search(base + suffix))
        for path in ("/", "/login", "/api/v1/fleet", "/mdm/apple/mdm",
                     "/api/v1/osquery/enroll"):
            self.assertIsNone(blocked.search(path))
        # An alternate Fleet router would bypass the setup exclusions.
        self.assertEqual([name for name, route in ROUTERS.items()
                          if "fleet.stinkyboi.com" in route["rule"]], ["fleet"])

    def test_sure_signup_routes_are_only_available_to_cluster_operators(self):
        rule = re.fullmatch(r"Host\(`sure\.stinkyboi\.com`\) && !PathRegexp\(`([^`]+)`\)",
                            ROUTERS["sure"]["rule"])
        self.assertIsNotNone(rule)
        excluded = re.compile(rule.group(1))
        for path in ("/registration", "/registration/new", "/registration.json",
                     "/api/v1/auth/signup", "/api/v1/auth/signup.json"):
            with self.subTest(path=path):
                self.assertRegex(path, excluded)
        for path in ("/up", "/api/v1/auth/login.json", "/registration-status"):
            with self.subTest(path=path):
                self.assertNotRegex(path, excluded)
        self.assertEqual([name for name, route in ROUTERS.items()
                          if route.get("service") == "sure"], ["sure"])

    def test_immich_setup_routes_are_only_available_to_cluster_operators(self):
        router = ROUTERS["immich"]
        self.assertEqual(router["rule"], "Host(`immich.stinkyboi.com`) && "
                         "!PathRegexp(`(?i)^/+api/+(auth/+admin-sign-up|"
                         "admin/+database-backups/+start-restore)(/|$)`)")
        self.assertEqual(router["middlewares"], ["reject-ambiguous-paths"])
        self.assertEqual([name for name, route in ROUTERS.items()
                          if "immich.stinkyboi.com" in route["rule"]], ["immich"])
        blocked = re.compile(re.search(r"PathRegexp\(`(.*)`\)", router["rule"])[1])
        for path in ("/api/auth/admin-sign-up", "/API//auth/admin-sign-up/",
                     "/api/admin/database-backups/start-restore"):
            self.assertIsNotNone(blocked.search(path))
        for path in ("/api/auth/login", "/api/server/ping", "/api/assets"):
            self.assertIsNone(blocked.search(path))

    def test_funnel_is_only_the_reviewed_callbacks(self):
        public = {name: route for name, route in ROUTERS.items()
                  if "funnel" in route["entryPoints"]}
        self.assertEqual(set(public), {"n8n-webhook", "policy-bot-hook", "bulldozer-hook", "codex-signer"})
        self.assertEqual(public.pop("codex-signer"), {
            "entryPoints": ["funnel"],
            "rule": "Host(`codex-signer.tail67beb.ts.net`) && Path(`/webhooks/tailscale`) && Method(`POST`)",
            "middlewares": ["reject-ambiguous-paths", "codex-webhook-limit", "codex-webhook-body"],
            "service": "codex-cloud-signer",
        })
        expected = {
            "n8n-webhook": ("n8n", "PathRegexp(`^/(webhook|webhook-test|webhook-waiting)(/|$)`) && "
                            "!PathRegexp(`(?i)^/webhook/+7d4342d3-103b-437a-a941-811a75dacb2f/*$`)"),
            "policy-bot-hook": ("policy-bot", "Path(`/api/github/hook`)"),
            "bulldozer-hook": ("bulldozer", "Path(`/api/github/hook`)"),
        }
        for name, (service, paths) in expected.items():
            self.assertEqual(public[name], {
                "entryPoints": ["funnel"],
                "rule": f"Host(`{name}.tail67beb.ts.net`) && {paths}",
                "middlewares": ["reject-ambiguous-paths"],
                "service": service,
            })
        matchers = re.findall(r"PathRegexp\(`(.*?)`\)", public["n8n-webhook"]["rule"])
        self.assertEqual(len(matchers), 2)
        allowed, denied = map(re.compile, matchers)
        for base in ("/webhook", "/webhook-test", "/webhook-waiting"):
            for suffix in ("", "/", "/workflow-id"):
                self.assertIsNotNone(allowed.search(base + suffix))
        for path in ("/webhook/7d4342d3-103b-437a-a941-811a75dacb2f",
                     "/webhook//7d4342d3-103b-437a-a941-811a75dacb2f/",
                     "/webhook/7D4342D3-103B-437A-A941-811A75DACB2F"):
            self.assertIsNotNone(denied.search(path))
        for path in ("/webhook/other-id", "/webhook/f3e12cbd-1d01-4ef0-b24e-d68741ea898b/webhook",
                     "/webhook-test/7d4342d3-103b-437a-a941-811a75dacb2f",
                     "/webhook/7d4342d3-103b-437a-a941-811a75dacb2f-other"):
            self.assertIsNone(denied.search(path))
        for path in ("/", "/rest/settings", "/rest/login", "/healthz",
                     "/webhook-admin", "/webhook-test-admin", "/webhook-waiting-admin"):
            self.assertIsNone(allowed.search(path))
        legacy = read_yaml("clusters/homelab/apps/policy-bot/virtualservice-webhook.yaml")
        self.assertEqual(legacy["spec"]["http"][0]["match"],
                         [{"uri": {"exact": "/api/github/hook"}}])

    def test_retired_control_plane_has_no_router_or_backend(self):
        retired = {"cordium", "octelium-cluster", "octelium-alias",
                   "octelium-api", "octelium-console", "oce-console"}
        self.assertFalse(retired.intersection(ROUTERS))
        self.assertFalse(retired.intersection(HTTP["services"]))
        self.assertNotIn("octelium-canonical-host", HTTP["middlewares"])
        self.assertEqual(HTTP["serversTransports"], {"mastodon": {"serverName": "mastodon.stinkyboi.com"}})
        cert_names = set(read_yaml("clusters/homelab/apps/traefik/certificate.yaml")["spec"]["dnsNames"])
        self.assertTrue({"console.oce.stinkyboi.com", "*.cordium.stinkyboi.com"}.isdisjoint(cert_names))
        self.assertIn("*.agents.oce.stinkyboi.com", cert_names)
        self.assertEqual(ROUTERS["oce-native-admin"]["rule"],
                         r"HostRegexp(`^agent-[0-9a-f]{32}\.agents\.oce\.stinkyboi\.com$`)")
        self.assertEqual(ROUTERS["oce-native-admin"]["service"], "oce-api")
        self.assertEqual(HTTP["services"]["oce-api"]["loadBalancer"], {
            "servers": [{"url": "http://openclaw-enterprise-api.openclaw-system.svc.cluster.local:8080"}]})
        self.assertEqual({route["service"] for route in ROUTERS.values()},
                         set(HTTP["services"]))

    def test_hbone_cannot_bypass_the_ingress_network_policy(self):
        policy = read_yaml("clusters/homelab/apps/traefik/authorizationpolicy.yaml")["spec"]
        self.assertEqual(policy["action"], "ALLOW")
        self.assertEqual(policy["rules"], [
            {"from": [{"source": {"principals": [
                "cluster.local/ns/argocd/sa/argocd-image-updater"]}}],
             "to": [{"operation": {"ports": ["8443"]}}]},
            {"from": [{"source": {"notPrincipals": ["*"]}}],
             "to": [{"operation": {"ports": ["8000", "8080", "8443"]}}]},
            {"from": [{"source": {"notPrincipals": ["*"],
                                    "ipBlocks": NODE_REGISTRY_SOURCES}}],
             "to": [{"operation": {"ports": ["9443"]}}]},
            {"from": [{"source": {"principals": [
                "cluster.local/ns/automation/sa/renovate"]}}],
             "to": [{"operation": {"ports": ["9443"]}}]},
            {"from": [{"source": {"principals": [
                "cluster.local/ns/harbor/sa/harbor-image-signer"]}}],
             "to": [{"operation": {"ports": ["9443"]}}]},
            {"from": [{"source": {"notPrincipals": ["*"]}}],
             "to": [{"operation": {"ports": ["9000"]}}]},
        ])

    def test_authenticated_callers_are_scoped_to_their_listener(self):
        policy = read_yaml("clusters/homelab/apps/traefik/authorizationpolicy.yaml")["spec"]
        authenticated = {
            (principal, port)
            for rule in policy["rules"]
            for peer in rule.get("from", [])
            for principal in peer["source"].get("principals", [])
            for target in rule["to"]
            for port in target["operation"]["ports"]
        }
        connector = "cluster.local/ns/octelium-client/sa/octelium-client"
        renovate = "cluster.local/ns/automation/sa/renovate"
        signer = "cluster.local/ns/harbor/sa/harbor-image-signer"
        updater = "cluster.local/ns/argocd/sa/argocd-image-updater"
        self.assertEqual(authenticated, {(renovate, "9443"), (signer, "9443"), (updater, "8443")})
        for identity, port in (
            (updater, "9443"), (updater, "8080"), ("cluster.local/ns/argocd/sa/default", "8443"),
            ("cluster.local/ns/octelium-client/sa/default", "8443"),
            ("cluster.local/ns/default/sa/octelium-client", "8443"),
            (connector, "8000"), (connector, "8080"), (connector, "8443"), (connector, "9443"),
            ("cluster.local/ns/automation/sa/default", "9443"),
            ("cluster.local/ns/default/sa/renovate", "9443"),
            (renovate, "8000"), (renovate, "8080"), (renovate, "8443"),
            (signer, "8000"), (signer, "8080"), (signer, "8443"),
            ("cluster.local/ns/harbor/sa/harbor", "9443"),
            ("cluster.local/ns/automation/sa/harbor-image-signer", "9443"),
        ):
            self.assertNotIn((identity, port), authenticated)
        network = read_yaml("clusters/homelab/apps/traefik/networkpolicy.yaml")["spec"]
        ingress_namespaces = {
            peer.get("namespaceSelector", {}).get("matchLabels", {}).get("kubernetes.io/metadata.name")
            for rule in network["ingress"] for peer in rule.get("from", [])
        }
        self.assertTrue({"octelium", "octelium-client"}.isdisjoint(ingress_namespaces))

    def test_affine_and_fleet_traefik_use_authenticated_hbone_only(self):
        for app, port in [("affine", 3010), ("fleet", 8080)]:
            with self.subTest(app=app):
                def resource(file, name):
                    docs = json.loads(subprocess.check_output([
                        "yq", "ea", "-o=json", "[.]",
                        str(ROOT / f"clusters/homelab/apps/{app}/{file}.yaml")], text=True))
                    match, = [o for o in docs if o["metadata"]["name"] == name]
                    return match["spec"]

                server = resource("networkpolicy", app + "-server")
                self.assertEqual(server["ingress"], [{
                    "from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                    "ports": [{"protocol": "TCP", "port": port}],
                }])
                tunnel, = resource("cilium-networkpolicy", app)["ingress"]
                self.assertEqual(tunnel["toPorts"], [{"ports": [{"protocol": "TCP", "port": "15008"}]}])
                self.assertIn({"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "traefik",
                    "app.kubernetes.io/name": "traefik",
                    "io.cilium.k8s.policy.serviceaccount": "traefik",
                }}, tunnel["fromEndpoints"])
                self.assertEqual(resource("authorizationpolicy", app + "-strict"), {"mtls": {"mode": "STRICT"}})
                name = "affine-server-allow-gateway" if app == "affine" else "fleet-server"
                auth = resource("authorizationpolicy", name)
                self.assertEqual(auth["selector"], server["podSelector"])
                self.assertEqual(auth["action"], "ALLOW")
                rule, = auth["rules"]
                self.assertEqual(rule["to"], [{"operation": {"ports": [str(port)]}}])
                source, = rule["from"]
                self.assertIn("cluster.local/ns/traefik/sa/traefik", source["source"]["principals"])

    def test_callbacks_and_model_gateway_require_the_traefik_identity(self):
        for app, port in (("policy-bot", 8080), ("n8n", 5678), ("litellm", 4000)):
            with self.subTest(app=app):
                filename = "networkpolicy" if app == "policy-bot" else "server-networkpolicy"
                policies = json.loads(subprocess.check_output([
                    "yq", "ea", "-o=json", "[.]",
                    str(ROOT / f"clusters/homelab/apps/{app}/{filename}.yaml")], text=True))
                ingress, = [p["spec"]["ingress"] for p in policies if p["kind"] == "NetworkPolicy"]
                self.assertEqual(ingress, [{"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
                                            "ports": [{"protocol": "TCP", "port": port}]}])
                tunnel, = [p["spec"]["ingress"] for p in policies if p["kind"] == "CiliumNetworkPolicy"]
                rule, = tunnel
                self.assertEqual(rule["toPorts"], [{"ports": [{"protocol": "TCP", "port": "15008"}]}])
                self.assertIn({"matchLabels": {"k8s:io.kubernetes.pod.namespace": "traefik",
                                               "io.cilium.k8s.policy.serviceaccount": "traefik"}},
                              rule["fromEndpoints"])

    def test_ambient_app_policies_separate_hbone_from_cleartext_sources(self):
        for app, name, port in (("nofx", "nofx-frontend", 80),
                                ("openclaw", "openclaw", 8080),
                                ("bulldozer", "bulldozer", 8080)):
            with self.subTest(app=app):
                policies = json.loads(subprocess.check_output([
                    "yq", "ea", "-o=json", "[.]",
                    str(ROOT / f"clusters/homelab/apps/{app}/networkpolicy.yaml")], text=True))
                policy, = [item for item in policies if item["metadata"]["name"] == name]
                ingress = policy["spec"]["ingress"]
                self.assertEqual([rule for rule in ingress if not rule.get("from")],
                                 [{"ports": [{"protocol": "TCP", "port": 15008}]}])
                cleartext, = [rule for rule in ingress if rule.get("from")]
                self.assertEqual(cleartext["ports"], [{"protocol": "TCP", "port": port}])
                self.assertIn({
                    "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "traefik"}},
                    "podSelector": {"matchLabels": {"app.kubernetes.io/name": "traefik"}},
                }, cleartext["from"])

    def test_node_identities_reach_only_the_registry_listener(self):
        grant, = [doc for doc in traefik_resources() if doc["kind"] == "CiliumNetworkPolicy"
                  and doc["metadata"]["name"] == "traefik-registry-node"]
        self.assertEqual(grant["metadata"]["namespace"], "traefik")
        self.assertEqual(grant["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "traefik",
                "app.kubernetes.io/instance": "traefik",
                "app.kubernetes.io/controller": "traefik",
                "io.cilium.k8s.policy.serviceaccount": "traefik",
            }},
            "ingress": [
                {"fromEntities": ["host", "remote-node"],
                 "toPorts": [{"ports": [{"port": "9443", "protocol": "TCP"}]}]},
                {"fromCIDR": ["169.254.7.127/32"],
                 "toPorts": [{"ports": [{"port": "9443", "protocol": "TCP"}]}]},
            ],
        })

    def test_traefik_only_accepts_named_proxy_and_registry_callers(self):
        docs = traefik_resources()
        policy, = [doc["spec"] for doc in docs if doc["kind"] == "NetworkPolicy"]
        self.assertEqual(policy["policyTypes"], ["Ingress"])
        self.assertEqual(policy["ingress"], [
            {"from": [{"namespaceSelector": {"matchLabels": {
                "kubernetes.io/metadata.name": "openclaw-system"}},
                "podSelector": {"matchLabels": {"app.kubernetes.io/name": "oce-journal-operator"}}}],
             "ports": [{"protocol": "TCP", "port": 8443}]},
            {"from": [{"ipBlock": {"cidr": source}} for source in NODE_REGISTRY_SOURCES],
             "ports": [{"protocol": "TCP", "port": 9443}]},
            {"from": [{"ipBlock": {"cidr": "169.254.7.127/32"}}],
             "ports": [{"protocol": "TCP", "port": 9000}]},
        ])
        for cidr in NODE_REGISTRY_SOURCES:
            net = ipaddress.ip_network(cidr)
            self.assertEqual(net.prefixlen, 32)
            self.assertFalse(net.overlaps(ipaddress.ip_network("10.244.0.0/16")))

        grant, = [doc for doc in docs if doc["kind"] == "CiliumNetworkPolicy"
                  and doc["metadata"]["name"] == "traefik-proxy-ingress"]
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        proxy = {namespace: "tailscale", account: "proxies", "k8s:tailscale.com/managed": "true",
                 "k8s:tailscale.com/parent-resource-ns": "traefik"}
        parent = "k8s:tailscale.com/parent-resource"
        self.assertEqual(grant["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "traefik", "app.kubernetes.io/instance": "traefik",
                "app.kubernetes.io/controller": "traefik", account: "traefik",
            }},
            "ingress": [
                {"fromEndpoints": [{"matchLabels": {
                    **proxy, parent + "-type": "svc", parent: "traefik-private"}}],
                 "toPorts": [{"ports": [{"port": port, "protocol": "TCP"} for port in ("8000", "8443")]}]},
                {"fromEndpoints": [{"matchLabels": {**proxy, parent + "-type": "ingress"},
                                    "matchExpressions": [{"key": parent, "operator": "In",
                                        "values": ["n8n-webhook", "policy-bot-hook", "bulldozer-hook", "codex-signer"]}]}],
                 "toPorts": [{"ports": [{"port": "8080", "protocol": "TCP"}]}]},
                {"fromEndpoints": [{"matchLabels": {
                    namespace: ns, account: sa, "app.kubernetes.io/name": sa,
                }} for ns, sa in (("automation", "renovate"), ("harbor", "harbor-image-signer"))],
                 "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}]},
            ],
        })

    def assert_private_https_peer(self, peer, instance, port):
        app = "clusters/homelab/apps/traefik"
        self.assertIn(f"{peer}-ingress.yaml",
                      read_yaml(f"{app}/kustomization.yaml")["resources"])
        policy = read_yaml(f"{app}/{peer}-ingress.yaml")
        self.assertEqual(policy["kind"], "CiliumNetworkPolicy")
        self.assertEqual(policy["metadata"]["namespace"], "traefik")
        self.assertEqual(policy["metadata"]["name"], f"traefik-{peer}")
        self.assertEqual(policy["spec"], {
            "endpointSelector": {"matchLabels": {
                "app.kubernetes.io/name": "traefik",
                "io.cilium.k8s.policy.serviceaccount": "traefik",
            }},
            "ingress": [{
                "fromEndpoints": [{"matchLabels": {
                    "k8s:io.kubernetes.pod.namespace": "argocd",
                    "io.cilium.k8s.policy.serviceaccount": f"argocd-{peer}",
                    "app.kubernetes.io/name": f"argocd-{peer}",
                    "app.kubernetes.io/instance": instance,
                }}],
                "toPorts": [{"ports": [{"port": port, "protocol": "TCP"}]}],
            }],
        })

    def test_image_updater_reaches_only_private_https_over_hbone(self):
        self.assert_private_https_peer("image-updater", "argocd-image-updater", "15008")

    def test_repo_server_reaches_only_private_https_on_traefik(self):
        self.assert_private_https_peer("repo-server", "argocd", "8443")

    def test_renovate_uses_only_the_registry_listener_and_its_own_identity(self):
        registry = read_yaml("clusters/homelab/apps/traefik/values.yaml")["service"]["registry"]
        self.assertEqual(registry["clusterIP"], "10.96.0.50")
        self.assertEqual(registry["type"], "ClusterIP")
        self.assertEqual(registry["ports"], {
            "https": {"port": 443, "targetPort": 9443},
            "ghcr-https": {"port": 5443, "targetPort": 9443},
            "quay-https": {"port": 5445, "targetPort": 9443},
        })
        service = read_yaml("clusters/homelab/apps/traefik/values.yaml")["service"]
        self.assertFalse(any(port["port"] in (5443, 5445) for name, exposed in service.items()
                             if name != "registry" for port in exposed["ports"].values()))
        account = read_yaml("clusters/homelab/apps/renovate/serviceaccount.yaml")
        self.assertEqual(account["metadata"]["name"], "renovate")
        self.assertEqual(account["metadata"]["namespace"], "automation")
        self.assertFalse(account["automountServiceAccountToken"])
        resources = read_yaml("clusters/homelab/apps/renovate/kustomization.yaml")["resources"]
        self.assertIn("serviceaccount.yaml", resources)
        cronjob = read_yaml("clusters/homelab/apps/renovate/cronjob.yaml")
        pod = cronjob["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], "renovate")
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertEqual(pod["hostAliases"], [{
            "ip": "10.96.0.50", "hostnames": ["harbor.stinkyboi.com"]}])

    def test_node_registry_has_no_dashboard_or_other_app_route(self):
        registry = {name: route for name, route in ROUTERS.items()
                    if "registry" in route["entryPoints"]}
        self.assertEqual(registry, {"harbor-registry": {
            "entryPoints": ["registry"],
            "rule": "Host(`harbor.stinkyboi.com`) && "
                    "(Path(`/v2`) || PathPrefix(`/v2/`) || Path(`/service/token`))",
            "middlewares": ["reject-ambiguous-paths"],
            "service": "harbor", "tls": {},
        }})


if __name__ == "__main__":
    unittest.main()
