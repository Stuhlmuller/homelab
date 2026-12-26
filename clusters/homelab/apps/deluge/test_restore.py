"""Offline checks for the scheduled and one-time Deluge restore paths."""

import io
import runpy
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


helper = runpy.run_path(str(Path(__file__).with_name("prepare-restore-rehearsal.py")))
restore = helper["restore"]
check_mount = helper["require_nfs41_mount"]


def archive():
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name in ("core.conf", "auth", "state/torrents.state", "state/torrents.fastresume"):
            member = tarfile.TarInfo(name)
            member.size = 1
            tar.addfile(member, io.BytesIO(b"x"))
    data.seek(0)
    return data


class RestoreTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        self.config = self.scratch / "config"

    def test_mount_contract(self):
        mount = "12 1 0:2 / /scratch rw - nfs4 server:/archive rw,vers=4.1,hard,local_lock=none\n"
        source = mount.replace("/scratch rw", "/backup ro")
        check_mount(mount + source)
        check_mount(mount + source, "/backup", readonly=True)
        with self.assertRaises(ValueError):
            check_mount(source.replace("/backup ro", "/backup rw"), "/backup", readonly=True)
        for invalid in ("", mount * 2, mount + mount.replace("/scratch", "/scratch/config"),
                        mount.replace("4.1", "3"), mount.replace("hard", "soft"),
                        mount.replace("none", "all"), mount.replace("rw", "ro")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                check_mount(invalid)

    def test_rotation_only_after_validation(self):
        restore(archive(), self.scratch, fresh=False)
        original = self.config / "original"
        original.touch()
        with self.assertRaises(tarfile.TarError):
            restore(io.BytesIO(b"invalid"), self.scratch, fresh=False)
        self.assertTrue(original.exists())
        restore(archive(), self.scratch, fresh=False)
        self.assertFalse(original.exists())
        self.assertEqual((self.config / "auth").read_bytes(), b"x")

    def test_protect_unmarked_and_operator_copies(self):
        self.config.mkdir()
        with self.assertRaises(ValueError):
            restore(archive(), self.scratch, fresh=False)
        self.config.rmdir()
        restore(archive(), self.scratch, fresh=True)
        for fresh in (True, False):
            with self.assertRaises(ValueError):
                restore(archive(), self.scratch, fresh=fresh)

    def test_interrupted_publication_preserves_previous(self):
        restore(archive(), self.scratch, fresh=False)
        rename = Path.rename

        def interrupt(path, target):
            if target == self.config:
                raise OSError("interrupted")
            return rename(path, target)

        with patch.object(Path, "rename", interrupt), self.assertRaises(OSError):
            restore(archive(), self.scratch, fresh=False)
        with self.assertRaises(ValueError):
            restore(archive(), self.scratch, fresh=False)
        self.assertEqual((self.scratch / ".previous/auth").read_bytes(), b"x")
