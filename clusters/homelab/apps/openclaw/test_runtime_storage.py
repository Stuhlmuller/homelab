"""Exercise both publication and offline recovery with disposable databases."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from retirement import retirement


class RecoveryChecks(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.runtime = root / 'runtime'
        self.destination = root / 'backups'
        self.scratch = root / 'scratch'
        self.scratch.mkdir(mode=0o700)
        # Kubernetes fsGroup volumes can pass the setgid bit to new directories.
        self.scratch.chmod(0o700)
        self.config = {'localUid': os.getuid(), 'scratchRoot': str(self.scratch)}
        self.source = self.runtime / 'state/openclaw.sqlite'
        for path in (self.source, self.runtime / 'agents/main/agent/openclaw-agent.sqlite'):
            path.parent.mkdir(parents=True)
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    CREATE TABLE parent(id INTEGER PRIMARY KEY);
                    INSERT INTO parent VALUES (1);
                    CREATE TABLE child(x TEXT CHECK(length(CAST(x AS BLOB)) = 2),
                                       id INTEGER REFERENCES parent(id));
                    INSERT INTO child VALUES ('é', 1);
                """)

    def verify_both(self, failure=None):
        original = self.source.read_bytes()
        for check, args in (
                (retirement.runtime_storage.backup, (self.runtime, self.destination)),
                (retirement.verify_read_only_database, (self.source, self.config))):
            with self.subTest(check=check.__name__):
                if failure:
                    with self.assertRaisesRegex(RuntimeError, failure):
                        check(*args)
                else:
                    check(*args)
                self.assertEqual(self.source.read_bytes(), original)
                self.assertFalse(list(self.scratch.iterdir()))
        self.assertEqual(len(list(self.destination.glob('*/manifest.json'))), int(not failure))

    def test_valid(self):
        self.verify_both()

    def test_reject_shared_scratch(self):
        self.scratch.chmod(0o750)
        with self.assertRaisesRegex(ValueError, 'mode 0700'):
            retirement.verify_read_only_database(self.source, self.config)
        self.assertFalse(list(self.scratch.iterdir()))

    def test_check_violation(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("PRAGMA ignore_check_constraints=ON; UPDATE child SET x='x';")
        self.verify_both('integrity check failed')

    def test_foreign_key_violation(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript('PRAGMA foreign_keys=OFF; DELETE FROM parent;')
        self.verify_both('foreign key check failed')
