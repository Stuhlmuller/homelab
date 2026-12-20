#!/usr/bin/env python3
"""Exercise bounded extraction of the Deluge restore rehearsal input."""

from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


APP = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/deluge"
RESTORE = runpy.run_path(str(APP / "prepare-restore-rehearsal.py"))
REQUIRED = ("core.conf", "auth", "state/torrents.state", "state/torrents.fastresume")


class OfflineShutdown(unittest.TestCase):
    def test_writer_recovers_before_startup_can_change_state(self):
        controller = json.loads(subprocess.check_output([
            "yq", "-o=json", ".controllers.deluge", APP / "values.yaml"
        ]))
        command = controller["initContainers"]["config-verified"]["command"]
        self.assertEqual(command, ["/bin/sh", "/validation/verify-qnap-config.sh", "--writer"])
        script = controller["containers"]["app"]["command"][2]
        recover = "python3 -B /scripts/recover-torrent-catalog.py --portable-writer"
        self.assertEqual(script.count(recover), 1)
        self.assertLess(script.index(recover), script.index('cp -a "$backup" "$state"'))
        self.assertLess(script.index(recover), script.index("normalize_web_daemon_host"))
        self.assertLess(script.index(recover), script.index("exec /init"))

    def test_reports_failed_stops_and_always_attempts_daemon(self):
        controller = json.loads(subprocess.check_output([
            "yq", "-o=json", ".controllers.deluge", APP / "values.yaml"
        ]))
        self.assertGreater(controller["pod"]["terminationGracePeriodSeconds"], 15 + 240)
        shell, flags, script = controller["containers"]["app"]["lifecycle"]["preStop"]["exec"]["command"]
        # Simulate the S6 supervisor, including a successful wait after a nonzero exit.
        with TemporaryDirectory() as tmp:
            for name, body in {
                "s6-svc": 'echo "$@"\ntest "$FAIL" != "signal-${2##*/}"',
                "timeout": 'echo "$@"\ntest "$FAIL" != "wait-${4##*/}"',
                "s6-svstat": 'if [ "$FAIL" = "exit-${1##*/}" ]; then echo "down (exitcode 1)"; '
                             'else echo "down (exitcode 0) 1 seconds"; fi',
            }.items():
                stub = Path(tmp, name)
                stub.write_text("#!/bin/sh\n" + body + "\n")
                stub.chmod(0o700)
            # Run the real grep from the test toolchain, including in Nix builds.
            grep = shutil.which("grep")
            self.assertIsNotNone(grep)
            Path(tmp, "grep").symlink_to(Path(grep).resolve())
            prefix = "/var/run/s6/services/"
            for failure in [""] + [f"{stage}-{name}" for stage in ("signal", "wait", "exit")
                                    for name in ("deluge-web", "deluged")]:
                with self.subTest(failure=failure):
                    run = subprocess.run([shell, flags, script], capture_output=True, text=True,
                                         env={"PATH": tmp, "FAIL": failure}, timeout=5)
                    self.assertEqual(run.returncode, int(bool(failure)), run.stderr)
                    self.assertIn(f"-d {prefix}deluged", run.stdout.splitlines())
                    if not failure:
                        self.assertEqual(run.stdout.splitlines(), [
                            f"-d {prefix}deluge-web", f"15s s6-svwait -d {prefix}deluge-web",
                            f"-d {prefix}deluged", f"240s s6-svwait -d {prefix}deluged",
                        ])


class PortableConfigGuard(unittest.TestCase):
    uid = "01234567-abcd-4abc-8def-0123456789ab"
    transfer = "0123456789abcdef" * 2
    digest = "fedcba9876543210" * 4

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.target = root / "target"
        self.active = self.target / "active"
        (self.active / "state").mkdir(parents=True)
        for name in (*REQUIRED, "session.state"):
            (self.active / name).write_text("fixture\n", encoding="ascii")
        self.expected = root / "operator" / "expected"
        self.expected.parent.mkdir()
        self.receipt = self.active / ".deluge-transfer"
        self.record = (f"transfer_id={self.transfer}\npvc_uid={self.uid}\n"
                       f"archive_sha256={self.digest}\n")
        self.expected.write_text(self.record, encoding="ascii")
        self.receipt.write_text(self.record, encoding="ascii")
        self.mounts = root / "mounts"
        self.mount = (f"10.1.0.2:/homelab/media-deluge-config-nfs41-pvc-{self.uid} "
                      f"{self.target} nfs4 ro,vers=4.1,hard,local_lock=none 0 0\n")
        self.mounts.write_text(self.mount, encoding="ascii")
        self.script = ((APP / "verify-qnap-config.sh").read_text()
                       .replace("/target", str(self.target))
                       .replace("/proc/mounts", str(self.mounts))
                       .replace("/run/deluge-transfer/expected", str(self.expected)))

    def verify(self, *mode):
        return subprocess.run(["/bin/sh", "-ec", self.script, "config-guard", *mode],
                              capture_output=True, text=True, timeout=5)

    def rejects(self, reason, *mode):
        result = self.verify(*mode)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)

    def test_verified_configuration_and_valid_session_backup(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.active / "session.state").rename(self.active / "session.state.bak")
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unprepared_and_symlinked_state_fail_closed(self):
        state = self.active / "state"
        fastresume = state / "torrents.fastresume"
        fastresume.unlink()
        self.rejects("torrent state is missing")
        fastresume.symlink_to(self.active / "auth")
        self.rejects("torrent state is missing")
        fastresume.unlink()
        fastresume.write_text("fixture\n")
        state.rename(self.active / "linked-state")
        state.symlink_to(self.active / "linked-state", target_is_directory=True)
        self.rejects("state directory is missing or unsafe")

    def test_only_writer_accepts_read_only_interrupted_save_evidence(self):
        for name in ("torrents.state", "torrents.fastresume"):
            with self.subTest(name=name):
                primary = self.active / "state" / name
                backup = primary.rename(primary.with_suffix(primary.suffix + ".bak"))
                interrupted = primary.with_suffix(primary.suffix + ".tmp")
                self.rejects("no safe interrupted-save evidence", "--writer")
                interrupted.symlink_to(backup)
                self.rejects("no safe interrupted-save evidence", "--writer")
                interrupted.unlink()
                interrupted.write_bytes(b"")
                result = self.verify("--writer")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.rejects("torrent state is missing")
                self.assertFalse(primary.exists())
                self.assertEqual(interrupted.read_bytes(), b"")
                self.assertEqual(backup.read_bytes(), b"fixture\n")
                backup.rename(primary)

    def test_missing_session_refuses_bootstrap(self):
        (self.active / "session.state").unlink()
        self.rejects("session state and its backup are missing")

    def test_mount_contract_rejects_wrong_export_version_or_options(self):
        for fixture in (
            self.mount.replace("deluge-config-nfs41", "deluge-restore-scratch-nfs41"),
            self.mount.replace("ro,vers", "rw,vers"),
            self.mount.replace("vers=4.1", "vers=3"),
            self.mount.replace("hard", "soft"),
            self.mount.replace("local_lock=none", "local_lock=all"),
            self.mount + self.mount,
        ):
            with self.subTest(fixture=fixture):
                self.mounts.write_text(fixture, encoding="ascii")
                self.rejects("expected one read-only hard NFSv4.1 mount")
        self.mounts.write_text(self.mount.replace(self.uid, self.uid.replace("0", "1", 1)))
        self.rejects("different PVC")

    def test_missing_stale_and_malformed_evidence(self):
        self.receipt.unlink()
        self.rejects("receipt is missing")
        self.receipt.symlink_to(self.expected)
        self.rejects("receipt is missing or unsafe")
        self.receipt.unlink()
        stale = self.record.replace(self.transfer, "a" * 32)
        self.receipt.write_text(stale, encoding="ascii")
        self.rejects("receipt does not match")
        self.receipt.write_text(self.record, encoding="ascii")
        self.expected.write_text(self.record.replace(self.digest, ":" + self.digest[1:]), encoding="ascii")
        self.rejects("digest is malformed")
        self.expected.write_text(self.record + "unexpected=value\n", encoding="ascii")
        self.rejects("authorization is malformed")
        self.expected.write_text(self.record.rstrip("\n"), encoding="ascii")
        self.rejects("authorization is incomplete")
        self.expected.unlink()
        self.rejects("authorization is missing")
        self.expected.symlink_to(self.receipt)
        self.rejects("authorization is missing or unsafe")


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

    def test_guarded_extraction_never_reuses_or_clears_scratch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = self.archive(root, "test.tar.gz", REQUIRED)
            scratch = root / "scratch"
            scratch.mkdir()
            RESTORE["prepare"](archive, scratch, fresh=True)
            self.assertTrue((scratch / ".rehearsal-started").is_dir())
            receipt = scratch / "config" / "receipt"
            receipt.write_text("preserve", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not empty"):
                RESTORE["prepare"](archive, scratch, fresh=True)
            self.assertEqual(receipt.read_text(encoding="utf-8"), "preserve")

    def test_guarded_failure_leaves_an_exclusive_marker(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = self.archive(root, "incomplete.tar.gz", ())
            scratch = root / "scratch"
            scratch.mkdir()
            with self.assertRaisesRegex(ValueError, "incomplete"):
                RESTORE["prepare"](archive, scratch, fresh=True)
            with self.assertRaisesRegex(ValueError, "not empty"):
                RESTORE["prepare"](archive, scratch, fresh=True)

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

    def test_reviewed_archive_digest_must_match_before_writing_scratch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            scratch = root / "scratch"
            scratch.mkdir()
            archive = self.archive(root, "20261202T113000Z.tar.gz", REQUIRED)
            newer = self.archive(root, "20261202T113101Z.tar.gz", (*REQUIRED, "state/newer.torrent"))
            digest = sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "checksum does not match"):
                RESTORE["prepare"](newer, scratch, fresh=True, expected_digest=digest)
            self.assertEqual(list(scratch.iterdir()), [])
            alias = root / "linked.tar.gz"
            alias.symlink_to(archive)
            with self.assertRaises(OSError):
                RESTORE["prepare"](alias, scratch, fresh=True, expected_digest=digest)
            RESTORE["prepare"](archive, scratch, fresh=True, expected_digest=digest)
            self.assertEqual((scratch / "config/.rehearsal-torrent-count").read_text(), "0\n")

    def test_source_archives_from_other_days_or_symlinks_are_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = self.archive(root, "20261201T113000Z.tar.gz", REQUIRED)
            with self.assertRaises(ValueError):
                RESTORE["latest_archive"](root, "20261202")
            (root / "20261202T113000Z.tar.gz").symlink_to(old)
            with self.assertRaises(ValueError):
                RESTORE["latest_archive"](root, "20261202")


class Nfs41MountContract(unittest.TestCase):
    def mount(self, path, mode="rw", filesystem="nfs4", options="vers=4.1,hard,local_lock=none"):
        return f"40 20 0:45 / {path} {mode},relatime - {filesystem} nas:/homelab {mode},{options}\n"

    def test_requires_exact_writable_nfs41_mount(self):
        RESTORE["require_nfs41_mount"](self.mount("/scratch"))
        RESTORE["require_nfs41_mount"](
            self.mount("/scratch", options="nfsvers=4.1,hard,local_lock=none")
        )

    def test_rejects_wrong_mount_versions_soft_mounts_and_missing_remote_locks(self):
        invalid = [
            self.mount("/scratch", filesystem="nfs", options="vers=3,hard,local_lock=none"),
            self.mount("/scratch", options="vers=4.0,hard,local_lock=none"),
            self.mount("/scratch", options="vers=4.1,soft,local_lock=none"),
            self.mount("/scratch", options="vers=4.1,hard,nolock"),
            self.mount("/scratch", options="vers=4.1,hard,local_lock=all"),
            self.mount("/scratch", mode="ro"),
            self.mount("/scratch", options="vers=4.1,hard,local_lock=none,ro"),
            "40 20 0:45 / /scratch rw,relatime - nfs4 nas:/homelab ro,vers=4.1,hard,local_lock=none\n",
        ]
        for record in invalid:
            with self.subTest(record=record):
                with self.assertRaises(ValueError):
                    RESTORE["require_nfs41_mount"](record)

    def test_rejects_multiple_or_nested_mounts(self):
        record = self.mount("/scratch")
        with self.assertRaises(ValueError):
            RESTORE["require_nfs41_mount"](record + record)
        with self.assertRaises(ValueError):
            RESTORE["require_nfs41_mount"](record + self.mount("/scratch/child"))

    def test_nfs41_mode_is_explicitly_opt_in(self):
        self.assertFalse(RESTORE["parse_args"]([]).require_nfs41)
        self.assertTrue(RESTORE["parse_args"](["--require-nfs41"]).require_nfs41)

    def test_pinned_archive_requires_both_arguments_and_nfs41_mode(self):
        name = ["--archive-name", "20261202T113000Z.tar.gz"]
        digest = ["--archive-sha256", "1" * 64]
        args = RESTORE["parse_args"](["--require-nfs41", *name, *digest])
        self.assertEqual((args.archive_name, args.archive_sha256), (name[1], digest[1]))
        for options in (name + digest, ["--require-nfs41", *name],
                        ["--require-nfs41", "--archive-name", "../" + name[1], *digest],
                        ["--require-nfs41", *name, "--archive-sha256", "bad"]):
            with self.subTest(options=options), patch("sys.stderr", new_callable=io.StringIO):
                with self.assertRaises(SystemExit):
                    RESTORE["parse_args"](options)

    def test_operator_mode_passes_the_exact_archive_to_the_restore(self):
        name = "20261202T113000Z.tar.gz"
        digest = "1" * 64
        prepare = Mock()
        latest = Mock(side_effect=AssertionError("unexpected latest-archive lookup"))
        with patch("pathlib.Path.read_text", return_value=self.mount("/scratch")):
            with patch.dict(RESTORE["main"].__globals__, {
                "require_empty_scratch": Mock(),
                "prepare": prepare,
                "latest_archive": latest,
            }):
                RESTORE["main"](["--require-nfs41", "--archive-name", name, "--archive-sha256", digest])
        prepare.assert_called_once_with(Path("/backup/local-backups") / name, Path("/scratch"),
                                        fresh=True, expected_digest=digest)

    def test_bad_nfs41_mount_fails_before_archive_access(self):
        with patch("pathlib.Path.read_text", return_value=""):
            with self.assertRaisesRegex(SystemExit, "NFSv4.1 Deluge restore rehearsal refused"):
                RESTORE["main"](["--require-nfs41"])

    def test_guard_accepts_only_fresh_scratch_and_preserves_existing_data(self):
        with TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            RESTORE["require_empty_scratch"](scratch)
            config = scratch / "config"
            config.mkdir()
            evidence = config / "receipt"
            evidence.write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not empty"):
                RESTORE["require_empty_scratch"](scratch)
            self.assertEqual(evidence.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
