#!/usr/bin/env python3
"""Guard worker evacuation, reboot and return to scheduling during CNI maintenance."""

import argparse
import json
import os
import re
import subprocess
import runpy
import time
from pathlib import Path


REPOSITORY = "Stuhlmuller/homelab"
WORKER = "zimaboard-2"
NODES = {"acer", "zimaboard-0", "zimaboard-1", WORKER}
APP = "platform-cilium"
ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "cilium-worker-probe"
JOB = "cilium-first-worker-probe"
PROBE = ROOT / "clusters/homelab/platform/cilium/worker-probe"
ACTIVATION_LABEL = "homelab.stuhlmuller.net/cilium-primary"
CONFIG = "homelab-primary-cni-cutover"


def run(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()


def kube(*args, timeout=30):
    return run("kubectl", f"--request-timeout={timeout}s", *args, timeout=timeout + 10)


def get(*args):
    return json.loads(kube("get", *args, "-o", "json"))


def check_main(sha):
    if run("gh", "api", f"repos/{REPOSITORY}/git/ref/heads/main", "--jq", ".object.sha") != sha:
        raise ValueError("main moved before worker evacuation")


def require_overlay(app, nodes, daemonsets):
    status = app["status"]
    if status["sync"]["status"] != "Synced" or status["health"]["status"] != "Healthy":
        raise ValueError("Cilium coexistence Application must be Synced and Healthy")
    sync = app["spec"]["syncPolicy"]["automated"]
    if sync["enabled"] is not True:
        raise ValueError("Cilium coexistence overlay is not enabled")
    revisions = status["sync"].get("revisions", [])
    resources = [r for r in status.get("resources", []) if r["kind"] == "CiliumNodeConfig"]
    if resources and (len(resources) != 1 or resources[0].get("name") != CONFIG
                      or resources[0].get("namespace") != "kube-system"):
        raise ValueError("Unexpected node cutover configuration tracked")
    expected_sources = 3 if resources else 2
    if (len(revisions) != expected_sources or revisions[0] != "1.20.5"
            or not re.fullmatch(r"[0-9a-f]{40}", revisions[1]) or revisions[-1] != revisions[1]):
        raise ValueError("Cilium Application has not observed the reviewed chart and Git sources")
    if {node["metadata"]["name"] for node in nodes} != NODES:
        raise ValueError("Unexpected Kubernetes node inventory")
    if any(node["metadata"]["name"] != WORKER and node["spec"].get("unschedulable")
           for node in nodes):
        raise ValueError("A different node is already cordoned")
    for daemonset in daemonsets:
        metadata, status = daemonset["metadata"], daemonset["status"]
        if status.get("observedGeneration") != metadata["generation"] or any(
            status.get(field) != len(NODES)
            for field in ("desiredNumberScheduled", "numberReady", "updatedNumberScheduled", "numberAvailable")
        ):
            raise ValueError(f"{metadata['name']} is not current and ready on every node")


def require_dormant_config(configs, worker):
    if ACTIVATION_LABEL in worker["metadata"].get("labels", {}):
        raise ValueError("Worker Cilium activation label is already present")
    if len(configs) != 1:
        raise ValueError("Expected only the dormant first-worker Cilium configuration")
    config = configs[0]
    expected = {"kubernetes.io/hostname": WORKER, ACTIVATION_LABEL: "true"}
    if (config["metadata"]["name"] != CONFIG or config["metadata"]["namespace"] != "kube-system"
            or config["spec"].get("nodeSelector") != {"matchLabels": expected}
            or config["spec"].get("defaults") != {
                "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
                "custom-cni-conf": "false", "cni-chaining-mode": "none", "cni-exclusive": "false"
            }):
        raise ValueError("Unexpected first-worker Cilium configuration")


def ready_elsewhere(namespace, labels):
    pods = get("pods", "-n", namespace, "-l", labels)["items"]
    return any(pod["spec"].get("nodeName") in NODES - {WORKER}
               and not pod["metadata"].get("deletionTimestamp")
               and any(condition["type"] == "Ready" and condition["status"] == "True"
                       for condition in pod.get("status", {}).get("conditions", []))
               for pod in pods)


def require_ready_for_reboot(node, config, pods, address, previous_boot):
    if node["metadata"]["name"] != WORKER or node["spec"].get("unschedulable") is not True:
        raise ValueError("The first worker must remain cordoned")
    if not any(entry["type"] == "InternalIP" and entry["address"] == address
               for entry in node["status"]["addresses"]):
        raise ValueError("The Kubernetes and reviewed Talos worker addresses differ")
    if node["status"]["nodeInfo"]["bootID"] != previous_boot:
        raise ValueError("Worker boot ID changed since the reviewed preflight")
    if node["metadata"].get("labels", {}).get(ACTIVATION_LABEL) != "true":
        raise ValueError("Protected Cilium worker activation has not completed")
    if config["spec"] != {
        "nodeSelector": {"matchLabels": {"kubernetes.io/hostname": WORKER, ACTIVATION_LABEL: "true"}},
        "defaults": {
            "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
            "custom-cni-conf": "false",
            "cni-chaining-mode": "none",
            "cni-exclusive": "false",
        },
    }:
        raise ValueError("Cilium cutover configuration does not select exactly the first worker")
    for pod in pods:
        if pod.get("status", {}).get("phase") in {"Succeeded", "Failed"}:
            continue
        owners = pod["metadata"].get("ownerReferences", [])
        if not any(owner.get("controller") and owner["kind"] == "DaemonSet" for owner in owners):
            raise ValueError("The worker still has active non-DaemonSet Pods")


def await_new_boot(uid, previous_boot):
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        node = get("node", WORKER)
        if node["metadata"]["uid"] != uid or node["spec"].get("unschedulable") is not True:
            raise ValueError("The worker identity or scheduling state changed during reboot")
        status = node["status"]
        if (status["nodeInfo"]["bootID"] != previous_boot
                and any(c["type"] == "Ready" and c["status"] == "True" for c in status["conditions"])):
            return
        time.sleep(10)
    raise RuntimeError("The worker did not report a new Ready boot before the deadline")


def reboot_worker(sha, platform, previous_boot, talosconfig):
    # A reviewed recovery Job must exist before taking the worker offline.
    for resource in ("namespace.yaml", "secondary.yaml", "probe.yaml"):
        if not (PROBE / resource).is_file():
            raise ValueError("Cilium recovery probe manifests are missing")
    address = platform["expectedStart"]["nodes"][WORKER]["address"]
    node = get("node", WORKER)
    require_ready_for_reboot(
        node,
        get("ciliumnodeconfig", "homelab-primary-cni-cutover", "-n", "kube-system"),
        get("pods", "-A", "--field-selector", f"spec.nodeName={WORKER}")["items"],
        address,
        previous_boot,
    )
    if not (ready_elsewhere("automation", "app.kubernetes.io/name=adguard")
            and ready_elsewhere("harbor", "component=core")):
        raise SystemExit("AdGuard and Harbor must be Ready on surviving nodes")
    check_main(sha)
    subprocess.run(
        ("talosctl", "--talosconfig", str(talosconfig),
         "--endpoints", platform["protectedTalosEndpoint"], "--nodes", address, "reboot"),
        check=True, timeout=120,
    )
    await_new_boot(node["metadata"]["uid"], previous_boot)
    check_main(sha)
    print("First worker reports a new Ready boot and remains cordoned for Cilium probes.")


def check_worker(node, previous_boot):
    status = node["status"]
    if (node["metadata"]["name"] != WORKER or not node["spec"].get("unschedulable")
            or not status["nodeInfo"].get("bootID")
            or status["nodeInfo"]["bootID"] == previous_boot
            or not any(item["type"] == "Ready" and item["status"] == "True"
                       for item in status["conditions"])):
        raise ValueError("Expected a Ready, rebooted and still-cordoned first worker")


def wait_for_probe():
    selector = f"batch.kubernetes.io/job-name={JOB}"
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        pods = get("pods", "-n", NAMESPACE, "-l", selector)["items"]
        if pods:
            if len(pods) != 1:
                raise ValueError("Expected one first-worker probe")
            name = pods[0]["metadata"]["name"]
            kube("-n", NAMESPACE, "wait", "--for=condition=Ready",
                 f"pod/{name}", "--timeout=180s", timeout=185)
            pod = get("pod", name, "-n", NAMESPACE)
            if pod["metadata"]["uid"] != pods[0]["metadata"]["uid"] or pod["spec"].get("nodeName") != WORKER:
                raise ValueError("The Ready probe identity or assignment changed")
            return pod
        time.sleep(2)
    raise RuntimeError("The worker probe Pod was not created in time")


def delete_namespace(uid):
    options = {"apiVersion": "v1", "kind": "DeleteOptions", "preconditions": {"uid": uid}}
    subprocess.run(("kubectl", "--request-timeout=30s", "delete", "--raw",
                    f"/api/v1/namespaces/{NAMESPACE}", "-f", "-"),
                   input=json.dumps(options), text=True, check=True,
                   stdout=subprocess.DEVNULL, timeout=40)


def qualify_worker(sha, previous_boot, pool):
    verify = runpy.run_path(str(ROOT / "scripts/cilium-cutover-check.py"))["verify"]
    check_main(sha)
    initial_node = get("node", WORKER)
    check_worker(initial_node, previous_boot)
    namespace = json.loads(kube("create", "-f", str(PROBE / "namespace.yaml"), "-o", "json"))
    namespace_uid = namespace["metadata"]["uid"]
    try:
        kube("create", "-f", str(PROBE / "secondary.yaml"), "-f", str(PROBE / "probe.yaml"))
        pod = wait_for_probe()
        attachments = json.loads(pod["metadata"]["annotations"]["k8s.v1.cni.cncf.io/network-status"])
        if not any(entry["name"] == f"{NAMESPACE}/secondary" and entry.get("interface") == "net1"
                   and entry.get("ips") and not entry.get("default") for entry in attachments):
            raise ValueError("The probe lacks the expected Multus secondary network status")
        endpoint = get("ciliumendpoint", pod["metadata"]["name"], "-n", NAMESPACE)
        _, failures = verify([pod], [endpoint], pool)
        if failures:
            raise ValueError("; ".join(failures))
    finally:
        delete_namespace(namespace_uid)
    kube("wait", "--for=delete", f"namespace/{NAMESPACE}", "--timeout=90s", timeout=95)

    node = get("node", WORKER)
    check_worker(node, previous_boot)
    if (node["metadata"]["uid"] != initial_node["metadata"]["uid"]
            or node["status"]["nodeInfo"]["bootID"] != initial_node["status"]["nodeInfo"]["bootID"]):
        raise ValueError("Worker identity or boot changed while the probe ran")
    check_main(sha)
    patch = [
        {"op": "test", "path": "/metadata/uid", "value": node["metadata"]["uid"]},
        {"op": "test", "path": "/metadata/resourceVersion", "value": node["metadata"]["resourceVersion"]},
        {"op": "test", "path": "/spec/unschedulable", "value": True},
        {"op": "replace", "path": "/spec/unschedulable", "value": False},
    ]
    kube("patch", "node", WORKER, "--type=json", "-p", json.dumps(patch))
    print("Cilium primary attachment, Multus secondary attachment, DNS and Service checks passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    sha = parser.parse_args().expected_sha
    if (not re.fullmatch(r"[0-9a-f]{40}", sha)
            or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_SHA") != sha
            or run("git", "rev-parse", "HEAD") != sha):
        raise SystemExit("The exact-main protected workflow is required")

    check_main(sha)
    require_overlay(
        get("application", APP, "-n", "argocd"),
        get("nodes")["items"],
        [get("daemonset", name, "-n", "kube-system")
         for name in ("cilium", "cilium-envoy", "kube-flannel", "kube-multus-ds")],
    )
    config = get("configmap", "cilium-config", "-n", "kube-system")["data"]
    if config.get("enable-policy") != "never" or config.get("custom-cni-conf") != "true":
        raise SystemExit("Cilium must still be in coexistence mode")
    configs = get("ciliumnodeconfigs", "-A")["items"]
    if configs:
        require_dormant_config(configs, get("node", WORKER))
    if not ready_elsewhere("automation", "app.kubernetes.io/name=adguard"):
        raise SystemExit("Verify AdGuard on a surviving node before evacuation")
    options = ("drain", WORKER, "--ignore-daemonsets", "--delete-emptydir-data", "--timeout=300s")
    kube(*options, "--dry-run=server", timeout=60)
    check_main(sha)
    if not ready_elsewhere("harbor", "component=core"):
        raise SystemExit("Verify Harbor core Ready on a surviving node before evacuation")
    kube(*options, timeout=310)
    kube("-n", "harbor", "rollout", "status", "deployment/harbor-core", "--timeout=300s", timeout=310)
    if not ready_elsewhere("harbor", "component=core"):
        raise SystemExit("Harbor core is not Ready on a surviving node")
    check_main(sha)
    print("First worker remains cordoned and drained. Verify registry pulls and tailnet DNS before cutover.")


if __name__ == "__main__":
    main()
