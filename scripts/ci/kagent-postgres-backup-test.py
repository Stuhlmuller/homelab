#!/usr/bin/env python3
"""Synthetic capture failure cases and inactive Kustomize policy composition."""

from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "clusters/homelab/apps/kagent"
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def documents(raw):
    converted = subprocess.check_output(["yq", "-o=json", "-I=0", ".", "-"], input=raw)
    return [json.loads(line) for line in converted.splitlines() if line.strip()]


class CaptureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.bin = Path(temporary.name)
        cls.tool("date", f"print({STAMP!r})\n")
        cls.tool(
            "pg_dumpall",
            """
import os,sys
assert '--no-role-passwords' in sys.argv and '--globals-only' in sys.argv
connection=next(x for x in sys.argv if x.startswith('--database='))
assert 'passfile=' in connection and 'password=' not in connection
print('CREATE ROLE synthetic_owner;')
if os.environ['SYNTHETIC_MODE']=='globals':raise SystemExit(1)
""",
        )
        cls.tool(
            "pg_dump",
            """
import os,sys
from pathlib import Path
assert '--format=custom' in sys.argv and '--lock-wait-timeout=5s' in sys.argv
path=Path(next(x.split('=',1)[1] for x in sys.argv if x.startswith('--file=')))
path.write_bytes(b'SYNTHETIC CUSTOM DUMP')
if os.environ['SYNTHETIC_MODE']=='dump':raise SystemExit(1)
""",
        )
        cls.tool(
            "pg_restore",
            """
import os,sys
assert sys.argv[1]=='--list'
if os.environ['SYNTHETIC_MODE']=='archive':raise SystemExit(1)
""",
        )
        cls.tool(
            "sha256sum",
            """
import hashlib,os,sys
from pathlib import Path
if '--check' in sys.argv:
 if os.environ['SYNTHETIC_MODE']=='checksum':raise SystemExit(1)
 for line in Path('SHA256SUMS').read_text().splitlines():
  digest,name=line.split('  ',1)
  assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
else:
 for name in sys.argv[1:]:print(hashlib.sha256(Path(name).read_bytes()).hexdigest()+'  '+name)
""",
        )
        cls.tool(
            "sync",
            "import sys\nfrom pathlib import Path\nassert sys.argv[1]=='-f'\nassert Path(sys.argv[2]).is_dir()\n",
        )
        cls.tool(
            "mv",
            """
import os,sys
from pathlib import Path
assert sys.argv[1:4]==['-T','--no-clobber','--']
src,dst=map(Path,sys.argv[4:])
if os.environ['SYNTHETIC_MODE']=='collision':
 dst.mkdir();(dst/'sentinel').write_text('concurrent retained set')
if not dst.exists():src.rename(dst)
""",
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.work = self.root / "work"
        self.work.mkdir()
        self.backup = self.root / "backup"
        self.backup.mkdir()
        self.fixture = b"synthetic:password\\with-escape"
        self.mounts = self.root / "mounts"
        self.mounts.write_text(
            f"nas:/synthetic {self.backup} nfs4 rw,hard,vers=4.1,local_lock=none 0 0\n"
        )
        self.completed = self.backup / "logical-backups" / STAMP
        self.previous = self.backup / "logical-backups" / "20200101T000000Z"
        self.previous.mkdir(parents=True)
        (self.previous / "sentinel").write_text("retained original")
        self.mode = "success"

    @classmethod
    def tool(cls, name, code):
        path = cls.bin / name
        path.write_text("#!/usr/bin/env python3\n" + code)
        path.chmod(0o755)

    def capture(self):
        # Model the file projection with a private pipe, including empty input.
        reader, writer = os.pipe()
        self.addCleanup(os.close, reader)
        with os.fdopen(writer, "wb") as stream:
            stream.write(self.fixture)
        script = (BASE / "backup" / "capture.sh").read_text()
        for original, target in [
            ("/run/secrets/kagent-postgres/password", f"/dev/fd/{reader}"),
            ("/proc/mounts", self.mounts),
            ("/backup", self.backup),
            ("/work", self.work),
        ]:
            script = script.replace(original, str(target))
        return subprocess.run(
            ["sh", "-c", script],
            pass_fds=(reader,),
            capture_output=True,
            timeout=10,
            env={
                **os.environ,
                "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                "SYNTHETIC_MODE": self.mode,
            },
        )

    def assert_private_failure(self):
        result = self.capture()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"")
        self.assertEqual((self.previous / "sentinel").read_text(), "retained original")
        self.assertFalse((self.work / "pgpass").exists())

    def test_complete_set_matches_existing_offsite_contract(self):
        result = self.capture()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout + result.stderr, b"")
        self.assertEqual(
            {p.name for p in self.completed.iterdir()},
            {"globals.sql", "kagent.dump", "SHA256SUMS"},
        )
        self.assertFalse((self.work / "pgpass").exists())
        self.assertTrue(self.previous.exists())
        spec = importlib.util.spec_from_file_location(
            "application_backup_kagent_test", ROOT / "scripts/application-backup.py"
        )
        app = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(app)
        workspace = self.root / "publication"
        workspace.mkdir(mode=0o700)
        prepared = app.prepare(self.completed, workspace, "kagent")
        self.assertEqual(
            (prepared / "kagent.dump").read_bytes(), b"SYNTHETIC CUSTOM DUMP"
        )

    def test_no_completed_set_after_producer_or_verifier_failure(self):
        for mode in ("globals", "dump", "archive", "checksum"):
            with self.subTest(mode=mode):
                self.mode = mode
                self.assert_private_failure()
                self.assertFalse(self.completed.exists())
        self.assertTrue(list(self.previous.parent.glob(".*.partial.*")))

    def test_existing_completed_set_never_overwritten(self):
        self.completed.mkdir()
        (self.completed / "sentinel").write_text("keep completed")
        self.assert_private_failure()
        self.assertEqual((self.completed / "sentinel").read_text(), "keep completed")

    def test_concurrent_destination_collision_fails_closed(self):
        self.mode = "collision"
        self.assert_private_failure()
        self.assertEqual(
            (self.completed / "sentinel").read_text(), "concurrent retained set"
        )

    def test_unsafe_mount_never_produces_a_capture(self):
        self.mounts.write_text(
            f"nas:/synthetic {self.backup} nfs4 rw,soft,vers=4.1,local_lock=all 0 0\n"
        )
        self.assert_private_failure()
        self.assertFalse(self.completed.exists())

    def test_empty_and_multiline_auth_fail_without_leaking(self):
        for kind, invalid in [
            ("empty", b""),
            ("placeholder", b"REPLACE_ME"),
            ("multiline", b"synthetic\nsecond-line"),
        ]:
            with self.subTest(kind=kind):
                self.fixture = invalid
                self.assert_private_failure()
                self.assertFalse(self.completed.exists())


CHART = BASE / "database-chart"
REPOSITORY = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres"
TEST_REF = REPOSITORY + ":18-bookworm@sha256:" + "a" * 64


def render(*options):
    return subprocess.run(
        [
            "helm",
            "template",
            "kagent-database",
            str(CHART),
            "--namespace",
            "kagent",
            *options,
        ],
        capture_output=True,
        check=False,
        timeout=30,
    )


def backup(ref):
    return render("--set", "backup.enabled=true", "--set-string", "image.ref=" + ref)


class ManifestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = documents(
            subprocess.check_output(["kubectl", "kustomize", str(BASE)])
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "kustomization.yaml").write_text(
                json.dumps(
                    {
                        "apiVersion": "kustomize.config.k8s.io/v1beta1",
                        "kind": "Kustomization",
                        "resources": [os.path.relpath(BASE, root)],
                        "components": [os.path.relpath(BASE / "backup", root)],
                    }
                )
            )
            cls.preview = documents(
                subprocess.check_output(
                    [
                        "kubectl",
                        "kustomize",
                        str(root),
                        "--load-restrictor",
                        "LoadRestrictionsNone",
                    ]
                )
            )

        result = backup(TEST_REF)
        result.check_returncode()
        cls.preview.extend(d for d in documents(result.stdout) if d is not None)

    def resource(self, kind, name):
        return next(
            item
            for item in self.preview
            if item["kind"] == kind and item["metadata"]["name"] == name
        )

    def test_no_active_capture_and_source_database_unchanged(self):
        self.assertFalse(
            any(
                d["kind"] == "CronJob"
                and d["metadata"]["name"] == "kagent-postgres-backup"
                for d in self.active
            )
        )
        active = next(
            d
            for d in self.active
            if d["kind"] == "Deployment" and d["metadata"]["name"] == "kagent-postgres"
        )
        self.assertEqual(active, self.resource("Deployment", "kagent-postgres"))

    def test_suspended_harbor_capture_has_only_existing_file_auth(self):
        job = self.resource("CronJob", "kagent-postgres-backup")
        self.assertTrue(job["spec"]["suspend"])
        self.assertEqual(job["spec"]["concurrencyPolicy"], "Forbid")
        pod = job["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertFalse(pod["enableServiceLinks"])
        self.assertEqual(pod["serviceAccountName"], "kagent-postgres-backup")
        container = pod["containers"][0]
        self.assertEqual(container["image"], TEST_REF)
        self.assertEqual(container["imagePullPolicy"], "Always")
        (term,) = pod["affinity"]["podAntiAffinity"][
            "requiredDuringSchedulingIgnoredDuringExecution"
        ]
        self.assertEqual(
            term,
            {
                "namespaceSelector": {},
                "topologyKey": "kubernetes.io/hostname",
                "labelSelector": {
                    "matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}
                },
            },
        )
        self.assertEqual(
            job["spec"]["jobTemplate"]["spec"]["template"]["metadata"]["labels"][
                "homelab.stuhlmuller.dev/batch"
            ],
            "exclusive",
        )
        self.assertNotIn("env", container)
        self.assertNotIn("envFrom", container)
        secrets = [v["secret"]["secretName"] for v in pod["volumes"] if "secret" in v]
        self.assertEqual(secrets, ["kagent-postgres"])
        auth = next(v["secret"] for v in pod["volumes"] if "secret" in v)
        self.assertEqual(auth["defaultMode"], 0o440)
        self.assertEqual(pod["securityContext"]["fsGroup"], 65534)
        work = next(v["emptyDir"] for v in pod["volumes"] if v["name"] == "work")
        self.assertEqual(work, {"medium": "Memory", "sizeLimit": "64Mi"})
        self.assertFalse(
            any(
                d["kind"] in ("Secret", "Role", "RoleBinding")
                and d["metadata"]["name"] == "kagent-postgres-backup"
                for d in self.preview
            )
        )
        code = next(v["configMap"]["name"] for v in pod["volumes"] if "configMap" in v)
        self.assertTrue(
            any(
                d["kind"] == "ConfigMap" and d["metadata"]["name"] == code
                for d in self.preview
            )
        )

    def test_runtime_image_required_for_activation(self):
        for options in ([], ["--set-string", "image.ref=" + TEST_REF]):
            result = render(*options)
            result.check_returncode()
            self.assertFalse([d for d in documents(result.stdout) if d is not None])
        for invalid in (
            "",
            REPOSITORY + ":18-bookworm",
            TEST_REF.replace("18-bookworm", "17-bookworm"),
            TEST_REF[:-1],
            TEST_REF.replace("harbor.stinkyboi.com/", ""),
        ):
            with self.subTest(invalid=invalid):
                self.assertNotEqual(backup(invalid).returncode, 0)
        other = TEST_REF.replace("a" * 64, "b" * 64)
        update = backup(other)
        update.check_returncode()
        (job,) = [d for d in documents(update.stdout) if d is not None]
        self.assertEqual(
            job["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0][
                "image"
            ],
            other,
        )

    def test_database_mtls_preserves_scoped_identity_and_port(self):
        identities = [
            "cluster.local/ns/kagent/sa/kagent-controller",
            "cluster.local/ns/kagent/sa/kagent-postgres-backup",
        ]
        allow = self.resource("AuthorizationPolicy", "kagent-postgres-allow")["spec"]
        deny = self.resource("AuthorizationPolicy", "kagent-postgres-deny")["spec"]
        self.assertEqual(
            allow["rules"][0]["from"][0]["source"]["principals"], identities
        )
        self.assertEqual(
            deny["rules"][0]["from"][0]["source"]["notPrincipals"], identities
        )
        self.assertEqual(allow["rules"][0]["to"][0]["operation"]["ports"], ["5432"])
        self.assertEqual(deny["rules"][1]["to"][0]["operation"]["notPorts"], ["5432"])
        self.assertEqual(
            self.resource("PeerAuthentication", "kagent-postgres-strict-mtls")["spec"][
                "mtls"
            ]["mode"],
            "STRICT",
        )
        ingress = self.resource("NetworkPolicy", "kagent-postgres")["spec"]["ingress"][
            -1
        ]
        self.assertEqual(ingress["ports"], [{"protocol": "TCP", "port": 15008}])
        backup = self.resource("NetworkPolicy", "kagent-postgres-backup")["spec"]
        self.assertNotIn("ingress", backup)
        self.assertEqual(
            backup["egress"][0]["ports"], [{"protocol": "TCP", "port": 15008}]
        )
        private = self.resource("NetworkPolicy", "kagent-private")["spec"][
            "podSelector"
        ]["matchExpressions"][0]["values"]
        self.assertIn("kagent-postgres-backup", private)

    def test_separate_retained_backup_claim(self):
        claim = self.resource("PersistentVolumeClaim", "kagent-postgres-backup-nfs41")
        self.assertEqual(claim["spec"]["storageClassName"], "qnap-nfs41-retain")
        self.assertEqual(
            claim["metadata"]["annotations"]["argocd.argoproj.io/sync-options"],
            "Prune=false,Delete=false",
        )
        pod = self.resource("CronJob", "kagent-postgres-backup")["spec"]["jobTemplate"][
            "spec"
        ]["template"]["spec"]
        self.assertEqual(
            [
                v["persistentVolumeClaim"]["claimName"]
                for v in pod["volumes"]
                if "persistentVolumeClaim" in v
            ],
            ["kagent-postgres-backup-nfs41"],
        )


if __name__ == "__main__":
    unittest.main()
