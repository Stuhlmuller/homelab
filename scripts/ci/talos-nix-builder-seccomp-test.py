#!/usr/bin/env python3
"""Check profile containment, idempotence and fail-closed configuration races."""
import argparse
import copy
import importlib.util
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("profile", ROOT / "scripts/talos-nix-builder-seccomp.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.wanted = {"name": module.NAME, "value": {"defaultAction": "SCMP_ACT_ERRNO"}}
        self.before = [{"version": "v1alpha1", "machine": {"seccompProfiles": [
            {"name": "other.json", "value": {"defaultAction": "SCMP_ACT_ERRNO"}}],
            "sysctls": {"user.max_user_namespaces": "0"}}, "cluster": {"name": "fixture"}}]

    def capture_resource(self, identity="v1alpha1", version=1, config=None):
        return {"metadata": {"id": identity, "version": version, "namespace": "config",
                             "type": "MachineConfigs.config.talos.dev", "phase": "running"},
                "spec": json.dumps(self.before if config is None else config)}

    def capture(self, resources, **kwargs):
        def run(*command):
            if "get" in command:
                return "\n".join(json.dumps(item) for item in resources)
            self.assertEqual(command[:3], ("talosctl", "machineconfig", "patch"))
            self.assertEqual(command[4:7], ("--patch", "[]", "--output"))
            Path(command[7]).write_text(Path(command[3]).read_text())
            return ""

        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(module.operator, "run", side_effect=run), \
                patch.object(module.operator, "documents", side_effect=lambda path: json.loads(path.read_text())):
            return module.capture(["talosctl", "--nodes", "fixture"], Path(temporary), **kwargs)

    def test_capture_accepts_exact_initial_state_only_version(self):
        self.assertEqual(self.capture([self.capture_resource()]), self.before)
        for version in (None, 0, 2, "1", True):
            with self.subTest(version=version):
                with self.assertRaisesRegex(RuntimeError, "changed since boot"):
                    self.capture([self.capture_resource(version=version)])

    def test_capture_requires_persistent_counterpart_after_mutation(self):
        with self.assertRaisesRegex(RuntimeError, "required after mutation"):
            self.capture([self.capture_resource()], require_persistent=True)
        self.assertEqual(self.capture([self.capture_resource(version=2),
                                       self.capture_resource("persistent", version=1)],
                                      require_persistent=True), self.before)

    def test_capture_compares_all_active_and_persistent_documents(self):
        current = [*self.before, {"apiVersion": "v1alpha1", "kind": "UserVolumeConfig", "name": "retained"}]
        other = copy.deepcopy(current)
        other[1]["name"] = "staged-change"
        with self.assertRaisesRegex(RuntimeError, "configurations differ"):
            self.capture([self.capture_resource(config=current),
                          self.capture_resource("persistent", config=other)])

    def test_capture_refuses_ambiguous_or_malformed_resources(self):
        active = self.capture_resource()
        variants = [[active, active], [self.capture_resource("maintenance")],
                    [self.capture_resource("persistent")]]
        for field, value in (("namespace", "runtime"), ("type", "Other"), ("phase", "tearingDown")):
            bad = copy.deepcopy(active)
            bad["metadata"][field] = value
            variants.append([bad])
        bad = copy.deepcopy(active)
        bad["spec"] = {}
        variants.append([bad])
        for resources in variants:
            with self.subTest(resources=resources):
                with self.assertRaises(RuntimeError):
                    self.capture(resources)

    def test_profile_changes_only_pivot_root_from_captured_runtime(self):
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/nix-builder-seccomp.yaml").read_text())
        entries = declaration["machine"]["seccompProfiles"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["name"], module.NAME)
        profile = entries[0]["value"]
        self.assertEqual(profile["syscalls"].pop(), {"names": ["pivot_root"], "action": "SCMP_ACT_ALLOW"})
        canonical = json.dumps(profile, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), "3d7b229de5b4452a15c14823457964e593247f3d1f720f23051e56f25c830b72")

    def test_only_owned_profile_changes_and_is_idempotent(self):
        after = module.profiles(self.before, self.wanted, False)
        self.assertEqual(after[0]["machine"]["seccompProfiles"],
                         self.before[0]["machine"]["seccompProfiles"] + [self.wanted])
        self.assertEqual(after[0]["machine"]["sysctls"], self.before[0]["machine"]["sysctls"])
        self.assertEqual(after[0]["cluster"], self.before[0]["cluster"])
        self.assertEqual(module.profiles(after, self.wanted, False), after)
        self.assertEqual(module.profiles(after, self.wanted, True), self.before)
        self.assertEqual(module.profiles(self.before, self.wanted, True), self.before)

    def test_conflicting_and_duplicate_profiles_rejected(self):
        for entries in ([self.wanted, self.wanted], [{"name": module.NAME, "value": {}}]):
            before = copy.deepcopy(self.before)
            before[0]["machine"]["seccompProfiles"] = entries
            with self.assertRaises(RuntimeError):
                module.profiles(before, self.wanted, False)

    def test_stale_configuration_cannot_apply(self):
        calls = []
        args = argparse.Namespace(execute=True, expected_sha="a" * 40, rollback=False,
                                  profile="nix-builder", node="10.1.0.200",
                                  talosconfig=Path("/private/fixture"))
        declaration = [{"machine": {"seccompProfiles": [self.wanted]}}]
        def run(*command):
            calls.append(command)
            return "Talos v1.11.3" if command[1:3] == ("version", "--client") else ""
        with patch.object(module.operator, "run", side_effect=run), \
                patch.object(module.operator, "verify_main"), \
                patch.object(module.operator, "documents", return_value=declaration), \
                patch.object(module, "ready", return_value="boot"), \
                patch.object(module, "capture", side_effect=[self.before, []]):
            with self.assertRaisesRegex(RuntimeError, "changed during validation"):
                module.reconcile(args)
        self.assertFalse(any("apply-config" in call for call in calls))

    def test_rollback_refuses_profile_selected_by_existing_pod(self):
        args = argparse.Namespace(execute=False, rollback=True, profile="nix-builder", node="10.1.0.200")
        pod = {"spec": {"containers": [{"securityContext": {"seccompProfile": {
            "type": "Localhost", "localhostProfile": "profiles/" + module.NAME}}}]}}
        with patch.object(module.operator, "run", side_effect=["Talos v1.11.3", json.dumps({"items": [pod]})]):
            with self.assertRaisesRegex(RuntimeError, "Revert workload"):
                module.reconcile(args)

    def test_media_profile_refuses_unqualified_node(self):
        for profile, node in (("nix-builder", "10.1.0.202"),
                              ("media-postgres", "10.1.0.203")):
            with self.subTest(node=node):
                args = argparse.Namespace(profile=profile, node=node)
                with patch.object(module.operator, "run") as run:
                    with self.assertRaisesRegex(RuntimeError, "not reviewed for this node"):
                        module.reconcile(args)
                run.assert_not_called()

    def test_media_preview_validates_reviewed_nodes_without_applying(self):
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        for node in ("10.1.0.199", "10.1.0.200", "10.1.0.201", "10.1.0.202"):
            with self.subTest(node=node):
                args = argparse.Namespace(execute=False, rollback=False, profile="media-postgres",
                                          node=node, talosconfig=Path("/private/fixture"))
                with patch.object(module.operator, "run", return_value="Talos v1.11.3") as run, \
                        patch.object(module.operator, "documents", return_value=[declaration]), \
                        patch.object(module, "ready", return_value="boot") as ready, \
                        patch.object(module, "capture", return_value=self.before), \
                        patch.object(module, "verify_file") as readback:
                    module.reconcile(args)
                ready.assert_called_once_with(node, profile="media-postgres")
                self.assertTrue(any(command.args[:2] == ("talosctl", "validate")
                                    and "--strict" in command.args for command in run.call_args_list))
                self.assertFalse(any("apply-config" in command.args for command in run.call_args_list))
                readback.assert_not_called()

    def test_media_execution_keeps_main_race_and_readback_gates_on_worker_zero(self):
        args = argparse.Namespace(execute=True, expected_sha="a" * 40, rollback=False,
                                  profile="media-postgres", node="10.1.0.200",
                                  talosconfig=Path("/private/fixture"))
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        wanted = declaration["machine"]["seccompProfiles"][0]
        after = module.profiles(self.before, wanted, False)
        with patch.object(module.operator, "run", return_value="Talos v1.11.3") as run, \
                patch.object(module.operator, "verify_main") as main, \
                patch.object(module.operator, "documents", return_value=[declaration]), \
                patch.object(module, "ready", return_value="boot") as ready, \
                patch.object(module, "capture", side_effect=[self.before, self.before, after]) as capture, \
                patch.object(module, "verify_file") as readback:
            module.reconcile(args)
        self.assertEqual([call.args for call in main.call_args_list], [(args.expected_sha,)] * 2)
        self.assertEqual(ready.call_count, 3)
        self.assertTrue(all(call.args == (args.node,) and call.kwargs == {"profile": "media-postgres"}
                            for call in ready.call_args_list))
        applies = [call.args for call in run.call_args_list if "apply-config" in call.args]
        self.assertEqual(len(applies), 1)
        self.assertIn("no-reboot", applies[0])
        self.assertEqual(capture.call_args_list[-1].kwargs, {"require_persistent": True})
        self.assertEqual(readback.call_count, 1)
        self.assertEqual(readback.call_args.args[1:], (wanted["value"], module.MEDIA_NAME))

    def test_acer_execution_preserves_control_plane_and_no_reboot_gates(self):
        args = argparse.Namespace(execute=True, expected_sha="a" * 40, rollback=False,
                                  profile="media-postgres", node="10.1.0.199",
                                  talosconfig=Path("/private/fixture"))
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        wanted = declaration["machine"]["seccompProfiles"][0]
        before = copy.deepcopy(self.before)
        before[0]["machine"]["type"] = "controlplane"
        before[0]["cluster"]["etcd"] = {"advertisedSubnets": ["10.1.0.199/32"]}
        after = module.profiles(before, wanted, False)
        with patch.object(module.operator, "run", return_value="Talos v1.11.3") as run, \
                patch.object(module.operator, "verify_main") as main, \
                patch.object(module.operator, "documents", return_value=[declaration]), \
                patch.object(module, "ready", return_value="boot") as ready, \
                patch.object(module, "capture", side_effect=[before, before, after]) as capture, \
                patch.object(module, "verify_file") as readback:
            module.reconcile(args)
        self.assertEqual(after[0]["cluster"], before[0]["cluster"])
        self.assertEqual(after[0]["machine"]["type"], "controlplane")
        self.assertEqual(after[0]["machine"]["sysctls"], before[0]["machine"]["sysctls"])
        self.assertEqual(main.call_count, 2)
        self.assertEqual(ready.call_count, 3)
        applies = [call.args for call in run.call_args_list if "apply-config" in call.args]
        self.assertEqual(len(applies), 1)
        self.assertEqual(applies[0][applies[0].index("--nodes") + 1], "10.1.0.199")
        self.assertIn("no-reboot", applies[0])
        self.assertTrue(any(call.args[:2] == ("talosctl", "validate") and "--strict" in call.args
                            for call in run.call_args_list))
        self.assertEqual(capture.call_args_list[-1].kwargs, {"require_persistent": True})
        self.assertEqual(readback.call_args.args[1:], (wanted["value"], module.MEDIA_NAME))

    def test_zimaboard_2_execution_preserves_worker_gates(self):
        args = argparse.Namespace(execute=True, expected_sha="a" * 40, rollback=False,
                                  profile="media-postgres", node="10.1.0.202",
                                  talosconfig=Path("/private/fixture"))
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        wanted = declaration["machine"]["seccompProfiles"][0]
        after = module.profiles(self.before, wanted, False)
        with patch.object(module.operator, "run", return_value="Talos v1.11.3") as run, \
                patch.object(module.operator, "verify_main") as main, \
                patch.object(module.operator, "documents", return_value=[declaration]), \
                patch.object(module, "ready", return_value="boot") as ready, \
                patch.object(module, "capture", side_effect=[self.before, self.before, after]) as capture, \
                patch.object(module, "verify_file") as readback:
            module.reconcile(args)
        self.assertEqual([call.args for call in main.call_args_list], [(args.expected_sha,)] * 2)
        self.assertEqual(ready.call_count, 3)
        self.assertTrue(all(call.args == (args.node,) and call.kwargs == {"profile": "media-postgres"}
                            for call in ready.call_args_list))
        applies = [call.args for call in run.call_args_list if "apply-config" in call.args]
        self.assertEqual(len(applies), 1)
        self.assertEqual(applies[0][applies[0].index("--nodes") + 1], "10.1.0.202")
        self.assertIn("no-reboot", applies[0])
        self.assertTrue(any(call.args[:2] == ("talosctl", "validate") and "--strict" in call.args
                            for call in run.call_args_list))
        self.assertEqual(capture.call_args_list[-1].kwargs, {"require_persistent": True})
        self.assertEqual(readback.call_args.args[1:], (wanted["value"], module.MEDIA_NAME))

    def test_acer_boot_change_stops_before_apply(self):
        args = argparse.Namespace(execute=True, expected_sha="a" * 40, rollback=False,
                                  profile="media-postgres", node="10.1.0.199",
                                  talosconfig=Path("/private/fixture"))
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        with patch.object(module.operator, "run", return_value="Talos v1.11.3") as run, \
                patch.object(module.operator, "verify_main"), \
                patch.object(module.operator, "documents", return_value=[declaration]), \
                patch.object(module, "ready", side_effect=["boot", "changed"]), \
                patch.object(module, "capture", return_value=self.before):
            with self.assertRaisesRegex(RuntimeError, "changed during validation"):
                module.reconcile(args)
        self.assertFalse(any("apply-config" in call.args for call in run.call_args_list))

    def test_cli_accepts_zimaboard_2_recovery_and_nix_builder_still_refuses_it(self):
        argv = ["profile", "--profile", "media-postgres", "--node", "10.1.0.202",
                "--talosconfig", "/private/fixture"]
        with patch.object(sys, "argv", argv), patch.object(module, "reconcile") as reconcile, \
                patch.object(module.operator, "TALOSCTL"):
            module.main()
        self.assertEqual(reconcile.call_args.args[0].node, "10.1.0.202")
        self.assertEqual(reconcile.call_args.args[0].profile, "media-postgres")
        self.assertFalse(reconcile.call_args.args[0].execute)
        with patch.object(module.operator, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "not reviewed for this node"):
                module.reconcile(argparse.Namespace(profile="nix-builder", node="10.1.0.202"))
        run.assert_not_called()
        with patch.object(sys, "argv", ["profile", "--profile", "media-postgres", "--node", "10.1.0.203",
                                         "--talosconfig", "/private/fixture"]):
            with self.assertRaises(SystemExit):
                module.main()

    def test_acer_platform_and_pressure_checks_fail_closed(self):
        failures = []
        for field in ("osImage", "containerRuntimeVersion", "kernelVersion", "architecture",
                      "operatingSystem"):
            for missing in (False, True):
                document = self.platform("10.1.0.199")
                if missing:
                    document["status"]["nodeInfo"].pop(field)
                else:
                    document["status"]["nodeInfo"][field] = "unreviewed"
                failures.append(document)
        for condition in self.platform()["status"]["conditions"]:
            document = self.platform()
            next(item for item in document["status"]["conditions"]
                 if item["type"] == condition["type"])["status"] = "True"
            failures.append(document)
        for document in failures:
            with self.subTest(document=document), \
                    patch.object(module.operator, "ready", return_value="boot"), \
                    patch.object(module.operator, "run", return_value=json.dumps(document)):
                with self.assertRaises((RuntimeError, KeyError)):
                    module.ready("10.1.0.199", profile="media-postgres")

    @staticmethod
    def platform(node="10.1.0.200"):
        name = module.operator.NODES[node]
        labels = {} if node != "10.1.0.199" else {"node-role.kubernetes.io/control-plane": ""}
        return {"metadata": {"name": name, "labels": labels}, "status": {
            "nodeInfo": {
            "osImage": "Talos (v1.11.3)", "containerRuntimeVersion": "containerd://2.1.4",
            "kernelVersion": "6.12.52-talos", "architecture": "amd64", "operatingSystem": "linux",
        }, "conditions": [{"type": kind, "status": "False"} for kind in
                          ("MemoryPressure", "DiskPressure", "PIDPressure", "NetworkUnavailable")]}}

    def test_media_accepts_matching_platform_and_preserves_boot_identity(self):
        for node in ("10.1.0.199", "10.1.0.200", "10.1.0.201", "10.1.0.202"):
            with self.subTest(node=node), patch.object(module.operator, "ready", return_value="boot"), \
                    patch.object(module.operator, "run", return_value=json.dumps(self.platform(node))):
                self.assertEqual(module.ready(node, profile="media-postgres"), "boot")

    def test_media_rejects_changed_or_missing_platform_evidence(self):
        for field in ("osImage", "containerRuntimeVersion", "kernelVersion", "architecture",
                      "operatingSystem"):
            for missing in (False, True):
                document = self.platform()
                if missing:
                    document["status"]["nodeInfo"].pop(field)
                else:
                    document["status"]["nodeInfo"][field] = "unreviewed"
                with self.subTest(field=field, missing=missing), \
                        patch.object(module.operator, "ready", return_value="boot"), \
                        patch.object(module.operator, "run", return_value=json.dumps(document)):
                    with self.assertRaises((RuntimeError, KeyError)):
                        module.ready("10.1.0.200", profile="media-postgres")

    def test_media_rejects_zimaboard_2_wrong_role(self):
        document = self.platform("10.1.0.202")
        document["metadata"]["labels"]["node-role.kubernetes.io/control-plane"] = ""
        with patch.object(module.operator, "ready", return_value="boot"), \
                patch.object(module.operator, "run", return_value=json.dumps(document)):
            with self.assertRaisesRegex(RuntimeError, "node role"):
                module.ready("10.1.0.202", profile="media-postgres")

    def test_media_rejects_pressure_on_second_worker(self):
        for condition in self.platform()["status"]["conditions"]:
            document = self.platform()
            next(item for item in document["status"]["conditions"]
                 if item["type"] == condition["type"])["status"] = "True"
            with self.subTest(condition=condition["type"]), \
                    patch.object(module.operator, "ready", return_value="boot"), \
                    patch.object(module.operator, "run", return_value=json.dumps(document)):
                with self.assertRaisesRegex(RuntimeError, "pressure or unavailable"):
                    module.ready("10.1.0.200", profile="media-postgres")

    def test_nix_builder_eligibility_and_platform_checks_are_unchanged(self):
        self.assertEqual(module.PROFILES["nix-builder"], (module.NAME, ("10.1.0.200", "10.1.0.201")))
        document = self.platform()
        for field in ("kernelVersion", "architecture", "operatingSystem"):
            document["status"]["nodeInfo"].pop(field)
        with patch.object(module.operator, "ready", return_value="boot"), \
                patch.object(module.operator, "run", return_value=json.dumps(document)):
            self.assertEqual(module.ready("10.1.0.200"), "boot")

    def test_media_rollback_refuses_cronjob_reference_without_any_pods(self):
        pod = {"securityContext": {"seccompProfile": {
            "type": "Localhost", "localhostProfile": "profiles/" + module.MEDIA_NAME}}}
        cronjob = {"kind": "CronJob", "spec": {"jobTemplate": {"spec": {"template": {"spec": pod}}}}}
        for node in ("10.1.0.199", "10.1.0.200", "10.1.0.201", "10.1.0.202"):
            args = argparse.Namespace(execute=False, rollback=True, profile="media-postgres", node=node)
            with self.subTest(node=node), patch.object(module.operator, "run", side_effect=[
                "Talos v1.11.3", '{"items":[]}', json.dumps({"items": [cronjob]})
            ]):
                with self.assertRaisesRegex(RuntimeError, "Revert workload"):
                    module.reconcile(args)

    def test_media_profile_tampering_fails_before_live_config_reads(self):
        args = argparse.Namespace(execute=False, rollback=False, profile="media-postgres", node="10.1.0.201")
        declaration = json.loads((ROOT / "clusters/homelab/talos/patches/media-postgres-seccomp.yaml").read_text())
        value = declaration["machine"]["seccompProfiles"][0]["value"]
        canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), module.MEDIA_PROFILE_SHA256)
        next(rule for rule in value["syscalls"] if "socket" in rule["names"]).pop("args")
        with patch.object(module.operator, "run", return_value="Talos v1.11.3"), \
                patch.object(module.operator, "documents", return_value=[declaration]), \
                patch.object(module, "capture") as capture:
            with self.assertRaisesRegex(RuntimeError, "differs from the kernel-tested"):
                module.reconcile(args)
        capture.assert_not_called()

    def test_readback_waits_for_controller_without_reapplying(self):
        ready = subprocess.CompletedProcess([], 0, json.dumps(self.wanted["value"]), "")
        pending = subprocess.CalledProcessError(1, ["read"])
        with patch.object(module.subprocess, "run", side_effect=[pending, ready]) as run, \
                patch.object(module.time, "sleep"):
            module.verify_file(["talosctl", "--nodes", "fixture"], self.wanted["value"])
        self.assertEqual(run.call_count, 2)
        self.assertTrue(all("read" in call.args[0] and "apply-config" not in call.args[0]
                            and call.args[0][-1] == "/var/lib/kubelet/seccomp/profiles/" + module.NAME
                            and call.kwargs["timeout"] == 5 for call in run.call_args_list))

    def test_readback_refuses_wrong_content_and_expired_deadline(self):
        with patch.object(module.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "{}", "")):
            with self.assertRaisesRegex(RuntimeError, "differs"):
                module.verify_file(["talosctl"], self.wanted["value"])

    def test_rollback_waits_for_actual_file_not_found(self):
        exists = subprocess.CompletedProcess([], 0, "{}", "")
        missing = subprocess.CalledProcessError(1, ["read"], stderr=(
            "error reading: rpc error: code = NotFound desc = stat "
            "/var/lib/kubelet/seccomp/profiles/" + module.NAME + ": no such file or directory"))
        with patch.object(module.subprocess, "run", side_effect=[exists, missing]) as run, \
                patch.object(module.time, "sleep"):
            module.verify_file(["talosctl"], None)
        self.assertEqual(run.call_count, 2)
        self.assertTrue(all("apply-config" not in call.args[0] for call in run.call_args_list))

    def test_rollback_transport_failure_cannot_prove_absence(self):
        for stderr in ("authentication failed", "rpc error: code = NotFound desc = stat /other: no such file or directory"):
            failure = subprocess.CalledProcessError(1, ["read"], stderr=stderr)
            with patch.object(module.subprocess, "run", side_effect=failure), \
                    patch.object(module.time, "monotonic", side_effect=[0, 1, 31]):
                with self.assertRaisesRegex(RuntimeError, "deadline"):
                    module.verify_file(["talosctl"], None)
        with patch.object(module.subprocess, "run", side_effect=subprocess.CalledProcessError(1, ["read"])), \
                patch.object(module.time, "monotonic", side_effect=[0, 31]):
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                module.verify_file(["talosctl"], self.wanted["value"])


if __name__ == "__main__":
    unittest.main()
