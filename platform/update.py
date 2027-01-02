"""Off-cluster patch operator. Read merged data only, never run fetched code."""

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = "https://github.com/Stuhlmuller/homelab.git"
NODES = {f"zimaboard-{i}": f"10.1.0.{200+i}" for i in range(3)}
NODES["acer"] = "10.1.0.199"
LINES = {"talos": "v1.11", "kubernetes": "v1.34"}
INSTALLER = "ghcr.io/siderolabs/installer"
PROM = "/api/v1/namespaces/monitoring/services/http:prometheus-kube-prometheus-prometheus:9090/proxy/api/v1/"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(*args, timeout=90):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                          timeout=timeout, cwd=ROOT).stdout.strip()


def versions(text):
    result = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        key, value = line.split(": ")
        require(key in LINES and key not in result and
                re.fullmatch(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value), "invalid release declaration")
        result[key] = value
    require(result.keys() == LINES.keys(), "missing platform version")
    return result


def choose(current, desired):
    for key, line in LINES.items():
        for version in (current[key], desired[key]):
            require(version.rsplit(".", 1)[0] == line, "minor change requires supervised migration")
        delta = int(desired[key].split(".")[-1]) - int(current[key].split(".")[-1])
        require(delta >= 0, "refusing downgrade")
    return next((key for key in LINES if desired[key] != current[key]), None)


def inventory(nodes, api):
    require(len(nodes) == len(NODES), "unexpected node count")
    result = {}
    for node in nodes:
        name, status = node["metadata"]["name"], node["status"]
        internal = [a["address"] for a in status["addresses"] if a["type"] == "InternalIP"]
        require(name in NODES and name not in result and internal == [NODES[name]] and
                ("node-role.kubernetes.io/control-plane" in node["metadata"]["labels"]) == (name == "acer"),
                "unexpected node identity")
        require(not node["spec"].get("unschedulable") and any(
            c["type"] == "Ready" and c["status"] == "True" for c in status["conditions"]),
            f"{name} unavailable")
        info = status["nodeInfo"]
        match = re.fullmatch(r"Talos \((v[0-9.]+)\)", info["osImage"])
        require(match and info["kubeletVersion"] == api, "OS or kubelet drift")
        result[name] = (match[1], info["bootID"])
    return result


def observe():
    nodes = json.loads(run("kubectl", "get", "nodes", "-o", "json"))["items"]
    api = json.loads(run("kubectl", "get", "--raw=/version"))["gitVersion"]
    return inventory(nodes, api), api


def talos(node, *args, timeout=900):
    return run("talosctl", "--talosconfig", os.environ["TALOSCONFIG"],
               "--endpoints", NODES["acer"], "--nodes", NODES[node], *args, timeout=timeout)


def healthy():
    talos("acer", "health", "--control-plane-nodes", NODES["acer"],
          "--worker-nodes", ",".join(ip for name, ip in NODES.items() if name != "acer"), "--wait-timeout", "5m")
    require(run("kubectl", "get", "--raw=/readyz") == "ok", "API unavailable")
    alerts = json.loads(run("kubectl", "get", "--raw=" + PROM + "alerts"))
    require(alerts["status"] == "success" and not any(
        a["state"] == "firing" and a["labels"].get("severity") == "critical"
        for a in alerts["data"]["alerts"]), "critical alert or monitoring unavailable")
    resources = json.loads(run("kubectl", "get", "ds,deploy,sts,pvc", "-A", "-o", "json"))["items"]
    require(resources, "workload inventory empty")
    for item in resources:
        status = item["status"]
        if item["kind"] == "PersistentVolumeClaim":
            ok = status["phase"] == "Bound"
        elif item["kind"] == "DaemonSet":
            ok = status.get("numberReady", 0) == status["desiredNumberScheduled"]
        else:
            ok = status.get("readyReplicas", 0) == item["spec"]["replicas"]
        require(ok, "unhealthy workload or storage: " + item["metadata"]["name"])


def guard(sha):
    now = datetime.now(timezone.utc)
    require(now.weekday() == 6 and now.hour == 8, "outside Sunday 08:00-09:00 UTC")
    require(run("git", "ls-remote", MAIN, "refs/heads/main").split()[0] == sha,
            "main advanced during maintenance")


def render(desired, directory):
    """Render offline overlays only. Cilium owns service routing on this cluster."""
    choose(desired, desired)
    directory.mkdir(mode=0o700)
    version = desired["talos"]
    ref = installer(version, offline=True)
    (directory / f"talos-{version.removeprefix('v')}.yaml").write_text(
        f"machine:\n  install:\n    image: {ref}\n")
    version = desired["kubernetes"]
    worker = f"machine:\n  kubelet:\n    image: ghcr.io/siderolabs/kubelet:{version}\n"
    control = worker + "cluster:\n"
    for field, image in (("apiServer", "kube-apiserver"), ("controllerManager", "kube-controller-manager"),
                         ("scheduler", "kube-scheduler")):
        control += f"  {field}:\n    image: registry.k8s.io/{image}:{version}\n"
    for prefix, content in (("worker-", worker), ("", control)):
        (directory / f"{prefix}kubernetes-{version.removeprefix('v')}.yaml").write_text(content)


def installer(version, *, offline=False):
    digest = run("crane", "digest", INSTALLER + ":" + version)
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "invalid installer digest")
    ref = INSTALLER + "@" + digest
    pin = ROOT / f"clusters/homelab/talos/patches/talos-{version.removeprefix('v')}.yaml"
    if not offline or pin.exists():
        require(pin.is_file() and f"    image: {INSTALLER}:{version}@{digest}" in pin.read_text().splitlines(),
                "installer differs from reviewed offline pin")
    run("cosign", "verify", "--certificate-identity-regexp", r"@siderolabs\.com$",
        "--certificate-oidc-issuer", "https://accounts.google.com", ref)
    return ref


def wait_ready(expected, api, reboot=None):
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        try:
            nodes, server = observe()
            if (server == api and {n: v for n, (v, _) in nodes.items()} == expected
                    and (not reboot or nodes[reboot[0]][1] != reboot[1])):
                healthy()
                return
        except (ValueError, subprocess.SubprocessError) as error:
            print("Waiting for recovery:", error, file=sys.stderr, flush=True)
        time.sleep(15)
    raise TimeoutError("cluster has not recovered, manual investigation required")


def execute(key, target, nodes, api, sha, state):
    guard(sha)
    require(run("talosctl", "version", "--client", "--short") ==
            "Client:\nTalos " + nodes["acer"][0], "install matching talosctl")
    healthy()
    if key == "talos":
        ref = installer(target)
        for node in NODES:
            talos(node, "image", "pull", "--namespace", "system", ref)
            rows = talos(node, "image", "list", "--namespace", "system").splitlines()
            require(any(ref in row.split() and ref.split("@")[1] in row.split() for row in rows),
                    "installer not cached by digest")
    run(sys.executable, "-I", ROOT / "scripts/talos-etcd-backup.py", "backup",
        "--destination", state, "--talosconfig", os.environ["TALOSCONFIG"],
        "--talosctl", shutil.which("talosctl"), timeout=600)
    expected = {n: v for n, (v, _) in nodes.items()}
    pending = state / "platform-update.pending"
    with pending.open("x") as marker:
        print(sha, key, target, file=marker)
        marker.flush()
        os.fsync(marker.fileno())
    if key == "talos":
        for node in NODES:
            healthy()
            observed, server = observe()
            require(server == api and {n: v for n, (v, _) in observed.items()} == expected,
                    "unexpected platform drift")
            run("kubectl", "drain", node, "--ignore-daemonsets", "--delete-emptydir-data",
                "--dry-run=server", "--timeout=2m", timeout=150)
            guard(sha)
            print("Upgrading", node, target, flush=True)
            talos(node, "upgrade", "--image", ref, timeout=1800)
            expected[node] = target
            wait_ready(expected, api, (node, observed[node][1]))
    else:
        # Talos 1.11.3 can submit machine configuration even during a dry run.
        guard(sha)
        talos("acer", "upgrade-k8s", "--to", target, "--dry-run")
        healthy()
        require(observe() == (nodes, api), "unexpected platform drift")
        guard(sha)
        talos("acer", "upgrade-k8s", "--to", target, timeout=3600)
        wait_ready(expected, target)
    pending.rename(state / f"{key}-{target}-{sha}.verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check live health without upgrading")
    mode.add_argument("--render", type=Path, metavar="NEW_DIRECTORY")
    mode.add_argument("--apply", type=Path, metavar="PRIVATE_BACKUP_DIRECTORY")
    args = parser.parse_args()
    if args.render:
        render(versions((ROOT / "platform/versions.yaml").read_text()), args.render)
        return
    if args.apply:
        require(os.environ.get("KUBECONFIG") and os.environ.get("TALOSCONFIG"),
                "explicit Kubernetes and Talos clients required")
        state = args.apply.resolve(strict=True)
        require(state.stat().st_mode & 0o777 == 0o700 and state.stat().st_uid == os.getuid(),
                "private directory required")
        lock = (state / "platform-update.lock").open("a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not (state / "platform-update.pending").exists(), "unresolved previous attempt")
        sha = run("git", "ls-remote", MAIN, "refs/heads/main").split()[0]
        require(re.fullmatch(r"[0-9a-f]{40}", sha), "invalid main revision")
        run("git", "fetch", "--no-tags", "--no-write-fetch-head", MAIN, sha)
        desired = versions(run("git", "show", sha + ":platform/versions.yaml"))
    else:
        desired = versions((ROOT / "platform/versions.yaml").read_text())
    nodes, api = observe()
    require(len({v for v, _ in nodes.values()}) == 1, "mixed Talos versions")
    if args.check:
        healthy()
        print("Platform health checks passed")
        return
    current = {"talos": nodes["acer"][0], "kubernetes": api}
    key = choose(current, desired)
    print("Current", current, "desired", desired, "next", key, flush=True)
    if key and args.apply:
        execute(key, desired[key], nodes, api, sha, state)


if __name__ == "__main__":
    main()
