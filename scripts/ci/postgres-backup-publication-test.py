#!/usr/bin/env python3
"""Exercise both scheduled PostgreSQL archive producers using temporary files."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
STAMP = "20261206T110001Z"
LANES = {
    "media-postgres": ("logical-backups", {
        "globals.sql", "sonarr-main.dump", "sonarr-log.dump", "radarr-main.dump",
        "radarr-log.dump", "prowlarr-main.dump", "prowlarr-log.dump",
    }),
    "mastodon": ("database", {"mastodon.dump"}),
}


class ArchiveWorkspace:
    def __init__(self, root, application, directory, members):
        self.root = root
        self.application = application
        self.members = members
        self.bin = root / "bin"
        self.bin.mkdir()
        self.archives = root / "backup" / directory
        self.archives.mkdir(parents=True)
        (root / "work").mkdir()
        self.password = root / "synthetic-password"
        self.password.write_text("synthetic-only")
        self.existing = self.archives / "20261205T110001Z"
        self.expired = self.archives / "20200101T000000Z"
        for archive in (self.existing, self.expired):
            archive.mkdir()
            for name in members:
                (archive / name).write_text(f"earlier archived {name}\n")
            (archive / "SHA256SUMS").write_text("".join(
                f"{hashlib.sha256((archive / name).read_bytes()).hexdigest()}  {name}\n"
                for name in sorted(members)
            ))
        old = time.time() - 16 * 86400
        os.utime(self.expired, (old, old))
        self.previous = self.snapshot(self.existing)
        self.final = self.archives / STAMP
        self.trace = root / "checked-paths"
        self.write_tool("date", f"print({STAMP!r})\n")
        self.write_tool("pg_dumpall", "print('synthetic globals')\n")
        self.write_tool("pg_dump", """
import os
import sys
from pathlib import Path
target = next(item.removeprefix('--file=') for item in sys.argv[1:] if item.startswith('--file='))
Path(target).write_text(os.environ['SYNTHETIC_DUMP'])
""")
        self.write_tool("pg_restore", """
import sys
from pathlib import Path
assert sys.argv[1] == '--list'
assert Path(sys.argv[2]).stat().st_size > 0
""")
        sha256sum = shutil.which("sha256sum")
        self.write_tool("sha256sum", f"""
import os
import sys
from pathlib import Path
if '--check' in sys.argv:
    with Path({str(self.trace)!r}).open('a') as receipt:
        print(Path.cwd().name, file=receipt)
    if os.environ['INJECT_CHECKSUM_FAILURE'] == '1':
        with sorted(Path.cwd().glob('*.dump'))[0].open('ab') as dump:
            dump.write(b'corruption at the verification boundary')
os.execv({sha256sum!r}, [{sha256sum!r}, *sys.argv[1:]])
""")

    def write_tool(self, name, script):
        tool = self.bin / name
        tool.write_text("#!/usr/bin/env python3\n" + script)
        tool.chmod(0o755)

    @staticmethod
    def snapshot(directory):
        return {path.name: path.read_bytes() for path in directory.iterdir()}

    def run_backup(self, *, corrupt=False, payload="synthetic custom dump", initial=False):
        manifest = ROOT / f"clusters/homelab/apps/{self.application}/backup-cronjob.yaml"
        query = """
            select(.kind == "CronJob")
            | .spec.jobTemplate.spec.template.spec.containers[]
            | select(.name == "backup")
            | .command
        """
        command = json.loads(subprocess.check_output([
            "yq", "-o=json", query, str(manifest),
        ], text=True))
        if initial:
            rendered = subprocess.check_output(["kubectl", "kustomize", str(manifest.parent)])
            command = json.loads(subprocess.check_output([
                "yq", "-o=json", 'select(.kind == "Job" and .metadata.name == "mastodon-initial-backup-v2")'
                ' | .spec.template.spec.containers[0].command', "-",
            ], input=rendered))
        shell, option, script, *arguments = command
        script = script.replace("/run/secrets/media-postgres/POSTGRES_PASSWORD", str(self.password))
        for mount in ("backup", "work"):
            script = script.replace(f"/{mount}/", f"{self.root / mount}/")
        return subprocess.run(
            [shell, option, script, *arguments], cwd=self.root, text=True, capture_output=True, timeout=15,
            env={"PATH": str(self.bin) + os.pathsep + os.environ["PATH"], "LC_ALL": "C",
                 "SYNTHETIC_DUMP": payload, "INJECT_CHECKSUM_FAILURE": str(int(corrupt))},
        )


class BackupPublicationTest(unittest.TestCase):
    def workspace(self, application, directory, members):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return ArchiveWorkspace(Path(temporary.name), application, directory, members)

    def assert_published(self, archive):
        self.assertEqual(set(archive.snapshot(archive.final)), archive.members | {"SHA256SUMS"})
        subprocess.run(["sha256sum", "--check", "--status", "SHA256SUMS"],
                       cwd=archive.final, check=True, timeout=5)
        self.assertEqual(archive.snapshot(archive.existing), archive.previous)
        self.assertFalse((archive.root / "work/pgpass").exists())

    def test_checks_staged_set_before_publishing_and_retaining(self):
        for application, (directory, members) in LANES.items():
            with self.subTest(application=application):
                archive = self.workspace(application, directory, members)
                result = archive.run_backup()
                self.assertEqual(result.returncode, 0, result.stderr)
                checked, = archive.trace.read_text().splitlines()
                self.assertTrue(checked.startswith("."))
                self.assert_published(archive)
                self.assertFalse(archive.expired.exists())
                self.assertFalse((archive.archives / checked).exists())

    def test_checksum_failure_leaves_existing_sets_and_allows_same_timestamp_retry(self):
        for application, (directory, members) in LANES.items():
            with self.subTest(application=application):
                archive = self.workspace(application, directory, members)
                result = archive.run_backup(corrupt=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(archive.final.exists())
                checked, = archive.trace.read_text().splitlines()
                self.assertTrue(checked.startswith("."))
                staged = archive.archives / checked
                retains_stage = application == "media-postgres"
                self.assertEqual(staged.is_dir(), retains_stage)
                if retains_stage:
                    self.assertEqual(staged.stat().st_mode & 0o777, 0o700)
                self.assertEqual(archive.snapshot(archive.existing), archive.previous)
                self.assertTrue(archive.expired.exists())
                self.assertFalse((archive.root / "work/pgpass").exists())

                result = archive.run_backup()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_published(archive)
                self.assertEqual(staged.is_dir(), retains_stage)
                self.assertFalse(archive.expired.exists())

    def test_initial_mastodon_backup_never_prunes(self):
        archive = self.workspace("mastodon", *LANES["mastodon"])
        expired = archive.snapshot(archive.expired)
        self.assertNotEqual(archive.run_backup(initial=True, corrupt=True).returncode, 0)
        self.assertFalse(archive.final.exists())
        self.assertEqual(archive.snapshot(archive.expired), expired)
        result = archive.run_backup(initial=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_published(archive)
        self.assertEqual(archive.snapshot(archive.expired), expired)

    def test_existing_final_timestamp_cannot_be_replaced_or_receive_nested_staging(self):
        for application, (directory, members) in LANES.items():
            with self.subTest(application=application):
                archive = self.workspace(application, directory, members)
                result = archive.run_backup()
                self.assertEqual(result.returncode, 0, result.stderr)
                published = archive.snapshot(archive.final)

                result = archive.run_backup(payload="a different dump in the same second")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(archive.snapshot(archive.final), published)
                self.assert_published(archive)

    def test_media_staging_retention_runs_after_success_and_matches_only_owned_stages(self):
        archive = self.workspace("media-postgres", *LANES["media-postgres"])
        expired = [
            archive.archives / ".20261201T110000Z.partial",
            archive.archives / ".20261201T110001Z.partial.A1b2C3d4",
        ]
        foreign = [
            archive.archives / ".unrelated.partial",
            archive.archives / ".20261201T110000Z.partial.notes",
            archive.archives / ".20261301T110000Z.partial.A1b2C3d4",
            archive.archives / "unrelated/.20261201T110000Z.partial.A1b2C3d4",
        ]
        fresh = [
            archive.archives / ".20261205T110000Z.partial",
            archive.archives / ".20261205T110001Z.partial.A1b2C3d4",
        ]
        for path in expired + foreign + fresh:
            path.mkdir(parents=True)
            (path / "member").write_text("retention sentinel")
        old = time.time() - 3 * 86400
        for path in expired + foreign:
            os.utime(path, (old, old))
        near_cutoff = time.time() - 47 * 3600
        for path in fresh:
            os.utime(path, (near_cutoff, near_cutoff))
        symlink = archive.archives / ".20261201T110002Z.partial"
        symlink.symlink_to(foreign[0], target_is_directory=True)
        os.utime(symlink, (old, old), follow_symlinks=False)
        file = archive.archives / ".20261201T110003Z.partial"
        file.write_text("not a staging directory")
        os.utime(file, (old, old))

        result = archive.run_backup(corrupt=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(all(path.is_dir() for path in expired + foreign + fresh))
        self.assertTrue(archive.expired.exists())
        self.assertFalse(archive.final.exists())
        result = archive.run_backup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all(not path.exists() for path in expired))
        for path in foreign + fresh:
            self.assertEqual((path / "member").read_text(), "retention sentinel")
        self.assertTrue(symlink.is_symlink())
        self.assertEqual(file.read_text(), "not a staging directory")
        self.assert_published(archive)

    def test_mastodon_failure_removes_only_its_own_staging(self):
        archive = self.workspace("mastodon", *LANES["mastodon"])
        existing_stages = [
            archive.archives / ".20261201T110000Z.partial",
            archive.archives / ".20261201T110001Z.partial.A1b2C3d4",
            archive.archives / ".operator.partial",
        ]
        old = time.time() - 3 * 86400
        for path in existing_stages:
            path.mkdir()
            (path / "member").write_text("earlier stage")
            os.utime(path, (old, old))

        result = archive.run_backup(corrupt=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(archive.final.exists())
        self.assertTrue(archive.expired.exists())
        checked, = archive.trace.read_text().splitlines()
        self.assertFalse((archive.archives / checked).exists())
        result = archive.run_backup()
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in existing_stages:
            self.assertEqual((path / "member").read_text(), "earlier stage")
        self.assert_published(archive)
        self.assertFalse(archive.expired.exists())


if __name__ == "__main__":
    unittest.main()
