#!/usr/bin/env python3
"""Exercise backup publication and failure handling without live credentials."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/fleet"
DUMP = "CREATE TABLE example (id int);\n-- Dump completed on 2026-10-03 00:00:00\n"


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.backups = self.root / "backups"
        self.backups.mkdir()
        self.probes = self.root / "probes"
        self.delays = self.root / "delays"
        self.configure_database(0)
        self.write_tool("sleep", f"""
import sys
from pathlib import Path
with Path({str(self.delays)!r}).open("a") as log:
    print(sys.argv[1], file=log)
""")
        self.write_tool("mysqldump", f"""
import sys
from pathlib import Path
assert '--max-allowed-packet=512M' in sys.argv
assert '--single-transaction' in sys.argv
target = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('--result-file='))
Path(target).write_text({DUMP!r})
""")
        self.expired = self.backups / "fleet-20200101T000000Z"
        self.expired.mkdir()
        (self.expired / "fleet.sql").write_text("old recovery copy")
        old = time.time() - 15 * 86400
        os.utime(self.expired, (old, old))

    def write_tool(self, name, body):
        tool = self.bin / name
        tool.write_text("#!/usr/bin/env python3\n" + body)
        tool.chmod(0o755)

    def configure_database(self, failed_probes):
        self.write_tool("mysql", f"""
import sys
from pathlib import Path
assert sys.argv[1:] == [
    "--defaults-extra-file=/run/secrets/fleet-backup/client.cnf",
    "--connect-timeout=3", "--skip-reconnect", "--batch", "--skip-column-names",
    "--database=fleet", "--execute=SELECT 1",
]
probe_log = Path({str(self.probes)!r})
with probe_log.open("a") as log:
    print("probe", file=log)
if len(probe_log.read_text().splitlines()) <= {failed_probes}:
    raise SystemExit(1)
""")

    def run_backup(self):
        return subprocess.run(
            ["bash", str(APP / "backup.sh"), str(self.backups)],
            env={**os.environ, "PATH": str(self.bin) + os.pathsep + os.environ["PATH"]},
            text=True, capture_output=True, check=False, timeout=10)

    def test_transient_connect_failure_retries_before_the_dump(self):
        self.configure_database(3)
        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.probes.read_text().splitlines(), ["probe"] * 4)
        self.assertEqual(self.delays.read_text().splitlines(), ["1", "2", "3"])
        self.assertEqual(len(list(self.backups.iterdir())), 1)
        self.assertFalse(self.expired.exists())

    def test_failed_database_preflight_never_dumps_or_prunes(self):
        self.configure_database(5)
        attempted_dump = self.root / "dump-attempted"
        self.write_tool("mysqldump", f"from pathlib import Path\nPath({str(attempted_dump)!r}).touch()\n")
        result = self.run_backup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not establish an authenticated database connection", result.stderr)
        self.assertEqual(self.probes.read_text().splitlines(), ["probe"] * 5)
        self.assertEqual(self.delays.read_text().splitlines(), ["1", "2", "3", "4"])
        self.assertFalse(attempted_dump.exists())
        self.assertEqual(list(self.backups.iterdir()), [self.expired])
        self.assertEqual((self.expired / "fleet.sql").read_text(), "old recovery copy")

    def test_complete_set_is_verified_before_atomic_publication_and_pruning(self):
        self.write_tool("mv", f"""
import hashlib
import os
from pathlib import Path
import sys
assert sys.argv[1:3] == ['-T', '--']
source = Path(sys.argv[3])
assert sorted(p.name for p in source.iterdir()) == ['fleet.sql', 'fleet.sql.sha256']
assert hashlib.sha256((source / 'fleet.sql').read_bytes()).hexdigest() == (source / 'fleet.sql.sha256').read_text().split()[0]
os.execv({shutil.which("mv")!r}, [{shutil.which("mv")!r}] + sys.argv[1:])
""")
        recent = self.backups / "fleet-20261002T000000Z"
        recent.mkdir()
        unrelated = self.backups / "keep-me"
        unrelated.mkdir()
        result = self.run_backup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.expired.exists())
        self.assertTrue(recent.exists())
        self.assertTrue(unrelated.exists())
        published = [p for p in self.backups.glob("fleet-*") if p != recent]
        self.assertEqual(len(published), 1)
        self.assertEqual((published[0] / "fleet.sql").read_text(), DUMP)
        self.assertEqual((published[0] / "fleet.sql.sha256").read_text().split()[0],
                         hashlib.sha256(DUMP.encode()).hexdigest())
        self.assertEqual(list(self.backups.glob(".pending-*")), [])

    def test_dump_failures_never_publish_or_prune(self):
        attempted_dump = self.root / "dump-attempted"
        for body in ("raise SystemExit(1)", "", "SELECT 1;\n"):
            with self.subTest(body=body):
                attempted_dump.unlink(missing_ok=True)
                self.write_tool("mysqldump", f"""
import sys
from pathlib import Path
with Path({str(attempted_dump)!r}).open("a") as log:
    print("dump", file=log)
target = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('--result-file='))
Path(target).write_text({(body if body != "raise SystemExit(1)" else DUMP)!r})
{body if body == "raise SystemExit(1)" else ""}
""")
                result = self.run_backup()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(attempted_dump.read_text().splitlines(), ["dump"])
                self.assertEqual(list(self.backups.iterdir()), [self.expired])

    def test_checksum_failure_never_publishes_or_prunes(self):
        self.write_tool("sha256sum", f"""
import os
import sys
if '--check' in sys.argv:
    raise SystemExit(1)
os.execv({shutil.which("sha256sum")!r}, [{shutil.which("sha256sum")!r}] + sys.argv[1:])
""")
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertEqual(list(self.backups.iterdir()), [self.expired])

    def test_publication_collision_preserves_existing_backup_and_prevents_pruning(self):
        self.write_tool("date", "print('20200101T000000Z')")
        self.assertNotEqual(self.run_backup().returncode, 0)
        self.assertEqual(list(self.backups.iterdir()), [self.expired])
        self.assertEqual((self.expired / "fleet.sql").read_text(), "old recovery copy")

    def test_postsync_and_nightly_jobs_share_the_tested_pod_contract(self):
        job = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(APP / "backup-job.yaml")], text=True))
        cron = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(APP / "backup-cronjob.yaml")], text=True))
        self.assertEqual(job["metadata"]["annotations"]["argocd.argoproj.io/hook"], "PostSync")
        self.assertEqual(job["spec"]["template"], cron["spec"]["jobTemplate"]["spec"]["template"])
        self.assertEqual(job["spec"]["template"]["spec"]["nodeSelector"],
                         {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"})

        rendered_yaml = subprocess.check_output(["kubectl", "kustomize", str(APP)], text=True)
        rendered = json.loads(subprocess.check_output(
            ["yq", "eval-all", "-o=json", "[.]", "-"], input=rendered_yaml, text=True))
        scheduled, = [item for item in rendered if item.get("kind") == "CronJob"
                      and item["metadata"]["name"] == "fleet-mysql-backup"]
        initial, = [item for item in rendered if item.get("kind") == "Job"
                    and item["metadata"]["name"] == "fleet-mysql-backup-initial"]
        self.assertEqual(scheduled["metadata"]["labels"]["homelab.stuhlmuller.dev/batch"], "exclusive")
        self.assertEqual(scheduled["spec"]["schedule"], "45 3 * * *")
        self.assertEqual(scheduled["spec"]["timeZone"], "America/Los_Angeles")
        self.assertEqual(scheduled["spec"]["concurrencyPolicy"], "Forbid")
        self.assertEqual(scheduled["spec"]["startingDeadlineSeconds"], 3600)
        self.assertEqual(scheduled["spec"]["jobTemplate"]["spec"]["activeDeadlineSeconds"], 600)
        cron_template = scheduled["spec"]["jobTemplate"]["spec"]["template"]
        self.assertEqual(cron_template["metadata"]["labels"]["homelab.stuhlmuller.dev/batch"], "exclusive")
        self.assertEqual(cron_template["spec"]["affinity"], {
            "podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
                "topologyKey": "kubernetes.io/hostname", "namespaceSelector": {},
                "labelSelector": {"matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}},
            }]},
        })
        self.assertEqual(initial["metadata"]["labels"]["homelab.stuhlmuller.dev/batch"], "exclusive")
        self.assertEqual(cron_template, initial["spec"]["template"])


if __name__ == "__main__":
    unittest.main()
