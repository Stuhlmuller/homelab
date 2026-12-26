#!/usr/bin/env python3
"""Restore today's Deluge backup into private NAS scratch space."""

import argparse
import hashlib
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import stat
import tarfile
import tempfile


MAX_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 10_000
ARCHIVE_NAME = re.compile(r"[0-9]{8}T[0-9]{6}Z\.tar\.gz")


def require_nfs41_mount(mountinfo, mountpoint="/scratch", *, readonly=False):
    matches = []
    for line in mountinfo.splitlines():
        before, separator, after = line.partition(" - ")
        if not separator:
            raise ValueError("invalid mountinfo record")
        left, right = before.split(), after.split()
        if len(left) < 6 or len(right) < 3:
            raise ValueError("incomplete mountinfo record")
        path = re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), left[4])
        if path.startswith(mountpoint + "/"):
            raise ValueError("unexpected mount below NFSv4.1 restore target")
        if path != mountpoint:
            continue
        mount_options = left[5].split(",")
        super_options = right[2].split(",")
        values = {}
        flags = set()
        for option in mount_options + super_options:
            if "=" in option:
                key, value = option.split("=", 1)
                if key in values:
                    raise ValueError("ambiguous NFSv4.1 mount option")
                values[key] = value
            else:
                flags.add(option)
        versions = [key for key in ("vers", "nfsvers") if key in values]
        # A read-only bind can have a writable NFS superblock.
        access = (("ro" in mount_options and "rw" not in mount_options) if readonly else
                  ("rw" in mount_options and "rw" in super_options and "ro" not in flags))
        if (right[0] not in ("nfs", "nfs4") or len(versions) != 1
                or values[versions[0]] != "4.1" or "hard" not in flags
                or not access or "nolock" in flags
                or any(flag.startswith("soft") for flag in flags)
                or values.get("local_lock") != "none"):
            raise ValueError(f"unexpected access or NFSv4.1 options on {mountpoint}")
        matches.append(path)
    if len(matches) != 1:
        raise ValueError("restore target must have exactly one NFS mount")


def latest_archive(archive_dir, today):
    archives = sorted(path for path in archive_dir.glob(f"{today}T*.tar.gz")
                      if ARCHIVE_NAME.fullmatch(path.name))
    if not archives or archives[-1].is_symlink() or not archives[-1].is_file():
        raise ValueError("today's completed backup is unavailable")
    return archives[-1]


def prepare(archive_path, scratch, *, fresh=False, expected_digest=None):
    # Open once so a renamed archive cannot replace the verified input.
    fd = os.open(archive_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("backup is not a regular file")
        if expected_digest is not None:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected_digest:
                raise ValueError("backup checksum does not match the reviewed archive")
            source.seek(0)
        restore(source, scratch, fresh=fresh)


def restore(source, scratch, *, fresh):
    destination = scratch / "config"
    if destination.is_symlink():
        raise ValueError("unexpected rehearsal path")
    started = scratch / ".rehearsal-started"
    if fresh:
        require_empty_scratch(scratch)
        # Exclusive across operator retries. Preserve the marker even on failure.
        started.mkdir(mode=0o700)
    elif started.exists() or started.is_symlink():
        raise ValueError("operator rehearsal scratch is reserved")
    previous = scratch / ".previous"
    if previous.exists() or previous.is_symlink():
        raise ValueError("unresolved earlier restore")
    with tempfile.TemporaryDirectory(prefix=".restore-", dir=scratch) as staging:
        target = Path(staging) / "config"
        target.mkdir(mode=0o700)
        remaining = MAX_BYTES
        seen = set()
        with tarfile.open(fileobj=source, mode="r:gz") as archive:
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
        # Keep the previous rehearsal until the replacement passes validation.
        replacing = destination.exists() or destination.is_symlink()
        if replacing:
            marker = destination / ".rehearsal-torrent-count"
            if (fresh or destination.is_symlink() or marker.is_symlink() or not marker.is_file()
                    or not re.fullmatch(rb"[0-9]{1,5}\n", marker.read_bytes())):
                raise ValueError("unexpected data in restore destination")
            destination.rename(previous)
        target.rename(destination)
        if replacing:
            shutil.rmtree(previous)


def require_empty_scratch(scratch):
    if scratch.is_symlink() or not scratch.is_dir():
        raise ValueError("NFSv4.1 restore scratch is not a directory")
    if next(scratch.iterdir(), None) is not None:
        raise ValueError("NFSv4.1 restore scratch is not empty; existing data was preserved")


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-nfs41", action="store_true",
                        help="require fresh, empty NFSv4.1 scratch for a one-time rehearsal")
    parser.add_argument("--archive-name", help="exact completed backup filename")
    parser.add_argument("--archive-sha256", help="SHA-256 of the selected offline backup")
    args = parser.parse_args(argv)
    if args.archive_name is not None or args.archive_sha256 is not None:
        if (not args.require_nfs41 or not ARCHIVE_NAME.fullmatch(args.archive_name or "")
                or not re.fullmatch(r"[0-9a-f]{64}", args.archive_sha256 or "")):
            parser.error("an exact archive name and SHA-256 must both accompany --require-nfs41")
    return args


def main(argv=None):
    args = parse_args(argv)
    os.umask(0o077)
    try:
        mounts = Path("/proc/self/mountinfo").read_text(encoding="utf-8")
        require_nfs41_mount(mounts)
        require_nfs41_mount(mounts, "/backup", readonly=True)
        if args.require_nfs41:
            require_empty_scratch(Path("/scratch"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"NFSv4.1 Deluge restore rehearsal refused: {error}") from None
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    try:
        archive_dir = Path("/backup/local-backups")
        archive_path = archive_dir / args.archive_name if args.archive_name else latest_archive(archive_dir, today)
        prepare(archive_path, Path("/scratch"), fresh=args.require_nfs41,
                expected_digest=args.archive_sha256)
    except (OSError, ValueError, EOFError, tarfile.TarError):
        raise SystemExit("Deluge restore rehearsal could not prepare the verified backup") from None


if __name__ == "__main__":
    main()
