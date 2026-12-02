"""Validate live Cilium coexistence and first-worker registration transitions."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from urllib.request import urlopen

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


def tracks_worker(state):
    if not enabled(state):
        return False
    sources = state["manifest"]["spec"].get("sources") or []
    return any(source.get("path") == "clusters/homelab/platform/cilium"
               and source.get("directory", {}).get("include") == "node-migration.yaml" for source in sources)


def needs_worker(plan):
    return any(resource.get("type") == "kubernetes_manifest"
               and tracks_worker(resource["change"].get("after"))
               and not tracks_worker(resource["change"].get("before"))
               for resource in plan.get("resource_changes", []))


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


def verify_registration(read):
    node = read("get", "node", "zimaboard-2", "--ignore-not-found", "-o", "json")
    if node and "homelab.stuhlmuller.net/cilium-primary" in node["metadata"].get("labels", {}):
        raise ValueError("Remove stale Cilium activation state before staging the worker configuration")


def verify_live_worker(ops):
    get = ops["get"]
    worker = get("node", ops["WORKER"])
    nodes = get("nodes")["items"]
    daemonsets = [get("daemonset", name, "-n", "kube-system")
                  for name in ("cilium", "cilium-envoy", "kube-flannel", "kube-multus-ds")]
    ops["require_overlay"](get("application", ops["APP"], "-n", "argocd"), nodes, daemonsets)
    if (worker["spec"].get("unschedulable") is not True
            or not any(c["type"] == "Ready" and c["status"] == "True" for c in worker["status"]["conditions"])):
        raise ValueError("Expected a cordoned, Ready worker before activating the first CiliumNodeConfig")
    ops["require_dormant_config"](get("ciliumnodeconfigs", "-A")["items"], worker)
    pods = get("pods", "-A", "--field-selector", f"spec.nodeName={ops['WORKER']}")["items"]
    if any(pod["status"]["phase"] not in {"Succeeded", "Failed"}
           and not any(ref.get("controller") and ref.get("kind") == "DaemonSet" for ref in
                       pod["metadata"].get("ownerReferences", [])) for pod in pods):
        raise ValueError("Worker still has non-DaemonSet workloads")
    if not (ops["ready_elsewhere"]("automation", "app.kubernetes.io/name=adguard")
            and ops["ready_elsewhere"]("harbor", "component=core")):
        raise ValueError("Harbor and AdGuard must be Ready on surviving nodes")
    return worker, nodes, daemonsets[0]


def verify_recovery(runs, sha, evacuated):
    if not any(run["head_sha"] == sha and run["head_branch"] == "main"
               and run["event"] == "workflow_dispatch" and run["conclusion"] == "success"
               and run["path"] == ".github/workflows/harbor-mirror.yml" and run["run_attempt"] == 1
               and run["display_title"] in {f"Mirror cilium @ {sha}", f"Mirror all @ {sha}"}
               and timestamp(run["created_at"]) >= evacuated for run in runs):
        raise ValueError("Missing successful post-evacuation Cilium mirror over tailnet DNS")


def activate_worker():
    sha = os.environ.get("GITHUB_SHA", "")
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or not re.fullmatch(r"[0-9a-f]{40}", sha)
            or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != sha):
        raise ValueError("Worker activation requires the first attempt of the exact-main protected stage")
    root = Path(__file__).resolve().parents[2]
    ops = runpy.run_path(str(root / "scripts/cilium-evacuate-worker.py"))
    platform = runpy.run_path(str(root / "scripts/platform-maintenance.py"))
    store = platform["DurableReceipts"](platform["receipt_target"]())
    worker, nodes, agent = verify_live_worker(ops)
    rows = store.call("s3api", "list-objects-v2", ["--prefix", "openclaw-enterprise/platform/"]).get("Contents", [])
    overlay = timestamp(agent["metadata"]["creationTimestamp"])
    verify_route(store, rows, nodes, overlay, sha)
    evacuated, receipt = latest_receipt(store, rows, r"cilium-evacuation-([1-9][0-9]*)", overlay,
                                        datetime.now(timezone.utc))
    if (receipt["stage"] != "cilium-evacuate-worker" or receipt["nodeUid"] != worker["metadata"]["uid"]
            or receipt["bootId"] != worker["status"]["nodeInfo"]["bootID"]
            or receipt["overlayUid"] != agent["metadata"]["uid"] or receipt["sourceSha"] != sha):
        raise ValueError("Evacuation receipt does not identify this revision, worker boot and overlay")
    url = ("https://api.github.com/repos/Stuhlmuller/homelab/actions/workflows/harbor-mirror.yml/runs"
           f"?branch=main&head_sha={sha}&event=workflow_dispatch&status=success&per_page=100")
    with urlopen(url, timeout=20) as response:
        verify_recovery(json.load(response)["workflow_runs"], sha, evacuated)
    final_worker, _, final_agent = verify_live_worker(ops)
    if (final_worker["metadata"]["uid"] != worker["metadata"]["uid"]
            or final_worker["status"]["nodeInfo"]["bootID"] != worker["status"]["nodeInfo"]["bootID"]
            or final_agent["metadata"]["uid"] != agent["metadata"]["uid"]):
        raise ValueError("Worker or overlay changed while checking cutover prerequisites")
    ops["check_main"](sha)
    label_path = "/metadata/labels/" + ops["ACTIVATION_LABEL"].replace("/", "~1")
    patch = [{"op": "test", "path": "/metadata/uid", "value": final_worker["metadata"]["uid"]},
             {"op": "test", "path": "/metadata/resourceVersion", "value": final_worker["metadata"]["resourceVersion"]},
             {"op": "test", "path": "/spec/unschedulable", "value": True},
             {"op": "add", "path": label_path, "value": "true"}]
    ops["kube"]("patch", "node", ops["WORKER"], "--type=json", "-p", json.dumps(patch))


if __name__ == "__main__":
    if sys.argv[1:] == ["--activate-worker"]:
        activate_worker()
        print("Activated the reviewed Cilium configuration on the evacuated worker.")
        sys.exit(0)
    plans = [json.loads(Path(plan).read_text()) for plan in sys.argv[1:]]
    if any(needs_activation(plan) for plan in plans):
        verify_activation()
        print("Cilium route preflight, coexistence memory and AdGuard placement verified.")
    if any(needs_worker(plan) for plan in plans):
        verify_registration(CHECKS["read_json"])
        print("Cilium first-worker configuration will be registered dormant.")
