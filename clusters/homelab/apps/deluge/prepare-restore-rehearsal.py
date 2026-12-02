#!/usr/bin/env python3
"""Restore today's Deluge backup into private NAS scratch space."""

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile


MAX_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 10_000


def latest_archive(archive_dir, today):
    archives = sorted(path for path in archive_dir.glob(f"{today}T*.tar.gz")
                      if re.fullmatch(r"[0-9]{8}T[0-9]{6}Z\.tar\.gz", path.name))
    if not archives or archives[-1].is_symlink() or not archives[-1].is_file():
        raise ValueError("today's completed backup is unavailable")
    return archives[-1]


def prepare(archive_path, scratch):
    destination = scratch / "config"
    if destination.is_symlink():
        raise ValueError("unexpected rehearsal path")
    if destination.exists():
        shutil.rmtree(destination)
    with tempfile.TemporaryDirectory(prefix=".restore-", dir=scratch) as staging:
        target = Path(staging) / "config"
        target.mkdir(mode=0o700)
        remaining = MAX_BYTES
        seen = set()
        with tarfile.open(archive_path, "r:gz") as archive:
            for entry in archive:
                path = Path(entry.name)
                if (path.is_absolute() or ".." in path.parts
                        or not (entry.isdir() or entry.isfile())
                        or path in seen or len(seen) >= MAX_MEMBERS or not 0 <= entry.size <= remaining):
                    raise ValueError("unsafe or oversized config archive")
                seen.add(path)
                remaining -= entry.size
                archive.extract(entry, target, filter="data")
        for name in ("core.conf", "auth", "state/torrents.state", "state/torrents.fastresume"):
            required = target / name
            if not required.is_file() or not required.stat().st_size:
                raise ValueError("incomplete Deluge config")
        count = sum(path.is_file() for path in (target / "state").glob("*.torrent"))
        (target / ".rehearsal-torrent-count").write_text(f"{count}\n", encoding="ascii")
        target.chmod(0o700)
        target.rename(destination)


def main():
    os.umask(0o077)
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    try:
        prepare(latest_archive(Path("/backup/local-backups"), today), Path("/scratch"))
    except (OSError, ValueError, EOFError, tarfile.TarError):
        raise SystemExit("Deluge restore rehearsal could not prepare the verified backup") from None


if __name__ == "__main__":
    main()
