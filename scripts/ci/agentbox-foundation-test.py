#!/usr/bin/env python3
"""Check the staged AgentBox management, storage and network contracts.

These are rendered-source checks, not live admission/CNI/Kata acceptance.
"""

import ipaddress
import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOUNDATION = ROOT / "clusters/homelab/apps/agentbox-foundation"
KATA_NETWORK = ROOT / "clusters/homelab/platform/agentbox-kata/network"
PILOTS = ("agentbox-pilot-a", "agentbox-pilot-b")


def documents(source):
    return json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=source,
        text=True, capture_output=True, check=True,
    ).stdout)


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
        self.assertEqual(grant["endpointSelector"]["matchLabels"][account], "agentbox-runtime")
        peer = "agentbox-inference"
        tunnel = [{"ports": [{"port": "15008", "protocol": "TCP"}]}]
        self.assertEqual(grant["egress"], [{
            "toEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": "ai",
                                              account: peer, "app.kubernetes.io/name": peer}}],
            "toPorts": tunnel,
        }])
        self.assertNotIn("ingress", grant)
        proxy = specs["ai", cnp]
        self.assertEqual(proxy["ingress"], [{
            "fromEndpoints": [{"matchLabels": {"k8s:io.kubernetes.pod.namespace": PILOTS[0],
                                                account: "agentbox-runtime"}}],
            "toPorts": tunnel,
        }])
        self.assertEqual(proxy["egress"][1:], [{"toEntities": ["unmanaged"], "toPorts": tunnel}])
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
        self.assertEqual(box["spec"]["replicas"], 1)
        template = box["spec"]["template"]
        self.assertEqual(template["metadata"]["annotations"], {
            "v1.multus-cni.io/default-network": "agentbox-primary",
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

    def test_registry_credentials_are_only_the_agentbox_project_reader(self):
        secrets = [item for item in self.objects if item["kind"] == "ExternalSecret"]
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
            "agentbox-pilot-replicas", "agentbox-provider-workloads"})
        for policy in policies:
            name = policy["metadata"]["name"]
            self.assertEqual(policy["spec"]["failurePolicy"], "Fail")
            binding = self.resource("ValidatingAdmissionPolicyBinding", name)["spec"]
            namespaces = {
                "agentbox-pilot-workloads": [PILOTS[0]],
                "agentbox-provider-workloads": [PILOTS[1]],
            }.get(name, list(PILOTS))
            self.assertEqual(binding, {
                "policyName": name, "validationActions": ["Deny"],
                "matchResources": {"namespaceSelector": {"matchExpressions": [{
                    "key": "kubernetes.io/metadata.name", "operator": "In", "values": namespaces,
                }]}},
            })
        for name in ("agentbox-pilot-workloads", "agentbox-provider-workloads"):
            rules = self.resource("ValidatingAdmissionPolicy", name)
            self.assertEqual({resource for rule in rules["spec"]["matchConstraints"]["resourceRules"]
                              for resource in rule["resources"]},
                             {"pods", "pods/ephemeralcontainers", "statefulsets"})

    def test_provider_access_stays_closed_until_operator_activation(self):
        label = "agentbox.dev/provider-test"
        self.assertNotIn(label, self.resource("Namespace", PILOTS[0])["metadata"]["labels"])
        labels = self.resource("Namespace", PILOTS[1])["metadata"]["labels"]
        self.assertEqual(labels[label], "disabled")
        self.assertFalse({"istio.io/dataplane-mode", "istio-injection", "istio.io/rev"} & labels.keys())
        policy = self.resource("ValidatingAdmissionPolicy", "agentbox-provider-workloads")
        expressions = " ".join(rule["expression"] for rule in policy["spec"]["validations"])
        self.assertIn(f"namespaceObject.metadata.labels['{label}'] == 'enabled'", expressions)
        self.assertIn("request.namespace == 'agentbox-pilot-b'", expressions)
        self.assertIn("runtimeClassName == 'agentbox-kata'", expressions)
        self.assertIn("serviceAccountName == 'agentbox-runtime'", expressions)
        self.assertIn("automountServiceAccountToken == false", expressions)
        self.assertIn("['v1.multus-cni.io/default-network'] == 'agentbox-kata-primary'", expressions)
        self.assertIn("!('k8s.v1.cni.cncf.io/networks' in variables.podMeta.annotations)", expressions)
        self.assertIn("!('istio.io/dataplane-mode' in namespaceObject.metadata.labels)", expressions)
        self.assertIn("!('ambient.istio.io/redirection' in variables.podMeta.annotations)", expressions)
        pin = json.loads((ROOT / "scripts/config/agentbox-acer.json").read_text())["runtimeImage"]
        self.assertIn(f"c.image == '{pin}'", expressions)
        self.assertIn("imagePullSecrets[0].name == 'harbor-pull'", expressions)
        self.assertIn("variables.podSpec.volumes.all(v, has(v.persistentVolumeClaim))", expressions)
        self.assertNotIn("'agentbox-runc'", expressions)
        self.assertNotIn("abx-acer-653a2b45", expressions)
        role = self.resource("Role", "agentbox-developer", PILOTS[1])
        self.assertFalse({"namespaces", "validatingadmissionpolicies", "validatingadmissionpolicybindings"}
                         & {resource for rule in role["rules"] for resource in rule["resources"]})

    def test_provider_denial_is_installed_before_operator_binding_is_split(self):
        def wave(kind, name):
            return int(self.resource(kind, name)["metadata"].get("annotations", {})
                       .get("argocd.argoproj.io/sync-wave", "0"))

        policy = wave("ValidatingAdmissionPolicy", "agentbox-provider-workloads")
        binding = wave("ValidatingAdmissionPolicyBinding", "agentbox-provider-workloads")
        old_binding = wave("ValidatingAdmissionPolicyBinding", "agentbox-pilot-workloads")
        self.assertLess(wave("Namespace", PILOTS[1]), policy)
        self.assertLess(policy, binding)
        self.assertLess(binding, old_binding)

    def test_provider_network_is_separate_and_not_automatically_activated(self):
        staged = documents(subprocess.check_output(
            ["kubectl", "kustomize", str(KATA_NETWORK)], text=True))
        by_kind = {}
        for item in staged:
            by_kind.setdefault(item["kind"], []).append(item)
        self.assertEqual({kind: len(items) for kind, items in by_kind.items()}, {
            "NetworkAttachmentDefinition": 1, "CiliumNetworkPolicy": 2,
            "ValidatingAdmissionPolicy": 1, "ValidatingAdmissionPolicyBinding": 1,
        })
        self.assertFalse({item["kind"] for item in self.objects}
                         & {"NetworkAttachmentDefinition", "CiliumNetworkPolicy"})
        runtime = documents(subprocess.check_output(
            ["kubectl", "kustomize", str(KATA_NETWORK.parent)], text=True))
        self.assertEqual([item["kind"] for item in runtime], ["RuntimeClass"])

        attachment = by_kind["NetworkAttachmentDefinition"][0]
        self.assertEqual(attachment["metadata"]["name"], "agentbox-kata-primary")
        self.assertEqual(attachment["metadata"]["namespace"], "kube-system")
        config = json.loads(attachment["spec"]["config"])
        self.assertEqual(config["name"], "cbr0")
        self.assertEqual([plugin["type"] for plugin in config["plugins"]],
                         ["flannel", "portmap", "cilium-cni"])
        self.assertEqual(config["plugins"][0]["delegate"], {
            "hairpinMode": True, "isDefaultGateway": True})
        self.assertEqual(config["plugins"][2]["chaining-mode"], "generic-veth")

        policies = by_kind["CiliumNetworkPolicy"]
        self.assertTrue(all(item["metadata"]["namespace"] == PILOTS[1] for item in policies))
        deny = next(item["spec"] for item in policies if item["spec"]["endpointSelector"] == {})
        self.assertEqual(deny, {
            "endpointSelector": {}, "enableDefaultDeny": {"ingress": True, "egress": True},
            "ingress": [{"fromEntities": ["none"]}], "egress": [{"toEntities": ["none"]}],
        })
        grant = next(item["spec"] for item in policies if item["spec"]["endpointSelector"] != {})
        self.assertEqual(grant["endpointSelector"], {
            "matchLabels": {"io.cilium.k8s.policy.serviceaccount": "agentbox-runtime"}})
        self.assertEqual(grant["enableDefaultDeny"], {"ingress": True, "egress": True})
        self.assertNotIn("ingress", grant)
        operator_policies = documents(
            (ROOT / "clusters/homelab/platform/cilium/agentbox-isolation.yaml").read_text())
        operator_grant = next(item["spec"] for item in operator_policies
                              if item["kind"] == "CiliumNetworkPolicy"
                              and item["metadata"]["name"] == "agentbox-runtime-egress")
        self.assertEqual(grant["egress"], operator_grant["egress"])

        owner = by_kind["ValidatingAdmissionPolicy"][0]
        self.assertEqual(owner["spec"]["failurePolicy"], "Fail")
        binding = by_kind["ValidatingAdmissionPolicyBinding"][0]
        self.assertEqual(binding["spec"]["policyName"], owner["metadata"]["name"])
        self.assertEqual(binding["spec"]["validationActions"], ["Deny"])
        self.assertNotIn("matchResources", binding["spec"])
        owner_expressions = " ".join(rule["expression"] for rule in owner["spec"]["validations"])
        for expression in ("request.namespace == 'agentbox-pilot-b'",
                           "runtimeClassName == 'agentbox-kata'",
                           "serviceAccountName == 'agentbox-runtime'",
                           "automountServiceAccountToken == false",
                           "['agentbox.dev/provider-test'] == 'enabled'"):
            self.assertIn(expression, owner_expressions)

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

    def test_egress_has_no_private_or_cross_developer_allow_rule(self):
        for namespace in PILOTS:
            policies = [item["spec"] for item in self.objects
                        if item["kind"] == "NetworkPolicy" and item["metadata"]["namespace"] == namespace]
            self.assertEqual(len(policies), 3)
            self.assertEqual(self.resource("NetworkPolicy", "agentbox-default-deny", namespace)["spec"], {
                "podSelector": {}, "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": [],
            })
            dns = self.resource("NetworkPolicy", "agentbox-dns", namespace)["spec"]["egress"]
            self.assertEqual(dns, [{
                "to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}},
                        "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}}}],
                "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}],
            }])
            outgoing = self.resource("NetworkPolicy", "agentbox-public-https", namespace)["spec"]["egress"]
            self.assertEqual(len(outgoing), 1)
            self.assertEqual(outgoing[0]["ports"], [{"protocol": "TCP", "port": 443}])
            self.assertEqual(len(outgoing[0]["to"]), 1)
            block = outgoing[0]["to"][0]["ipBlock"]
            self.assertEqual(block["cidr"], "0.0.0.0/0")
            excluded = [ipaddress.ip_network(cidr) for cidr in block["except"]]
            for address in ("10.244.1.2", "10.96.0.1", "192.168.1.1", "172.16.0.1",
                            "100.100.100.100", "169.254.169.254", "127.0.0.1", "198.18.0.1"):
                self.assertTrue(any(ipaddress.ip_address(address) in network for network in excluded), address)
            self.assertFalse(any(ipaddress.ip_address("1.1.1.1") in network for network in excluded))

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
        for label, drift, error in cases:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, error):
                state = self.hold()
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


if __name__ == "__main__":
    unittest.main()
