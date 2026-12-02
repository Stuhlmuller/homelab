"""Exercise the file transfer in the rendered Radarr init container."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VALUES = ROOT / "clusters/homelab/apps/radarr/values.yaml"
CONFIG = ("<Config><ApiKey>fixture</ApiKey><PostgresMainDb>radarr-main</PostgresMainDb>"
          "<PostgresLogDb>radarr-log</PostgresLogDb></Config>")


class TransferTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        values = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(VALUES)], text=True, timeout=10
        ))
        cls.script = values["controllers"]["radarr"]["initContainers"]["prepare-config"]["command"][3]

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.source = Path(work.name) / "source"
        self.target = Path(work.name) / "target"
        self.source.mkdir()
        self.target.mkdir()
        self.active = self.target / "active"
        (self.source / "config.xml").write_text(CONFIG, encoding="utf-8")

    def transfer(self):
        return subprocess.run(
            [sys.executable, "-I", "-c", self.script, str(self.source), str(self.target)],
            capture_output=True, text=True, timeout=10, check=False,
        )

    def test_publishes_private_config_and_keeps_runtime_writes_on_retry(self):
        (self.source / "radarr.db").write_bytes(b"stale")
        assets = self.source / "assets"
        assets.mkdir()
        (assets / "radarr.db").write_bytes(b"other data")

        self.assertEqual(self.transfer().returncode, 0)
        config = self.active / "config.xml"
        self.assertEqual(config.read_text(), CONFIG)
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.active.stat().st_mode & 0o777, 0o700)
        self.assertFalse((self.active / "radarr.db").exists())
        self.assertEqual((self.active / "assets/radarr.db").read_bytes(), b"other data")
        self.assertEqual((self.source / "radarr.db").read_bytes(), b"stale")

        config.write_text(CONFIG.replace("fixture", "new-key"), encoding="utf-8")
        self.assertEqual(self.transfer().returncode, 0)
        self.assertIn("new-key", config.read_text())

    def test_refuses_incomplete_or_unexpected_source_without_publishing(self):
        config = self.source / "config.xml"
        for invalid in ("<Config>", CONFIG.replace("radarr-main", "fixture-main")):
            with self.subTest(invalid=invalid):
                config.write_text(invalid, encoding="utf-8")
                self.assertNotEqual(self.transfer().returncode, 0)
                self.assertEqual(list(self.target.iterdir()), [])

    def test_refuses_unmarked_destination_and_leaves_it_intact(self):
        self.active.mkdir()
        sentinel = self.active / "keep"
        sentinel.write_text("untouched", encoding="utf-8")
        self.assertNotEqual(self.transfer().returncode, 0)
        self.assertEqual(sentinel.read_text(), "untouched")

    def test_refuses_symlink_entries(self):
        (self.source / "link").symlink_to(self.target)
        self.assertNotEqual(self.transfer().returncode, 0)
        self.assertEqual(list(self.target.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
