#!/usr/bin/env python3
"""Offline native auth-proxy chart contracts; no controller/API/network calls."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/tailscale"
CHART = APP / "ci-api-proxy"


def documents(data):
    parsed = json.loads(
        subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=data, text=True
        )
    )
    return [item for item in parsed if item is not None]


class APIProxyTest(unittest.TestCase):
    def render(self, values=None):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "values.json"
            source.write_text(json.dumps(values or {}))
            return subprocess.run(
                [
                    "helm",
                    "template",
                    "homelab-ci-api",
                    str(CHART),
                    "--namespace",
                    "tailscale",
                    "--values",
                    str(source),
                ],
                capture_output=True,
                text=True,
                check=False,
            )

    def enabled(self, digest=None):
        # An authored synthetic checksum; never resolve or pull a runtime image.
        return {"enabled": True, "image": {"digest": digest or "sha256:" + "a" * 64}}

    def test_default_and_explicit_disabled_render_nothing(self):
        for values in ({}, {"enabled": False}):
            with self.subTest(values=values):
                result = self.render(values)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(documents(result.stdout), [])

    def test_enabled_requires_valid_runtime_digest_and_boolean(self):
        cases = [
            {"enabled": True},
            self.enabled("latest"),
            self.enabled("sha256:short"),
            self.enabled("sha256:" + "A" * 64),
            self.enabled("sha256:" + "a" * 65),
            self.enabled("sha256:" + "a" * 64 + "\n"),
            self.enabled() | {"replicas": 2},
            self.enabled() | {"kubeAPIServer": {"mode": "noauth"}},
            self.enabled() | {"tags": ["tag:k8s"]},
            self.enabled("docker.io/tailscale/tailscale"),
            {"enabled": True, "image": {"digest": ""}},
            {"enabled": True, "image": {"digest": None}},
            {"enabled": True, "image": {"digest": 1}},
            {"enabled": "false"},
            self.enabled()
            | {
                "image": {
                    "digest": "sha256:" + "a" * 64,
                    "repository": "docker.io/tailscale/tailscale",
                }
            },
        ]
        for values in cases:
            with self.subTest(values=values):
                result = self.render(values)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout.strip())

    def test_two_native_cluster_scoped_resources_only(self):
        result = self.render(self.enabled())
        self.assertEqual(result.returncode, 0, result.stderr)
        proxy_class, group = documents(result.stdout)
        self.assertEqual(
            (proxy_class["kind"], group["kind"]), ("ProxyClass", "ProxyGroup")
        )
        for resource in (proxy_class, group):
            self.assertEqual(resource["apiVersion"], "tailscale.com/v1alpha1")
            self.assertEqual(resource["metadata"]["name"], "homelab-ci-api")
            self.assertNotIn("namespace", resource["metadata"])
        self.assertEqual(
            group["spec"],
            {
                "type": "kube-apiserver",
                "replicas": 1,
                "hostnamePrefix": "homelab-ci-api",
                "tags": ["tag:homelab-ci-api"],
                "proxyClass": "homelab-ci-api",
                "kubeAPIServer": {"mode": "auth", "hostname": "homelab-ci-api"},
            },
        )
        pod = proxy_class["spec"]["statefulSet"]["pod"]
        self.assertEqual(
            pod["nodeSelector"], {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"}
        )
        self.assertEqual(
            set(pod), {"imagePullSecrets", "nodeSelector", "tailscaleContainer"}
        )
        self.assertEqual(
            pod["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}]
        )
        container = pod["tailscaleContainer"]
        self.assertEqual(
            container,
            {
                "image": "harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-proxy@sha256:"
                + "a" * 64,
                "imagePullPolicy": "Always",
                "resources": {
                    "requests": {"cpu": "100m", "memory": "128Mi"},
                    "limits": {"cpu": "500m", "memory": "384Mi"},
                },
            },
        )
        self.assertNotIn("tailscaleInitContainer", pod)
        self.assertNotIn("env", container)

    def test_runtime_digest_changes_only_the_new_class_image(self):
        first = documents(self.render(self.enabled()).stdout)
        second = documents(self.render(self.enabled("sha256:" + "b" * 64)).stdout)
        first_image = first[0]["spec"]["statefulSet"]["pod"]["tailscaleContainer"][
            "image"
        ]
        second_image = second[0]["spec"]["statefulSet"]["pod"]["tailscaleContainer"][
            "image"
        ]
        self.assertNotEqual(first_image, second_image)
        self.assertEqual(
            second_image,
            "harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-proxy@sha256:"
            + "b" * 64,
        )
        first[0]["spec"]["statefulSet"]["pod"]["tailscaleContainer"]["image"] = (
            second_image
        )
        self.assertEqual(first, second)

    def test_operator_uses_harbor_and_the_larger_node_pool(self):
        values = documents((APP / "values.yaml").read_text())[0]
        operator = values["operatorConfig"]
        self.assertEqual(operator["nodeSelector"], {
            "kubernetes.io/os": "linux",
            "homelab.stuhlmuller.dev/batch-memory": "6gi-plus",
        })
        self.assertEqual(operator["resources"]["requests"], {
            "cpu": "200m", "memory": "160Mi",
        })
        self.assertNotIn("repo", operator["image"])
        self.assertEqual(operator["image"]["repository"],
                         "harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-operator")
        self.assertEqual(values["imagePullSecrets"], [{"name": "harbor-proxy-dockerhub-pull"}])

    def test_current_operator_connector_and_signer_remain_separate(self):
        active = documents(
            subprocess.check_output(["kubectl", "kustomize", str(APP)], text=True)
        )
        self.assertFalse(
            any(resource["kind"] in ("ProxyClass", "ProxyGroup") for resource in active)
        )
        connector = next(
            resource for resource in active if resource["kind"] == "Connector"
        )
        self.assertEqual(connector["metadata"]["name"], "homelab-exit-node")
        self.assertEqual(connector["spec"]["tags"], ["tag:k8s"])
        self.assertEqual(connector["spec"]["proxyClass"], "harbor-proxy")
        self.assertEqual(connector["spec"]["hostname"], "homelab-exit-node")
        self.assertIs(connector["spec"]["exitNode"], True)
        self.assertEqual(
            connector["spec"]["subnetRouter"]["advertiseRoutes"], ["10.1.0.0/24"]
        )
        values = documents((APP / "values.yaml").read_text())[0]
        self.assertEqual(
            values["operatorConfig"]["hostname"], "homelab-tailscale-operator"
        )
        self.assertEqual(values["operatorConfig"]["defaultTags"], ["tag:k8s-operator"])
        self.assertEqual(values["proxyConfig"]["defaultTags"], "tag:k8s")
        self.assertEqual(values["apiServerProxyConfig"]["mode"], "true")
        classes = documents(
            subprocess.check_output(
                [
                    "helm",
                    "template",
                    "tailscale-proxyclasses",
                    str(APP / "proxyclasses"),
                    "--namespace",
                    "tailscale",
                    "--values",
                    str(APP / "values.yaml"),
                ],
                text=True,
            )
        )
        self.assertCountEqual(
            [(item["kind"], item["metadata"]["name"]) for item in classes],
            [("ProxyClass", name) for name in ("codex-signer", "adguard-dns", "adguard-dns-secondary",
                                               "tailnet-dns", "tailnet-dns-secondary", "harbor-proxy")],
        )
        digest = documents((APP / "values.yaml").read_text())[0]["proxyConfig"]["image"]["digest"]
        staged, = [item for item in classes if item["metadata"]["name"] == "harbor-proxy"]
        container = {
            "image": f"harbor.stinkyboi.com/proxy-dockerhub/tailscale/tailscale@{digest}",
            "imagePullPolicy": "IfNotPresent",
        }
        self.assertEqual(staged["spec"], {"statefulSet": {"pod": {
            "imagePullSecrets": [{"name": "harbor-proxy-dockerhub-pull"}],
            "tailscaleContainer": container,
            "tailscaleInitContainer": container,
        }}})
        expected = f"harbor.stinkyboi.com/mirror/docker.io/tailscale/tailscale@{digest}"
        for name, namespace in (("adguard-dns", "automation"), ("tailnet-dns", "tailnet-dns")):
            with self.subTest(resolver=name):
                resource, = [item for item in classes if item["metadata"]["name"] == name]
                pod = resource["spec"]["statefulSet"]["pod"]
                secondary, = [item for item in classes if item["metadata"]["name"] == name + "-secondary"]
                standby = secondary["spec"]["statefulSet"]["pod"]
                self.assertEqual(standby, {
                    **pod,
                    "imagePullSecrets": [{"name": "harbor-proxy-dockerhub-pull"}],
                    **{key: {**pod[key], "image": staged["spec"]["statefulSet"]["pod"][key]["image"]}
                       for key in ("tailscaleContainer", "tailscaleInitContainer")},
                })
                self.assertEqual(pod["nodeSelector"], {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"})
                for container in ("tailscaleContainer", "tailscaleInitContainer"):
                    self.assertEqual(pod[container]["image"], expected)
                    self.assertEqual(pod[container]["imagePullPolicy"], "Always")
                self.assertEqual(pod["tailscaleContainer"]["resources"]["requests"],
                                 {"cpu": "20m", "memory": "80Mi"})
                anti = pod["affinity"]["podAntiAffinity"]
                self.assertEqual(anti["requiredDuringSchedulingIgnoredDuringExecution"], [{
                    "topologyKey": "kubernetes.io/hostname",
                    "labelSelector": {
                        "matchLabels": {
                            "tailscale.com/managed": "true",
                            "tailscale.com/parent-resource-type": "svc",
                            "tailscale.com/parent-resource-ns": namespace,
                        },
                        "matchExpressions": [{
                            "key": "tailscale.com/parent-resource",
                            "operator": "In",
                            "values": [name, name + "-secondary"],
                        }],
                    },
                }])
        registration = (
            ROOT / "IaC/homelab/us-west-2/apps/tailscale/stack.hcl"
        ).read_text()
        self.assertNotIn("tailscale/ci-api-proxy", registration)
        self.assertEqual(
            json.loads((CHART / "values.schema.json").read_text())["properties"][
                "enabled"
            ]["type"],
            "boolean",
        )

    def test_chart_does_not_store_a_runtime_pin(self):
        values = documents((CHART / "values.yaml").read_text())[0]
        self.assertEqual(values, {"enabled": False, "image": {"digest": ""}})
        self.assertNotIn("proxyConfig", values)
        self.assertNotIn("operatorConfig", values)


if __name__ == "__main__":
    unittest.main()
