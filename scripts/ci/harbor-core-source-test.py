#!/usr/bin/env python3
"""Check the core source trust boundary without network or production inputs."""

import hashlib
import gzip
import importlib.util
import io
import json
import os
from collections import Counter
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class PhotonRuntimeTests(unittest.TestCase):
    def test_runtime_installs_only_checksum_pinned_signed_rpms_offline(self):
        recipe = (ROOT / "builds/harbor-core/Dockerfile").read_text().replace("\\\n", " ")
        _, rpm_recipe = recipe.split("FROM photon-base AS photon-rpms\n")
        downloads, runtime = rpm_recipe.split("\nFROM photon-base\n")
        self.assertEqual(len(re.findall(r"'[0-9a-f]{64}  [\w.-]+\.ph5\.x86_64\.rpm'", downloads)), 11)
        self.assertIn("rpm_url=https://packages.broadcom.com/photon/5.0/photon_updates_5.0_x86_64/x86_64 ", downloads)
        self.assertIn("--proto '=https' --proto-redir '=https'", downloads)
        self.assertIn("curl --disable --fail --silent --show-error --location", downloads)
        self.assertIn("--retry 8 --retry-all-errors --retry-max-time 270 --max-time 60", downloads)
        self.assertEqual(downloads.count("curl "), 1)
        self.assertIn(' --output "$rpm" "$rpm_url/$rpm" || exit 1', downloads)
        self.assertIn("&& sha256sum -c /tmp/photon-rpms.sha256", downloads)

        installer, = [line for line in runtime.splitlines() if "tdnf " in line]
        self.assertTrue(installer.startswith("RUN --network=none "))
        self.assertIn("--mount=type=bind,from=photon-rpms,source=/rpms,target=/mnt/photon-rpms,ro ", installer)
        self.assertIn('--setopt=repodir="$rpm_scratch"', installer)
        self.assertIn("--setopt=@cmdline.gpgcheck=1", installer)
        self.assertIn("--setopt=@cmdline.gpgkey=file:///etc/pki/rpm-gpg/VMWARE-RPM-GPG-KEY-4096", installer)
        self.assertIn("install -y /mnt/photon-rpms/*.rpm", installer)
        self.assertNotRegex(installer, r"--(?:no(?:cli)?gpgcheck|skip(?:signature|digest))\b")


class LocalRecoveryAuditTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.scratch = Path(self.temporary.name)
        self.script = ROOT / "builds/harbor-core/scan.sh"
        self.log = self.scratch / "audit-log"
        self.env = {
            "PATH": f"{self.scratch}:{os.environ['PATH']}",
            "TMPDIR": str(self.scratch),
            "AUDIT_LOG": str(self.log),
        }
        self.stub("uname", "echo Linux")
        self.stub("docker", '''
printf '%s\n' "$*" >>"$AUDIT_LOG"
case "$1" in
  image) printf 'sha256:%064d\n' 0 ;;
  save) touch "$3" ;;
  *) exit 1 ;;
esac
''')
        self.stub("nix", '''
mkdir -p "$3/bin"
printf '#!/bin/sh\nprintf "grype %%s\\n" "$*" >>"$AUDIT_LOG"\n' >"$3/bin/grype"
chmod +x "$3/bin/grype"
''')
        self.stub("python3", 'printf "checker %s\n" "$*" >>"$AUDIT_LOG"')

    def stub(self, name, content):
        command = self.scratch / name
        command.write_text(f"#!/bin/sh\nset -e\n{content}\n")
        command.chmod(0o700)

    def audit(self, *args, env=None):
        return subprocess.run(["bash", str(self.script), *args], cwd=ROOT,
                              env=self.env if env is None else env, check=False,
                              capture_output=True, text=True)

    def test_local_recovery_uses_the_existing_full_audit_without_runner_state(self):
        result = self.audit("--local-recovery", "--require-zero-matches")
        self.assertEqual(result.returncode, 0, result.stderr)
        log = self.log.read_text().splitlines()
        self.assertIn("image inspect --format {{.Id}} homelab-harbor-core:build", log[0])
        self.assertTrue(log[1].startswith("save --output "))
        self.assertIn("--platform linux/amd64", log[2])
        self.assertIn("docker-archive:", log[2])
        self.assertIn("harbor-core-scan-check.py --archive ", log[3])
        self.assertTrue(log[3].endswith(f"sha256:{'0' * 64} --require-zero-matches"))

    def test_local_recovery_refuses_ci_and_requires_zero_matches(self):
        for args, env in (
            (("--local-recovery",), self.env),
            (("--local-recovery", "--require-zero-matches"), dict(self.env, CI="true")),
            (("--local-recovery", "--require-zero-matches"), dict(self.env, GITHUB_ACTIONS="true")),
            (("--local-recovery", "--encrypted-report", str(self.scratch / "report"),
              "--require-zero-matches"), self.env),
            (("--require-zero-matches",), self.env),
        ):
            with self.subTest(args=args, ci=env.get("CI"), actions=env.get("GITHUB_ACTIONS")):
                self.assertNotEqual(self.audit(*args, env=env).returncode, 0)
                self.assertFalse(self.log.exists())

    def test_ci_mode_keeps_its_existing_entrypoint(self):
        result = self.audit("--require-zero-matches",
                            env=dict(self.env, GITHUB_ACTIONS="true", RUNNER_TEMP=str(self.scratch)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("harbor-core-scan-check.py --archive ", self.log.read_text())


class RegistryFixtureTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("registry_fixture", ROOT / "builds/harbor-core/registry-test.py")
        self.fixture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.fixture)

    def test_repeated_index_and_every_blob_are_self_consistent(self):
        children, index = self.fixture.fixture_payloads()
        descriptors = json.loads(index)["manifests"]
        self.assertEqual(len(descriptors), 8)
        self.assertEqual(set(Counter(self.fixture.encoded(item) for item in descriptors).values()), {2})
        self.assertEqual({item["digest"] for item in descriptors}, {self.fixture.digest(child) for _, _, child in children})
        self.assertEqual(len(children), 4)
        for config, layer, child in children:
            manifest = json.loads(child)
            self.assertEqual(manifest["config"]["digest"], self.fixture.digest(config))
            self.assertEqual(manifest["layers"][0]["digest"], self.fixture.digest(layer))
            self.assertEqual(json.loads(config)["rootfs"]["diff_ids"], [self.fixture.digest(gzip.decompress(layer))])

    def test_upload_location_cannot_escape_disposable_endpoint(self):
        with patch.object(self.fixture.urllib.request, "urlopen") as network:
            with self.assertRaises(AssertionError):
                self.fixture.request("PUT", "https://registry.invalid/upload", b"fixture")
        network.assert_not_called()

    def test_valid_hostname_keeps_external_endpoint_on_loopback(self):
        template = ("hostname: reg.mydomain.com\nhttp:\n  port: 80\nhttps:\n  port: 443\n"
                    "harbor_admin_password: Harbor12345\ndata_volume: /data\nlog:\n    location: /var/log/harbor\n")
        config = self.fixture.fixture_config(template, Path("/owned-fixture"), "fixture-password")
        self.assertIn("hostname: harbor-fixture.invalid\nexternal_url: http://127.0.0.1:8080\n", config)
        self.assertNotIn("https:\n", config)
        self.assertIn("data_volume: /owned-fixture/data\n", config)

    def test_services_publish_no_ports_and_wait_for_candidate_health(self):
        generated = {"services": {}, "networks": {"harbor": {"internal": False}}}
        for name, component in (("log", "harbor-log"), ("postgresql", "harbor-db"), ("core", "harbor-core"),
                                ("proxy", "nginx-photon"), ("jobservice", "harbor-jobservice")):
            generated["services"][name] = {"image": "goharbor/" + component + ":v2.15.4",
                "ports": [{"target": 8080, "published": "8080"}], "container_name": name,
                "depends_on": {"log": {"condition": "service_started"}, "core": {"condition": "service_started"}}}
        self.fixture.isolate_services(generated)
        self.assertNotIn("log", generated["services"])
        self.assertTrue(generated["networks"]["harbor"]["internal"])
        self.assertTrue(all("ports" not in service for service in generated["services"].values()))
        self.assertEqual(generated["services"]["core"]["image"], "homelab-harbor-core:build")
        self.assertEqual(generated["services"]["postgresql"]["healthcheck"], {
            "test": ["CMD-SHELL", "test \"$$(cat /proc/1/comm)\" = postgres && psql -U postgres -d registry -Atqc 'SELECT 1'"],
            "interval": "1s",
            "timeout": "5s",
            "retries": 120,
        })
        self.assertEqual(generated["services"]["core"]["depends_on"]["postgresql"], {
            "condition": "service_healthy",
            "required": True,
        })
        for name in ("proxy", "jobservice"):
            self.assertEqual(generated["services"][name]["depends_on"]["core"]["condition"], "service_healthy")


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        recipe = self.root / "recipe"
        recipe.mkdir()
        shutil.copyfile(ROOT / "builds/harbor-core/prepare-source.py", recipe / "prepare-source.py")
        (recipe / "Dockerfile").write_text("fixture only\n")
        (recipe / "patches").mkdir()
        for index in range(1, 7):
            name = f"{index:04}.patch"
            (recipe / "patches" / name).write_text("fixture only\n")
        spec = importlib.util.spec_from_file_location("source", recipe / "prepare-source.py")
        self.source = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.source)
        self.contract = recipe / "source.json"
        self.destination = self.root / "context"

    def archive(self, name="harbor-fixture/src/pkg/artifact/manager.go", link=None):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as archive:
            info = tarfile.TarInfo(name)
            if link:
                info.type, info.linkname = tarfile.SYMTYPE, link
                archive.addfile(info)
            else:
                data = b"original source\n"
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        data = output.getvalue()
        self.contract.write_text(json.dumps({"revision": "fixture", "archive_url": "https://fixture.invalid/source",
                                             "archive_sha256": hashlib.sha256(data).hexdigest()}))
        return data

    def test_verified_source_applies_each_patch_and_keeps_baseline(self):
        data = self.archive()
        with patch.object(self.source.urllib.request, "urlopen", return_value=io.BytesIO(data)), \
                patch.object(self.source.subprocess, "run") as commands:
            self.source.prepare(self.destination)
        self.assertEqual([call.args[0][:2] + [Path(call.args[0][2]).name]
                          for call in commands.call_args_list],
                         [["git", "apply", f"{index:04}.patch"] for index in range(1, 7)])
        self.assertTrue(all(call.kwargs["check"] for call in commands.call_args_list))
        self.assertEqual((self.destination / "homelab-build/original-manager.go").read_bytes(), b"original source\n")

    def test_rejected_patch_leaves_applicable_hunk_untouched(self):
        data = self.archive()
        first_patch = self.contract.parent / "patches/0001.patch"
        first_patch.write_text(
            "--- a/src/pkg/artifact/manager.go\n+++ b/src/pkg/artifact/manager.go\n"
            "@@ -1 +1 @@\n-original source\n+patched source\n"
            "--- a/missing.go\n+++ b/missing.go\n"
            "@@ -1 +1 @@\n-missing source\n+patched source\n"
        )
        with patch.object(self.source.urllib.request, "urlopen", return_value=io.BytesIO(data)), \
                self.assertRaises(subprocess.CalledProcessError):
            self.source.prepare(self.destination)
        self.assertEqual((self.destination / "upstream/src/pkg/artifact/manager.go").read_text(), "original source\n")
        self.assertFalse((self.destination / "Dockerfile").exists())

    def test_hash_mismatch_stops_before_extraction_or_patches(self):
        self.archive()
        with patch.object(self.source.urllib.request, "urlopen", return_value=io.BytesIO(b"corrupt")), \
                patch.object(self.source.subprocess, "run") as commands:
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                self.source.prepare(self.destination)
        commands.assert_not_called()
        self.assertFalse(any(self.destination.iterdir()))

    def test_wrong_root_and_escaping_symlink_stop_before_patches(self):
        for name, link in (("other/source", None), ("harbor-fixture/escape", "../../outside")):
            with self.subTest(name=name):
                data = self.archive(name, link)
                with patch.object(self.source.urllib.request, "urlopen", return_value=io.BytesIO(data)), \
                        patch.object(self.source.subprocess, "run") as commands:
                    with self.assertRaises((ValueError, tarfile.FilterError)):
                        self.source.prepare(self.destination)
                commands.assert_not_called()
                self.assertFalse((self.root / "outside").exists())

    def test_nonempty_context_refuses_before_download(self):
        self.archive()
        self.destination.mkdir()
        marker = self.destination / "retained"
        marker.write_text("keep")
        with patch.object(self.source.urllib.request, "urlopen") as download:
            with self.assertRaisesRegex(ValueError, "must be empty"):
                self.source.prepare(self.destination)
        download.assert_not_called()
        self.assertEqual(marker.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
