#!/usr/bin/env python3
"""Read-only host and existing-box checks; neither command enables the pilot."""

import argparse
import ipaddress
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = "agentbox.dev/kata-pilot"
MANAGED = "app.kubernetes.io/managed-by"
INSTANCE = "agentbox.dev/instance"
RUNTIME = "agentbox-kata"
STORAGE = "agentbox-local"
NAMESPACES = ("agentbox-pilot-a", "agentbox-pilot-b")
WHITESPACE = re.compile(r"\s*")
GUEST_CHECK = """set -eu
uname -r
id -u vscode
id -g vscode
stat -Lc '%u:%g:%a' /home/vscode /workspace /run/agentbox
sudo -n -u vscode -H sh -c 'test -w /home/vscode && test -w /workspace && test -w /run/agentbox'
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def configuration(path, box=False):
    config = json.loads(path.read_text())
    require(config.get("format") == 1, "unsupported configuration format")
    required = ("node", "talosNode", "talosEndpoint", "talosVersion", "expectedExtensions")
    require(all(config.get(key) for key in required),
            "pilot is unselected: review the node, Talos version and complete extension inventory first")
    require(re.fullmatch(r"[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?", config["node"]),
            "invalid selected node name")
    for key in ("talosNode", "talosEndpoint"):
        ipaddress.ip_address(config[key])
    require(re.fullmatch(r"v\d+\.\d+\.\d+", config["talosVersion"]),
            "select an exact stable Talos version")
    extensions = config["expectedExtensions"]
    require(isinstance(extensions, list) and all(
        isinstance(item, dict) and set(item) == {"name", "version"}
        and isinstance(item["name"], str) and item["name"]
        and isinstance(item["version"], str) and item["version"] for item in extensions),
        "expectedExtensions must contain the complete reviewed name/version inventory")
    names = [item["name"] for item in extensions]
    require(len(names) == len(set(names)) and names.count("kata-containers") == 1,
            "extension inventory must contain exactly one kata-containers entry without duplicates")
    if box:
        require(isinstance(config.get("runtimeImage"), str)
                and re.fullmatch(r"[^\s@]+@sha256:[a-f0-9]{64}", config["runtimeImage"]),
                "box acceptance requires the reviewed immutable runtime image")
    return config


def command(args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(f"{args[0]} unavailable or timed out; command output withheld") from None
    require(result.returncode == 0, f"{args[0]} check failed; command output withheld")
    require(len(result.stdout) <= 2_000_000, f"{args[0]} response exceeded the inspection limit")
    return result.stdout


def talos_objects(text, node):
    """Talos emits consecutive pretty-printed JSON objects, not JSONL."""
    decoder, objects = json.JSONDecoder(), []
    index = WHITESPACE.match(text).end()
    while index < len(text):
        value, end = decoder.raw_decode(text, index)
        require(isinstance(value, dict) and value.get("node") == node,
                "Talos response did not identify exactly the selected node")
        objects.append(value)
        index = WHITESPACE.match(text, end).end()
    require(objects, "Talos returned no resource")
    return objects


class Inspector:
    def __init__(self, args, config):
        self.config = config
        self.kube = ["kubectl", "--kubeconfig", str(args.kubeconfig),
                     "--context", args.context, "--request-timeout=20s"]
        self.talos = ["talosctl", "--talosconfig", str(args.talosconfig),
                      "--endpoints", config["talosEndpoint"], "--nodes", config["talosNode"]]

    def get(self, resource, name, namespace=None):
        scope = ["--namespace", namespace] if namespace else []
        return json.loads(command([*self.kube, *scope, "get", resource, name, "-o", "json"]))

    def talos_get(self, *args):
        return talos_objects(command([*self.talos, "get", *args, "-o", "json"]),
                             self.config["talosNode"])

    def host(self):
        config = self.config
        node = self.get("node", config["node"])
        metadata, status = node["metadata"], node["status"]
        labels = metadata.get("labels", {})
        require(metadata["name"] == config["node"] and metadata.get("uid"),
                "selected Kubernetes node identity is missing")
        require(not any(key in labels for key in (
            "node-role.kubernetes.io/control-plane", "node-role.kubernetes.io/master")),
            "pilot requires a worker, not a control-plane node")
        require(not node.get("spec", {}).get("unschedulable"), "selected worker is cordoned")
        require(not any(t.get("effect") in ("NoSchedule", "NoExecute")
                        for t in node.get("spec", {}).get("taints", [])),
                "selected worker has a taint not tolerated by the staged RuntimeClass")
        conditions = {item["type"]: item["status"] for item in status.get("conditions", [])}
        require(conditions.get("Ready") == "True"
                and all(conditions.get(key) == "False" for key in (
                    "MemoryPressure", "DiskPressure", "PIDPressure")),
                "selected worker is not Ready without pressure")
        info = status["nodeInfo"]
        require(info.get("architecture") == "amd64" and info.get("operatingSystem") == "linux",
                "this pilot checker qualifies Linux amd64 only")
        require(info.get("bootID"), "selected worker boot identity is missing")
        require(config["talosNode"] in [item["address"] for item in status.get("addresses", [])
                                       if item.get("type") == "InternalIP"],
                "Talos node address does not match the Kubernetes worker")
        client = command([*self.talos, "version", "--client", "--short"])
        require(client.strip() == "Client:\nTalos " + config["talosVersion"],
                "talosctl client must match the reviewed Talos version")
        versions = self.talos_get("versions.runtime.talos.dev", "version")
        require(len(versions) == 1 and versions[0]["spec"].get("version") == config["talosVersion"],
                "installed Talos version differs from the reviewed selection")
        extensions = self.talos_get("extensions")
        observed = [(item["spec"]["metadata"]["name"], item["spec"]["metadata"]["version"])
                    for item in extensions]
        expected = [(item["name"], item["version"]) for item in config["expectedExtensions"]]
        require(sorted(observed) == sorted(expected),
                "installed extensions differ from the complete reviewed inventory")
        cpuinfo = command([*self.talos, "read", "/proc/cpuinfo"])
        flags = [set(line.split(":", 1)[1].split()) for line in cpuinfo.splitlines()
                 if re.match(r"^flags\s*:", line)]
        require(flags and all(tokens & {"vmx", "svm"} for tokens in flags),
                "CPU virtualization flags are not exposed on every listed processor")
        device = command([*self.talos, "ls", "-l", "/dev/kvm"])
        rows = [line.split() for line in device.splitlines() if line.strip()]
        require(len(rows) == 2 and rows[0] == ["NODE", "MODE", "UID", "GID", "SIZE(B)",
                                             "LASTMOD", "LABEL", "NAME"]
                and len(rows[1]) >= 7 and rows[1][0] == config["talosNode"]
                and rows[1][1].startswith("Dc") and rows[1][-1] == "kvm",
                "Talos did not report /dev/kvm as the selected worker's character device")
        kernel = command([*self.talos, "read", "/proc/sys/kernel/osrelease"]).strip()
        require(kernel and not re.search(r"\s", kernel) and kernel == info.get("kernelVersion"),
                "Talos and Kubernetes host kernel observations do not agree")
        return node

    def box(self, args, node):
        namespace, name, instance = args.namespace, args.name, args.instance_id
        runtime = self.get("runtimeclass", RUNTIME)
        require(runtime.get("handler") == "kata"
                and runtime.get("scheduling") == {"nodeSelector": {LABEL: "qualified"}}
                and runtime.get("overhead", {}).get("podFixed") == {"cpu": "250m", "memory": "130Mi"},
                "live RuntimeClass differs from the reviewed handler, placement or overhead")
        require(node["metadata"].get("labels", {}).get(LABEL) == "qualified",
                "selected worker is not labeled for the pilot")
        sts = self.get("statefulset", name, namespace)
        pod = self.get("pod", name + "-0", namespace)
        pvc = self.get("persistentvolumeclaim", name + "-data", namespace)
        for resource in (sts, pod, pvc):
            metadata = resource["metadata"]
            require(metadata.get("namespace") == namespace and metadata.get("uid")
                    and not metadata.get("deletionTimestamp")
                    and metadata.get("labels", {}).get(MANAGED) == "agentbox-provider-k8s"
                    and metadata.get("labels", {}).get(INSTANCE) == instance,
                    "box resource identity does not match the selected provider instance")
        require(sts["spec"].get("replicas") == 1 and sts.get("status", {}).get("readyReplicas") == 1,
                "box StatefulSet does not have one ready replica")
        require(any(owner.get("kind") == "StatefulSet" and owner.get("name") == name
                    and owner.get("uid") == sts["metadata"]["uid"] and owner.get("controller") is True
                    for owner in pod["metadata"].get("ownerReferences", [])),
                "box Pod does not belong to the selected StatefulSet")
        spec = pod["spec"]
        require(spec.get("runtimeClassName") == RUNTIME and spec.get("nodeName") == self.config["node"]
                and spec.get("automountServiceAccountToken") is False
                and spec.get("serviceAccountName") == "agentbox-runtime",
                "box runtime, actual placement or service-account token policy differs")
        require(pod.get("status", {}).get("phase") == "Running"
                and any(c.get("type") == "Ready" and c.get("status") == "True"
                        for c in pod.get("status", {}).get("conditions", [])),
                "box Pod is not Running and Ready")
        containers = spec.get("containers", [])
        initializers = spec.get("initContainers", [])
        require(len(containers) == 1 and containers[0].get("name") == "agent"
                and len(initializers) == 1 and initializers[0].get("name") == "initialize-data"
                and all(c.get("image") == self.config["runtimeImage"]
                        for c in containers + initializers),
                "box containers do not use the reviewed immutable runtime image")
        require(spec.get("volumes") == [{"name": "box-data", "persistentVolumeClaim": {
            "claimName": name + "-data"}}], "box does not use its expected persistent data volume")
        mounts = {(item["mountPath"], item.get("subPath")) for item in containers[0].get("volumeMounts", [])
                  if item.get("name") == "box-data" and not item.get("readOnly", False)}
        require(mounts == {("/var/lib/agentbox-data", None), ("/home/vscode", "home"),
                           ("/workspace", "workspace"), ("/run/agentbox", "run")},
                "box data mounts do not match the provider's writable PVC subPaths")
        require(pvc["spec"].get("storageClassName") == STORAGE
                and pvc.get("status", {}).get("phase") == "Bound" and pvc["spec"].get("volumeName"),
                "box claim is not Bound to the pilot storage class")
        pv = self.get("persistentvolume", pvc["spec"]["volumeName"])
        claim = pv["spec"].get("claimRef", {})
        hostname = node["metadata"].get("labels", {}).get("kubernetes.io/hostname")
        require(claim.get("uid") == pvc["metadata"]["uid"] and claim.get("namespace") == namespace
                and claim.get("name") == name + "-data" and pv["spec"].get("storageClassName") == STORAGE,
                "persistent volume is not bound to this exact box claim")
        require(hostname and pv["spec"].get("nodeAffinity", {}).get("required") == {
            "nodeSelectorTerms": [{"matchExpressions": [{"key": "kubernetes.io/hostname",
                "operator": "In", "values": [hostname]}]}]},
                "persistent volume is not restricted to the selected worker")
        guest = command([*self.kube, "--namespace", namespace, "exec", name + "-0",
                         "--container", "agent", "--", "sh", "-c", GUEST_CHECK])
        guest_storage(guest, node["status"]["nodeInfo"]["kernelVersion"])
        current = self.get("pod", name + "-0", namespace)
        current_node = self.get("node", self.config["node"])
        require(pod_identity(pod) == pod_identity(current)
                and node["metadata"]["uid"] == current_node["metadata"]["uid"]
                and node["status"]["nodeInfo"]["bootID"] == current_node["status"]["nodeInfo"]["bootID"],
                "Pod or worker changed during inspection; repeat the check")


def pod_identity(pod):
    statuses = pod.get("status", {}).get("containerStatuses", [])
    require(len(statuses) == 1 and statuses[0].get("name") == "agent"
            and statuses[0].get("containerID") and statuses[0].get("ready") is True,
            "box has no single ready container identity")
    return (pod["metadata"]["uid"], pod["spec"].get("nodeName"),
            statuses[0]["containerID"], statuses[0].get("restartCount"))


def guest_storage(output, host_kernel):
    lines = output.strip().splitlines()
    require(len(lines) == 6 and lines[0] and not re.search(r"\s", lines[0]),
            "guest kernel and directory ownership observations are incomplete")
    require(lines[0] != host_kernel,
            "guest isolation not demonstrated: guest and host kernel releases match")
    require(lines[1].isdigit() and lines[2].isdigit() and int(lines[1]) > 0 and int(lines[2]) > 0,
            "vscode must have a non-root UID and GID")
    for value in lines[3:]:
        fields = value.split(":")
        require(len(fields) == 3 and fields[:2] == lines[1:3]
                and re.fullmatch(r"[0-7]{3,4}", fields[2]) and int(fields[2], 8) & 0o700 == 0o700,
                "PVC subPath ownership or owner permissions do not match vscode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("host", "box"))
    parser.add_argument("--config", type=Path, default=ROOT / "scripts/config/agentbox-kata.json")
    parser.add_argument("--context", required=True)
    parser.add_argument("--kubeconfig", type=Path, required=True)
    parser.add_argument("--talosconfig", type=Path, required=True)
    parser.add_argument("--namespace", choices=NAMESPACES)
    parser.add_argument("--name")
    parser.add_argument("--instance-id")
    args = parser.parse_args()
    try:
        if args.action == "box":
            require(args.namespace and args.name and args.instance_id,
                    "box inspection requires namespace, name and instance-id")
            require(re.fullmatch(r"[a-z0-9](?:[-a-z0-9]{0,56}[a-z0-9])?", args.name)
                    and re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", args.instance_id),
                    "box name or instance-id is invalid")
        inspector = Inspector(args, configuration(args.config, args.action == "box"))
        node = inspector.host()
        if args.action == "box":
            inspector.box(args, node)
            print("Box kernel, placement and current PVC ownership checks passed. "
                  "Restart persistence, network isolation and native account acceptance remain separate gates.")
        else:
            print("Host prerequisites observed. KVM operation, guest execution, available capacity, "
                  "storage and network isolation still need acceptance; no node was labeled.")
    except (ValueError, OSError, KeyError, TypeError) as error:
        if isinstance(error, json.JSONDecodeError):
            raise SystemExit("AgentBox Kata check failed: malformed configuration or command JSON") from None
        raise SystemExit(f"AgentBox Kata check failed: {error}") from None


if __name__ == "__main__":
    main()
