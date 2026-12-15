#!/usr/bin/env python3
"""Exercise safe Deluge torrent metadata comparison with synthetic inputs."""

import importlib.util
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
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


if __name__ == "__main__":
    unittest.main()
