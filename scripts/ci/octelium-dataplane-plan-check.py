#!/usr/bin/env python3
"""Check destination memory before applying new Octelium dataplane labels."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from urllib.parse import urlencode

CHECKS = runpy.run_path(str(Path(__file__).with_name("descheduler-release-check.py")))
LABEL = "octelium.com/node-mode-dataplane"


def additions(plan):
    return sorted(
        change["index"] for change in plan["resource_changes"]
        if change["type"] == "kubernetes_labels"
        and LABEL in ((change["change"]["after"] or {}).get("labels") or {})
        and LABEL not in ((change["change"]["before"] or {}).get("labels") or {})
    )


def gateway_template(daemonset):
    if daemonset is not None:
        return daemonset["spec"]["template"]
    bootstrap = Path(__file__).resolve().parents[1] / "octelium-cluster-bootstrap.sh"
    CHECKS["require"]('version="0.35.0"' in bootstrap.read_text().splitlines(),
                      "bootstrap_gateway_budget_requires_review")
    # Genesis v0.35.0 creates this gateway after the labels are applied.
    # octelium/octelium@5e4eb3e36911ba4f66f5f43df2cc4b264211c4ce
    # cluster/genesis/genesis/components/{common,gwagent}.go
    return {"spec": {"nodeSelector": {LABEL: ""}, "containers": [{
        "name": "octelium-gwagent", "resources": {"requests": {"memory": "5Mi"},
                                                "limits": {"memory": "1200Mi"}},
    }]}}


def verify(node, pods, summary, template, now):
    name = node["metadata"]["name"]
    conditions = {condition["type"]: condition for condition in node["status"]["conditions"]}
    CHECKS["require"](
        not node.get("spec", {}).get("unschedulable")
        and conditions["Ready"]["status"] == "True"
        and conditions["MemoryPressure"]["status"] == "False"
        and conditions["DiskPressure"]["status"] == "False",
        f"{name}: node_unhealthy",
    )
    CHECKS["fresh"](conditions["Ready"]["lastHeartbeatTime"], now, 360)
    spec = template["spec"]
    quantities = CHECKS["CAPACITY"]
    request = quantities["pod_memory_request"](template)
    # Reserve the long-lived gateway budget as well as any explicitly bounded init phase.
    limits = [quantities["memory_bytes"](container.get("resources", {}).get("limits", {}).get("memory", "0"))
              for container in spec["containers"]]
    CHECKS["require"](all(limits), f"{name}: gateway_memory_limit_missing")
    init_limits = [quantities["memory_bytes"](container.get("resources", {}).get("limits", {}).get("memory", "0"))
                   for container in spec.get("initContainers", [])]
    limit = max(sum(limits), *init_limits) if init_limits else sum(limits)
    requested = sum(quantities["pod_memory_request"](pod) for pod in pods
                    if pod["status"]["phase"] not in {"Succeeded", "Failed"})
    capacity = quantities["memory_bytes"](node["status"]["allocatable"]["memory"])
    memory = summary["node"]["memory"]
    CHECKS["fresh"](memory["time"], now, 120)
    CHECKS["require"](summary["node"]["nodeName"] == name, f"{name}: wrong_summary_node")
    CHECKS["require"](requested + request <= capacity, f"{name}: insufficient_request_headroom")
    CHECKS["require"](type(memory["availableBytes"]) is int and limit <= memory["availableBytes"], f"{name}: insufficient_gateway_memory")


def main(path):
    nodes = additions(json.loads(Path(path).read_text()))
    if not nodes:
        return
    CHECKS["require"](set(nodes) <= CHECKS["NODES"] - {"acer"}, "unexpected_dataplane_node")
    read = CHECKS["read_json"]
    daemonset = read("-n", "octelium", "get", "daemonset", "octelium-gwagent",
                     "--ignore-not-found", "-o", "json")
    template = gateway_template(daemonset)
    CHECKS["require"](template["spec"].get("nodeSelector", {}).get(LABEL) == "", "unexpected_gateway_selector")
    for name in nodes:
        node = read("get", "node", name, "-o", "json")
        query = urlencode({"limit": 0, "fieldSelector": f"spec.nodeName={name}"})
        pods = read("get", "--raw", f"/api/v1/pods?{query}")
        summary = read("get", "--raw", f"/api/v1/nodes/{name}/proxy/stats/summary")
        verify(node, CHECKS["items"](pods, "Pod"), summary, template, datetime.now(timezone.utc))
    print("Octelium: new dataplane workers have capacity for their gateway agents.")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as err:
        category = str(err) if type(err) is ValueError and re.fullmatch(r"zimaboard-[012]: [a-z_]+", str(err)) else type(err).__name__
        print(f"::error::Octelium dataplane capacity check failed ({category}).", file=sys.stderr)
        sys.exit(1)
