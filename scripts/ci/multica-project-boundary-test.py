#!/usr/bin/env python3
"""Check Multica project wiring, overlay, and exact pinned OCI chart."""

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "clusters/homelab/argocd/self-management/workloads-appproject.yaml"
STACK = ROOT / "IaC/homelab/us-west-2/apps/multica/stack.hcl"
APP = ROOT / "clusters/homelab/apps/multica"
CATALOG = ROOT / "scripts/config/harbor-helm-charts.json"
CHART_REF = "oci://ghcr.io/multica-ai/charts/multica"
CHART_VERSION = "0.4.29"
CHART_SHA256 = "e2d74f3cece74b1dd69dfb006f9f427af004a93faca5700c3e44a3e98f842cdd"
RENDER_CHART = "--chart" in sys.argv
if RENDER_CHART:
    sys.argv.remove("--chart")
OVERLAY_KINDS = {
    "AuthorizationPolicy", "ConfigMap", "Deployment", "ExternalSecret",
    "PeerAuthentication",
    "CiliumNetworkPolicy", "NetworkPolicy", "PersistentVolumeClaim",
    "Service", "ServiceAccount",
    "VirtualService",
}
CHART_KINDS = {"ConfigMap", "Deployment", "PersistentVolumeClaim", "Service"}


def safe(project, stack, objects, chart_objects=None):
    spec = project.get("spec", {})
    if project.get("kind") != "AppProject" or project.get("metadata", {}).get("name") != "homelab-workloads":
        return False
    if spec.get("clusterResourceWhitelist") != []:
        return False
    if set(spec.get("sourceRepos", [])) != {
        "https://github.com/Stuhlmuller/homelab.git",
        "https://bjw-s-labs.github.io/helm-charts",
        "ghcr.io/multica-ai/charts",
    }:
        return False
    if not any(destination.get("namespace") == "ai" and
               destination.get("server") == "https://kubernetes.default.svc"
               for destination in spec.get("destinations", [])):
        return False
    source = f'''{{
        repoURL        = "ghcr.io/multica-ai/charts"
        chart          = "multica"
        path           = "."
        targetRevision = "{CHART_VERSION}"
        helm = {{
          releaseName = "multica"
          valueFiles  = ["$values/clusters/homelab/apps/multica/values.yaml"]
        }}
      }}'''
    if ('project = "homelab-workloads"' not in stack or
            " ".join(stack.split()).count(" ".join(source.split())) != 1):
        return False
    if not objects or not all(obj.get("kind") in OVERLAY_KINDS and
                              obj.get("metadata", {}).get("namespace") == "ai" for obj in objects):
        return False
    # Helm's release namespace supplies the default for omitted object namespaces.
    return chart_objects is None or (bool(chart_objects) and all(
        obj.get("kind") in CHART_KINDS and
        obj.get("metadata", {}).get("namespace") in (None, "ai") for obj in chart_objects))


def render_chart():
    catalog = json.loads(CATALOG.read_text())
    matching = [row for row in catalog["charts"] if row.get("chart") == "multica"]
    if matching != [{"chart": "multica", "version": CHART_VERSION,
                     "repository": "ghcr.io/multica-ai/charts", "sha256": CHART_SHA256}]:
        raise AssertionError("reviewed Multica chart catalog identity changed")
    with tempfile.TemporaryDirectory(prefix="multica-chart-check-") as temporary:
        directory = Path(temporary)
        registry = directory / "registry.json"
        registry.write_text('{"auths":{}}\n')
        env = {**os.environ, "DOCKER_CONFIG": str(directory)}
        subprocess.run(["helm", "pull", CHART_REF, "--version", CHART_VERSION,
                        "--destination", str(directory), "--registry-config", str(registry)],
                       env=env, check=True, capture_output=True, timeout=90)
        package = directory / f"multica-{CHART_VERSION}.tgz"
        if hashlib.sha256(package.read_bytes()).hexdigest() != CHART_SHA256:
            raise AssertionError("Multica chart package differs from reviewed digest")
        rendered = subprocess.check_output([
            "helm", "template", "multica", str(package), "--namespace", "ai",
            "--include-crds", "--values", str(APP / "values.yaml")],
            text=True, timeout=90)
    return json.loads(subprocess.check_output(
        ["yq", "eval-all", "-o=json", "-I=0", "[.]", "-"],
        input=rendered, text=True))


def postgres_identity_errors(objects):
    selector = {"matchLabels": {
        "app.kubernetes.io/name": "multica",
        "app.kubernetes.io/instance": "multica",
        "app.kubernetes.io/component": "postgres",
    }}
    errors = []
    accounts = [obj for obj in objects if obj.get("kind") == "ServiceAccount"
                and obj.get("metadata", {}).get("name") == "multica-postgres"
                and obj.get("metadata", {}).get("namespace") == "ai"]
    if (len(accounts) != 1
            or accounts[0].get("automountServiceAccountToken") is not False):
        errors.append("PostgreSQL requires one tokenless multica-postgres ServiceAccount")

    deployments = [obj for obj in objects if obj.get("kind") == "Deployment"
                   and obj.get("metadata", {}).get("name") == "multica-postgres"
                   and obj.get("metadata", {}).get("namespace") == "ai"]
    template = deployments[0].get("spec", {}).get("template", {}) if len(deployments) == 1 else {}
    pod_spec = template.get("spec", {})
    labels = template.get("metadata", {}).get("labels", {})
    if not selector["matchLabels"].items() <= labels.items():
        errors.append("PostgreSQL Pod labels must match both workload policies")

    def selects_database(obj):
        # A second, broader ALLOW adds grants even if the narrow one is intact.
        match = obj.get("spec", {}).get("selector", {}).get("matchLabels", {})
        return match.items() <= labels.items()

    if (len(deployments) != 1 or pod_spec.get("serviceAccountName") != "multica-postgres"
            or pod_spec.get("automountServiceAccountToken") is not False):
        errors.append("PostgreSQL Deployment must use its dedicated tokenless identity")

    expected_auth = {
        "selector": selector,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": ["cluster.local/ns/ai/sa/default"]}}],
            "to": [{"operation": {"ports": ["5432"]}}],
        }],
    }
    db_auths = [obj for obj in objects if obj.get("kind") == "AuthorizationPolicy"
                and obj.get("metadata", {}).get("namespace") == "ai"
                and selects_database(obj)]
    if (len(db_auths) != 1
            or db_auths[0].get("metadata", {}).get("name") != "multica-postgres-allow-required-clients"
            or db_auths[0].get("spec") != expected_auth):
        errors.append("PostgreSQL must retain only the default backend client on TCP 5432")

    expected_peer_auth = {"selector": selector, "mtls": {"mode": "STRICT"}}
    db_peer_auths = [obj for obj in objects if obj.get("kind") == "PeerAuthentication"
                     and obj.get("metadata", {}).get("namespace") == "ai"
                     and selects_database(obj)]
    if (len(db_peer_auths) != 1
            or db_peer_auths[0].get("metadata", {}).get("name") != "multica-postgres-strict-mtls"
            or db_peer_auths[0].get("spec") != expected_peer_auth):
        errors.append("PostgreSQL requires one STRICT workload-selected PeerAuthentication")

    baselines = [obj for obj in objects if obj.get("kind") == "NetworkPolicy"
                 and obj.get("metadata", {}).get("namespace") == "ai"
                 and obj.get("spec", {}).get("podSelector", {}).get(
                     "matchLabels", {}).items() <= labels.items()]
    if (len(baselines) != 1 or baselines[0]["metadata"]["name"] != "multica-postgres"
            or baselines[0]["spec"] != {"podSelector": selector, "policyTypes": ["Ingress", "Egress"]}):
        errors.append("PostgreSQL requires a closed baseline without a direct PostgreSQL grant")

    database_endpoint_labels = {
        **labels,
        "io.cilium.k8s.policy.serviceaccount": "multica-postgres",
        "k8s:io.kubernetes.pod.namespace": "ai",
    }

    def selects_database_endpoint(obj):
        match = obj.get("spec", {}).get("endpointSelector", {}).get("matchLabels", {})
        return match.items() <= database_endpoint_labels.items()

    expected_cilium = {
        "endpointSelector": {"matchLabels": {
            **selector["matchLabels"],
            "io.cilium.k8s.policy.serviceaccount": "multica-postgres",
            "k8s:io.kubernetes.pod.namespace": "ai",
        }},
        "ingress": [{
            "fromEndpoints": [{"matchLabels": {
                "app.kubernetes.io/name": "multica",
                "app.kubernetes.io/instance": "multica",
                "app.kubernetes.io/component": "backend",
                "io.cilium.k8s.policy.serviceaccount": "default",
                "k8s:io.kubernetes.pod.namespace": "ai",
            }}],
            "toPorts": [{"ports": [{"port": "15008", "protocol": "TCP"}]}],
        }],
    }
    db_cilium_policies = [obj for obj in objects
                          if obj.get("kind") == "CiliumNetworkPolicy"
                          and obj.get("metadata", {}).get("namespace") == "ai"
                          and selects_database_endpoint(obj)]
    if (len(db_cilium_policies) != 1
            or db_cilium_policies[0].get("metadata", {}).get("name") != "multica-postgres-ambient"
            or db_cilium_policies[0].get("spec") != expected_cilium):
        errors.append("PostgreSQL HBONE ingress must allow only the labeled ai/default backend on TCP 15008")
    return errors


class MulticaProjectBoundaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(PROJECT)], text=True))
        cls.stack = STACK.read_text()
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APP)], text=True)
        cls.objects = json.loads(subprocess.check_output(
            ["yq", "eval-all", "-o=json", "-I=0", "[.]", "-"],
            input=rendered, text=True))
        cls.chart_objects = render_chart() if RENDER_CHART else None

    def test_namespaced_multica_contract(self):
        self.assertTrue(safe(self.project, self.stack, self.objects, self.chart_objects))

    def test_postgres_has_dedicated_identity_and_scoped_strict_mtls(self):
        self.assertEqual(postgres_identity_errors(self.objects), [])
        mutations = []

        drifted_labels = copy.deepcopy(self.objects)
        next(obj for obj in drifted_labels if obj.get("kind") == "Deployment"
             and obj.get("metadata", {}).get("name") == "multica-postgres")[
                 "spec"]["template"]["metadata"]["labels"].pop("app.kubernetes.io/component")
        mutations.append(drifted_labels)

        overlapping = copy.deepcopy(self.objects)
        next(obj for obj in overlapping if obj.get("kind") == "AuthorizationPolicy"
             and obj.get("metadata", {}).get("name") == "multica-backend-allow-required-clients")[
                 "spec"]["selector"]["matchLabels"].pop("app.kubernetes.io/component")
        mutations.append(overlapping)

        default_identity = copy.deepcopy(self.objects)
        next(obj for obj in default_identity if obj.get("kind") == "Deployment"
             and obj.get("metadata", {}).get("name") == "multica-postgres")[
                 "spec"]["template"]["spec"]["serviceAccountName"] = "default"
        mutations.append(default_identity)

        token_enabled = copy.deepcopy(self.objects)
        next(obj for obj in token_enabled if obj.get("kind") == "ServiceAccount"
             and obj.get("metadata", {}).get("name") == "multica-postgres")[
                 "automountServiceAccountToken"] = True
        mutations.append(token_enabled)

        broad_port = copy.deepcopy(self.objects)
        next(obj for obj in broad_port if obj.get("kind") == "AuthorizationPolicy"
             and obj.get("metadata", {}).get("name") == "multica-postgres-allow-required-clients")[
                 "spec"]["rules"][0].pop("to")
        mutations.append(broad_port)

        changed_client = copy.deepcopy(self.objects)
        next(obj for obj in changed_client if obj.get("kind") == "AuthorizationPolicy"
             and obj.get("metadata", {}).get("name") == "multica-postgres-allow-required-clients")[
                 "spec"]["rules"][0]["from"][0]["source"]["principals"] = [
                     "cluster.local/ns/ai/sa/multica-backend"]
        mutations.append(changed_client)

        permissive_mtls = copy.deepcopy(self.objects)
        next(obj for obj in permissive_mtls if obj.get("kind") == "PeerAuthentication")[
            "spec"]["mtls"]["mode"] = "PERMISSIVE"
        mutations.append(permissive_mtls)

        direct = copy.deepcopy(self.objects)
        next(obj for obj in direct if obj.get("kind") == "NetworkPolicy"
             and obj["metadata"]["name"] == "multica-postgres")["spec"]["ingress"] = [
                 {"ports": [{"port": 5432, "protocol": "TCP"}]}]
        mutations.append(direct)

        broad_cilium_peer = copy.deepcopy(self.objects)
        cilium = next(obj for obj in broad_cilium_peer
                      if obj.get("kind") == "CiliumNetworkPolicy")
        cilium["spec"]["ingress"][0]["fromEndpoints"][0]["matchLabels"].pop(
            "io.cilium.k8s.policy.serviceaccount")
        mutations.append(broad_cilium_peer)

        broad_cilium_destination = copy.deepcopy(self.objects)
        cilium = next(obj for obj in broad_cilium_destination
                      if obj.get("kind") == "CiliumNetworkPolicy")
        cilium["spec"]["endpointSelector"]["matchLabels"].pop(
            "io.cilium.k8s.policy.serviceaccount")
        mutations.append(broad_cilium_destination)

        overlapping_cilium = copy.deepcopy(self.objects)
        cilium = next(obj for obj in overlapping_cilium
                      if obj.get("kind") == "CiliumNetworkPolicy")
        broad = copy.deepcopy(cilium)
        broad["metadata"]["name"] = "multica-postgres-broader-ambient"
        broad["spec"]["endpointSelector"]["matchLabels"].pop(
            "app.kubernetes.io/component")
        overlapping_cilium.append(broad)
        mutations.append(overlapping_cilium)

        for changed in mutations:
            with self.subTest(resources=changed):
                self.assertTrue(postgres_identity_errors(changed))

    def test_rejects_project_or_render_expansion(self):
        project = copy.deepcopy(self.project)
        project["spec"]["clusterResourceWhitelist"].append({"group": "", "kind": "PersistentVolume"})
        self.assertFalse(safe(project, self.stack, self.objects))
        project = copy.deepcopy(self.project)
        project["spec"]["sourceRepos"].append("*")
        self.assertFalse(safe(project, self.stack, self.objects))
        objects = copy.deepcopy(self.objects)
        objects.append({"kind": "ClusterRole", "metadata": {"name": "multica", "namespace": "ai"}})
        self.assertFalse(safe(self.project, self.stack, objects))
        self.assertFalse(safe(self.project, self.stack, self.objects, [
            {"kind": "ClusterRole", "metadata": {"name": "multica", "namespace": "ai"}}]))
        self.assertFalse(safe(self.project, self.stack, self.objects, [
            {"kind": "CSIDriver", "metadata": {"name": "multica", "namespace": "ai"}}]))
        self.assertFalse(safe(self.project, self.stack.replace('project = "homelab-workloads"', 'project = "homelab"'), self.objects))
        self.assertFalse(safe(self.project, self.stack.replace('targetRevision = "0.4.29"', 'targetRevision = "0.4.30"'), self.objects))


if __name__ == "__main__":
    unittest.main()
