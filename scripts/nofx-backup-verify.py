"""Verify a stopped NOFX data tree against an independently restored copy.

This is a read-only verifier. It does not capture, copy, archive, restore, or
delete workload data. Operators must fence and stop writers before invoking it.
"""

import argparse
import hashlib
import json
import os
import stat
import sys
from contextlib import closing
from itertools import chain
from pathlib import Path


class VerificationError(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _file_digest(path, before):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
                    or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)):
                raise VerificationError("unsafe-tree")
            digest = hashlib.sha256()
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
            after = os.fstat(stream.fileno())
            identity_before = (opened.st_dev, opened.st_ino, opened.st_size,
                               opened.st_mtime_ns, stat.S_IMODE(opened.st_mode))
            identity_after = (after.st_dev, after.st_ino, after.st_size,
                              after.st_mtime_ns, stat.S_IMODE(after.st_mode))
            if identity_before != identity_after:
                raise VerificationError("unstable-tree")
            return digest.hexdigest(), opened.st_size, stat.S_IMODE(opened.st_mode)
    except OSError:
        raise VerificationError("inspection-failed") from None


def _tree(root):
    root = Path(os.path.abspath(root))
    try:
        root_info = root.lstat()
        if not stat.S_ISDIR(root_info.st_mode):
            raise VerificationError("unsafe-tree")
        root_real = root.resolve(strict=True)
        directories = {".": stat.S_IMODE(root_info.st_mode)}
        files = {}
        pending = [(root, ".")]
        while pending:
            directory, relative = pending.pop()
            try:
                before_dir = directory.stat(follow_symlinks=False)
                with os.scandir(directory) as scan:
                    entries = list(scan)
                for entry in entries:
                    rel = entry.name if relative == "." else f"{relative}/{entry.name}"
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode):
                        raise VerificationError("unsafe-tree")
                    if stat.S_ISDIR(info.st_mode):
                        directories[rel] = stat.S_IMODE(info.st_mode)
                        pending.append((Path(entry.path), rel))
                    elif stat.S_ISREG(info.st_mode):
                        if info.st_nlink != 1:
                            raise VerificationError("unsafe-tree")
                        digest, size, mode = _file_digest(entry.path, info)
                        files[rel] = (digest, size, mode)
                    else:
                        raise VerificationError("unsafe-tree")
                after_dir = directory.stat(follow_symlinks=False)
                if ((before_dir.st_dev, before_dir.st_ino, before_dir.st_mtime_ns,
                     stat.S_IMODE(before_dir.st_mode)) !=
                    (after_dir.st_dev, after_dir.st_ino, after_dir.st_mtime_ns,
                     stat.S_IMODE(after_dir.st_mode))):
                    raise VerificationError("unstable-tree")
            except OSError:
                raise VerificationError("inspection-failed") from None

        # Refuse lingering simulation locks and SQLite journals, even when empty.
        if any(path.startswith("backtests/") and path.endswith("/lock")
               for path in chain(directories, files)):
            raise VerificationError("backtest-lock-present")
        if any(name in directories or name in files
               for name in ("data.db-journal", "data.db-wal", "data.db-shm")):
            raise VerificationError("database-sidecar-present")
        if "data.db" not in files:
            raise VerificationError("database-missing")
        return root_real, directories, files
    except OSError:
        raise VerificationError("inspection-failed") from None


def _database_state(root):
    import sqlite3

    db = root / "data.db"
    try:
        # A read-only SQLite connection can still create -wal and -shm.
        # Reject WAL before SQLite opens either stopped copy.
        with db.open("rb") as stream:
            header = stream.read(20)
        if len(header) != 20 or header[:16] != b"SQLite format 3\x00":
            raise VerificationError("database-invalid")
        if header[18:20] != b"\x01\x01":
            raise VerificationError("database-journal-mode")
        uri = db.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=5)) as connection:
            connection.execute("PRAGMA query_only=ON")
            journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
            if str(journal_mode).lower() != "delete":
                raise VerificationError("database-journal-mode")

            integrity_rows = connection.execute("PRAGMA integrity_check")
            integrity_count = 0
            for (result,) in integrity_rows:
                integrity_count += 1
                if result != "ok":
                    raise VerificationError("database-integrity")
            if integrity_count != 1:
                raise VerificationError("database-integrity")

            running = connection.execute(
                "SELECT EXISTS(SELECT 1 FROM traders WHERE COALESCE(is_running, 1) <> 0)"
            ).fetchone()[0]
            active_runs = connection.execute(
                "SELECT EXISTS(SELECT 1 FROM backtest_runs WHERE state IN ('running', 'paused'))"
            ).fetchone()[0]
            if running:
                raise VerificationError("running-trader")
            if active_runs:
                raise VerificationError("active-or-paused-backtest")
            return int(running), int(active_runs)
    except (OSError, sqlite3.Error, TypeError, ValueError):
        raise VerificationError("database-invalid") from None


def verify(source_tree, restore_tree):
    """Verify exact content/mode equality and stopped, consistent SQLite state."""
    source = Path(os.path.abspath(source_tree))
    restored = Path(os.path.abspath(restore_tree))
    try:
        source_info = source.lstat()
        restore_info = restored.lstat()
        if not stat.S_ISDIR(source_info.st_mode) or not stat.S_ISDIR(restore_info.st_mode):
            raise VerificationError("unsafe-tree")
        source_real = source.resolve(strict=True)
        restore_real = restored.resolve(strict=True)
        if (os.path.samestat(source_info, restore_info) or source_real in restore_real.parents
                or restore_real in source_real.parents):
            raise VerificationError("roots-not-independent")
    except OSError:
        raise VerificationError("inspection-failed") from None

    source_root, source_dirs, source_files = _tree(source)
    restore_root, restore_dirs, restore_files = _tree(restored)
    if source_root == restore_root or source_root in restore_root.parents or restore_root in source_root.parents:
        raise VerificationError("roots-not-independent")

    try:
        if (source / "data.db").samefile(restored / "data.db"):
            raise VerificationError("roots-not-independent")
    except OSError:
        raise VerificationError("inspection-failed") from None
    source_state = _database_state(source)
    restore_state = _database_state(restored)
    if source_state != restore_state:
        raise VerificationError("database-state-differs")
    if source_dirs != restore_dirs or source_files != restore_files:
        raise VerificationError("trees-differ")

    if (_tree(source) != (source_root, source_dirs, source_files)
            or _tree(restored) != (restore_root, restore_dirs, restore_files)):
        raise VerificationError("unstable-tree")

    return {
        "status": "verified",
        "files": len(source_files),
        "directories": len(source_dirs) - 1,
        "databaseIntegrity": "ok",
        "journalMode": "delete",
        "runningTraders": 0,
        "activeOrPausedBacktests": 0,
        "treesEqual": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_tree", type=Path, help="stopped source-volume copy")
    parser.add_argument("restore_tree", type=Path, help="independent isolated restore")
    args = parser.parse_args(argv)
    try:
        result = verify(args.source_tree, args.restore_tree)
    except VerificationError as error:
        print(json.dumps({"status": "rejected", "reason": error.reason}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
