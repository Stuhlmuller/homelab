#!/usr/bin/env python3
"""Test the pilot acceptance boundaries without live cluster or GitHub access."""

from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


SPEC = importlib.util.spec_from_file_location("pilot", Path(__file__).with_name("harbor-proxy-pilot.py"))
PILOT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PILOT)
DIGEST = "sha256:" + "b" * 64
ROOT_DIGEST = "sha256:" + "a" * 64
BASE = "c" * 40
HEAD = "d" * 40
MERGE = "e" * 40
UUID = "12345678-1234-1234-1234-123456789012"
IMAGE = f"{PILOT.REGISTRY}/{PILOT.IMAGE_REPOSITORY}@{ROOT_DIGEST}"


class PilotEvidenceTests(unittest.TestCase):
    def test_authorized_absence_only(self):
        client = Mock()
        candidate = {"state": "open", "head": {"sha": HEAD, "repo": {"full_name": PILOT.REPOSITORY}},
                     "base": {"ref": "main", "sha": BASE}}
        client.json.return_value = candidate
        missing = {"errors": [{"code": "NOT_FOUND"}]}
        with (patch.object(PILOT, "output", return_value=HEAD.encode()),
              patch.object(PILOT, "current_pilot", return_value=IMAGE)):
            for observation in ((401, missing), (403, missing), (404, {}), (200, {})):
                with self.subTest(observation=observation), self.assertRaises(ValueError):
                    PILOT.preflight(client, Mock(side_effect=[(200, []), observation]), 45, HEAD, BASE)
            receipt = PILOT.preflight(client, Mock(side_effect=[(200, []), (404, missing)]), 45, HEAD, BASE)
            self.assertEqual((receipt["head"], receipt["image"]), (HEAD, IMAGE))

    def test_pull_requires_the_robot_success_exact_manifest_and_new_pod_window(self):
        start = datetime(2026, 12, 2, 5, tzinfo=timezone.utc)
        end = datetime(2026, 12, 2, 6, tzinfo=timezone.utc)
        event = {"username": PILOT.ROBOT, "operation": "pull", "operation_result": True, "id": 4,
                 "operation_description": f"pull artifact: {PILOT.IMAGE_REPOSITORY}@{DIGEST}",
                 "op_time": "2026-12-02T05:01:00Z"}
        self.assertEqual(PILOT.check_pull([event], DIGEST, start, end), (4, event["op_time"]))
        for field, value in (("username", "anonymous"), ("operation_result", False),
                             ("operation_description", f"pull artifact: {PILOT.IMAGE_REPOSITORY}@{ROOT_DIGEST}"),
                             ("op_time", "2026-12-02T04:59:00Z")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                PILOT.check_pull([{**event, field: value}], DIGEST, start, end)

    def test_platform_selection_skips_attestations_and_rejects_ambiguity(self):
        child = {"child_digest": DIGEST, "platform": {"os": "linux", "architecture": "amd64"}}
        attestation = {"child_digest": ROOT_DIGEST, "platform": {"os": "unknown", "architecture": "unknown"}}
        self.assertEqual(PILOT.platform_digest({"references": [child, attestation]}, "linux", "amd64"), DIGEST)
        with self.assertRaises(ValueError):
            PILOT.platform_digest({"references": [child, child]}, "linux", "amd64")

    def test_deployed_receipt_requires_cache_fill_during_the_verified_pod_rollout(self):
        pod_started = "2026-12-02T05:00:00Z"
        cached = "2026-12-02T05:01:00Z"
        before = {"image": IMAGE, "absent_at": "2026-12-02T04:58:00Z"}
        pr = {"merge_commit_sha": MERGE, "merged_at": "2026-12-02T04:59:00Z"}
        pod = {"metadata": {"uid": UUID, "creationTimestamp": pod_started}, "spec": {
            "containers": [{"name": "homepage", "image": IMAGE}],
            "nodeName": "fixture",
            "imagePullSecrets": [{"name": "homepage-harbor-pull"}],
        }}
        deployment = {"uid": UUID, "generation": 1, "pods": [
            {"uid": UUID, "name": "homepage-fixture", "image_digests": {"homepage": DIGEST}}
        ]}
        index = {"digest": ROOT_DIGEST, "push_time": cached, "references": [
            {"child_digest": DIGEST, "platform": {"os": "linux", "architecture": "amd64"}}
        ]}
        platform = {"digest": DIGEST, "push_time": cached, "scan_overview": {PILOT.REPORT: {
            "report_id": UUID, "scan_status": "Success", "end_time": "2026-12-02T05:02:00Z",
            "scanner": {"name": "Trivy"},
        }}}
        logs = [{"id": 4, "operation": "pull", "operation_result": True, "username": PILOT.ROBOT,
                 "operation_description": f"pull artifact: {PILOT.IMAGE_REPOSITORY}@{DIGEST}", "op_time": cached}]
        node = {"status": {"nodeInfo": {"operatingSystem": "linux", "architecture": "amd64"}}}
        with (patch.object(PILOT, "validated_preflight", return_value=(before, {"run_id": 1}, pr)),
              patch.object(PILOT, "output"), patch.object(PILOT, "current_pilot", return_value=IMAGE),
              patch.object(PILOT.gitops, "verify", return_value={"deployments": [deployment]}),
              patch.object(PILOT, "kubernetes", side_effect=[pod, node, pod, node])):
            read = Mock(side_effect=[(200, index), (200, logs), (200, platform)])
            self.assertEqual(PILOT.verify(Mock(), read, MERGE, 1, BASE)["report_id"], UUID)
            warm = {**platform, "push_time": "2026-12-02T04:58:00Z"}
            read = Mock(side_effect=[(200, index), (200, logs), (200, warm)])
            with self.assertRaisesRegex(ValueError, "cache entries"):
                PILOT.verify(Mock(), read, MERGE, 1, BASE)

    def test_promotion_requires_matching_protected_runs_checksum_pull_and_scan(self):
        checksum = "sha256:" + "f" * 64
        state = {"run_id": 2, "revision": MERGE, "artifact_sha256": checksum}
        before = {"revision": BASE, "image": IMAGE, "absent_at": "2026-12-02T04:59:00Z"}
        prior = {"run_id": 1}
        pr = {"merge_commit_sha": MERGE, "merged_at": "2026-12-02T05:00:00Z"}
        receipt = {"preflight_provenance": prior, "preflight": before, "image": IMAGE, "merge_sha": MERGE,
                   "pull_identity": PILOT.ROBOT, "pull_id": 1, "pod_uid": UUID, "report_id": UUID,
                   "platform_digest": DIGEST, "running_digest": DIGEST, "pulled_at": "2026-12-02T05:01:00Z",
                   "report_end": "2026-12-02T05:02:00Z", "verified_at": "2026-12-02T05:03:00Z"}
        with (patch.object(PILOT, "protected_receipt", return_value=(receipt, {"artifact_sha256": checksum})) as read,
              patch.object(PILOT, "validated_preflight", return_value=(before, prior, pr)),
              patch.object(PILOT, "output"), patch.object(PILOT, "current_pilot", return_value=IMAGE)):
            PILOT.check_promotion(Mock(), state)
            with self.assertRaises(ValueError):
                PILOT.check_promotion(Mock(), {**state, "artifact_sha256": ROOT_DIGEST})
            with self.assertRaises(ValueError):
                PILOT.check_promotion(Mock(), {**state, "run_id": 0})
            read.return_value = ({**receipt, "report_id": ""}, {"artifact_sha256": checksum})
            with self.assertRaises(ValueError):
                PILOT.check_promotion(Mock(), state)
            read.side_effect = PILOT.provenance.ImportError("wrong workflow run")
            with self.assertRaises(ValueError):
                PILOT.check_promotion(Mock(), state)


if __name__ == "__main__":
    unittest.main()
