"""Validate available memory and DNS placement before activating Cilium coexistence."""
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy
import sys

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


if __name__ == "__main__":
    if any(needs_activation(json.loads(Path(plan).read_text())) for plan in sys.argv[1:]):
        verify(CHECKS["read_json"], lambda: datetime.now(timezone.utc))
        print("Cilium coexistence memory and AdGuard placement verified.")
