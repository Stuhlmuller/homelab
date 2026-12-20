"""Validate the rendered database prerequisite without accessing credentials."""

import copy
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def check(objects):
    indexed = {(item["kind"], item["metadata"]["name"]): item for item in objects}
    statefulset = indexed["StatefulSet", "litellm-postgres"]
    wave = "argocd.argoproj.io/sync-wave"
    database_wave = int(statefulset["metadata"].get("annotations", {}).get(wave, "0"))
    policy_ids = (
        ("NetworkPolicy", "litellm-postgres"),
        ("CiliumNetworkPolicy", "litellm-postgres-ambient"),
        ("PeerAuthentication", "litellm-postgres-strict-mtls"),
        ("AuthorizationPolicy", "litellm-postgres"),
    )
    for kind, name in policy_ids:
        policy_wave = int(indexed[kind, name]["metadata"].get("annotations", {}).get(wave, "0"))
        assert policy_wave < database_wave, f"{kind} must precede PostgreSQL"
    account = indexed["ServiceAccount", "litellm-postgres"]
    assert account["automountServiceAccountToken"] is False
    assert int(account["metadata"]["annotations"][wave]) < database_wave
    pod = statefulset["spec"]["template"]["spec"]
    assert pod["serviceAccountName"] == "litellm-postgres"
    assert pod["automountServiceAccountToken"] is False
    assert pod["securityContext"]["runAsNonRoot"]
    assert statefulset["spec"]["replicas"] == 1
    claim = statefulset["spec"]["volumeClaimTemplates"][0]
    assert claim["spec"]["storageClassName"] == "nfs-default"
    assert claim["spec"]["resources"]["requests"]["storage"] == "20Gi"
    container = pod["containers"][0]
    env = {item["name"]: item for item in container["env"]}
    assert "POSTGRES_PASSWORD" not in env
    assert env["POSTGRES_PASSWORD_FILE"]["value"] == "/run/secrets/litellm-postgres/POSTGRES_PASSWORD"
    for probe in ("readinessProbe", "livenessProbe"):
        assert container[probe]["exec"]["command"][-1] == "SELECT 1"
    client = indexed["ExternalSecret", "litellm-postgres-client"]["spec"]
    assert set(client["target"]["template"]["data"]) == {"password"}
    assert [item["remoteRef"]["key"] for item in client["data"]] == [
        "/homelab/litellm/postgres-app-password"]
    auth = indexed["ExternalSecret", "litellm-postgres-auth"]["spec"]
    assert {item["remoteRef"]["key"] for item in auth["data"]} == {
        "/homelab/litellm/postgres-admin-password", "/homelab/litellm/postgres-app-password"}
    network = indexed["NetworkPolicy", "litellm-postgres"]["spec"]
    assert network["podSelector"] == {"matchLabels": {"app.kubernetes.io/name": "litellm-postgres"}}
    assert network["policyTypes"] == ["Ingress", "Egress"]
    assert network.get("egress", []) == []
    assert network.get("ingress", []) == []
    cilium = indexed["CiliumNetworkPolicy", "litellm-postgres-ambient"]["spec"]
    assert cilium["endpointSelector"]["matchLabels"] == {
        "app.kubernetes.io/name": "litellm-postgres",
        "io.cilium.k8s.policy.serviceaccount": "litellm-postgres"}
    assert cilium.get("egress", []) == []
    assert cilium["ingress"] == [{"fromEndpoints": [{"matchLabels": {
        "app.kubernetes.io/name": "litellm",
        "io.cilium.k8s.policy.serviceaccount": "litellm",
        "k8s:io.kubernetes.pod.namespace": "ai"}}], "toPorts": [{"ports": [
            {"port": "15008", "protocol": "TCP"}]}]}]
    peer = indexed["PeerAuthentication", "litellm-postgres-strict-mtls"]["spec"]
    assert peer["selector"] == {"matchLabels": {"app.kubernetes.io/name": "litellm-postgres"}}
    assert peer["mtls"]["mode"] == "STRICT"
    policy = indexed["AuthorizationPolicy", "litellm-postgres"]["spec"]
    assert policy["selector"] == {"matchLabels": {"app.kubernetes.io/name": "litellm-postgres"}}
    assert policy["action"] == "ALLOW"
    assert policy["rules"] == [{"from": [{"source": {"principals": [
        "cluster.local/ns/ai/sa/litellm"]}}], "to": [{"operation": {"ports": ["5432"]}}]}]
    init = indexed["ConfigMap", "litellm-postgres-initdb"]["data"]["00-create-litellm-database.sh"]
    assert "CREATE USER litellm WITH PASSWORD :'app_password';" in init
    assert "SUPERUSER" not in init
    assert "CREATE DATABASE litellm OWNER litellm;" in init


if __name__ == "__main__":
    rendered = subprocess.check_output([
        "kubectl", "kustomize", str(ROOT / "clusters/homelab/apps/litellm")], text=True)
    objects = json.loads(subprocess.check_output([
        "yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered, text=True))
    check(objects)
    def rejects(kind, name, mutator, message):
        index = next(i for i, item in enumerate(objects) if item["kind"] == kind and item["metadata"]["name"] == name)
        changed = objects.copy()
        changed[index] = copy.deepcopy(objects[index])
        mutator(changed[index])
        try:
            check(changed)
        except (AssertionError, KeyError, TypeError):
            return
        raise AssertionError(message)

    rejects("ExternalSecret", "litellm-postgres-client", lambda resource: resource["spec"]["data"][0]["remoteRef"].update(
        key="/homelab/litellm/postgres-admin-password"), "Admin database credential accepted as client")
    rejects("AuthorizationPolicy", "litellm-postgres", lambda resource: resource["spec"].update(rules=[]),
        "Empty database authorization accepted")
    rejects("ServiceAccount", "litellm-postgres", lambda resource: resource.update(automountServiceAccountToken=True),
        "Token mounting accepted")
    rejects("StatefulSet", "litellm-postgres", lambda resource: resource["spec"]["template"]["spec"].update(
        serviceAccountName="default"), "Default database identity accepted")
    rejects("NetworkPolicy", "litellm-postgres", lambda resource: resource["spec"].update(
        ingress=[{"ports": [{"protocol": "TCP", "port": 5432}]}]), "Direct PostgreSQL ingress accepted")
    rejects("NetworkPolicy", "litellm-postgres", lambda resource: resource["spec"].update(
        ingress=[{"from": [{"podSelector": {"matchLabels": {"app.kubernetes.io/name": "litellm"}}}],
                  "ports": [{"protocol": "TCP", "port": 15008}]}]), "Label-only HBONE grant accepted")
    rejects("NetworkPolicy", "litellm-postgres", lambda resource: resource["spec"].update(
        podSelector={}), "Broad database NetworkPolicy selector accepted")
    rejects("NetworkPolicy", "litellm-postgres", lambda resource: resource["spec"].update(
        egress=[{}]), "Database egress accepted")
    rejects("CiliumNetworkPolicy", "litellm-postgres-ambient", lambda resource: resource["spec"]["ingress"][0]["fromEndpoints"][0]["matchLabels"].update(
        {"io.cilium.k8s.policy.serviceaccount": "default"}), "Unrelated ambient source accepted")
    rejects("CiliumNetworkPolicy", "litellm-postgres-ambient", lambda resource: resource["spec"]["ingress"][0]["toPorts"][0]["ports"][0].update(
        port="5432"), "Plain PostgreSQL port at CNI accepted")
    rejects("PeerAuthentication", "litellm-postgres-strict-mtls", lambda resource: resource["spec"]["mtls"].update(
        mode="PERMISSIVE"), "Permissive PostgreSQL mTLS accepted")
    rejects("AuthorizationPolicy", "litellm-postgres", lambda resource: resource["spec"].update(
        selector={}), "Broad database authorization selector accepted")
    for kind, name in (
        ("NetworkPolicy", "litellm-postgres"),
        ("CiliumNetworkPolicy", "litellm-postgres-ambient"),
        ("PeerAuthentication", "litellm-postgres-strict-mtls"),
        ("AuthorizationPolicy", "litellm-postgres"),
    ):
        def remove_wave(resource):
            resource["metadata"]["annotations"].pop("argocd.argoproj.io/sync-wave")
        rejects(kind, name, remove_wave, f"{kind} without an earlier sync wave accepted")
    print("LiteLLM database isolation, persistence, file secrets and negative checks passed")
