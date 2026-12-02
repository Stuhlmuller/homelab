#!/usr/bin/env python3
"""Regression coverage for the PR that activates the Octelium writer fence."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).parent
GATE = runpy.run_path(str(HERE / "octelium-fence-release-check.py"))
SHA = "a" * 40


class FenceGateTests(unittest.TestCase):
    def test_render_detects_only_activation_and_allows_rollback(self):
        with tempfile.TemporaryDirectory() as private:
            path = Path(private)
            app = path / "app"
            app.mkdir()
            (app / "kustomization.yaml").write_text(
                "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources: [writer.yaml]\n")
            writer = {"apiVersion": "apps/v1", "kind": "Deployment",
                      "metadata": {"name": "octeliumee-rscstore", "namespace": "octelium"}, "spec": {}}
            for count, expected in ((None, 1), (1, 1), (0, 0)):
                if count is not None:
                    writer["spec"]["replicas"] = count
                (app / "writer.yaml").write_text(json.dumps(writer))
                self.assertEqual(GATE["replicas"](app), expected)
            activating = GATE["activating"]
            for proposed, previous, result in ((0, 1, True), (0, 0, False), (1, 0, False)):
                with mock.patch.dict(activating.__globals__, {"replicas": mock.Mock(side_effect=[proposed, previous])}):
                    self.assertEqual(self.changed(activating, path), result)

    @staticmethod
    def changed(activating, path):
        run = subprocess.check_output
        def capture(args, **kwargs):
            if args[:3] == ["git", "diff", "--name-only"]:
                return GATE["APP"] + "/kustomization.yaml\n"
            return run(args, **kwargs)
        with mock.patch.object(subprocess, "check_output", side_effect=capture):
            return activating("HEAD", path)

    def test_unrelated_change_never_reads_kubernetes_s3_or_github(self):
        check = GATE["check"]
        with mock.patch.dict(check.__globals__, {"activating": lambda *_: False,
                                                 "urlopen": mock.Mock(side_effect=AssertionError)}):
            check("HEAD", None)

    def test_verifies_only_recent_successful_protected_workflow(self):
        now = datetime.now(timezone.utc)
        ok = {"head_sha": SHA, "head_branch": "main", "event": "workflow_dispatch", "id": 7,
              "path": GATE["WORKFLOW"], "display_title": "Octelium rscstore preflight @ " + SHA,
              "updated_at": now.isoformat(), "status": "completed", "conclusion": "success"}
        self.assertEqual(GATE["successful_preflight"]([ok], now), ("7", SHA))
        for override in ({"head_branch": "feature"}, {"event": "pull_request"}, {"path": "other"},
                         {"display_title": "Octelium rscstore backup @ " + SHA}, {"status": "in_progress"},
                         {"conclusion": "failure"}, {"updated_at": (now - timedelta(hours=5)).isoformat()},
                         {"updated_at": (now + timedelta(seconds=5)).isoformat()}):
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "No fresh successful"):
                GATE["successful_preflight"]([dict(ok, **override)], now)

    def test_release_fails_before_storage_check_without_valid_s3_receipt(self):
        check = GATE["check"]
        network = mock.MagicMock()
        network.__enter__.return_value.read.return_value = '{"workflow_runs":[]}'
        receipt = dict(GATE["RECEIPT"], verify_preflight=mock.Mock(side_effect=ValueError("missing receipt")))
        storage = mock.Mock()
        common = {"activating": lambda *_: True, "successful_preflight": lambda *_: ("7", SHA),
                  "urlopen": lambda *_args, **_kw: network, "RECEIPT": receipt, "verify_storage": storage,
                  "PLATFORM": {"DurableReceipts": lambda *_: object()}}
        with mock.patch.dict(check.__globals__, common), mock.patch.object(GATE["BACKUP"], "target"), \
             mock.patch.object(subprocess, "run"), self.assertRaisesRegex(ValueError, "missing receipt"):
            check("HEAD", Path("."))
        storage.assert_not_called()

    def test_storage_binding_reaches_the_writer_and_inspector_verifier(self):
        verify = GATE["verify_storage"]
        live = GATE["CAPTURE"]
        claim = {"spec": {"volumeName": "pv"}}
        inventory = {"kind": "PodList", "metadata": {"resourceVersion": "10"}, "items": ["pod"]}
        with mock.patch.object(live, "json_output", side_effect=["writer", claim, "volume", inventory]), \
             mock.patch.object(live, "writer_guard", return_value="owned-writer"), \
             mock.patch.object(live, "inspector_guard", side_effect=ValueError("PVC changed")) as guard, \
             self.assertRaisesRegex(ValueError, "PVC changed"):
            verify({"pvc_uid": "current-pvc", "pv_uid": "current-pv"})
        guard.assert_called_once_with("writer", claim, "volume", ["pod"], "current-pvc", "current-pv",
                                      writer="owned-writer")

    def test_backup_and_release_receipt_source_paths_match(self):
        script = (HERE / "octelium-rscstore-backup.sh").read_text()
        listed = script.split('git diff --quiet "$reviewed" "$EXPECTED_SHA" -- ', 1)[1].split(
            '  HOME="$profile_home"', 1)[0].replace(chr(92), "").split()
        self.assertEqual(set(listed), set(GATE["INPUTS"]))


if __name__ == "__main__":
    unittest.main()
