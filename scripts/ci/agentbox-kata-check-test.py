#!/usr/bin/env python3
"""Exercise inspection guards and real CLI response formats; no Kata runtime proof."""

import argparse
import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SUT = runpy.run_path(str(ROOT / "scripts/agentbox-kata-check.py"))
CONFIG = {
    "format": 1, "node": "test-worker", "talosNode": "192.0.2.20",
    "talosEndpoint": "192.0.2.10", "talosVersion": "v1.11.3",
    "expectedExtensions": [{"name": "kata-containers", "version": "3.17.0"},
                           {"name": "intel-ucode", "version": "fixture-version"}],
    "runtimeImage": "registry.example/homelab/agentbox@sha256:" + "a" * 64,
}
ARGS = argparse.Namespace(context="test-context", kubeconfig=Path("/private/kubeconfig"),
                          talosconfig=Path("/private/talosconfig"), namespace="agentbox-pilot-a",
                          name="test-box", instance_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")


def node():
    return {"metadata": {"name": "test-worker", "uid": "node-uid", "labels": {
        "kubernetes.io/hostname": "test-worker", "agentbox.dev/kata-pilot": "qualified"}},
        "spec": {}, "status": {"conditions": [{"type": key, "status": value} for key, value in (
            ("Ready", "True"), ("MemoryPressure", "False"), ("DiskPressure", "False"),
            ("PIDPressure", "False"))], "addresses": [{"type": "InternalIP", "address": "192.0.2.20"}],
            "nodeInfo": {"architecture": "amd64", "operatingSystem": "linux",
                         "bootID": "boot-id", "kernelVersion": "6.12.0-talos"}}}


def resource(name):
    return {"metadata": {"name": name, "namespace": ARGS.namespace, "uid": name + "-uid",
                          "labels": {SUT["MANAGED"]: "agentbox-provider-k8s",
                                     SUT["INSTANCE"]: ARGS.instance_id}}}


def box_resources():
    sts = resource("test-box")
    sts.update(spec={"replicas": 1}, status={"readyReplicas": 1})
    pod = resource("test-box-0")
    pod["metadata"]["ownerReferences"] = [{"kind": "StatefulSet", "name": "test-box",
                                         "uid": sts["metadata"]["uid"], "controller": True}]
    pod["spec"] = {
        "runtimeClassName": "agentbox-kata", "nodeName": "test-worker",
        "automountServiceAccountToken": False, "serviceAccountName": "agentbox-runtime",
        "containers": [{"name": "agent", "image": CONFIG["runtimeImage"], "volumeMounts": [
            {"name": "box-data", "mountPath": "/var/lib/agentbox-data"},
            {"name": "box-data", "mountPath": "/home/vscode", "subPath": "home"},
            {"name": "box-data", "mountPath": "/workspace", "subPath": "workspace"},
            {"name": "box-data", "mountPath": "/run/agentbox", "subPath": "run"}]}],
        "initContainers": [{"name": "initialize-data", "image": CONFIG["runtimeImage"]}],
        "volumes": [{"name": "box-data", "persistentVolumeClaim": {"claimName": "test-box-data"}}]}
    pod["status"] = {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}],
                     "containerStatuses": [{"name": "agent", "ready": True,
                                            "containerID": "containerd://fixture", "restartCount": 0}]}
    pvc = resource("test-box-data")
    pvc.update(spec={"storageClassName": "agentbox-local", "volumeName": "pvc-fixture"},
               status={"phase": "Bound"})
    pv = {"spec": {"storageClassName": "agentbox-local", "claimRef": {
        "uid": pvc["metadata"]["uid"], "name": "test-box-data", "namespace": ARGS.namespace},
        "nodeAffinity": {"required": {"nodeSelectorTerms": [{"matchExpressions": [
            {"key": "kubernetes.io/hostname", "operator": "In", "values": ["test-worker"]}]}]}}}}
    return {"runtimeclass": {"handler": "kata", "scheduling": {"nodeSelector": {
        "agentbox.dev/kata-pilot": "qualified"}}, "overhead": {"podFixed": {
            "memory": "130Mi", "cpu": "250m"}}}, "statefulset": sts, "pod": pod,
        "persistentvolumeclaim": pvc, "persistentvolume": pv, "node": node()}


GUEST = "6.12.0-kata\n1000\n1000\n1000:1000:755\n1000:1000:755\n1000:1000:755\n"


class KataChecks(unittest.TestCase):
    def test_unselected_source_fails_before_any_remote_command(self):
        with patch.dict(SUT["configuration"].__globals__, {"command": lambda *_: self.fail("remote access")}), \
                self.assertRaisesRegex(ValueError, "unselected"):
            SUT["configuration"](ROOT / "scripts/config/agentbox-kata.json")

    def test_extension_inventory_and_immutable_image_are_required(self):
        for update in ({"expectedExtensions": [{"name": "intel-ucode", "version": "1"}]},
                       {"expectedExtensions": CONFIG["expectedExtensions"] * 2},
                       {"runtimeImage": "registry.example/homelab/agentbox:latest"}):
            with self.subTest(update=update), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.json"
                path.write_text(json.dumps(CONFIG | update))
                with self.assertRaises(ValueError):
                    SUT["configuration"](path, True)

    def test_talos_pretty_json_stream_and_wrong_node(self):
        values = [{"node": "192.0.2.20", "spec": {"metadata": item}}
                  for item in CONFIG["expectedExtensions"]]
        stream = "\n".join(json.dumps(value, indent=2) for value in values)
        self.assertEqual(SUT["talos_objects"](stream, "192.0.2.20"), values)
        for invalid in (stream + "trailing", "[]", "", stream.replace("192.0.2.20", "192.0.2.21")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                SUT["talos_objects"](invalid, "192.0.2.20")

    def host_run(self, overrides=None, selected=None):
        inspector = SUT["Inspector"](ARGS, CONFIG)
        responses = {
            ("get", "node", "test-worker", "-o", "json"): json.dumps(selected or node()),
            ("version", "--client", "--short"): "Client:\nTalos v1.11.3\n",
            ("get", "versions.runtime.talos.dev", "version", "-o", "json"): json.dumps({
                "node": "192.0.2.20", "spec": {"version": "v1.11.3"}}),
            ("get", "extensions", "-o", "json"): "\n".join(json.dumps({
                "node": "192.0.2.20", "spec": {"metadata": item}}, indent=2)
                for item in CONFIG["expectedExtensions"]),
            ("read", "/proc/cpuinfo"): "processor: 0\nflags : fpu vmx sse\nprocessor: 1\nflags : vmx sse\n",
            ("ls", "-l", "/dev/kvm"): "NODE MODE UID GID SIZE(B) LASTMOD LABEL NAME\n"
                "192.0.2.20 Dcrw-rw---- 0 0 0 Dec 3 00:00:00 kvm\n",
            ("read", "/proc/sys/kernel/osrelease"): "6.12.0-talos\n",
        }
        responses.update(overrides or {})

        def fake(args):
            prefix = inspector.kube if args[0] == "kubectl" else inspector.talos
            self.assertEqual(args[:len(prefix)], prefix)
            return responses[tuple(args[len(prefix):])]

        with patch.dict(SUT["Inspector"].host.__globals__, {"command": fake}):
            return inspector.host()

    def test_host_uses_explicit_targets_and_supported_talos_formats(self):
        self.assertEqual(self.host_run(), node())

    def test_host_rejects_hardware_version_and_inventory_mismatches(self):
        cases = [(("version", "--client", "--short"), "Client:\nTalos v1.12.0\n"),
                 (("read", "/proc/cpuinfo"), "flags : fpu sse\n"),
                 (("read", "/proc/sys/kernel/osrelease"), "other-host\n"),
                  (("ls", "-l", "/dev/kvm"), ("NODE MODE UID GID SIZE(B) LASTMOD LABEL NAME\n"
                   "192.0.2.20 -rw------- 0 0 0 Dec 3 00:00:00 kvm\n")),
                 (("get", "extensions", "-o", "json"), json.dumps({"node": "192.0.2.20",
                   "spec": {"metadata": {"name": "kata-containers", "version": "3.17.0"}}}))]
        for key, value in cases:
            with self.subTest(command=key), self.assertRaises(ValueError):
                self.host_run({key: value})

    def test_host_rejects_control_plane_and_mismatched_talos_node(self):
        for edit in (lambda n: n["metadata"]["labels"].update({"node-role.kubernetes.io/control-plane": ""}),
                     lambda n: n["status"].update({"addresses": []}),
                     lambda n: n["spec"].update({"unschedulable": True})):
            selected = node()
            edit(selected)
            with self.assertRaises(ValueError):
                self.host_run(selected=selected)

    def test_box_fixed_exec_and_storage_identity(self):
        resources = box_resources()
        inspector = SUT["Inspector"](ARGS, CONFIG)
        commands = []
        with patch.object(inspector, "get", side_effect=lambda kind, *_: resources[kind]), \
                patch.dict(SUT["Inspector"].box.__globals__, {"command": lambda args: commands.append(args) or GUEST}):
            inspector.box(ARGS, node())
        self.assertEqual(commands, [[*inspector.kube, "--namespace", ARGS.namespace,
            "exec", "test-box-0", "--container", "agent", "--", "sh", "-c", SUT["GUEST_CHECK"]]])

    def test_box_rejects_foreign_claim_runtime_mount_and_image(self):
        edits = [lambda r: r["persistentvolume"]["spec"]["claimRef"].update({"uid": "foreign"}),
                 lambda r: r["pod"]["spec"].update({"runtimeClassName": "runc"}),
                 lambda r: r["pod"]["metadata"]["ownerReferences"][0].update({"uid": "replaced"}),
                 lambda r: r["pod"]["spec"]["containers"][0]["volumeMounts"][1].update({"subPath": "other"}),
                 lambda r: r["pod"]["spec"]["containers"][0].update({"image": "unreviewed:latest"})]
        for edit in edits:
            resources = box_resources()
            edit(resources)
            inspector = SUT["Inspector"](ARGS, CONFIG)
            with self.subTest(edit=edit), patch.object(inspector, "get", side_effect=lambda kind, *_, resources=resources: resources[kind]), \
                    patch.dict(SUT["Inspector"].box.__globals__, {"command": lambda *_: self.fail("exec before validation")}), \
                    self.assertRaises(ValueError):
                inspector.box(ARGS, node())

    def test_pod_restart_during_inspection_is_rejected(self):
        resources = box_resources()
        inspector = SUT["Inspector"](ARGS, CONFIG)

        def guest(_):
            pod = resources["pod"]
            status = pod["status"]
            restarted = {**status["containerStatuses"][0], "containerID": "containerd://restarted"}
            resources["pod"] = {**pod, "status": {**status, "containerStatuses": [restarted]}}
            return GUEST

        with patch.object(inspector, "get", side_effect=lambda kind, *_: resources[kind]), \
                patch.dict(SUT["Inspector"].box.__globals__, {"command": guest}), \
                self.assertRaisesRegex(ValueError, "changed during inspection"):
            inspector.box(ARGS, node())

    def test_guest_same_kernel_incomplete_output_and_wrong_uid_fail(self):
        for output in (GUEST.replace("6.12.0-kata", "6.12.0-talos"), GUEST.splitlines()[0],
                       GUEST.replace("1000:1000:755", "0:0:755", 1)):
            with self.subTest(output=output), self.assertRaises(ValueError):
                SUT["guest_storage"](output, "6.12.0-talos")

    def test_external_error_output_is_withheld_and_commands_are_bounded(self):
        result = subprocess.CompletedProcess(["talosctl"], 1, "sensitive stdout", "sensitive stderr")
        with patch.object(subprocess, "run", return_value=result) as run:
            with self.assertRaisesRegex(ValueError, "output withheld") as error:
                SUT["command"](["talosctl", "get", "extensions"])
            self.assertNotIn("sensitive", str(error.exception))
            self.assertEqual(run.call_args.kwargs["timeout"], 30)
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("talosctl", 30)), \
                self.assertRaisesRegex(ValueError, "timed out"):
            SUT["command"](["talosctl", "get", "extensions"])


if __name__ == "__main__":
    unittest.main()
