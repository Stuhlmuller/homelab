#!/usr/bin/env python3
"""Offline tests for the inactive Immich Valkey NFS writer guard."""

import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "clusters/homelab/apps/immich/qnap-writer/writer.pl"


def perl(expression, *arguments, env=None):
    return subprocess.run(
        ["perl", "-e", "require shift; " + expression, str(GUARD), *map(str, arguments)],
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
    )


def mountinfo(point, *, mount_root="/", version="4.1", source="10.1.0.2:/fixture", options="rw,vers=4.1,hard,local_lock=none"):
    return f"40 20 0:45 {mount_root} {point} rw,relatime - nfs4 {source} {options}\n"


class Fixture:
    def __init__(self, root):
        self.mount = Path(root)
        self.mount.mkdir(mode=0o755)
        self.data = self.mount / "immich-valkey"
        self.data.mkdir(mode=0o700)
        (self.data / "dump.rdb").write_bytes(b"VALKEY0001synthetic-rdb")
        (self.data / "dump.rdb").chmod(0o600)
        lock = self.data / "writer.lock"
        lock.touch(mode=0o600)
        lock.chmod(0o600)
        aof = self.data / "appendonlydir"
        aof.mkdir(mode=0o700)
        (aof / "appendonly.aof.manifest").write_text(
            "file appendonly.aof.2.base.aof seq 2 type b\n"
            "file appendonly.aof.2.incr.aof seq 2 type i\n"
        )
        (aof / "appendonly.aof.2.base.aof").write_bytes(b"*1\r\n$4\r\nPING\r\n")
        (aof / "appendonly.aof.2.incr.aof").write_bytes(b"*1\r\n$4\r\nPING\r\n")
        for path in aof.iterdir():
            path.chmod(0o600)
        # On Darwin the Nix temporary directory supplies the group for
        # newly created files, including writer.active. Match the fixture.
        self.uid, self.gid = os.getuid(), self.data.stat().st_gid

    def args(self):
        return str(self.data), self.uid, self.gid, str(self.mount)

    def device(self):
        return self.data.stat().st_dev


def fake_tool(directory, name, code=0):
    path = Path(directory) / name
    path.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "required=os.environ.get('REQUIRE_MARKER')\n"
        "if required and not os.path.exists(required): raise SystemExit(9)\n"
        "with open(os.environ['CHECK_LOG'], 'a') as f: f.write(json.dumps([os.path.basename(sys.argv[0]), *sys.argv[1:]]) + '\\n')\n"
        f"raise SystemExit({code})\n"
    )
    path.chmod(0o755)
    return str(path)


def fake_sync(directory):
    path = Path(directory) / "sync"
    path.write_text("#!/bin/sh\nexit 0\n")
    path.chmod(0o755)
    return str(path)


class WriterGuardTests(unittest.TestCase):
    def test_mount_must_be_one_exact_hard_writable_nfs41_mount(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-mount-") as directory:
            check = 'mount_contract(shift, shift);'
            self.assertEqual(perl(check, mountinfo(directory), directory).returncode, 0)
            self.assertEqual(perl(check, mountinfo(directory, mount_root="/exports/immich"), directory).returncode, 0)
            bad = [
                "",
                mountinfo(directory, options="rw,vers=4.1,soft,local_lock=none"),
                mountinfo(directory, options="ro,vers=4.1,hard,local_lock=none"),
                mountinfo(directory, options="rw,vers=4.1,hard,local_lock=all"),
                mountinfo(directory, options="rw,vers=4.0,hard,local_lock=none"),
                mountinfo(directory) + mountinfo(directory),
                mountinfo(directory) + mountinfo(directory + "/synthetic-drill"),
                mountinfo(directory).replace("nfs4", "ext4"),
            ]
            for content in bad:
                with self.subTest(mount=content):
                    self.assertNotEqual(perl(check, content, directory).returncode, 0)

    def test_private_store_ignores_sibling_drills_and_requires_exact_tree(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-store-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            for name in ("drill-source", "drill-restore"):
                sibling = fixture.mount / name
                sibling.mkdir()
                (sibling / "untouched").write_text("synthetic")
            check = 'store_layout(shift, int(shift), int(shift), shift);'
            self.assertEqual(perl(check, *fixture.args()).returncode, 0)
            (fixture.data / "unexpected").write_text("synthetic")
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)
            self.assertTrue((fixture.mount / "drill-source/untouched").is_file())
            self.assertTrue((fixture.mount / "drill-restore/untouched").is_file())

    def test_rejects_unowned_symlink_hardlink_and_nonprivate_paths(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-path-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            check = 'store_layout(shift, int(shift), int(shift), shift);'
            wrong_owner = perl(check, fixture.data, fixture.uid + 1, fixture.gid, fixture.mount)
            self.assertNotEqual(wrong_owner.returncode, 0)
            (fixture.data / "dump.rdb").chmod(0o644)
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)
            (fixture.data / "dump.rdb").chmod(0o600)
            rdb = fixture.data / "dump.rdb"
            alias = fixture.data / "alias"
            alias.symlink_to(rdb)
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)
            alias.unlink()
            os.link(rdb, alias)
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)
            alias.unlink()
            increment = fixture.data / "appendonlydir/appendonly.aof.2.incr.aof"
            increment.unlink()
            increment.symlink_to(rdb)
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)

    def test_existing_marker_blocks_start_without_repair_or_removal(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-stale-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            marker = fixture.data / "writer.active"
            marker.write_text("stale synthetic marker\n")
            marker.chmod(0o600)
            before = marker.read_bytes()
            check = 'preflight_paths(shift, int(shift), int(shift), shift);'
            self.assertNotEqual(perl(check, *fixture.args()).returncode, 0)
            self.assertEqual(marker.read_bytes(), before)

    def test_aof_requires_complete_manifest_and_plain_resp_base(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-aof-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            check = 'manifest_members(shift, int(shift), int(shift), shift);'
            args = (fixture.data, fixture.uid, fixture.gid, fixture.device())
            manifest = fixture.data / "appendonlydir/appendonly.aof.manifest"
            base = fixture.data / "appendonlydir/appendonly.aof.2.base.aof"
            self.assertEqual(perl(check, *args).returncode, 0)
            good_manifest = manifest.read_text()
            good_base = base.read_bytes()
            for manifest_value, base_value in [
                ("", good_base),
                (good_manifest.replace("appendonly.aof.2.incr.aof", "../outside"), good_base),
                (good_manifest + "\n", good_base),
                (good_manifest.replace("\n", "\n\n", 1), good_base),
                (good_manifest, b"unexpected"),
                (good_manifest, b"VALKEY0001rdb-preamble"),
            ]:
                manifest.write_text(manifest_value)
                base.write_bytes(base_value)
                base.chmod(0o600)
                with self.subTest(manifest=manifest_value[:20], base=base_value[:8]):
                    self.assertNotEqual(perl(check, *args).returncode, 0)

            manifest.write_text(good_manifest.replace("appendonly.aof.2.base.aof", "appendonly.aof.2.base.rdb"))
            (fixture.data / "appendonlydir/appendonly.aof.2.base.rdb").write_bytes(good_base)
            (fixture.data / "appendonlydir/appendonly.aof.2.base.rdb").chmod(0o600)
            self.assertNotEqual(perl(check, *args).returncode, 0)
            (fixture.data / "appendonlydir/appendonly.aof.2.base.rdb").unlink()

            manifest.write_text(good_manifest)
            base.write_bytes(good_base)
            increment = fixture.data / "appendonlydir/appendonly.aof.2.incr.aof"
            increment.write_bytes(b"")
            increment.chmod(0o600)
            self.assertEqual(perl(check, *args).returncode, 0, "empty increment after rewrite is valid")

    def test_empty_resp_rewrite_still_requires_the_native_multipart_check(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-empty-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            aof = fixture.data / "appendonlydir"
            base = aof / "appendonly.aof.2.base.aof"
            base.write_bytes(b"")
            check = 'manifest_members(shift, int(shift), int(shift), shift);'
            args = (fixture.data, fixture.uid, fixture.gid, fixture.device())
            self.assertEqual(perl(check, *args).returncode, 0)
            (aof / "appendonly.aof.2.incr.aof").write_bytes(b"")
            self.assertEqual(perl(check, *args).returncode, 0)
            marker = fixture.data / "writer.active"
            marker.touch(mode=0o600)
            log = Path(directory) / "checks"
            env = dict(os.environ, CHECK_LOG=str(log), REQUIRE_MARKER=str(marker))
            rdb = fake_tool(directory, "valkey-check-rdb")
            for code in (0, 1):
                checker = fake_tool(directory, "valkey-check-aof", code)
                result = perl('integrity_check(shift, shift, shift, int(shift), int(shift), int(shift), shift);',
                              fixture.data, rdb, checker, fixture.uid, fixture.gid,
                              fixture.device(), fixture.mount, env=env)
                self.assertEqual(result.returncode == 0, code == 0, result.stderr)
                self.assertEqual(json.loads(log.read_text().splitlines()[-1]),
                                 ["valkey-check-aof", str(aof / "appendonly.aof.manifest")])
                self.assertTrue(marker.is_file())
            base.unlink()
            self.assertNotEqual(perl(check, *args).returncode, 0)

    def test_native_checkers_receive_dump_and_full_manifest_without_repair_flags(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-check-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            tools = Path(directory) / "tools"
            tools.mkdir()
            rdb = fake_tool(tools, "valkey-check-rdb")
            aof = fake_tool(tools, "valkey-check-aof")
            log = Path(directory) / "calls.jsonl"
            fake_sync(tools)
            env = dict(os.environ, CHECK_LOG=str(log), REQUIRE_MARKER=str(fixture.data / "writer.active"),
                       PATH=str(tools) + os.pathsep + os.environ["PATH"])
            check = 'integrity_check(shift, shift, shift, int(shift), int(shift), int(shift), shift);'
            marker_check = (
                'create_marker(shift, shift, int(shift), int(shift), int(shift)); '
                'integrity_check(shift, shift, shift, int(shift), int(shift), int(shift), shift);'
            )
            result = perl(marker_check, fixture.data / "writer.active", fixture.data,
                          fixture.uid, fixture.gid, fixture.device(), fixture.data,
                          rdb, aof, fixture.uid, fixture.gid, fixture.device(), fixture.mount,
                          env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(calls, [
                ["valkey-check-rdb", str(fixture.data / "dump.rdb")],
                ["valkey-check-aof", str(fixture.data / "appendonlydir/appendonly.aof.manifest")],
            ])
            failed_aof = fake_tool(tools, "valkey-check-aof", 1)
            marker = fixture.data / "writer.active"
            failure = perl(check, fixture.data, rdb, failed_aof, fixture.uid,
                           fixture.gid, fixture.device(), fixture.mount, env=env)
            self.assertNotEqual(failure.returncode, 0)
            self.assertTrue(marker.is_file(), "failed integrity checks must retain the exclusive marker")
            self.assertNotIn("--fix", log.read_text())

    def test_lock_stays_held_across_child_and_signal_shutdown_cleans_only_after_checks(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-supervise-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            tools = Path(directory) / "tools"
            tools.mkdir()
            rdb = fake_tool(tools, "valkey-check-rdb")
            aof = fake_tool(tools, "valkey-check-aof")
            fake_sync(tools)
            log = Path(directory) / "calls.jsonl"
            server = tools / "fake-valkey-server"
            events = Path(directory) / "server-events"
            server.write_text(
                "#!/usr/bin/env python3\n"
                "import os, signal, time\n"
                "p=os.environ['SERVER_EVENTS']\n"
                "open(p,'w').write('started\\n')\n"
                "def stop(sig, frame):\n"
                " open(p,'a').write('signal='+str(sig)+'\\n')\n"
                " raise SystemExit(0)\n"
                "signal.signal(signal.SIGTERM, stop)\n"
                "signal.signal(signal.SIGINT, stop)\n"
                "while True: time.sleep(0.1)\n"
            )
            server.chmod(0o755)
            env = dict(os.environ, CHECK_LOG=str(log), REQUIRE_MARKER=str(fixture.data / "writer.active"),
                       SERVER_EVENTS=str(events), PATH=str(tools) + os.pathsep + os.environ["PATH"])
            runner = (
                'my($data,$uid,$gid,$rdb,$aof,$root,$server)=@ARGV; '
                'my @i=stat($data); my $lock=acquire_lock("$data/writer.lock",$uid,$gid,$i[0]); '
                'my $marker=create_marker("$data/writer.active",$data,$uid,$gid,$i[0]); '
                'supervise($data,$marker,$lock,$uid,$gid,$i[0],$rdb,$aof,$root,$server);'
            )
            process = subprocess.Popen(
                ["perl", "-e", "require shift; " + runner, str(GUARD), *map(str, (
                    fixture.data, fixture.uid, fixture.gid, rdb, aof, fixture.mount, server))],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
            )
            marker = fixture.data / "writer.active"
            try:
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and not events.exists():
                    if process.poll() is not None:
                        break
                    time.sleep(0.05)
                self.assertTrue(events.exists(), "child did not start")
                self.assertTrue(marker.is_file())
                contender = perl(
                    'my @i=stat(shift); acquire_lock(shift, int(shift), int(shift), $i[0]);',
                    fixture.data, fixture.data / "writer.lock", fixture.uid, fixture.gid,
                )
                self.assertNotEqual(contender.returncode, 0, "second writer acquired the lock while child ran")
                process.send_signal(signal.SIGTERM)
                stdout, stderr = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 0, stdout + stderr)
                self.assertIn("signal=15", events.read_text())
                self.assertFalse(marker.exists(), "clean signal shutdown must clear its marker after integrity")
                self.assertEqual(len(log.read_text().splitlines()), 2)
                reopened = perl(
                    'my @i=stat(shift); acquire_lock(shift, int(shift), int(shift), $i[0]);',
                    fixture.data, fixture.data / "writer.lock", fixture.uid, fixture.gid,
                )
                self.assertEqual(reopened.returncode, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=10)

    def test_unclean_child_exit_retains_marker_and_skips_integrity_cleanup(self):
        with tempfile.TemporaryDirectory(prefix="immich-valkey-unclean-") as directory:
            fixture = Fixture(Path(directory) / "pvc")
            tools = Path(directory) / "tools"
            tools.mkdir()
            rdb = fake_tool(tools, "valkey-check-rdb")
            aof = fake_tool(tools, "valkey-check-aof")
            fake_sync(tools)
            log = Path(directory) / "calls.jsonl"
            env = dict(os.environ, CHECK_LOG=str(log), PATH=str(tools) + os.pathsep + os.environ["PATH"])
            runner = (
                'my($data,$uid,$gid,$rdb,$aof,$root,$server)=@ARGV; '
                'my @i=stat($data); my $lock=acquire_lock("$data/writer.lock",$uid,$gid,$i[0]); '
                'my $marker=create_marker("$data/writer.active",$data,$uid,$gid,$i[0]); '
                'supervise($data,$marker,$lock,$uid,$gid,$i[0],$rdb,$aof,$root,$server);'
            )
            failed_server = Path(directory) / "exit-failed"
            failed_server.write_text("#!/bin/sh\nexit 7\n")
            failed_server.chmod(0o755)
            result = subprocess.run(
                ["perl", "-e", "require shift; " + runner, str(GUARD), *map(str, (
                    fixture.data, fixture.uid, fixture.gid, rdb, aof, fixture.mount, failed_server))],
                capture_output=True, text=True, timeout=10, env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue((fixture.data / "writer.active").is_file())
            self.assertFalse(log.exists(), "unclean process exit must not run clean integrity/release checks")

    def test_server_arguments_force_durable_plain_resp_multipart_aof(self):
        result = perl('use JSON::PP; print JSON::PP->new->encode([valkey_command(shift)]);', "/data/immich-valkey")
        self.assertEqual(result.returncode, 0, result.stderr)
        args = json.loads(result.stdout)
        options = dict(zip(args[1::2], args[2::2]))
        self.assertEqual(options["--dir"], "/data/immich-valkey")
        self.assertEqual(options["--appendonly"], "yes")
        self.assertEqual(options["--appendfsync"], "always")
        self.assertEqual(options["--aof-use-rdb-preamble"], "no")
        self.assertEqual(options["--aof-load-truncated"], "no")
        self.assertEqual(options["--daemonize"], "no")
        self.assertNotIn("--bind", args)
        self.assertNotIn("--fix", args)

    def test_effective_group_check_uses_primary_gid_and_tolerates_nonroot_supplementary_groups(self):
        check = 'die "unexpected primary group" unless primary_gid(shift) == 65534;'
        self.assertEqual(perl(check, "65534 1000 2000").returncode, 0)
        self.assertNotEqual(perl(check, "1000 65534").returncode, 0)


if __name__ == "__main__":
    unittest.main()
