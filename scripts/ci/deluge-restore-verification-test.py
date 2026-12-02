#!/usr/bin/env python3
"""Exercise bounded extraction of the Deluge restore rehearsal input."""

import io
from pathlib import Path
import runpy
import tarfile
from tempfile import TemporaryDirectory
import unittest


APP = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/deluge"
RESTORE = runpy.run_path(str(APP / "prepare-restore-rehearsal.py"))
REQUIRED = ("core.conf", "auth", "state/torrents.state", "state/torrents.fastresume")


class RehearsalExtraction(unittest.TestCase):
    def archive(self, directory, name, files, unsafe=None):
        path = directory / name
        with tarfile.open(path, "w:gz") as archive:
            for file in files:
                member = tarfile.TarInfo(file)
                payload = b"test-only"
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            if unsafe:
                archive.addfile(unsafe)
        return path

    def test_restores_latest_complete_config_with_a_private_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.archive(root, "20261201T113000Z.tar.gz", REQUIRED)
            self.archive(root, "20261202T113000Z.tar.gz", REQUIRED)
            latest = self.archive(root, "20261202T113101Z.tar.gz", (*REQUIRED, "state/one.torrent"))
            self.archive(root, "20261202T113200Z.tar.gz.partial", ())
            scratch = root / "scratch"
            scratch.mkdir()
            self.assertEqual(RESTORE["latest_archive"](root, "20261202"), latest)
            RESTORE["prepare"](latest, scratch)
            config = scratch / "config"
            self.assertEqual(config.stat().st_mode & 0o777, 0o700)
            self.assertEqual((config / ".rehearsal-torrent-count").read_text(), "1\n")
            self.assertEqual((config / "auth").read_text(), "test-only")
            self.assertEqual(list(scratch.iterdir()), [config])

    def test_rejects_traversal_links_incomplete_and_duplicate_archives(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            scratch = root / "scratch"
            scratch.mkdir()
            link = tarfile.TarInfo("state/escape")
            link.type = tarfile.SYMTYPE
            link.linkname = "../../escaped"
            for files, unsafe in [
                ((*REQUIRED, "../escaped"), None),
                ((*REQUIRED, "/absolute"), None),
                (REQUIRED, link),
                (REQUIRED[:-1], None),
                ((*REQUIRED, REQUIRED[0]), None),
            ]:
                with self.subTest(files=files, unsafe=unsafe):
                    bad = self.archive(root, "20261202T113000Z.tar.gz", files, unsafe)
                    with self.assertRaises(ValueError):
                        RESTORE["prepare"](bad, scratch)
                    self.assertEqual(list(scratch.iterdir()), [])
            self.assertFalse((root / "escaped").exists())

    def test_source_archives_from_other_days_or_symlinks_are_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = self.archive(root, "20261201T113000Z.tar.gz", REQUIRED)
            with self.assertRaises(ValueError):
                RESTORE["latest_archive"](root, "20261202")
            (root / "20261202T113000Z.tar.gz").symlink_to(old)
            with self.assertRaises(ValueError):
                RESTORE["latest_archive"](root, "20261202")


if __name__ == "__main__":
    unittest.main()
