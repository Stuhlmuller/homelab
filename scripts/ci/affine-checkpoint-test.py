#!/usr/bin/env python3
"""Negative fixtures for the AFFiNE writer fence and paired restore proof."""

import copy
import importlib.util
import io
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


spec = importlib.util.spec_from_file_location("checkpoint", Path(__file__).with_name("affine-checkpoint.py"))
checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkpoint)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.deploy = {"metadata": {"generation": 2}, "spec": {"replicas": 0},
                       "status": {"observedGeneration": 2}}
        self.pods = [
            {"metadata": {"name": name}, "status": {"phase": "Running"}}
            for name in [checkpoint.POSTGRES, "affine-redis-0", checkpoint.READER]
        ]
        self.reader = self.pods[-1]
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
