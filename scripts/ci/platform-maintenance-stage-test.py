#!/usr/bin/env python3
"""Fail-closed tests for the staged protected platform entry point."""

import base64
import hashlib
import ipaddress
import json
import os
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "scripts/ci/platform-maintenance-stage.sh"
CONFIG = ROOT / "scripts/config/platform-maintenance.json"
SHA = "a" * 40


class PlatformStageTests(unittest.TestCase):
    def test_workflow_pins_current_stage_script(self):
        workflow = (ROOT / ".github/workflows/platform-maintenance.yml").read_text()
        script = re.escape(STAGE.relative_to(ROOT).as_posix())
        pins = re.findall(rf"sha256sum --check --status <<<'([0-9a-f]{{64}})  {script}'", workflow)
        self.assertEqual(pins, [hashlib.sha256(STAGE.read_bytes()).hexdigest()])

    def test_offline_validation_reuse_is_bound_to_main_push_job_and_attempt(self):
        verifier = ROOT / "scripts/ci/reuse-main-offline-validation.sh"
        repo = "Stuhlmuller/homelab"
        run = {"id": 123, "run_attempt": 2, "repository": {"full_name": repo},
               "head_repository": {"full_name": repo}, "head_sha": SHA,
               "head_branch": "main", "event": "push", "path": ".github/workflows/validate.yml",
               "status": "completed", "conclusion": "success"}
        step = {"name": "Verify Offline Nix Checks", "status": "completed", "conclusion": "success"}
        job = {"name": "repo", "run_id": 123, "head_sha": SHA,
               "status": "completed", "conclusion": "success", "steps": [step]}
        cases = (
            ("success", {}, {}, 0, True),
            ("wrong head", {"head_sha": "b" * 40}, {}, 0, False),
            ("PR run", {"event": "pull_request"}, {}, 0, False),
            ("wrong branch", {"head_branch": "feature"}, {}, 0, False),
            ("fork run", {"head_repository": {"full_name": "fork/homelab"}}, {}, 0, False),
            ("wrong workflow", {"path": ".github/workflows/elsewhere.yml"}, {}, 0, False),
            ("failed run", {"conclusion": "failure"}, {}, 0, False),
            ("wrong job run", {}, {"run_id": 222}, 0, False),
            ("wrong job head", {}, {"head_sha": "b" * 40}, 0, False),
            ("missing step", {}, {"steps": []}, 0, False),
            ("skipped step", {}, {"steps": [dict(step, conclusion="skipped")]}, 0, False),
            ("API error", {}, {}, 1, False),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            gh = path / "gh"
            gh.write_text(
                '#!/bin/sh\n'
                'case "$*" in\n'
                '  *"/actions/workflows/validate.yml/runs "*) cat "$RUN_JSON"; exit "$RUN_EXIT";;\n'
                '  *"/actions/runs/123/attempts/2/jobs?per_page=100") cat "$JOBS_JSON";;\n'
                '  *) exit 2;;\n'
                'esac\n'
            )
            gh.chmod(0o700)
            runs, jobs = path / "runs.json", path / "jobs.json"
            for name, run_override, job_override, api_exit, valid in cases:
                with self.subTest(case=name):
                    runs.write_text(json.dumps({"workflow_runs": [run | run_override]}))
                    jobs.write_text(json.dumps({"jobs": [job | job_override]}))
                    env = dict(os.environ, PATH=f"{path}:{os.environ['PATH']}",
                               GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main",
                               GITHUB_REPOSITORY=repo, GITHUB_SHA=SHA,
                               RUN_JSON=str(runs), JOBS_JSON=str(jobs), RUN_EXIT=str(api_exit))
                    result = subprocess.run(["bash", str(verifier)], env=env,
                                            capture_output=True, text=True, timeout=5)
                    self.assertEqual(result.returncode == 0, valid, result.stderr)
                    self.assertEqual("/actions/runs/123/attempts/2" in result.stdout, valid)

    def run_stage(self, stage, canary_node=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            config = json.loads(CONFIG.read_text())
            config["activationEnabled"] = False
            config["canary"]["node"] = canary_node
            fixture = path / "scripts/config/platform-maintenance.json"
            fixture.parent.mkdir(parents=True)
            fixture.write_text(json.dumps(config))
            bin_dir = path / "bin"
            bin_dir.mkdir()
            (bin_dir / "gh").write_text(f"#!/bin/sh\nprintf '%s\\n' {SHA}\n")
            (bin_dir / "gh").chmod(0o700)
            marker = path / "external-command"
            for name in ("terragrunt", "aws", "talosctl", "kubectl", "octelium"):
                executable = bin_dir / name
                executable.write_text(f"#!/bin/sh\ntouch '{marker}'\nexit 99\n")
                executable.chmod(0o700)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main",
                       GITHUB_SHA=SHA, EXPECTED_SHA=SHA, GITHUB_RUN_ID="123",
                       RUN_STAGE=stage)
            result = subprocess.run(["bash", str(STAGE)], cwd=path, env=env,
                                    capture_output=True, text=True, timeout=10)
            return result, marker.exists()

    def test_unknown_stage_is_rejected_before_external_access(self):
        result, external = self.run_stage("talos-9.9.9")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(external)

    def test_disabled_config_blocks_all_mutating_stages(self):
        for stage in ("canary-admit", "canary-release", "qualify",
                      "ownership-capture", "ownership-approve", "owned-cleanup",
                      "talos-1.11.6",
                      "talos-1.12.12", "talos-1.13.11", "talos-1.14.4",
                      "kubernetes-1.35.9"):
            with self.subTest(stage=stage):
                result, external = self.run_stage(stage)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(external)

    def test_canary_with_reviewed_node_reaches_protected_entry_even_before_activation(self):
        for stage in ("canary-admit", "canary-release"):
            with self.subTest(stage=stage):
                result, external = self.run_stage(stage, "zimaboard-1")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(external)

    def test_cilium_route_preflight_reaches_read_only_entry_before_activation(self):
        result, external = self.run_stage("cilium-route-preflight")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(external)
        body = STAGE.read_text().split("  cilium-route-preflight)\n", 1)[1].split("    ;;", 1)[0]
        self.assertIn("get routes -o json", body)
        self.assertIn("cilium-route-preflight.py", body)
        self.assertNotRegex(body, r"kubectl\s+(apply|patch|delete|drain)|talosctl.*(reboot|apply-config)")

    def test_cilium_route_preflight_rejects_overlap_and_missing_nodes(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check"]
        pool = ipaddress.ip_network("10.245.0.0/16")
        nodes = [{"metadata": {"name": "worker"}, "spec": {"podCIDRs": ["10.244.0.0/24"]}}]
        services = [{"metadata": {"name": "kubernetes"}, "spec": {"cidrs": ["10.96.0.0/12"]}}]
        self.assertEqual(check(pool, nodes, services, {"worker": ["0.0.0.0/0", "10.1.0.0/24"]}), [])
        self.assertEqual(check(pool, nodes, services, {"worker": ["10.0.0.0/8"]}),
                         [("worker host route", "10.0.0.0/8")])
        with self.assertRaisesRegex(ValueError, "exactly the nodes"):
            check(pool, nodes, services, {})
        with self.assertRaisesRegex(ValueError, "no nondefault routes"):
            check(pool, nodes, services, {"worker": ["0.0.0.0/0"]})

    def test_worker_evacuation_refuses_unready_overlay_or_another_cordoned_node(self):
        require_overlay = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["require_overlay"]
        app = {"spec": {"syncPolicy": {"automated": {"enabled": True}}},
               "status": {"sync": {"status": "Synced", "revisions": ["1.20.5", SHA]},
                          "health": {"status": "Healthy"}}}
        nodes = [{"metadata": {"name": node}, "spec": {}}
                 for node in ("acer", "zimaboard-0", "zimaboard-1", "zimaboard-2")]
        daemonset = {"metadata": {"name": "cilium", "generation": 1},
                     "status": {"observedGeneration": 1, "desiredNumberScheduled": 4,
                                "numberReady": 4, "updatedNumberScheduled": 4, "numberAvailable": 4}}
        require_overlay(app, nodes, [daemonset])
        daemonset["status"]["numberReady"] = 3
        with self.assertRaisesRegex(ValueError, "not current and ready"):
            require_overlay(app, nodes, [daemonset])
        daemonset["status"]["numberReady"] = 4
        nodes[0]["spec"]["unschedulable"] = True
        with self.assertRaisesRegex(ValueError, "different node is already cordoned"):
            require_overlay(app, nodes, [daemonset])

    def test_cilium_configuration_remains_dormant_until_protected_activation(self):
        ops = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))
        manifest = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / "clusters/homelab/platform/cilium/node-migration.yaml")]))
        worker = {"metadata": {"labels": {"kubernetes.io/hostname": ops["WORKER"]}}}
        ops["require_dormant_config"]([manifest], worker)
        worker["metadata"]["labels"][ops["ACTIVATION_LABEL"]] = "true"
        with self.assertRaisesRegex(ValueError, "already present"):
            ops["require_dormant_config"]([manifest], worker)
        del worker["metadata"]["labels"][ops["ACTIVATION_LABEL"]]
        del manifest["spec"]["nodeSelector"]["matchLabels"][ops["ACTIVATION_LABEL"]]
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            ops["require_dormant_config"]([manifest], worker)

    def test_cilium_activation_outside_protected_stage_stops_before_access(self):
        gate = runpy.run_path(str(ROOT / "scripts/ci/cilium-activation-check.py"))
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(subprocess, "run") as command:
            with self.assertRaisesRegex(ValueError, "protected stage"):
                gate["activate_worker"]()
        command.assert_not_called()

    def test_worker_evacuation_checks_harbor_before_live_drain(self):
        evacuation = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["main"]
        kube = mock.Mock()

        def get(kind, *_args):
            if kind == "configmap":
                return {"data": {"enable-policy": "never", "custom-cni-conf": "true"}}
            return {"items": []}

        settings = {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": SHA}
        commands = {"run": mock.Mock(return_value=SHA), "get": get, "kube": kube,
                    "check_main": mock.Mock(), "require_overlay": mock.Mock(),
                    "ready_elsewhere": mock.Mock(side_effect=(True, False))}
        with (mock.patch.dict(os.environ, settings),
              mock.patch("sys.argv", ["evacuate", "--expected-sha", SHA]),
              mock.patch.dict(evacuation.__globals__, commands)):
            with self.assertRaisesRegex(SystemExit, "Harbor core Ready on a surviving node before evacuation"):
                evacuation()
        kube.assert_called_once()
        self.assertIn("--dry-run=server", kube.call_args.args)

    def test_cilium_route_preflight_retains_exit_status_and_failure_phase(self):
        source = STAGE.read_text()
        start = "finish_cilium_preflight() {"
        finish = start + source.split(start, 1)[1].split("\n}\n", 1)[0] + "\n}"
        script = """set -euo pipefail
umask 077
work="$1"
stage=cilium-route-preflight
GITHUB_RUN_ID=123
GITHUB_SHA="$2"
preflight_attempt=2
preflight_phase="$3"
printf '%s' "$4" >"$work/cilium-route-check.log"
store_status="$5"
retain_result() {
  test "$2" = cilium-route-preflight-2
  ((store_status == 0))
  cat "$1"
}
cleanup() { touch "$work/cleaned"; }
""" + finish + '\ntrap \'finish_cilium_preflight "$?"\' EXIT\nexit "$6"\n'
        for phase, detail, stage_status, store_status in (
                ("route-check", "no overlap", 0, 0),
                ("route-check", "pool overlaps worker host route", 1, 0),
                ("inventory", "", 42, 0),
                ("route-check", "no overlap", 0, 1)):
            with self.subTest(phase=phase, stage_status=stage_status, store_status=store_status):
                with tempfile.TemporaryDirectory() as directory:
                    result = subprocess.run(["bash", "-c", script, "test", directory, SHA,
                                             phase, detail, str(store_status), str(stage_status)],
                                            capture_output=True, text=True, timeout=10)
                    self.assertTrue((Path(directory) / "cleaned").exists())
                self.assertEqual(result.returncode, store_status or stage_status, result.stderr)
                if store_status == 0:
                    self.assertEqual(json.loads(result.stdout), {
                        "format": 1, "stage": "cilium-route-preflight", "sourceSha": SHA,
                        "runId": "123", "runAttempt": "2", "phase": phase,
                        "exitCode": stage_status, "verified": stage_status == 0, "detail": detail,
                    })

    def test_worker_reboot_without_boot_id_stops_before_external_access(self):
        result, external = self.run_stage("cilium-reboot-worker")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(external)

    def test_missing_recovery_manifests_stop_before_worker_reboot(self):
        reboot = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["reboot_worker"]
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(reboot.__globals__, {"PROBE": Path(temp)}):
            with mock.patch.object(subprocess, "run") as command:
                with self.assertRaisesRegex(ValueError, "probe manifests are missing"):
                    reboot(SHA, {}, "previous", Path(temp) / "talosconfig")
                command.assert_not_called()

    def test_failed_cilium_probe_leaves_worker_cordoned_and_cleans_up(self):
        script = ROOT / "scripts/cilium-evacuate-worker.py"
        qualify = runpy.run_path(str(script))["qualify_worker"]
        node = {
            "metadata": {"name": "zimaboard-2", "uid": "worker-uid", "resourceVersion": "1"},
            "spec": {"unschedulable": True},
            "status": {"nodeInfo": {"bootID": "new-boot"},
                       "conditions": [{"type": "Ready", "status": "True"}]},
        }
        probe_id = "9cf43e2f-6f84-4f57-a2d7-eb034e6081ba"
        cluster = mock.Mock(return_value=json.dumps({"metadata": {"uid": "probe-namespace-uid"}}))
        cleanup = mock.Mock()
        functions = {"get": mock.Mock(return_value=node), "kube": cluster, "check_main": mock.Mock(),
                     "wait_for_probe": mock.Mock(side_effect=RuntimeError("probe timed out")),
                     "delete_namespace": cleanup}
        with mock.patch.dict(qualify.__globals__, functions):
            with self.assertRaisesRegex(RuntimeError, "probe timed out"):
                qualify(SHA, probe_id, "10.245.0.0/16")
        cleanup.assert_called_once_with("probe-namespace-uid")
        self.assertEqual([call.args[0] for call in cluster.call_args_list], ["create", "create"])

    def test_cilium_route_preflight_identifies_inventory_failure_without_recording_stderr(self):
        source = STAGE.read_text()
        functions = []
        for start in ("connect_talos() {", "finish_cilium_preflight() {"):
            functions.append(start + source.split(start, 1)[1].split("\n}\n", 1)[0] + "\n}")
        body = source.split("  cilium-route-preflight)\n", 1)[1].split("    ;;", 1)[0]
        fixture = """
set -euo pipefail
umask 077
work="$1"
GITHUB_SHA="$2"
fixture_phase="$3"
stage=cilium-route-preflight
GITHUB_RUN_ATTEMPT=1
GITHUB_RUN_ID=123
unset OCTELIUM_AUTH_TOKEN OCE_OCTELIUM_CLIENT_AUTH_TOKEN OCE_TALOSCONFIG_B64
retain_result() { cat "$1"; }
cleanup() { :; }
if [[ "$fixture_phase" != transport-inputs ]]; then
  connect_talos() { :; }
fi
kubectl() {
  case "$*" in
    *"get daemonset cilium"*) return 0;;
    "get nodes -o json")
      if [[ "$fixture_phase" != kubernetes-node-inventory ]]; then printf '{}\\n'; return 0; fi;;
  esac
  printf 'sensitive fixture stderr\\n' >&2
  return 49
}
"""
        for phase, status in (("transport-inputs", 1), ("kubernetes-node-inventory", 49),
                              ("kubernetes-service-cidr-inventory", 49)):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as directory:
                result = subprocess.run(
                    ["bash", "-c", "\n".join([*functions, fixture, body]), "test", directory, SHA, phase],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                self.assertEqual(result.returncode, status, result.stderr)
                receipt = json.loads(result.stdout)
                self.assertEqual((receipt["phase"], receipt["exitCode"], receipt["detail"]),
                                 (phase, status, ""))

    def test_upgrade_executor_requires_protected_inputs(self):
        source = STAGE.read_text()
        self.assertIn("platform-maintenance.py execute", source)
        self.assertIn("OCE_OCTELIUM_CLIENT_AUTH_TOKEN", source)
        self.assertIn("OCE_CONTROLPLANE_CONFIG_B64", source)
        self.assertIn("--receipt-dir \"$work/receipts\"", source)
        self.assertIn("--publish talos-api-ci.homelab:127.0.0.1:15000", source)

    def test_inspect_installs_clientless_kubeconfig_before_cluster_inspection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            bin_dir = path / "bin"
            bin_dir.mkdir()
            trace = path / "trace"
            bash = shutil.which("bash")

            def executable(name, source):
                candidate = bin_dir / name
                candidate.write_text("#!/bin/sh\n" + source)
                candidate.chmod(0o700)

            executable("gh", f"printf '%s\\n' {SHA}\n")
            executable("aws", "case \"$*\" in\n"
                       "  *get-bucket-versioning*) echo Enabled;;\n"
                       "  *get-bucket-encryption*) echo aws:kms;;\n"
                       "  *) exit 99;;\n"
                       "esac\n")
            executable("bash", "case \"$1\" in\n"
                       "  scripts/ci/install-kubeconfig.sh) echo kubeconfig >>\"$TRACE\"; exit 0;;\n"
                       "  scripts/ci/install-octelium-client.sh) echo client >>\"$TRACE\"; exit 0;;\n"
                       "esac\n"
                       f"exec '{bash}' \"$@\"\n")
            executable("python3", "if [ \"$1\" = -I ]; then shift; fi\n"
                       "case \"$1\" in\n"
                       "  -) cat >/dev/null; exit 0;;\n"
                       "  scripts/platform-maintenance.py) echo inspect >>\"$TRACE\"; exit 42;;\n"
                       "esac\nexit 99\n")
            executable("sudo", "cat >/dev/null\n")
            client = path / ".local/bin/octelium"
            client.parent.mkdir(parents=True)
            client.write_text("#!/bin/sh\nexit 0\n")
            client.chmod(0o700)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       HOME=str(path), TRACE=str(trace), GITHUB_ACTIONS="true",
                       GITHUB_REF="refs/heads/main", GITHUB_SHA=SHA,
                       EXPECTED_SHA=SHA, GITHUB_RUN_ID="123", RUN_STAGE="inspect",
                       OCTELIUM_AUTH_TOKEN="clientless-test-token",
                       OCE_OCTELIUM_CLIENT_AUTH_TOKEN="client-test-token",
                       OCE_TALOSCONFIG_B64="Zm9v")
            result = subprocess.run([bash, str(STAGE)], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 42, result.stderr)
            self.assertEqual(trace.read_text().splitlines(),
                             ["kubeconfig", "client", "inspect"])

    def test_cleanup_retains_attempt_before_running_firewall_helper(self):
        source = STAGE.read_text()
        self.assertLess(source.index('retain_result "$work/cleanup-attempt.json" cleanup-attempt'),
                        source.index('python3 scripts/network-policy-cleanup.py'))

    def load_cleanup_receipt(self, versions=None, markers=None, body=b"reviewed receipt",
                             content_length=..., truncated=False):
        key = f"openclaw-enterprise/platform/receipts/{SHA}/firewall-ownership/8.json"
        version = "reviewed-version"
        versions = versions if versions is not None else [
            {"Key": key, "VersionId": version, "IsLatest": True}]
        payload = {"IsTruncated": truncated, "Versions": versions,
                   "DeleteMarkers": markers if markers is not None else []}
        checksum = base64.b64encode(hashlib.sha256(b"reviewed receipt").digest()).decode()
        metadata = {"VersionId": version, "ServerSideEncryption": "aws:kms",
                    "ChecksumSHA256": checksum}
        if content_length is ...:
            metadata["ContentLength"] = len(body)
        elif content_length is not None:
            metadata["ContentLength"] = content_length
        source = STAGE.read_text()
        function = "load_receipt() {" + source.split("load_receipt() {", 1)[1].split("\n}\n", 1)[0] + "\n}"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            bin_dir = path / "bin"
            bin_dir.mkdir()
            encoder = bin_dir / "base64"
            encoder.write_text("#!/usr/bin/env python3\nimport base64, sys\n"
                               "sys.stdout.write(base64.b64encode(sys.stdin.buffer.read()).decode())\n")
            encoder.chmod(0o700)
            target = path / "receipt.json"
            trace = path / "trace"
            script = """set -euo pipefail
bucket=test-bucket
aws() {
  case "$2" in
    list-object-versions)
      [[ " $* " == *" --no-paginate "* ]] || return 90
      printf '%s\\n' "$TEST_VERSIONS" ;;
    get-object)
      printf 'get\\n' >>"$TEST_TRACE"
      [[ " $* " == *" --version-id $TEST_VERSION "* ]] || return 90
      printf '%s' "$TEST_BODY" >"${@: -1}" ;;
    head-object)
      printf 'head\\n' >>"$TEST_TRACE"
      [[ " $* " == *" --version-id $TEST_VERSION "* ]] || return 90
      printf '%s\\n' "$TEST_METADATA" ;;
    *) return 99 ;;
  esac
}
""" + function + '\nload_receipt "$TEST_KEY" "$TEST_TARGET"\n'
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       TEST_VERSIONS=json.dumps(payload), TEST_METADATA=json.dumps(metadata),
                       TEST_VERSION=version, TEST_KEY=key, TEST_TARGET=str(target),
                       TEST_TRACE=str(trace), TEST_BODY=body.decode())
            result = subprocess.run([shutil.which("bash"), "-c", script], env=env,
                                    capture_output=True, text=True, timeout=10)
            return result, target.read_bytes() if target.exists() else None, \
                trace.read_text().splitlines() if trace.exists() else []

    def test_cleanup_receipt_requires_one_checksums_verified_version(self):
        result, content, trace = self.load_cleanup_receipt()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(content, b"reviewed receipt")
        self.assertEqual(trace, ["head", "get"])

        key = f"openclaw-enterprise/platform/receipts/{SHA}/firewall-ownership/8.json"
        for versions, markers in (
                ([{"Key": key, "VersionId": "reviewed-version", "IsLatest": True},
                  {"Key": key, "VersionId": "older-version", "IsLatest": False}], []),
                ([{"Key": key, "VersionId": "reviewed-version", "IsLatest": True}],
                 [{"Key": key, "VersionId": "deleted-version", "IsLatest": False}])):
            with self.subTest(versions=versions, markers=markers):
                result, _, trace = self.load_cleanup_receipt(versions, markers)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, [])

        for truncated in (True, None, "unknown"):
            with self.subTest(truncated=truncated):
                result, _, trace = self.load_cleanup_receipt(truncated=truncated)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, [])

        result, _, trace = self.load_cleanup_receipt(body=b"changed receipt")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(trace, ["head", "get"])

        for content_length in (0, 1048577, None):
            with self.subTest(content_length=content_length):
                result, _, trace = self.load_cleanup_receipt(content_length=content_length)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, ["head"])

    def test_cleanup_loads_both_receipts_before_firewall_helper(self):
        source = STAGE.read_text().split('  owned-cleanup)\n', 1)[1]
        helper = source.index('python3 scripts/network-policy-cleanup.py')
        ownership = source.index('load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${CAPTURE_RUN_ID}.json"')
        placement = source.index('load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json"')
        self.assertLess(ownership, placement)
        self.assertLess(placement, helper)
        self.assertIn('[[ "${CAPTURE_RUN_ID:-}" =~ ^[1-9][0-9]*$ ]]', source)
        self.assertIn('--capture-run-id "$CAPTURE_RUN_ID"', source)

    def test_canary_release_loads_current_cleanup_then_ownership_then_prior_placement(self):
        source = STAGE.read_text().split('  canary-admit|canary-release)\n', 1)[1].split(
            '  qualify)\n', 1)[0]
        cleanup = source.index('load_receipt "openclaw-enterprise/platform/${GITHUB_SHA}/${CLEANUP_RUN_ID}/cleanup.json"')
        ownership = source.index('load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${capture_run_id}.json"')
        placement = source.index('load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json"')
        helper = source.index('python3 -I scripts/network-policy-canary-node.py')
        self.assertLess(cleanup, ownership)
        self.assertLess(ownership, placement)
        self.assertLess(placement, helper)

    def test_canary_retains_attempt_before_mutating_node(self):
        source = STAGE.read_text()
        self.assertLess(source.index('retain_result "$work/canary-attempt.json"'),
                        source.index('python3 -I scripts/network-policy-canary-node.py'))

    def test_ownership_stages_only_dispatch_protected_source(self):
        source = STAGE.read_text()
        workflow = (ROOT / ".github/workflows/platform-maintenance.yml").read_text()
        self.assertIn('python3 -I scripts/network-policy-ownership.py capture', source)
        self.assertIn('python3 -I scripts/network-policy-ownership.py approve', source)
        for value in ("qualification_run_id", "evidence_source_sha", "capture_run_id",
                      "reviewed_snapshot_sha256"):
            self.assertIn(value + ":", workflow)
        self.assertIn('--evidence-source-sha "${EVIDENCE_SOURCE_SHA:-}"', source)
        self.assertIn("environment:\n      name: homelab-production", workflow)
        self.assertIn("--reviewed-snapshot-sha256", source)
        self.assertEqual(workflow.count('test "$GITHUB_ACTOR_ID" = 57728706'), 2)
        self.assertEqual(workflow.count('test "$GITHUB_RUN_ATTEMPT" = 1'), 2)
        self.assertLess(workflow.index('test "$GITHUB_ACTOR_ID" = 57728706'),
                        workflow.index("Configure AWS Credentials"))
        maintenance_checkout = workflow.split("  maintenance:\n", 1)[1].split(
            "      - name: Check Out Repository\n", 1)[1].split("      - name: Install Nix\n", 1)[0]
        self.assertIn("fetch-depth: 0", maintenance_checkout)


if __name__ == "__main__":
    unittest.main()
