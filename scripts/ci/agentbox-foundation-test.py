#!/usr/bin/env python3
"""Check the staged AgentBox management, storage and network contracts.

These are rendered-source checks, not live admission/CNI/Kata acceptance.
"""

from functools import lru_cache
import ipaddress
from contextlib import nullcontext
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOUNDATION = ROOT / "clusters/homelab/apps/agentbox-foundation"
PILOTS = ("agentbox-pilot-a", "agentbox-pilot-b")


@lru_cache(maxsize=8)
def rendered_json(source):
    return subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=source,
        text=True, capture_output=True, check=True,
    ).stdout


def documents(source):
    return json.loads(rendered_json(source))


class FoundationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rendered = subprocess.check_output(
            ["kubectl", "kustomize", str(FOUNDATION)], text=True)
        cls.objects = documents(rendered)
        cls.resources = {
            (item["kind"], item["metadata"].get("namespace", ""), item["metadata"]["name"]): item
            for item in cls.objects
        }

    def resource(self, kind, name, namespace=""):
        return self.resources[kind, namespace, name]

    def test_no_box_or_storage_is_activated(self):
        self.assertEqual(len(self.objects), len(self.resources))
        self.assertFalse({item["kind"] for item in self.objects} & {
            "Pod", "Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob",
            "PersistentVolumeClaim", "PersistentVolume", "Node", "Secret",
        })
        app = self.resource("Application", "agentbox-local-path-provisioner", "argocd")
        self.assertEqual(app["spec"]["syncPolicy"], {
            "automated": {"enabled": False, "prune": False, "selfHeal": False},
            "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"],
            "retry": {"limit": 0},
        })
        self.assertNotIn("finalizers", app["metadata"])
        stack = (ROOT / "IaC/homelab/us-west-2/apps/agentbox-foundation/stack.hcl").read_text()
        for declaration in ("enabled  = false", "prune    = false", "selfHeal = false",
                            "limit = 0", 'project = "agentbox-pilot"'):
            self.assertIn(declaration, stack)

    def test_inference_is_a_single_authenticated_chat_route(self):
        manifests = documents((FOUNDATION / "acer/inference.yaml").read_text())
        specs = {(m["metadata"]["namespace"], m["kind"]): m.get("spec", {}) for m in manifests}
        self.assertEqual(len(specs), len(manifests))
        cnp = "CiliumNetworkPolicy"
        grant = specs[PILOTS[0], cnp]
        account = "io.cilium.k8s.policy.serviceaccount"
        box, = [m for m in documents((FOUNDATION / "acer/box.yaml").read_text()) if m["kind"] == "StatefulSet"]
        template = box["spec"]["template"]
        source = {**template["metadata"]["labels"], account: template["spec"]["serviceAccountName"]}
        self.assertEqual(source[account], "agentbox-runtime")
        self.assertEqual(grant["endpointSelector"], {"matchLabels": source})
        peer = "agentbox-inference"
        proxy_workload = next(m for m in manifests if m["kind"] == "Deployment")
        self.assertEqual(proxy_workload["spec"]["replicas"], 0)
        self.assertEqual(proxy_workload["spec"]["template"]["metadata"]["annotations"], {
            "ambient.istio.io/dns-capture": "true",
        })
        tunnel = [{"ports": [{"port": "15008", "protocol": "TCP"}]}]
        self.assertEqual(grant["egress"], [{
            "toEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": "ai",
                                              account: peer, "app.kubernetes.io/name": peer}}],
            "toPorts": tunnel,
        }])
        self.assertNotIn("ingress", grant)
        proxy = specs["ai", cnp]
        self.assertEqual(proxy["ingress"], [{
            "fromEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": PILOTS[0], **source}}],
            "toPorts": tunnel,
        }])
        upstream, = [m["spec"] for m in documents(
            (FOUNDATION.parent / "litellm/server-networkpolicy.yaml").read_text()) if m["kind"] == cnp]
        self.assertEqual(upstream["endpointSelector"], {"matchLabels": {
            "app.kubernetes.io/name": "litellm", account: "litellm",
        }})
        self.assertIn({"matchLabels": {"k8s:io.kubernetes.pod.namespace": "ai", account: peer}},
                      upstream["ingress"][0]["fromEndpoints"])
        self.assertEqual(proxy["egress"], [self.coredns_egress(), {
            "toEndpoints": [{"matchLabels": {
                "k8s:io.kubernetes.pod.namespace": "ai", **upstream["endpointSelector"]["matchLabels"],
            }}],
            "toPorts": tunnel,
        }])
        self.assertEqual(specs["ai", "PeerAuthentication"]["mtls"]["mode"], "STRICT")
        self.assertEqual(specs["ai", "AuthorizationPolicy"]["rules"], [{
            "from": [{"source": {"principals": ["cluster.local/ns/agentbox-pilot-a/sa/agentbox-runtime"]}}],
            "to": [{"operation": {"ports": ["4000"]}}],
        }])
        pod = specs["ai", "Deployment"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], peer)
        self.assertFalse(pod["automountServiceAccountToken"])
        conf = next(m["data"]["nginx.conf"] for m in manifests if m["kind"] == "ConfigMap")
        self.assertEqual(conf.count("proxy_pass "), 1)
        self.assertIn("proxy_pass http://litellm.ai.svc.cluster.local:4000/v1/chat/completions;", conf)
        self.assertIn("proxy_pass_request_headers off;", conf)
        self.assertIn("if ($request_method != POST)", conf)
        self.assertIn("if ($request_uri != /v1/chat/completions)", conf)
        client = json.loads((FOUNDATION / "acer/opencode.json").read_text())
        self.assertEqual(client["enabled_providers"], ["litellm"])
        self.assertEqual(client["model"], "litellm/openrouter/free")
        self.assertEqual(client["small_model"], client["model"])
        opts = client["provider"]["litellm"]["options"]
        self.assertEqual(opts["baseURL"], "http://agentbox-inference.ai.svc.cluster.local:4000/v1")
        self.assertEqual(opts["apiKey"], "{file:~/.config/opencode/agentbox-key}")

    def test_acer_pilot_is_separate_and_fails_closed(self):
        objects = documents((FOUNDATION / "acer/box.yaml").read_text())
        self.assertEqual([o["kind"] for o in objects], ["PersistentVolumeClaim", "Service", "StatefulSet"])
        claim, service, box = objects
        self.assertTrue(all(o["metadata"]["namespace"] == PILOTS[0] for o in objects))
        self.assertEqual(claim["spec"]["storageClassName"], "agentbox-local")
        self.assertEqual(service["spec"]["clusterIP"], "None")
        self.assertEqual(box["spec"]["replicas"], 0)
        template = box["spec"]["template"]
        self.assertEqual(template["metadata"]["annotations"], {
            "ambient.istio.io/dns-capture": "true",
        })
        spec = template["spec"]
        runtime = documents((FOUNDATION / "acer/runtime.yaml").read_text())[0]
        self.assertEqual(runtime["handler"], "runc")
        self.assertEqual(spec["runtimeClassName"], runtime["metadata"]["name"])
        self.assertEqual(runtime["scheduling"]["nodeSelector"], {"kubernetes.io/hostname": "acer"})
        self.assertEqual(spec["nodeSelector"], runtime["scheduling"]["nodeSelector"])
        self.assertFalse(spec["automountServiceAccountToken"])
        self.assertEqual(spec["serviceAccountName"], "agentbox-runtime")
        self.assertEqual(spec["volumes"][0]["persistentVolumeClaim"]["claimName"], claim["metadata"]["name"])
        pin = json.loads((ROOT / "scripts/config/agentbox-acer.json").read_text())["runtimeImage"]
        rules = self.resource("ValidatingAdmissionPolicy", "agentbox-pilot-workloads")["spec"]
        expressions = " ".join(rule["expression"] for rule in rules["validations"])
        self.assertIn(f"claimName == '{claim['metadata']['name']}'", expressions)
        self.assertIn("!('v1.multus-cni.io/default-network' in variables.podMeta.annotations)", expressions)
        self.assertIn("!('k8s.v1.cni.cncf.io/networks' in variables.podMeta.annotations)", expressions)
        network_owner, binding = documents(
            (ROOT / "clusters/homelab/platform/cilium/agentbox-network-owner.yaml").read_text())
        self.assertEqual(binding["spec"]["policyName"], network_owner["metadata"]["name"])
        self.assertEqual(binding["spec"]["validationActions"], ["Deny"])
        network_owner = network_owner["spec"]
        owner_expression = " ".join(rule["expression"] for rule in network_owner["validations"])
        self.assertIn("!('v1.multus-cni.io/default-network' in object.metadata.annotations)", owner_expression)
        self.assertEqual(claim["metadata"]["name"], "abx-acer-653a2b45-workspace")
        for key in (pin, box["metadata"]["name"], json.dumps(spec["initContainers"][0]["command"][2])):
            self.assertIn(key, expressions)
        self.assertIn("trap \"approved=1\" USR1", spec["initContainers"][0]["command"][2])
        self.assertEqual(spec["containers"][0]["command"][-2:], ["/usr/local/bin/agentbox-ctl", "daemon"])
        for key in ("initContainers", "containers"):
            self.assertEqual(len(spec[key]), 1)
            container = spec[key][0]
            self.assertEqual(container["image"], pin)
            context = container["securityContext"]
            self.assertEqual(context["capabilities"], {"drop": ["ALL"]})
            self.assertFalse(context["allowPrivilegeEscalation"])
            self.assertTrue(context["readOnlyRootFilesystem"])
            self.assertTrue(context["runAsNonRoot"])
            self.assertEqual(context["runAsUser"], 10001)

    def test_each_identity_has_only_its_developer_namespace(self):
        expected_rules = [
            {"apiGroups": [""], "resources": ["pods"], "verbs": ["get", "list", "watch"]},
            {"apiGroups": [""], "resources": ["pods/exec", "pods/portforward"], "verbs": ["get", "create"]},
            {"apiGroups": [""], "resources": ["pods/log"], "verbs": ["get"]},
            {"apiGroups": [""], "resources": ["services", "persistentvolumeclaims"],
             "verbs": ["get", "list", "watch", "create", "patch", "update", "delete"]},
            {"apiGroups": [""], "resources": ["events"], "verbs": ["get", "list", "watch"]},
            {"apiGroups": ["apps"], "resources": ["statefulsets"],
             "verbs": ["get", "list", "watch", "create", "patch", "update", "delete"]},
        ]
        for namespace in PILOTS:
            with self.subTest(namespace=namespace):
                subject = [{"kind": "ServiceAccount", "name": "agentbox-developer", "namespace": namespace}]
                role = self.resource("Role", "agentbox-developer", namespace)
                self.assertEqual(role["rules"], expected_rules)
                binding = self.resource("RoleBinding", "agentbox-developer", namespace)
                self.assertEqual(binding["subjects"], subject)
                self.assertEqual(binding["roleRef"], {
                    "apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": "agentbox-developer"})
                reader = f"{namespace}-namespace-reader"
                self.assertEqual(self.resource("ClusterRole", reader)["rules"], [{
                    "apiGroups": [""], "resources": ["namespaces"],
                    "resourceNames": [namespace], "verbs": ["get"],
                }])
                cluster_binding = self.resource("ClusterRoleBinding", reader)
                self.assertEqual(cluster_binding["subjects"], subject)
                self.assertEqual(cluster_binding["roleRef"]["name"], reader)
                for account in ("agentbox-developer", "agentbox-runtime"):
                    self.assertFalse(self.resource("ServiceAccount", account, namespace)
                                     ["automountServiceAccountToken"])
        bindings = [item for item in self.objects if item["kind"] in {"RoleBinding", "ClusterRoleBinding"}]
        self.assertEqual(len(bindings), 4)
        self.assertTrue(all(subject["name"] == "agentbox-developer"
                            for binding in bindings for subject in binding["subjects"]))

    def test_registry_credentials_are_scoped_to_pilots_and_storage(self):
        secrets = [item for item in self.objects if item["kind"] == "ExternalSecret"]
        storage = self.resource("ExternalSecret", "harbor-proxy-dockerhub-pull", "agentbox-storage")
        self.assertEqual(storage["spec"]["secretStoreRef"], {
            "kind": "ClusterSecretStore", "name": "eso-harbor-proxy-dockerhub-pull"})
        secrets.remove(storage)
        self.assertEqual({item["metadata"]["namespace"] for item in secrets}, set(PILOTS))
        self.assertEqual(len(secrets), len(PILOTS))
        for namespace in PILOTS:
            with self.subTest(namespace=namespace):
                spec = self.resource("ExternalSecret", "harbor-pull", namespace)["spec"]
                self.assertEqual(spec["refreshPolicy"], "Periodic")
                self.assertEqual(spec["refreshInterval"], "5m")
                self.assertEqual(spec["secretStoreRef"], {
                    "kind": "ClusterSecretStore", "name": "aws-ssm"})
                self.assertNotIn("dataFrom", spec)
                self.assertEqual(spec["data"], [{"secretKey": "password", "remoteRef": {
                    "key": "/homelab/harbor/agentbox-robot-pull-password",
                    "conversionStrategy": "Default", "decodingStrategy": "None", "metadataPolicy": "None",
                }}])
                target = spec["target"]
                self.assertEqual(target["name"], "harbor-pull")
                self.assertEqual(target["creationPolicy"], "Owner")
                self.assertEqual(target["deletionPolicy"], "Retain")
                self.assertEqual(target["template"], {
                    "engineVersion": "v2", "mergePolicy": "Replace", "type": "kubernetes.io/dockerconfigjson",
                    "data": {".dockerconfigjson": '{"auths":{"harbor.stinkyboi.com":{"auth":"'
                             '{{ printf "robot$agentbox+pull:%s" .password | b64enc }}"}}}'},
                })
        store = documents((ROOT / "clusters/homelab/apps/external-secrets/cluster-secret-store.yaml").read_text())[0]
        self.assertTrue(set(PILOTS).issubset(store["spec"]["conditions"][0]["namespaces"]))
        project = documents((ROOT / "clusters/homelab/argocd/self-management/agentbox-pilot-appproject.yaml").read_text())[0]
        self.assertIn({"group": "external-secrets.io", "kind": "ExternalSecret"},
                      project["spec"]["namespaceResourceWhitelist"])

    def test_host_access_exception_is_only_for_storage_helpers(self):
        namespaces = [item for item in self.objects if item["kind"] == "Namespace"]
        self.assertEqual({item["metadata"]["name"] for item in namespaces}, {*PILOTS, "agentbox-storage"})
        for item in namespaces:
            metadata = item["metadata"]
            labels = metadata["labels"]
            expected = "privileged" if metadata["name"] == "agentbox-storage" else "baseline"
            self.assertEqual(labels["pod-security.kubernetes.io/enforce"], expected)
            self.assertEqual(labels["pod-security.kubernetes.io/audit"], "restricted")
            self.assertEqual(labels["pod-security.kubernetes.io/warn"], "restricted")
        storage = self.resource("Namespace", "agentbox-storage")
        self.assertIn("hostPath", storage["metadata"]["annotations"]
                      ["homelab.rst.io/privileged-namespace-justification"])

    def test_admission_cannot_be_avoided_by_workload_labels(self):
        policies = [item for item in self.objects if item["kind"] == "ValidatingAdmissionPolicy"]
        self.assertEqual({item["metadata"]["name"] for item in policies}, {
            "agentbox-pilot-workloads", "agentbox-pilot-claims", "agentbox-pilot-services",
            "agentbox-pilot-replicas"})
        for policy in policies:
            name = policy["metadata"]["name"]
            self.assertEqual(policy["spec"]["failurePolicy"], "Fail")
            binding = self.resource("ValidatingAdmissionPolicyBinding", name)["spec"]
            self.assertEqual(binding, {
                "policyName": name, "validationActions": ["Deny"],
                "matchResources": {"namespaceSelector": {"matchExpressions": [{
                    "key": "kubernetes.io/metadata.name", "operator": "In", "values": list(PILOTS),
                }]}},
            })
        rules = self.resource("ValidatingAdmissionPolicy", "agentbox-pilot-workloads")
        self.assertEqual({resource for rule in rules["spec"]["matchConstraints"]["resourceRules"]
                          for resource in rule["resources"]}, {"pods", "pods/ephemeralcontainers", "statefulsets"})

    def test_replica_checks_cover_scale_and_exclude_pods(self):
        rule = self.resource("ValidatingAdmissionPolicy", "agentbox-pilot-replicas")["spec"]
        self.assertEqual(rule["matchConstraints"]["resourceRules"], [{
            "apiGroups": ["apps"], "apiVersions": ["v1"], "operations": ["CREATE", "UPDATE"],
            "resources": ["statefulsets", "statefulsets/scale"],
        }])
        self.assertEqual(rule["validations"][0]["expression"], "!has(object.spec.replicas) || object.spec.replicas <= 1")
        shared = self.resource("ValidatingAdmissionPolicy", "agentbox-pilot-workloads")["spec"]
        self.assertFalse(any("spec.replicas" in item["expression"] for item in shared["validations"]))

    def test_quota_limits_the_acer_pilot_to_one_container_box(self):
        for namespace in PILOTS:
            quota = self.resource("ResourceQuota", "agentbox-pilot", namespace)["spec"]["hard"]
            self.assertEqual(quota["requests.cpu"], "3")
            self.assertEqual(quota["requests.memory"], "5Gi")
            self.assertEqual(quota["limits.cpu"], quota["requests.cpu"])
            self.assertEqual(quota["limits.memory"], quota["requests.memory"])
            for resource in ("pods", "persistentvolumeclaims", "services", "count/statefulsets.apps"):
                single = namespace == PILOTS[0] and resource in ("pods", "count/statefulsets.apps")
                self.assertEqual(quota[resource], "1" if single else "2")
            self.assertEqual(quota["requests.storage"], "10Gi")
            self.assertEqual(quota["services.loadbalancers"], "0")
            self.assertEqual(quota["services.nodeports"], "0")
            limits = self.resource("LimitRange", "agentbox-pilot", namespace)["spec"]["limits"]
            by_type = {item["type"]: item for item in limits}
            self.assertEqual(by_type["Container"]["max"], {"cpu": "1", "memory": "2Gi"})
            self.assertEqual(by_type["Container"]["default"], {"cpu": "250m", "memory": "256Mi"})
            self.assertEqual(by_type["PersistentVolumeClaim"]["max"], {"storage": "5Gi"})

    def test_foundation_closes_existing_egress_objects_without_prune(self):
        self.assertFalse(any(item["kind"] == "CiliumNetworkPolicy" for item in self.objects))
        for namespace in PILOTS:
            with self.subTest(namespace=namespace):
                policies = {item["metadata"]["name"]: item["spec"] for item in self.objects
                            if item["kind"] == "NetworkPolicy" and item["metadata"]["namespace"] == namespace}
                empty_egress = {"podSelector": {}, "policyTypes": ["Egress"], "egress": []}
                self.assertEqual(policies, {
                    "agentbox-default-deny": {
                        "podSelector": {}, "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": [],
                    },
                    "agentbox-dns": empty_egress,
                    "agentbox-public-https": empty_egress,
                })

    def coredns_egress(self):
        path = ROOT / "clusters/homelab/platform/dns/networkpolicy.yaml"
        dns, = [m["spec"] for m in documents(path.read_text())
                if m["kind"] == "CiliumNetworkPolicy" and m["metadata"]["name"] == "coredns"]
        self.assertEqual(dns["endpointSelector"], {"matchLabels": {
            "k8s:io.kubernetes.pod.namespace": "kube-system", "k8s:k8s-app": "kube-dns",
            "io.cilium.k8s.policy.serviceaccount": "coredns",
        }})
        return {
            "toEndpoints": [dns["endpointSelector"]],
            "toPorts": [{"ports": [{"port": "53", "protocol": protocol} for protocol in ("UDP", "TCP")]}],
        }

    def test_post_steady_replaces_legacy_runtime_egress_in_place(self):
        box, = [m for m in documents((FOUNDATION / "acer/box.yaml").read_text()) if m["kind"] == "StatefulSet"]
        self.assertEqual(box["spec"]["replicas"], 0)
        template = box["spec"]["template"]
        owner = ROOT / "clusters/homelab/platform/cilium/agentbox-isolation.yaml"
        current_policies = {m["metadata"]["name"]: m for m in documents(owner.read_text())}
        legacy = ROOT / "clusters/homelab/platform/cilium/fixtures/agentbox/agentbox-isolation.yaml"
        legacy_policies = {m["metadata"]["name"]: m for m in documents(legacy.read_text())}
        self.assertEqual(current_policies.keys(), legacy_policies.keys())
        current = current_policies["agentbox-runtime-egress"]
        self.assertEqual(current["metadata"], legacy_policies[current["metadata"]["name"]]["metadata"])
        for name in ("agentbox-isolation", "agentbox-strict", "agentbox-deny-inbound"):
            self.assertEqual(current_policies[name], legacy_policies[name])
        self.assertEqual(current["metadata"]["namespace"], PILOTS[0])
        self.assertEqual(current["kind"], "CiliumNetworkPolicy")
        self.assertEqual(current["spec"], {
            "endpointSelector": {"matchLabels": {
                **template["metadata"]["labels"],
                "io.cilium.k8s.policy.serviceaccount": template["spec"]["serviceAccountName"],
            }},
            "enableDefaultDeny": {"egress": True},
            "egress": [self.coredns_egress()],
        })

    def test_storage_cannot_fall_back_to_an_unqualified_node(self):
        app = self.resource("Application", "agentbox-local-path-provisioner", "argocd")["spec"]
        self.assertEqual(app["project"], "agentbox-pilot")
        self.assertEqual(app["destination"]["namespace"], "agentbox-storage")
        source = app["source"]
        existing = documents((ROOT / "clusters/homelab/platform/storage/cordium-local-path-provisioner-application.yaml")
                             .read_text())[0]["spec"]["source"]
        for key in ("repoURL", "path", "targetRevision"):
            self.assertEqual(source[key], existing[key])
        values = source["helm"]["valuesObject"]
        existing_values = documents(existing["helm"]["values"])[0]
        for key in ("image", "helperImage"):
            self.assertEqual(values[key], existing_values[key])
        self.assertEqual(values["nodePathMap"], [
            {"node": "acer", "paths": ["/var/lib/kubelet/agentbox-workspaces"]},
            {"node": "DEFAULT_PATH_FOR_NON_LISTED_NODES", "paths": []},
        ])
        self.assertEqual(values["nodeSelector"], {"kubernetes.io/hostname": "acer"})
        storage = values["storageClass"]
        self.assertEqual(storage["name"], "agentbox-local")
        self.assertEqual(storage["provisionerName"], "homelab.stuhlmuller.dev/agentbox-local")
        self.assertFalse(storage["defaultClass"])
        self.assertEqual(storage["volumeBindingMode"], "WaitForFirstConsumer")
        self.assertEqual(storage["reclaimPolicy"], "Delete")
        self.assertEqual(storage["allowedTopologies"], [{"matchLabelExpressions": [{
            "key": "kubernetes.io/hostname", "values": ["acer"],
        }]}])
        self.assertEqual(values["configmap"]["helperPod"]["priorityClassName"], "")

    def test_project_only_allows_the_pilot_sources_and_destinations(self):
        source = ROOT / "clusters/homelab/argocd/self-management"
        rendered = documents(subprocess.check_output(["kubectl", "kustomize", str(source)], text=True))
        project = next(item for item in rendered if item["kind"] == "AppProject"
                       and item["metadata"]["name"] == "agentbox-pilot")["spec"]
        self.assertEqual(set(project["sourceRepos"]), {
            "https://github.com/Stuhlmuller/homelab.git",
            "https://github.com/rancher/local-path-provisioner.git",
        })
        self.assertEqual({item["namespace"] for item in project["destinations"]},
                         {*PILOTS, "agentbox-storage", "argocd"})
        self.assertTrue(all(item["server"] == "https://kubernetes.default.svc"
                            for item in project["destinations"]))
        self.assertEqual({(item["group"], item["kind"]) for item in project["clusterResourceWhitelist"]}, {
            ("", "Namespace"), ("rbac.authorization.k8s.io", "ClusterRole"),
            ("rbac.authorization.k8s.io", "ClusterRoleBinding"),
            ("admissionregistration.k8s.io", "ValidatingAdmissionPolicy"),
            ("admissionregistration.k8s.io", "ValidatingAdmissionPolicyBinding"),
            ("node.k8s.io", "RuntimeClass"), ("storage.k8s.io", "StorageClass"),
        })
        self.assertNotIn("roles", project)


class CiliumCoexistenceRegistration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        files = [Path(name) for name in (
            "root.hcl", "kubernetes-provider.hcl", "stack-defaults.hcl",
            "homelab/account.hcl", "homelab/us-west-2/region.hcl")]
        apps = Path("homelab/us-west-2/apps")
        files.extend(apps / name / file for name in ("platform-dns", "platform-cilium")
                     for file in ("stack.hcl", "terragrunt.stack.hcl"))
        for path in files:
            target = root / "IaC" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "IaC" / path, target)
        unit = Path("IaC/terragrunt-catalog/units/live/argocd-app")
        shutil.copytree(ROOT / unit, root / unit)
        # Existing source mechanism generates only this isolated registration.
        render = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["reviewed_sources"]
        render(root)
        output = subprocess.check_output([
            "terragrunt", "--log-disable", "--working-dir",
            str(root / "IaC" / apps / "platform-cilium/argocd"),
            "render", "--json", "--write=false", "--no-color"], text=True, timeout=60)
        cls.app = json.loads(output)["inputs"]["manifest"]
        cls.values = documents((ROOT / "clusters/homelab/platform/cilium/values-coexistence.yaml").read_text())[0]

    def test_registration_is_manual_and_enforces_after_audit(self):
        self.assertEqual(self.app["metadata"]["name"], "platform-cilium")
        self.assertEqual(self.app["spec"]["destination"]["namespace"], "kube-system")
        chart, values = self.app["spec"]["sources"]
        self.assertEqual(chart["chart"], "cilium")
        self.assertEqual(chart["helm"]["valueFiles"], [
            f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
            for name in ("migration", "homelab", "steady", "kube-proxy-replacement",
                         "policy-audit", "policy-enforcement")])
        overlay = ROOT / "clusters/homelab/platform/cilium/values-policy-enforcement.yaml"
        self.assertEqual(documents(overlay.read_text()), [{"policyAuditMode": False}])
        self.assertEqual(values, {"repoURL": "https://github.com/Stuhlmuller/homelab.git",
                                  "targetRevision": "main", "ref": "values"})
        policy = self.app["spec"]["syncPolicy"]
        self.assertFalse(any(policy["automated"].values()))
        self.assertEqual(policy["retry"]["limit"], 0)
        self.assertEqual(policy["syncOptions"], ["CreateNamespace=false", "ServerSideApply=true"])

    def test_coexistence_preserves_cni_ownership_and_bounds_side_effects(self):
        baseline = documents((ROOT / "clusters/homelab/platform/cilium/values-migration.yaml").read_text())[0]
        self.assertIs(baseline["kubeProxyReplacement"], False)
        self.assertEqual(baseline["policyEnforcementMode"], "never")
        self.assertEqual(baseline["cni"], {"customConf": True, "exclusive": False, "uninstall": False})
        self.assertIs(baseline["operator"]["unmanagedPodWatcher"]["restart"], False)
        gate = {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled"}
        self.assertEqual(self.values["nodeSelector"], gate)
        self.assertEqual(self.values["envoy"]["nodeSelector"], gate)
        self.assertTrue({"cni", "k8s", "kubeProxyReplacement",
                         "policyEnforcementMode"}.isdisjoint(self.values))
        operator = self.values["operator"]
        self.assertEqual(operator["replicas"], 2)
        for flag in ("setNodeTaints", "removeNodeTaints", "setNodeNetworkStatus"):
            self.assertIs(operator[flag], False)
        self.assertEqual(self.values["hubble"], {"enabled": False})
        self.assertEqual(self.values["tls"], {"readSecretsOnlyFromSecretsNamespace": True,
                                             "secretSync": {"enabled": False}})
        for resources, memory in ((self.values["resources"], "384Mi"),
                                  (operator["resources"], "128Mi"),
                                  (self.values["envoy"]["resources"], "128Mi")):
            self.assertEqual(resources, {"requests": {"cpu": "100m", "memory": memory}})

    def test_steady_values_pin_mtu_and_prevent_unapproved_agent_rollouts(self):
        steady = documents((ROOT / "clusters/homelab/platform/cilium/values-steady.yaml").read_text())[0]
        self.assertEqual(steady["MTU"], 1500)
        self.assertIs(steady["kubeProxyReplacement"], False)
        self.assertEqual(steady["cni"], {
            "chainingMode": "none", "customConf": False, "exclusive": False, "uninstall": False})
        self.assertEqual(steady["updateStrategy"], {"type": "OnDelete", "rollingUpdate": None})
        self.assertIs(steady["rollOutCiliumPods"], False)
        self.assertEqual(steady["envoy"]["updateStrategy"], {"type": "OnDelete", "rollingUpdate": None})
        self.assertIs(steady["envoy"]["rollOutPods"], False)
        self.assertEqual(steady["policyEnforcementMode"], "never")

    def test_replacement_uses_direct_api_and_preserves_multus_and_istio(self):
        path = ROOT / "clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml"
        candidate, = documents(path.read_text())
        self.assertEqual(set(candidate), {"kubeProxyReplacement", "k8sServiceHost", "k8sServicePort",
                                          "socketLB", "cni", "devices"})
        self.assertEqual(candidate["devices"], "enp2s0+")
        self.assertIs(candidate["kubeProxyReplacement"], True)
        self.assertEqual((candidate["k8sServiceHost"], candidate["k8sServicePort"]), ("10.1.0.199", 6443))
        self.assertEqual(candidate["socketLB"], {"enabled": True, "hostNamespaceOnly": True})
        self.assertEqual(candidate["cni"], {"exclusive": False})

    def test_steady_images_match_the_daemonset_and_entire_harbor_reference(self):
        valid = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))["steady_image"]
        for name in ("cilium", "cilium-envoy"):
            ref = f"harbor.stinkyboi.com/mirror/quay.io/cilium/{name}:example@sha256:" + "a" * 64
            self.assertTrue(valid(ref, name))
            for other in ("example.org/" + ref, ref.replace(".com/", ".com.example/"), ref[:-1],
                          ref.split("@")[0], ref + "/extra", ref.replace("/mirror/", "/other/")):
                self.assertFalse(valid(other, name))
            self.assertFalse(valid(ref, "cilium-envoy" if name == "cilium" else "cilium"))

    def test_pilot_trial_does_not_inherit_coexistence_values(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        install = trial["install_cilium"]
        commands = []
        install.__globals__["run"] = lambda *args, **kwargs: commands.append(args) or "rendered"
        pilot_values = str(ROOT / "clusters/homelab/platform/cilium/values-agentbox.yaml")
        for pilot, settings, expected in (
                (False, (), ("migration", "coexistence")),
                (True, ("-f", pilot_values), ("migration", "agentbox"))):
            commands.clear()
            install(["kubectl"], Path("chart.tgz"), *settings, pilot=pilot)
            command = commands[0]
            self.assertEqual([Path(command[i + 1]).name for i, value in enumerate(command)
                              if value == "-f"], [f"values-{name}.yaml" for name in expected])


class HistoricalAgentBoxTrial(unittest.TestCase):
    def test_default_entry_validates_and_applies_ci_only_policies(self):
        fixtures = ROOT / "clusters/homelab/platform/cilium/fixtures/agentbox"
        policy_paths = [fixtures / name for name in ("agentbox-isolation.yaml", "agentbox-policy-trial.yaml")]
        migration = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        entry = migration["main"]
        commands = entry.__globals__
        real_run = commands["run"]
        reads = []

        def read_then_stop(*args):
            if args == ("kind", "get", "clusters"):
                return migration["CLUSTER"] + "\n"
            self.assertEqual(args[0], "yq")
            reads.append(Path(args[-1]))
            return real_run(*args)

        with mock.patch.dict(commands, run=read_then_stop), mock.patch.object(sys, "argv", ["trial"]):
            with self.assertRaisesRegex(RuntimeError, "Refusing to reuse an existing Kind cluster"):
                entry()
        self.assertEqual(reads, policy_paths)

        applied = []

        def apply_then_stop(*args):
            if args[1:3] == ("apply", "-f"):
                file = Path(args[3])
                applied.append(file)
                if file == policy_paths[-1]:
                    raise StopIteration
            return ""

        mocked = {name: mock.Mock() for name in (
            "install_multus", "wait_for_multus_default", "endpoint", "probe",
            "install_ambient", "check_primary_chain", "install_cilium",
        )}
        with mock.patch.dict(commands, {**mocked, "run": apply_then_stop}):
            with self.assertRaises(StopIteration):
                migration["qualify_agentbox"](["kubectl"], Path("cilium.tgz"), Path("flannel.yaml"))
        self.assertEqual(applied, [
            Path("flannel.yaml"), migration["CILIUM_DIR"] / "agentbox-primary.yaml", *policy_paths,
        ])
        workflow, = documents((ROOT / ".github/workflows/cilium-migration-check.yml").read_text())
        for event in ("pull_request", "push"):
            paths = workflow["on"][event]["paths"]
            self.assertIn("clusters/homelab/platform/cilium/**", paths)
            self.assertIn("scripts/ci/cilium-migration-check.py", paths)
            for path in policy_paths:
                self.assertTrue(path.is_relative_to(migration["CILIUM_DIR"] / "fixtures"))

        schedule = mock.Mock()
        with mock.patch.dict(commands, run_trial=schedule), mock.patch.object(sys, "argv", ["trial"]):
            entry()
        self.assertEqual(schedule.call_args_list, [mock.call("agentbox"), mock.call("coexistence")])


class CiliumOverlayHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = ROOT / "scripts/cilium-cutover-check.py"
        cls.verify = staticmethod(runpy.run_path(str(cls.checker))["verify_agentbox_hold"])
        cls.network_owner = ROOT / "clusters/homelab/platform/cilium/agentbox-network-owner.yaml"

    def hold(self, inference=True):
        state = documents(self.network_owner.read_text())
        match = state[0]["spec"]["matchConstraints"]
        match.update(matchPolicy="Equivalent", namespaceSelector={}, objectSelector={})
        match["resourceRules"][0]["scope"] = "*"
        state[0]["spec"]["validations"].append({
            "expression": "false", "message": "AgentBox overlay maintenance hold",
        })
        for namespace in PILOTS:
            state.append({
                "kind": "ResourceQuota",
                "metadata": {"namespace": namespace, "name": "cilium-maintenance", "uid": namespace},
                "spec": {"hard": {"pods": "0"}},
                "status": {"hard": {"pods": "0"}, "used": {"pods": "0"}},
            })
        files = ["box.yaml", "inference.yaml"] if inference else ["box.yaml"]
        for filename in files:
            workload = next(obj for obj in documents((FOUNDATION / "acer" / filename).read_text())
                            if obj["kind"] in {"StatefulSet", "Deployment"})
            workload["metadata"]["generation"] = 2
            workload["spec"]["replicas"] = 0
            workload["status"] = {"observedGeneration": 2}
            state.append(workload)
        return state

    def test_hold_allows_unrelated_ai_pod_and_optional_inference(self):
        pod = {"kind": "Pod", "metadata": {"namespace": "ai", "name": "litellm"},
               "spec": {"serviceAccountName": "litellm"}}
        for inference_installed in (False, True):
            with self.subTest(inference_installed=inference_installed):
                self.verify([pod], [], self.hold(inference_installed))

    def test_hold_rejects_any_endpoint_and_pilot_dependencies(self):
        state = self.hold()
        with self.assertRaisesRegex(ValueError, "CiliumEndpoints remain"):
            self.verify([], [{"metadata": {"name": "other", "namespace": "default"}}], state)
        for field, value in (
            ("v1.multus-cni.io/default-network", "kube-system/agentbox-primary"),
            ("k8s.v1.cni.cncf.io/networks", '[{"name":"agentbox-primary","namespace":"kube-system"}]'),
            ("k8s.v1.cni.cncf.io/networks", r'[{"name":"agentbox\u002dprimary"}]'),
            ("k8s.v1.cni.cncf.io/network-status", '[{"name":"kube-system/agentbox-primary"}]'),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Pilot Pod remains"):
                pod = {"kind": "Pod", "spec": {}, "metadata": {
                    "namespace": "other", "name": "uses-pilot", "annotations": {field: value},
                    "deletionTimestamp": "2026-12-13T20:00:00Z",
                }}
                self.verify([pod], [], state)
        for namespace, account in (("ai", "agentbox-inference"), ("agentbox-pilot-b", "default")):
            with self.subTest(namespace=namespace), self.assertRaisesRegex(ValueError, "Pilot Pod remains"):
                pod = {"kind": "Pod", "metadata": {"namespace": namespace, "name": "unexpected"},
                       "spec": {"serviceAccountName": account}}
                self.verify([pod], [], state)

    def test_hold_rejects_unenforced_quota_replicas_or_admission(self):
        cases = (
            ("quota absent", lambda state: state.pop(3), r"pilot-b/cilium-maintenance"),
            ("quota scoped", lambda state: state[2]["spec"].update(scopes=["BestEffort"]),
             r"pilot-a/cilium-maintenance"),
            ("quota used", lambda state: state[3]["status"]["used"].update(pods="1"),
             r"pilot-b/cilium-maintenance"),
            ("box absent", lambda state: state.pop(4), r"accepted AgentBox StatefulSet"),
            ("box above zero", lambda state: state[4]["status"].update(replicas=1),
             r"StatefulSet .*zero replicas"),
            ("inference desired active", lambda state: state[5]["spec"].update(replicas=1),
             r"Deployment ai/agentbox-inference.*zero replicas"),
            ("inference rollout stale", lambda state: state[5]["status"].update(observedGeneration=1),
             r"Deployment ai/agentbox-inference.*zero replicas"),
            ("no temporary hold", lambda state: state[0]["spec"]["validations"].pop(), "scoped admission hold"),
            ("permanent validation removed", lambda state: state[0]["spec"]["validations"].pop(0),
             "scoped admission hold"),
            ("selector excludes inference", lambda state: state[0]["spec"]["matchConditions"][0].update(
                expression="request.namespace == 'agentbox-pilot-a'"), "scoped admission hold"),
            ("policy includes deletion", lambda state: state[0]["spec"]["matchConstraints"]["resourceRules"][0][
                "operations"].append("DELETE"), "scoped admission hold"),
            ("audit only", lambda state: state[1]["spec"].update(validationActions=["Audit"]),
             "scoped admission hold"),
        )
        snapshot = json.dumps(self.hold())
        for label, drift, error in cases:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, error):
                state = json.loads(snapshot)
                drift(state)
                self.verify([], [], state)

    def test_hold_cli_and_coverage_cli_use_private_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pods, endpoints, state = (root / name for name in ("pods.json", "endpoints.json", "hold.json"))
            command = ["python3", "-I", str(self.checker), "--pods", str(pods), "--endpoints", str(endpoints)]
            pod = {"kind": "Pod", "metadata": {"namespace": "ai", "name": "litellm", "uid": "owned"},
                   "spec": {}, "status": {"podIP": "10.245.0.10"}}
            endpoint = {"kind": "CiliumEndpoint", "metadata": {
                "namespace": "ai", "name": "litellm", "ownerReferences": [{"kind": "Pod", "uid": "owned"}],
            }, "status": {"state": "ready", "networking": {"addressing": [{"ipv4": "10.245.0.10"}]}}}
            pods.write_text(json.dumps({"items": [pod]}))
            endpoints.write_text(json.dumps({"items": [endpoint]}))
            state.write_text(json.dumps({"items": self.hold()}))
            result = subprocess.run([*command, "--cidr", "10.245.0.0/16"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            hold_command = [*command, "--agentbox-hold", str(state)]
            result = subprocess.run(hold_command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("CiliumEndpoints remain", result.stderr)
            endpoints.write_text(json.dumps({"items": [], "metadata": {"continue": "incomplete"}}))
            result = subprocess.run(hold_command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("complete Kubernetes list", result.stderr)
            endpoints.write_text(json.dumps({"items": []}))
            result = subprocess.run(hold_command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


class TransitionAgents(unittest.TestCase):
    def setUp(self):
        self.trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        self.verify = self.trial["verify_transition_agents"]
        self.config = {"policy-enforcement": "never", "RoutingMode": "tunnel"}
        self.status = {"kube-proxy-replacement": {"mode": "False"}, "cni-chaining": {"mode": "none"}}
        self.nodes = [self.trial["CONTROL"], self.trial["WORKER"]]
        self.verify.__globals__["run"] = self.command

    def command(self, *args, **_kwargs):
        if "get" in args:
            return json.dumps({"items": [
                {"metadata": {"name": "agent-" + node}, "spec": {"nodeName": node}} for node in self.nodes]})
        return json.dumps(self.config if "config" in args else self.status)

    def test_secondary_overlay_and_scoped_pilot_states_are_accepted(self):
        self.verify(["kubectl"], pilot=False)
        self.nodes = [self.trial["CONTROL"]]
        self.verify(["kubectl"], pilot=False, nodes=self.nodes)
        self.config.update({"policy-enforcement": "always", "RoutingMode": "native"})
        self.status["cni-chaining"]["mode"] = "generic-veth"
        self.verify(["kubectl"], pilot=True)

    def test_stale_policy_or_routing_after_apply_is_rejected(self):
        for key, value in (("policy-enforcement", "always"), ("RoutingMode", "native")):
            with self.subTest(key=key):
                original = self.config[key]
                self.config[key] = value
                with self.assertRaisesRegex(AssertionError, "did not load"):
                    self.verify(["kubectl"], pilot=False)
                self.config[key] = original

    def test_kube_proxy_replacement_or_missing_status_is_rejected(self):
        for status in ({"mode": "True"}, {}):
            with self.subTest(status=status):
                self.status["kube-proxy-replacement"] = status
                with self.assertRaisesRegex(AssertionError, "replaced kube-proxy"):
                    self.verify(["kubectl"], pilot=False)

    def test_incomplete_all_node_rollout_and_incomplete_rollback_are_rejected(self):
        self.nodes.pop()
        with self.assertRaisesRegex(AssertionError, "node scope"):
            self.verify(["kubectl"], pilot=False)
        self.nodes.append(self.trial["WORKER"])
        with self.assertRaisesRegex(AssertionError, "node scope"):
            self.verify(["kubectl"], pilot=True)

    def test_lingering_chaining_is_rejected(self):
        self.status["cni-chaining"]["mode"] = "generic-veth"
        with self.assertRaisesRegex(AssertionError, "chaining mode"):
            self.verify(["kubectl"], pilot=False)

    def test_loaded_pilot_without_always_policy_is_rejected(self):
        self.nodes = [self.trial["CONTROL"]]
        self.config["RoutingMode"] = "native"
        self.status["cni-chaining"]["mode"] = "generic-veth"
        with self.assertRaisesRegex(AssertionError, "did not load"):
            self.verify(["kubectl"], pilot=True)


class NoRebootDelegateTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))

    def setUp(self):
        self.kubectl = ["kubectl", "--kubeconfig", "/tmp/disposable-kind-config", "--context",
                        "kind-" + self.trial["CLUSTER"]]
        self.generated = json.dumps({"name": "cilium", "cniVersion": "1.0.0",
                                     "plugins": [{"type": "cilium-cni"}]}) + "\n"

    def test_retirement_rejects_other_contexts_and_non_generated_configurations(self):
        retire = self.trial["retire_trial_cilium_config"]
        command = mock.Mock()
        with patch.dict(retire.__globals__, {"run": command}):
            for client in (["kubectl"], ["kubectl", "--context", "homelab"],
                           ["kubectl", "--kubeconfig", "relative", "--context", "kind-" + self.trial["CLUSTER"]]):
                with self.subTest(client=client), self.assertRaisesRegex(AssertionError, "disposable Kind"):
                    retire(client, self.generated)
            for content in ({"name": "flannel", "plugins": [{"type": "cilium-cni"}]},
                            {"name": "cilium", "plugins": [{"type": "flannel"}, {"type": "cilium-cni"}]}):
                with self.subTest(content=content), self.assertRaisesRegex(AssertionError, "unexpected generated"):
                    retire(self.kubectl, json.dumps(content))
        command.assert_not_called()

    def test_retirement_shell_moves_only_exact_bytes_and_refuses_existing_backup(self):
        retire = self.trial["retire_trial_cilium_config"]
        with tempfile.TemporaryDirectory() as directory:
            source, backup = Path(directory) / "05-cilium.conflist", Path(directory) / "retained"

            def docker(*args):
                self.assertEqual(args[:3], ("docker", "exec", self.trial["WORKER"]))
                self.assertEqual(args[7], "/etc/cni/net.d/05-cilium.conflist")
                self.assertEqual(args[9], "/var/tmp/05-cilium.no-reboot-trial-backup")
                result = subprocess.run([*args[3:7], str(source), args[8], str(backup)],
                                        capture_output=True, text=True)
                if result.returncode:
                    raise RuntimeError("fixture ownership check rejected retirement")
                return result.stdout

            with patch.dict(retire.__globals__, {"run": docker}):
                source.write_text(self.generated)
                retire(self.kubectl, self.generated)
                self.assertFalse(source.exists())
                self.assertEqual(backup.read_text(), self.generated)
                source.write_text(self.generated)
                with self.assertRaises(RuntimeError):
                    retire(self.kubectl, self.generated)
                backup.unlink()
                source.write_text(self.generated + " ")
                with self.assertRaises(RuntimeError):
                    retire(self.kubectl, self.generated)
                self.assertTrue(source.exists())
                self.assertFalse(backup.exists())

    def test_primary_delegate_comes_from_multus_reference_not_new_filename_order(self):
        delegate = self.trial["multus_delegate"]
        current = "10-flannel.conflist"

        def command(*args):
            if "find" in args:
                return "/etc/cni/net.d/00-multus.conf\n/etc/cni/net.d/05-cilium.conflist\n/etc/cni/net.d/10-flannel.conflist\n"
            if args[-1].endswith("00-multus.conf"):
                return json.dumps({"type": "multus-shim", "clusterNetwork": "/host/etc/cni/net.d/" + current})
            return json.dumps({"name": "flannel" if "flannel" in args[-1] else "cilium"})

        with patch.dict(delegate.__globals__, {"run": command}):
            self.assertEqual(delegate(self.trial["WORKER"])["name"], "flannel")
            current = "05-cilium.conflist"
            self.assertEqual(delegate(self.trial["WORKER"])["name"], "cilium")

    def test_endpoint_publication_must_complete_before_get_and_traffic(self):
        wait = self.trial["wait_trial_endpoint"]
        for name in ("hot-migrated", "mesh-hot-migrated", "migrated", "mesh-migrated"):
            with self.subTest(name=name):
                get = mock.Mock()
                resource = "ciliumendpoint/" + name
                with patch.dict(wait.__globals__, {"run": get}):
                    wait(self.kubectl, name)
                    self.assertEqual(get.call_args_list, [
                        mock.call(*self.kubectl, "wait", resource, "--for=create", "--timeout=60s"),
                        mock.call(*self.kubectl, "get", resource)])
                    get.reset_mock()
                    get.side_effect = RuntimeError("timed out")
                    with self.assertRaisesRegex(RuntimeError, "timed out"):
                        wait(self.kubectl, name)
                    self.assertEqual(get.call_count, 1)

    def test_wait_for_multus_regeneration_requires_a_valid_selected_delegate(self):
        wait = self.trial["wait_worker_delegate"]
        selected = {"plugins": [{"type": "cilium-cni"}]}
        for error in (AssertionError("missing"), json.JSONDecodeError("partial", "{", 1),
                      RuntimeError("file disappeared"), {"type": "flannel"}):
            for expires in (False, True):
                with self.subTest(error=error, expires=expires):
                    read = mock.Mock(side_effect=[error, selected])
                    clock = mock.Mock()
                    clock.monotonic.side_effect = [0, 60 if expires else 1]
                    with patch.dict(wait.__globals__, {"multus_delegate": read, "time": clock}):
                        if expires:
                            with self.assertRaises(AssertionError if isinstance(error, dict) else type(error)):
                                wait("cilium-cni")
                        else:
                            self.assertEqual(wait("cilium-cni"), selected)
                    self.assertEqual(read.call_count, 1 if expires else 2)

    def test_daemon_restart_targets_one_current_worker_pod(self):
        restart = self.trial["worker_daemon"]
        calls, count = [], 0

        def command(*args, **_kwargs):
            nonlocal count
            calls.append(args)
            if "get" in args and "ds/kube-multus-ds" in args:
                return json.dumps({"metadata": {"uid": "daemon"}})
            if "get" in args and "pods" in args:
                count += 1
                return json.dumps({"items": [{"metadata": {"name": "multus-worker", "uid": str(count),
                    "ownerReferences": [{"kind": "DaemonSet", "controller": True, "uid": "daemon"}]},
                    "spec": {"nodeName": self.trial["WORKER"]},
                    "status": {"conditions": [{"type": "Ready", "status": "True"}]}}]})
            return ""

        with patch.dict(restart.__globals__, {"run": command}):
            restart(self.kubectl, "kube-system", "kube-multus-ds", "app=multus", restart=True)
        deletes = [args for args in calls if "delete" in args]
        self.assertEqual(len(deletes), 1)
        self.assertIn("pod/multus-worker", deletes[0])
        for args in calls:
            if "pods" in args:
                self.assertIn("spec.nodeName=" + self.trial["WORKER"], args)
        self.assertFalse(any("restart" in args for args in calls))

    def test_round_trip_keeps_original_controls_and_uses_no_node_restart(self):
        qualify = self.trial["qualify_no_reboot_delegate"]
        calls = []

        def command(*args, **_kwargs):
            calls.append(args)
            if args[:2] == ("docker", "inspect"):
                return "same-worker-start"
            if args[:3] == ("docker", "exec", self.trial["WORKER"]) and "cat" in args:
                return self.generated
            if "get" in args and any(arg.startswith("pod/") for arg in args):
                name = next(arg[4:] for arg in args if arg.startswith("pod/"))
                return json.dumps({"metadata": {"uid": name}, "status": {"podIP": "10.244.1.2",
                    "conditions": [{"type": "Ready", "status": "True"}],
                    "containerStatuses": [{"name": "control", "containerID": name, "restartCount": 0}]}})
            if "exec" in args and args[-1] == "/tmp/cilium/config-map/custom-cni-conf":
                return "true"
            return ""

        flannel = {"name": "cbr0", "plugins": [{"type": "flannel"}]}
        addresses = {"hot-delete": "10.244.1.8", "hot-migrated": "10.245.1.8", "hot-restored": "10.244.1.9"}
        helpers = {"run": command, "worker_daemon": mock.Mock(return_value="agent"),
                   "wait_worker_delegate": mock.Mock(side_effect=[flannel, flannel, {}, flannel]),
                   "ambient_endpoint": mock.Mock(), "continuous_controls": lambda *_a, **_k: nullcontext(),
                   "endpoint": lambda _k, name, *_a, **_kw: ipaddress.ip_address(addresses[name]),
                   "probe": mock.Mock(), "verify_ambient_worker": mock.Mock(), "check_primary_chain": mock.Mock(),
                   "retire_trial_cilium_config": mock.Mock()}
        with patch.dict(qualify.__globals__, helpers), patch("builtins.print"):
            qualify(self.kubectl, "10.244.0.2", "10.244.1.2")
        self.assertFalse(any(args[:2] == ("docker", "restart") for args in calls))
        helpers["retire_trial_cilium_config"].assert_called_once_with(self.kubectl, self.generated)
        self.assertEqual(helpers["worker_daemon"].call_count, 6)
        self.assertEqual(helpers["verify_ambient_worker"].call_args_list, [
            mock.call(self.kubectl, "hot-migrated", "10.244.0.2", "10.245.0.0/16", managed=True),
            mock.call(self.kubectl, "hot-restored", "10.244.0.2", "10.244.0.0/16")])
        helpers["probe"].assert_any_call(self.kubectl, "worker", ipaddress.ip_address("10.245.1.8"), 8080)
        helpers["probe"].assert_any_call(self.kubectl, "hot-migrated", "10.244.1.2", 8080)

    def test_daemon_restart_refuses_foreign_unready_or_ambiguous_worker_pods(self):
        restart = self.trial["worker_daemon"]
        for failure in ("foreign owner", "noncontroller", "other node", "unready", "two Pods"):
            with self.subTest(failure=failure):
                pod = {"metadata": {"name": "worker-pod", "uid": "old", "ownerReferences": [
                    {"kind": "DaemonSet", "controller": True, "uid": "daemon"}]},
                    "spec": {"nodeName": self.trial["WORKER"]},
                    "status": {"conditions": [{"type": "Ready", "status": "True"}]}}
                if failure == "foreign owner":
                    pod["metadata"]["ownerReferences"][0]["uid"] = "foreign"
                elif failure == "noncontroller":
                    pod["metadata"]["ownerReferences"][0]["controller"] = False
                elif failure == "other node":
                    pod["spec"]["nodeName"] = self.trial["CONTROL"]
                elif failure == "unready":
                    pod["status"]["conditions"][0]["status"] = "False"
                command = mock.Mock(side_effect=[json.dumps({"metadata": {"uid": "daemon"}}),
                    json.dumps({"items": [pod, pod] if failure == "two Pods" else [pod]})])
                with patch.dict(restart.__globals__, {"run": command}), self.assertRaisesRegex(AssertionError, "owner-bound"):
                    restart(self.kubectl, "kube-system", "kube-multus-ds", "app=multus", restart=True)
                self.assertTrue(all("get" in call.args for call in command.call_args_list))


class TransitionControls(unittest.TestCase):
    def test_new_service_must_serve_before_the_transition(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        wait = trial["wait_control_service"]
        for expires in (False, True):
            with self.subTest(expires=expires):
                command = mock.Mock()
                probe = mock.Mock(side_effect=[RuntimeError("not yet serving"), None])
                clock = mock.Mock()
                clock.monotonic.side_effect = [0, 31 if expires else 1]
                with patch.dict(wait.__globals__, {"run": command, "probe": probe, "time": clock}):
                    if expires:
                        with self.assertRaisesRegex(RuntimeError, "not yet serving"):
                            wait(("kubectl",), "10.244.1.2")
                    else:
                        wait(("kubectl",), "10.244.1.2")
                self.assertIn("--for=jsonpath={.subsets[0].addresses[0].ip}=10.244.1.2", command.call_args.args)
                self.assertEqual(probe.call_count, 1 if expires else 2)

    def test_monitor_uses_the_no_reboot_controls_and_service(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        monitor, probe = trial["continuous_controls"], mock.Mock()
        with patch.dict(monitor.__wrapped__.__globals__, {"probe": probe}):
            with monitor(["kubectl"], "10.244.0.2", "10.244.1.2", names=("legacy", "worker"), service="hot-control"):
                pass
        self.assertEqual(probe.call_args_list[:3], [mock.call(["kubectl"], "legacy", "10.244.1.2", 8080),
            mock.call(["kubectl"], "worker", "10.244.0.2", 8080), mock.call(["kubectl"], "legacy", "hot-control", 443)])

    def test_traffic_failure_prevents_upgrade(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        monitor = trial["continuous_controls"]

        def unavailable(*_args):
            raise RuntimeError("fixture connection lost")

        monitor.__wrapped__.__globals__["probe"] = unavailable
        with self.assertRaisesRegex(AssertionError, "control monitor failed"):
            with monitor(["kubectl"], "10.244.0.2", "10.244.1.2"):
                self.fail("transition started without working controls")

    def test_trial_uses_real_source_order_and_kind_image_substitutions(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        install = trial["install_cilium"]
        commands = []
        install.__globals__["run"] = lambda *args, **_kwargs: commands.append(args) or "rendered"
        for pilot, last in ((True, "agentbox"), (False, "coexistence")):
            with self.subTest(pilot=pilot):
                commands.clear()
                settings = ("-f", str(trial["CILIUM_DIR"] / "values-agentbox.yaml")) if pilot else ()
                install(["kubectl"], Path("chart.tgz"), *settings, pilot=pilot, homelab=True)
                command = commands[0]
                values = [Path(command[index + 1]).name for index, argument in enumerate(command)
                          if argument == "-f"]
                self.assertEqual(values, [f"values-{name}.yaml" for name in ("migration", "homelab", last)])
                for image in ("image.repository=quay.io/cilium/cilium",
                              "envoy.image.repository=quay.io/cilium/cilium-envoy",
                              "operator.image.repository=quay.io/cilium/operator"):
                    self.assertIn(image, command)

    def test_quota_probes_are_independent_of_network_admission(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        verify = trial["verify_maintenance_holds"]
        verify.__globals__["run"] = lambda *_args, **_kwargs: ""
        verify.__globals__["read_maintenance_quota"] = lambda _, ns: {
            "metadata": {"uid": ns}, "spec": {"hard": {"pods": "0"}}, "status": {"used": {"pods": "0"}}}
        quotas = {ns: ns for ns in PILOTS}
        with patch.object(subprocess, "run") as create:
            create.return_value = subprocess.CompletedProcess([], 1, "", "exceeded quota: cilium-maintenance")
            verify(["kubectl"], quotas, running=False)
            self.assertEqual(create.call_count, len(quotas))
            for call in create.call_args_list:
                candidate = json.loads(call.kwargs["input"])
                self.assertIn("--dry-run=server", call.args[0])
                self.assertNotIn("annotations", candidate["metadata"])
                self.assertEqual(candidate["spec"]["serviceAccountName"], "default")
            create.return_value = subprocess.CompletedProcess([], 1, "", "AgentBox overlay maintenance hold")
            with self.assertRaisesRegex(AssertionError, "not denied by cilium-maintenance"):
                verify(["kubectl"], quotas, running=False)

    def test_retained_envoy_daemonset_must_have_no_pods_after_rollback(self):
        trial = runpy.run_path(str(ROOT / "scripts/ci/cilium-migration-check.py"))
        verify = trial["verify_envoy_scope"]
        verify.__globals__["run"] = lambda *_args: json.dumps({"items": []})
        verify(["kubectl"], ())
        for node in (trial["CONTROL"], trial["WORKER"]):
            with self.subTest(node=node):
                verify.__globals__["run"] = lambda *_args, node=node: json.dumps({
                    "items": [{"metadata": {"deletionTimestamp": "pending"}, "spec": {"nodeName": node}}]})
                with self.assertRaisesRegex(AssertionError, "Envoy did not converge"):
                    verify(["kubectl"], ())


if __name__ == "__main__":
    unittest.main()
