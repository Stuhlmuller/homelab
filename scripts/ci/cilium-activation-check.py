"""Verify route evidence, memory and DNS placement before activating Cilium coexistence."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

CHECKS = runpy.run_path(str(Path(__file__).with_name("descheduler-release-check.py")))
MIB = 1024 * 1024


def enabled(state):
    app = (state or {}).get("manifest") or {}
    return (app.get("kind") == "Application"
            and app.get("metadata", {}).get("name") == "platform-cilium"
            and app.get("metadata", {}).get("namespace") == "argocd"
            and ((app.get("spec", {}).get("syncPolicy") or {}).get("automated") or {}).get("enabled") is True)


def needs_activation(plan):
    return any(resource.get("type") == "kubernetes_manifest"
               and enabled(resource["change"].get("after"))
               and not enabled(resource["change"].get("before"))
               for resource in plan.get("resource_changes", []))


def verify(read, clock):
    pods = read("-n", "automation", "get", "pods", "-l", "app.kubernetes.io/name=adguard", "-o", "json")
    active = [pod for pod in pods["items"] if pod["status"]["phase"] not in {"Succeeded", "Failed"}]
    if len(active) != 1:
        raise ValueError("Expected one AdGuard writer")
    pod = active[0]
    if (pod["metadata"].get("deletionTimestamp") or pod["spec"]["nodeName"] not in CHECKS["NODES"] - {"zimaboard-2"}
            or not any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"]["conditions"])):
        raise ValueError("AdGuard must be Ready off zimaboard-2")
    for name in sorted(CHECKS["NODES"]):
        node = read("get", "--raw", f"/api/v1/nodes/{name}/proxy/stats/summary")["node"]
        memory = node["memory"]
        CHECKS["fresh"](memory["time"], clock(), 120)
        if node["nodeName"] != name or type(memory.get("availableBytes")) is not int:
            raise ValueError(f"{name}: invalid kubelet memory summary")
        # Combined per-node working sets observed for the agent and Envoy in the pinned chart trial.
        if memory["availableBytes"] < (170 + 12) * MIB:
            raise ValueError(f"{name}: insufficient memory for Cilium coexistence")


def timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Expected timestamp with timezone")
    return stamp


def latest_receipt(store, rows, filename, after, before):
    prefix = "openclaw-enterprise/platform/"
    pattern = re.compile(prefix + r"([0-9a-f]{40})/([1-9][0-9]*)/" + filename + r"\.json")
    candidates = [(timestamp(row["LastModified"]), m, row["Key"]) for row in rows
                  if (m := pattern.fullmatch(row["Key"])) and after <= timestamp(row["LastModified"]) <= before]
    if not candidates:
        raise ValueError(f"Missing protected receipt for {filename}")
    modified, match, key = max(candidates, key=lambda row: (row[0], row[2]))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "receipt.json"
        store.load_one(key, path)
        receipt = json.loads(path.read_text())
    if (receipt["sourceSha"] != match[1] or receipt["runId"] != match[2] or receipt["verified"] is not True
            or receipt["runAttempt"] != match[3]):
        raise ValueError("Invalid protected Cilium receipt identity")
    return modified, receipt


def verify_route(store, rows, nodes, before, sha):
    if {node["metadata"]["name"] for node in nodes} != CHECKS["NODES"]:
        raise ValueError("Expected the reviewed four-node route inventory")
    after = max(timestamp(node["metadata"]["creationTimestamp"]) for node in nodes)
    _, route = latest_receipt(store, rows, r"cilium-route-preflight-([1-9][0-9]*)", after, before)
    if route["stage"] != "cilium-route-preflight" or route["phase"] != "route-check" or route["exitCode"] != 0:
        raise ValueError("Protected route preflight did not finish its route check")
    subprocess.run(["git", "merge-base", "--is-ancestor", route["sourceSha"], sha], check=True)
    subprocess.run(["git", "diff", "--quiet", route["sourceSha"], sha, "--",
                    "scripts/config/platform-maintenance.json", "scripts/cilium-route-preflight.py",
                    "clusters/homelab/platform/cilium/values-migration.yaml", ".talos"], check=True)


def verify_activation():
    platform = runpy.run_path(str(Path(__file__).resolve().parents[1] / "platform-maintenance.py"))
    store = platform["DurableReceipts"](platform["receipt_target"]())
    rows = store.call("s3api", "list-objects-v2", ["--prefix", "openclaw-enterprise/platform/"]).get("Contents", [])
    read = CHECKS["read_json"]
    nodes = read("get", "nodes", "-o", "json")["items"]
    verify_route(store, rows, nodes, datetime.now(timezone.utc), "HEAD")
    verify(read, lambda: datetime.now(timezone.utc))


if __name__ == "__main__":
    if any(needs_activation(json.loads(Path(plan).read_text())) for plan in sys.argv[1:]):
        verify_activation()
        print("Cilium route preflight, coexistence memory and AdGuard placement verified.")
