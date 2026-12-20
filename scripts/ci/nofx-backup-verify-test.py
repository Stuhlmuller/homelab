#!/usr/bin/env python3
"""Synthetic, offline tests for stopped NOFX backup/restore verification."""

import importlib.util
import json
import os
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("nofx_backup_verify", ROOT / "scripts/nofx-backup-verify.py")
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)


def make_tree(path, traders=(0,), runs=("complete",), journal_mode="DELETE"):
    path.mkdir(parents=True)
    os.chmod(path, 0o700)
    (path / "backtests").mkdir()
    os.chmod(path / "backtests", 0o700)
    (path / "backtests" / "history.json").write_text('{"result":"synthetic"}\n')
    os.chmod(path / "backtests" / "history.json", 0o600)
    (path / "data").mkdir()
    os.chmod(path / "data", 0o700)
    (path / "data" / "run.log").write_text("synthetic fixture\n")
    os.chmod(path / "data" / "run.log", 0o600)
    with closing(sqlite3.connect(path / "data.db")) as db:
        db.execute(f"PRAGMA journal_mode={journal_mode}")
        db.executescript(
            "CREATE TABLE traders(is_running INTEGER);"
            "CREATE TABLE backtest_runs(state TEXT);"
        )
        db.executemany("INSERT INTO traders(is_running) VALUES(?)", ((value,) for value in traders))
        db.executemany("INSERT INTO backtest_runs(state) VALUES(?)", ((value,) for value in runs))
        db.commit()
    os.chmod(path / "data.db", 0o600)


class BackupVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        template_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(template_dir.cleanup)
        cls.template = Path(template_dir.name) / "stopped-backup"
        make_tree(cls.template)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "stopped-source"
        self.restore = self.root / "isolated-restore"
        shutil.copytree(self.template, self.source)
        shutil.copytree(self.template, self.restore)

    def tearDown(self):
        self.temp.cleanup()

    def reject(self, reason, source=None, restore=None):
        with self.assertRaises(VERIFY.VerificationError) as error:
            VERIFY.verify(source or self.source, restore or self.restore)
        self.assertEqual(error.exception.reason, reason)

    def test_exact_independent_stopped_restore_passes(self):
        result = VERIFY.verify(self.source, self.restore)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["files"], 3)
        self.assertEqual(result["directories"], 2)
        self.assertEqual(result["databaseIntegrity"], "ok")
        self.assertTrue(result["treesEqual"])

    def test_live_trader_or_unknown_running_flag_blocks(self):
        for state in (1, None):
            with self.subTest(state=state):
                make_tree(self.root / f"running-{state}", traders=(state,))
                self.reject("running-trader", source=self.root / f"running-{state}")

    def test_running_and_paused_backtests_block(self):
        for state in ("running", "paused"):
            with self.subTest(state=state):
                make_tree(self.root / f"active-{state}", runs=(state,))
                self.reject("active-or-paused-backtest", source=self.root / f"active-{state}")

    def test_any_backtest_lock_blocks(self):
        (self.source / "backtests" / "lock").write_text("synthetic lock marker")
        self.reject("backtest-lock-present")

    def test_database_journal_sidecars_block_even_when_empty(self):
        for suffix in ("-journal", "-wal", "-shm"):
            with self.subTest(suffix=suffix):
                sidecar = self.source / f"data.db{suffix}"
                sidecar.write_bytes(b"")
                self.reject("database-sidecar-present")
                sidecar.unlink()

    def test_non_delete_journal_mode_blocks(self):
        with closing(sqlite3.connect(self.source / "data.db")) as db:
            db.execute("PRAGMA journal_mode=WAL")
        before = set(self.source.iterdir())
        self.reject("database-journal-mode")
        self.assertEqual(set(self.source.iterdir()), before)

    def test_alias_mount_must_not_count_as_a_restore(self):
        with unittest.mock.patch.object(Path, "samefile", return_value=True):
            self.reject("roots-not-independent")

    def test_changes_during_database_verification_fail(self):
        check = VERIFY._database_state

        def mutate(tree):
            result = check(tree)
            if tree == self.restore:
                (self.source / "late-write").write_bytes(b"synthetic")
            return result

        with unittest.mock.patch.object(VERIFY, "_database_state", side_effect=mutate):
            self.reject("unstable-tree")

    def test_corrupt_or_incomplete_database_blocks(self):
        db_path = self.source / "data.db"
        db_path.write_bytes(b"not a sqlite database")
        self.reject("database-invalid")

    def test_missing_required_database_table_blocks(self):
        (self.source / "data.db").write_bytes(b"")
        with closing(sqlite3.connect(self.source / "data.db")) as db:
            db.execute("CREATE TABLE unrelated(value INTEGER)")
            db.commit()
        self.reject("database-invalid")

    def test_tree_content_file_set_and_modes_must_match(self):
        (self.restore / "data" / "run.log").write_text("different\n")
        self.reject("trees-differ")
        (self.restore / "data" / "run.log").write_text("synthetic fixture\n")
        (self.restore / "data" / "extra").write_text("partial copy\n")
        self.reject("trees-differ")
        (self.restore / "data" / "extra").unlink()
        (self.restore / "data" / "run.log").chmod(0o400)
        self.reject("trees-differ")

    def test_symlinks_are_rejected_in_either_tree(self):
        (self.source / "escape").symlink_to(self.root, target_is_directory=True)
        self.reject("unsafe-tree")
        (self.source / "escape").unlink()
        (self.restore / "escape").symlink_to(self.source / "data.db")
        self.reject("unsafe-tree")

    def test_special_files_and_hardlinks_are_rejected(self):
        if hasattr(os, "mkfifo"):
            os.mkfifo(self.source / "pipe")
            self.reject("unsafe-tree")
            (self.source / "pipe").unlink()
        os.link(self.source / "data" / "run.log", self.source / "linked-log")
        self.reject("unsafe-tree")

    def test_same_or_nested_roots_are_rejected(self):
        self.reject("roots-not-independent", source=self.source, restore=self.source)
        nested = self.source / "nested"
        shutil.copytree(self.restore, nested)
        self.reject("roots-not-independent", source=self.source, restore=nested)

    def test_cli_failure_does_not_echo_paths_or_data(self):
        private_dir = self.root / "private-host-path-sentinel"
        private_dir.mkdir()
        source = private_dir / "source"
        restore = private_dir / "restore"
        make_tree(source)
        shutil.copytree(source, restore, copy_function=shutil.copy2)
        (source / "data.db").write_bytes(b"PRIVATE-DATA-SENTINEL")
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "scripts/nofx-backup-verify.py"), str(source), str(restore)],
            check=False, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "rejected")
        self.assertNotIn(str(private_dir), result.stdout + result.stderr)
        self.assertNotIn("PRIVATE-DATA-SENTINEL", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
