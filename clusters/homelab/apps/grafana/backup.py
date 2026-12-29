"""Capture Grafana locally and publish only a verified QNAP round trip."""

import hashlib
import os
import resource
import shutil
import socket
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SCRATCH = Path("/scratch/grafana.db")
BACKUPS = Path("/backups")


def check_sockets():
    for fd in Path("/proc/self/fd").iterdir():
        if fd.is_socket():
            raise RuntimeError("inherited socket")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM):
        pass
    for family in (socket.AF_INET, socket.AF_INET6):
        for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
            try:
                with socket.socket(family, kind):
                    raise RuntimeError("IP socket allowed")
            except PermissionError:
                pass


def check_mount():
    mounts = [line.split() for line in Path("/proc/mounts").read_text().splitlines()]
    mount, = [row for row in mounts if row[1] == str(BACKUPS)]
    required = {"rw", "vers=4.1", "hard", "local_lock=none"}
    if mount[2] != "nfs4" or not required.issubset(mount[3].split(",")):
        raise RuntimeError("unexpected backup mount")


def capture(source, target):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
        with closing(sqlite3.connect(target)) as writer:
            reader.backup(writer, pages=256, sleep=0.05)
            writer.execute("PRAGMA journal_mode=DELETE")


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().encode("ascii")


def verify(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("SQLite integrity failure")
        dashboards = db.execute(
            "SELECT DISTINCT name FROM resource WHERE resource='dashboards' "
            "AND name IN ('main-survival','delivery-syncs') "
            "AND json_array_length(value,'$.spec.panels') > 0"
        ).fetchall()
        if len(dashboards) != 2 or not db.execute(
            "SELECT 1 FROM data_source WHERE lower(name) LIKE '%devlake%'"
        ).fetchone():
            raise RuntimeError("missing Grafana recovery data")


def publish(snapshot, destination):
    expected = checksum(snapshot)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".pending-") as staging:
        pending = Path(staging) / "grafana.zip"
        with pending.open("xb") as stream:
            with ZipFile(stream, "w", ZIP_DEFLATED, compresslevel=1) as archive:
                archive.write(snapshot, "grafana.db")
                archive.comment = expected
            stream.flush()
            os.fsync(stream.fileno())
        # Reuse the same scratch file for readback. The live database is not mounted here.
        snapshot.unlink()
        with ZipFile(pending) as archive:
            with archive.open("grafana.db") as source, snapshot.open("xb") as output:
                shutil.copyfileobj(source, output)
            if archive.comment != expected or checksum(snapshot) != expected:
                raise RuntimeError("QNAP readback mismatch")
        verify(snapshot)
        os.replace(pending, destination)


if __name__ == "__main__":
    os.umask(0o077)
    check_sockets()
    if sys.argv[1:] == ["capture"]:
        # Disk-backed emptyDir quotas are checked asynchronously by kubelet.
        maximum = 256 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (maximum, maximum))
        capture(Path("/source/grafana.db"), SCRATCH)
    elif sys.argv[1:] == ["publish"]:
        try:
            check_mount()
            weekday = datetime.now(timezone.utc).isoweekday()
            publish(SCRATCH, BACKUPS / f"grafana-day-{weekday}.zip")
        finally:
            SCRATCH.unlink(missing_ok=True)
        print("Verified QNAP readback, SHA-256, SQLite integrity, dashboards and datasource")
    else:
        raise SystemExit("expected capture or publish")
