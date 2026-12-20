"""Check PostgreSQL backup publication and the unused Immich NFSv4.1 target."""

import json
import os
import shlex
import subprocess
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

APPS = Path(__file__).resolve().parents[2] / "clusters/homelab/apps"


def listing(entries):
    return "".join(f"{index}; 1259 16384 {kind} {schema} {table} immich\n"
                   for index, (kind, schema, table) in enumerate(entries, 1))


class ImmichBackupTests(unittest.TestCase):
    app = "immich"
    tables = ("user", "asset", "album", "kysely_migrations")
    destination = "/library/postgres-dumps"
    secret_path = "/run/immich-secrets/admin-password"

    @classmethod
    def setUpClass(cls):
        manifest = subprocess.check_output(["yq", "-o=json", ".", str(APPS / cls.app / "backup.yaml")], text=True, timeout=10)
        cls.command = json.loads(manifest)["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["command"]

    def setUp(self):
        fixture = TemporaryDirectory(prefix=f"{self.app}-backup-test-")
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.backups = self.root / "dumps"
        self.backups.mkdir()
        self.expired = self.backups / f"{self.app}-20000101T000000Z.dump"
        self.storage = self.root / "uploads"
        self.storage.mkdir()
        self.expired_file = self.expired
        if self.app == "sure":
            self.expired.mkdir()
            self.expired_file = self.expired / "database.dump"
        self.expired_file.write_text("old complete archive", encoding="utf-8")
        old = time.time() - (20 * 86400)
        os.utime(self.expired, (old, old))
        self.password = self.root / "fixture-password"
        self.password.write_text("synthetic-password\n", encoding="utf-8")
        self.probes = self.root / "probes"
        self.delays = self.root / "delays"
        self.dumps = self.root / "dumps-attempted"
        self.configure_database(0)
        self.entries = [(kind, "public", table) for table in self.tables for kind in ("TABLE", "TABLE DATA")]
        self.configure_dump(0)

    def fake(self, name, script):
        executable = self.root / name
        executable.write_text("#!/bin/sh\nset -eu\n" + script + "\n", encoding="utf-8")
        executable.chmod(0o700)

    def configure_database(self, failed_probes):
        probe_log = shlex.quote(str(self.probes))
        self.fake("psql", f"""
test "$PGCONNECT_TIMEOUT" = 3
test "$PGPASSWORD" = synthetic-password
test "$#" -eq 7
test "$1 $2 $3 $4 $5 $6 $7" = "-XAtqw --host={self.app}-postgres --username=postgres --dbname={self.app} -v ON_ERROR_STOP=1 --command=SELECT 1"
printf 'probe\\n' >>{probe_log}
count=0
while IFS= read -r _; do count=$((count + 1)); done <{probe_log}
test "$count" -gt {failed_probes}
""")

    def configure_dump(self, exit_status):
        self.fake("pg_dump", f"""
printf 'dump\\n' >>{shlex.quote(str(self.dumps))}
for arg; do case "$arg" in --file=*) printf fixture > "${{arg#--file=}}";; esac; done
exit {exit_status}
""")

    def run_job(self, toc, *, list_status=0):
        pg_restore_args = "--list --schema=public " + " ".join(f"--table={table}" for table in self.tables)
        self.fake("pg_restore", f'test "$1 $2 $3 $4 $5 $6" = "{pg_restore_args}"\n'
                  f"printf '%s' {shlex.quote(toc)}\nexit {list_status}")
        script = self.command[-1].replace(self.destination, str(self.backups)).replace(
            self.secret_path, str(self.password)
        ).replace("tar -C /storage ", f"tar -C {shlex.quote(str(self.storage))} ")
        # A shell builtin can bypass a sleep executable on PATH.
        sleep_stub = f'sleep() {{ printf "%s\\n" "$1" >>{shlex.quote(str(self.delays))}; }}'
        return subprocess.run(
            [*self.command[:-1], f"{sleep_stub}\n{script}"],
            env={**os.environ, "PATH": os.pathsep.join((str(self.root), os.environ["PATH"]))},
            check=False, capture_output=True, text=True, timeout=10,
        )

    def test_initialized_library_including_empty_tables_can_publish(self):
        result = self.run_job(listing(self.entries))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.expired.exists())
        [published] = list(self.backups.iterdir())
        self.assertRegex(published.name, r"^immich-\d{8}T\d{6}Z\.dump$")
        self.assertEqual(published.read_text(encoding="utf-8"), "fixture")

    def test_transient_connect_failure_retries_before_the_dump(self):
        self.configure_database(3)
        result = self.run_job(listing(self.entries))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.probes.read_text().splitlines(), ["probe"] * 4)
        self.assertEqual(self.delays.read_text().splitlines(), ["1", "2", "3"])
        self.assertEqual(self.dumps.read_text().splitlines(), ["dump"])
        self.assertFalse(self.expired.exists())

    def test_failed_database_preflight_never_dumps_or_prunes(self):
        self.configure_database(5)
        result = self.run_job(listing(self.entries))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not establish an authenticated database connection", result.stderr)
        self.assertEqual(self.probes.read_text().splitlines(), ["probe"] * 5)
        self.assertEqual(self.delays.read_text().splitlines(), ["1", "2", "3", "4"])
        self.assertFalse(self.dumps.exists())
        self.assertEqual(list(self.backups.iterdir()), [self.expired])

    def test_missing_credential_stops_before_database_access(self):
        self.password.unlink()
        result = self.run_job(listing(self.entries))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("database credential is unavailable", result.stderr)
        self.assertFalse(self.probes.exists())
        self.assertFalse(self.dumps.exists())
        self.assertEqual(list(self.backups.iterdir()), [self.expired])

    def test_failed_dump_after_authenticated_probe_is_never_retried(self):
        self.configure_dump(1)
        result = self.run_job(listing(self.entries))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.probes.read_text().splitlines(), ["probe"])
        self.assertEqual(self.dumps.read_text().splitlines(), ["dump"])
        self.assertEqual(list(self.backups.iterdir()), [self.expired])
        self.assertEqual(self.expired_file.read_text(encoding="utf-8"), "old complete archive")

    def test_invalid_application_archives_never_publish_or_prune(self):
        for label, entries, status in (
            ("extensions only", [("EXTENSION", "-", "vchord")], 0),
            ("missing data entry", self.entries[:-1], 0),
            ("wrong schema", [("TABLE", "other", "user"), *self.entries[1:]], 0),
            ("duplicate table entry", [self.entries[0], *self.entries], 0),
            ("failed archive listing", self.entries, 1),
        ):
            with self.subTest(case=label):
                result = self.run_job(listing(entries), list_status=status)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(list(self.backups.iterdir()), [self.expired])
                self.assertEqual(self.expired_file.read_text(encoding="utf-8"), "old complete archive")


class SureBackupTests(ImmichBackupTests):
    app = "sure"
    tables = ("accounts", "families", "users", "schema_migrations")
    destination = "/backups"
    secret_path = "/run/sure-secrets/password"

    def test_initialized_library_including_empty_tables_can_publish(self):
        result = self.run_job(listing(self.entries))
        self.assertEqual(result.returncode, 0, result.stderr)
        [published] = list(self.backups.iterdir())
        self.assertRegex(published.name, r"^sure-\d{8}T\d{6}Z$")
        self.assertEqual((published / "database.dump").read_text(), "fixture")
        self.assertTrue((published / "storage.tar.gz").is_file())

    def test_invalid_upload_archive_never_publishes_or_prunes(self):
        self.fake("tar", 'if [ "$1" = -tzf ]; then exit 1; fi')
        result = self.run_job(listing(self.entries))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(self.backups.iterdir()), [self.expired])


class ImmichPostgresTargetTests(unittest.TestCase):
    def test_retained_nfs41_claim_has_no_consumer(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APPS / "immich")], timeout=10)
        resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=rendered, timeout=10))
        claims = {item["metadata"]["name"]: item for item in resources
                  if item["kind"] == "PersistentVolumeClaim"}
        self.assertEqual(set(claims), {
            "immich-library", "immich-postgres-local", "immich-postgres-qnap",
            "immich-postgres-data-nfs41", "immich-valkey-data-nfs41",
        })
        self.assertEqual(claims["immich-postgres-qnap"]["spec"]["storageClassName"], "nfs-default")
        self.assertEqual(claims["immich-postgres-local"]["spec"]["volumeName"], "immich-postgres-local")

        name = "immich-postgres-data-nfs41"
        target = claims[name]
        self.assertEqual(target["metadata"]["namespace"], "immich")
        self.assertEqual(target["metadata"]["annotations"], {
            "argocd.argoproj.io/sync-options": "Prune=false,Delete=false",
            "argocd.argoproj.io/sync-wave": "-2",
        })
        self.assertEqual(target["spec"], {
            "accessModes": ["ReadWriteOnce"],
            "storageClassName": "qnap-nfs41-retain",
            "resources": {"requests": {"storage": "20Gi"}},
        })

        def mounted_claims(pod_spec):
            return {volume["persistentVolumeClaim"]["claimName"]
                    for volume in pod_spec.get("volumes", []) if "persistentVolumeClaim" in volume}

        writer, = [resource for resource in resources if resource["kind"] == "StatefulSet"
                   and resource["metadata"]["name"] == "immich-postgres"]
        self.assertEqual(mounted_claims(writer["spec"]["template"]["spec"]), {"immich-postgres-local"})

        for resource in resources:
            spec = resource.get("spec", {})
            if resource["kind"] == "CronJob":
                spec = spec["jobTemplate"]["spec"]
            pod = spec.get("template", {}).get("spec", spec)
            self.assertNotIn(name, mounted_claims(pod))


if __name__ == "__main__":
    unittest.main()
