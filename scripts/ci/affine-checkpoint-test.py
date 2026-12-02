#!/usr/bin/env python3
"""Negative fixtures for the AFFiNE writer fence and paired restore proof."""

import copy
import importlib.util
import io
import tarfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory


spec = importlib.util.spec_from_file_location("checkpoint", Path(__file__).with_name("affine-checkpoint.py"))
checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkpoint)


gate_spec = importlib.util.spec_from_file_location("gate", Path(__file__).with_name("paired-upgrade-gate.py"))
gate = importlib.util.module_from_spec(gate_spec)
gate_spec.loader.exec_module(gate)


class UpgradeGateTests(unittest.TestCase):
    def test_upgrade_requires_fenced_base_and_run(self):
        base = {"metadata": {}, "spec": {"replicas": 1, "template": {"spec": {
            "initContainers": [{"name": "migration", "image": "v1"}],
            "containers": [{"name": "affine", "image": "v1"}]}}}}
        candidate = copy.deepcopy(base)
        self.assertIsNone(gate.require_receipt(base, candidate))
        candidate["spec"]["template"]["spec"]["containers"][0]["image"] = "v2"
        with self.assertRaises(ValueError):
            gate.require_receipt(base, candidate)
        candidate["spec"]["template"]["spec"]["initContainers"][0]["image"] = "v2"
        with self.assertRaises(ValueError):
            gate.require_receipt(base, candidate)
        base["spec"]["replicas"] = 0
        with self.assertRaises(ValueError):
            gate.require_receipt(base, candidate)
        candidate["metadata"]["annotations"] = {gate.ANNOTATION: "123"}
        self.assertEqual(gate.require_receipt(base, candidate), "123")

    def test_n8n_image_change_requires_its_own_receipt(self):
        base = {"controllers": {"n8n": {"containers": {"app": {"image": {"tag": "old"}}}}}}
        candidate = copy.deepcopy(base)
        self.assertIsNone(gate.n8n_receipt(base, candidate))
        candidate["controllers"]["n8n"]["containers"]["app"]["image"]["tag"] = "new"
        with self.assertRaises(ValueError):
            gate.n8n_receipt(base, candidate)
        candidate["controllers"]["n8n"]["annotations"] = {gate.N8N_ANNOTATION: "42"}
        self.assertEqual(gate.n8n_receipt(base, candidate), "42")
        now = datetime.now(timezone.utc)
        result = {"head_sha": "f" * 40, "head_branch": "main", "path": gate.N8N_WORKFLOW,
                  "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
                  "created_at": now.isoformat()}
        jobs = [{"name": "Protected n8n Paired Checkpoint", "conclusion": "success",
                 "steps": [{"name": "Publish Sanitized Paired Receipt", "conclusion": "success"}]}]
        contract = {"workflow": gate.N8N_WORKFLOW, "job_name": "Protected n8n Paired Checkpoint",
                    "receipt_step": "Publish Sanitized Paired Receipt"}
        gate.check_run(result, jobs, "f" * 40, now, **contract)
        with self.assertRaises(ValueError):
            gate.check_run({**result, "path": gate.WORKFLOW}, jobs, "f" * 40, now, **contract)
        jobs[0]["steps"][0]["conclusion"] = "skipped"
        with self.assertRaises(ValueError):
            gate.check_run(result, jobs, "f" * 40, now, **contract)

    def test_receipt_requires_successful_exact_fresh_restore(self):
        now = datetime.now(timezone.utc)
        result = {"head_sha": "a" * 40, "head_branch": "main", "path": gate.WORKFLOW,
                  "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
                  "created_at": now.isoformat()}
        jobs = [{"name": "checkpoint", "conclusion": "success",
                 "steps": [{"name": "Publish Recovery Locator", "conclusion": "success"}]}]
        gate.check_run(result, jobs, "a" * 40, now)
        for field, bad in [("head_sha", "b" * 40), ("path", "other.yml"), ("head_branch", "test"),
                           ("conclusion", "failure"), ("created_at", (now - timedelta(days=2)).isoformat())]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.check_run({**result, field: bad}, jobs, "a" * 40, now)
        with self.assertRaises(ValueError):
            gate.check_run(result, [], "a" * 40, now)
        jobs[0]["steps"][0]["conclusion"] = "skipped"
        with self.assertRaises(ValueError):
            gate.check_run(result, jobs, "a" * 40, now)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.deploy = {"metadata": {"generation": 2}, "spec": {"replicas": 0},
                       "status": {"observedGeneration": 2}}
        self.pods = [
            {"metadata": {"name": name}, "status": {"phase": "Running"}}
            for name in [checkpoint.POSTGRES, "affine-redis-0", checkpoint.READER]
        ]
        self.reader = self.pods[-1]
        self.reader["status"]["containerStatuses"] = [{"name": "reader", "ready": True}]
        names = [("blobs", "affine-storage"), ("config", "affine-config")]
        self.reader["spec"] = {
            "automountServiceAccountToken": False,
            "containers": [{
                "name": "reader",
                "image": "harbor.stinkyboi.com/mirror/docker.io/library/busybox:1.38.0@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e",
                "volumeMounts": [{"name": n, "mountPath": "/source/" + n, "readOnly": True} for n, _ in names],
            }],
            "volumes": [{"name": n, "persistentVolumeClaim": {"claimName": c, "readOnly": True}} for n, c in names],
        }

    def check(self, jobs=(), cronjobs=()):
        checkpoint.check_writer_fence(self.deploy, self.pods, jobs, cronjobs)

    def test_matching_fence(self):
        self.check()

    def test_serving_or_unreconciled(self):
        for target, key, bad in [("spec", "replicas", 1), ("status", "readyReplicas", 1),
                                 ("status", "observedGeneration", 1)]:
            with self.subTest(target=target, key=key):
                original = copy.deepcopy(self.deploy)
                self.deploy[target][key] = bad
                with self.assertRaises(ValueError):
                    self.check()
                self.deploy = original

    def test_unexpected_writer(self):
        self.pods.append({"metadata": {"name": "another-writer"}})
        with self.assertRaises(ValueError):
            self.check()

    def test_jobs(self):
        with self.assertRaises(ValueError):
            self.check(jobs=[{"status": {"active": 1}}])
        with self.assertRaises(ValueError):
            self.check(cronjobs=[{"spec": {}}])

    def test_reader_mounts(self):
        self.reader["spec"]["volumes"][0]["persistentVolumeClaim"]["readOnly"] = False
        with self.assertRaises(ValueError):
            self.check()

    def test_blob_reference(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "blobs/workspace").mkdir(parents=True)
            (root / "blobs/workspace/key").write_bytes(b"fixture")
            checkpoint.verify_blob(root, ["workspace", "key", 7])
            for row in [["workspace", "other", 7], ["workspace", "key", 9],
                        ["../workspace", "key", 7], ["workspace", "../key", 7]]:
                with self.subTest(row=row), self.assertRaises(ValueError):
                    checkpoint.verify_blob(root, row)

    def test_archive_paths_and_types(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for i, (name, kind, valid) in enumerate([
                    ("./fixture", tarfile.REGTYPE, True), ("../outside", tarfile.REGTYPE, False),
                    ("./link", tarfile.SYMTYPE, False), ("./hard", tarfile.LNKTYPE, False)]):
                archive = root / f"{i}.tar"
                with tarfile.open(archive, "w") as tar:
                    info = tarfile.TarInfo(name)
                    info.type = kind
                    if kind == tarfile.REGTYPE:
                        info.size = 4
                        tar.addfile(info, io.BytesIO(b"data"))
                    else:
                        info.linkname = "../outside"
                        tar.addfile(info)
                dest = root / str(i)
                if valid:
                    checkpoint.extract(archive, dest)
                    self.assertEqual((dest / "fixture").read_bytes(), b"data")
                else:
                    with self.assertRaises(ValueError):
                        checkpoint.extract(archive, dest)


if __name__ == "__main__":
    unittest.main()
