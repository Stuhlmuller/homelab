"""Exercise QNAP export checks and the canary ConfigMap probe."""

import json
import os
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "clusters/homelab/platform/storage/qnap-pvc-canary.yaml"
NFS41 = ROOT / "clusters/homelab/platform/storage/qnap-nfs41-qualification.yaml"


class SyncCanary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.render = staticmethod(runpy.run_path(str(ROOT / "scripts/qnap-sync-canary.py"))["render"])

    def test_isolated_probe(self):
        for writer, reader in [("zimaboard-0", "zimaboard-1"), ("zimaboard-2", "acer")]:
            run = "0123456789abcdef"
            name = "qnap-sync-test-" + run
            pv, pvc, first, second = self.render(run, writer, reader)["items"]
            self.assertEqual(pv["spec"]["claimRef"], pvc["metadata"])
            self.assertEqual(pv["spec"]["persistentVolumeReclaimPolicy"], "Retain")
            self.assertEqual(pv["spec"]["nfs"], {"server": "10.1.0.2", "path": "/homelab-sync/" + name})
            self.assertEqual(pv["spec"]["mountOptions"], ["nfsvers=4.1", "hard", "local_lock=none"])
            self.assertEqual(pvc["spec"]["volumeName"], pv["metadata"]["name"])
            self.assertEqual(pvc["spec"]["storageClassName"], "")
            self.assertEqual(pv["spec"]["storageClassName"], "")
            for pod, node in [(first, writer), (second, reader)]:
                self.assertEqual(pod["metadata"]["namespace"], "storage")
                self.assertEqual(pod["metadata"]["labels"]["app.kubernetes.io/name"], "qnap-pvc-canary")
                spec = pod["spec"]
                self.assertFalse(spec["automountServiceAccountToken"])
                self.assertEqual(spec["nodeSelector"], {"kubernetes.io/hostname": node})
                self.assertEqual(spec["restartPolicy"], "Never")
                self.assertFalse(spec.get("initContainers"))
                probe, = spec["containers"]
                self.assertEqual(probe["command"], ["sleep", "540"])
                self.assertEqual(probe["image"].partition("/")[0], "harbor.stinkyboi.com")
                self.assertRegex(probe["image"], r"/proxy-dockerhub/library/python:[^@]+@sha256:[0-9a-f]{64}$")
                self.assertEqual(len(spec["volumes"]), 2)
                self.assertIn({"name": "probe", "persistentVolumeClaim": {"claimName": name}}, spec["volumes"])

    def test_rejects_unsafe_targets(self):
        for run, left, right in [("../homelab", "acer", "zimaboard-0"),
                                 ("0" * 16, "acer", "acer"), ("1" * 16, "other", "acer")]:
            with self.assertRaises(ValueError):
                self.render(run, left, right)


class QtsExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        check = runpy.run_path(str(ROOT / "scripts/qnap-sync-export.py"))
        cls.verify = staticmethod(check["verify"])
        cls.v4 = "/share/NFSv=4/homelab-sync"
        prefix = f"1\nmount /homelab-sync {cls.v4}\n"
        clients = [f"10.1.0.{i}" for i in range(199, 203)]
        entries = [f"{ip}(rw,sync,all_squash,anonuid=65534,anongid=65534,sec=sys)" for ip in clients]
        for path in ("/share/CACHEDEV1_DATA/homelab-sync", cls.v4):
            prefix += f"/etc/exports {path} {' '.join(entries)}\n"
            for entry in entries:
                prefix += f"/var/lib/nfs/etab {path} {entry}\n"
        cls.config = prefix
        cls.kernel = (f"/proc/fs/nfsd/exports {cls.v4} "
                      "*,10.1.0.199(rw,root_squash,all_squash,sync,sec=1)\n")

    def test_cached_client_required_during_mount(self):
        self.assertEqual(self.verify(self.config), 0)
        self.assertEqual(self.verify(self.config + self.kernel, "10.1.0.199"), 1)
        for sample in (self.config, self.config + self.kernel.replace("199(", "200("),
                       self.config + self.kernel.replace(self.v4, "/share/CACHEDEV1_DATA/homelab-sync")):
            with self.assertRaises(ValueError):
                self.verify(sample, "10.1.0.199")

    def test_fail_closed_on_drift(self):
        original = self.config + self.kernel
        for before, after in [
            ("1\nmount", "0\nmount"), ("mount /homelab-sync", "mount /homelab"),
            ("rw,sync,", "rw,async,"), ("rw,sync,", "rw,sync,async,"),
            ("rw,sync,", "ro,sync,"), ("all_squash", "no_all_squash"),
            ("anonuid=65534", "anonuid=0"), ("anongid=65534", "anongid=65534,anongid=0"),
            ("sec=sys", "sec=sys,sec=none"), ("10.1.0.199(", "*("),
            ("10.1.0.200(", "10.1.0.199("), ("10.1.0.202(", "10.1.0.203("),
            ("sync,sec=1", "async,sec=1"), ("*,10.1.0.199", "*"),
        ]:
            with self.subTest(before=before, after=after), self.assertRaises(ValueError):
                self.verify(original.replace(before, after, 1))
        for invalid in (self.config + self.kernel * 2, self.config.rsplit("\n", 2)[0],
                        self.config.replace("rw,sync", "rw,async", 5), self.config + "unexpected"):
            with self.assertRaises(ValueError):
                self.verify(invalid)


class NfsAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifests = subprocess.check_output(["kubectl", "kustomize", str(MANIFEST.parent)], timeout=30)
        cls.resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", "-"], input=manifests, timeout=10))

    def rules(self, name, resource):
        policy = "ValidatingAdmissionPolicy"
        items = {obj["kind"]: obj for obj in self.resources if obj["metadata"]["name"] == name}
        self.assertEqual(set(items), {policy, policy + "Binding"})
        self.assertEqual(items[policy + "Binding"]["spec"], {"policyName": name, "validationActions": ["Deny", "Audit"]})
        self.assertEqual(items[policy]["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"], "-1")
        spec = items[policy]["spec"]
        self.assertEqual(set(spec), {"failurePolicy", "matchConstraints", "validations"})
        self.assertEqual(spec["failurePolicy"], "Fail")
        self.assertEqual(spec["matchConstraints"], {"resourceRules": [{
            "apiGroups": [""], "apiVersions": ["v1"], "operations": ["CREATE"], "resources": [resource],
        }]})
        return [" ".join(rule["expression"].split()) for rule in spec["validations"]]

    def test_claim_only_pods_and_reserved_provisioner_mount(self):
        inline, root = self.rules("nfs-claim-mounts", "pods")
        self.assertEqual(inline, "!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.nfs))")
        self.assertEqual(root, "request.namespace != 'storage' || !has(object.spec.volumes) || "
                         "!object.spec.volumes.exists(v, has(v.persistentVolumeClaim) && "
                         "v.persistentVolumeClaim.claimName == 'pvc-nfs-subdir-external-provisioner') || "
                         "(has(object.spec.serviceAccountName) && "
                         "object.spec.serviceAccountName == 'nfs-subdir-external-provisioner')")

    def test_local_path_controllers_cannot_publish_nfs(self):
        rule, = self.rules("nfs-volume-publishers", "persistentvolumes")
        self.assertEqual(rule, "!has(object.spec.nfs) || "
                         "!request.userInfo.username.startsWith('system:serviceaccount:') || "
                         "request.userInfo.username in [ "
                         "'system:serviceaccount:storage:nfs-subdir-external-provisioner', "
                         "'system:serviceaccount:argocd:argocd-application-controller' ]")


class QnapProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        documents = subprocess.check_output(
            ["yq", "-o=json", "-I=0", ".", str(MANIFEST)], text=True, timeout=10
        )
        resources = [json.loads(line) for line in documents.splitlines() if line and line != "---"]
        config = next(resource for resource in resources if resource["kind"] == "ConfigMap")
        nfs41_documents = subprocess.check_output(
            ["yq", "-o=json", "-I=0", ".", str(NFS41)], text=True, timeout=10
        )
        nfs41_resources = [json.loads(line) for line in nfs41_documents.splitlines()
                           if line and line != "---"]
        cls.storage_class = next(resource for resource in nfs41_resources
                                 if resource["kind"] == "StorageClass")
        cls.nfs41_claim = next(resource for resource in nfs41_resources
                               if resource["kind"] == "PersistentVolumeClaim")
        cls.service_accounts = {
            resource["metadata"]["name"]: resource
            for resource in resources + nfs41_resources if resource["kind"] == "ServiceAccount"
        }
        cls.bindings = [
            resource for resource in resources + nfs41_resources
            if resource["kind"] in {"RoleBinding", "ClusterRoleBinding"}
        ]
        cls.network_policy = next(resource for resource in nfs41_resources
                                  if resource["kind"] == "NetworkPolicy")
        cls.cronjobs = {resource["metadata"]["name"]: resource
                        for resource in resources if resource["kind"] == "CronJob"}
        jobs = {name: resource["spec"]["jobTemplate"]["spec"]["template"]["spec"]
                for name, resource in cls.cronjobs.items()}
        cls.jobs = jobs
        writer_job = jobs["qnap-pvc-canary-writer"]
        reader_job = jobs["qnap-pvc-canary-reader"]
        cls.writer_command = writer_job["containers"][0]["command"]
        cls.reader_command = reader_job["containers"][0]["command"]
        cls.writer = jobs["qnap-pvc-canary-writer"]["nodeSelector"]["kubernetes.io/hostname"]
        cls.reader = jobs["qnap-pvc-canary-reader"]["nodeSelector"]["kubernetes.io/hostname"]
        cls.expected_writer = cls.reader_command[3]
        cls.claims = {
            name: next(volume["persistentVolumeClaim"]["claimName"]
                       for volume in job["volumes"] if "persistentVolumeClaim" in volume)
            for name, job in jobs.items()
        }
        cls.hour = "2026120208"
        cls.payload = f"{cls.writer}\n{cls.hour}\n".encode()
        probe = {"__name__": "probe"}
        cls.script = config["data"]["probe.py"]
        exec(compile(cls.script, str(MANIFEST), "exec"), probe)  # noqa: S102 - run the checked-in probe
        cls.wait_for = staticmethod(probe["wait_for_file"])
        cls.verify_lock = staticmethod(probe["verify_lock_probe"])
        cls.verify = staticmethod(probe["verify_payload"])
        cls.probe = probe
        cls.verify_directory = staticmethod(probe["verify_private_directory"])
        cls.verify_mount_options = staticmethod(probe["validate_mount_options"])
        cls.verify_mount_contract = staticmethod(probe["verify_mount_contract"])

    def test_verified_writer_and_guest_mode(self):
        self.assertEqual(self.expected_writer, self.writer)
        self.assertEqual(self.writer, "zimaboard-0")
        self.assertEqual(self.reader, "zimaboard-1")
        self.assertNotEqual(self.writer, self.reader)
        self.assertEqual(self.claims, {
            "qnap-pvc-canary-writer": "qnap-pvc-canary-nfs41",
            "qnap-pvc-canary-reader": "qnap-pvc-canary-nfs41",
        })
        for command in (self.writer_command, self.reader_command):
            self.assertEqual(command[-2:], ["--expected-nfs-version", "4.1"])
        self.assertEqual(self.storage_class["metadata"]["name"], "qnap-nfs41-qualification")
        self.assertEqual(self.storage_class["provisioner"], "k8s-sigs.io/qnap-nfs")
        self.assertEqual(self.storage_class["mountOptions"], ["nfsvers=4.1", "hard"])
        self.assertEqual(self.storage_class["reclaimPolicy"], "Retain")
        self.assertFalse(self.storage_class["allowVolumeExpansion"])
        self.assertEqual(self.nfs41_claim["metadata"]["name"], "qnap-pvc-canary-nfs41")
        self.assertEqual(self.nfs41_claim["spec"]["storageClassName"], "qnap-nfs41-qualification")
        self.assertEqual(self.nfs41_claim["spec"]["accessModes"], ["ReadWriteMany"])
        self.verify(self.payload, self.metadata(), self.expected_writer, self.reader, self.hour)

    def test_pod_identities_are_dedicated_tokenless_and_isolated(self):
        storage = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(MANIFEST.with_name("namespace.yaml")),
        ]))
        self.assertEqual(storage["kind"], "Namespace")
        expected_accounts = {
            "qnap-pvc-canary-writer": "qnap-pvc-canary-writer",
            "qnap-pvc-canary-reader": "qnap-pvc-canary",
        }
        self.assertEqual(set(self.service_accounts), set(expected_accounts.values()))
        self.assertEqual(set(self.cronjobs), set(expected_accounts))
        self.assertFalse(self.bindings)
        self.assertEqual(self.network_policy["spec"]["policyTypes"], ["Ingress", "Egress"])
        selector = self.network_policy["spec"]["podSelector"]["matchLabels"]
        self.assertEqual(selector, {"app.kubernetes.io/name": "qnap-pvc-canary"})
        self.assertNotIn("ingress", self.network_policy["spec"])
        self.assertNotIn("egress", self.network_policy["spec"])
        for name, account_name in expected_accounts.items():
            with self.subTest(cronjob=name):
                cronjob = self.cronjobs[name]
                account = self.service_accounts[account_name]
                namespace = cronjob["metadata"]["namespace"]
                self.assertEqual(account["metadata"]["namespace"], namespace)
                self.assertEqual(self.network_policy["metadata"]["namespace"], namespace)
                self.assertEqual(self.jobs[name]["serviceAccountName"], account_name)
                self.assertIs(self.jobs[name]["automountServiceAccountToken"], False)
                self.assertIs(account["automountServiceAccountToken"], False)
                wave = "argocd.argoproj.io/sync-wave"
                account_wave = account["metadata"]["annotations"][wave]
                cronjob_wave = cronjob["metadata"].get("annotations", {}).get(wave, "0")
                self.assertEqual(storage["metadata"]["name"], namespace)
                namespace_wave = storage["metadata"].get("annotations", {}).get(wave, "0")
                self.assertLess(int(namespace_wave), int(account_wave))
                self.assertLess(int(account_wave), int(cronjob_wave))
                labels = cronjob["spec"]["jobTemplate"]["spec"]["template"]["metadata"]["labels"]
                self.assertLessEqual(selector.items(), labels.items())

    def test_effective_mount_requires_hard_nfs41_and_remote_locks(self):
        self.verify_mount_options("nfs4", ["rw", "vers=4.1", "hard", "local_lock=none"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mountpoint = root / "probe"
            mountpoint.mkdir()
            record = root / "mounts"
            record.write_text(f"10.1.0.2:/homelab {mountpoint} nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n")
            self.verify_mount_contract(mountpoint, "4.1", record)
            record.write_text(f"10.1.0.2:/homelab {root} nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n")
            with self.assertRaisesRegex(RuntimeError, "exactly one /probe"):
                self.verify_mount_contract(mountpoint, "4.1", record)
            exact = f"10.1.0.2:/homelab {mountpoint} nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n"
            record.write_text(exact + exact)
            with self.assertRaisesRegex(RuntimeError, "exactly one /probe"):
                self.verify_mount_contract(mountpoint, "4.1", record)
            for filesystem, options in (
                ("nfs", ["rw", "vers=3", "hard"]),
                ("nfs4", ["rw", "vers=4.0", "hard"]),
                ("nfs4", ["rw", "vers=4.1", "soft"]),
                ("nfs4", ["rw", "vers=4.1", "hard", "nolock"]),
                ("nfs4", ["rw", "vers=4.1", "hard", "local_lock=flock"]),
                ("nfs4", ["rw", "vers=4.1", "hard", "local_lock=all"]),
                ("nfs4", ["rw", "vers=4.1", "hard"]),
            ):
                with (self.subTest(filesystem=filesystem, options=options),
                      self.assertRaisesRegex(RuntimeError, "NFS canary mount")):
                    self.verify_mount_options(filesystem, options)

    def test_invalid_payloads(self):
        for payload, who_reads in (
            (f"wrong-worker\n{self.hour}\n".encode(), self.reader),
            (f"{self.writer}\nwrong-hour\n".encode(), self.reader),
            (self.payload, self.writer),
        ):
            with (self.subTest(payload=payload, reader=who_reads),
                  self.assertRaisesRegex(RuntimeError, "payload verification failed")):
                self.verify(payload, self.metadata(), self.expected_writer, who_reads, self.hour)

    def test_invalid_ownership_or_mode(self):
        for attributes in (self.metadata(10001, 10001), self.metadata(mode=0o644)):
            with (self.subTest(attributes=attributes),
                  self.assertRaisesRegex(RuntimeError, "owner or permissions")):
                self.verify(self.payload, attributes, self.expected_writer, self.reader, self.hour)

    def test_interrupted_transaction_recovers_after_peer_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            # Model the mounted share and guest mapping while executing both
            # production preflights and the abrupt exit in a separate process.
            volume = Path(directory) / "volume"
            volume.mkdir()
            mounts = Path(directory) / "mounts"
            target = str(volume.absolute()).replace(" ", "\\040")
            mounts.write_text(f"nas:/test {target} nfs4 rw,vers=4.1,hard,local_lock=none 0 0\n")
            receipt = volume / self.hour
            # Poll the local fixture more often while keeping both real deadlines.
            fixture_poll_seconds = 0.01
            code = self.script.replace(
                'Path("/probe")', f"Path({str(volume)!r})"
            ).replace(
                'Path("/proc/mounts")', f"Path({str(mounts)!r})"
            ).replace(
                'GUEST = (65534, 65534)', 'GUEST = (os.getuid(), os.getgid())'
            ).replace(
                'hour = datetime.now(timezone.utc).strftime("%Y%m%d%H")',
                f"hour = {self.hour!r}",
            ).replace("sleep(1)", f"sleep({fixture_poll_seconds})")
            with subprocess.Popen(
                [sys.executable, "-I", "-c", code, *self.writer_command[2:]],
                env={**os.environ, "NODE_NAME": self.writer},
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ) as writer:
                try:
                    with patch.dict(self.probe, {"sleep": lambda _delay: time.sleep(fixture_poll_seconds)}):
                        self.wait_for(receipt, timeout=5)
                    self.verify_lock(receipt, timeout=5)
                    self.assertEqual(writer.wait(timeout=5), 0)
                    self.assertEqual(list(volume.iterdir()), [receipt])
                    stdout, stderr = writer.communicate(timeout=5)
                    self.assertEqual(stderr, "")
                    self.assertIn("Verified effective NFS 4.1 hard mount with remote locking", stdout)
                    self.assertIn(
                        f"Verified private QNAP directory creation, ownership, sync and rename on {self.writer}",
                        stdout,
                    )
                finally:
                    if writer.poll() is None:
                        writer.kill()

    def test_peer_must_hold_write_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / self.hour
            receipt.with_suffix(".sqlite").touch()
            with self.assertRaisesRegex(RuntimeError, "second SQLite write lock"):
                self.verify_lock(receipt, timeout=1)
            self.assertFalse(receipt.with_suffix(".lock-ok").exists())

    def test_private_directory_probe_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner = root.stat()
            with patch.dict(self.probe, {"GUEST": (owner.st_uid, owner.st_gid)}):
                self.verify_directory(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_private_directory_permission_failure_preserves_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = root / self.hour
            payload.write_bytes(self.payload)
            with (patch.object(self.probe["os"], "chown", side_effect=PermissionError("fixture")),
                  self.assertRaises(PermissionError)):
                self.verify_directory(root)
            self.assertEqual(list(root.iterdir()), [payload])
            self.assertEqual(payload.read_bytes(), self.payload)

    @staticmethod
    def metadata(uid=65534, gid=65534, mode=0o600):
        return SimpleNamespace(st_uid=uid, st_gid=gid, st_mode=mode)


if __name__ == "__main__":
    unittest.main()
