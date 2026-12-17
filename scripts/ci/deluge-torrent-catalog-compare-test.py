#!/usr/bin/env python3
"""Exercise safe Deluge torrent metadata comparison with synthetic inputs."""

from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPT = (Path(__file__).resolve().parents[2] /
          "clusters/homelab/apps/deluge/compare-torrent-catalog.py")
SPEC = importlib.util.spec_from_file_location("deluge_catalog_compare", SCRIPT)
COMPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARE)


class CatalogComparison(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive_path = self.root / "backup.tar.gz"
        self.restored = self.root / "restored"
        (self.restored / "state").mkdir(parents=True)
        self.entries = {
            "a" * 40: b"synthetic torrent metadata one",
            "b" * 40: b"synthetic torrent metadata two",
        }
        self.make_archive()
        self.write_restored()

    def make_archive(self, extra=None):
        with tarfile.open(self.archive_path, "w:gz") as archive:
            for identity, payload in self.entries.items():
                member = tarfile.TarInfo(f"./state/{identity}.torrent")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            if extra:
                archive.addfile(extra)

    def write_restored(self):
        for path in (self.restored / "state").glob("*.torrent"):
            path.unlink()
        for identity, payload in self.entries.items():
            (self.restored / "state" / f"{identity}.torrent").write_bytes(payload)

    def test_matches_identities_and_exact_metadata_content(self):
        count, digest = COMPARE.compare(self.archive_path, self.restored)
        self.assertEqual(count, 2)
        self.assertEqual(len(digest), 64)

    def test_refuses_changed_content_missing_or_extra_identity(self):
        (self.restored / "state" / f"{'a' * 40}.torrent").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "differ"):
            COMPARE.compare(self.archive_path, self.restored)
        self.write_restored()
        (self.restored / "state" / f"{'c' * 40}.torrent").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "differ"):
            COMPARE.compare(self.archive_path, self.restored)

    def test_refuses_archive_links_traversal_and_invalid_identity(self):
        for member in (
            self._member("state/link", tarfile.SYMTYPE, "../secret"),
            self._member("../escape", tarfile.REGTYPE),
            self._member("state/not-an-id.torrent", tarfile.REGTYPE),
        ):
            with self.subTest(member=member.name):
                self.make_archive(member)
                with self.assertRaises(ValueError):
                    COMPARE.archive_catalog(self.archive_path)

    def test_refuses_archive_symlink_and_empty_metadata(self):
        alias = self.root / "alias"
        alias.symlink_to(self.archive_path)
        with self.assertRaises(ValueError):
            COMPARE.archive_catalog(alias)
        self.entries["a" * 40] = b""
        self.make_archive()
        self.write_restored()
        with self.assertRaises(ValueError):
            COMPARE.archive_catalog(self.archive_path)
        with self.assertRaises(ValueError):
            COMPARE.restored_catalog(self.restored)

    def test_caps_member_count_and_total_metadata_on_both_sides(self):
        for limit in ("MAX_MEMBERS", "MAX_ARCHIVE_BYTES", "MAX_TORRENT_BYTES"):
            with self.subTest(limit=limit), patch.object(COMPARE, limit, 1):
                with self.assertRaises(ValueError):
                    COMPARE.archive_catalog(self.archive_path)
                with self.assertRaises(ValueError):
                    COMPARE.restored_catalog(self.restored)

    def test_rejects_missing_identity(self):
        (self.restored / "state" / f"{'a' * 40}.torrent").unlink()
        with self.assertRaisesRegex(ValueError, "differ"):
            COMPARE.compare(self.archive_path, self.restored)

    def test_refuses_restored_symlink(self):
        path = self.restored / "state" / f"{'a' * 40}.torrent"
        payload = self.root / "external"
        payload.write_bytes(b"synthetic")
        path.unlink()
        path.symlink_to(payload)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            COMPARE.restored_catalog(self.restored)

    @staticmethod
    def _member(name, kind, linkname=""):
        member = tarfile.TarInfo(name)
        member.type = kind
        member.linkname = linkname
        member.size = 0
        return member


def bencode(value):
    if isinstance(value, dict):
        return b"d" + b"".join(bencode(k) + bencode(value[k]) for k in sorted(value)) + b"e"
    if isinstance(value, list):
        return b"l" + b"".join(bencode(item) for item in value) + b"e"
    if isinstance(value, int):
        return f"i{value}e".encode()
    return str(len(value)).encode() + b":" + value


class V1Payload(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "backup.tar.gz"
        self.payload = self.root / "data"
        self.bundle = self.payload / "bundle"
        self.bundle.mkdir(parents=True)
        self.contents = [b"ab", b"", b"cdefg"]
        for name, contents in zip(("first", "empty", "last"), self.contents, strict=True):
            (self.bundle / name).write_bytes(contents)
        self.info = {
            b"name": b"bundle",
            b"piece length": 4,
            b"pieces": hashlib.sha1(b"abcd").digest() + hashlib.sha1(b"efg").digest(),
            b"files": [
                {b"path": [b"first"], b"length": 2},
                {b"path": [b"empty"], b"length": 0},
                {b"path": [b"last"], b"length": 5},
            ],
        }
        mount = patch.object(COMPARE.os, "fstatvfs", return_value=SimpleNamespace(f_flag=os.ST_RDONLY))
        self.mount = mount.start()
        self.addCleanup(mount.stop)

    def backup(self, raw_info=None, identity=None):
        raw_info = bencode(self.info) if raw_info is None else raw_info
        identity = hashlib.sha1(raw_info).hexdigest() if identity is None else identity
        data = b"d4:info" + raw_info + b"e"
        with tarfile.open(self.archive, "w:gz") as archive:
            member = tarfile.TarInfo(f"state/{identity}.torrent")
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        return identity

    def test_checks_cross_file_piece_and_final_partial_piece(self):
        identity = self.backup()
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            COMPARE.main([str(self.archive), str(self.payload), "--torrent-id", identity, "--max-bytes", "7"])
        self.assertEqual(stdout.getvalue(), "Verified 2 pieces across 3 files, 7 bytes\n")
        (self.bundle / "last").write_bytes(b"Cdefg")
        with self.assertRaisesRegex(ValueError, "piece hash differs"):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)
        (self.bundle / "last").write_bytes(b"cdefG")
        with self.assertRaisesRegex(ValueError, "final torrent piece"):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)

    def test_directory_closed_when_child_lookup_fails(self):
        root = os.open(self.payload, os.O_RDONLY | os.O_DIRECTORY)
        try:
            with self.assertRaises(FileNotFoundError):
                with COMPARE.payload_directory(root, "bundle") as directory:
                    os.stat("missing", dir_fd=directory)
            with self.assertRaises(OSError):
                os.fstat(directory)
            os.fstat(root)
        finally:
            os.close(root)

    def test_nested_walk_closes_descriptors_when_reader_stops(self):
        nested = self.bundle / "nested"
        nested.mkdir()
        (nested / "file").write_bytes(b"ok")
        original = os.open
        opened = []

        def track(*args, **kwargs):
            fd = original(*args, **kwargs)
            opened.append(fd)
            return fd

        with COMPARE.payload_directory(None, self.payload) as root:
            with patch.object(os, "open", side_effect=track):
                chunks = COMPARE.payload_chunks(root, ("bundle", "nested", "file"), 2)
                try:
                    self.assertEqual(next(chunks), b"ok")
                finally:
                    chunks.close()
            self.assertEqual(len(opened), 3)
            for fd in opened:
                with self.assertRaises(OSError):
                    os.fstat(fd)
            os.fstat(root)

    def test_single_file_layout(self):
        self.info.pop(b"files")
        self.info[b"name"] = b"one"
        self.info[b"length"] = 7
        (self.payload / "one").write_bytes(b"abcdefg")
        self.assertEqual(COMPARE.verify_payload(self.archive, self.payload, self.backup(), 7), (1, 7, 2))

    def test_rejects_wrong_identity_and_total_read_limit_before_payload_access(self):
        identifier = self.backup(identity="a" * 40)
        with self.assertRaisesRegex(ValueError, "info hash"):
            COMPARE.verify_payload(self.archive, self.payload, identifier, 7)
        identifier = self.backup()
        with patch.object(COMPARE, "payload_chunks", side_effect=AssertionError("unexpected payload read")):
            with self.assertRaisesRegex(ValueError, "read limit"):
                COMPARE.verify_payload(self.archive, self.payload, identifier, 6)

    def test_rejects_ambiguous_dictionary_layout_and_invalid_hash_count(self):
        for data in (
            b"d4:name5:first4:name4:laste",
            b"d4:name6:bundle6:lengthi07ee",
            b"e",
            bencode({**self.info, b"pieces": b"short"}),
            bencode({**self.info, b"meta version": 2}),
            bencode({**self.info, b"length": 7}),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                COMPARE.verify_payload(self.archive, self.payload, self.backup(raw_info=data), 7)

    def test_rejects_path_escapes_duplicate_and_padding_files(self):
        for path, changes in (
            ([b"..", b"escaped"], {}),
            ([b"/absolute"], {}),
            ([b"dir\\escaped"], {}),
            ([b"last"], {}),
            ([b"first"], {b"path.utf-8": [b"renamed"]}),
            ([b"first"], {b"attr": b"p"}),
            ([b"first"], {b"symlink path": [b"last"]}),
        ):
            with self.subTest(path=path, changes=changes), self.assertRaises(ValueError):
                self.info[b"files"][0] = {b"path": path, b"length": 2, **changes}
                COMPARE.verify_payload(self.archive, self.payload, self.backup(), 7)

    def test_rejects_renamed_symlink_and_special_payloads(self):
        identity = self.backup()
        original = self.bundle / "first"
        renamed = original.rename(self.bundle / "renamed")
        with self.assertRaises(FileNotFoundError):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)
        original.symlink_to(renamed)
        with self.assertRaisesRegex(ValueError, "type or size"):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)
        original.unlink()
        os.mkfifo(original)
        with self.assertRaisesRegex(ValueError, "type or size"):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)
        linked = self.root / "other-root"
        self.bundle.rename(linked)
        self.bundle.symlink_to(linked, target_is_directory=True)
        with self.assertRaises(OSError):
            COMPARE.verify_payload(self.archive, self.payload, identity, 7)

    def test_refuses_writable_payload_file_even_under_read_only_root(self):
        self.mount.side_effect = [SimpleNamespace(f_flag=os.ST_RDONLY), SimpleNamespace(f_flag=0)]
        with self.assertRaisesRegex(ValueError, "read-only"):
            COMPARE.verify_payload(self.archive, self.payload, self.backup(), 7)


if __name__ == "__main__":
    unittest.main()
