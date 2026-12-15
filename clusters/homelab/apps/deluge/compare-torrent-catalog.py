#!/usr/bin/env python3
"""Compare torrent metadata in a Deluge archive with a restored config safely."""

import argparse
import gzip
import hashlib
import re
import tarfile
import zlib
from pathlib import Path, PurePosixPath


MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 10_000
MAX_TORRENT_BYTES = 64 * 1024 * 1024
TORRENT_ID = re.compile(r"[0-9a-fA-F]{40}\Z")


def digest_stream(stream, size):
    if not 0 < size <= MAX_TORRENT_BYTES:
        raise ValueError("invalid torrent length")
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        chunk = stream.read(min(remaining, 1024 * 1024))
        if not chunk:
            raise ValueError("incomplete torrent metadata")
        digest.update(chunk)
        remaining -= len(chunk)
    if stream.read(1):
        raise ValueError("torrent metadata grew during comparison")
    return digest.digest()


class BoundedTar:
    """Bound decompression including padding and extended headers."""

    def __init__(self, source):
        self.source = source
        self.remaining = MAX_ARCHIVE_BYTES + 2 * MAX_MEMBERS * 512 + 10240

    def read(self, size):
        chunk = self.source.read(min(size, self.remaining + 1))
        self.remaining -= len(chunk)
        if self.remaining < 0:
            raise ValueError("archive exceeds the expanded size limit")
        return chunk


def archive_catalog(path):
    """Read only bounded regular `state/<infohash>.torrent` files."""
    torrents = {}
    total = 0
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe archive")
    seen = set()
    with gzip.open(path, "rb") as source, tarfile.open(fileobj=BoundedTar(source), mode="r|") as archive:
        for index, member in enumerate(archive):
            if index >= MAX_MEMBERS:
                raise ValueError("archive has too many members")
            name = PurePosixPath(member.name)
            if name in seen or name.is_absolute() or ".." in name.parts:
                raise ValueError("archive contains an unsafe path")
            seen.add(name)
            if not (member.isfile() or member.isdir()) or member.issparse():
                raise ValueError("archive contains a link or special file")
            if member.size < 0:
                raise ValueError("archive contains an invalid member size")
            total += member.size
            if total > MAX_ARCHIVE_BYTES:
                raise ValueError("archive exceeds the expanded size limit")
            if (len(name.parts) == 2 and name.parts[0] == "state"
                    and name.name.endswith(".torrent")):
                identity = name.name[:-len(".torrent")].lower()
                if not TORRENT_ID.fullmatch(identity):
                    raise ValueError("archive has an invalid torrent identity")
                if identity in torrents or member.size > MAX_TORRENT_BYTES:
                    raise ValueError("archive has duplicate or oversized torrent metadata")
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError("archive torrent metadata is unreadable")
                torrents[identity] = digest_stream(stream, member.size)
    if not torrents:
        raise ValueError("archive contains no torrent metadata")
    return torrents


def restored_catalog(root):
    state = root / "state"
    if root.is_symlink() or state.is_symlink() or not state.is_dir():
        raise ValueError("restored config has no safe state directory")
    torrents = {}
    total = 0
    for index, path in enumerate(state.iterdir()):
        if index >= MAX_MEMBERS or path.is_symlink():
            raise ValueError("unsafe or oversized state directory")
        if not path.name.endswith(".torrent"):
            continue
        identity = path.stem.lower()
        if not TORRENT_ID.fullmatch(identity) or not path.is_file():
            raise ValueError("restored config has unsafe torrent metadata")
        size = path.stat().st_size
        total += size
        if identity in torrents or total > MAX_ARCHIVE_BYTES:
            raise ValueError("restored config has duplicate or oversized metadata")
        with path.open("rb") as source:
            torrents[identity] = digest_stream(source, size)
    if not torrents:
        raise ValueError("restored config contains no torrent metadata")
    return torrents


def compare(archive, restored):
    original = archive_catalog(archive)
    recovered = restored_catalog(restored)
    if original != recovered:
        raise ValueError("torrent identities or metadata content differ")
    # Stable, non-identifying aggregate receipt; never print identities or paths.
    aggregate = hashlib.sha256()
    for identity in sorted(original):
        aggregate.update(identity.encode("ascii"))
        aggregate.update(original[identity])
    return len(original), aggregate.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("restored_config", type=Path)
    args = parser.parse_args(argv)
    try:
        count, digest = compare(args.archive, args.restored_config)
    except (OSError, tarfile.TarError, EOFError, ValueError, zlib.error):
        raise SystemExit("Deluge torrent catalog comparison failed") from None
    print(f"Matched {count} torrent metadata entries, aggregate sha256 {digest}")


if __name__ == "__main__":
    main()
