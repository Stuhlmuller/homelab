"""Validate the reviewed image rewrite catalog and admission decisions."""
import argparse
import base64
import importlib.util
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "clusters/homelab/platform/image-policy"
spec = importlib.util.spec_from_file_location("image_rewrite", POLICY / "image-rewrite.py")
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
mirror_digest = module.repository_digest(target)
assert check({"containers": mirror_digest}) == []
check({"containers": mirror_digest.split("@", 1)[0] + "@sha256:" + "0" * 64}, allowed=False)
check({"containers": module.HARBOR + "unreviewed/repository@" + mirror_digest.split("@", 1)[1]}, allowed=False)
check({"containers": "harbor.stinkyboi.com/homelab/custom@sha256:" + "a" * 64}, allowed=False)
check({"containers": "unreviewed.example/app:1"}, allowed=False)
check({"containers": "ghcr.io/octelium/octelium:0.35.0"}, allowed=False)
check({"initContainers": short + "@sha256:" + "0" * 64}, allowed=False)
litellm = next(item["source"] for item in selected["images"]
               if item["source"].startswith("ghcr.io/berriai/litellm-database@"))
assert check({"containers": "ghcr.io/berriai/litellm-database:main-v1.80.8-stable@"
                             + litellm.split("@", 1)[1]})[0]["value"] == mapping[module.normalize(litellm)]
check({"containers": "ghcr.io/berriai/litellm-database:main-v1.80.8-stable"}, allowed=False)
def rendered_policy(directory):
    rendered = subprocess.check_output(["kubectl", "kustomize", str(directory)], text=True)
    return json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered, text=True))


resources = rendered_policy(POLICY)
webhook_config, = [doc for doc in resources if doc.get("kind") == "MutatingWebhookConfiguration"
                   and doc["metadata"]["name"] == "generated-harbor-images"]
webhook, = webhook_config["webhooks"]
assert webhook["failurePolicy"] == "Fail" and webhook["timeoutSeconds"] <= 5
namespaces = ["image-rewrite-canary", "monitoring", "ai"]
assert webhook["namespaceSelector"] == {"matchExpressions": [
    {"key": "kubernetes.io/metadata.name", "operator": "In", "values": namespaces}
]}
assert webhook["rules"][0]["resources"] == ["pods"] and webhook["rules"][0]["operations"] == ["CREATE"]
assert webhook["rules"][1]["resources"] == ["pods/ephemeralcontainers"] and webhook["rules"][1]["operations"] == ["UPDATE"]
deployment = next(doc for doc in resources if doc.get("kind") == "Deployment"
                  and doc["metadata"]["name"] == "image-rewrite")
assert deployment["spec"]["replicas"] >= 2
assert deployment["spec"]["template"]["spec"]["topologySpreadConstraints"]
print(f"Image rewrite checks passed: {len(selected['images'])} reviewed sources")

def public_mirror_runs():
    # Pull requests only need the public run metadata, including on forks.
    url = ("https://api.github.com/repos/Stuhlmuller/homelab/actions/workflows/harbor-mirror.yml/runs"
           "?branch=main&event=workflow_dispatch&status=success&per_page=100")
    page = 1
    while True:
        with urllib.request.urlopen(f"{url}&page={page}", timeout=30) as response:
            yield json.load(response)
            if 'rel="next"' not in response.headers.get("Link", ""):
                return
        page += 1


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--publication-base", help="Validate newly selected namespaces against a full mirror publication")
args = parser.parse_args()
if args.publication_base:
    if not re.fullmatch(r"[0-9a-f]{40}", args.publication_base):
        parser.error("expected the full merge base commit")
    path = POLICY.relative_to(ROOT)
    old_namespaces = set()
    if subprocess.check_output(["git", "ls-tree", "--name-only", args.publication_base, "--", path], cwd=ROOT):
        with tempfile.TemporaryDirectory(prefix="harbor-admission-base-") as directory:
            # Render the reviewed base, including Kustomize resources and patches.
            subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", "--", ROOT, directory], check=True)
            subprocess.run(["git", "restore", f"--source={args.publication_base}", "--worktree", "--", path],
                           cwd=directory, check=True)
            old = [doc for doc in rendered_policy(Path(directory) / path)
                   if doc.get("kind") == "MutatingWebhookConfiguration"
                   and doc["metadata"]["name"] == "generated-harbor-images"]
        if old:
            old_config, = old
            old_webhook, = old_config["webhooks"]
            old_selector = old_webhook["namespaceSelector"]
            expressions = old_selector.get("matchExpressions", [])
            if set(old_selector) == {"matchExpressions"} and len(expressions) == 1:
                expression = expressions[0]
                if expression["key"] == "kubernetes.io/metadata.name" and expression["operator"] == "In":
                    old_namespaces = set(expression["values"])
    added = set(namespaces) - old_namespaces
    if added:
        print("Checking full Harbor publication for added namespaces:", ", ".join(sorted(added)), flush=True)
        tested = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip()
        runpy.run_path(str(ROOT / "scripts/talos-harbor-mirrors.py"))["verify_publication"](tested, public_mirror_runs())
