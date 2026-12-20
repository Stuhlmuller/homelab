"""Check the Prowlarr identity and port contract through the Argo overlay."""

import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "clusters/homelab/apps"
PROWLARR = APPS / "prowlarr"

NAMESPACE = "k8s:io.kubernetes.pod.namespace"
SERVICE_ACCOUNT = "io.cilium.k8s.policy.serviceaccount"
APP_NAME = "k8s:app.kubernetes.io/name"
APP_CONTROLLER = "k8s:app.kubernetes.io/controller"
HBONE = [{"ports": [{"port": "15008", "protocol": "TCP"}]}]


def read_yaml(path="-", *, stdin=None):
    result = subprocess.run(
        ["yq", "-o=json", "-I=0", ".", str(path)],
        input=stdin, capture_output=True, text=True, check=True,
    )
    return [json.loads(line) for line in result.stdout.splitlines() if line]


def peer(namespace, account, **labels):
    return {"matchLabels": {NAMESPACE: namespace, SERVICE_ACCOUNT: account, **labels}}


class ProwlarrPolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(PROWLARR)], text=True)
        cls.resources = read_yaml(stdin=rendered)
        cls.cilium = cls.spec("CiliumNetworkPolicy")
        cls.authz = cls.spec("AuthorizationPolicy")

    @classmethod
    def spec(cls, kind):
        resources = [obj for obj in cls.resources if obj["kind"] == kind]
        if len(resources) != 1 or resources[0]["metadata"]["namespace"] != "media":
            raise AssertionError(f"Expected one {kind} for Prowlarr in media")
        return resources[0]["spec"]

    def test_selects_the_ambient_deployment(self):
        values, = read_yaml(PROWLARR / "values.yaml")
        controller = values["controllers"]["prowlarr"]
        account = controller["serviceAccount"]["identifier"]
        self.assertEqual(account, "prowlarr")
        self.assertIn(account, values["serviceAccount"])
        self.assertEqual(controller["pod"]["labels"]["istio.io/dataplane-mode"], "ambient")
        for probe in ("startup", "readiness", "liveness"):
            command = controller["containers"]["app"]["probes"][probe]["spec"]["exec"]["command"]
            self.assertIn("http://127.0.0.1:9696/initialize.json", command[-1])

        self.assertEqual(self.cilium["endpointSelector"], peer(
            "media", account, **{APP_NAME: "prowlarr", APP_CONTROLLER: "prowlarr"},
        ))
        self.assertEqual(self.cilium["enableDefaultDeny"], {"ingress": True, "egress": True})
        selector = {"matchLabels": {
            "app.kubernetes.io/name": "prowlarr", "app.kubernetes.io/controller": "prowlarr",
        }}
        self.assertEqual(self.spec("PeerAuthentication"), {
            "selector": selector, "mtls": {"mode": "STRICT"},
        })
        self.assertEqual(self.authz["selector"], selector)
        self.assertEqual(values["service"]["app"]["ports"]["http"]["port"], 9696)

    def test_ingress_requires_named_hbone_peers_and_authenticated_app_port(self):
        ingress_peers = [
            peer("traefik", "traefik", **{APP_NAME: "traefik"}),
            peer("istio-system", "istio-ingressgateway", **{"k8s:istio": "ingressgateway"}),
            peer("monitoring", "uptime-kuma", **{APP_NAME: "uptime-kuma"}),
            peer("media", "radarr", **{APP_NAME: "radarr"}),
            peer("media", "sonarr", **{APP_NAME: "sonarr"}),
        ]
        self.assertEqual(
            self.cilium["ingress"], [{"fromEndpoints": ingress_peers, "toPorts": HBONE}],
        )
        principals = [
            f"cluster.local/ns/{labels[NAMESPACE]}/sa/{labels[SERVICE_ACCOUNT]}"
            for labels in (entry["matchLabels"] for entry in ingress_peers)
        ]
        self.assertEqual(self.authz["action"], "ALLOW")
        self.assertEqual(self.authz["rules"], [{
            "from": [{"source": {"principals": principals}}],
            "to": [{"operation": {"ports": ["9696"]}}],
        }])

    def test_egress_only_permits_named_cluster_peers(self):
        dns, ambient = self.cilium["egress"]
        self.assertEqual(dns, {
            "toEndpoints": [peer("kube-system", "coredns", **{"k8s:k8s-app": "kube-dns"})],
            "toPorts": [{"ports": [{"port": "53", "protocol": mode} for mode in ("UDP", "TCP")]}],
        })
        self.assertEqual(ambient, {
            "toEndpoints": [
                peer("media", app, **{APP_NAME: app}) for app in ("media-postgres", "radarr", "sonarr")
            ],
            "toPorts": HBONE,
        })
        database_grants = read_yaml(APPS / "media-postgres/networkpolicy.yaml")
        db_ambient = next(
            doc for doc in database_grants if doc["metadata"]["name"] == "media-postgres-ambient"
        )
        db_ingress, = db_ambient["spec"]["ingress"]
        self.assertIn(
            peer("media", "prowlarr", **{"app.kubernetes.io/name": "prowlarr"}),
            db_ingress["fromEndpoints"],
        )
        self.assertEqual(db_ingress["toPorts"], HBONE)


if __name__ == "__main__":
    unittest.main()
