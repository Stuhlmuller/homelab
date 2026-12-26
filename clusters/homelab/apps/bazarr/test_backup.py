"""Exercise the online backup with synthetic settings and a live WAL writer."""

import sqlite3
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import reconcile_and_backup as bazarr


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.config = self.root / "config/config.yaml"
        self.config.parent.mkdir()
        self.config.write_text("auth: {apikey: synthetic}\n")
        self.destination = self.root / "archives"
        self.destination.mkdir()
        self.previous = self.destination / "20000101T000000Z.tar.gz"
        self.previous.write_bytes(b"retained")
        (self.root / "db").mkdir()
        self.db = sqlite3.connect(self.root / "db/bazarr.db")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE alembic_version(version_num TEXT PRIMARY KEY);
            INSERT INTO alembic_version VALUES ('current');
            CREATE TABLE child(parent TEXT REFERENCES alembic_version);
            INSERT INTO child VALUES ('current');
        """)

    def reject(self):
        with self.assertRaises(RuntimeError):
            bazarr.backup(self.root, self.destination)
        self.assertEqual(list(self.destination.iterdir()), [self.previous])
        self.assertEqual(self.previous.read_bytes(), b"retained")

    def test_orphan(self):
        self.db.execute("INSERT INTO child VALUES ('missing')")
        self.db.commit()
        self.reject()

    def test_settings_changed_during_capture(self):
        original = tarfile.TarFile.add

        def change(archive, path, *args, **kwargs):
            original(archive, path, *args, **kwargs)
            if kwargs.get("arcname") == "db/bazarr.db":
                self.config.write_text("auth: {apikey: replacement}\n")

        with patch.object(tarfile.TarFile, "add", change):
            self.reject()

    def test_restores_without_wal(self):
        bazarr.backup(self.root, self.destination, prune=False)
        (new,) = set(self.destination.iterdir()) - {self.previous}
        with tarfile.open(new) as archive:
            restored = self.root / "restored.db"
            restored.write_bytes(archive.extractfile("db/bazarr.db").read())
            self.assertEqual(
                archive.extractfile("config/config.yaml").read(),
                self.config.read_bytes(),
            )
        db = sqlite3.connect(restored.as_uri() + "?mode=ro", uri=True)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("PRAGMA journal_mode").fetchone(), ("delete",))
        self.assertEqual(db.execute("SELECT * FROM child").fetchall(), [("current",)])
        self.assertEqual(self.db.execute("PRAGMA journal_mode").fetchone(), ("wal",))
