#!/usr/bin/env python3
"""Exercise documented ESO recovery with local Kubernetes doubles only."""

import copy
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SECTION = (ROOT / "openwiki/guides/repo-rules.md").read_text().split(
    "### External Secrets bootstrap and disaster recovery\n", 1)[1].split("\n### ", 1)[0]
BLOCKS = re.findall(r"```bash\n(.*?)\n```", SECTION, re.S)
TARGET = next(block for block in BLOCKS if block.startswith("# Map supported"))
RECOVER = next(block for block in BLOCKS if block.startswith("# Recover selected"))
RESTORE = next(block for block in BLOCKS if block.startswith("# Restore the selected"))


def mock_kubectl(args):
    state_path = Path(os.environ["ESO_RECOVERY_FIXTURE"])
    state = json.loads(state_path.read_text())
    if args[:1] == ["-n"]:
        assert args[1] == "external-secrets" or args[1:4] == [
            "harbor", "wait", "externalsecret/harbor-secrets"]
        args = args[2:]
    if args[:2] == ["get", "deployment"]:
        result = state["deployments"][args[2]]
    elif args[:2] == ["patch", "deployment"]:
        name = args[2]
        obj = state["deployments"][name]
        assert "--type=json" in args
        patch = json.loads(Path(next(arg.split("=", 1)[1] for arg in args
                                     if arg.startswith("--patch-file="))).read_text())
        assert [(op["op"], op["path"]) for op in patch] == [
            ("test", "/metadata/uid"), ("test", "/metadata/resourceVersion"),
            ("test", "/spec/template/spec/containers/0/image"),
            ("replace", "/spec/template/spec/containers/0/image")]
        if state.get("race"):
            obj["metadata"]["resourceVersion"] = "raced"
        for op in patch[:3]:
            current = obj
            for part in op["path"].strip("/").split("/"):
                current = current[int(part)] if isinstance(current, list) else current[part]
            if current != op["value"]:
                raise SystemExit("fixture: guarded patch rejected drift")
        dry = "--dry-run=server" in args
        state["patches"].append([name, dry])
        if not dry:
            obj["spec"]["template"]["spec"]["containers"][0]["image"] = patch[-1]["value"]
            obj["metadata"]["resourceVersion"] = str(int(obj["metadata"]["resourceVersion"]) + 1)
            obj["status"]["availableReplicas"] = 1
        result = obj
    else:
        assert args[:2] == ["rollout", "status"] or args[0] == "wait" or (
            args[0] == "apply" and "--dry-run=server" in args), args
        result = {}
    state_path.write_text(json.dumps(state))
    print(json.dumps(result))


class Recovery(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="eso-recovery-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.state_path = self.directory / "fixture.json"
        values = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/external-secrets/values.yaml")], text=True))
        self.mirror = values["image"]["repository"] + ":" + values["image"]["tag"]
        self.upstream = "ghcr.io/external-secrets/external-secrets:" + values["image"]["tag"]
        self.state = {"deployments": {}, "patches": []}
        for component in ("cert-controller", "webhook", "reconciler"):
            name = "external-secrets" if component == "reconciler" else "external-secrets-" + component
            container = "external-secrets" if component == "reconciler" else component
            self.state["deployments"][name] = {
                "metadata": {"uid": "fixture-" + component, "resourceVersion": "1"},
                "status": {"availableReplicas": 0},
                "spec": {"template": {"spec": {"containers": [{
                    "name": container, "image": self.mirror, "args": ["unchanged"]}]}}},
            }
        if values["leaderElect"]:
            main = self.state["deployments"]["external-secrets"]["spec"]
            main["replicas"] = values["replicaCount"]
            main["strategy"] = values["strategy"]
            main["template"]["spec"]["containers"][0]["args"] = ["--enable-leader-election=true"]
        self.write_state()
        bin_directory = self.directory / "bin"
        bin_directory.mkdir()
        executable = bin_directory / "kubectl"
        executable.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " -B -I "
                              + shlex.quote(__file__) + ' --kubectl-fixture "$@"\n')
        executable.chmod(0o700)
        self.environment = dict(os.environ, ESO_RECOVERY_FIXTURE=str(self.state_path),
                                PATH=str(bin_directory) + os.pathsep + os.environ["PATH"])

    def write_state(self):
        self.state_path.write_text(json.dumps(self.state))

    def read_state(self):
        self.state = json.loads(self.state_path.read_text())
        return self.state

    def run_block(self, block, components=("webhook",)):
        selected = "recovery_components=(" + " ".join(components) + ")"
        block = block.replace("recovery_components=(webhook)", selected)
        prefix = ("set -euo pipefail\numask 077\nscratch=" + shlex.quote(str(self.directory))
                  + "\nmirror_image=" + shlex.quote(self.mirror)
                  + "\nupstream_image=" + shlex.quote(self.upstream) + "\n" + TARGET + "\n" + selected + "\n")
        return subprocess.run(["bash", "-c", prefix + block], cwd=ROOT, env=self.environment,
                              text=True, capture_output=True, timeout=20)

    def test_all_documented_bash_blocks_parse(self):
        for block in BLOCKS:
            result = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_single_failed_webhook_preserves_healthy_certificate_controller(self):
        name = "external-secrets-cert-controller"
        self.state["deployments"][name]["status"]["availableReplicas"] = 1
        original = copy.deepcopy(self.state["deployments"][name])
        self.write_state()
        for block in (RECOVER, RESTORE):
            result = self.run_block(block)
            self.assertEqual(result.returncode, 0, result.stderr)
        state = self.read_state()
        self.assertEqual(state["deployments"][name], original)
        self.assertEqual(state["patches"], [["external-secrets-webhook", dry] for dry in (True, False)] * 2)

    def test_all_failed_components_recover_and_restore_serially(self):
        for block, image in ((RECOVER, self.upstream), (RESTORE, self.mirror)):
            result = self.run_block(block, ("cert-controller", "webhook", "reconciler"))
            self.assertEqual(result.returncode, 0, result.stderr)
            state = self.read_state()
            self.assertTrue(all(obj["spec"]["template"]["spec"]["containers"][0]["image"] == image
                                for obj in state["deployments"].values()))
        expected = [[name, dry] for name in ("external-secrets-cert-controller",
                    "external-secrets-webhook", "external-secrets") for dry in (True, False)]
        self.assertEqual(self.state["patches"], expected * 2)

    def test_isolated_reconciler_preserves_healthy_admission_components(self):
        for name, obj in self.state["deployments"].items():
            if name != "external-secrets":
                obj["status"]["availableReplicas"] = 1
        original = copy.deepcopy(self.state["deployments"])
        self.write_state()
        for block in (RECOVER, RESTORE):
            result = self.run_block(block, ("reconciler",))
            self.assertEqual(result.returncode, 0, result.stderr)
        state = self.read_state()
        for name in ("external-secrets-cert-controller", "external-secrets-webhook"):
            self.assertEqual(state["deployments"][name], original[name])
        self.assertEqual(state["deployments"]["external-secrets"]["spec"], original["external-secrets"]["spec"])
        self.assertEqual(state["patches"], [["external-secrets", dry] for dry in (True, False)] * 2)

    def test_recovery_rejects_unknown_component(self):
        self.assertNotEqual(self.run_block(RECOVER, ("controller",)).returncode, 0)
        self.assertEqual(self.read_state()["patches"], [])

    def test_recovery_refuses_selected_healthy_component(self):
        self.state["deployments"]["external-secrets-webhook"]["status"]["availableReplicas"] = 1
        self.write_state()
        self.assertNotEqual(self.run_block(RECOVER).returncode, 0)
        self.assertEqual(self.read_state()["patches"], [])

    def test_recovery_drift_fails_before_mutation(self):
        self.state["race"] = True
        self.write_state()
        self.assertNotEqual(self.run_block(RECOVER).returncode, 0)
        self.assertEqual(self.read_state()["patches"], [])

    def test_restore_refuses_recreated_deployment(self):
        self.assertEqual(self.run_block(RECOVER).returncode, 0)
        self.read_state()
        self.state["deployments"]["external-secrets-webhook"]["metadata"]["uid"] = "recreated"
        self.write_state()
        self.assertNotEqual(self.run_block(RESTORE).returncode, 0)
        self.assertEqual(len(self.read_state()["patches"]), 2)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--kubectl-fixture"]:
        mock_kubectl(sys.argv[2:])
    else:
        unittest.main()
