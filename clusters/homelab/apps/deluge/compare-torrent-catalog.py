#!/usr/bin/env python3
"""Compare Deluge torrent metadata or verify completed v1 payload pieces."""

import argparse
from contextlib import closing, contextmanager, ExitStack
import gzip
import hashlib
import os
import re
import stat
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


def archive_catalog(path, *, selected=None):
    """Read only bounded regular `state/<infohash>.torrent` files."""
    torrents = {}
    total = 0
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe archive")
    seen = set()
    identities = set()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with (
        os.fdopen(fd, "rb") as compressed,
        gzip.GzipFile(fileobj=compressed) as source,
        tarfile.open(fileobj=BoundedTar(source), mode="r|") as archive,
    ):
        if not stat.S_ISREG(os.fstat(compressed.fileno()).st_mode):
            raise ValueError("unsafe archive")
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
                if identity in identities or not 0 < member.size <= MAX_TORRENT_BYTES:
                    raise ValueError("archive has duplicate or oversized torrent metadata")
                identities.add(identity)
                if selected is not None and identity != selected:
                    continue
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError("archive torrent metadata is unreadable")
                if selected is None:
                    torrents[identity] = digest_stream(stream, member.size)
                else:
                    raw = stream.read(member.size)
                    if len(raw) != member.size:
                        raise ValueError("incomplete torrent metadata")
                    torrents[identity] = raw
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


def decode_metainfo(data):
    """Parse bounded bencode and keep the exact bytes of the top-level info dictionary."""
    offset = nodes = 0
    info_range = None

    def parse(depth):
        nonlocal offset, nodes, info_range
        nodes += 1
        if depth > 32 or nodes > 10 * MAX_MEMBERS or offset >= len(data):
            raise ValueError("invalid or oversized metainfo structure")
        marker = data[offset:offset + 1]
        if marker in (b"d", b"l"):
            offset += 1
            result = {} if marker == b"d" else []
            previous = None
            while data[offset:offset + 1] != b"e":
                if marker == b"l":
                    result.append(parse(depth + 1))
                    continue
                key = parse(depth + 1)
                if not isinstance(key, bytes) or (previous is not None and key <= previous):
                    raise ValueError("noncanonical metainfo dictionary")
                previous = key
                start = offset
                result[key] = parse(depth + 1)
                if depth == 0 and key == b"info":
                    info_range = (start, offset)
            offset += 1
            return result
        if marker == b"i":
            end = data.find(b"e", offset + 1, offset + 23)
            if end < 0:
                raise ValueError("invalid metainfo integer")
            value = data[offset + 1:end]
            if not re.fullmatch(rb"0|-?[1-9][0-9]*", value):
                raise ValueError("invalid metainfo integer")
            offset = end + 1
            return int(value)
        colon = data.find(b":", offset, offset + 12)
        if colon < 0 or not re.fullmatch(rb"0|[1-9][0-9]*", data[offset:colon]):
            raise ValueError("invalid metainfo string length")
        offset = colon + 1 + int(data[offset:colon])
        if offset > len(data):
            raise ValueError("truncated metainfo string")
        return data[colon + 1:offset]

    document = parse(0)
    if offset != len(data) or info_range is None or not isinstance(document[b"info"], dict):
        raise ValueError("invalid torrent metainfo")
    start, end = info_range
    return document[b"info"], memoryview(data)[start:end]


def path_component(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 255:
        raise ValueError("invalid torrent path component")
    name = raw.decode("utf-8")
    if name in (".", "..") or "/" in name or "\\" in name or any(ord(char) < 32 for char in name):
        raise ValueError("unsafe torrent path component")
    return name


def sha1(data=b""):
    # SHA-1 is the hash specified by the BitTorrent v1 format.
    return hashlib.sha1(data, usedforsecurity=False)


def v1_layout(identity, data):
    info, raw_info = decode_metainfo(data)
    if sha1(raw_info).hexdigest() != identity:
        raise ValueError("torrent info hash does not match the selected identity")
    if b"meta version" in info or b"file tree" in info:
        raise ValueError("only v1 torrents are supported")
    piece_length, pieces = info.get(b"piece length"), info.get(b"pieces")
    if (type(piece_length) is not int or not 0 < piece_length <= MAX_TORRENT_BYTES
            or not isinstance(pieces, bytes)):
        raise ValueError("invalid v1 pieces")
    if info.get(b"name.utf-8", info.get(b"name")) != info.get(b"name"):
        raise ValueError("ambiguous torrent root name")
    root = path_component(info.get(b"name"))
    if (b"length" in info) == (b"files" in info):
        raise ValueError("ambiguous torrent file layout")
    files = info.get(b"files", [{b"length": info.get(b"length"), b"path": []}])
    if not isinstance(files, list) or not 0 < len(files) <= MAX_MEMBERS:
        raise ValueError("invalid torrent file list")
    if b"symlink path" in info or info.get(b"attr", b"") not in (b"", b"x", b"h", b"xh", b"hx"):
        raise ValueError("unsupported torrent root attributes")
    layout = []
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("invalid torrent file")
        path, size = item.get(b"path"), item.get(b"length")
        if (not isinstance(path, list) or len(path) > 64 or (b"files" in info and not path)
                or item.get(b"path.utf-8", path) != path or type(size) is not int or size < 0
                or b"symlink path" in item or item.get(b"attr", b"") not in (b"", b"x", b"h", b"xh", b"hx")):
            raise ValueError("unsupported or ambiguous torrent file")
        layout.append(((root, *(path_component(part) for part in path)), size))
    paths = {path for path, _ in layout}
    if len(paths) != len(layout) or any(path[:i] in paths for path in paths for i in range(1, len(path))):
        raise ValueError("torrent paths overlap")
    total = sum(size for _, size in layout)
    if total == 0 or len(pieces) != 20 * ((total + piece_length - 1) // piece_length):
        raise ValueError("piece hashes do not cover exactly the declared payload")
    return layout, piece_length, pieces, total


def require_read_only(fd):
    if not os.fstatvfs(fd).f_flag & os.ST_RDONLY:
        raise ValueError("payload must be on a read-only mount")


def file_version(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@contextmanager
def payload_directory(parent, part):
    fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def payload_chunks(root_fd, path, size):
    with ExitStack() as directories:
        directory = root_fd
        for part in path[:-1]:
            directory = directories.enter_context(payload_directory(directory, part))
        before = os.stat(path[-1], dir_fd=directory, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_size != size:
            raise ValueError("unexpected payload type or size")
        fd = os.open(path[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as source:
            require_read_only(source.fileno())
            if file_version(os.fstat(source.fileno())) != file_version(before):
                raise ValueError("payload changed before verification")
            remaining = size
            while remaining:
                chunk = source.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError("incomplete payload")
                remaining -= len(chunk)
                yield chunk
            after = os.stat(path[-1], dir_fd=directory, follow_symlinks=False)
            if file_version(after) != file_version(before):
                raise ValueError("payload changed during verification")


def check_pieces(root_fd, layout, piece_length, pieces):
    expected = iter(pieces[index:index + 20] for index in range(0, len(pieces), 20))
    digest, filled = sha1(), 0
    for path, size in layout:
        with closing(payload_chunks(root_fd, path, size)) as chunks:
            for chunk in chunks:
                data = memoryview(chunk)
                while data:
                    size = min(len(data), piece_length - filled)
                    digest.update(data[:size])
                    data = data[size:]
                    filled += size
                    if filled == piece_length:
                        if digest.digest() != next(expected):
                            raise ValueError("torrent piece hash differs")
                        digest, filled = sha1(), 0
    if filled and digest.digest() != next(expected):
        raise ValueError("final torrent piece hash differs")


def verify_payload(archive, root, identity, max_bytes):
    if not TORRENT_ID.fullmatch(identity) or max_bytes < 1:
        raise ValueError("invalid torrent identity or read limit")
    identity = identity.lower()
    selected = archive_catalog(archive, selected=identity)
    layout, piece_length, pieces, total = v1_layout(identity, selected[identity])
    if total > max_bytes:
        raise ValueError("torrent exceeds the payload read limit")
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        require_read_only(root_fd)
        check_pieces(root_fd, layout, piece_length, pieces)
    finally:
        os.close(root_fd)
    return len(layout), total, len(pieces) // 20


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("root", type=Path, help="restored config or read-only payload root")
    parser.add_argument("--torrent-id", help="verify one selected v1 torrent's payload")
    parser.add_argument("--max-bytes", type=int, help="maximum payload bytes to read")
    args = parser.parse_args(argv)
    if (args.torrent_id is None) != (args.max_bytes is None):
        parser.error("--torrent-id and --max-bytes must be supplied together")
    if args.torrent_id is not None:
        try:
            files, size, pieces = verify_payload(args.archive, args.root, args.torrent_id, args.max_bytes)
        except (OSError, tarfile.TarError, EOFError, ValueError, zlib.error):
            raise SystemExit("Deluge v1 payload verification failed") from None
        print(f"Verified {pieces} pieces across {files} files, {size} bytes")
        return
    try:
        count, digest = compare(args.archive, args.root)
    except (OSError, tarfile.TarError, EOFError, ValueError, zlib.error):
        raise SystemExit("Deluge torrent catalog comparison failed") from None
    print(f"Matched {count} torrent metadata entries, aggregate sha256 {digest}")


if __name__ == "__main__":
    main()
