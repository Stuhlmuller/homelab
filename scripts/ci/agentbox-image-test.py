#!/usr/bin/env python3
"""Exercise pinned source validation and build ordering without registry access."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class ImageBuildTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="agentbox-image-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.recipe = self.root / "builds/agentbox"
        self.recipe.mkdir(parents=True)
        for name in ("source.json", "prepare-source.py", "build.sh"):
            shutil.copyfile(ROOT / "builds/agentbox" / name, self.recipe / name)
        self.contract = json.loads((self.recipe / "source.json").read_text())
        self.revision = self.contract["revision"]
        self.archive = self.root / "source.tar.gz"
        self.calls = self.root / "docker-calls"
        self.downloads = self.root / "download-calls"
        self.make_archive()
        tools = self.root / "bin"
        tools.mkdir()
        curl = tools / "curl"
        curl.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, shutil, sys\n'
            'from pathlib import Path\n'
            'Path(os.environ["DOWNLOAD_CALLS"]).write_text(json.dumps(sys.argv[1:]))\n'
            'shutil.copyfile(os.environ["FIXTURE_ARCHIVE"], '
            'sys.argv[sys.argv.index("--output") + 1])\n'
        )
        curl.chmod(0o700)
        docker = tools / "docker"
        docker.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            'with open(os.environ["DOCKER_CALLS"], "a") as output:\n'
            '    output.write(json.dumps(sys.argv[1:]) + "\\n")\n'
            'if sys.argv[1:3] == ["image", "inspect"]:\n'
            '    if sys.argv[4] == "{{.Os}}/{{.Architecture}}":\n'
            '        print(os.environ.get("FIXTURE_PLATFORM", "linux/amd64"))\n'
            '    else:\n'
            '        print(os.environ["FIXTURE_REVISION"])\n'
        )
        docker.chmod(0o700)

    def make_archive(self, extra=None):
        prefix = "agentbox-provider-k8s-" + self.revision
        # The oversized fixture must stay below the download limit but does not
        # need maximum compression to exercise the unpacked size limit.
        with tarfile.open(self.archive, "w:gz", compresslevel=1) as archive:
            files = {
                "LICENSE": b"fixture license\n",
                ".dockerignore": b"**\n!runtime/Dockerfile\n",
                "runtime/Dockerfile": b"FROM scratch\n",
                # This fixture proves the build invokes the downloaded guard and
                # stops on its failure. Real Docker filtering is exercised in CI.
                "scripts/check-build-context.sh": (
                    b'printf \'%s\\n\' \'["context-guard"]\' >>"$DOCKER_CALLS"\n'
                    b'exit "${FIXTURE_GUARD_EXIT:-0}"\n'
                ),
            }
            for name, data in files.items():
                member = tarfile.TarInfo(f"{prefix}/{name}")
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
            if extra:
                with tempfile.TemporaryFile() as payload:
                    payload.truncate(extra.size)
                    archive.addfile(extra, payload)
        self.contract["archive_sha256"] = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        (self.recipe / "source.json").write_text(json.dumps(self.contract))

    def run_build(self, arguments=(), **environment):
        result = subprocess.run(
            ["bash", str(self.recipe / "build.sh"), *arguments],
            cwd=self.root,
            env={**os.environ, "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}",
                 "FIXTURE_ARCHIVE": str(self.archive), "FIXTURE_REVISION": self.revision,
                 "DOCKER_CALLS": str(self.calls), "DOWNLOAD_CALLS": str(self.downloads),
                 "TMPDIR": str(self.root), **environment},
            capture_output=True, text=True, timeout=20, check=False,
        )
        self.assertEqual(list(self.root.glob("agentbox-build.*")), [])
        self.assertEqual(list(self.root.glob("agentbox-source-*")), [])
        return result

    def docker_calls(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_verified_source_runs_guard_build_and_offline_smoke(self):
        result = self.run_build()
        self.assertEqual(result.returncode, 0, result.stderr)
        download = json.loads(self.downloads.read_text())
        self.assertEqual(download[0], "--disable")
        self.assertEqual(download[-1], self.contract["archive_url"])
        self.assertEqual(download[download.index("--max-time") + 1], "120")
        calls = self.docker_calls()
        self.assertEqual(calls[0], ["context-guard"])
        self.assertEqual(calls[1], [
            "build", "--platform=linux/amd64", "--file", "runtime/Dockerfile",
            "--label", f"org.opencontainers.image.revision={self.revision}",
            "--tag", "homelab-agentbox-runtime:build", ".",
        ])
        self.assertEqual(calls[-1][:7], [
            "run", "--rm", "--network", "none", "homelab-agentbox-runtime:build", "bash", "-ec",
        ])

    def test_changed_download_stops_before_extraction_or_docker(self):
        self.archive.write_bytes(b"changed download")
        result = self.run_build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 mismatch", result.stderr)
        self.assertFalse(self.calls.exists())

    def test_other_source_url_is_rejected_before_download(self):
        self.contract["archive_url"] = "https://example.invalid/source.tar.gz"
        (self.recipe / "source.json").write_text(json.dumps(self.contract))
        result = self.run_build()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.downloads.exists())
        self.assertFalse(self.calls.exists())

    def test_unsafe_or_oversized_archive_is_rejected_before_docker(self):
        prefix = "agentbox-provider-k8s-" + self.revision
        entries = [tarfile.TarInfo(name) for name in (
            "/outside", f"{prefix}/../../outside", "other/source",
            f"{prefix}/runtime/Dockerfile",
        )]
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE):
            member = tarfile.TarInfo(f"{prefix}/link")
            member.type = kind
            member.linkname = "/outside"
            entries.append(member)
        large = tarfile.TarInfo(f"{prefix}/large")
        large.size = 64 * 1024 * 1024 + 1
        entries.append(large)
        for member in entries:
            with self.subTest(path=member.name, kind=member.type):
                self.make_archive(member)
                result = self.run_build()
                self.assertNotEqual(result.returncode, 0)
                diagnostic = "source archive exceeds extraction limits" if member is large else (
                    "unsafe or duplicate AgentBox source archive entry")
                self.assertIn(diagnostic, result.stderr)
                self.assertFalse(self.calls.exists())
                self.assertFalse((self.root / "outside").exists())

    def test_failed_context_guard_prevents_runtime_build(self):
        result = self.run_build(FIXTURE_GUARD_EXIT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.docker_calls(), [["context-guard"]])

    def test_wrong_platform_or_revision_prevents_runtime_smoke(self):
        for environment in ({"FIXTURE_PLATFORM": "linux/arm64"},
                            {"FIXTURE_REVISION": "0" * 40}):
            with self.subTest(environment=environment):
                self.calls.unlink(missing_ok=True)
                result = self.run_build(**environment)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(call[0] == "run" for call in self.docker_calls()))

    def test_build_rejects_caller_source_inputs(self):
        result = self.run_build(arguments=("https://example.invalid/source.tar.gz",))
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.downloads.exists())
        self.assertFalse(self.calls.exists())


if __name__ == "__main__":
    unittest.main()
