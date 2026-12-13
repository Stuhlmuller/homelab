"""Exercise the probe shipped in the QNAP canary ConfigMap."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "clusters/homelab/platform/storage/qnap-pvc-canary.yaml"


class QnapProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        documents = subprocess.check_output(
            ["yq", "-o=json", "-I=0", ".", str(MANIFEST)], text=True, timeout=10
        )
        resources = [json.loads(line) for line in documents.splitlines() if line and line != "---"]
        config = next(resource for resource in resources if resource["kind"] == "ConfigMap")
        jobs = {resource["metadata"]["name"]: resource["spec"]["jobTemplate"]["spec"]["template"]["spec"]
                for resource in resources if resource["kind"] == "CronJob"}
        cls.writer = jobs["qnap-pvc-canary-writer"]["nodeSelector"]["kubernetes.io/hostname"]
        cls.reader = jobs["qnap-pvc-canary-reader"]["nodeSelector"]["kubernetes.io/hostname"]
        cls.expected_writer = jobs["qnap-pvc-canary-reader"]["containers"][0]["command"][-1]
        cls.hour = "2026120208"
        cls.payload = f"{cls.writer}\n{cls.hour}\n".encode()
        probe = {"__name__": "probe"}
        cls.script = config["data"]["probe.py"]
        exec(compile(cls.script, str(MANIFEST), "exec"), probe)
        cls.wait_for = staticmethod(probe["wait_for_file"])
        cls.verify_lock = staticmethod(probe["verify_lock_probe"])
        cls.verify = staticmethod(probe["verify_payload"])
        cls.probe = probe
        cls.verify_directory = staticmethod(probe["verify_private_directory"])

    def test_verified_writer_and_guest_mode(self):
        self.assertEqual(self.expected_writer, self.writer)
        self.assertEqual(self.reader, "zimaboard-2")
        self.verify(self.payload, self.metadata(), self.expected_writer, self.reader, self.hour)

    def test_invalid_payloads(self):
        for payload, who_reads in (
            (f"wrong-worker\n{self.hour}\n".encode(), self.reader),
            (f"{self.writer}\nwrong-hour\n".encode(), self.reader),
            (self.payload, self.writer),
        ):
            with self.subTest(payload=payload, reader=who_reads):
                with self.assertRaisesRegex(RuntimeError, "payload verification failed"):
                    self.verify(payload, self.metadata(), self.expected_writer, who_reads, self.hour)

    def test_invalid_ownership_or_mode(self):
        for attributes in (self.metadata(10001, 10001), self.metadata(mode=0o644)):
            with self.subTest(attributes=attributes):
                with self.assertRaisesRegex(RuntimeError, "owner or permissions"):
                    self.verify(self.payload, attributes, self.expected_writer, self.reader, self.hour)

    def test_interrupted_transaction_recovers_after_peer_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / self.hour
            code = self.script + "\nwrite_probe(Path(argv[1]), b'fixture')"
            with subprocess.Popen([sys.executable, "-I", "-c",
                                   "__name__ = 'fixture'\n" + code, str(receipt)]) as writer:
                try:
                    self.wait_for(receipt, timeout=5)
                    self.verify_lock(receipt, timeout=5)
                    self.assertEqual(writer.wait(timeout=5), 0)
                    self.assertEqual(list(Path(directory).iterdir()), [receipt])
                finally:
                    if writer.poll() is None:
                        writer.kill()

    def test_peer_must_hold_write_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / self.hour
            receipt.with_suffix(".sqlite").touch()
            with self.assertRaisesRegex(RuntimeError, "second SQLite write lock"):
                self.verify_lock(receipt, timeout=1)
            self.assertFalse(receipt.with_suffix(".lock-ok").exists())

    def test_private_directory_probe_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner = root.stat()
            with patch.dict(self.probe, {"GUEST": (owner.st_uid, owner.st_gid)}):
                self.verify_directory(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_private_directory_permission_failure_preserves_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = root / self.hour
            payload.write_bytes(self.payload)
            with patch.object(self.probe["os"], "chown", side_effect=PermissionError("fixture")):
                with self.assertRaises(PermissionError):
                    self.verify_directory(root)
            self.assertEqual(list(root.iterdir()), [payload])
            self.assertEqual(payload.read_bytes(), self.payload)

    @staticmethod
    def metadata(uid=65534, gid=65534, mode=0o600):
        return SimpleNamespace(st_uid=uid, st_gid=gid, st_mode=mode)


if __name__ == "__main__":
    unittest.main()
