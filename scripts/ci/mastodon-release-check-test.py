#!/usr/bin/env python3
"""Exercise stale, failed, misordered and unsafe database release evidence."""
import copy
import contextlib
from datetime import datetime, timezone
import importlib.util
import io
import json
import os
import runpy
from pathlib import Path
import subprocess
import textwrap
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("release", Path(__file__).with_name("mastodon-release-check.py"))
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)
NOW = datetime(2026, 11, 1, 20, tzinfo=timezone.utc)
APP = {"status": {"sync": {"status": "Synced"}, "health": {"status": "Healthy"}}}
CRON = {"metadata": {"uid": "backup-cron"}, "spec": {"suspend": False}}
BACKUP = {"metadata": {"creationTimestamp": "2026-11-01T11:00:00Z", "ownerReferences": [
    {"kind": "CronJob", "name": "mastodon-backup", "uid": "backup-cron", "controller": True}]},
    "status": {"conditions": [{"type": "Complete", "status": "True"}],
               "completionTime": "2026-11-01T11:00:12Z"}}
RESTORE = {"metadata": {"labels": {"app.kubernetes.io/name": "mastodon-restore-verification"}},
           "status": {"conditions": [{"type": "Complete", "status": "True"}],
                      "startTime": "2026-11-01T11:01:00Z", "completionTime": "2026-11-01T11:02:00Z"},
           "spec": {"template": {"spec": {"automountServiceAccountToken": False, "volumes": [
               {"name": "backup", "persistentVolumeClaim": {"claimName": "mastodon-backup", "readOnly": True}},
               {"name": "restore", "emptyDir": {}}]}}}}


class ReleaseCheckTest(unittest.TestCase):
    workflow_text = (Path(__file__).parents[2] / ".github/workflows/terragrunt-plan.yml").read_text()

    def test_gitops_initial_and_scheduled_restore_templates_supply_release_evidence(self):
        root = Path(__file__).parents[2]
        rendered = subprocess.check_output(["kubectl", "kustomize", str(root / "clusters/homelab/apps/mastodon")],
                                           text=True)
        resources = json.loads(subprocess.check_output([
            "yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])", "-",
        ], input=rendered, text=True))
        resources = {resource["metadata"]["name"]: resource for resource in resources}
        self.assertIn("mastodon-restore-verification", resources,
                      "Scheduled restore producer is missing from the candidate manifests.")
        self.assertIn("mastodon-restore-verification-v4", resources,
                      "Initial restore producer is missing from the candidate manifests.")
        scheduled = resources["mastodon-restore-verification"]
        self.assertFalse(scheduled["spec"]["suspend"])
        for template in (scheduled["spec"]["jobTemplate"], resources["mastodon-restore-verification-v4"]):
            evidence = {**template, "status": RESTORE["status"]}
            self.assertEqual(release.failures(APP, CRON, [BACKUP, evidence], NOW), [])

    def test_gate_rejects_fork_runtime_changes_and_failed_live_checks(self):
        gate = textwrap.dedent(self.workflow_text.split("      - name: Require Applicable Checks\n", 1)[1]
                               .split("        run: |\n", 1)[1])
        baseline = {**os.environ, "SCOPE_RESULT": "success", "LIVE_PLAN_REQUIRED": "true",
                    "RUNTIME_CHECK_REQUIRED": "true", "TRUSTED_HEAD": "true",
                    "LIVE_PLAN_RESULT": "success"}
        for changes, succeeds in (({}, True), ({"TRUSTED_HEAD": "false"}, False),
                                  ({"LIVE_PLAN_RESULT": "failure"}, False),
                                  ({"LIVE_PLAN_REQUIRED": "false"}, False),
                                  ({"RUNTIME_CHECK_REQUIRED": ""}, False),
                                  ({"SCOPE_RESULT": "failure"}, False),
                                  ({"RUNTIME_CHECK_REQUIRED": "false", "LIVE_PLAN_REQUIRED": "false",
                                    "LIVE_PLAN_RESULT": "skipped"}, True),
                                  ({"RUNTIME_CHECK_REQUIRED": "false", "LIVE_PLAN_REQUIRED": "false"}, False),
                                  ({"RUNTIME_CHECK_REQUIRED": "false", "TRUSTED_HEAD": "false",
                                    "LIVE_PLAN_RESULT": "skipped"}, True)):
            result = subprocess.run(["bash", "-c", gate], env={**baseline, **changes},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
            self.assertEqual(result.returncode == 0, succeeds, changes)

    def test_failed_read_stops_without_disclosing_private_diagnostics(self):
        private = "SYNTHETIC_PRIVATE_TOKEN"
        changed = subprocess.CompletedProcess([], 0, "clusters/homelab/apps/mastodon/workloads.yaml\0")
        denied = subprocess.CalledProcessError(1, "kubectl", output=private, stderr=private)
        output = io.StringIO()
        with (patch("sys.argv", ["check", "--base-ref", "origin/main"]),
              patch.object(release.subprocess, "run", return_value=changed),
              patch.object(release, "read_json", side_effect=denied) as read,
              contextlib.redirect_stderr(output)):
            self.assertEqual(release.main(), 1)
        self.assertEqual(read.call_count, 1)
        self.assertIn("evidence unavailable", output.getvalue())
        self.assertNotIn(private, output.getvalue())

    def test_unhealthy_baseline_reports_only_known_status_categories(self):
        private = "SYNTHETIC_PRIVATE_TOKEN"
        application = {"status": {
            "sync": {"status": "OutOfSync", "revision": private},
            "health": {"status": "Degraded", "message": private},
            "operationState": {"phase": "Failed", "message": private},
            "conditions": [{"type": "SyncError", "message": private}, {"type": private}],
            "resources": [
                {"kind": "Deployment", "name": private, "health": {"status": "Degraded", "message": private}},
                {"kind": private, "status": "OutOfSync"},
                {"kind": "Service", "status": "Synced"},
            ],
        }}
        changed = subprocess.CompletedProcess([], 0, "IaC/root.hcl\0")
        output = io.StringIO()
        with (patch("sys.argv", ["check", "--base-ref", "origin/main"]),
              patch.object(release.subprocess, "run", return_value=changed),
              patch.object(release, "read_json", side_effect=[application, CRON, {"items": [BACKUP, RESTORE]}]),
              contextlib.redirect_stderr(output)):
            self.assertEqual(release.main(), 1)
        text = output.getvalue()
        self.assertIn(release.BASELINE_UNHEALTHY, text)
        self.assertNotIn(private, text)
        line = next(line for line in text.splitlines() if line.startswith("Mastodon Argo CD status "))
        self.assertEqual(json.loads(line.removeprefix("Mastodon Argo CD status ")), {
            "sync": "OutOfSync", "health": "Degraded", "operation": "Failed",
            "conditions": ["SyncError", "Unknown"], "affected_kinds": ["Deployment", "Unknown"],
        })

    def test_scope_excludes_docs_and_includes_deleted_runtime_paths(self):
        self.assertFalse(release.runtime_changed(["openwiki/guides/ci-cd.md", "clusters/homelab/apps/mastodon/README.md"]))
        self.assertTrue(release.runtime_changed(["clusters/homelab/apps/mastodon/workloads.yaml"]))
        self.assertTrue(release.runtime_changed(["IaC/homelab/us-west-2/apps/mastodon/terragrunt.stack.hcl"]))

    def test_shared_changes_reach_workflow_and_live_preflight(self):
        classify = self.workflow_text.split('          requires_live_plan=false', 1)[1].split('          echo "requires-live-plan=', 1)[0]
        classify = textwrap.dedent('          requires_live_plan=false' + classify)
        for path in ("IaC/root.hcl", "IaC/stack-defaults.hcl", "IaC/kubernetes-provider.hcl",
                     "IaC/terragrunt-catalog/units/live/argocd-app/terragrunt.hcl",
                     "IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf"):
            result = subprocess.run(["bash", "-e", "-c", 'changed_paths=/dev/stdin\n' + classify +
                                     '\nprintf "%s %s" "$requires_live_plan" "$requires_runtime_check"'],
                                    input=path + "\0", capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, "true true", path)
            changed = subprocess.CompletedProcess([], 0, path + "\0")
            with (patch("sys.argv", ["check", "--base-ref", "origin/main"]),
                  patch.object(release.subprocess, "run", return_value=changed),
                  patch.object(release, "read_json", side_effect=ValueError("missing evidence")) as read,
                  contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(release.main(), 1)
                self.assertEqual(read.call_count, 1, path)

    def test_fresh_ordered_evidence_passes(self):
        self.assertEqual(release.failures(APP, CRON, [BACKUP, RESTORE], NOW), [])

    def test_paused_replica_reconciliation_requires_matching_source_and_live_state(self):
        live = [{"kind": "Deployment", "metadata": {"name": name, "namespace": "mastodon", "generation": 3},
                 "spec": {"replicas": 0}, "status": {"observedGeneration": 3}}
                for name in sorted(release.CLIENTS)]
        base = [{"kind": item["kind"], "metadata": {key: item["metadata"][key] for key in ("name", "namespace")},
                 "spec": {"replicas": 1, "template": {"spec": {"containers": [{"image": "existing"}]}}}}
                for item in live]
        head = copy.deepcopy(base)
        for item in head:
            item["spec"]["replicas"] = 0
        app = {"spec": {"syncPolicy": {"automated": {"enabled": False}}}, "status": {
            "sync": {"status": "OutOfSync"}, "health": {"status": "Healthy"},
            "operationState": {"phase": "Succeeded"},
            "resources": [{"kind": "Deployment", "namespace": "mastodon", "name": name, "status": "OutOfSync"}
                          for name in release.CLIENTS],
        }}

        base_json = json.dumps(base)
        head_json = json.dumps(head)

        def reconcile(candidate_json, configuration, observed, paths):
            with (patch.object(release.subprocess, "check_output", side_effect=[
                "base", base_json, "head", candidate_json,
            ]), patch.object(release, "read_json", return_value={"items": observed})):
                return release.replica_reconciliation(paths, "origin/main", configuration)

        scope = [release.WORKLOADS]
        self.assertTrue(reconcile(head_json, app, live, scope))
        self.assertFalse(reconcile(head_json, app, live, [*scope, "IaC/root.hcl"]))
        self.assertFalse(reconcile(head_json, {**app, "operation": {"sync": {}}}, live, scope))
        self.assertFalse(reconcile(head_json, app, live[:-1], scope))
        changed = copy.deepcopy(head)
        changed[0]["spec"]["template"]["spec"]["containers"][0]["image"] = "other"
        self.assertFalse(reconcile(json.dumps(changed), app, live, scope))
        running = copy.deepcopy(live)
        running[0]["status"]["replicas"] = 1
        self.assertFalse(reconcile(head_json, app, running, scope))
        self.assertEqual(release.failures(app, CRON, [BACKUP, RESTORE], NOW, paused_reconciliation=True), [])
        self.assertEqual(release.failures(app, CRON, [BACKUP], NOW, paused_reconciliation=True),
                         ["no fresh successful isolated database restore follows the latest backup"])

    def test_paused_rehearsal_requires_fresh_isolated_restore(self):
        self.assertTrue(release.recovery_failures(CRON, [BACKUP], NOW))
        self.assertEqual(release.recovery_failures(CRON, [BACKUP, RESTORE], NOW), [])
        self.assertEqual(release.failures({}, CRON, [BACKUP, RESTORE], NOW), [release.BASELINE_UNHEALTHY])

    def test_rehearsal_rejects_running_client(self):
        helper = runpy.run_path(str(Path(__file__).parents[1] / "mastodon-paused-restore.py"))
        application = {"spec": {"syncPolicy": {"automated": {"enabled": False}}}}
        clients = [{"metadata": {"name": name, "generation": 1}, "spec": {"replicas": 0},
                    "status": {"observedGeneration": 1}} for name in release.CLIENTS]
        clients[0]["spec"]["replicas"] = 1
        with patch.dict(helper["RELEASE"], read_json=unittest.mock.Mock(
                side_effect=[application, {"items": clients}])):
            with self.assertRaisesRegex(SystemExit, "stopped"):
                helper["snapshot"]()

    def test_old_restore_does_not_accept_fresh_backup(self):
        restore = {**RESTORE, "status": {**RESTORE["status"], "startTime": "2026-10-25T17:18:08Z",
                                        "completionTime": "2026-10-25T17:18:15Z"}}
        self.assertEqual(len(release.failures(APP, CRON, [BACKUP, restore], NOW)), 1)

    def test_latest_failed_backup_cannot_fall_back_to_an_older_success(self):
        failed = {**BACKUP, "metadata": {**BACKUP["metadata"], "creationTimestamp": "2026-11-01T12:00:00Z"},
                  "status": {"conditions": [{"type": "Failed", "status": "True"}]}}
        self.assertEqual(len(release.failures(APP, CRON, [BACKUP, RESTORE, failed], NOW)), 2)

    def test_stale_future_naive_and_missing_completion_fail(self):
        for completion in ("2026-10-30T11:00:00Z", "2026-11-02T11:00:00Z", "2026-11-01T11:00:00", None):
            backup = {**BACKUP, "status": {**BACKUP["status"], "completionTime": completion}}
            self.assertIsNone(release.completed_at(backup, NOW))

    def test_foreign_cronjob_and_unhealthy_application_fail(self):
        cron = copy.deepcopy(CRON)
        cron["metadata"]["uid"] = "recreated-cron"
        self.assertEqual(len(release.failures({}, cron, [BACKUP, RESTORE], NOW)), 3)

    def test_restore_before_backup_and_production_mounts_fail(self):
        for change in ("early", "secret", "production-pvc", "writable-backup", "api-token",
                       "secret-env", "secret-env-from", "projected-token", "host-path", "host-network"):
            restore = copy.deepcopy(RESTORE)
            pod = restore["spec"]["template"]["spec"]
            if change == "early":
                restore["status"]["startTime"] = "2026-11-01T10:00:00Z"
            elif change == "secret":
                pod["volumes"].append({"name": "credentials", "secret": {"secretName": "production"}})
            elif change == "production-pvc":
                pod["volumes"].append({"name": "db", "persistentVolumeClaim": {"claimName": "production"}})
            elif change == "writable-backup":
                pod["volumes"][0]["persistentVolumeClaim"]["readOnly"] = False
            elif change == "secret-env":
                pod["containers"] = [{"env": [{"name": "PASSWORD", "valueFrom": {"secretKeyRef": {}}}]}]
            elif change == "secret-env-from":
                pod["initContainers"] = [{"envFrom": [{"secretRef": {"name": "production"}}]}]
            elif change == "projected-token":
                pod["volumes"].append({"name": "token", "projected": {"sources": [{"serviceAccountToken": {}}]}})
            elif change == "host-path":
                pod["volumes"].append({"name": "host", "hostPath": {"path": "/var"}})
            elif change == "host-network":
                pod["hostNetwork"] = True
            else:
                pod["automountServiceAccountToken"] = True
            self.assertEqual(len(release.failures(APP, CRON, [BACKUP, restore], NOW)), 1)


if __name__ == "__main__":
    unittest.main()
