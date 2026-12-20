#!/usr/bin/env python3
"""Offline writer boundary tests: no archive, credential, live API or image pull."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/kagent"
GUARD = APP / "qnap-writer/writer.pl"
CHART = APP / "database-chart"
IMAGE = (
    "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18.123-bookworm@sha256:"
    + "0" * 64
)
UUID = "11111111-2222-3333-4444-555555555555"
CONTRACT = dict(
    format="kagent-postgres-qnap-v1",
    state="approved",
    approval_id=UUID,
    fence_id=UUID,
    pvc_uid=UUID,
    pv_uid=UUID,
    volume_id=UUID,
    system_identifier="1234567890123456789",
    nfs_source="10.1.0.2:/homelab/fixture",
    seed_sha256="0" * 64,
)
MOUNT = "40 20 0:45 / /var/lib/postgresql rw,relatime - nfs4 10.1.0.2:/homelab/fixture rw,vers=4.1,hard,local_lock=none\n"


def perl(expression, *arguments):
    return subprocess.run(
        ["perl", "-e", "require shift; " + expression, str(GUARD), *arguments],
        capture_output=True,
        text=True,
        timeout=10,
    )


def helm(*arguments):
    return subprocess.run(
        [
            "helm",
            "template",
            "kagent-database",
            str(CHART),
            "--namespace",
            "kagent",
            *arguments,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


def documents(text):
    rendered = subprocess.check_output(
        ["yq", "-o=json", "-I=0", ".", "-"], input=text, text=True
    )
    return [
        value
        for line in rendered.splitlines()
        if line and line != "---"
        if (value := json.loads(line)) is not None
    ]


class GuardTests(unittest.TestCase):
    @unittest.skipUnless(
        os.uname().sysname == "Linux" and os.uname().machine == "x86_64",
        "Writer requires Linux amd64 record locks",
    )
    def test_exclusive_record_lock_survives_contender_then_releases(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "writer.lock"
            lock.touch(mode=0o600)
            args = [str(lock), str(os.getuid()), str(os.getgid())]
            script = "my $fh=acquire_lock(@ARGV,undef);"
            with subprocess.Popen(
                [
                    "perl",
                    "-e",
                    "require shift; " + script + '$|=1; print "held"; <STDIN>;',
                    str(GUARD),
                    *args,
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as holder:
                try:
                    self.assertEqual(holder.stdout.read(4), b"held")
                    self.assertNotEqual(perl(script, *args).returncode, 0)
                finally:
                    holder.communicate(timeout=10)
            self.assertEqual(holder.returncode, 0)
            self.assertEqual(perl(script, *args).returncode, 0)

    def test_server_command_forces_durability_and_the_validated_data_directory(self):
        result = perl('print JSON::PP->new->encode([postgres_command("/fixture")]);')
        self.assertEqual(result.returncode, 0, result.stderr)
        args = json.loads(result.stdout)
        self.assertEqual(
            args[:3], ["/usr/lib/postgresql/18/bin/postgres", "-D", "/fixture"]
        )
        settings = dict(
            item.split("=", 1)
            for index, item in enumerate(args)
            if index > 2 and args[index - 1] == "-c"
        )
        for key in ("fsync", "synchronous_commit", "full_page_writes"):
            self.assertEqual(settings[key], "on")
        self.assertEqual(settings["data_directory"], "/fixture")
        self.assertEqual(settings["hba_file"], "/fixture/pg_hba.conf")
        self.assertNotIn("initdb", args)

    def test_missing_marker_requires_enoent_not_an_inaccessible_or_invalid_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(
                perl("require_absent(shift);", str(root / "missing")).returncode, 0
            )
            file = root / "file"
            file.write_text("authored fixture")
            self.assertNotEqual(perl("require_absent(shift);", str(file)).returncode, 0)
            self.assertNotEqual(
                perl("require_absent(shift);", str(file / "marker")).returncode, 0
            )
            alias = root / "alias"
            alias.symlink_to(root / "missing")
            self.assertNotEqual(
                perl("require_absent(shift);", str(alias)).returncode, 0
            )
            if os.geteuid() != 0:
                private = root / "denied"
                private.mkdir()
                private.chmod(0)
                try:
                    self.assertNotEqual(
                        perl(
                            "require_absent(shift);", str(private / "marker")
                        ).returncode,
                        0,
                    )
                finally:
                    private.chmod(0o700)

    def test_mount_root_mode_is_preserved_but_private_child_must_be_0700(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            path.chmod(0o777)
            uid, gid = str(path.stat().st_uid), str(path.stat().st_gid)
            self.assertEqual(
                perl(
                    'private_path(shift, "dir", undef, int(shift), int(shift), undef);',
                    str(path),
                    uid,
                    gid,
                ).returncode,
                0,
            )
            self.assertNotEqual(
                perl(
                    'private_path(shift, "dir", 0700, int(shift), int(shift), undef);',
                    str(path),
                    uid,
                    gid,
                ).returncode,
                0,
            )
            path.chmod(0o700)
            self.assertEqual(
                perl(
                    'private_path(shift, "dir", 0700, int(shift), int(shift), undef);',
                    str(path),
                    uid,
                    gid,
                ).returncode,
                0,
            )

    def test_command_failures_never_forward_raw_stderr(self):
        result = perl(
            'capture("/usr/bin/perl", "-e", "print STDERR qq(private-fixture); exit 1;");'
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("private-fixture", result.stderr)

    def test_approval_schema_and_independent_identities(self):
        self.assertEqual(perl("approval(shift);", json.dumps(CONTRACT)).returncode, 0)
        cases = [
            dict(CONTRACT, state="pending"),
            dict(CONTRACT, fence_id=""),
            dict(CONTRACT, system_identifier="0"),
            dict(CONTRACT, seed_sha256="bad"),
            dict(CONTRACT, nfs_source="10.1.0.2:/homelab/../old"),
            dict(CONTRACT, nfs_source="10.1.0.2:/homelab//old"),
            dict(CONTRACT, volume_id="old-pvc"),
            dict(CONTRACT, extra="ignored"),
        ]
        for key in CONTRACT:
            missing = dict(CONTRACT)
            del missing[key]
            cases.append(missing)
        for value in cases:
            with self.subTest(contract=value):
                self.assertNotEqual(
                    perl("approval(shift);", json.dumps(value)).returncode, 0
                )

    def test_mount_contract_fails_before_any_database_write(self):
        check = (
            'mount_contract(shift, "/var/lib/postgresql", "10.1.0.2:/homelab/fixture");'
        )
        self.assertEqual(perl(check, MOUNT).returncode, 0)
        for bad in (
            "",
            MOUNT + MOUNT,
            MOUNT.replace("nfs4", "ext4"),
            MOUNT.replace("vers=4.1", "vers=3"),
            MOUNT.replace("hard", "soft"),
            MOUNT.replace("vers=4.1", "vers=4.1,vers=4.2"),
            MOUNT.replace("hard", "hard,nolock"),
            MOUNT.replace("local_lock=none", "local_lock=all"),
            MOUNT.replace("rw,vers", "ro,vers"),
            MOUNT.replace(",local_lock=none", ""),
            MOUNT.replace("/homelab/fixture", "/homelab/other"),
            MOUNT.replace("0:45 / ", "0:45 /subdir "),
            MOUNT + "41 40 0:46 / /var/lib/postgresql/18 rw - tmpfs tmpfs rw\n",
        ):
            with self.subTest(mount=bad):
                self.assertNotEqual(perl(check, bad).returncode, 0)

    def test_only_clean_expected_cluster_and_major_can_start(self):
        good = "Database system identifier: 1234567890123456789\nDatabase cluster state: shut down\n"
        check = 'control_identity(shift, "1234567890123456789");'
        self.assertEqual(perl(check, good).returncode, 0)
        for bad in (
            good.replace("shut down", "in production"),
            good.replace("shut down", "in crash recovery"),
            good.replace("1234567890123456789", "987654321"),
            good + good,
            "",
        ):
            self.assertNotEqual(perl(check, bad).returncode, 0)
        self.assertEqual(
            perl(
                "version_identity(shift);", "postgres (PostgreSQL) 18.6 (Debian)\n"
            ).returncode,
            0,
        )
        for bad in (
            "postgres (PostgreSQL) 17.9\n",
            "postgres (PostgreSQL) 19.1\n",
            "18",
            "",
        ):
            self.assertNotEqual(perl("version_identity(shift);", bad).returncode, 0)

    def test_private_file_rejects_symlink_hardlink_mode_owner_and_device(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "marker"
            path.write_text("authored fixture")
            path.chmod(0o600)
            check = 'private_path(shift, "file", 0600, int(shift), int(shift), undef);'
            ids = str(path.stat().st_uid), str(path.stat().st_gid)
            self.assertEqual(perl(check, str(path), *ids).returncode, 0)
            self.assertNotEqual(
                perl(check, str(path), str(os.getuid() + 1), ids[1]).returncode, 0
            )
            self.assertNotEqual(
                perl(check, str(path), ids[0], str(int(ids[1]) + 1)).returncode, 0
            )
            path.chmod(0o644)
            self.assertNotEqual(perl(check, str(path), *ids).returncode, 0)
            path.chmod(0o600)
            alias = path.with_name("alias")
            alias.symlink_to(path)
            self.assertNotEqual(perl(check, str(alias), *ids).returncode, 0)
            alias.unlink()
            os.link(path, alias)
            self.assertNotEqual(perl(check, str(path), *ids).returncode, 0)
            alias.unlink()
            self.assertNotEqual(
                perl(
                    'private_path(shift, "file", 0600, int(shift), int(shift), -1);',
                    str(path),
                    *ids,
                ).returncode,
                0,
            )
            path.unlink()
            self.assertNotEqual(perl(check, str(path), *ids).returncode, 0)

    def test_production_entrypoint_has_no_override_or_unapproved_start(self):
        result = subprocess.run(
            ["perl", str(GUARD), "--initialize"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 125)
        self.assertNotIn("123456789", result.stderr)


class RenderTests(unittest.TestCase):
    def test_backup_and_writer_components_share_one_identity_without_broadening_egress(
        self,
    ):
        backup = APP / "backup"
        with tempfile.TemporaryDirectory(prefix="kagent-both-components-") as directory:
            directory = str(Path(directory).resolve())
            Path(directory, "kustomization.yaml").write_text(
                json.dumps(
                    {
                        "apiVersion": "kustomize.config.k8s.io/v1beta1",
                        "kind": "Kustomization",
                        "resources": [os.path.relpath(APP, directory)],
                        "components": [
                            os.path.relpath(backup, directory),
                            os.path.relpath(APP / "qnap-writer", directory),
                        ],
                    }
                )
            )
            resources = documents(
                subprocess.check_output(
                    [
                        "kubectl",
                        "kustomize",
                        directory,
                        "--load-restrictor=LoadRestrictionsNone",
                    ],
                    text=True,
                )
            )
        accounts = [
            item
            for item in resources
            if item["kind"] == "ServiceAccount"
            and item["metadata"]["name"] == "kagent-postgres-backup"
        ]
        self.assertEqual(len(accounts), 1)
        self.assertFalse(accounts[0]["automountServiceAccountToken"])
        policy = next(
            item["spec"]
            for item in resources
            if item["kind"] == "NetworkPolicy"
            and item["metadata"]["name"] == "kagent-postgres-backup-qnap-egress"
        )
        self.assertEqual(
            policy["egress"],
            [
                {
                    "to": [
                        {
                            "podSelector": {
                                "matchLabels": {
                                    "app.kubernetes.io/name": "kagent-postgres-qnap"
                                }
                            }
                        }
                    ],
                    "ports": [{"protocol": "TCP", "port": 15008}],
                }
            ],
        )
        self.assertEqual(policy["policyTypes"], ["Egress"])

    def test_shared_backup_chart_and_writer_render_together(self):
        result = helm(
            "--set",
            "writer.enabled=true",
            "--set",
            "backup.enabled=true",
            "--set-string",
            "image.ref=" + IMAGE,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        resources = documents(result.stdout)
        writer = next(item for item in resources if item["kind"] == "StatefulSet")
        backup = next(item for item in resources if item["kind"] == "CronJob")
        self.assertEqual(writer["spec"]["replicas"], 0)
        self.assertTrue(backup["spec"]["suspend"])
        self.assertEqual(
            writer["spec"]["template"]["spec"]["containers"][0]["image"],
            backup["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0][
                "image"
            ],
        )

    def test_empty_defaults_and_invalid_image_fail_closed(self):
        result = helm()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(documents(result.stdout), [])
        for ref in (
            "",
            IMAGE.replace(":18.123-", ":17.9-"),
            IMAGE.replace(":18.123-", ":19.1-"),
            IMAGE.split("@")[0],
            IMAGE.replace("harbor.stinkyboi.com/proxy-dockerhub/", "docker.io/"),
            IMAGE.replace("bookworm", "trixie"),
        ):
            with self.subTest(ref=ref):
                self.assertNotEqual(
                    helm(
                        "--set",
                        "writer.enabled=true",
                        "--set-string",
                        "image.ref=" + ref,
                    ).returncode,
                    0,
                )

    def test_enabled_writer_is_still_zero_and_never_selects_original_clients(self):
        result = helm(
            "--set", "writer.enabled=true", "--set-string", "image.ref=" + IMAGE
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        resources = documents(result.stdout)
        self.assertEqual(len(resources), 1)
        writer = resources[0]
        self.assertEqual(
            (writer["kind"], writer["metadata"]["name"], writer["spec"]["replicas"]),
            ("StatefulSet", "kagent-postgres-qnap", 0),
        )
        pod = writer["spec"]["template"]["spec"]
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertEqual(
            [v["configMap"]["defaultMode"] for v in pod["volumes"] if "configMap" in v],
            [0o444, 0o444],
        )
        self.assertEqual(pod["containers"][0]["image"], IMAGE)
        self.assertEqual(
            pod["containers"][0]["command"],
            ["/usr/bin/perl", "/opt/kagent-qnap/writer.pl"],
        )
        self.assertFalse(
            any("tolerationSeconds" in item for item in pod["tolerations"])
        )

    def test_component_excludes_only_new_writer_from_general_ingress(self):
        baseline = documents(
            subprocess.check_output(["kubectl", "kustomize", str(APP)], text=True)
        )
        with tempfile.TemporaryDirectory(prefix="kagent-qnap-render-") as directory:
            directory = str(Path(directory).resolve())
            Path(directory, "kustomization.yaml").write_text(
                json.dumps(
                    {
                        "apiVersion": "kustomize.config.k8s.io/v1beta1",
                        "kind": "Kustomization",
                        "resources": [os.path.relpath(APP, directory)],
                        "components": [os.path.relpath(APP / "qnap-writer", directory)],
                    }
                )
            )
            resources = documents(
                subprocess.check_output(
                    [
                        "kubectl",
                        "kustomize",
                        directory,
                        "--load-restrictor=LoadRestrictionsNone",
                    ],
                    text=True,
                )
            )

        def key(item):
            return (
                item["kind"],
                item["metadata"].get("namespace"),
                item["metadata"]["name"],
            )

        combined = {key(item): item for item in resources}
        for original in baseline:
            if key(original) == ("NetworkPolicy", "kagent", "kagent-private"):
                selector = original["spec"]["podSelector"]["matchExpressions"][0]
                self.assertEqual(selector["key"], "app.kubernetes.io/name")
                self.assertEqual(selector["operator"], "NotIn")
                selector["values"].append("kagent-postgres-qnap")
            self.assertEqual(combined[key(original)], original)
        self.assertFalse(any(item["kind"] == "StatefulSet" for item in resources))
        policy = combined["AuthorizationPolicy", "kagent", "kagent-postgres-qnap-deny"][
            "spec"
        ]
        self.assertEqual(policy["action"], "DENY")
        self.assertEqual(policy["rules"][1]["to"][0]["operation"]["notPorts"], ["5432"])
        self.assertEqual(
            len(policy["rules"][0]["from"][0]["source"]["notPrincipals"]), 2
        )
        self.assertEqual(
            combined["NetworkPolicy", "kagent", "kagent-postgres-qnap"]["spec"][
                "egress"
            ],
            [],
        )
        self.assertNotIn(
            ("ConfigMap", "kagent", "kagent-postgres-qnap-approval"), combined
        )


if __name__ == "__main__":
    unittest.main()
