#!/usr/bin/env python3
"""Validate AdGuard manifests and render its secret template with synthetic data."""
from functools import cache
import importlib.util
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/adguard"
REPOSITORY = "harbor.stinkyboi.com/proxy-dockerhub/adguard/adguardhome"
# Deliberately weak, synthetic 32-character input; never a deployed credential.
FIXTURE_PASSWORD = "fixture1" * 4


@cache
def rendered_json(path):
    """Cache immutable output. The digest variant uses its own temporary path."""
    rendered = subprocess.check_output(["kubectl", "kustomize", str(path)])
    return subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered)


def documents(path=APP):
    return json.loads(rendered_json(path))


@cache
def config_json(password):
    """Helm and ESO use the same Sprig bcrypt/JSON functions; fixture data only."""
    secret = next(d for d in documents() if d["kind"] == "ExternalSecret")
    template = secret["spec"]["target"]["template"]["data"]["config.json"]
    with tempfile.TemporaryDirectory(prefix="adguard-template-") as temp:
        chart = Path(temp)
        (chart / "templates").mkdir()
        (chart / "Chart.yaml").write_text("apiVersion: v2\nname: fixture\nversion: 0.1.0\n")
        (chart / "templates/config.yaml").write_text(
            '{{- define "config" -}}' + template + '{{- end -}}\n'
            'apiVersion: v1\nkind: ConfigMap\nmetadata: {name: fixture}\ndata:\n'
            '  config.json: {{ include "config" (dict "password" .Values.password) | quote }}\n')
        result = subprocess.run(["helm", "template", "fixture", str(chart), "--values", "-"],
                                input=json.dumps({"password": password}),
                                capture_output=True, text=True, timeout=30, check=False)
        if result.returncode:
            raise ValueError("Synthetic AdGuard template rejected")
        output = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", "-"], input=result.stdout, text=True))
        return output["data"]["config.json"]


def render_config(password=FIXTURE_PASSWORD):
    return json.loads(config_json(password))


class AdGuardManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = documents()

    def resource(self, kind, name):
        return next(d for d in self.docs if d["kind"] == kind and d["metadata"]["name"] == name)

    def test_single_nonroot_writer_and_bounded_privileges(self):
        deployment = self.resource("Deployment", "adguard")["spec"]
        self.assertEqual(deployment["replicas"], 1)
        self.assertEqual(deployment["strategy"]["type"], "Recreate")
        self.assertEqual(deployment["template"]["metadata"]["labels"]["istio.io/dataplane-mode"], "none")
        pod = deployment["template"]["spec"]
        self.assertFalse(pod["automountServiceAccountToken"])
        for key in ("runAsUser", "runAsGroup", "fsGroup"):
            self.assertEqual(pod["securityContext"][key], 65534)
        self.assertTrue(pod["securityContext"]["runAsNonRoot"])
        self.assertEqual(pod["securityContext"]["seccompProfile"]["type"], "RuntimeDefault")
        self.assertFalse(pod.get("hostNetwork", False))
        for container in pod["containers"] + pod["initContainers"]:
            security = container["securityContext"]
            self.assertFalse(security["allowPrivilegeEscalation"])
            self.assertTrue(security["readOnlyRootFilesystem"])
            self.assertEqual(security["capabilities"]["drop"], ["ALL"])
            self.assertEqual(security["capabilities"].get("add", []),
                             ["NET_BIND_SERVICE"] if container["name"] == "adguard" else [])
            self.assertIn("requests", container["resources"])
            self.assertIn("limits", container["resources"])
            self.assertNotIn("env", container)
            self.assertTrue(all("hostPort" not in p for p in container.get("ports", [])))
        runtime, = pod["containers"]
        self.assertEqual(pod["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])
        for container in pod["initContainers"] + pod["containers"]:
            self.assertTrue(container["image"].startswith("harbor.stinkyboi.com/proxy-dockerhub/"))
            self.assertEqual(container["imagePullPolicy"], "Always")
        self.assertEqual(runtime["image"], REPOSITORY + ":latest")
        self.assertRegex(pod["initContainers"][0]["image"],
                         r"^harbor[.]stinkyboi[.]com/proxy-dockerhub/library/python:[^@]+@sha256:[0-9a-f]{64}$")
        for probe in ("startupProbe", "readinessProbe", "livenessProbe"):
            self.assertIn("tcpSocket", runtime[probe])
            self.assertLessEqual(runtime[probe]["timeoutSeconds"], 3)

    def test_native_digest_render_changes_only_the_adguard_image(self):
        digest = "sha256:" + "a" * 64
        with tempfile.TemporaryDirectory(prefix="adguard-kustomize-") as temp:
            app = Path(temp) / "adguard"
            shutil.copytree(APP, app)
            with (app / "kustomization.yaml").open("a") as file:
                file.write(f"images:\n  - name: {REPOSITORY}\n    newName: {REPOSITORY}\n    digest: {digest}\n")
            rendered = documents(app)

        expected = documents()
        deployment = next(item for item in expected if item["kind"] == "Deployment")
        deployment["spec"]["template"]["spec"]["containers"][0]["image"] = f"{REPOSITORY}@{digest}"
        self.assertEqual(rendered, expected)

    def test_platform_admission_fences_only_the_adguard_deployment(self):
        policies = documents(ROOT / "clusters/homelab/platform/image-policy")
        policy, = [item for item in policies if item["kind"] == "ValidatingAdmissionPolicy"
                   and item["metadata"]["name"] == "adguard-immutable-image"]
        binding, = [item for item in policies if item["kind"] == "ValidatingAdmissionPolicyBinding"
                    and item["metadata"]["name"] == "adguard-immutable-image"]
        self.assertEqual(policy["spec"]["failurePolicy"], "Fail")
        self.assertIn({"name": "adguard-deployment", "expression": "object.metadata.name == 'adguard'"},
                      policy["spec"]["matchConditions"])
        rule, = policy["spec"]["matchConstraints"]["resourceRules"]
        self.assertEqual(rule, {"apiGroups": ["apps"], "apiVersions": ["v1"],
                                "operations": ["CREATE", "UPDATE"], "resources": ["deployments"]})
        self.assertEqual(binding["spec"], {
            "policyName": policy["metadata"]["name"],
            "validationActions": ["Deny", "Audit"],
            "matchResources": {"namespaceSelector": {"matchLabels": {
                "kubernetes.io/metadata.name": "automation"}}},
        })

    def test_dns_only_tailnet_service_and_private_admin(self):
        dns = self.resource("Service", "adguard-dns")
        self.assertEqual(dns["metadata"]["labels"]["tailscale.com/proxy-class"], "adguard-dns")
        self.assertEqual(dns["spec"]["type"], "LoadBalancer")
        self.assertIs(dns["spec"].get("allocateLoadBalancerNodePorts"), False)
        self.assertEqual(dns["spec"]["loadBalancerClass"], "tailscale")
        self.assertEqual(dns["metadata"]["annotations"]["tailscale.com/hostname"], "homelab-adguard")
        self.assertEqual(dns["metadata"]["annotations"]["tailscale.com/tags"], "tag:homelab-ingress")
        self.assertEqual({(p["protocol"], p["port"]) for p in dns["spec"]["ports"]},
                         {("UDP", 53), ("TCP", 53)})
        admin = self.resource("Service", "adguard-admin")
        self.assertEqual(admin["spec"]["type"], "ClusterIP")
        self.assertEqual([p["port"] for p in admin["spec"]["ports"]], [3000])
        self.assertFalse(any(d["kind"] in ("Ingress", "Namespace") for d in self.docs))
        self.assertFalse(any("funnel" in json.dumps(d).lower() for d in self.docs))

    def test_private_dns_peer_chain(self):
        private = ROOT / "clusters/homelab/platform/tailnet-dns"
        gateway = documents(private)
        account = self.resource("ServiceAccount", "adguard")
        self.assertFalse(account["automountServiceAccountToken"])
        pod = self.resource("Deployment", "adguard")["spec"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], account["metadata"]["name"])
        name = "app.kubernetes.io/name"
        instance = "app.kubernetes.io/instance"
        ns = "k8s:io.kubernetes.pod.namespace"
        sa = "io.cilium.k8s.policy.serviceaccount"

        def endpoint(namespace, service_account, labels):
            return {"matchLabels": {ns: namespace, sa: service_account,
                                    **{"k8s:" + key: value for key, value in labels.items()}}}

        def policy(docs, namespace, resource, labels):
            policies = [doc for doc in docs if doc["kind"] in ("NetworkPolicy", "CiliumNetworkPolicy")]
            self.assertEqual(len(policies), 2)
            for doc in policies:
                self.assertEqual((doc["metadata"]["namespace"], doc["metadata"]["name"]), (namespace, resource))
            specs = {doc["kind"]: doc["spec"] for doc in policies}
            self.assertEqual(specs["NetworkPolicy"], {
                "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
            })
            return specs["CiliumNetworkPolicy"]

        def ports(*numbers):
            return [{"ports": [{"port": str(number), "protocol": protocol}
                               for number in numbers
                               for protocol in (("UDP", "TCP") if number in (53, 1053) else ("TCP",))]}]

        def proxies(namespace, service, port):
            selector = endpoint("tailscale", "proxies", {
                "tailscale.com/managed": "true", "tailscale.com/parent-resource-ns": namespace,
                "tailscale.com/parent-resource-type": "svc",
            })
            selector["matchExpressions"] = [{"key": "k8s:tailscale.com/parent-resource",
                                              "operator": "In", "values": [service, service + "-secondary"]}]
            return {"fromEndpoints": [selector], "toPorts": ports(port)}

        ad_labels = {name: "adguard"}
        gw_labels = {instance: "tailnet-dns", name: "k8s-gateway"}
        ad = endpoint("automation", "adguard", ad_labels)
        gw = endpoint("tailnet-dns", "tailnet-dns-k8s-gateway", gw_labels)
        secondary, = [doc for doc in gateway if doc["kind"] == "Service"]
        self.assertEqual(secondary["spec"]["selector"], gw_labels)
        self.assertCountEqual([(p["port"], p["targetPort"], p["protocol"]) for p in secondary["spec"]["ports"]],
                              [(53, 1053, "TCP"), (53, 1053, "UDP")])
        self.assertEqual(policy(gateway, "tailnet-dns", "tailnet-dns", gw_labels), {
            "endpointSelector": gw,
            "ingress": [proxies("tailnet-dns", "tailnet-dns", 1053),
                        {"fromEndpoints": [ad], "toPorts": ports(1053)},
                        {"fromEntities": ["host"], "toPorts": ports(8080, 8181)}],
            "egress": [{"toEntities": ["kube-apiserver"], "toPorts": ports(6443)},
                       {"toEntities": ["host"], "toPorts": ports(53)},
                       {"toCIDR": ["1.1.1.1/32", "1.0.0.1/32"], "toPorts": ports(53)}],
        })
        dns = ports(53)
        dns[0]["rules"] = {"dns": [{"matchPattern": "*"}]}
        self.assertEqual(policy(self.docs, "automation", "adguard", ad_labels), {
            "endpointSelector": ad,
            "ingress": [proxies("automation", "adguard-dns", 53),
                        {"fromEndpoints": [endpoint("traefik", "traefik", {name: "traefik"})], "toPorts": ports(3000)},
                        {"fromEntities": ["host"], "toPorts": [{"ports": [
                            {"port": "3000", "protocol": "TCP"}, {"port": "53", "protocol": "TCP"}]}]}],
            "egress": [{"toEndpoints": [endpoint("kube-system", "coredns", {"k8s-app": "kube-dns"})], "toPorts": dns},
                       {"toEndpoints": [gw], "toPorts": ports(1053)},
                       {"toCIDR": ["1.1.1.2/32", "1.0.0.2/32"], "toPorts": dns},
                       {"toFQDNs": [{"matchName": "adguardteam.github.io"}], "toPorts": ports(443)}],
        })

    def test_secondary_proxy_serves_only_the_same_dns_backend(self):
        primary = self.resource("Service", "adguard-dns")
        secondary = self.resource("Service", "adguard-dns-secondary")
        self.assertEqual(secondary["spec"], primary["spec"])
        self.assertEqual(secondary["metadata"]["namespace"], "automation")
        self.assertEqual(secondary["metadata"]["labels"]["tailscale.com/proxy-class"], "adguard-dns-secondary")
        self.assertEqual(secondary["metadata"]["annotations"], {
            "tailscale.com/hostname": "homelab-adguard-secondary",
            "tailscale.com/tags": "tag:homelab-ingress",
        })
        self.assertEqual(secondary["spec"]["selector"], {"app.kubernetes.io/name": "adguard"})
        self.assertEqual({(p["protocol"], p["targetPort"]) for p in secondary["spec"]["ports"]},
                         {("UDP", "dns-udp"), ("TCP", "dns-tcp")})
        self.assertFalse(any("nodePort" in p for p in secondary["spec"]["ports"]))

    def test_retained_storage_and_revision_driven_secret(self):
        pvc = self.resource("PersistentVolumeClaim", "adguard-work")
        self.assertEqual(pvc["spec"]["storageClassName"], "nfs-default")
        self.assertEqual(pvc["spec"]["resources"]["requests"]["storage"], "1Gi")
        self.assertEqual(pvc["metadata"]["annotations"]["argocd.argoproj.io/sync-options"], "Prune=false,Delete=false")
        secret = self.resource("ExternalSecret", "adguard-config")
        self.assertEqual(secret["spec"]["refreshPolicy"], "OnChange")
        self.assertIn("homelab.stuhlmuller.dev/generated-secret-revision", secret["metadata"]["annotations"])
        self.assertEqual(secret["spec"]["data"], [{"secretKey": "password", "remoteRef": {
            "key": "/homelab/adguard/admin-password", "conversionStrategy": "Default",
            "decodingStrategy": "None", "metadataPolicy": "None"}}])

    def test_initialized_private_configuration(self):
        config = render_config()
        self.assertEqual(config["schema_version"], 34)
        self.assertEqual(len(config["users"]), 1)
        self.assertEqual(config["users"][0]["name"], "admin")
        self.assertRegex(config["users"][0]["password"], r"^\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}$")
        self.assertNotIn(FIXTURE_PASSWORD, json.dumps(config))
        self.assertEqual(config["http"]["address"], "0.0.0.0:3000")
        self.assertFalse(config["http"]["doh"]["insecure_enabled"])
        self.assertFalse(config["tls"]["enabled"])
        self.assertFalse(config["dhcp"]["enabled"])
        self.assertIs(config["dns"]["anonymize_client_ip"], False)
        self.assertTrue(config["querylog"]["enabled"])
        self.assertEqual(config["querylog"]["size_memory"], 1000)
        self.assertFalse(config["querylog"]["file_enabled"])
        self.assertEqual(config["statistics"], {"enabled": True, "interval": "1d"})
        self.assertTrue(all(v is False for v in config["clients"]["runtime_sources"].values()))
        self.assertEqual(config["dns"]["fallback_dns"], [])
        self.assertFalse(config["dns"]["use_private_ptr_resolvers"])
        self.assertEqual(config["dns"]["upstream_dns"], [
            "1.1.1.2", "1.0.0.2", "[/stinkyboi.com/]PRIVATE_DNS_IP"])
        filtering = config["filtering"]
        self.assertTrue(filtering["protection_enabled"] and filtering["filtering_enabled"])
        self.assertEqual(filtering["blocking_mode"], "null_ip")
        self.assertEqual(filtering["blocked_response_ttl"], 10)
        self.assertEqual(filtering["filters_update_interval"], 24)
        self.assertEqual(config["filters"], [{"enabled": True, "url":
            "https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt",
            "name": "AdGuard DNS filter", "id": 1}])

    def test_template_rejects_invalid_credentials_without_disclosing_them(self):
        for password in ("", "short", "a" * 73, "é" * 32):
            with self.subTest(length=len(password)), self.assertRaises(ValueError):
                render_config(password)


class AdGuardInitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("adguard_init", APP / "init-config.py")
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)
        cls.config = render_config()

    def resolver(self, *addresses):
        def resolve(host, port, family, kind):
            self.assertEqual(host, "tailnet-dns.tailnet-dns.svc.cluster.local")
            self.assertEqual(port, 53)
            return [(family, kind, 17, "", (ip, port)) for ip in addresses]
        return resolve

    def test_private_address_substitution_and_atomic_mode(self):
        with tempfile.TemporaryDirectory(prefix="adguard-init-") as tmp:
            root = Path(tmp)
            source, target = root / "source.json", root / "AdGuardHome.yaml"
            source.write_text(json.dumps(self.config))
            target.write_text("old")
            self.module.initialize(source, target, self.resolver("10.97.0.7", "10.97.0.7"))
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(target.read_text())["dns"]["upstream_dns"][-1],
                             "[/stinkyboi.com/]10.97.0.7")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["AdGuardHome.yaml", "source.json"])

    def test_invalid_schema_or_auth_never_replaces_working_config(self):
        variants = [{"schema_version": 35}, {"schema_version": 34.0}, {"users": []}, {"users": [{"name": "admin", "password": "plaintext"}]},
                    {"users": self.config["users"] * 2}, {"users": ["invalid"]}]
        with tempfile.TemporaryDirectory(prefix="adguard-init-") as tmp:
            source, target = Path(tmp) / "source.json", Path(tmp) / "config.yaml"
            for override in variants:
                with self.subTest(override=list(override)):
                    source.write_text(json.dumps(dict(self.config, **override)))
                    target.write_text("previous valid configuration")
                    with self.assertRaises(ValueError):
                        self.module.initialize(source, target, self.resolver("10.97.0.7"))
                    self.assertEqual(target.read_text(), "previous valid configuration")

    def test_missing_ambiguous_and_invalid_private_addresses_are_rejected(self):
        for addresses in ((), ("10.97.0.7", "10.97.0.8"), ("127.0.0.1",), ("0.0.0.0",),
                          ("8.8.8.8",), ("169.254.0.1",), ("::1",), ("255.255.255.255",)):
            with self.subTest(addresses=addresses), self.assertRaises(ValueError):
                self.module.prepare_config(self.config, self.resolver(*addresses))

    def test_private_resolution_failure_does_not_write_config(self):
        def unavailable(*_):
            raise OSError("Synthetic resolver unavailable")
        with tempfile.TemporaryDirectory(prefix="adguard-init-") as tmp:
            source, target = Path(tmp) / "source.json", Path(tmp) / "config.yaml"
            source.write_text(json.dumps(self.config))
            with self.assertRaises(OSError):
                self.module.initialize(source, target, unavailable)
            self.assertFalse(target.exists())

    def test_unexpected_upstream_and_invalid_bcrypt_cost_fail_closed(self):
        config = render_config()
        config["dns"]["upstream_dns"][-1] = "1.1.1.1"
        with self.assertRaises(ValueError):
            self.module.prepare_config(config, self.resolver("10.97.0.7"))
        config = render_config()
        config["users"][0]["password"] = "$2a$99$" + "a" * 53
        with self.assertRaises(ValueError):
            self.module.prepare_config(config, self.resolver("10.97.0.7"))

    def test_cli_does_not_disclose_malformed_secret(self):
        with tempfile.TemporaryDirectory(prefix="adguard-init-") as tmp:
            source = Path(tmp) / "source.json"
            marker = "synthetic-secret-must-not-appear"
            source.write_text(marker)
            result = subprocess.run([sys.executable, str(APP / "init-config.py"), "--source", str(source)],
                                    capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(marker, result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
