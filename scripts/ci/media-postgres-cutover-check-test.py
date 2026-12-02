#!/usr/bin/env python3
"""Exercise the live evidence required by the media PostgreSQL cutover gate."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from os import environ
from pathlib import Path
import runpy
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest


CHECK = runpy.run_path(str(Path(__file__).with_name("media-postgres-cutover-check.py")))
SCHEDULED = "2026-12-03T12:45:00Z"
NOW = datetime(2026, 12, 3, 13, tzinfo=timezone.utc)


class CutoverEvidence(unittest.TestCase):
    def setUp(self):
        self.cron = {"metadata": {"uid": "verifier-cron-uid"}, "spec": {"suspend": False},
                     "status": {"lastScheduleTime": SCHEDULED}}
        self.backup = {"status": {"lastSuccessfulTime": "2026-12-03T11:00:30Z"}}
        self.job = {
            "metadata": {
                "annotations": {"batch.kubernetes.io/cronjob-scheduled-timestamp": "2026-12-03T04:45:00-08:00"},
                "ownerReferences": [{"kind": "CronJob", "controller": True, "uid": "verifier-cron-uid"}],
            },
            "status": {
                "conditions": [{"type": "Complete", "status": "True"}],
                "completionTime": "2026-12-03T12:46:30Z",
            },
            "spec": {"template": {"spec": {
                "automountServiceAccountToken": False,
                "containers": [{"securityContext": {"seccompProfile": {
                    "localhostProfile": "profiles/media-postgres-unix-only.json",
                }}}],
                "volumes": [
                    {"persistentVolumeClaim": {"claimName": "data-media-postgres-0", "readOnly": True}},
                    {"persistentVolumeClaim": {"claimName": "media-postgres-qnap"}},
                ],
            }}},
        }

    def accepted(self):
        return CHECK["qualified_restore"](self.cron, [self.job], self.backup, NOW)

    def test_completed_latest_scheduled_job_on_target(self):
        self.assertTrue(self.accepted())

    def test_requires_recent_backup_before_rehearsal(self):
        for timestamp in ("2026-12-02T11:00:30Z", "2026-12-03T12:59:00Z"):
            with self.subTest(timestamp=timestamp):
                self.backup["status"]["lastSuccessfulTime"] = timestamp
                self.assertFalse(self.accepted())

    def test_rejects_unfinished_and_unowned_jobs(self):
        job = deepcopy(self.job)
        self.job["status"]["conditions"] = []
        self.assertFalse(self.accepted())
        self.job = job
        self.job["metadata"]["ownerReferences"][0]["uid"] = "different-cron-uid"
        self.assertFalse(self.accepted())

    def test_rejects_an_old_run_or_different_destination(self):
        self.cron["status"]["lastScheduleTime"] = "2026-12-03T12:55:00Z"
        self.assertFalse(self.accepted())
        self.cron["status"]["lastScheduleTime"] = SCHEDULED
        self.job["spec"]["template"]["spec"]["volumes"][1]["persistentVolumeClaim"]["claimName"] = "scratch"
        self.assertFalse(self.accepted())


class ColdCopy(unittest.TestCase):
    def test_copy_and_retry(self):
        manifest = Path(CHECK["WRITER"]).read_text()
        script = manifest.split("- name: import-stopped-database", 1)[1].split("            - |\n", 1)[1]
        script = dedent(script.split("\n          resources:", 1)[0])
        with TemporaryDirectory(prefix="media-pg-cutover-") as scratch:
            self.exercise_copy(script, Path(scratch))

    def exercise_copy(self, script, root):
        source = root / "source" / "pgdata"
        target, shims = root / "target", root / "shims"
        source.mkdir(0o700, parents=True)
        target.mkdir()
        shims.mkdir()
        (source / "PG_VERSION").write_text("14\n")
        (source / "table").write_text("original rows\n")
        control = ("Database system identifier: 778899\nDatabase cluster state: shut down\n"
                   "Latest checkpoint location: 0/1048\n")
        (source / "control").write_text(control)
        scripts = {
            "pg_controldata": 'exec cat "$1/control"',
            "initdb": '[ "$1" = "--sync-only" ] && [ -s "${2#--pgdata=}/PG_VERSION" ]',
            "sync": '[ "$1" = "-f" ] && [ -d "$2/pgdata" ]',
            "stat": f'test "$({which("stat")} -c %a "$3")" = 700 && printf "65534:65534:700\\n"',
        }
        for name, body in scripts.items():
            path = shims / name
            path.write_text(f"#!/bin/sh\n{body}\n")
            path.chmod(0o700)
        script = (script.replace("/var/lib/postgresql/data", str(target))
                        .replace("/source/pgdata", str(source))
                        .replace("/source/.logical", f"{source.parent}/.logical"))
        process_env = dict(environ, PATH=f"{shims}:{environ['PATH']}")
        data = target / "pgdata"
        receipt = target / ".restore-verification"

        def run(expected_stage=None):
            result = subprocess.run(["bash", "-ec", script], env=process_env, check=False,
                                    text=True, capture_output=True, timeout=10)
            if expected_stage:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"stopped at {expected_stage}", result.stderr)
            else:
                self.assertEqual(result.returncode, 0, result.stderr)

        for offset in (-30, 1, -1):
            stamp = datetime.now(timezone.utc) + timedelta(hours=offset)
            receipt.write_text(f"databases=6\ncompleted_at={stamp:%Y-%m-%dT%H:%M:%SZ}\n")
            if offset != -1:
                run("rehearsal")
        (source / "control").write_text(control.replace("shut down", "in production"))
        run("source")
        (source / "control").write_text(control)
        (source / "postmaster.pid").touch()
        run("source")
        (source / "postmaster.pid").unlink()
        (source / "unsafe-link").symlink_to("table")
        run("source")
        (source / "unsafe-link").unlink()
        (target / ".qnap-copy").mkdir()
        run()
        self.assertFalse((target / ".qnap-copy").exists())
        self.assertEqual((data / "table").read_text(), (source / "table").read_text())
        self.assertIn("source_checkpoint=0/1048", (data / ".qnap-cutover").read_text())
        receipt.unlink()
        (data / "table").write_text("new QNAP rows\n")
        run()
        self.assertEqual((data / "table").read_text(), "new QNAP rows\n")
        (data / ".qnap-cutover").unlink()
        run("inspect")
        (data / ".logical-restore-complete").write_text("20261203T110000Z\n")
        run()
        (target / ".logical-restore-in-progress").touch()
        run("inspect")


if __name__ == "__main__":
    unittest.main()
