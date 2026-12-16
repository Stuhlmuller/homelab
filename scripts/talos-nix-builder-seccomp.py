#!/usr/bin/env python3
"""Install only a reviewed seccomp profile on its eligible nodes."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
NAME = "nix-builder-containerd-2.1.4.json"
WORKER_NODES = ("10.1.0.200", "10.1.0.201")
NODES = ("10.1.0.199", *WORKER_NODES, "10.1.0.202")
MEDIA_NAME = "media-postgres-unix-only.json"
MEDIA_PROFILE_SHA256 = "de89c55c215c18aee77f294f8f7f47fcbb53595ac7af7d6a1c33d6c46baa6b67"
PROFILES = {"nix-builder": (NAME, WORKER_NODES),
            "media-postgres": (MEDIA_NAME, NODES)}
spec = importlib.util.spec_from_file_location("talos_operator", ROOT / "scripts/talos-harbor-mirrors.py")
operator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operator)


def profiles(before, wanted, rollback):
    result = copy.deepcopy(before)
    configs = [item for item in result if item.get("version") == "v1alpha1"]
    if len(configs) != 1:
        raise RuntimeError("Expected one machine configuration")
    machine = configs[0]["machine"]
    existing = machine.get("seccompProfiles", [])
    name = wanted["name"]
    ours = [item for item in existing if item.get("name") == name]
    if len(ours) > 1 or (ours and ours != [wanted]):
        raise RuntimeError("Refusing conflicting profile content")
    if rollback and not ours:
        return result
    updated = [item for item in existing if item.get("name") != name]
    if not rollback:
        # Preserve order on an idempotent apply.
        if ours:
            return result
        updated.append(copy.deepcopy(wanted))
    if updated:
        machine["seccompProfiles"] = updated
    else:
        machine.pop("seccompProfiles", None)
    return result


def capture(client, directory, *, require_persistent=False):
    stream = operator.run(*client, "get", "machineconfig", "-o", "json").strip()
    resources = {}
    decoder = json.JSONDecoder()
    while stream:
        item, end = decoder.raw_decode(stream)
        metadata = item["metadata"]
        identity = metadata["id"]
        if (identity not in ("v1alpha1", "persistent") or identity in resources
                or metadata.get("namespace") != "config"
                or metadata.get("type") != "MachineConfigs.config.talos.dev"
                or metadata.get("phase") != "running"
                or not isinstance(item.get("spec"), str)):
            raise RuntimeError("Unexpected machine configuration resource")
        resources[identity] = item
        stream = stream[end:].strip()
    active = resources.get("v1alpha1")
    if active is None:
        raise RuntimeError("Active machine configuration is unavailable")
    if "persistent" not in resources:
        if require_persistent:
            raise RuntimeError("Persistent configuration required after mutation")
        # Talos 1.11.3 STATE-only acquisition creates only active config.
        # COSI initializes its version to 1; every subsequent update increments it.
        # Never accept this boot exception for changed/try state or post-apply.
        version = active["metadata"].get("version")
        if type(version) is not int or version != 1:
            raise RuntimeError("Active configuration changed since boot without a persistent counterpart")
    rendered = []
    for identity in ("v1alpha1", "persistent"):
        if identity not in resources:
            continue
        source, normalized = directory / (identity + ".yaml"), directory / (identity + ".normalized.yaml")
        source.write_text(resources[identity]["spec"])
        operator.run("talosctl", "machineconfig", "patch", str(source), "--patch", "[]", "--output", str(normalized))
        rendered.append(operator.documents(normalized))
    if len(rendered) == 2 and rendered[0] != rendered[1]:
        raise RuntimeError("Active and persistent configurations differ")
    return rendered[0]


def ready(node, *, profile="nix-builder"):
    boot = operator.ready(node)
    data = json.loads(operator.run("kubectl", "get", "node", operator.NODES[node], "-o", "json"))
    info = data["status"]["nodeInfo"]
    if info["containerRuntimeVersion"] != "containerd://2.1.4" or info["osImage"] != "Talos (v1.11.3)":
        raise RuntimeError("Profile requires reviewed Talos/containerd versions")
    if profile == "media-postgres" and (
            info.get("kernelVersion") != "6.12.52-talos" or
            info.get("architecture") != "amd64" or info.get("operatingSystem") != "linux"):
        raise RuntimeError("Media profile requires reviewed Linux kernel and architecture")
    if profile == "media-postgres":
        labels = data["metadata"]["labels"]
        control_plane = ("node-role.kubernetes.io/control-plane" in labels or
                         "node-role.kubernetes.io/master" in labels)
        if control_plane != (node == "10.1.0.199"):
            raise RuntimeError("Media profile target does not match its reviewed node role")
    conditions = {item["type"]: item["status"] for item in data["status"]["conditions"]}
    if any(conditions.get(kind) != "False" for kind in
           ("MemoryPressure", "DiskPressure", "PIDPressure", "NetworkUnavailable")):
        raise RuntimeError("Node reports pressure or unavailable networking")
    return boot


def verify_file(client, wanted, name=NAME):
    # Talos materializes the declared profile asynchronously after config apply.
    profile_path = "/var/lib/kubelet/seccomp/profiles/" + name
    deadline = time.monotonic() + 30
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("Profile readback did not converge within its deadline")
        try:
            result = subprocess.run([operator.TALOSCTL, *client[1:], "read",
                                     profile_path],
                                    check=True, capture_output=True, text=True, timeout=min(5, remaining))
            if wanted is not None:
                if json.loads(result.stdout) != wanted:
                    raise RuntimeError("Installed profile differs from reviewed content")
                return
        except (subprocess.SubprocessError, json.JSONDecodeError) as error:
            missing = (isinstance(error, subprocess.CalledProcessError)
                       and re.search(r"rpc error: code = NotFound desc = stat "
                                     + re.escape(profile_path)
                                     + r": no such file or directory", error.stderr or ""))
            if wanted is None and missing:
                return
        if time.monotonic() >= deadline:
            raise RuntimeError("Profile readback did not converge within its deadline")
        time.sleep(min(1, max(0, deadline - time.monotonic())))


def reconcile(args):
    name, nodes = PROFILES[args.profile]
    if args.node not in nodes:
        raise RuntimeError("Profile is not reviewed for this node")
    if not re.search(r"^Talos v1\.11\.3$", operator.run("talosctl", "version", "--client", "--short"), re.MULTILINE):
        raise RuntimeError("Requires talosctl 1.11.3")
    if args.execute:
        operator.verify_main(args.expected_sha)
    if args.rollback:
        pods = json.loads(operator.run("kubectl", "get", "pods", "--all-namespaces", "-o", "json"))
        pod_specs = [pod["spec"] for pod in pods["items"]]
        if args.profile == "media-postgres":
            jobs = json.loads(operator.run("kubectl", "-n", "media", "get", "jobs,cronjobs", "-o", "json"))
            for job in jobs["items"]:
                spec = job["spec"]
                if job["kind"] == "CronJob":
                    spec = spec["jobTemplate"]["spec"]
                pod_specs.append(spec["template"]["spec"])
        for pod_spec in pod_specs:
            contexts = [pod_spec.get("securityContext", {})]
            for kind in ("containers", "initContainers", "ephemeralContainers"):
                contexts += [item.get("securityContext", {}) for item in pod_spec.get(kind, [])]
            if any(context.get("seccompProfile", {}).get("localhostProfile") == "profiles/" + name
                   for context in contexts):
                raise RuntimeError("Revert workload selection before removing the profile")
    wanted = operator.documents(ROOT / f"clusters/homelab/talos/patches/{args.profile}-seccomp.yaml")[0]["machine"]["seccompProfiles"]
    if len(wanted) != 1 or wanted[0]["name"] != name or wanted[0]["value"]["defaultAction"] != "SCMP_ACT_ERRNO":
        raise RuntimeError("Unexpected profile declaration")
    wanted = wanted[0]
    if args.profile == "media-postgres":
        canonical = json.dumps(wanted["value"], sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(canonical).hexdigest() != MEDIA_PROFILE_SHA256:
            raise RuntimeError("Media rehearsal profile differs from the kernel-tested profile")
    client = ["talosctl", "--talosconfig", str(args.talosconfig.resolve()), "--endpoints", "10.1.0.199", "--nodes", args.node]
    boot = ready(args.node, profile=args.profile)
    with tempfile.TemporaryDirectory(prefix="talos-seccomp-") as temporary:
        directory = Path(temporary)
        before = capture(client, directory)
        after = profiles(before, wanted, args.rollback)
        candidate = directory / "candidate.yaml"
        candidate.write_text("\n---\n".join(json.dumps(item) for item in after))
        operator.run("talosctl", "validate", "--config", str(candidate), "--mode", "metal", "--strict")
        if args.execute:
            operator.verify_main(args.expected_sha)
            if capture(client, directory) != before or ready(args.node, profile=args.profile) != boot:
                raise RuntimeError("Node/configuration changed during validation")
            mutated = after != before
            if mutated:
                operator.run(*client, "apply-config", "--mode", "no-reboot", "--file", str(candidate))
            if (capture(client, directory, require_persistent=mutated) != after
                    or ready(args.node, profile=args.profile) != boot):
                raise RuntimeError("Post-apply configuration/boot verification failed")
            verify_file(client, None if args.rollback else wanted["value"], name)
    print(f"{operator.NODES[args.node]}: profile {'reconciled' if args.execute else 'validated only'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="nix-builder")
    parser.add_argument("--node", required=True, choices=NODES)
    parser.add_argument("--talosconfig", required=True, type=Path)
    parser.add_argument("--talosctl", default="talosctl", help="Talos 1.11.3 executable")
    parser.add_argument("--expected-sha")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    operator.TALOSCTL = args.talosctl
    os.umask(0o077)
    reconcile(args)


if __name__ == "__main__":
    if not sys.flags.isolated:
        raise SystemExit("Run with python3 -I")
    try:
        main()
    except (RuntimeError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError, OSError):
        raise SystemExit("Talos seccomp profile operation failed; private command output withheld") from None
