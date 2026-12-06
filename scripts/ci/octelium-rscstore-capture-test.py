#!/usr/bin/env python3
"""Offline guards for Octelium resource-store archive validation and retrieval."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CAPTURE = load("octelium_rscstore_capture_test", ROOT / "scripts/octelium-rscstore-capture.py")
PUBLISHER = load("application_backup_rscstore_test", ROOT / "scripts/application-backup.py")
PVC_UID = "11111111-1111-4111-8111-111111111111"
PV_UID = "22222222-2222-4222-8222-222222222222"
DEPLOY_UID = "33333333-3333-4333-8333-333333333333"
POD_UID = "44444444-4444-4444-8444-444444444444"
SHA = "a" * 40
BOOT_ID = "55555555-5555-4555-8555-555555555555"

def archive_bytes(include_database=True):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        if include_database:
            (root / "store.db").write_bytes(b"synthetic checkpoint")
        (root / "store.db.wal").write_bytes(b"synthetic unreplayable wal")
        (root / "store.db.wal.quarantined-20260826").write_bytes(b"older wal")
        (root / ".homelab-rscstore-wal-recovery-20260826").write_bytes(b"")
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w") as bundle:
            bundle.add(root, arcname=".")
        return data.getvalue()


def source_fixture(workspace, tar_data):
    stamp = "20261101T000000Z"
    source = workspace / stamp
    source.mkdir(mode=0o700)
    half = (len(tar_data) + 1) // 2
    (source / CAPTURE.PARTS[0]).write_bytes(tar_data[:half])
    (source / CAPTURE.PARTS[1]).write_bytes(tar_data[half:])
    inspection = CAPTURE.inspect_archive(source)
    digest = hashlib.sha256(tar_data).hexdigest()
    record = {
        "format": 1, "capture_method": "complete-pvc-tar-v1", "captured_at": stamp,
        "writers_fenced": True, "approved_fence_reference": SHA,
        "source": {"namespace": CAPTURE.NAMESPACE, "pvc_name": CAPTURE.CLAIM,
                   "pvc_uid": PVC_UID, "pv_name": "pvc-test", "pv_uid": PV_UID,
                   "deployment_uid": DEPLOY_UID, "inspector_uid": POD_UID,
                   "node_boot_ids": dict.fromkeys(CAPTURE.NODES, BOOT_ID)},
        "archive": {"parts": list(CAPTURE.PARTS), "bytes": len(tar_data),
                    "before_sha256": digest, "sha256": digest, "after_sha256": digest},
        "inspection": inspection,
    }
    (source / "capture.json").write_bytes(CAPTURE.canonical(record))
    checksum_lines = []
    for name in (*CAPTURE.PARTS, "capture.json"):
        digest = hashlib.sha256((source / name).read_bytes()).hexdigest()
        checksum_lines.append(f"{digest}  {name}\n")
    (source / "SHA256SUMS").write_text("".join(checksum_lines))
    return source


class RscstoreArchiveTest(unittest.TestCase):
    def test_complete_archive_prepares_for_versioned_publisher(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = source_fixture(root, archive_bytes())
            CAPTURE.validate_bundle(source)
            workspace = root / "workspace"
            workspace.mkdir(mode=0o700)
            with mock.patch.object(PUBLISHER, "fresh"):
                prepared = PUBLISHER.prepare(source, workspace, "octelium-rscstore")
            self.assertEqual(set(PUBLISHER.load(prepared)["objects"]),
                             {*CAPTURE.PARTS, "capture.json"})
            self.assertLess((prepared / CAPTURE.PARTS[0]).stat().st_size, CAPTURE.MAX_OBJECT)

    def test_partial_archive_and_changed_hash_fail_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = source_fixture(root, archive_bytes())
            record = json.loads((source / "capture.json").read_text())
            record["archive"]["after_sha256"] = "0" * 64
            (source / "capture.json").write_bytes(CAPTURE.canonical(record))
            checksum_lines = []
            for name in (*CAPTURE.PARTS, "capture.json"):
                checksum_lines.append(f"{hashlib.sha256((source / name).read_bytes()).hexdigest()}  {name}\n")
            (source / "SHA256SUMS").write_text("".join(checksum_lines))
            workspace = root / "workspace"
            workspace.mkdir(mode=0o700)
            with mock.patch.object(PUBLISHER, "fresh"), self.assertRaises(ValueError):
                PUBLISHER.prepare(source, workspace, "octelium-rscstore")
            missing = root / "missing"
            missing.mkdir(mode=0o700)
            with self.assertRaises(ValueError):
                source_fixture(missing, archive_bytes(include_database=False))

    def test_isolated_retrieval_extraction_records_s3_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = source_fixture(root, archive_bytes())
            retrieval = root / "retrieval-example"
            retrieval.mkdir(mode=0o700)
            objects = {}
            for name in (*CAPTURE.PARTS, "capture.json"):
                payload = (source / name).read_bytes()
                (retrieval / name).write_bytes(payload)
                objects[name] = {"digest": {"bytes": len(payload),
                                            "sha256": hashlib.sha256(payload).hexdigest()},
                                 "version_id": "version-1"}
            (retrieval / "complete.json").write_text(json.dumps({"app": "octelium-rscstore",
                                                                   "captured_at": "20261101T000000Z",
                                                                   "objects": objects}))
            (retrieval / "retrieval.json").write_text(json.dumps({"id": "20261101T000000Z-" + "a" * 64,
                                                                    "marker_version": "marker-1"}))
            proof = root / "proof"
            identifier = "20261101T000000Z-" + "a" * 64
            with mock.patch.object(CAPTURE, "private_parent", side_effect=lambda value: value), \
                    mock.patch.object(CAPTURE.subprocess, "check_output",
                                      return_value="retrieval-example\n") as download:
                CAPTURE.prove_retrieval(root, identifier, proof, Path("/usr/bin/aws"),
                                        "application-backup-reader")
            command = download.call_args.args[0]
            self.assertEqual(command[3:6], ["retrieve", "--app", "octelium-rscstore"])
            self.assertIn(identifier, command)
            self.assertEqual((proof / "restored/store.db").read_bytes(), b"synthetic checkpoint")
            self.assertEqual(json.loads((proof / "proof.json").read_text())["marker_version"],
                             "marker-1")

    def test_s3_retrieve_failure_cannot_issue_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            forged = root / "retrieval-forged"
            forged.mkdir(mode=0o700)
            (forged / "complete.json").write_text('{"app":"octelium-rscstore"}')
            (forged / "retrieval.json").write_text('{"marker_version":"fake"}')
            proof = root / "proof"
            with mock.patch.object(CAPTURE, "private_parent", side_effect=lambda value: value), \
                    mock.patch.object(CAPTURE.subprocess, "check_output",
                                      side_effect=subprocess.CalledProcessError(1, "publisher")):
                with self.assertRaises(subprocess.CalledProcessError):
                    CAPTURE.prove_retrieval(root, "20261101T000000Z-" + "a" * 64,
                                            proof, Path("/usr/bin/aws"), "application-backup-reader")
            self.assertFalse(proof.exists())

if __name__ == "__main__":
    unittest.main()
