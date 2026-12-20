"""Validate the reviewed image rewrite catalog and admission decisions."""
import base64
import importlib.util
import io
import json
from pathlib import Path
import subprocess
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "clusters/homelab/platform/image-policy"
spec = importlib.util.spec_from_file_location("image_rewrite", ROOT / "projects/image-rewrite/image-rewrite.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
selected = json.loads((POLICY / "images.json").read_text())
assert selected["images"] and selected == catalog
mapping = module.destinations(selected)
for item in selected["images"]:
    source = item["source"]
    if ":" in source.split("@", 1)[0].rsplit("/", 1)[-1]:
        assert mapping[module.normalize(source)] == mapping[module.normalize(source.split("@", 1)[0])]

def check(images, *, subresource="", allowed=True):
    review = {"request": {"uid": "check", "subResource": subresource,
                          "object": {"spec": {key: [{"name": key, "image": value}]
                                               for key, value in images.items()}}}}
    result = module.mutate(review, mapping)["response"]
    assert result["uid"] == "check" and result["allowed"] is allowed
    if allowed and result.get("patch"):
        return json.loads(base64.b64decode(result["patch"]))
    return []

# Existing network-policy fixtures use the historical Python digest tag directly.
old_python = "1c4deeea85db49ab5f6bcd9e7fc0bf3fd8439e99f7bde45330f40400685eb394"
python_repository = "cgr.dev/chainguard/python"
old_source = f"{python_repository}:latest@sha256:{old_python}"
old_mirror = f"harbor.stinkyboi.com/mirror/{python_repository}:{old_python}@sha256:{old_python}"
assert check({"containers": old_mirror}) == []
assert check({"containers": old_source}) == [{"op": "replace", "path": "/spec/containers/0/image", "value": old_mirror}]
assert mapping[python_repository + ":latest"] != old_mirror
check({"containers": python_repository + ":latest@sha256:" + "f" * 64}, allowed=False)

source = next(item["source"] for item in selected["images"]
              if ":" in item["source"].split("@", 1)[0].rsplit("/", 1)[-1])
short = source.split("@", 1)[0]
target = mapping[module.normalize(source)]
assert check({"containers": short, "initContainers": source, "ephemeralContainers": short}) == [
    {"op": "replace", "path": f"/spec/{key}/0/image", "value": target}
    for key in ("initContainers", "containers", "ephemeralContainers")]
assert check({"containers": short, "ephemeralContainers": short}, subresource="ephemeralcontainers") == [
    {"op": "replace", "path": "/spec/ephemeralContainers/0/image", "value": target}]
assert check({"containers": target}) == []
check({"containers": "harbor.stinkyboi.com/homelab/custom@sha256:" + "a" * 64}, allowed=False)
check({"containers": "unreviewed.example/app:1"}, allowed=False)
check({"containers": "ghcr.io/octelium/octelium:0.35.0"}, allowed=False)
check({"initContainers": short + "@sha256:" + "0" * 64}, allowed=False)
litellm = next(item["source"] for item in selected["images"]
               if item["source"].startswith("ghcr.io/berriai/litellm-database@"))
assert check({"containers": "ghcr.io/berriai/litellm-database:main-v1.80.8-stable@"
                             + litellm.split("@", 1)[1]})[0]["value"] == mapping[module.normalize(litellm)]
check({"containers": "ghcr.io/berriai/litellm-database:main-v1.80.8-stable"}, allowed=False)

def post(path, image):
    """Exercise the actual HTTP request parser without opening a listener."""
    body = json.dumps({"request": {"uid": "http", "object": {
        "spec": {"containers": [{"name": "app", "image": image}]}}}}).encode()
    request = (f"POST {path} HTTP/1.1\r\nHost: localhost\r\n"
               f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode() + body
    client = Mock()
    client.makefile.return_value = io.BytesIO(request)
    response = io.BytesIO()
    client.sendall.side_effect = response.write
    with patch.object(module.Handler, "mapping", mapping), patch.object(module.Handler, "log_message"):
        module.Handler(client, ("127.0.0.1", 1), None)
    headers, payload = response.getvalue().split(b"\r\n\r\n", 1)
    return int(headers.split()[1]), payload


for route in ("/mutate", "/mutate?timeout=5s"):
    code, data = post(route, source)
    assert code == 200
    reply = json.loads(data)["response"]
    assert reply["uid"] == "http" and reply["allowed"] is True
    assert json.loads(base64.b64decode(reply["patch"])) == check({"containers": source})
    code, data = post(route, "invalid.example/unreviewed:unknown")
    assert code == 200 and json.loads(data)["response"]["allowed"] is False
assert post("/mutate/extra?timeout=5s", source)[0] == 404
assert post("/other?path=/mutate", source)[0] == 404

rendered = subprocess.check_output(["kubectl", "kustomize", str(POLICY)], text=True)
resources = json.loads(subprocess.check_output(
    ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered, text=True))
webhook = next(doc for doc in resources if doc.get("kind") == "MutatingWebhookConfiguration")["webhooks"][0]
assert webhook["failurePolicy"] == "Fail" and webhook["timeoutSeconds"] <= 5
assert webhook["namespaceSelector"]["matchExpressions"][0]["values"] == ["image-rewrite-canary"]
assert webhook["rules"][0]["resources"] == ["pods"] and webhook["rules"][0]["operations"] == ["CREATE"]
assert webhook["rules"][1]["resources"] == ["pods/ephemeralcontainers"] and webhook["rules"][1]["operations"] == ["UPDATE"]
account = next(doc for doc in resources if doc.get("kind") == "ServiceAccount"
               and doc["metadata"]["namespace"] == "kube-system"
               and doc["metadata"]["name"] == "image-rewrite")
assert account["automountServiceAccountToken"] is False
deployment = next(doc for doc in resources if doc.get("kind") == "Deployment"
                  and doc["metadata"]["name"] == "image-rewrite")
pod = deployment["spec"]["template"]["spec"]
assert pod["serviceAccountName"] == "image-rewrite"
assert pod["automountServiceAccountToken"] is False
assert deployment["spec"]["replicas"] >= 2
assert pod["topologySpreadConstraints"]
assert not any(doc.get("kind") in ("Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding")
               and any(subject.get("kind") == "ServiceAccount"
                       and subject.get("name") == "image-rewrite"
                       and subject.get("namespace", "kube-system") == "kube-system"
                       for subject in doc.get("subjects", []))
               for doc in resources)
policies = [obj for obj in resources if obj["kind"] in ("NetworkPolicy", "CiliumNetworkPolicy")
            and obj["metadata"]["name"] == "image-rewrite"]
assert len(policies) == 2 and all(obj["metadata"]["namespace"] == "kube-system" for obj in policies)
network = {obj["kind"]: obj["spec"] for obj in policies}
labels = deployment["spec"]["selector"]["matchLabels"]
assert labels == {"app": "image-rewrite"}
assert network["NetworkPolicy"] == {
    "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress", "Egress"],
    "ingress": [], "egress": [],
}
listener = [{"ports": [{"port": "9443", "protocol": "TCP"}]}]
assert network["CiliumNetworkPolicy"] == {
    "endpointSelector": {"matchLabels": {
        **labels, "io.cilium.k8s.policy.serviceaccount": pod["serviceAccountName"]}},
    "ingress": [
        {"fromEntities": ["kube-apiserver", "host"], "toPorts": listener},
        {"fromNodes": [{"matchLabels": {"node-role.kubernetes.io/control-plane": ""}}],
         "toPorts": listener},
    ],
}
print(f"Image rewrite checks passed: {len(selected['images'])} reviewed sources")
