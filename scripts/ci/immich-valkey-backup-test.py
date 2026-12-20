"""Render the dormant backup and verify its writer, storage and access boundaries."""

import json
import os
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/immich"
STAGED = APP / "valkey-backup"
NAME = "immich-valkey-backup"
BATCH = "homelab.stuhlmuller.dev/batch"


def render(path):
    return documents(subprocess.check_output(["kubectl", "kustomize", str(path)]))


def chart(*args):
    return subprocess.run(["helm", "template", "immich-valkey", str(APP / "valkey-chart"),
                           "--namespace", "immich", *args], check=False, capture_output=True, timeout=20)


def backup_chart(ref):
    return chart("--set", "backup.enabled=true", "--set-string", "image.ref=" + ref)


def documents(raw):
    docs = subprocess.check_output(["yq", "-o=json", "-I=0", ".", "-"], input=raw)
    items = [json.loads(line) for line in docs.splitlines() if line.strip() and line != b"null"]
    return {(obj["kind"], obj["metadata"]["name"]): obj for obj in items}


class BackupFailures(unittest.TestCase):
    def run_capture(self, options, expected_stage):
        # Keep the actual mount parser, timestamps, publication and failure traps.
        # A synthetic client only writes test bytes. Never contact a live server.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            previous = root / "backup/immich-valkey/previous"
            previous.mkdir(parents=True)
            (previous / "sentinel").write_text("preserved")
            mount = root / "mounts"
            mount.write_text(f"test {root}/backup nfs4 {options} 0 0\n")
            script = (STAGED / "backup.sh").read_text()
            script = script.replace("/backup", str(root / "backup")).replace("/proc/mounts", str(mount))
            script = script.replace("/work/", str(root / "work") + "/")
            (root / "capture.sh").write_text(script)
            for command, body in {
                "valkey-cli": 'for arg do target=$arg; done; printf fixture >"$target"',
                "valkey-check-rdb": "exit 1",
                "valkey-server": "exit 1",
            }.items():
                tool = root / command
                tool.write_text("#!/bin/sh\n" + body + "\n")
                tool.chmod(0o700)
            result = subprocess.run(["sh", "capture.sh"], cwd=root, check=False, capture_output=True, timeout=5,
                                    text=True, env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("failed during " + expected_stage, result.stderr)
            self.assertEqual((previous / "sentinel").read_text(), "preserved")
            self.assertEqual([p.name for p in previous.parent.iterdir() if not p.name.startswith(".")],
                             ["previous"])

    def test_bad_mount_fails_before_capture(self):
        for options in ("rw,vers=3,hard,local_lock=none", "rw,vers=4.1,soft,local_lock=none",
                        "rw,vers=4.1,hard,local_lock=all", "rw,vers=4.1,hard,local_lock=none,vers=4.1"):
            with self.subTest(options=options):
                self.run_capture(options, "mount")

    def test_failed_native_check_preserves_prior_backup(self):
        self.run_capture("rw,vers=4.1,hard,local_lock=none", "validation")


class StagedBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = render(APP)
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            (base / "kustomization.yaml").write_text(json.dumps({
                "apiVersion": "kustomize.config.k8s.io/v1beta1",
                "kind": "Kustomization",
                "resources": [os.path.relpath(APP, base)],
                "components": [os.path.relpath(STAGED, base)],
            }))
            cls.preview = render(base)
        queue, = cls.active["Deployment", "immich-valkey"]["spec"]["template"]["spec"]["containers"]
        result = backup_chart(queue["image"])
        result.check_returncode()
        cls.preview.update(documents(result.stdout))

    def test_chart_rejects_unverified_references_and_is_default_off(self):
        default = chart()
        default.check_returncode()
        self.assertEqual(documents(default.stdout), {})
        prefix = "harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey:"
        references = ("", prefix + "9", prefix + "9@sha256:bad", "docker.io/valkey/valkey:9@sha256:" + "a" * 64,
                      prefix + "8@sha256:" + "a" * 64)
        with ThreadPoolExecutor(max_workers=2) as workers:
            for ref, result in zip(references, workers.map(backup_chart, references), strict=True):
                with self.subTest(ref=ref):
                    self.assertNotEqual(result.returncode, 0)

    def test_no_activation_or_writer_rollout(self):
        self.assertFalse(any(name.startswith(NAME) for _, name in self.active))
        for key, obj in self.active.items():
            if key != ("AuthorizationPolicy", "immich-valkey"):
                self.assertEqual(self.preview[key], obj, key)
        job = self.preview["CronJob", NAME]["spec"]
        self.assertTrue(job["suspend"])
        self.assertEqual(job["concurrencyPolicy"], "Forbid")
        template = job["jobTemplate"]["spec"]["template"]
        self.assertEqual(template["metadata"]["labels"][BATCH], "exclusive")
        pod = template["spec"]
        rule, = pod["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
        self.assertEqual(rule["topologyKey"], "kubernetes.io/hostname")
        self.assertEqual(rule["namespaceSelector"], {})
        self.assertEqual(rule["labelSelector"]["matchLabels"][BATCH], "exclusive")
        self.assertEqual(pod["serviceAccountName"], NAME)
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertFalse(self.preview["ServiceAccount", NAME]["automountServiceAccountToken"])
        source, = self.active["Deployment", "immich-valkey"]["spec"]["template"]["spec"]["containers"]
        capture, = pod["containers"]
        self.assertEqual(capture["image"], source["image"])
        repository, version = capture["image"].split(":", 1)
        self.assertEqual(repository, "harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey")
        self.assertRegex(version, r"^9(?:[.][0-9]+)*@sha256:[0-9a-f]{64}\Z")
        self.assertEqual(capture["imagePullPolicy"], "Always")
        volumes = {v["name"]: v for v in pod["volumes"]}
        self.assertEqual(volumes["work"]["emptyDir"]["medium"], "Memory")
        self.assertEqual([v["persistentVolumeClaim"]["claimName"] for v in volumes.values()
                          if "persistentVolumeClaim" in v], [NAME + "-nfs41"])
        code = self.preview["ConfigMap", volumes["code"]["configMap"]["name"]]
        self.assertEqual(code["data"]["backup.sh"], (STAGED / "backup.sh").read_text())

    def test_private_identity_and_exact_queue_access(self):
        rule, = self.preview["AuthorizationPolicy", "immich-valkey"]["spec"]["rules"]
        self.assertEqual(rule["from"][0]["source"]["principals"],
                         ["cluster.local/ns/immich/sa/immich", "cluster.local/ns/immich/sa/" + NAME])
        self.assertEqual(rule["to"][0]["operation"]["ports"], ["6379"])
        net = self.preview["NetworkPolicy", NAME]["spec"]
        self.assertEqual(set(net["policyTypes"]), {"Ingress", "Egress"})
        self.assertFalse(net.get("ingress"))
        queue, dns = net["egress"]
        self.assertEqual(queue["to"], [{"podSelector": {"matchLabels": {"app.kubernetes.io/name": "immich-valkey"}}}])
        self.assertEqual(queue["ports"], [{"protocol": "TCP", "port": 15008}])
        self.assertEqual(dns["to"], [{
            "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}},
            "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}},
        }])
        self.assertEqual({(x["protocol"], x["port"]) for x in dns["ports"]}, {("UDP", 53), ("TCP", 53)})

    def test_pvc_is_retained_and_nfs41_backed(self):
        pvc = self.preview["PersistentVolumeClaim", NAME + "-nfs41"]
        self.assertEqual(pvc["spec"]["storageClassName"], "qnap-nfs41-retain")
        self.assertEqual(pvc["metadata"]["annotations"]["argocd.argoproj.io/sync-options"], "Prune=false,Delete=false")
        self.assertEqual(pvc["spec"]["resources"]["requests"]["storage"], "5Gi")


if __name__ == "__main__":
    unittest.main()
