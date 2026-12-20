#!/usr/bin/env python3
"""Exercise publication and mirror gates without contacting services."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
SHA = "f76c27834ff987aa1dfad81d0c9ff273be7dd3cd"
# checkov:skip=CKV_SECRET_6: Inert test sentinel for credential leak detection.
SECRET_SENTINEL = "private-test-credential-must-never-appear"


def harbor_source(reference):
    """Match the registry authority and mirror project of a Skopeo read."""
    ref = urlsplit(reference)
    return (ref.scheme == "docker" and ref.netloc == "harbor.stinkyboi.com"
            and ref.path.startswith("/mirror/") and not ref.query and not ref.fragment)


class HarborPublicationGates(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="harbor-gates-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for directory in ("scripts/ci", "scripts/config", "clusters/homelab/apps/harbor", "bin", "home", "runner"):
            (self.root / directory).mkdir(parents=True)
        shutil.copyfile(ROOT / "scripts/ci/harbor-publish.sh", self.root / "scripts/ci/harbor-publish.sh")
        shutil.copyfile(ROOT / "scripts/ci/harbor-publication-source.sh",
                        self.root / "scripts/ci/harbor-publication-source.sh")
        shutil.copyfile(ROOT / "scripts/ci/harbor-mirror-batches.jq",
                        self.root / "scripts/ci/harbor-mirror-batches.jq")
        shutil.copyfile(ROOT / "clusters/homelab/apps/harbor/signing-job.yaml",
                        self.root / "clusters/homelab/apps/harbor/signing-job.yaml")
        (self.root / "scripts/config/harbor-signing.json").write_text(json.dumps({
            "public_key_sha256": hashlib.sha256(b"test public key\n").hexdigest(),
        }))
        self.mirror_manifest = {"images": [{"source": "docker.io/library/busybox:1@sha256:" + "a" * 64}]}
        self.fleet_mirror_manifest = None
        self.bazarr_mirror_manifest = None
        self.mastodon_mirror_manifest = None
        self.traefik_mirror_manifest = None
        self.harbor_mirror_manifest = None
        self.renovate_mirror_manifest = None
        self.n8n_mirror_manifest = None
        self.chainguard_mirror_manifest = None
        self.dns_mirror_manifest = None
        self.litellm_mirror_manifest = None
        self.prometheus_mirror_manifest = None
        self.home_assistant_mirror_manifest = None
        self.uptime_kuma_mirror_manifest = None
        self.adguard_mirror_manifest = None
        self.cilium_mirror_manifest = None
        self.kagent_mirror_manifest = None
        self.homepage_mirror_manifest = None
        self.affine_mirror_manifest = None
        self.cleanuparr_mirror_manifest = None
        self.maintainerr_mirror_manifest = None
        self.argocd_mirror_manifest = None
        self.canary_mirror_manifest = None
        self.calls = self.root / "external-calls"
        self.env = {
            "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}",
            "HOME": str(self.root / "home"),
            "RUNNER_TEMP": str(self.root / "runner"),
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "Stuhlmuller/homelab",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": SHA,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_WORKFLOW_REF": "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main",
            "GITHUB_STEP_SUMMARY": str(self.root / "summary"),
            "GITHUB_OUTPUT": str(self.root / "outputs"),
            "EXPECTED_SHA": SHA,
            "OCTELIUM_AUTH_TOKEN": SECRET_SENTINEL,
            "KUBE_API_SERVER_URL": "https://kubernetes-api-ci.stinkyboi.com",
        }
        self.executable("uname", "printf '%s\\n' Linux\n")
        self.git_current_main()
        for command in ("aws", "skopeo", "regctl", "docker", "kubectl", "sudo", "curl", "cosign"):
            self.executable(command, f"printf '%s\\n' {command} >>'{self.calls}'\nexit 97\n")

    def git_current_main(self):
        self.executable("git", f'if [ "$1" = ls-remote ]; then printf "%s\trefs/heads/main\n" {SHA}; '
                        f'else printf "%s\\n" {SHA}; fi\n')

    def executable(self, name, body):
        script = self.root / "bin" / name
        script.write_text("#!/bin/sh\n" + body)
        script.chmod(0o700)

    def run_helper(self, mode="publish", *, tailnet=False, tailnet_kubernetes=False,
                   preserve_mirror_context=False):
        if mode == "mirror" or mode.startswith("mirror-"):
            if not preserve_mirror_context:
                self.env["GITHUB_EVENT_NAME"] = "push"
                self.env["GITHUB_REF"] = "refs/heads/main"
                self.env["GITHUB_WORKFLOW_REF"] = (
                    "Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main"
                )
        (self.root / "scripts/config/harbor-images.json").write_text(json.dumps(self.mirror_manifest))
        fleet_manifest_path = self.root / "scripts/config/harbor-fleet-images.json"
        if self.fleet_mirror_manifest is None:
            fleet_manifest_path.unlink(missing_ok=True)
        else:
            fleet_manifest_path.write_text(json.dumps(self.fleet_mirror_manifest))
        bazarr_manifest_path = self.root / "scripts/config/harbor-bazarr-images.json"
        if self.bazarr_mirror_manifest is None:
            bazarr_manifest_path.unlink(missing_ok=True)
        else:
            bazarr_manifest_path.write_text(json.dumps(self.bazarr_mirror_manifest))
        mastodon_manifest_path = self.root / "scripts/config/harbor-mastodon-images.json"
        if self.mastodon_mirror_manifest is None:
            mastodon_manifest_path.unlink(missing_ok=True)
        else:
            mastodon_manifest_path.write_text(json.dumps(self.mastodon_mirror_manifest))
        traefik_manifest_path = self.root / "scripts/config/harbor-traefik-images.json"
        if self.traefik_mirror_manifest is None:
            traefik_manifest_path.unlink(missing_ok=True)
        else:
            traefik_manifest_path.write_text(json.dumps(self.traefik_mirror_manifest))
        chainguard_path = self.root / "scripts/config/harbor-chainguard-images.json"
        if self.chainguard_mirror_manifest is None:
            chainguard_path.unlink(missing_ok=True)
        else:
            chainguard_path.write_text(json.dumps(self.chainguard_mirror_manifest))
        harbor_path = self.root / "scripts/config/harbor-runtime-images.json"
        if self.harbor_mirror_manifest is None:
            harbor_path.unlink(missing_ok=True)
        else:
            harbor_path.write_text(json.dumps(self.harbor_mirror_manifest))
        renovate_path = self.root / "scripts/config/harbor-renovate-images.json"
        if self.renovate_mirror_manifest is None:
            renovate_path.unlink(missing_ok=True)
        else:
            renovate_path.write_text(json.dumps(self.renovate_mirror_manifest))
        n8n_path = self.root / "scripts/config/harbor-n8n-images.json"
        if self.n8n_mirror_manifest is not None:
            n8n_path.write_text(json.dumps(self.n8n_mirror_manifest))
        dns_path = self.root / "scripts/config/harbor-dns-images.json"
        if self.dns_mirror_manifest is None:
            dns_path.unlink(missing_ok=True)
        else:
            dns_path.write_text(json.dumps(self.dns_mirror_manifest))
        litellm_path = self.root / "scripts/config/harbor-litellm-images.json"
        if self.litellm_mirror_manifest is None:
            litellm_path.unlink(missing_ok=True)
        else:
            litellm_path.write_text(json.dumps(self.litellm_mirror_manifest))
        prometheus_path = self.root / "scripts/config/harbor-prometheus-images.json"
        if self.prometheus_mirror_manifest is None:
            prometheus_path.unlink(missing_ok=True)
        else:
            prometheus_path.write_text(json.dumps(self.prometheus_mirror_manifest))
        home_assistant_path = self.root / "scripts/config/harbor-home-assistant-images.json"
        if self.home_assistant_mirror_manifest is None:
            home_assistant_path.unlink(missing_ok=True)
        else:
            home_assistant_path.write_text(json.dumps(self.home_assistant_mirror_manifest))
        uptime_kuma_path = self.root / "scripts/config/harbor-uptime-kuma-images.json"
        if self.uptime_kuma_mirror_manifest is None:
            uptime_kuma_path.unlink(missing_ok=True)
        else:
            uptime_kuma_path.write_text(json.dumps(self.uptime_kuma_mirror_manifest))
        adguard_path = self.root / "scripts/config/harbor-adguard-images.json"
        if self.adguard_mirror_manifest is None:
            adguard_path.unlink(missing_ok=True)
        else:
            adguard_path.write_text(json.dumps(self.adguard_mirror_manifest))
        cilium_path = self.root / "scripts/config/harbor-cilium-images.json"
        if self.cilium_mirror_manifest is None:
            cilium_path.unlink(missing_ok=True)
        else:
            cilium_path.write_text(json.dumps(self.cilium_mirror_manifest))
        kagent_path = self.root / "scripts/config/harbor-kagent-images.json"
        if self.kagent_mirror_manifest is None:
            kagent_path.unlink(missing_ok=True)
        else:
            kagent_path.write_text(json.dumps(self.kagent_mirror_manifest))
        homepage_path = self.root / "scripts/config/harbor-homepage-images.json"
        if self.homepage_mirror_manifest is None:
            homepage_path.unlink(missing_ok=True)
        else:
            homepage_path.write_text(json.dumps(self.homepage_mirror_manifest))
        affine_path = self.root / "scripts/config/harbor-affine-images.json"
        if self.affine_mirror_manifest is None:
            affine_path.unlink(missing_ok=True)
        else:
            affine_path.write_text(json.dumps(self.affine_mirror_manifest))
        maintainerr_path = self.root / "scripts/config/harbor-maintainerr-images.json"
        if self.maintainerr_mirror_manifest is None:
            maintainerr_path.unlink(missing_ok=True)
        else:
            maintainerr_path.write_text(json.dumps(self.maintainerr_mirror_manifest))
        cleanuparr_path = self.root / "scripts/config/harbor-cleanuparr-images.json"
        if self.cleanuparr_mirror_manifest is None:
            cleanuparr_path.unlink(missing_ok=True)
        else:
            cleanuparr_path.write_text(json.dumps(self.cleanuparr_mirror_manifest))
        argocd_path = self.root / "scripts/config/harbor-argocd-images.json"
        if self.argocd_mirror_manifest is None:
            argocd_path.unlink(missing_ok=True)
        else:
            argocd_path.write_text(json.dumps(self.argocd_mirror_manifest))
        canary_path = self.root / "scripts/config/harbor-image-updater-canary.json"
        if self.canary_mirror_manifest is None:
            canary_path.unlink(missing_ok=True)
        else:
            canary_path.write_text(json.dumps(self.canary_mirror_manifest))
        args = ["bash", str(self.root / "scripts/ci/harbor-publish.sh"), mode]
        if tailnet:
            args.append("--tailscale")
        if tailnet_kubernetes:
            args.append("--tailscale-kubernetes")
        result = subprocess.run(
            args,
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        public_status = self.root / "runner/harbor-mirror-status"
        self.public_status = public_status.read_text() if public_status.exists() else ""
        if public_status.exists():
            self.assertEqual(public_status.stat().st_mode & 0o777, 0o600)
            public_status.unlink()  # Workflow prints this safe file and removes it on exit.
        self.assertNotIn(SECRET_SENTINEL, result.stdout + result.stderr + self.public_status)
        return result

    def rejected(self, mode="publish", *, tailnet=False, preserve_mirror_context=False):
        result = self.run_helper(mode, tailnet=tailnet,
                                 preserve_mirror_context=preserve_mirror_context)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.calls.exists(), "A refusal path reached a credential or service command")
        return result

    def transport_mocks(self, failure=None, mirror=False, resume=True, oci_index=False,
                        missing_error=None, registries=("docker.io", "quay.io"),
                        source_error="toomanyrequests", destination_error="502 Bad Gateway",
                        core=False, enterprise=False, agentbox=False,
                        forward_start_delay=0, canary=False, home_assistant=False, mirror_names=None, deluge=False):
        """Replace service clients and runner sudo; never modify real host routing."""
        if failure and failure.startswith("mirror-regctl-"):
            oci_index = True
        manifests = {}
        names = ["homelab-harbor-core"] if core else ["homelab-nofx-backend", "homelab-nofx-frontend"]
        if mirror_names is not None:
            names = mirror_names
        if canary:
            names = ["busybox"]
        if deluge:
            names = ["homelab-deluge-vpn"]
            self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/deluge-vpn-image.yml@refs/heads/main"
        if enterprise:
            names = ["homelab-oce-controller", "homelab-oce-runtime", "homelab-oce-cli",
                     "homelab-oce-operator"]
            self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/openclaw-enterprise-images.yml@refs/heads/main"
        if core:
            self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main"
        if agentbox:
            names = ["agentbox-runtime"]
            self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/agentbox-images.yml@refs/heads/main"
        if not mirror:
            (self.root / "scripts/ci/tailscale-access-check.py").write_text(
                "import sys\nassert sys.argv[1:] == ['apply']\n")
        published_manifests = {name: json.dumps({"schemaVersion": 2, "current_build": name,
            **({"canary_variant": canary} if canary else {}),
            **({"mediaType": "application/vnd.oci.image.index.v1+json"} if oci_index else {})}) for name in names}
        self.published_digests = {
            name: "sha256:" + hashlib.sha256(raw.encode()).hexdigest()
            for name, raw in published_manifests.items()
        }
        if mirror:
            self.env["GITHUB_EVENT_NAME"] = "push"
            self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main"
            (self.root / "published-images.json").unlink(missing_ok=True)
            self.mirror_manifest = {"images": []}
            for registry, name in zip(registries, names):
                digest = self.published_digests[name]
                repository = ("ghcr.io/home-assistant/home-assistant" if home_assistant and registry == "ghcr.io"
                              else f"{registry}/library/{name}")
                source = f"{repository}:stable@{digest}"
                self.mirror_manifest["images"].append({"source": source})
                destination = f"harbor.stinkyboi.com/mirror/{repository}"
                manifests[f"{repository}@{digest}"] = published_manifests[name]
                manifests[f"{destination}@{digest}"] = published_manifests[name]
                manifests[f"{destination}:{digest.removeprefix('sha256:')}"] = published_manifests[name]
                manifests[f"{destination}:stable"] = published_manifests[name]
        fixture = {
            "root": str(self.root),
            "failure": failure,
            "manifests": manifests,
            "published_manifests": published_manifests,
            "published_digests": self.published_digests,
            "mirror": mirror,
            "core": core,
            "agentbox": agentbox,
            "resume": resume and missing_error is None,
            "missing_error": missing_error or "manifest unknown",
            "source_error": source_error,
            "destination_error": destination_error,
            "forward_start_delay": forward_start_delay,
        }
        mock = "#!/usr/bin/env python3\nFIXTURE = " + repr(fixture) + "\n" + textwrap.dedent('''\
            import json
            import os
            from pathlib import Path
            import signal
            import sys
            import time

            root = Path(FIXTURE["root"])
            command = Path(sys.argv[0]).name
            args = sys.argv[1:]
            def fail_read(kind, messages, partial=None):
                failure = FIXTURE["failure"]
                if failure not in messages:
                    return
                marker = root / (kind + "-failed")
                if failure.endswith("-once") and marker.exists():
                    return
                if failure.endswith("-four"):
                    failures = int(marker.read_text()) if marker.exists() else 0
                    if failures == 4:
                        return
                    marker.write_text(str(failures + 1))
                else:
                    marker.touch()
                if partial is not None:
                    (partial / "partial").write_text("incomplete")
                print(messages[failure] + " private-test-credential-must-never-appear", file=sys.stderr)
                raise SystemExit(22)
            with (root / "external-calls").open("a") as log:
                # The real kubeconfig helper supplies its token to kubectl.
                safe_args = ["[credential]" if arg.startswith("--token=") else arg for arg in args]
                log.write(json.dumps({"command": command, "args": safe_args}) + "\\n")
            if command == "sudo":
                args = args[1:]  # -n
                if args[0] == "tee":
                    (root / "host-route").write_text(sys.stdin.read())
                elif args[0] == "sed":
                    (root / "host-route").unlink(missing_ok=True)
                    if FIXTURE["failure"] == "enterprise-cleanup":
                        raise SystemExit(23)
                elif args[0] != "setcap":
                    raise SystemExit(96)
            elif command == "kubectl":
                if args[0] == "config":
                    (root / "home/.kube/config").write_text("private mock kubeconfig")
                    if FIXTURE["failure"] == "kubeconfig":
                        raise SystemExit(12)
                elif "create" in args:
                    job = json.loads(Path(args[args.index("-f") + 1]).read_text())
                    pod = job["spec"]["template"]["spec"]
                    sign = pod["initContainers"][1]
                    assert sign["name"] == "sign"
                    for flag in ("--tlog-upload=false", "--use-signing-config=false",
                                 "--new-bundle-format=false", "--oidc-disable-ambient-providers"):
                        assert flag in sign["args"]
                    project = "agentbox" if FIXTURE["agentbox"] else "homelab"
                    expected = [f"harbor.stinkyboi.com/{project}/" + name + "@" + digest
                                for name, digest in FIXTURE["published_digests"].items()]
                    assert sign["args"][-len(expected):] == expected
                    labels = job["spec"]["template"]["metadata"]["labels"]
                    assert labels["app.kubernetes.io/name"] == "harbor-image-signer"
                    assert labels["istio.io/dataplane-mode"] == "ambient"
                    assert pod["serviceAccountName"] == "harbor-image-signer"
                    assert pod["automountServiceAccountToken"] is False
                    assert pod["hostAliases"] == [{"ip": "10.96.0.50", "hostnames": ["harbor.stinkyboi.com"]}]
                    assert not pod.get("hostNetwork", False)
                    assert job["spec"]["backoffLimit"] == 0
                    assert job["spec"]["activeDeadlineSeconds"] == 300
                    assert job["spec"]["ttlSecondsAfterFinished"] == 600
                    (root / "signing-job.json").write_text(json.dumps(job))
                    print(json.dumps({"metadata": {"name": "harbor-sign-abcde",
                                                  "uid": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"}}))
                elif "wait" in args:
                    if FIXTURE["failure"] == "sign":
                        raise SystemExit(16)
                elif "get" in args:
                    assert "pods" in args, "CI must never read the signing Secret"
                    assert "batch.kubernetes.io/controller-uid=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee" in args
                    owner = "wrong-owner" if FIXTURE["failure"] == "signer-owner" else "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
                    print(json.dumps({"items": [{"metadata": {"ownerReferences": [{"kind": "Job", "uid": owner}]},
                        "status": {"containerStatuses": [{"name": "public-key", "state": {"terminated": {
                            "exitCode": 0, "message": "test public key\\n"}}}]}}]}))
                elif "port-forward" in args:
                    # Mock curl treats the atomic rename as readiness. A rejected
                    # main check can stop the forward immediately after that.
                    # Close the launch record before publishing the ready PID.
                    (root / "forward-pid.tmp").write_text(str(os.getpid()))
                    with (root / "forward-pids").open("a") as recorded:
                        recorded.write(str(os.getpid()) + "\\n")
                    (root / "forward-pid.tmp").replace(root / "forward-pid")
                    if FIXTURE["failure"] == "forward":
                        print("x" * 70000 + "private port-forward fixture", file=sys.stderr)
                        raise SystemExit(13)
                    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
                    while True:
                        time.sleep(0.1)
            elif command == "timeout":
                # Keep the real port-forward process lifecycle, without a network socket.
                time.sleep(FIXTURE["forward_start_delay"])
                os.execv(args[3], args[3:])
            elif command == "curl":
                if FIXTURE["failure"] == "push-retry-readiness" and (root / "push-transport-failed").exists():
                    raise SystemExit(7)
                if FIXTURE["failure"] == "forward":
                    print("private readiness fixture", file=sys.stderr)
                    time.sleep(0.2)
                    raise SystemExit(7)
                # Real TLS readiness cannot succeed until the background forward
                # listens. Wait for this fixture's current live process too.
                for _ in range(500):
                    try:
                        os.kill(int((root / "forward-pid").read_text()), 0)
                        break
                    except (FileNotFoundError, ProcessLookupError, ValueError):
                        time.sleep(0.01)
                else:
                    raise SystemExit(7)
                if FIXTURE["failure"] in ("mirror-regctl-restart-readiness-once",
                                          "mirror-regctl-restart-readiness-always") and \
                        (root / "regctl-pull-failed").exists():
                    for _ in range(50):
                        if len((root / "forward-pids").read_text().splitlines()) >= 2:
                            break
                        time.sleep(0.01)
                    launches = len((root / "forward-pids").read_text().splitlines())
                    if launches == 2 or (FIXTURE["failure"] == "mirror-regctl-restart-readiness-always" and launches > 2):
                        print("private restarted-forward readiness fixture", file=sys.stderr)
                        raise SystemExit(7)
                print("401", end="")
            elif command == "aws":
                assert args[0] == "ssm", "No cloud signing calls allowed"
                print("private-test-credential-must-never-appear")
            elif command == "cosign":
                assert args[0] == "verify", "Signing must happen inside the cluster"
                project = "agentbox" if FIXTURE["agentbox"] else "homelab"
                assert args[-1].startswith(f"harbor.stinkyboi.com/{project}/")
                assert "@sha256:" in args[-1]
                assert os.environ["DOCKER_CONFIG"]
                if FIXTURE["agentbox"]:
                    config = Path(os.environ["DOCKER_CONFIG"]) / "config.json"
                    assert json.loads(config.read_text()) == {"username": "robot$agentbox+pull"}
                assert "--new-bundle-format=false" in args
                assert "--insecure-ignore-tlog" in args
                assert Path(args[args.index("--key") + 1]).read_text().strip() == "test public key"
                if FIXTURE["failure"] == "verify":
                    raise SystemExit(16)
            elif command == "skopeo":
                if args[0] == "login":
                    assert sys.stdin.read().strip() == "private-test-credential-must-never-appear"
                    authfile = Path(args[args.index("--authfile") + 1])
                    username = args[args.index("--username") + 1]
                    assert username in {"robot$homelab+publisher", "robot$mirror+publisher", "robot$mirror+pull",
                                        "robot$agentbox+publisher", "robot$agentbox+pull"}
                    authfile.write_text(json.dumps({"username": username}))
                    assert authfile.stat().st_mode & 0o077 == 0
                elif args[0] == "inspect":
                    if args[-1].startswith("dir:"):
                        sys.stdout.write((Path(args[-1][4:]) / "manifest.json").read_text())
                        raise SystemExit(0)
                    reference = args[-1].removeprefix("docker://")
                    if "--config" in args:
                        revision = (root / "stable-revision").read_text()
                        print(json.dumps({"config": {"Labels": {"org.opencontainers.image.revision": revision}}}))
                        raise SystemExit(0)
                    name = reference.rsplit("/", 1)[1].split("@", 1)[0].split(":", 1)[0]
                    published_file = root / "published-images.json"
                    published = json.loads(published_file.read_text()) if published_file.exists() else {}
                    if FIXTURE["mirror"] and reference.startswith("harbor.stinkyboi.com/"):
                        assert "--no-creds" not in args
                        authfile = Path(args[args.index("--authfile") + 1])
                        assert json.loads(authfile.read_text()) == {"username": "robot$mirror+pull"}
                    if FIXTURE["agentbox"]:
                        authfile = Path(args[args.index("--authfile") + 1])
                        assert json.loads(authfile.read_text()) == {"username": "robot$agentbox+pull"}
                    if FIXTURE["core"] and reference.endswith(":stable"):
                        authfile = Path(args[args.index("--authfile") + 1])
                        assert json.loads(authfile.read_text()) == {"username": "robot$homelab+publisher"}
                        if FIXTURE["failure"] == "core-alias-readback":
                            raise SystemExit(18)
                    if FIXTURE["mirror"] and ":" in reference and not reference.endswith(":stable"):
                        fail_read("digest-lookup", {
                            "mirror-digest-503-once": "HTTP status code: 503",
                            "mirror-digest-503-always": "HTTP status code: 503",
                            "mirror-digest-auth": "unauthorized; HTTP status code: 503",
                            "mirror-digest-invalid": "digest mismatch; connection reset",
                        })
                        if FIXTURE["failure"] == "mirror-lookup":
                            print("connection refused private-test-credential-must-never-appear", file=sys.stderr)
                            raise SystemExit(18)
                        if not FIXTURE["resume"] and reference not in published:
                            artifact = reference.removeprefix("harbor.stinkyboi.com/")
                            print(FIXTURE["missing_error"].format(artifact=artifact, repository=artifact.rsplit(":", 1)[0]),
                                  file=sys.stderr)
                            raise SystemExit(1)
                    if FIXTURE["mirror"] and reference.endswith(":stable"):
                        if FIXTURE["failure"] == "mirror-alias-lookup":
                            print("connection refused private-test-credential-must-never-appear", file=sys.stderr)
                            raise SystemExit(18)
                        fail_read("alias-lookup", {
                            "mirror-alias-lookup-once": "connection reset",
                            "mirror-alias-lookup-auth": "unauthorized; connection reset",
                        })
                        if not FIXTURE["resume"] and reference not in published:
                            print("manifest unknown", file=sys.stderr)
                            raise SystemExit(1)
                        if reference in published:
                            fail_read("alias", {
                                "mirror-alias-verify-once": "connection reset",
                                "mirror-alias-verify-auth": "unauthorized; connection reset",
                                "mirror-alias-verify-missing": "manifest unknown; connection reset",
                                "mirror-alias-verify-digest": "digest mismatch; connection reset",
                            })
                    if reference.endswith(":issue-1846-canary") and reference not in published:
                        print("manifest unknown", file=sys.stderr)
                        raise SystemExit(1)
                    raw = published.get(reference) or FIXTURE["manifests"][reference]
                    if "--no-creds" in args:
                        authfile = Path(args[args.index("--authfile") + 1])
                        assert json.loads(authfile.read_text()) == {"auths": {}}
                    if FIXTURE["failure"] in ("digest", "mirror-existing-digest") and name.endswith(("frontend", "controller", "agentbox-runtime")):
                        raw += "corruption"
                    if FIXTURE["failure"] == "mirror-tag" and reference.endswith(":stable"):
                        raw += "tag corruption"
                    if FIXTURE["failure"] == "core-alias-digest" and reference.endswith(":stable"):
                        raw += "tag corruption"
                    if FIXTURE["failure"] in ("mirror-existing-alias", "mirror-oci-alias") and reference.endswith(":stable") and reference not in published:
                        raw += "stale alias"
                    sys.stdout.write(raw)
                elif args[0] == "copy" and args[-1].startswith("dir:"):
                    reference = args[-2].removeprefix("docker://")
                    upstream = FIXTURE["mirror"] and not reference.startswith("harbor.stinkyboi.com/")
                    authfile = Path(args[args.index("--src-authfile") + 1])
                    expected_auth = (
                        {"auths": {}} if FIXTURE["mirror"] and upstream
                        else {"username": "robot$mirror+pull"} if FIXTURE["mirror"]
                        else {"username": "robot$agentbox+pull"} if FIXTURE["agentbox"]
                        else {"username": "robot$homelab+publisher"}
                    )
                    assert json.loads(authfile.read_text()) == expected_auth
                    if FIXTURE["mirror"] and upstream:
                        assert "--src-no-creds" in args
                    elif FIXTURE["mirror"]:
                        assert "--src-no-creds" not in args
                    name = reference.rsplit("/", 1)[1].split("@", 1)[0]
                    if upstream and FIXTURE["failure"] in ("mirror-oci-index", "mirror-regctl-pull", "mirror-regctl-digest", "mirror-regctl-pull-once", "mirror-regctl-pull-server-once", "mirror-regctl-pull-server-always", "mirror-regctl-restart-readiness-once", "mirror-regctl-restart-readiness-always", "mirror-regctl-pull-four", "mirror-regctl-pull-always", "mirror-regctl-pull-auth", "mirror-regctl-forward-dies"):
                        print('Manifest list must be converted to type OCI index; Instructed to preserve digests',
                              file=sys.stderr)
                        raise SystemExit(17)
                    if upstream and FIXTURE["failure"] == "mirror-source":
                        print(FIXTURE["source_error"] + " private-test-credential-must-never-appear", file=sys.stderr)
                        raise SystemExit(17)
                    raw = FIXTURE["manifests"][reference] if FIXTURE["mirror"] else FIXTURE["published_manifests"][name]
                    if upstream and FIXTURE["failure"] == "upstream-digest":
                        raw += "corrupted upstream index"
                    if FIXTURE["failure"] == "pull-digest" and not upstream and name.endswith(("frontend", "core", "controller", "agentbox-runtime")):
                        raw += "corrupted download"
                    if FIXTURE["failure"] == "pull" and not upstream and name.endswith(("frontend", "core", "controller", "agentbox-runtime")):
                        raise SystemExit(15)
                    directory = Path(args[-1][4:])
                    assert list(directory.iterdir()) == []
                    if FIXTURE["mirror"] and not upstream:
                        fail_read("skopeo-pull", {
                            "mirror-pull-once": "unexpected EOF",
                            "mirror-pull-http2-once": "stream error: stream ID 19; INTERNAL_ERROR; received from peer",
                            "mirror-pull-server-once": "received unexpected HTTP status: 500",
                            "mirror-pull-server-always": "received unexpected HTTP status: 500",
                            "mirror-pull-always": "unexpected EOF",
                            "mirror-pull-auth": "unauthorized; unexpected EOF",
                            "mirror-pull-forbidden": "403 Forbidden; unexpected EOF",
                            "mirror-pull-missing": "manifest unknown; unexpected EOF",
                            "mirror-pull-http-missing": "HTTP status code: 404; unexpected EOF",
                            "mirror-pull-digest": "digest mismatch; unexpected EOF",
                            "mirror-pull-preserve": "Instructed to preserve digests; unexpected EOF",
                        }, directory)
                    (directory / "manifest.json").write_text(raw)
                    (directory / "blob").write_text("downloaded image content")
                elif args[0] == "copy" and FIXTURE["core"]:
                    name = "homelab-harbor-core"
                    repository = f"harbor.stinkyboi.com/homelab/{name}"
                    assert args[-2:] == [f"docker://{repository}@{FIXTURE['published_digests'][name]}",
                                         f"docker://{repository}:stable"]
                    assert "--all" in args and "--preserve-digests" in args
                    for flag in ("--src-authfile", "--dest-authfile"):
                        authfile = Path(args[args.index(flag) + 1])
                        assert json.loads(authfile.read_text()) == {"username": "robot$homelab+publisher"}
                    if FIXTURE["failure"] == "core-alias-copy":
                        raise SystemExit(19)
                    path = root / "published-images.json"
                    published = json.loads(path.read_text())
                    published[f"{repository}:stable"] = FIXTURE["published_manifests"][name]
                    path.write_text(json.dumps(published))
                elif args[0] == "copy" and FIXTURE["mirror"]:
                    if not args[-2].startswith("dir:"):
                        assert ":" not in args[-2].removeprefix("docker://").split("@")[0], "Skopeo rejects tag@digest"
                    source = args[-2]
                    authfile = Path(args[args.index("--src-authfile") + 1])
                    upstream = not source.startswith(("dir:", "docker://harbor.stinkyboi.com/"))
                    expected_auth = {"auths": {}} if source.startswith("dir:") or upstream else {"username": "robot$mirror+pull"}
                    assert json.loads(authfile.read_text()) == expected_auth
                    if source.startswith("dir:") or upstream:
                        assert "--src-no-creds" in args
                    else:
                        assert "--src-no-creds" not in args
                    authfile = Path(args[args.index("--dest-authfile") + 1])
                    assert json.loads(authfile.read_text()) == {"username": "robot$mirror+publisher"}
                    if args[-2].startswith("dir:"):
                        source_directory = Path(args[-2][4:])
                        assert (source_directory / "blob").is_file()
                        assert (source_directory / "manifest.json").read_text() == FIXTURE["manifests"][args[-1].removeprefix("docker://")]
                        if FIXTURE["failure"] == "mirror-destination":
                            print(FIXTURE["destination_error"] + " private-test-credential-must-never-appear", file=sys.stderr)
                            raise SystemExit(20)
                        if FIXTURE["failure"] == "mirror-oci-destination":
                            print('Manifest list must be converted to type OCI index; Instructed to preserve digests',
                                  file=sys.stderr)
                            raise SystemExit(17)
                        if FIXTURE["failure"] == "mirror-index-child-notfound":
                            target = args[-1].removeprefix("docker://")
                            repository, tag = target.rsplit(":", 1)
                            print(f'not found [http 404]: artifact {repository.removeprefix("harbor.stinkyboi.com/")}@sha256:{tag} not found',
                                  file=sys.stderr)
                            raise SystemExit(17)
                    if FIXTURE["failure"] == "mirror-alias" and args[-1].endswith(":stable"):
                        print("connection reset private-test-credential-must-never-appear", file=sys.stderr)
                        raise SystemExit(19)
                    if FIXTURE["failure"] == "mirror-oci-alias" and args[-1].endswith(":stable"):
                        print('Manifest list must be converted to type OCI index; Instructed to preserve digests',
                              file=sys.stderr)
                        raise SystemExit(17)
                    reference = args[-1].removeprefix("docker://")
                    path = root / "published-images.json"
                    published = json.loads(path.read_text()) if path.exists() else {}
                    published[reference] = FIXTURE["manifests"][reference]
                    path.write_text(json.dumps(published))
                elif args[0] != "copy":
                    raise SystemExit(95)
            elif command == "regctl":
                config = Path(os.environ["REGCTL_CONFIG"])
                docker_config = Path(os.environ["DOCKER_CONFIG"]) / "config.json"
                assert json.loads(docker_config.read_text()) == {"auths": {}}
                if args[:2] == ["registry", "login"]:
                    assert sys.stdin.read().strip() == "private-test-credential-must-never-appear"
                    assert "--pass-stdin" in args and "--skip-check" in args
                    user = args[args.index("--user") + 1]
                    assert user in {"robot$mirror+publisher", "robot$mirror+pull"}
                    config.write_text(json.dumps({"username": user}))
                    assert config.stat().st_mode & 0o077 == 0
                elif args[:2] == ["registry", "set"]:
                    assert config.name == "regctl-chunked-publisher.json"
                    assert json.loads(config.read_text()) == {"username": "robot$mirror+publisher"}
                    assert args[2:] == ["harbor.stinkyboi.com", "--blob-chunk", "16777216",
                                        "--blob-max", "16777216"]
                elif args[:2] == ["image", "copy"]:
                    source, target = args[-2:]
                    assert "@sha256:" in source
                    user = json.loads(config.read_text())["username"]
                    if target.startswith("ocidir://"):
                        assert user == "robot$mirror+pull"
                        assert args[2:-2] == ["--force-recursive"]
                        if FIXTURE["failure"] == "mirror-regctl-pull":
                            raise SystemExit(21)
                        directory = Path(target.removeprefix("ocidir://").split(":", 1)[0])
                        contents = list(directory.iterdir())
                        assert contents == [] or contents == [directory / "partial"]
                        if FIXTURE["failure"] == "mirror-regctl-forward-dies":
                            marker = root / "regctl-forward-failed"
                            if not marker.exists():
                                marker.touch()
                                os.kill(int((root / "forward-pid").read_text()), signal.SIGTERM)
                                print("connection reset private-test-credential-must-never-appear", file=sys.stderr)
                                raise SystemExit(22)
                        fail_read("regctl-pull", {
                            "mirror-regctl-pull-once": "TLS handshake timeout",
                            "mirror-regctl-pull-server-once": "502 Bad Gateway",
                            "mirror-regctl-pull-server-always": "502 Bad Gateway",
                            "mirror-regctl-restart-readiness-once": "TLS handshake timeout",
                            "mirror-regctl-restart-readiness-always": "TLS handshake timeout",
                            "mirror-regctl-pull-four": "TLS handshake timeout",
                            "mirror-regctl-pull-always": "TLS handshake timeout",
                            "mirror-regctl-pull-auth": "unauthorized; TLS handshake timeout",
                        }, directory)
                        (directory / "digest").write_text(source.rsplit("@", 1)[1])
                    else:
                        assert args[2:-2] == []
                        assert user == "robot$mirror+publisher"
                        assert target.startswith("harbor.stinkyboi.com/mirror/")
                        if source.startswith("ghcr.io/home-assistant/home-assistant@"):
                            assert config.name == "regctl-chunked-publisher.json"
                        else:
                            assert config.name == "regctl-publisher.json"
                        reference = target
                        path = root / "published-images.json"
                        published = json.loads(path.read_text()) if path.exists() else {}
                        selected = source if reference.endswith(":issue-1846-canary") else reference
                        published[reference] = FIXTURE["manifests"][selected]
                        path.write_text(json.dumps(published))
                elif args[:2] == ["image", "digest"]:
                    assert json.loads(config.read_text()) == {"username": "robot$mirror+pull"}
                    digest = Path(args[2].removeprefix("ocidir://").split(":", 1)[0], "digest").read_text()
                    print("sha256:" + "0" * 64 if FIXTURE["failure"] == "mirror-regctl-digest" else digest)
                else:
                    raise SystemExit(95)
            elif command == "docker":
                if "login" in args:
                    assert sys.stdin.read().strip() == "private-test-credential-must-never-appear"
                    if FIXTURE["agentbox"]:
                        username = args[args.index("--username") + 1]
                        assert username in {"robot$agentbox+publisher", "robot$agentbox+pull"}
                        config = Path(args[args.index("--config") + 1]) / "config.json"
                        config.write_text(json.dumps({"username": username}))
                elif "push" in args:
                    reference = args[-1]
                    name = reference.rsplit("/", 1)[1].split(":", 1)[0]
                    if name.startswith("homelab-nofx-"):
                        forward = (root / "forward-pid").read_text()
                        os.kill(int(forward), 0)
                        with (root / "push-forwards").open("a") as recorded:
                            recorded.write(f"{name} {forward}\\n")
                    failure = FIXTURE["failure"]
                    if name == "homelab-nofx-frontend":
                        marker = root / "push-transport-failed"
                        if failure == "push-denied":
                            print("denied: connection reset by peer during previous attempt", file=sys.stderr)
                            raise SystemExit(24)
                        if failure == "push-ambiguous":
                            print("connection reset by peer during previous attempt", file=sys.stderr)
                            print("unknown registry failure", file=sys.stderr)
                            raise SystemExit(24)
                        if failure in ("push-reset", "push-eof", "push-reset-always", "push-retry-readiness") and (
                                not marker.exists() or failure == "push-reset-always"):
                            marker.touch()
                            print("private-test-credential-must-never-appear", file=sys.stderr)
                            error = "EOF" if failure == "push-eof" else "connection reset by peer"
                            print(f'Put "https://{reference}": {error}', file=sys.stderr)
                            raise SystemExit(25)
                    path = root / "published-images.json"
                    published = json.loads(path.read_text()) if path.exists() else {}
                    assert reference not in published, "current build was published twice"
                    published[reference] = FIXTURE["published_manifests"][name]
                    path.write_text(json.dumps(published))
                elif args[:2] == ["image", "inspect"]:
                    if "org.opencontainers.image.revision" in args[3]:
                        print(os.environ["GITHUB_SHA"])
                        raise SystemExit(0)
                    repository = args[-1].split(":", 1)[0]
                    name = repository.rsplit("/", 1)[1]
                    print(json.dumps([repository + "@" + FIXTURE["published_digests"][name]]))
            else:
                raise SystemExit(94)
            ''')
        for command in ("aws", "skopeo", "regctl", "docker", "kubectl", "sudo", "curl", "timeout", "cosign"):
            path = self.root / "bin" / command
            path.write_text(mock)
            path.chmod(0o700)
        # Readiness polling calls sleep up to 90 times. Record each delay
        # without launching a Python interpreter for every simulated wait.
        self.executable("sleep", f"""test "$#" -eq 1 || exit 96
case "$1" in
    ''|*[!0-9]*) exit 96 ;;
esac
printf '{{"command": "sleep", "args": ["%s"]}}\\n' "$1" >>'{self.calls}'
""")
        shutil.copyfile(ROOT / "scripts/ci/install-kubeconfig.sh", self.root / "scripts/ci/install-kubeconfig.sh")

    def assert_cleaned(self):
        self.assertFalse((self.root / "host-route").exists())
        self.assertFalse((self.root / "home/.kube/config").exists())
        self.assertEqual(list((self.root / "runner").iterdir()), [])
        pidfile = self.root / "forward-pids"
        if pidfile.exists():
            for pid in pidfile.read_text().splitlines():
                with self.assertRaises(ProcessLookupError):
                    os.kill(int(pid), 0)

    def calls_for(self, command):
        return [
            call["args"] for call in map(json.loads, self.calls.read_text().splitlines())
            if call["command"] == command
        ]

    def assert_mirror_copy_credentials(self, copies):
        for args in copies:
            self.assertIn("--all", args)
            self.assertIn("--preserve-digests", args)
            source = args[-2]
            source_auth = Path(args[args.index("--src-authfile") + 1]).name
            self.assertTrue(harbor_source(source))
            self.assertNotIn("--src-no-creds", args)
            self.assertEqual(source_auth, "mirror-pull-auth.json")
            self.assertTrue(args[-1].startswith("dir:"))
            self.assertNotIn("--dest-authfile", args)

    def assert_harbor_only_read_access(self):
        for args in self.calls_for("skopeo"):
            references = [value for value in args if value.startswith("docker://")]
            self.assertTrue(all(harbor_source(value)
                                for value in references), references)
            if args[0] == "copy":
                self.assertTrue(args[-1].startswith("dir:"), args)
        for args in self.calls_for("regctl"):
            if args[:2] == ["image", "copy"]:
                self.assertTrue(harbor_source("docker://" + args[-2]), args)
                self.assertTrue(args[-1].startswith("ocidir:"), args)
            elif args[:2] == ["registry", "login"]:
                self.assertEqual(args[2], "harbor.stinkyboi.com")
            else:
                self.assertEqual(args[:2], ["image", "digest"])
                self.assertTrue(args[-1].startswith("ocidir:"), args)

    def test_mirror_source_matches_the_exact_registry_and_project(self):
        self.assertTrue(harbor_source("docker://harbor.stinkyboi.com/mirror/example/image:tag"))
        self.assertFalse(harbor_source("docker://other.example.org/mirror/example/image:tag"))
        self.assertFalse(harbor_source("docker://harbor.stinkyboi.com/other/example/image:tag"))

    def test_cert_manager_pkcs8_key_import_and_public_key_handoff(self):
        # Exercise the real pinned CLI's file/password contract without services.
        private = self.root / "tls.key"
        prefix = self.root / "cosign"
        public = self.root / "termination-message"
        env = {**os.environ, "COSIGN_PASSWORD": SECRET_SENTINEL}
        commands = [
            ["openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", str(private)],
            ["cosign", "import-key-pair", "--key", str(private), "--output-key-prefix", str(prefix)],
            ["cosign", "public-key", "--key", str(prefix) + ".key", "--outfile", str(public)],
        ]
        for command in commands:
            result = subprocess.run(command, env=env, capture_output=True, timeout=30, check=False)
            self.assertEqual(result.returncode, 0, "Local signing key conversion failed")
            self.assertNotIn(SECRET_SENTINEL.encode(), result.stdout + result.stderr)
        expected = subprocess.run(["openssl", "pkey", "-in", str(private), "-pubout"],
                                  capture_output=True, check=True).stdout
        self.assertEqual(public.read_bytes(), expected)
        self.assertLess(public.stat().st_size, 4096)

    def test_feature_branch_cannot_reach_credentials(self):
        self.env["GITHUB_REF"] = "refs/heads/codex/unreviewed"
        self.rejected()

    def test_mirror_rejects_invalid_catalog_before_credentials(self):
        valid = self.mirror_manifest["images"][0]
        invalid = [
            {"images": []},
            {"images": [valid, valid]},
            {"images": [valid], "destination": "other"},
            {"images": [{**valid, "destination": "other"}]},
            {"images": [{"source": "docker.io/library/busybox:issue-1846-canary@sha256:" + "a" * 64}]},
            {"images": [{"source": "docker.io/library/busybox:latest"}]},
            {"images": [{"source": "localhost/internal@sha256:" + "a" * 64}]},
            {"images": [{"source": "codeberg.org.evil/k8s-gateway/k8s_gateway:1.9.0@sha256:" + "a" * 64}]},
            {"images": [{"source": "docker.io/library/../private@sha256:" + "a" * 64}]},
            {"images": [valid, {"source": valid["source"].replace("a" * 64, "b" * 64)}]},
        ]
        for catalog in invalid:
            with self.subTest(catalog=catalog):
                self.mirror_manifest = catalog
                self.rejected(mode="mirror")

    def test_full_batches_cover_every_source_once_after_authenticated_pull(self):
        names = [f"fixture-{i}" for i in range(11)]
        self.tailnet_mocks(registries=["docker.io"] * len(names), mirror_names=names)
        summary = self.root / "summary"
        for batch in range(2):
            self.env["HARBOR_MIRROR_BATCH"] = str(batch)
            result = self.run_helper("mirror", tailnet=True)
            self.assertEqual(result.returncode, 0, result.stderr + self.public_status)
            expected = []
            for name in names[batch::2]:
                digest = self.published_digests[name]
                repository = f"harbor.stinkyboi.com/mirror/docker.io/library/{name}"
                expected.append(f"{repository}:{digest.removeprefix('sha256:')}@{digest}")
                self.assertTrue(any(args[0] == "copy" and "--src-authfile" in args
                                    and f"docker://{repository}@{digest}" in args
                                    and args[-1].startswith("dir:")
                                    for args in self.calls_for("skopeo")))
            self.assertEqual(summary.read_text().splitlines(), expected)
            summary.unlink()

    def test_partial_plan_authenticates_only_the_selected_full_pulls(self):
        names = [f"fixture-{i}" for i in range(5)]
        self.tailnet_mocks(registries=["docker.io"] * len(names), mirror_names=names)
        self.env.update(HARBOR_MIRROR_BATCH="0", HARBOR_MIRROR_INDEXES="[1,4]")
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 0, result.stderr + self.public_status)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 2)
        for args, index in zip(copies, (1, 4)):
            name = names[index]
            self.assertIn("--src-authfile", args)
            self.assertIn("--all", args)
            self.assertIn("--preserve-digests", args)
            self.assertIn(f"docker://harbor.stinkyboi.com/mirror/docker.io/library/{name}@{self.published_digests[name]}", args)
            self.assertTrue(args[-1].startswith("dir:"))
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)

    def test_malformed_selection_never_reaches_credentials(self):
        self.env["HARBOR_MIRROR_BATCH"] = "0"
        for indexes in ("[]", "[1]", "[-1]", "[0,0]", "[0.1]", '["0"]', "false", "{"):
            with self.subTest(indexes=indexes):
                self.env["HARBOR_MIRROR_INDEXES"] = indexes
                self.rejected(mode="mirror")

    def test_planned_batches_cover_actual_catalog_without_overlap(self):
        catalog = ROOT / "scripts/config/harbor-images.json"
        self.mirror_manifest = json.loads(catalog.read_text())
        expected = [image["source"] for image in self.mirror_manifest["images"]]
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml"),
        ], text=True))
        plan = next(step for step in workflow["jobs"]["static-policy"]["steps"] if step.get("id") == "plan")
        env = {**os.environ, "GITHUB_EVENT_NAME": "schedule", "GITHUB_SHA": "0" * 40,
               "GITHUB_STEP_SUMMARY": str(self.root / "plan"), "GITHUB_OUTPUT": str(self.root / "outputs")}
        subprocess.run(["bash", "-c", plan["run"]], cwd=ROOT, env=env, check=True)
        selected = dict(line.split("=", 1) for line in (self.root / "outputs").read_text().splitlines())
        self.assertEqual(selected["scope"], "full")
        self.assertEqual(json.loads(selected["indexes"]), list(range(len(expected))))
        self.env["HARBOR_MIRROR_INDEXES"] = selected["indexes"]
        batches = json.loads(selected["batches"])
        # Inspect the publisher's selected sources at the first service boundary.
        # Exiting here avoids a real transfer and must never earn a receipt.
        (self.root / "scripts/ci/install-kubeconfig.sh").write_text(
            'set -eu\ncp "$RUNNER_TEMP"/harbor-publish.*/expected-sources "$RUNNER_TEMP/part"\nexit 86\n'
        )
        covered = set()
        for batch in batches:
            self.env["HARBOR_MIRROR_BATCH"] = str(batch)
            observed = self.run_helper("mirror")
            self.assertEqual(observed.returncode, 86)
            sources = (self.root / "runner/part").read_text().splitlines()
            self.assertEqual(sources, expected[batch::len(batches)])
            self.assertGreater(len(sources), 0)
            self.assertLessEqual(len(sources), 7)
            self.assertTrue(covered.isdisjoint(sources))
            covered.update(sources)
        self.assertEqual(covered, set(expected))
        self.assertEqual(len(covered), len(expected))
        self.assertFalse((self.root / "summary").exists())

    def test_batch_failure_and_empty_selection_withhold_receipt(self):
        self.tailnet_mocks(failure="pull-digest")
        for batch in ("1", "32", "143", "00", "0.0", "-1", "scope"):
            self.env["HARBOR_MIRROR_BATCH"] = batch
            with self.subTest(batch=batch):
                self.assertNotEqual(self.run_helper("mirror", tailnet=True).returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assertEqual(self.calls.read_text(), "")

    def test_failed_last_source_withholds_earlier_digests_in_same_batch(self):
        names = [f"fixture-{i}" for i in range(8)] + ["frontend"]
        self.tailnet_mocks(failure="pull-digest", registries=["docker.io"] * len(names), mirror_names=names)
        self.env["HARBOR_MIRROR_BATCH"] = "0"
        self.assertNotEqual(self.run_helper("mirror", tailnet=True).returncode, 0)
        self.assertIn("source=docker.io/library/frontend:", self.public_status)
        self.assertIn("phase=pull-verify", self.public_status)
        self.assertFalse((self.root / "summary").exists())

    def test_scoped_mirror_rejects_numeric_batch_before_credentials(self):
        self.env["HARBOR_MIRROR_BATCH"] = "0"
        self.rejected(mode="mirror-fleet")

    def test_removed_image_updater_canary_dispatch_fails_before_service_calls(self):
        self.rejected("mirror-image-updater-canary", tailnet=True,
                               preserve_mirror_context=True)
        self.assertFalse((self.root / "summary").exists())
        self.assertFalse((self.root / "published-images.json").exists())
        self.assertFalse(self.calls.exists())

    def test_dns_scope_declares_one_fixed_reviewed_image(self):
        source = "codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"
        selected = json.loads((ROOT / "scripts/config/harbor-dns-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [{"source": source}]})
        self.assertIn(selected["images"][0], catalog["images"])

    def test_dns_scope_rejects_missing_extra_or_changed_image_before_credentials(self):
        source = "codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"
        valid = {"source": source}
        self.mirror_manifest = {"images": [valid]}
        for scope in (None, {"images": []}, {"images": [valid, valid]},
                      {"images": [valid, {"source": "docker.io/library/busybox:1@sha256:" + "a" * 64}]},
                      {"images": [{"source": source.replace("0b556", "0b557")}]},
                      {"images": [{"source": source.replace("k8s_gateway", "other")}]},
                      {"images": [valid], "destination": "other"}):
            with self.subTest(scope=scope):
                self.dns_mirror_manifest = scope
                self.rejected(mode="mirror-dns")
        self.dns_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-dns")

    def test_dns_scope_rejects_unprotected_publication_context(self):
        source = "codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"
        self.dns_mirror_manifest = {"images": [{"source": source}]}
        self.mirror_manifest = self.dns_mirror_manifest
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-dns", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-dns:codeberg.org/k8s-gateway/k8s_gateway", preserve_mirror_context=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-dns")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_litellm_scope_pins_exact_amd64_child_and_consumer(self):
        source = "ghcr.io/berriai/litellm-database@sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8"
        selected = json.loads((ROOT / "scripts/config/harbor-litellm-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [{"source": source}]})
        self.assertIn(selected["images"][0], catalog["images"])
        digest = source.split("@", 1)[1]
        self.assertIn("harbor.stinkyboi.com/proxy-ghcr/" + source.split("@", 1)[0].removeprefix("ghcr.io/"),
                      (ROOT / "clusters/homelab/apps/litellm/values.yaml").read_text())
        self.assertIn(digest.removeprefix("sha256:") + "@" + digest,
                      (ROOT / "clusters/homelab/apps/litellm/values.yaml").read_text())
        self.assertNotIn("3305291fc9fa1b53196e21567a97f4c51e3a38bdc4e19704e38a551ee7712cd8",
                         json.dumps(catalog))

    def test_litellm_scope_rejects_tampering_before_credentials(self):
        source = "ghcr.io/berriai/litellm-database@sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8"
        valid = {"source": source}
        self.mirror_manifest = {"images": [valid]}
        for scope in (None, {"images": []}, {"images": [valid, valid]},
                      {"images": [{"source": source.replace("2791e", "2791f")}]},
                      {"images": [{"source": source.replace("litellm-database", "other")}]},
                      {"images": [valid], "destination": "other"}):
            with self.subTest(scope=scope):
                self.litellm_mirror_manifest = scope
                self.rejected(mode="mirror-litellm")
        self.litellm_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-litellm")

    def test_prometheus_scope_declares_one_fixed_reviewed_image(self):
        source = "quay.io/prometheus/prometheus:v3.11.3-distroless@sha256:cff72a3f49918f41c4b5c8a6174dd8433036bebf7878120da538b3720ba3fa0d"
        selected = json.loads((ROOT / "scripts/config/harbor-prometheus-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [{"source": source}]})
        self.assertIn(selected["images"][0], catalog["images"])

    def test_prometheus_scope_rejects_tampering_and_unprotected_context_before_credentials(self):
        source = "quay.io/prometheus/prometheus:v3.11.3-distroless@sha256:cff72a3f49918f41c4b5c8a6174dd8433036bebf7878120da538b3720ba3fa0d"
        valid = {"source": source}
        self.mirror_manifest = {"images": [valid]}
        for scope in (None, {"images": []}, {"images": [valid, valid]},
                      {"images": [{"source": source.replace("cff72", "cff73")}]},
                      {"images": [{"source": source.replace("prometheus/prometheus", "prometheus/other")}]},
                      {"images": [valid], "destination": "other"}):
            with self.subTest(scope=scope):
                self.prometheus_mirror_manifest = scope
                self.rejected(mode="mirror-prometheus", preserve_mirror_context=True)
        self.prometheus_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-prometheus", preserve_mirror_context=True)
        self.mirror_manifest = {"images": [valid]}
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-prometheus", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-prometheus:quay.io/prometheus/prometheus", preserve_mirror_context=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-prometheus")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_home_assistant_scope_requires_the_exact_catalog_reference(self):
        source = "ghcr.io/home-assistant/home-assistant:2026.11.2@sha256:493a07e8f6530fc640223f4a0a5248f20a61ca2f718bb1d31efbf08a2c5ea28f"
        valid = {"source": source}
        selected = json.loads((ROOT / "scripts/config/harbor-home-assistant-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [valid]})
        self.assertIn(valid, catalog["images"])
        self.mirror_manifest = {"images": [valid]}
        for scope in (None, {"images": []}, {"images": [valid, valid]},
                      {"images": [{"source": source.replace("493a0", "493a1")}]}):
            with self.subTest(scope=scope):
                self.home_assistant_mirror_manifest = scope
                self.rejected(mode="mirror-home-assistant")
        self.home_assistant_mirror_manifest = selected
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-home-assistant")
        self.mirror_manifest = {"images": [valid]}
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-home-assistant")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_homepage_scope_only_accepts_the_reviewed_catalog_image(self):
        source = (
            "ghcr.io/gethomepage/homepage:v2.8.0@"
            "sha256:019d8f063a7299e7c1c51ee4a70b692291809af3244894fbec2c2ac7d1f71b18"
        )
        entry = {"source": source}
        selected = json.loads((ROOT / "scripts/config/harbor-homepage-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [entry]})
        self.assertIn(entry, catalog["images"])

        tampered = {"source": source.replace("019d8f", "119d8f")}
        self.mirror_manifest = {"images": [entry, tampered]}
        for scope in (None, {"images": [tampered]}, {"images": [entry, tampered]}):
            with self.subTest(scope=scope):
                self.homepage_mirror_manifest = scope
                self.rejected(mode="mirror-homepage")

        self.homepage_mirror_manifest = selected
        self.mirror_manifest = {"images": [tampered]}
        self.rejected(mode="mirror-homepage")
        self.mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-homepage")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_affine_scope_only_accepts_the_reviewed_catalog_image(self):
        source = (
            "ghcr.io/toeverything/affine@"
            "sha256:b649f5ce2384ffdf13c23bccf81d759e15973d59d0b0058af65d895a84373099"
        )
        entry = {"source": source}
        selected = json.loads((ROOT / "scripts/config/harbor-affine-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [entry]})
        self.assertIn(entry, catalog["images"])

        tampered = {"source": source.replace("b649f5", "a649f5")}
        self.mirror_manifest = {"images": [entry, tampered]}
        for scope in (None, {"images": [tampered]}, {"images": [entry, tampered]}):
            with self.subTest(scope=scope):
                self.affine_mirror_manifest = scope
                self.rejected(mode="mirror-affine")

        self.affine_mirror_manifest = selected
        self.mirror_manifest = {"images": [tampered]}
        self.rejected(mode="mirror-affine")
        self.mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-affine")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_maintainerr_scope_requires_exact_catalog_and_protected_context(self):
        selected = json.loads((ROOT / "scripts/config/harbor-maintainerr-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(len(selected["images"]), 2)
        for entry in selected["images"]:
            self.assertIn(entry, catalog["images"])
        self.mirror_manifest = selected
        tampered = json.loads(json.dumps(selected))
        tampered["images"][0]["source"] = tampered["images"][0]["source"].split("@")[0] + "@sha256:" + "b" * 64
        for scope in (None, {"images": []}, {"images": selected["images"][:-1]}, tampered,
                      {"images": [*selected["images"], {"source": "docker.io/example/other:1@sha256:" + "c" * 64}]}):
            with self.subTest(scope=scope):
                self.maintainerr_mirror_manifest = scope
                self.rejected(mode="mirror-maintainerr", preserve_mirror_context=True)
        self.maintainerr_mirror_manifest = selected
        self.mirror_manifest = {"images": selected["images"][:-1]}
        self.rejected(mode="mirror-maintainerr", preserve_mirror_context=True)
        self.mirror_manifest = selected
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-maintainerr", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-maintainerr:docker.io/other", preserve_mirror_context=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-maintainerr")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_maintainerr_scope_verifies_harbor_artifacts_and_digest_failures(self):
        reviewed = json.loads((ROOT / "scripts/config/harbor-maintainerr-images.json").read_text())
        for failure in (None, "digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True,
                                     registries=("docker.io", "ghcr.io"),
                                     mirror_names=("busybox", "maintainerr-controller"))
                self.maintainerr_mirror_manifest = self.mirror_manifest
                source = (ROOT / "scripts/ci/harbor-publish.sh").read_text()
                for old, replacement in zip(reviewed["images"], self.mirror_manifest["images"]):
                    source = source.replace(old["source"], replacement["source"])
                (self.root / "scripts/ci/harbor-publish.sh").write_text(source)
                result = self.run_helper(mode="mirror-maintainerr")
                self.assertEqual(result.returncode == 0, failure is None, result.stderr)
                copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
                if failure is None:
                    self.assertEqual(len(copies), 2)
                    self.assertTrue(all(harbor_source(args[-2])
                                        and args[-1].startswith("dir:") for args in copies))
                    self.assert_mirror_copy_credentials(copies)
                    self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_cleanuparr_scope_only_accepts_the_reviewed_catalog_image(self):
        source = (
            "ghcr.io/cleanuparr/cleanuparr:2.11.3@"
            "sha256:cdfeff21366be8a1018b90af9e98467f555ace2b738a5a50961546bdf673c1f5"
        )
        entry = {"source": source}
        selected = json.loads((ROOT / "scripts/config/harbor-cleanuparr-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [entry]})
        self.assertIn(entry, catalog["images"])

        tampered = {"source": source.replace("cdfeff", "ddfeff")}
        self.mirror_manifest = {"images": [entry, tampered]}
        for scope in (None, {"images": [tampered]}, {"images": [entry, tampered]}):
            with self.subTest(scope=scope):
                self.cleanuparr_mirror_manifest = scope
                self.rejected(mode="mirror-cleanuparr")

        self.cleanuparr_mirror_manifest = selected
        self.mirror_manifest = {"images": [tampered]}
        self.rejected(mode="mirror-cleanuparr")
        self.mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-cleanuparr")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_cleanuparr_scope_rejects_unprotected_publication_context(self):
        selected = json.loads((ROOT / "scripts/config/harbor-cleanuparr-images.json").read_text())
        self.mirror_manifest = selected
        self.cleanuparr_mirror_manifest = selected
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-cleanuparr", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-cleanuparr:ghcr.io/cleanuparr/cleanuparr", preserve_mirror_context=True)

    def test_cleanuparr_scope_verifies_harbor_artifact_and_digest_failures(self):
        reviewed = json.loads((ROOT / "scripts/config/harbor-cleanuparr-images.json").read_text())
        for failure in (None, "digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True, registries=("docker.io", "ghcr.io"))
                selected = self.mirror_manifest["images"][1]
                self.cleanuparr_mirror_manifest = {"images": [selected]}
                helper = self.root / "scripts/ci/harbor-publish.sh"
                helper.write_text((ROOT / "scripts/ci/harbor-publish.sh").read_text().replace(
                    reviewed["images"][0]["source"], selected["source"]))
                result = self.run_helper(mode="mirror-cleanuparr")
                self.assertEqual(result.returncode == 0, failure is None, result.stderr)
                copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
                if failure is None:
                    self.assertEqual(len(copies), 1)
                    self.assertTrue(harbor_source(copies[0][-2])
                                    and copies[0][-1].startswith("dir:"))
                    self.assert_mirror_copy_credentials(copies)
                    self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_argocd_scope_only_accepts_the_reviewed_catalog_image(self):
        source = (
            "quay.io/argoproj/argocd:v3.4.14@"
            "sha256:487168f017d1d969e0378e665156633e517be6a86bfb139a935fa3d43f627560"
        )
        entry = {"source": source}
        selected = json.loads((ROOT / "scripts/config/harbor-argocd-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [entry]})
        self.assertIn(entry, catalog["images"])

        tampered = {"source": source.replace("487168", "587168")}
        self.mirror_manifest = {"images": [entry, tampered]}
        for scope in (None, {"images": [tampered]}, {"images": [entry, tampered]}):
            with self.subTest(scope=scope):
                self.argocd_mirror_manifest = scope
                self.rejected(mode="mirror-argocd")

        self.argocd_mirror_manifest = selected
        self.mirror_manifest = {"images": [tampered]}
        self.rejected(mode="mirror-argocd")
        self.mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-argocd")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_home_assistant_scope_uses_authenticated_harbor_pull(self):
        self.tailnet_mocks(oci_index=True, registries=("ghcr.io",), home_assistant=True)
        self.home_assistant_mirror_manifest = self.mirror_manifest
        fixture_source = self.mirror_manifest["images"][0]["source"]
        reviewed_source = json.loads((ROOT / "scripts/config/harbor-home-assistant-images.json").read_text())
        helper = self.root / "scripts/ci/harbor-publish.sh"
        helper.write_text(helper.read_text().replace(reviewed_source["images"][0]["source"], fixture_source))

        result = self.run_helper("mirror-home-assistant", tailnet=True)
        self.assertEqual(result.returncode, 0, result.stderr + self.public_status)
        calls = self.calls_for("regctl")
        self.assertFalse(any(args[:2] == ["registry", "set"] for args in calls))
        self.assertFalse(any(args[:2] == ["image", "copy"] and not args[-1].startswith("ocidir://")
                             for args in calls))
        pulls = [args for args in calls if args[:2] == ["image", "copy"]]
        self.assertEqual(len(pulls), 1)
        self.assertTrue(pulls[0][-2].startswith("harbor.stinkyboi.com/mirror/")
                        and pulls[0][-1].startswith("ocidir://"))
        _, digest = fixture_source.split("@")
        repository = fixture_source.split("@")[0].rsplit(":", 1)[0]
        destination = f"harbor.stinkyboi.com/mirror/{repository}"
        self.assertEqual((self.root / "summary").read_text().strip(),
                         f"{destination}:{digest.removeprefix('sha256:')}@{digest}")
        self.assert_harbor_only_read_access()

    def test_full_catalog_verifies_home_assistant_and_other_images_without_writes(self):
        self.tailnet_mocks(oci_index=True, registries=("ghcr.io", "docker.io"), home_assistant=True)
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 0, result.stderr + self.public_status)
        calls = self.calls_for("regctl")
        self.assertFalse(any(args[:2] == ["registry", "set"] for args in calls))
        self.assertFalse(any(args[:2] == ["image", "copy"] and not args[-1].startswith("ocidir://")
                             for args in calls))
        self.assert_harbor_only_read_access()
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)

    def test_home_assistant_missing_artifact_fails_without_staging_write(self):
        self.tailnet_mocks(failure="mirror-missing", oci_index=True,
                          registries=("ghcr.io",), home_assistant=True, resume=False)
        mock = self.root / "bin/skopeo"
        mock.write_text(mock.read_text().replace(
            'if not FIXTURE["resume"] and reference not in published:',
            'if FIXTURE["failure"] == "mirror-missing" or (not FIXTURE["resume"] and reference not in published):'))
        result = self.run_helper("mirror", tailnet=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "summary").exists())
        self.assertFalse(any(args[0] == "copy" for args in self.calls_for("skopeo")))
        self.assertFalse(any(args[:2] == ["image", "copy"] and not args[-1].startswith("ocidir://")
                             for args in self.calls_for("regctl")))
        self.assertIn("phase=digest-lookup", self.public_status)
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_uptime_kuma_scope_declares_one_fixed_reviewed_image(self):
        source = "docker.io/louislam/uptime-kuma:2.5.11@sha256:7554dba313c84e44fee921ef3b5626ba1c711e412e82815e8c957517026112a9"
        selected = json.loads((ROOT / "scripts/config/harbor-uptime-kuma-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [{"source": source}]})
        self.assertIn(selected["images"][0], catalog["images"])

    def test_uptime_kuma_scope_rejects_tampering_and_invalid_dispatch_before_credentials(self):
        source = "docker.io/louislam/uptime-kuma:2.5.11@sha256:7554dba313c84e44fee921ef3b5626ba1c711e412e82815e8c957517026112a9"
        valid = {"source": source}
        self.mirror_manifest = {"images": [valid]}
        for scope in (None, {"images": []}, {"images": [valid, valid]},
                      {"images": [{"source": source.replace("7554d", "7554e")}]},
                      {"images": [{"source": source.replace("louislam/uptime-kuma", "louislam/other")}]},
                      {"images": [valid], "destination": "other"}):
            with self.subTest(scope=scope):
                self.uptime_kuma_mirror_manifest = scope
                self.rejected(mode="mirror-uptime-kuma", preserve_mirror_context=True)
        self.uptime_kuma_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-uptime-kuma", preserve_mirror_context=True)
        self.mirror_manifest = {"images": [valid]}
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-uptime-kuma", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-uptime-kuma:quay.io/prometheus/prometheus", preserve_mirror_context=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-uptime-kuma")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_adguard_scope_declares_fixed_reviewed_images(self):
        source = 'docker.io/adguard/adguardhome:v0.107.80@sha256:e2e1b48c832f7705be915873f95de0d5114de573736441d7f2923a8a6293027c'
        init = {'source': 'docker.io/library/python:3.14.7-alpine3.23@sha256:218761489de417a6eb0808e264cbdd7043ec6659fe5a61898815e9848536541d'}
        selected = json.loads((ROOT / "scripts/config/harbor-adguard-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(selected, {"images": [{"source": source}, init]})
        for entry in selected["images"]:
            self.assertIn(entry, catalog["images"])

    def test_adguard_scope_rejects_tampering_and_invalid_dispatch_before_credentials(self):
        source = 'docker.io/adguard/adguardhome:v0.107.80@sha256:e2e1b48c832f7705be915873f95de0d5114de573736441d7f2923a8a6293027c'
        init = {'source': 'docker.io/library/python:3.14.7-alpine3.23@sha256:218761489de417a6eb0808e264cbdd7043ec6659fe5a61898815e9848536541d'}
        valid = {"source": source}
        self.mirror_manifest = {"images": [valid, init]}
        for scope in (None, {"images": []}, {"images": [valid]}, {"images": [init]}, {"images": [valid, valid]},
                      {"images": [{"source": source.replace("e2e1b", "e2e1c")}, init]},
                      {"images": [valid, {"source": init["source"].replace("218761", "218762")}]},
                      {"images": [{"source": source.replace("adguard/adguardhome", "adguard/other")}]},
                      {"images": [valid], "destination": "other"}):
            with self.subTest(scope=scope):
                self.adguard_mirror_manifest = scope
                self.rejected(mode="mirror-adguard", preserve_mirror_context=True)
        self.adguard_mirror_manifest = {"images": [valid, init]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-adguard", preserve_mirror_context=True)
        self.mirror_manifest = {"images": [valid, init]}
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-adguard", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-adguard:quay.io/prometheus/prometheus", preserve_mirror_context=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-adguard")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_cilium_scope_requires_the_complete_reviewed_bundle(self):
        selected = json.loads((ROOT / "scripts/config/harbor-cilium-images.json").read_text())
        self.assertEqual(len(selected["images"]), 3)
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        for entry in selected["images"]:
            self.assertIn(entry, catalog["images"])
        self.mirror_manifest = selected
        self.cilium_mirror_manifest = {"images": selected["images"][:-1]}
        self.rejected(mode="mirror-cilium")
        self.cilium_mirror_manifest = selected
        self.mirror_manifest = {"images": selected["images"][:-1]}
        self.rejected(mode="mirror-cilium")
        self.mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-cilium")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_kagent_scope_requires_the_complete_catalog_bundle(self):
        selected = json.loads((ROOT / "scripts/config/harbor-kagent-images.json").read_text())
        self.assertEqual(len(selected["images"]), 6)
        self.mirror_manifest = selected
        self.kagent_mirror_manifest = {"images": selected["images"][:-1]}
        self.rejected(mode="mirror-kagent")
        self.kagent_mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-kagent")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_codeberg_catalog_source_is_verified_from_harbor_only(self):
        self.transport_mocks(mirror=True, registries=("docker.io", "codeberg.org"))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        sources = [image["source"] for image in self.mirror_manifest["images"]]
        self.assertTrue(any(image.partition("/")[0] == "codeberg.org" for image in sources))
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 2)
        self.assertTrue(all(harbor_source(args[-2])
                            and args[-1].startswith("dir:") for args in copies))
        self.assert_mirror_copy_credentials(copies)
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_requires_protected_main_context_before_credentials(self):
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror", preserve_mirror_context=True)
                self.env[key] = previous

    def test_fleet_scope_rejects_missing_or_unreviewed_catalog_before_credentials(self):
        valid = self.mirror_manifest["images"][0]
        for catalog in (
            None,
            {"images": []},
            {"images": [valid, valid]},
            {"images": [{"source": valid["source"].replace("a" * 64, "b" * 64)}]},
            {"images": [{"source": valid["source"].replace("busybox", "unreviewed")}]},
            {"images": [valid], "destination": "other"},
        ):
            with self.subTest(catalog=catalog):
                self.fleet_mirror_manifest = catalog
                self.rejected(mode="mirror-fleet")
        self.fleet_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-fleet")

    def test_fleet_scope_rejects_unprotected_context_and_arbitrary_modes(self):
        self.fleet_mirror_manifest = self.mirror_manifest
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-fleet", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-fleet:docker.io/library/busybox", preserve_mirror_context=True)

    def test_fleet_scope_excludes_unrelated_images_and_verifies_complete_pulls(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.fleet_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-fleet")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = "harbor.stinkyboi.com/mirror/" + source.split(":")[0]
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"docker://{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("dir:"))
        self.assert_mirror_copy_credentials(copies)
        unrelated = self.mirror_manifest["images"][0]["source"].split("/")[-1].split(":")[0]
        self.assertNotIn(unrelated, self.calls.read_text())
        self.assertEqual((self.root / "summary").read_text().splitlines(),
                         [f"{destination}:{digest[7:]}@{digest}"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_fleet_scope_retains_digest_and_anonymous_pull_failure_gates(self):
        for failure in ("digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True)
                self.fleet_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
                result = self.run_helper(mode="mirror-fleet")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_bazarr_scope_rejects_missing_or_unreviewed_catalog_before_credentials(self):
        valid = self.mirror_manifest["images"][0]
        for catalog in (
            None,
            {"images": []},
            {"images": [valid, valid]},
            {"images": [{"source": valid["source"].replace("a" * 64, "b" * 64)}]},
            {"images": [{"source": valid["source"].replace("busybox", "unreviewed")}]},
            {"images": [valid], "destination": "other"},
        ):
            with self.subTest(catalog=catalog):
                self.bazarr_mirror_manifest = catalog
                self.rejected(mode="mirror-bazarr")
        self.bazarr_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-bazarr")

    def test_bazarr_scope_rejects_unprotected_context_and_arbitrary_modes(self):
        self.bazarr_mirror_manifest = self.mirror_manifest
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-bazarr", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-bazarr:docker.io/library/busybox", preserve_mirror_context=True)

    def test_bazarr_scope_excludes_unrelated_images_and_verifies_complete_pulls(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.bazarr_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-bazarr")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = "harbor.stinkyboi.com/mirror/" + source.split(":")[0]
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"docker://{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("dir:"))
        self.assert_mirror_copy_credentials(copies)
        unrelated = self.mirror_manifest["images"][0]["source"].split("/")[-1].split(":")[0]
        self.assertNotIn(unrelated, self.calls.read_text())
        self.assertEqual((self.root / "summary").read_text().splitlines(),
                         [f"{destination}:{digest[7:]}@{digest}"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_bazarr_scope_retains_digest_and_anonymous_pull_failure_gates(self):
        for failure in ("digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True)
                self.bazarr_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
                result = self.run_helper(mode="mirror-bazarr")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_mastodon_scope_rejects_missing_or_unreviewed_catalog_before_credentials(self):
        valid = self.mirror_manifest["images"][0]
        for catalog in (
            None,
            {"images": []},
            {"images": [valid, valid]},
            {"images": [{"source": valid["source"].replace("a" * 64, "b" * 64)}]},
            {"images": [{"source": valid["source"].replace("busybox", "unreviewed")}]},
            {"images": [valid], "destination": "other"},
        ):
            with self.subTest(catalog=catalog):
                self.mastodon_mirror_manifest = catalog
                self.rejected(mode="mirror-mastodon")
        self.mastodon_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-mastodon")

    def test_mastodon_scope_rejects_unprotected_context_and_arbitrary_modes(self):
        self.mastodon_mirror_manifest = self.mirror_manifest
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-mastodon", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-mastodon:docker.io/library/busybox", preserve_mirror_context=True)

    def test_mastodon_scope_excludes_unrelated_images_and_verifies_complete_pulls(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.mastodon_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-mastodon")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = "harbor.stinkyboi.com/mirror/" + source.split(":")[0]
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"docker://{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("dir:"))
        self.assert_mirror_copy_credentials(copies)
        unrelated = self.mirror_manifest["images"][0]["source"].split("/")[-1].split(":")[0]
        self.assertNotIn(unrelated, self.calls.read_text())
        self.assertEqual((self.root / "summary").read_text().splitlines(),
                         [f"{destination}:{digest[7:]}@{digest}"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mastodon_scope_retains_digest_and_anonymous_pull_failure_gates(self):
        for failure in ("digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True)
                self.mastodon_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
                result = self.run_helper(mode="mirror-mastodon")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_harbor_runtime_scope_has_nine_reviewed_components(self):
        selected = json.loads((ROOT / "scripts/config/harbor-runtime-images.json").read_text())["images"]
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]
        self.assertEqual(len(selected), 9)
        self.assertTrue(all(item in catalog and item["source"].startswith("docker.io/goharbor/")
                            and ":v2.15.4@" in item["source"] for item in selected))

    def test_harbor_runtime_scope_rejects_unreviewed_and_verifies_selected_pull(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.harbor_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-harbor")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertTrue(harbor_source(copies[0][-2])
                        and copies[0][-1].startswith("dir:"))
        self.assert_harbor_only_read_access()
        self.assert_cleaned()
        self.calls.unlink()
        self.harbor_mirror_manifest = {"images": [{"source": selected["source"].split("@", 1)[0]
                                                   + "@sha256:" + "0" * 64}]}
        self.rejected(mode="mirror-harbor")

    def test_n8n_scope_rejects_unreviewed_digests_and_other_repositories(self):
        selected = json.loads((ROOT / "scripts/config/harbor-n8n-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        other = self.mirror_manifest["images"][0]
        self.assertEqual(len(selected["images"]), 1)
        self.assertIn(selected["images"][0], catalog["images"])
        self.n8n_mirror_manifest = selected
        self.rejected(mode="mirror-n8n")
        self.mirror_manifest = {"images": [*selected["images"], other]}
        self.n8n_mirror_manifest = {"images": [other]}
        self.rejected(mode="mirror-n8n")
        self.n8n_mirror_manifest = selected
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected(mode="mirror-n8n")
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_renovate_scope_has_eight_reviewed_sources(self):
        selected = json.loads((ROOT / "scripts/config/harbor-renovate-images.json").read_text())["images"]
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]
        self.assertEqual(len(selected), 8)
        self.assertTrue(all(item in catalog for item in selected))
        self.assertEqual(len({item["source"].split("@", 1)[0] for item in selected}), len(selected))
        for item in selected:
            alias = item["source"].split("@", 1)[0]
            self.assertEqual(next(entry["source"] for entry in reversed(catalog)
                                  if entry["source"].split("@", 1)[0] == alias), item["source"])
        self.assertEqual(sum(item["source"].startswith("ghcr.io/renovatebot/renovate:")
                             for item in selected), 1)

    def test_renovate_scope_rejects_unreviewed_and_verifies_selected_pull(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.renovate_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-renovate")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertTrue(harbor_source(copies[0][-2])
                        and copies[0][-1].startswith("dir:"))
        self.assert_harbor_only_read_access()
        self.assert_cleaned()
        self.calls.unlink()
        self.renovate_mirror_manifest = {"images": [{"source": selected["source"].split("@", 1)[0]
                                                    + "@sha256:" + "0" * 64}]}
        self.rejected(mode="mirror-renovate")

    def test_renovate_oci_index_uses_authenticated_harbor_pull(self):
        self.transport_mocks(mirror=True, oci_index=True)
        selected = self.mirror_manifest["images"][1]
        self.renovate_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-renovate")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = f"harbor.stinkyboi.com/mirror/{source.split(':')[0]}"
        copies = [args[2:] for args in self.calls_for("regctl") if args[:2] == ["image", "copy"]]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("ocidir://"))
        self.assertEqual((self.root / "summary").read_text().splitlines(),
                         [f"{destination}:{digest[7:]}@{digest}"])
        self.assertFalse([args for args in self.calls_for("skopeo") if args[0] == "copy"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_oci_index_verification_uses_regctl_harbor_pull_only(self):
        self.transport_mocks(mirror=True, oci_index=True)
        selected = self.mirror_manifest["images"][1]
        self.renovate_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-renovate")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = f"harbor.stinkyboi.com/mirror/{source.split(':')[0]}"
        copies = [args[2:] for args in self.calls_for("regctl") if args[:2] == ["image", "copy"]]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("ocidir://"))
        self.assertFalse([args for args in self.calls_for("skopeo") if args[0] == "copy"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_missing_oci_index_fails_without_registry_writes(self):
        self.transport_mocks(failure="mirror-missing", mirror=True, oci_index=True, resume=False)
        selected = self.mirror_manifest["images"][1]
        self.renovate_mirror_manifest = {"images": [selected]}
        mock = self.root / "bin/skopeo"
        mock.write_text(mock.read_text().replace(
            'if not FIXTURE["resume"] and reference not in published:',
            'if FIXTURE["failure"] == "mirror-missing" or (not FIXTURE["resume"] and reference not in published):'))
        result = self.run_helper(mode="mirror-renovate")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "summary").exists())
        self.assertFalse([args for args in self.calls_for("skopeo") if args[0] == "copy"])
        self.assertFalse([args for args in self.calls_for("regctl") if args[:2] == ["image", "copy"]])
        self.assertIn("phase=digest-lookup", self.public_status)
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_oci_index_alias_mismatch_fails_without_replacement(self):
        self.transport_mocks(failure="mirror-tag", mirror=True, resume=True, oci_index=True)
        selected = self.mirror_manifest["images"][1]
        self.renovate_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-renovate")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "summary").exists())
        self.assertFalse([args for args in self.calls_for("skopeo")
                          if args[0] == "copy" and args[-1].startswith("docker://")])
        self.assertFalse([args for args in self.calls_for("regctl")
                          if args[:2] == ["image", "copy"] and not args[-1].startswith("ocidir://")])
        self.assertIn("phase=alias-lookup", self.public_status)
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_renovate_oci_index_rejects_incomplete_or_wrong_pull(self):
        for failure in ("mirror-regctl-pull", "mirror-regctl-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True, oci_index=True)
                self.renovate_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
                result = self.run_helper(mode="mirror-renovate")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(call[:2] == ["image", "copy"] for call in self.calls_for("regctl")))
                self.assert_harbor_only_read_access()
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_renovate_existing_oci_index_uses_complete_regctl_pull(self):
        self.transport_mocks(mirror=True, resume=True, oci_index=True)
        self.renovate_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
        result = self.run_helper(mode="mirror-renovate")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args[2:] for args in self.calls_for("regctl") if args[:2] == ["image", "copy"]]
        self.assertEqual(len(copies), 1)
        self.assertTrue(copies[0][-1].startswith("ocidir://"))
        self.assertFalse([args for args in self.calls_for("skopeo") if args[0] == "copy"])
        self.assert_cleaned()

    def test_traefik_scope_declares_ingress_and_native_node_pull_prerequisites(self):
        selected = json.loads((ROOT / "scripts/config/harbor-traefik-images.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        self.assertEqual(set(selected), {"images"})
        self.assertEqual(len(selected["images"]), 2)
        self.assertTrue(selected["images"][0]["source"].startswith("docker.io/library/traefik:"))
        self.assertTrue(selected["images"][1]["source"].startswith("registry.k8s.io/pause:3.10@"))
        for image in selected["images"]:
            self.assertEqual(set(image), {"source"})
            self.assertIn(image, catalog["images"])

    def test_traefik_scope_rejects_missing_or_unreviewed_catalog_before_credentials(self):
        valid = self.mirror_manifest["images"][0]
        for catalog in (
            None,
            {"images": []},
            {"images": [valid, valid]},
            {"images": [{"source": valid["source"].replace("a" * 64, "b" * 64)}]},
            {"images": [{"source": valid["source"].replace("busybox", "unreviewed")}]},
            {"images": [valid], "destination": "other"},
        ):
            with self.subTest(catalog=catalog):
                self.traefik_mirror_manifest = catalog
                self.rejected(mode="mirror-traefik")
        self.traefik_mirror_manifest = {"images": [valid]}
        self.mirror_manifest = {"images": []}
        self.rejected(mode="mirror-traefik")

    def test_traefik_scope_rejects_unprotected_context_and_arbitrary_modes(self):
        self.traefik_mirror_manifest = self.mirror_manifest
        for key, value in (("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF", "refs/heads/test"),
                           ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main")):
            with self.subTest(key=key):
                previous = self.env[key]
                self.env[key] = value
                self.rejected(mode="mirror-traefik", preserve_mirror_context=True)
                self.env[key] = previous
        self.rejected(mode="mirror-traefik:docker.io/library/busybox", preserve_mirror_context=True)

    def test_traefik_scope_excludes_unrelated_images_and_verifies_complete_pulls(self):
        self.transport_mocks(mirror=True)
        selected = self.mirror_manifest["images"][1]
        self.traefik_mirror_manifest = {"images": [selected]}
        result = self.run_helper(mode="mirror-traefik")
        self.assertEqual(result.returncode, 0, result.stderr)
        source, digest = selected["source"].split("@")
        destination = "harbor.stinkyboi.com/mirror/" + source.split(":")[0]
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0][-2], f"docker://{destination}@{digest}")
        self.assertTrue(copies[0][-1].startswith("dir:"))
        self.assert_mirror_copy_credentials(copies)
        unrelated = self.mirror_manifest["images"][0]["source"].split("/")[-1].split(":")[0]
        self.assertNotIn(unrelated, self.calls.read_text())
        self.assertEqual((self.root / "summary").read_text().splitlines(),
                         [f"{destination}:{digest[7:]}@{digest}"])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_traefik_scope_retains_digest_and_anonymous_pull_failure_gates(self):
        for failure in ("digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True)
                self.traefik_mirror_manifest = {"images": [self.mirror_manifest["images"][1]]}
                result = self.run_helper(mode="mirror-traefik")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_chainguard_scope_rejects_unreviewed_content_before_credentials(self):
        valid = {"source": "cgr.dev/chainguard/python:latest@sha256:" + "a" * 64}
        self.mirror_manifest = {"images": [valid]}
        for catalog in (None, {"images": []}, {"images": [valid, valid]},
                        {"images": [{"source": valid["source"].replace("a" * 64, "b" * 64)}]}):
            with self.subTest(catalog=catalog):
                self.chainguard_mirror_manifest = catalog
                self.rejected(mode="mirror-chainguard")
        self.chainguard_mirror_manifest = {"images": [valid]}
        shutil.copyfile(ROOT / "scripts/ci/install-kubeconfig.sh",
                        self.root / "scripts/ci/install-kubeconfig.sh")
        result = self.run_helper(mode="mirror-chainguard")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.calls.exists(), "Reviewed cgr.dev digest did not reach credential gate")

    def test_chainguard_scope_verifies_harbor_only_and_preserves_failure_gates(self):
        for failure in (None, "digest", "mirror-tag", "pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True, registries=("docker.io", "cgr.dev"))
                selected = self.mirror_manifest["images"][1]
                self.chainguard_mirror_manifest = {"images": [selected]}
                result = self.run_helper(mode="mirror-chainguard")
                self.assertEqual(result.returncode == 0, failure is None, result.stderr)
                copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
                if failure is None:
                    self.assertEqual(len(copies), 1)
                    self.assertTrue(harbor_source(copies[0][-2])
                                    and copies[0][-1].startswith("dir:"))
                    self.assert_mirror_copy_credentials(copies)
                    self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_mirror_reads_existing_artifacts_from_harbor_only(self):
        self.transport_mocks(mirror=True, resume=True)
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 2)
        self.assertTrue(all(harbor_source(args[-2])
                            and args[-1].startswith("dir:") for args in copies))
        pulls = copies
        for args in pulls:
            self.assertIn("--all", args)
            self.assertIn("--preserve-digests", args)
            self.assertNotIn("--src-no-creds", args)
            self.assertEqual(Path(args[args.index("--src-authfile") + 1]).name, "mirror-pull-auth.json")
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)
        parameters = [args[args.index("--name") + 1] for args in self.calls_for("aws")]
        self.assertEqual(parameters, ["/homelab/harbor/mirror-robot-pull-password"])

        destination_inspections = [args for args in self.calls_for("skopeo")
                                   if args[0] == "inspect" and harbor_source(args[-1])]
        self.assertTrue(destination_inspections)
        for args in destination_inspections:
            self.assertNotIn("--no-creds", args)
            self.assertEqual(Path(args[args.index("--authfile") + 1]).name, "mirror-pull-auth.json")
        self.assertEqual(self.calls_for("docker"), [])
        self.assertEqual(self.calls_for("cosign"), [])
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_verifies_talos_factory_digest_without_contacting_source(self):
        self.transport_mocks(mirror=True, resume=True, registries=("factory.talos.dev", "docker.io"))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        sources = [image["source"] for image in self.mirror_manifest["images"]]
        self.assertTrue(any(image.startswith("factory.talos.dev/") for image in sources))
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_digest_lookup_retries_transient_errors_only(self):
        for failure, attempts, success in (
            ("mirror-digest-503-once", 2, True),
            ("mirror-digest-503-always", 3, False),
            ("mirror-digest-auth", 1, False),
            ("mirror-digest-invalid", 1, False),
        ):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                (self.root / "summary").unlink(missing_ok=True)
                self.transport_mocks(failure=failure, mirror=True, resume=True, registries=("docker.io",))
                result = self.run_helper(mode="mirror")
                reads = [args for args in self.calls_for("skopeo") if args[0] == "inspect"
                         and harbor_source(args[-1])]
                self.assertEqual(reads.count(reads[0]), attempts + int(success))
                if success:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue((self.root / "summary").read_text().strip())
                else:
                    self.assertEqual(result.returncode, 22)
                    self.assertIn("phase=digest-lookup", self.public_status)
                    self.assertFalse(any(args[0] == "copy" for args in self.calls_for("skopeo")))
                    self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_mirror_missing_artifacts_fail_without_upstream_or_alias_writes(self):
        for message in ("unknown: artifact {artifact} not found",
                        "unknown: repository {repository} not found",
                        "unknown: artifact {artifact}0 not found",
                        "unknown: repository unrelated/{repository} not found",
                        "unknown: status code 404 (Not Found)",
                        "unauthorized: authentication required"):
            with self.subTest(message=message):
                self.calls.unlink(missing_ok=True)
                (self.root / "summary").unlink(missing_ok=True)
                self.transport_mocks(mirror=True, missing_error=message)
                result = self.run_helper(mode="mirror")
                copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(copies, [])
                self.assertIn("phase=digest-lookup\n", self.public_status)
                self.assertFalse((self.root / "summary").exists())
                self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_mirror_transport_logs_are_bounded_and_private(self):
        helper = self.root / "scripts/ci/harbor-encrypt-diagnostic.py"
        helper.write_text("from pathlib import Path\nimport sys\n"
                          "data = Path(sys.argv[1]).read_bytes()\n"
                          "assert b'private port-forward fixture' in data\n"
                          "assert b'private readiness fixture' in data\n"
                          "assert len(data) < 66000\n"
                          "Path(sys.argv[2]).write_bytes(b'ciphertext fixture')\n")
        self.transport_mocks(failure="forward", mirror=True)
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("private port-forward fixture", result.stdout + result.stderr)
        self.assertNotIn("private readiness fixture", result.stdout + result.stderr)
        artifact = self.root / "runner/harbor-publication-error.gpg"
        self.assertEqual(artifact.read_bytes(), b"ciphertext fixture")
        artifact.unlink()
        self.assert_cleaned()

    def test_mirror_setup_failure_keeps_only_encrypted_diagnostic(self):
        marker = "synthetic setup failure 17"
        helper = self.root / "scripts/ci/harbor-encrypt-diagnostic.py"
        helper.write_text("from pathlib import Path\nimport sys\n"
                          f"assert {marker!r}.encode() in Path(sys.argv[1]).read_bytes()\n"
                          "Path(sys.argv[2]).write_bytes(b'ciphertext fixture')\n")
        self.transport_mocks(mirror=True)
        self.executable("aws", f"printf '%s\\n' '{marker}' >&2\nexit 17\n")
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 17)
        self.assertIn("phase=setup\n", self.public_status)
        self.assertNotIn(marker, self.public_status + result.stdout + result.stderr)
        artifact = self.root / "runner/harbor-publication-error.gpg"
        self.assertEqual(artifact.read_bytes(), b"ciphertext fixture")
        artifact.unlink()
        self.assert_cleaned()

    def test_mirror_error_capture_preserves_failure_and_cleans_plaintext(self):
        helper = self.root / "scripts/ci/harbor-encrypt-diagnostic.py"
        helper.write_text("from pathlib import Path\nimport sys\n"
                          "assert Path(sys.argv[1]).read_bytes()\n"
                          "Path(sys.argv[2]).write_bytes(b'ciphertext fixture')\n")
        self.transport_mocks(failure="mirror-lookup", mirror=True)
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        artifact = self.root / "runner/harbor-publication-error.gpg"
        self.assertEqual(artifact.read_bytes(), b"ciphertext fixture")
        artifact.unlink()
        self.assert_cleaned()
        artifact.write_bytes(b"stale ciphertext")
        helper.write_text("import sys\nsys.exit(1)\n")
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(artifact.exists())
        self.assert_cleaned()

    def test_mirror_verification_retries_one_retryable_read_failure(self):
        for failure, phase in (("mirror-alias-lookup-once", "alias"),
                               ("mirror-pull-once", "skopeo"),
                               ("mirror-pull-http2-once", "skopeo"),
                               ("mirror-pull-server-once", "skopeo"),
                               ("mirror-regctl-pull-once", "regctl"),
                               ("mirror-regctl-pull-server-once", "regctl")):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                (self.root / "summary").unlink(missing_ok=True)
                (self.root / "skopeo-pull-failed").unlink(missing_ok=True)
                (self.root / "regctl-pull-failed").unlink(missing_ok=True)
                self.transport_mocks(failure=failure, mirror=True)
                result = self.run_helper(mode="mirror")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)
                if phase == "alias":
                    reads = [args[-1] for args in self.calls_for("skopeo")
                             if args[0] == "inspect" and args[-1].endswith(":stable")]
                    self.assertEqual(len(reads), 3)  # One failed alias read, its retry, then the second image alias.
                elif phase == "skopeo":
                    reads = [args[-1] for args in self.calls_for("skopeo")
                             if args[0] == "copy" and harbor_source(args[-2])
                             and args[-1].startswith("dir:")]
                    self.assertEqual(len(reads), 3)
                    self.assertEqual(len(set(reads)), 3)
                    self.assertEqual(len([args for args in self.calls_for("kubectl")
                                          if "port-forward" in args]), 2)
                    self.assertEqual(len(self.calls_for("curl")), 2)
                else:
                    reads = [args[-1] for args in self.calls_for("regctl")
                             if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
                    self.assertEqual(len(reads), 3)
                    self.assertEqual(reads[0], reads[1])
                    self.assertEqual(len(set(reads)), 2)
                    self.assertEqual(len([args for args in self.calls_for("kubectl")
                                          if "port-forward" in args]), 2)
                    self.assertEqual(len(self.calls_for("curl")), 2)
                self.assert_cleaned()

    def test_mirror_index_pull_restarts_dead_forward_before_retry(self):
        self.transport_mocks(failure="mirror-regctl-forward-dies", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        pulls = [args for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 2)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 2)
        self.assertEqual(len(self.calls_for("curl")), 2)
        sudo_calls = self.calls_for("sudo")
        self.assertEqual(len([args for args in sudo_calls if "tee" in args]), 1)
        self.assertEqual(len([args for args in sudo_calls if "sed" in args]), 1)
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 1)
        self.assert_cleaned()

    def test_mirror_index_pull_retries_failed_forward_readiness(self):
        self.transport_mocks(failure="mirror-regctl-restart-readiness-once", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        pulls = [args for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 2)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 3)
        sudo_calls = self.calls_for("sudo")
        self.assertEqual(len([args for args in sudo_calls if "tee" in args]), 1)
        self.assertEqual(len([args for args in sudo_calls if "sed" in args]), 1)
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 1)
        self.assert_cleaned()

    def test_mirror_index_pull_stops_after_bounded_forward_readiness_failures(self):
        self.transport_mocks(failure="mirror-regctl-restart-readiness-always", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        pulls = [args for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 1)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 4)
        self.assertFalse((self.root / "summary").exists())
        self.assertIn("phase=authenticated-pull\n", self.public_status)
        self.assertIn("category=transport-failed\n", self.public_status)
        self.assert_cleaned()

    def test_mirror_index_pull_recovers_after_four_transport_failures(self):
        self.transport_mocks(failure="mirror-regctl-pull-four", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        pulls = [args[-1] for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 5)
        self.assertEqual(len(set(pulls)), 1)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 5)
        self.assertEqual(len(self.calls_for("curl")), 5)
        self.assertEqual([args[0] for args in self.calls_for("sleep")], ["2", "4", "8", "16"])
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 1)
        self.assert_cleaned()

    def test_mirror_index_pull_stops_after_five_transport_failures(self):
        self.transport_mocks(failure="mirror-regctl-pull-always", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 22)
        pulls = [args[-1] for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 5)
        self.assertEqual(len(set(pulls)), 1)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 5)
        self.assertEqual(len(self.calls_for("curl")), 5)
        self.assertEqual([args[0] for args in self.calls_for("sleep")], ["2", "4", "8", "16"])
        self.assertFalse((self.root / "summary").exists())
        self.assertIn("phase=authenticated-pull\n", self.public_status)
        self.assertIn("category=transport-retries-exhausted\n", self.public_status)
        self.assert_cleaned()

    def test_mirror_index_pull_stops_after_five_server_failures(self):
        self.transport_mocks(failure="mirror-regctl-pull-server-always", mirror=True,
                             registries=("docker.io",))
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 22)
        pulls = [args for args in self.calls_for("regctl")
                 if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
        self.assertEqual(len(pulls), 5)
        self.assertEqual(len([args for args in self.calls_for("kubectl")
                              if "port-forward" in args]), 5)
        self.assertFalse((self.root / "summary").exists())
        self.assertIn("phase=authenticated-pull\n", self.public_status)
        self.assertIn("category=server-error\n", self.public_status)
        self.assert_cleaned()

    def test_mirror_verification_does_not_retry_hard_failures(self):
        for failure, phase, count in (
            ("mirror-alias-lookup-auth", "alias-lookup", 1),
            ("mirror-pull-auth", "authenticated-pull", 1),
            ("mirror-pull-forbidden", "authenticated-pull", 1),
            ("mirror-pull-missing", "authenticated-pull", 1),
            ("mirror-pull-http-missing", "authenticated-pull", 1),
            ("mirror-pull-digest", "authenticated-pull", 1),
            ("mirror-pull-preserve", "authenticated-pull", 1),
            ("mirror-regctl-pull-auth", "authenticated-pull", 1),
            ("mirror-pull-always", "authenticated-pull", 3),
            ("mirror-pull-server-always", "authenticated-pull", 3),
        ):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                (self.root / "summary").unlink(missing_ok=True)
                self.transport_mocks(failure=failure, mirror=True,
                                     forward_start_delay=1 if failure == "mirror-pull-server-always" else 0)
                result = self.run_helper(mode="mirror")
                self.assertEqual(result.returncode, 22)
                self.assertFalse((self.root / "summary").exists())
                self.assertIn(f"phase={phase}\n", self.public_status)
                if failure.startswith("mirror-alias"):
                    reads = [args for args in self.calls_for("skopeo")
                             if args[0] == "inspect" and args[-1].endswith(":stable")]
                elif failure.startswith("mirror-regctl"):
                    reads = [args for args in self.calls_for("regctl")
                             if args[:2] == ["image", "copy"] and args[-1].startswith("ocidir://")]
                else:
                    reads = [args for args in self.calls_for("skopeo")
                             if args[0] == "copy" and harbor_source(args[-2])
                             and args[-1].startswith("dir:")]
                self.assertEqual(len(reads), count)
                if failure in ("mirror-pull-always", "mirror-pull-server-always"):
                    self.assertEqual(len([args for args in self.calls_for("kubectl")
                                          if "port-forward" in args]), 3)
                    self.assertEqual(len(self.calls_for("curl")), 3)
                if failure == "mirror-pull-server-always":
                    self.assertIn("category=server-error\n", self.public_status)
                self.assert_cleaned()

    def test_mirror_failures_withhold_acceptance_and_clean_credentials(self):
        for failure, phase, category in (
            ("mirror-lookup", "digest-lookup", "transport-failed"),
            ("mirror-alias-lookup", "alias-lookup", "transport-failed"),
            ("digest", "digest-verify", "digest-mismatch"),
            ("mirror-tag", "alias-lookup", "digest-mismatch"),
            ("pull", "authenticated-pull", "command-failed"),
            ("pull-digest", "pull-verify", "digest-mismatch"),
        ):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure, mirror=True)
                result = self.run_helper(mode="mirror")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                status = dict(line.split("=", 1) for line in self.public_status.splitlines())
                self.assertIn(status["source"], [image["source"] for image in self.mirror_manifest["images"]])
                self.assertEqual(status["phase"], phase)
                self.assertEqual(status["category"], category)
                self.assertEqual(status["exit_status"], str(result.returncode))
                self.assertEqual(set(status), {"source", "phase", "category", "exit_status"})
                self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_mirror_harbor_read_failure_categories_are_private_and_fail_closed(self):
        for message, category in (
            ("403 Forbidden", "http-forbidden"),
            ("received unexpected HTTP status: 403", "http-forbidden"),
            ("received unexpected HTTP status: 413", "request-too-large"),
            ("received unexpected HTTP status: 500", "server-error"),
            ("502 Bad Gateway", "server-error"),
            ("project quota exceeded", "quota-exceeded"),
            ("status code: 429", "rate-limited"),
            ("unrecognized private failure", "command-failed"),
        ):
            with self.subTest(message=message):
                self.transport_mocks(mirror=True, missing_error=message)
                result = self.run_helper(mode="mirror")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                status = dict(line.split("=", 1) for line in self.public_status.splitlines())
                self.assertEqual(status["category"], category)
                self.assertEqual(status["phase"], "digest-lookup")
                self.assertNotIn(message, self.public_status)
                self.assert_harbor_only_read_access()
                self.assert_cleaned()

    def test_mirror_missing_catalog_never_stages_source_or_destination_writes(self):
        self.transport_mocks(mirror=True, missing_error="manifest unknown")
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "summary").exists())
        self.assertEqual(dict(line.split("=", 1) for line in self.public_status.splitlines())["phase"], "digest-lookup")
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(copies, [])
        self.assertFalse(any(args[:2] == ["image", "copy"] and args[-1].startswith("docker://")
                            for args in self.calls_for("regctl")))
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_resume_avoids_upstream_but_rechecks_aliases_and_complete_pulls(self):
        self.transport_mocks(mirror=True, resume=True)
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(copies), 2)
        self.assertTrue(all(harbor_source(args[-2]) for args in copies))
        self.assertEqual(sum(args[-1].startswith("dir:") for args in copies), 2)
        self.assertEqual(sum(args[-1].endswith(":stable") for args in copies), 0)
        self.assert_mirror_copy_credentials(copies)
        inspections = [args[-1] for args in self.calls_for("skopeo") if args[0] == "inspect"]
        self.assertEqual(sum(reference.endswith(":stable") for reference in inspections), 2)
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)
        self.assertEqual(self.public_status, "")
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_existing_digest_mismatch_fails_without_overwriting(self):
        self.transport_mocks(failure="mirror-existing-digest", mirror=True, resume=True)
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertFalse(any("frontend" in args[-2] for args in copies))
        self.assertFalse(any(not harbor_source(args[-2]) for args in copies))
        self.assertIn("phase=digest-verify\n", self.public_status)
        self.assertIn("category=digest-mismatch\n", self.public_status)
        self.assertFalse((self.root / "summary").exists())
        self.assert_cleaned()

    def test_mirror_stale_alias_fails_without_replacement(self):
        self.transport_mocks(failure="mirror-tag", mirror=True, resume=True)
        result = self.run_helper(mode="mirror")
        self.assertNotEqual(result.returncode, 0)
        copies = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertFalse(any(args[-1].startswith("docker://") for args in copies))
        self.assertFalse((self.root / "summary").exists())
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_mirror_digest_only_sources_do_not_create_mutable_aliases(self):
        self.transport_mocks(mirror=True, resume=True)
        for item in self.mirror_manifest["images"]:
            item["source"] = item["source"].replace(":stable@", "@")
        result = self.run_helper(mode="mirror")
        self.assertEqual(result.returncode, 0, result.stderr)
        copies = [args for args in self.calls_for("skopeo")
                  if args[0] == "copy" and args[-1].startswith("dir:")]
        self.assertEqual(len(copies), 2)
        self.assertTrue(all(harbor_source(args[-2]) for args in copies))
        self.assert_harbor_only_read_access()
        self.assert_cleaned()

    def test_wrong_repository_cannot_reach_credentials(self):
        self.env["GITHUB_REPOSITORY"] = "untrusted/homelab"
        self.rejected()

    def test_stale_dispatch_cannot_reach_credentials(self):
        self.env["EXPECTED_SHA"] = "a" * 40
        self.rejected()

    def test_mirror_accepts_protected_push_and_schedule_context_before_source_gate(self):
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main"
        self.env.pop("EXPECTED_SHA", None)
        for event in ("push", "schedule"):
            with self.subTest(event=event):
                self.env["GITHUB_EVENT_NAME"] = event
                result = self.run_helper(mode="mirror", tailnet=True,
                                         preserve_mirror_context=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Invalid Harbor protected-main publication context", result.stderr)
                self.assertNotIn("Invalid Harbor mirror dispatch context", result.stderr)
                self.assertTrue(self.calls.exists(), "Protected event did not pass the mirror context gate")

    def test_main_advanced_cannot_reach_credentials(self):
        self.executable("git", f'if [ "$1" = rev-parse ]; then echo {SHA}; else echo {"a" * 40}; fi\n')
        self.rejected()

    def test_valid_inventory_reaches_missing_credential_gate(self):
        del self.env["OCTELIUM_AUTH_TOKEN"]
        result = self.rejected()
        self.assertIn("The production Octelium CI credential is required", result.stderr)

    def test_publisher_rejects_pull_request_execution(self):
        self.env["GITHUB_EVENT_NAME"] = "pull_request"
        self.rejected(mode="publish")

    def test_publisher_requires_output_file_before_credentials(self):
        del self.env["GITHUB_OUTPUT"]
        self.rejected(mode="publish")

    def test_publisher_uses_fixed_harbor_destinations_and_cleans(self):
        self.transport_mocks()
        self.env["GITHUB_EVENT_NAME"] = "push"
        result = self.run_helper(mode="publish")
        self.assertEqual(result.returncode, 0, result.stderr)
        parameters = [args[args.index("--name") + 1] for args in self.calls_for("aws")]
        self.assertEqual(parameters, ["/homelab/harbor/robot-push-password"])
        pushes = [args[-1] for args in self.calls_for("docker") if "push" in args]
        self.assertEqual(pushes, [
            f"harbor.stinkyboi.com/homelab/{name}:homelab-{SHA}"
            for name in sorted(self.published_digests)
        ])
        pulls = [args for args in self.calls_for("skopeo") if args[0] == "copy" and args[-1].startswith("dir:")]
        self.assertEqual(len(pulls), 2)
        self.assertTrue(all("--all" in args and "--preserve-digests" in args and "--src-authfile" in args for args in pulls))
        self.assertEqual([args[-2] for args in pulls], [
            f"docker://harbor.stinkyboi.com/homelab/{name}@{digest}"
            for name, digest in sorted(self.published_digests.items())
        ])
        self.assertEqual((self.root / "summary").read_text().splitlines(), [
            f"harbor.stinkyboi.com/homelab/{name}:homelab-{SHA}@{digest}"
            for name, digest in sorted(self.published_digests.items())
        ])
        self.assertEqual((self.root / "outputs").read_text().splitlines(), [
            f"{name.removeprefix('homelab-nofx-')}=harbor.stinkyboi.com/homelab/{name}:homelab-{SHA}@{digest}"
            for name, digest in sorted(self.published_digests.items())
        ])
        self.assert_cleaned()

    def nofx_transport_mocks(self, failure=None):
        for name in ("push-forwards", "forward-pids", "push-transport-failed", "published-images.json",
                     "external-calls", "outputs", "summary"):
            (self.root / name).unlink(missing_ok=True)
        self.transport_mocks(failure=failure)
        self.env["GITHUB_EVENT_NAME"] = "push"
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main"

    def assert_nofx_push_forwards(self, frontend_attempts, launches=None):
        pushes = [line.split() for line in (self.root / "push-forwards").read_text().splitlines()]
        forwards = (self.root / "forward-pids").read_text().splitlines()
        self.assertEqual(len(forwards), launches if launches is not None else 1 + frontend_attempts)
        self.assertEqual(pushes, [list(pair) for pair in zip(
            ["homelab-nofx-backend"] + ["homelab-nofx-frontend"] * frontend_attempts, forwards)])
        self.assertEqual(len(set(forwards)), len(forwards))
        self.assert_cleaned()

    def test_second_private_push_recovers_once_on_a_fresh_forward(self):
        for failure in ("push-reset", "push-eof"):
            with self.subTest(failure=failure):
                self.nofx_transport_mocks(failure=failure)
                result = self.run_helper(tailnet_kubernetes=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("on a fresh forward", result.stderr)
                self.assertNotIn(SHA, result.stdout + result.stderr)
                self.assert_nofx_push_forwards(frontend_attempts=2)
                pulls = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
                self.assertEqual(len(pulls), 2)
                self.assertEqual(len(self.calls_for("cosign")), 2)
                output = (self.root / "outputs").read_text().splitlines()
                self.assertEqual([row.split("=", 1)[0] for row in output], ["backend", "frontend"])

    def test_private_push_hard_error_or_repeated_reset_withholds_receipt(self):
        for failure, status, frontend_attempts in (
            ("push-denied", 24, 1), ("push-ambiguous", 24, 1), ("push-reset-always", 25, 2),
        ):
            with self.subTest(failure=failure):
                self.nofx_transport_mocks(failure=failure)
                result = self.run_helper(tailnet_kubernetes=True)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assert_nofx_push_forwards(frontend_attempts)
                self.assertFalse(self.calls_for("cosign"))
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())

    def test_private_push_retry_requires_current_main_even_if_git_prints_a_ref(self):
        for ref, status in (("0" * 40, 0), (SHA, 1)):
            with self.subTest(ref=ref, status=status):
                self.nofx_transport_mocks(failure="push-reset")
                self.executable("git", f"""if [ "$1" = ls-remote ]; then
  if [ "$2" = --exit-code ]; then
    test ! -f '{self.root / "push-transport-failed"}' && {{ printf '%s\\trefs/heads/main\\n' {SHA}; exit 0; }}
    printf '%s\\trefs/heads/main\\n' {ref}
    exit {status}
  fi
  printf '%s\\trefs/heads/main\\n' {SHA}
else
  printf '%s\\n' {SHA}
fi
""")
                result = self.run_helper(tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("current main could not be verified", result.stderr)
                self.assert_nofx_push_forwards(frontend_attempts=1, launches=3)
                self.assertFalse(self.calls_for("cosign"))
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())

    def test_private_push_retry_requires_fresh_tls_challenge(self):
        self.nofx_transport_mocks(failure="push-retry-readiness")
        result = self.run_helper(tailnet_kubernetes=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("private registry challenge are not ready", result.stderr)
        self.assert_nofx_push_forwards(frontend_attempts=1, launches=5)
        self.assertFalse(self.calls_for("cosign"))
        self.assertFalse((self.root / "outputs").exists())
        self.assertFalse((self.root / "summary").exists())

    def test_publisher_digest_failure_withholds_outputs(self):
        self.transport_mocks(failure="digest")
        result = self.run_helper(mode="publish")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "outputs").exists())
        self.assertFalse((self.root / "summary").exists())
        self.assert_cleaned()

    def test_core_publication_has_one_fixed_subject_and_complete_pull(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        self.env["GITHUB_WORKFLOW_REF"] = (
            "Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main")
        self.transport_mocks(core=True)
        result = self.run_helper(mode="publish-harbor-core", tailnet_kubernetes=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        repository = "harbor.stinkyboi.com/homelab/homelab-harbor-core"
        subject = f"{repository}@{self.published_digests['homelab-harbor-core']}"
        alias = f"{repository}:stable"
        reference = f"{repository}:homelab-{SHA}@{self.published_digests['homelab-harbor-core']}"
        self.assertEqual((self.root / "outputs").read_text().splitlines(), ["core=" + reference])
        self.assertEqual((self.root / "summary").read_text().splitlines(), [reference])
        verified_and_promoted = []
        for call in map(json.loads, self.calls.read_text().splitlines()):
            command, args = call["command"], call["args"]
            if command == "cosign" or (command == "skopeo" and args[-1] == f"docker://{alias}"):
                verified_and_promoted.append((command, args[0], args[-1]))
            elif command == "skopeo" and args[0] == "copy":
                self.assertIn("--all", args)
                self.assertIn("--preserve-digests", args)
                self.assertEqual(args[-2], f"docker://{subject}")
                verified_and_promoted.append((command, "pull", args[-2]))
        self.assertEqual(verified_and_promoted, [
            ("skopeo", "pull", f"docker://{subject}"),
            ("cosign", "verify", subject),
            ("skopeo", "copy", f"docker://{alias}"),
            ("skopeo", "inspect", f"docker://{alias}"),
        ])
        published = json.loads((self.root / "published-images.json").read_text())
        self.assertEqual(published[alias], published[reference.split("@")[0]])
        job = json.loads((self.root / "signing-job.json").read_text())
        pod = job["spec"]["template"]["spec"]
        for container in pod["initContainers"] + pod["containers"]:
            self.assertEqual(container["image"], "harbor.stinkyboi.com/mirror/cgr.dev/chainguard/cosign:latest@sha256:3fad8be83b93869051c08bb98f36612afe81dabe06c288e70e41ce09a037ba18")
        self.assert_cleaned()

    def test_agentbox_uses_only_its_project_and_proves_developer_pull_access(self):
        self.transport_mocks(agentbox=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        del self.env["KUBE_API_SERVER_URL"]
        result = self.run_helper("publish-agentbox", tailnet_kubernetes=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        digest = self.published_digests["agentbox-runtime"]
        tagged = f"harbor.stinkyboi.com/agentbox/agentbox-runtime:homelab-{SHA}"
        reference = f"{tagged}@{digest}"
        self.assertEqual((self.root / "outputs").read_text().splitlines(), ["image=" + reference])
        self.assertEqual((self.root / "summary").read_text().splitlines(), [reference])
        parameters = [args[args.index("--name") + 1] for args in self.calls_for("aws")]
        self.assertEqual(parameters, ["/homelab/harbor/agentbox-robot-push-password",
                                      "/homelab/harbor/agentbox-robot-pull-password"])
        tags = [args for args in self.calls_for("docker") if args[0] == "tag"]
        self.assertEqual(tags, [["tag", "homelab-agentbox-runtime:build", tagged]])
        pushes = [args[-1] for args in self.calls_for("docker") if "push" in args]
        self.assertEqual(pushes, [tagged])
        pulls = [args for args in self.calls_for("skopeo") if args[0] == "copy"]
        self.assertEqual(len(pulls), 1)
        self.assertIn("--all", pulls[0])
        self.assertIn("--preserve-digests", pulls[0])
        self.assertEqual(pulls[0][-2], f"docker://harbor.stinkyboi.com/agentbox/agentbox-runtime@{digest}")
        self.assertTrue(pulls[0][pulls[0].index("--src-authfile") + 1].endswith("/agentbox-pull-auth.json"))
        pod = json.loads((self.root / "signing-job.json").read_text())["spec"]["template"]["spec"]
        registry = next(volume for volume in pod["volumes"] if volume["name"] == "registry")
        self.assertEqual(registry["secret"]["items"], [{"key": "agentbox-dockerconfigjson", "path": "config.json"}])
        for container in pod["initContainers"] + pod["containers"]:
            password = next(item for item in container["env"] if item["name"] == "COSIGN_PASSWORD")
            self.assertEqual(password["valueFrom"]["secretKeyRef"],
                             {"name": "harbor-secrets", "key": "agentbox-robot-push-password"})
        subjects = [arg for arg in pod["initContainers"][1]["args"] if "@sha256:" in arg]
        self.assertEqual(subjects, [f"harbor.stinkyboi.com/agentbox/agentbox-runtime@{digest}"])
        self.assert_cleaned()

    def test_agentbox_refuses_unapproved_context_before_credentials(self):
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/agentbox-images.yml@refs/heads/main"
        for key, bad_value in (("GITHUB_REPOSITORY", "SilverC/homelab"),
                               ("GITHUB_REF", "refs/heads/other"),
                               ("EXPECTED_SHA", "0" * 40),
                               ("GITHUB_EVENT_NAME", "push"),
                               ("GITHUB_EVENT_NAME", "pull_request"),
                               ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main")):
            with self.subTest(key=key, value=bad_value):
                previous = self.env[key]
                self.env[key] = bad_value
                result = self.run_helper("publish-agentbox", tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.calls.exists())
                self.env[key] = previous
        self.assertNotEqual(self.run_helper("publish-agentbox").returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_agentbox_failed_pull_or_signature_withholds_receipt(self):
        for failure in ("digest", "pull", "pull-digest", "sign", "verify"):
            with self.subTest(failure=failure):
                self.transport_mocks(agentbox=True, failure=failure)
                (self.root / "published-images.json").unlink(missing_ok=True)
                result = self.run_helper("publish-agentbox", tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_enterprise_images_and_cli_publish_only_from_its_workflow(self):
        self.transport_mocks(enterprise=True)
        result = self.run_helper(mode="publish-openclaw-enterprise")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = (self.root / "outputs").read_text()
        for name, key in (("homelab-oce-controller", "controller"),
                          ("homelab-oce-runtime", "runtime"),
                          ("homelab-oce-cli", "cli"),
                          ("homelab-oce-operator", "operator")):
            self.assertIn(f"{key}=harbor.stinkyboi.com/homelab/{name}:homelab-{SHA}@", output)
        self.assertEqual(len(self.calls_for("cosign")), 4)
        pulls = [args for args in self.calls_for("skopeo")
                 if args[0] == "copy" and args[-1].startswith("dir:")]
        self.assertEqual(len(pulls), 4)
        self.assert_cleaned()

    def test_enterprise_failure_reports_only_fixed_public_phase(self):
        for failure, phase in (("pull", "authenticated-pull-controller"),
                               ("sign", "signing-wait")):
            with self.subTest(failure=failure):
                self.transport_mocks(enterprise=True, failure=failure)
                result = self.run_helper(mode="publish-openclaw-enterprise")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "outputs").exists())
                self.assertEqual((self.root / "summary").read_text().splitlines(), [
                    f"Enterprise image publication failed at phase: {phase}"
                ])
                self.assert_cleaned()
                (self.root / "summary").unlink()
                (self.root / "published-images.json").unlink(missing_ok=True)

    def test_enterprise_public_phase_annotation_redacts_untrusted_summary(self):
        workflow = (ROOT / ".github/workflows/openclaw-enterprise-images.yml").read_text()
        phase_block = workflow.split("            phase=unclassified\n", 1)[1].split(
            "            exit 1\n", 1)[0]
        phase_script = "phase=unclassified\n" + textwrap.dedent(phase_block)
        summary = self.root / "summary"
        marker = "untrusted-test-phase"
        for contents, expected in (
            ("Enterprise image publication failed at phase: push-controller\n",
             "push-controller"),
            ("verified digest receipt\nEnterprise image publication failed at phase: cleanup\n",
             "cleanup"),
            (f"Enterprise image publication failed at phase: {marker}\n",
             "unclassified"),
            (f"Enterprise image publication failed at phase: push-controller\n"
             f"::error::{marker}\n", "unclassified"),
        ):
            with self.subTest(expected=expected):
                summary.write_text(contents)
                result = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", phase_script],
                    env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
                    capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(),
                                 "::error::Enterprise image publication failed at phase: "
                                 f"{expected}; private transport and registry output withheld.")
                self.assertNotIn(marker, result.stdout + result.stderr)
        summary.unlink()
        result = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", phase_script],
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("phase: unclassified;", result.stdout)

    def test_enterprise_preflight_and_cleanup_failures_have_fixed_phases(self):
        self.transport_mocks(enterprise=True)
        self.env["EXPECTED_SHA"] = "0" * 40
        result = self.run_helper(mode="publish-openclaw-enterprise")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.calls.exists())
        self.assertEqual((self.root / "summary").read_text().splitlines(), [
            "Enterprise image publication failed at phase: preflight"
        ])
        (self.root / "summary").unlink()
        self.env["EXPECTED_SHA"] = SHA

        self.transport_mocks(enterprise=True, failure="enterprise-cleanup")
        result = self.run_helper(mode="publish-openclaw-enterprise")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.root / "summary").read_text().splitlines()[-1],
                         "Enterprise image publication failed at phase: cleanup")
        self.assert_cleaned()

    def test_enterprise_pair_refuses_other_workflow_before_credentials(self):
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main"
        self.rejected(mode="publish-openclaw-enterprise")

    def test_core_refuses_dispatch_publication_before_credentials(self):
        self.env["GITHUB_EVENT_NAME"] = "workflow_dispatch"
        self.env["GITHUB_WORKFLOW_REF"] = (
            "Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main")
        self.rejected(mode="publish-harbor-core")

    def test_core_requires_current_main_and_enrolled_signer_before_credentials(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main"
        stale = "0" * 40
        self.executable("git", f'if [ "$1" = ls-remote ]; then printf "%s\\trefs/heads/main\\n" {stale}; '
                        f'else printf "%s\\n" {SHA}; fi\n')
        self.rejected(mode="publish-harbor-core")
        self.git_current_main()
        (self.root / "scripts/config/harbor-signing.json").write_text('{}')
        self.rejected(mode="publish-harbor-core")

    def test_core_refuses_another_workflow_before_credentials(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main"
        self.rejected(mode="publish-harbor-core")

    def test_core_pull_or_signature_failure_withholds_outputs(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        alias = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
        for failure in ("pull", "pull-digest", "sign", "verify", "signer-owner"):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                (self.root / "published-images.json").write_text(json.dumps({alias: "previous release"}))
                self.transport_mocks(core=True, failure=failure)
                result = self.run_helper(mode="publish-harbor-core", tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(any(args[0] == "copy" for args in self.calls_for("skopeo")))
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())
                self.assertFalse(any(args[-1] == f"docker://{alias}" for args in self.calls_for("skopeo")))
                self.assertEqual(json.loads((self.root / "published-images.json").read_text())[alias], "previous release")
                self.assert_cleaned()

    def test_core_alias_requires_main_to_still_match_after_signature_verification(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        alias = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
        for revision, status in (("0" * 40, 0), (SHA, 1)):
            with self.subTest(revision=revision, status=status):
                self.calls.unlink(missing_ok=True)
                (self.root / "published-images.json").write_text(json.dumps({alias: "previous release"}))
                self.transport_mocks(core=True)
                self.executable("git", f"""if [ "$1" = ls-remote ]; then
  if [ "$2" = --exit-code ]; then
    if ! grep -q '"command": "cosign"' '{self.calls}'; then
      printf '%s\\trefs/heads/main\\n' {SHA}
      exit 0
    fi
    printf '%s\\trefs/heads/main\\n' {revision}
    exit {status}
  else
    printf '%s\\trefs/heads/main\\n' {SHA}
  fi
else
  printf '%s\\n' {SHA}
fi
""")
                result = self.run_helper(mode="publish-harbor-core", tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(self.calls_for("cosign"))
                self.assertFalse(any(args[-1] == f"docker://{alias}" for args in self.calls_for("skopeo")))
                self.assertEqual(
                    json.loads((self.root / "published-images.json").read_text())[alias], "previous release")
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_equivalent_core_ancestor_promotes_only_past_an_older_signed_alias(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        alias = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
        newer = "c" * 40
        for prior, expected in (("b" * 40, 0), (newer, 1)):
            with self.subTest(prior=prior):
                self.calls.unlink(missing_ok=True)
                (self.root / "outputs").unlink(missing_ok=True)
                (self.root / "summary").unlink(missing_ok=True)
                (self.root / "stable-revision").write_text(prior)
                (self.root / "published-images.json").write_text(json.dumps({alias: "prior manifest"}))
                self.transport_mocks(core=True)
                self.executable("git", f"""case "$1 $2" in
  "rev-parse HEAD") printf '%s\\n' {SHA} ;;
  "rev-parse --is-shallow-repository") printf '%s\\n' false ;;
  "ls-remote --exit-code") printf '%s\\trefs/heads/main\\n' {newer} ;;
  "cat-file -e"|"merge-base --is-ancestor") exit 0 ;;
  "rev-list --first-parent") printf '%s %s\\n' {newer} {SHA} ;;
  "diff-tree -r") exit 0 ;;
  "--no-replace-objects merge-base") test "$4" = {'b' * 40} && test "$5" = {SHA} ;;
  *) exit 97 ;;
esac
""")
                result = self.run_helper(mode="publish-harbor-core", tailnet_kubernetes=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(len(self.calls_for("cosign")), 2)
                self.assertEqual((self.root / "outputs").exists(), expected == 0)
                self.assertEqual(any(args[-1] == f"docker://{alias}" for args in self.calls_for("skopeo")
                                     if args[0] == "copy"), expected == 0)
                self.assert_cleaned()

    def test_core_alias_copy_or_readback_failure_withholds_receipt(self):
        self.env["GITHUB_EVENT_NAME"] = "push"
        for failure in ("core-alias-copy", "core-alias-readback", "core-alias-digest"):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                (self.root / "published-images.json").unlink(missing_ok=True)
                self.transport_mocks(core=True, failure=failure)
                result = self.run_helper(mode="publish-harbor-core", tailnet_kubernetes=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(self.calls_for("cosign"))
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()

    def test_publisher_incomplete_pull_withholds_signing_and_outputs(self):
        for failure in ("pull", "pull-digest"):
            with self.subTest(failure=failure):
                self.calls.unlink(missing_ok=True)
                self.transport_mocks(failure=failure)
                result = self.run_helper(mode="publish")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "outputs").exists())
                self.assertFalse((self.root / "summary").exists())
                self.assertFalse(self.calls_for("cosign"))
                self.assertFalse(any("create" in args for args in self.calls_for("kubectl")))
                self.assert_cleaned()

    def test_publisher_signs_and_verifies_each_digest_privately(self):
        self.transport_mocks()
        result = self.run_helper(mode="publish")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls_for("cosign")
        self.assertEqual([args[0] for args in calls], ["verify", "verify"])
        expected = [f"harbor.stinkyboi.com/homelab/{name}@{digest}"
                    for name, digest in sorted(self.published_digests.items())]
        job = json.loads((self.root / "signing-job.json").read_text())
        self.assertEqual(job["spec"]["template"]["spec"]["initContainers"][1]["args"][-2:], expected)
        self.assertEqual([args[-1] for args in calls if args[0] == "verify"], expected)
        self.assert_cleaned()

    def test_unenrolled_or_changed_signer_withholds_outputs(self):
        for fingerprint in (None, "0" * 64):
            with self.subTest(fingerprint=fingerprint):
                self.transport_mocks()
                (self.root / "scripts/config/harbor-signing.json").write_text(
                    json.dumps({"public_key_sha256": fingerprint}))
                result = self.run_helper(mode="publish")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assertFalse((self.root / "outputs").exists())
                if fingerprint is None:
                    self.assertFalse(self.calls.exists())
                else:
                    self.assertEqual(self.calls_for("cosign"), [])
                self.assert_cleaned()

    def test_deluge_publication_uses_only_the_signed_runtime_digest(self):
        self.transport_mocks(deluge=True)
        result = self.run_helper(mode="publish-deluge-vpn")
        self.assertEqual(result.returncode, 0, result.stderr)
        digest = self.published_digests["homelab-deluge-vpn"]
        repository = "harbor.stinkyboi.com/homelab/homelab-deluge-vpn"
        self.assertEqual((self.root / "outputs").read_text(), f"image={repository}:homelab-{SHA}@{digest}\n")
        self.assertEqual([args[-1] for args in self.calls_for("cosign")], [f"{repository}@{digest}"])
        self.assert_cleaned()

    def test_deluge_publication_refuses_unrelated_workflow_and_implicit_push(self):
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/nofx-images.yml@refs/heads/main"
        self.rejected(mode="publish-deluge-vpn")
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/deluge-vpn-image.yml@refs/heads/main"
        self.env["GITHUB_EVENT_NAME"] = "push"
        self.rejected(mode="publish-deluge-vpn")

    def test_signing_failure_withholds_success_and_cleans(self):
        for failure in ("sign", "verify", "signer-owner"):
            with self.subTest(failure=failure):
                self.transport_mocks(failure=failure)
                result = self.run_helper(mode="publish")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "summary").exists())
                self.assert_cleaned()
                (self.root / "published-images.json").unlink(missing_ok=True)

    def tailnet_mocks(self, status="401", failure=None, readiness_failures=None, **kwargs):
        self.transport_mocks(mirror=True, failure=failure, **kwargs)
        self.env.pop("OCTELIUM_AUTH_TOKEN", None)
        self.env.pop("KUBE_API_SERVER_URL", None)
        self.calls.touch(exist_ok=True)
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main"
        self.executable("curl", f"""exec python3 - "$@" <<'PYMOCK'
import json, sys
from pathlib import Path
args = sys.argv[1:]
assert "--insecure" not in args and "--resolve" not in args
assert args[-1] == "https://harbor.stinkyboi.com/v2/"
calls = Path({str(self.calls)!r})
attempt = 1 + sum(json.loads(line)["command"] == "curl" for line in calls.read_text().splitlines())
with calls.open("a") as f:
    f.write(json.dumps({{"command":"curl","args":args}})+"\\n")
failure = {readiness_failures or {}!r}.get(attempt)
if failure:
    print("private tailnet readiness fixture", file=sys.stderr)
    raise SystemExit(failure)
print({status!r},end="")
PYMOCK
""")

    def test_tailnet_mirror_needs_no_kubernetes_or_host_mutation(self):
        self.tailnet_mocks()
        config = self.root / "home/.kube/config"
        config.parent.mkdir(parents=True)
        config.write_text("existing inert kubeconfig")
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls_for("kubectl"), [])
        self.assertEqual(self.calls_for("sudo"), [])
        self.assertFalse((self.root / "host-route").exists())
        self.assertEqual(config.read_text(), "existing inert kubeconfig")
        self.assertNotIn(SECRET_SENTINEL, result.stdout + result.stderr)
        self.assertTrue(self.calls_for("skopeo"))

    def test_tailnet_challenge_failure_stops_before_credentials(self):
        for status in ("200", "403"):
            with self.subTest(status=status):
                self.tailnet_mocks(status=status)
                result = self.run_helper("mirror", tailnet=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.calls_for("aws"), [])
                self.assertEqual(self.calls_for("kubectl"), [])

    def test_tailnet_authenticated_retry_recovers_after_connection_failure(self):
        self.tailnet_mocks(failure="mirror-pull-once", readiness_failures={2: 7})
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls_for("curl")), 3)
        self.assertEqual(self.calls_for("kubectl"), [])
        self.assertEqual(self.calls_for("sudo"), [])
        self.assertEqual(len((self.root / "summary").read_text().splitlines()), 2)
        self.assertNotIn("private tailnet readiness fixture", result.stdout + result.stderr)

    def test_tailnet_connection_readiness_retries_are_bounded(self):
        self.tailnet_mocks(failure="mirror-pull-once", readiness_failures={2: 7, 3: 7, 4: 7})
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(len(self.calls_for("curl")), 4)
        self.assertIn("phase=authenticated-pull\n", self.public_status)
        self.assertIn("category=transport-failed\n", self.public_status)
        self.assertFalse((self.root / "summary").exists())
        self.assertNotIn("private tailnet readiness fixture", result.stdout + result.stderr + self.public_status)

    def test_tailnet_tls_error_stops_without_retrying(self):
        self.tailnet_mocks(readiness_failures={1: 60})
        result = self.run_helper("mirror", tailnet=True)
        self.assertEqual(result.returncode, 60)
        self.assertEqual(len(self.calls_for("curl")), 1)
        self.assertEqual(self.calls_for("aws"), [])

    def test_tailnet_mode_rejects_another_workflow(self):
        self.tailnet_mocks()
        self.env["GITHUB_WORKFLOW_REF"] = "Stuhlmuller/homelab/.github/workflows/unrelated.yml@refs/heads/main"
        self.assertNotEqual(self.run_helper("mirror", tailnet=True, preserve_mirror_context=True).returncode, 0)
        self.assertEqual(self.calls_for("aws"), [])

    def test_private_publisher_requires_scoped_tailnet_kubernetes_identity(self):
        self.transport_mocks(deluge=True)
        del self.env["OCTELIUM_AUTH_TOKEN"]
        del self.env["KUBE_API_SERVER_URL"]
        verify = self.root / "scripts/ci/tailscale-access-check.py"
        verify.write_text("import sys\nraise SystemExit(32)\n")
        result = self.run_helper("publish-deluge-vpn", tailnet_kubernetes=True)
        self.assertEqual(result.returncode, 32, result.stderr)
        self.assertFalse(self.calls_for("aws"))
        self.assert_cleaned()

        verify.write_text("import sys\nassert sys.argv[1:] == ['apply']\n")
        result = self.run_helper("publish-deluge-vpn", tailnet_kubernetes=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.calls_for("aws"))
        self.assert_cleaned()

    def test_kubeconfig_failure_cleans_partial_credentials(self):
        self.transport_mocks(failure="kubeconfig")
        result = self.run_helper()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.calls_for("aws"))
        self.assert_cleaned()

    def test_forward_failure_cleans_host_route_and_kubeconfig(self):
        self.transport_mocks(failure="forward")
        result = self.run_helper()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.calls_for("aws"))
        self.assert_cleaned()

    def test_publisher_uses_private_traefik_transport(self):
        self.nofx_transport_mocks()
        result = self.run_helper(tailnet_kubernetes=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        forwards = [args for args in self.calls_for("kubectl") if "port-forward" in args]
        self.assertEqual(len(forwards), 2)
        for forward in forwards:
            self.assertEqual(forward[forward.index("--namespace") + 1], "traefik")
            self.assertIn("service/traefik-private", forward)
            self.assertEqual(forward[forward.index("--address") + 1], "127.0.0.1")
            self.assertIn("443:443", forward)
            self.assertNotIn("istio-ingressgateway", forward)
        self.assert_nofx_push_forwards(frontend_attempts=1)


class PublishedDigestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(ROOT / ".github/workflows/nofx-images.yml")], text=True,
        ))
        cls.job = workflow["jobs"]["published-digests"]
        cls.script = cls.job["steps"][1]["run"]

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="nofx-report-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "nofx-published-images.txt"
        self.backend = f"harbor.stinkyboi.com/homelab/homelab-nofx-backend:homelab-{SHA}@sha256:{'a' * 64}"
        self.frontend = f"harbor.stinkyboi.com/homelab/homelab-nofx-frontend:homelab-{SHA}@sha256:{'b' * 64}"
        self.env = {
            "PATH": os.environ["PATH"], "GITHUB_SHA": SHA, "RUNNER_TEMP": str(self.root),
            "BACKEND_REFERENCE": self.backend, "FRONTEND_REFERENCE": self.frontend,
        }

    def run_report(self):
        result = subprocess.run(
            ["bash", "-c", self.script], env=self.env, cwd=self.root,
            capture_output=True, text=True, timeout=5, check=False,
        )
        self.assertNotIn(SECRET_SENTINEL, result.stdout + result.stderr)
        return result

    def test_report_job_has_no_credentials_and_uploads_one_exact_file(self):
        self.assertEqual(self.job["needs"], ["publish"])
        self.assertEqual(self.job["permissions"], {})
        self.assertNotIn("environment", self.job)
        self.assertNotIn("secrets.", json.dumps(self.job))
        self.assertEqual(len(self.job["steps"]), 3)
        self.assertIn("harbor-publication-source.sh nofx", self.job["steps"][0]["run"])
        upload = self.job["steps"][2]
        self.assertEqual(upload["uses"], "chainguard-actions/actions-upload-artifact@ebf8f2543b7189e9a67dcac1af8cabbc5d7a3fd6")
        self.assertNotIn("if", upload)
        self.assertEqual(upload["with"], {
            "name": "nofx-published-images-${{ github.sha }}",
            "path": "${{ runner.temp }}/nofx-published-images.txt",
            "if-no-files-found": "error", "retention-days": 30, "include-hidden-files": False,
        })

    def test_report_contains_only_two_current_verified_references(self):
        result = self.run_report()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text(), f"{self.backend}\n{self.frontend}\n")
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(result.stdout, "")

    def test_untrusted_or_incomplete_references_create_no_report(self):
        invalid = [
            self.backend.replace(SHA, "c" * 40),
            self.backend.replace("harbor.stinkyboi.com", "untrusted.example"),
            self.backend.replace("homelab-nofx-backend", "other-package"),
            self.backend.split("@")[0],
            self.frontend,
            self.backend + "\n" + self.frontend,
            SECRET_SENTINEL,
            "",
        ]
        for value in invalid:
            with self.subTest(value=value):
                self.env["BACKEND_REFERENCE"] = value
                self.assertNotEqual(self.run_report().returncode, 0)
                self.assertFalse(self.output.exists())
        self.env["BACKEND_REFERENCE"] = self.backend
        self.env["FRONTEND_REFERENCE"] = self.backend
        self.assertNotEqual(self.run_report().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_report_cannot_overwrite_an_existing_file(self):
        self.output.write_text("existing file")
        self.assertNotEqual(self.run_report().returncode, 0)
        self.assertEqual(self.output.read_text(), "existing file")


class NativeStagingTests(unittest.TestCase):

    def test_directory_staging_preserves_all_platforms_and_repeated_descriptors(self):
        with tempfile.TemporaryDirectory(prefix="harbor-native-staging-") as temporary:
            root = Path(temporary)
            layout = root / "source"
            blobs = layout / "blobs/sha256"
            blobs.mkdir(parents=True)
            (layout / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')

            def blob(value, kind):
                data = json.dumps(value, separators=(",", ":")).encode()
                digest = hashlib.sha256(data).hexdigest()
                (blobs / digest).write_bytes(data)
                return {"mediaType": "application/vnd.oci.image." + kind + ".v1+json",
                        "digest": "sha256:" + digest, "size": len(data)}

            children = []
            for architecture in ("amd64", "arm64"):
                config = blob({"architecture": architecture, "os": "linux",
                               "rootfs": {"type": "layers", "diff_ids": []}}, "config")
                child = blob({"schemaVersion": 2,
                              "mediaType": "application/vnd.oci.image.manifest.v1+json",
                              "config": config, "layers": []}, "manifest")
                child["platform"] = {"architecture": architecture, "os": "linux"}
                children.append(child)
            descriptor = blob({"schemaVersion": 2,
                               "mediaType": "application/vnd.oci.image.index.v1+json",
                               "manifests": [children[0], children[0], children[1]]}, "index")
            descriptor["annotations"] = {"org.opencontainers.image.ref.name": "fixture"}
            (layout / "index.json").write_text(json.dumps({"schemaVersion": 2, "manifests": [descriptor]}))
            policy = root / "policy.json"
            # Trust only generated local fixtures; reject every network transport.
            policy.write_text(json.dumps({"default": [{"type": "reject"}], "transports": {
                "oci": {"": [{"type": "insecureAcceptAnything"}]},
                "dir": {"": [{"type": "insecureAcceptAnything"}]}}}))
            source = "oci:" + str(layout) + ":fixture"
            for name in ("stage", "pulled"):
                destination = root / name
                destination.mkdir()
                result = subprocess.run(["skopeo", "--policy", str(policy), "copy", "--all",
                                         "--preserve-digests", source, "dir:" + str(destination)],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                raw = (destination / "manifest.json").read_bytes()
                self.assertEqual("sha256:" + hashlib.sha256(raw).hexdigest(), descriptor["digest"])
                for child in children:
                    raw = (destination / (child["digest"].split(":")[1] + ".manifest.json")).read_bytes()
                    self.assertEqual("sha256:" + hashlib.sha256(raw).hexdigest(), child["digest"])
                source = "dir:" + str(destination)


class MirrorProjectQueue(unittest.TestCase):

    def test_public_mirrors_serialize_without_private_publication_queue(self):
        def workflow(name):
            return json.loads(subprocess.check_output([
                "yq", "-o=json", ".", str(ROOT / ".github/workflows" / name),
            ], text=True))
        mirror = workflow("harbor-mirror.yml")
        ordinary_group = "harbor-mirror-production"
        self.assertEqual(mirror["concurrency"], {
            "group": ordinary_group,
            "cancel-in-progress": False,
        })
        for name in ("nofx-images.yml", "harbor-core-images.yml", "agentbox-images.yml",
                     "openclaw-enterprise-images.yml", "deluge-vpn-image.yml", "harbor-helm-charts.yml"):
            with self.subTest(workflow=name):
                publisher = workflow(name)
                self.assertNotIn("concurrency", publisher)
                self.assertEqual(publisher["jobs"]["publish"]["concurrency"], {
                    "group": "harbor-packages-production", "queue": "max", "cancel-in-progress": False,
                })

    def test_core_publication_is_a_protected_main_push_with_reviewed_gates(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-core-images.yml"),
        ], text=True))
        self.assertEqual(workflow["on"], {"push": {"branches": ["main"]}})
        scope = workflow["jobs"]["scope"]
        self.assertEqual(scope["permissions"], {"actions": "read"})
        self.assertNotIn("env", scope)
        self.assertNotIn("env", scope["steps"][0])
        self.assertEqual(scope["name"], "Resolve Reviewed Core Inputs")
        checkout = scope["steps"][0]["run"]
        self.assertIn("git fetch --no-tags https://github.com/Stuhlmuller/homelab.git refs/heads/main", checkout)
        self.assertIn('git merge-base --is-ancestor "$GITHUB_SHA" FETCH_HEAD', checkout)
        self.assertIn('git checkout --detach "$GITHUB_SHA"', checkout)
        self.assertEqual(scope["outputs"], {"changed": "${{ steps.inputs.outputs.changed }}"})
        decision = next(step for step in scope["steps"] if step.get("id") == "inputs")
        self.assertEqual(decision["id"], "inputs")
        self.assertEqual(decision["env"], {"GH_TOKEN": "${{ github.token }}"})
        self.assertIn("python3 -I scripts/ci/harbor-core-scope.py", decision["run"])
        self.assertIn('[[ "$changed" == true || "$changed" == false ]]', decision["run"])
        self.assertIn("harbor-publication-source.sh core", decision["run"])
        self.assertIn(".commit.verification.verified", decision["run"])
        self.assertNotIn("workflow_dispatch", workflow["on"])
        self.assertNotIn("inputs", workflow)
        publish = workflow["jobs"]["publish"]
        self.assertEqual(scope["if"],
                         "github.repository == 'Stuhlmuller/homelab' && "
                         "github.ref == 'refs/heads/main' && github.event_name == 'push'")
        self.assertEqual(publish["needs"], "scope")
        self.assertEqual(publish["if"], "needs.scope.outputs.changed == 'true'")
        self.assertEqual(publish["environment"], {"name": "homelab-production"})
        self.assertEqual(publish["permissions"], {"contents": "read", "id-token": "write"})
        self.assertEqual(publish["concurrency"], {
            "group": "harbor-packages-production", "cancel-in-progress": False, "queue": "max"})
        steps = {step["name"]: step for step in publish["steps"]}
        self.assertNotIn("Configure Bootstrap Registry Credentials", steps)
        self.assertNotIn("Publish And Verify Private Bootstrap Image", steps)
        self.assertEqual(steps["Publish And Verify Private Harbor Images"]["id"], "publication")
        names = [step["name"] for step in publish["steps"]]
        for gate in ("Build And Test Core Before Registry Credentials",
                     "Audit Exact Runtime Before Registry Credentials",
                     "Verify Publication Source Before AWS Credentials"):
            self.assertLess(names.index(gate), names.index("Configure AWS Credentials"))
        for gate in ("Check Pinned Chainguard Signer", "Validate Publication Gates"):
            self.assertIn(gate, [step["name"] for step in scope["steps"]])
        for filename, job in (("harbor-core-images.yml", scope), ("nofx-images.yml", None)):
            if job is None:
                nofx = json.loads(subprocess.check_output([
                    "yq", "-o=json", ".", str(ROOT / ".github/workflows" / filename),
                ], text=True))
                job = nofx["jobs"]["test-build"]
            setup = next(step for step in job["steps"] if step["name"] == "Set Up Publication Test Tools")
            self.assertEqual(setup["with"]["tools"].split(), ["cosign", "yq"])
        self.assertEqual(publish["outputs"], {"receipt": "${{ steps.publication.outputs.receipt }}"})
        receipt = workflow["jobs"]["published-digest"]
        self.assertEqual(receipt["permissions"], {})
        self.assertEqual(receipt["needs"], ["publish"])
        freshness, validate, upload = receipt["steps"]
        self.assertIn("harbor-publication-source.sh core", freshness["run"])
        self.assertEqual(validate["env"], {"CORE_REFERENCE": "${{ needs.publish.outputs.receipt }}"})
        self.assertEqual(upload["with"]["path"], "${{ runner.temp }}/harbor-core-published-image.gpg")

    def test_core_receipt_never_exposes_the_reference(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-core-images.yml"),
        ], text=True))
        steps = workflow["jobs"]["publish"]["steps"]
        script = next(step["run"] for step in steps if step.get("id") == "publication")
        validate = workflow["jobs"]["published-digest"]["steps"][1]["run"]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "scripts/ci").mkdir(parents=True)
            output, summary = work / "output", work / "summary"
            reference = f"harbor.stinkyboi.com/homelab/homelab-harbor-core:homelab-{SHA}@sha256:{'a' * 64}"
            env = dict(os.environ, GITHUB_SHA=SHA, GITHUB_OUTPUT=str(output),
                       GITHUB_STEP_SUMMARY=str(summary), RUNNER_TEMP=directory)
            # Simulate both plaintext outputs of the shared publisher and the encryption boundary.
            fake = work / "scripts/ci/harbor-publish.sh"
            fake.write_text('#!/bin/sh\necho "$REF" >>"$GITHUB_STEP_SUMMARY"\necho "core=$REF" >>"$GITHUB_OUTPUT"\n')
            fake.chmod(0o700)
            encrypt = work / "scripts/ci/harbor-encrypt-diagnostic.py"
            encrypt.write_text("import sys;sys.exit(1)")
            for ref in (reference + "invalid", reference):
                result = subprocess.run(["bash", "-c", script], cwd=work, env=dict(env, REF=ref),
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(reference, result.stdout + result.stderr)
                self.assertFalse(output.exists() or summary.exists())
            encrypt.write_text("import sys; from pathlib import Path; Path(sys.argv[2]).write_bytes(b'ciphertext')")
            result = subprocess.run(["bash", "-c", script], cwd=work, env=dict(env, REF=reference),
                                    capture_output=True, text=True, check=True)
            self.assertFalse(summary.exists())
            self.assertNotIn(reference, result.stdout + result.stderr + output.read_text())
            key, payload = output.read_text().strip().split("=", 1)
            self.assertEqual(key, "receipt")
            subprocess.run(["bash", "-c", validate], cwd=work, env=dict(env, CORE_REFERENCE=payload), check=True)
            self.assertEqual((work / "harbor-core-published-image.gpg").read_bytes(), b"ciphertext")

    def test_complete_matrix_is_required_for_workflow_success(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml"),
        ], text=True))
        jobs = workflow["jobs"]
        plan = next(step for step in jobs["static-policy"]["steps"] if step.get("id") == "plan")
        self.assertEqual(jobs["static-policy"]["outputs"], {
            key: "${{ steps.plan.outputs." + key + " }}" for key in ("batches", "indexes", "scope")})
        self.assertEqual(plan["env"], {"PUSH_BASE": "${{ github.event.before }}"})
        mirror = jobs["mirror"]
        self.assertEqual(mirror["strategy"], {
            "fail-fast": False, "max-parallel": 4,
            "matrix": {"batch": "${{ fromJSON(needs.static-policy.outputs.batches) }}"},
        })
        copy = next(step for step in mirror["steps"] if step["name"] == "Verify Existing Fixed Digests In Harbor")
        self.assertEqual(copy["env"], {"HARBOR_MIRROR_BATCH": "${{ matrix.batch }}",
                                       "HARBOR_MIRROR_INDEXES": "${{ needs.static-policy.outputs.indexes }}"})
        self.assertEqual(jobs["receipt"]["name"],
                         "Verify All Publication Batches Completed (${{ needs.static-policy.outputs.scope }})")
        receipt = jobs["receipt"]
        self.assertEqual(receipt["needs"], ["static-policy", "mirror"])
        self.assertEqual(receipt["if"], "always()")
        step, = receipt["steps"]
        self.assertEqual(step["env"], {"PLAN": "${{ needs.static-policy.result }}", "MIRROR": "${{ needs.mirror.result }}"})
        for phase in ("PLAN", "MIRROR"):
            for status in ("success", "cancelled", "skipped", "failure"):
                env = {**os.environ, "PLAN": "success", "MIRROR": "success", phase: status}
                result = subprocess.run(["bash", "-c", step["run"]], env=env)
                self.assertEqual(result.returncode == 0, status == "success")
        self.assertEqual(set(workflow["on"]), {"push", "schedule"})
        self.assertEqual(workflow["on"]["push"]["branches"], ["main"])
        self.assertNotIn("inputs", workflow)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "scripts/config/harbor-images.json"
            catalog.parent.mkdir(parents=True)
            (root / "scripts/ci").mkdir()
            shutil.copyfile(ROOT / "scripts/ci/harbor-mirror-batches.jq",
                            root / "scripts/ci/harbor-mirror-batches.jq")
            output = root / "outputs"
            for count, expected in ((0, None), (1, [0]), (7, [0]), (8, [0, 1]),
                                    (14, [0, 1]), (15, [0, 1, 2]), (222, list(range(32))),
                                    (1000, list(range(143))), (1001, None)):
                output.unlink(missing_ok=True)
                catalog.write_text(json.dumps({"images": [None] * count}))
                result = subprocess.run(["bash", "-c", plan["run"]], cwd=root,
                                        env={**os.environ, "GITHUB_EVENT_NAME": "schedule",
                                             "GITHUB_SHA": "0" * 40, "GITHUB_STEP_SUMMARY": str(root / "plan"),
                                             "GITHUB_OUTPUT": str(output)})
                if expected is None:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(result.returncode, 0)
                    rows = dict(line.split("=", 1) for line in output.read_text().splitlines())
                    self.assertEqual(json.loads(rows["batches"]), expected)
                    self.assertEqual(json.loads(rows["indexes"]), list(range(count)))
                    self.assertEqual(rows["scope"], "full")


class TailnetMirrorWorkflow(unittest.TestCase):
    def workflow(self):
        path = ROOT / ".github/workflows/harbor-mirror.yml"
        return path, json.loads(subprocess.check_output(["yq", "-o=json", ".", str(path)], text=True))

    def test_production_only_native_oidc_tailnet_wiring(self):
        path, workflow = self.workflow()
        self.assertEqual(set(workflow["on"]), {"push", "schedule"})
        self.assertEqual(workflow["on"]["push"]["branches"], ["main"])
        self.assertEqual(workflow["on"]["schedule"], [{"cron": "23 7 * * 0"}])
        job = workflow["jobs"]["mirror"]
        self.assertEqual(job["environment"]["name"], "homelab-production")
        self.assertEqual(job["permissions"]["id-token"], "write")
        steps = {step["name"]: step for step in job["steps"]}
        join = steps["Join Production Tailnet"]
        self.assertEqual(join["uses"], "tailscale/github-action@d1b6cd204f8dceda5b3eaad7f1f767be390056cd")
        self.assertEqual(join["with"], {
            "oauth-client-id": "${{ secrets.TS_OIDC_CLIENT_ID }}",
            "audience": "https://github.com/Stuhlmuller/homelab/tailscale/apply",
            "tags": "tag:homelab-ci-apply",
            "version": "1.102.3",
            "sha256sum": "36ddd9b51be57ffc2990cf76323cfa13643bfbb1b8a969f6183fa164741cdef5",
            "use-cache": "false",
            "log-mode": "quiet",
            "args": "--accept-dns=false",
        })
        self.assertNotIn("TAILSCALE_AUTH_KEY", path.read_text())
        # github-action v4.2.0 supplies --accept-routes. A second value breaks enrollment.
        self.assertNotIn("--accept-routes", join["with"]["args"])
        verify = steps["Verify Production Tailnet Enrollment"]["run"]
        commands = [line.strip() for line in verify.splitlines()
                    if line.strip() and not line.strip().startswith("#")]
        self.assertEqual(commands[:2], [
            "set -euo pipefail", "sudo tailscale set --accept-routes=false --accept-dns=true"])
        self.assertEqual(commands[2], (
            "sudo tailscale debug prefs | jq -e '.RouteAll == false and .CorpDNS == true "
            'and (.ExitNodeID // "") == "" and (.ExitNodeIP // "") == ""'
            "' >/dev/null"))
        self.assertIn(".Enabled == false or .NodeKeySigned == true", commands[3])
        names = list(steps)
        self.assertEqual(names.index("Verify Production Tailnet Enrollment"),
                         names.index("Join Production Tailnet") + 1)
        self.assertLess(names.index("Verify Production Tailnet Enrollment"),
                        names.index("Configure AWS Credentials"))
        self.assertIn('.Self.Tags == ["tag:homelab-ci-apply"]', steps["Verify Production Tailnet Enrollment"]["run"])
        leave = steps["Leave Production Tailnet"]
        self.assertEqual(leave["if"], "always() && steps.join.outcome != 'skipped'")
        self.assertEqual(leave["run"].strip(), "set -euo pipefail\nsudo tailscale logout >/dev/null 2>&1")
        self.assertNotIn("OCTELIUM", path.read_text())

    def test_native_oidc_join_is_after_source_guard_and_logout_always_runs(self):
        _, workflow = self.workflow()
        job = workflow["jobs"]["mirror"]
        steps = job["steps"]
        names = [step["name"] for step in steps]
        self.assertLess(names.index("Verify Publication Source Before Credentials"),
                        names.index("Join Production Tailnet"))
        self.assertLess(names.index("Join Production Tailnet"),
                        names.index("Verify Production Tailnet Enrollment"))
        self.assertLess(names.index("Verify Production Tailnet Enrollment"),
                        names.index("Configure AWS Credentials"))
        self.assertLess(names.index("Configure AWS Credentials"),
                        names.index("Verify Existing Fixed Digests In Harbor"))
        leave = next(step for step in steps if step["name"] == "Leave Production Tailnet")
        self.assertEqual(leave["if"], "always() && steps.join.outcome != 'skipped'")
        self.assertNotIn("env", leave)


class MirrorWorkflowStatusPin(unittest.TestCase):

    def test_safe_status_requires_current_reviewed_publisher(self):
        digest = hashlib.sha256((ROOT / "scripts/ci/harbor-publish.sh").read_bytes()).hexdigest()
        workflow = (ROOT / ".github/workflows/harbor-mirror.yml").read_text()
        self.assertIn(
            f"sha256sum --check --status <<<'{digest}  scripts/ci/harbor-publish.sh'",
            workflow,
        )
        for name in ("policy/workflows.rego", "policy/workflows_test.rego"):
            self.assertIn(digest, (ROOT / name).read_text())


class PublicationSourceFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="publication-source-")
        self.addCleanup(temporary.cleanup)
        self.main = Path(temporary.name) / "main"
        self.main.mkdir()
        self.checkout = self.main.with_name("checkout")
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
        self.git(self.main, "init", "--initial-branch=main")

    def check_out(self, workflow):
        self.sha = self.git(self.main, "rev-parse", "HEAD").strip()
        self.git(self.main.parent, "clone", "--depth=1", self.main.as_uri(), str(self.checkout))
        self.git(self.checkout, "config", f"url.{self.main.as_uri()}.insteadOf",
                 "https://github.com/Stuhlmuller/homelab.git")
        self.env.update(GITHUB_ACTIONS="true", GITHUB_REPOSITORY="Stuhlmuller/homelab",
                        GITHUB_REF="refs/heads/main", GITHUB_SHA=self.sha,
                        GITHUB_EVENT_NAME="push",
                        GITHUB_WORKFLOW_REF=f"Stuhlmuller/homelab/.github/workflows/{workflow}@refs/heads/main")

    def git(self, cwd, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=cwd, env=self.env, stderr=subprocess.PIPE, text=True,
        )

    def commit(self, path, contents):
        target = self.main / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents)
        self.git(self.main, "add", "--", path)
        self.git(self.main, "commit", "-m", "update " + path)

class HarborPublicationSource(PublicationSourceFixture):
    def setUp(self):
        super().setUp()
        for entry in (
            ".github/workflows/harbor-mirror.yml", ".checkov.yaml", ".github/actions/setup-ci/action.yml",
            ".github/actions/setup-ci/install.sh", ".github/actions/setup-ci/mise.toml", ".github/actions/setup-ci/mise.lock",
            "scripts/ci/harbor-publication-source.sh", "scripts/ci/harbor-publish.sh",
            "scripts/ci/harbor-mirror-batches.jq",
            "scripts/ci/harbor-publish-test.py", "scripts/ci/install-kubeconfig.sh",
            "scripts/ci/harbor-encrypt-diagnostic.py", "scripts/ci/offline-validation.sh",
            "scripts/ci/xerj-mcp-wrapper.sh",
            "scripts/ci/static-checks.sh", "scripts/ci/offline-checks.sh",
            "scripts/config/harbor-images.json",
            "scripts/config/harbor-n8n-images.json", "scripts/config/harbor-image-updater-canary.json",
            "policy/workflows.rego",
        ):
            target = self.main / entry
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("reviewed input\n")
        self.git(self.main, "add", "--all")
        self.git(self.main, "commit", "-m", "reviewed publication inputs")
        self.check_out("harbor-mirror.yml")

    def verify(self, scope="n8n"):
        return subprocess.run(["bash", str(ROOT / "scripts/ci/harbor-publication-source.sh"), scope],
                              cwd=self.checkout, env=self.env, capture_output=True, text=True, timeout=10)

    def test_unchanged_inputs_allow_ancestor_without_moving_shallow_checkout(self):
        self.assertEqual(self.git(self.checkout, "rev-parse", "--is-shallow-repository").strip(), "true")
        self.assertEqual(self.verify().returncode, 0)
        self.commit("openwiki/apps/unrelated.md", "unrelated documentation")
        self.commit("openwiki/workloads/guide.md", "unrelated documentation")
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.checkout, "rev-parse", "HEAD").strip(), self.sha)
        self.assertEqual(self.verify("all").returncode, 0)

    def test_read_only_ancestor_accepts_unrelated_commits_but_never_changes_write_authority(self):
        for path in ("clusters/homelab/apps/cert-manager/networkpolicy.yaml",
                     "IaC/homelab/us-west-2/apps/n8n/stack.hcl", "scripts/ci/network-policy-peers-test.py"):
            self.commit(path, "unrelated deployment")
        self.assertEqual(self.verify("verify").returncode, 0)
        self.assertNotEqual(self.verify("all").returncode, 0)
        self.assertNotEqual(self.verify("n8n").returncode, 0)
        self.commit("scripts/ci/harbor-mirror-scope.py", "planner")
        self.assertNotEqual(self.verify("verify").returncode, 0)

    def test_exporter_and_separate_publication_inputs_do_not_supersede_catalog_pulls(self):
        from fnmatch import fnmatchcase
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml")], text=True))
        filters = workflow["on"]["push"]["paths"]
        for path in ("clusters/homelab/apps/harbor/vulnerability-exporter.yaml",
                     "openwiki/operations/harbor-oci.md",
                     "projects/harbor-vulnerability-exporter/vulnerability-exporter.py",
                     "scripts/ci/harbor-vulnerability-exporter-test.py",
                     "scripts/ci/harbor-chart-publish.py", "scripts/config/harbor-n8n-images.json",
                     "policy/kubernetes.rego", "scripts/ci/harbor-scan-health-check.py"):
            self.assertFalse(any(fnmatchcase(path, pattern) for pattern in filters), path)
            self.commit(path, "outside read-only catalog verification")
        self.assertEqual(self.verify("verify").returncode, 0)
        self.assertNotEqual(self.verify("all").returncode, 0)
        self.assertNotEqual(self.verify("n8n").returncode, 0)

    def test_every_workflow_path_filter_is_bound_to_verification(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml")], text=True))
        for pattern in workflow["on"]["push"]["paths"]:
            path = pattern.replace("**", "subdir/input").replace("*", "change")
            with self.subTest(pattern=pattern):
                self.commit(path, "changed")
                self.assertNotEqual(self.verify("verify").returncode, 0)
                self.git(self.main, "reset", "--hard", self.sha)

    def test_verification_invalidates_each_trust_input_even_when_reverted(self):
        for path in (".github/workflows/harbor-mirror.yml", ".github/actions/setup-ci/install.sh",
                     "scripts/ci/harbor-publish.sh", "scripts/ci/harbor-publication-source.sh",
                     "scripts/config/harbor-images.json", "policy/workflows.rego",
                     "scripts/ci/harbor-mirror-batches.jq", "scripts/ci/offline-checks.sh",
                     "scripts/ci/tailscale-access-check.py", "scripts/ci/nix-checks.sh",
                     "scripts/ci/harbor-encrypt-diagnostic.py", "scripts/talos-harbor-mirrors.py",
                     ".checkov.yaml", "flake.nix", "flake.lock", "nix/tools.nix"):
            with self.subTest(path=path):
                self.commit(path, "changed verification input")
                self.git(self.main, "revert", "--no-edit", "HEAD")
                self.assertNotEqual(self.verify("verify").returncode, 0)
                self.git(self.main, "reset", "--hard", self.sha)

    def test_superseded_plan_rejects_changes_during_validation(self):
        self.assertEqual(self.verify("all").returncode, 0)
        self.commit("IaC/homelab/us-west-2/apps/n8n/stack.hcl", "changed since checkout")
        result = self.verify("all")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("publication inputs changed", result.stderr)

    def test_changed_publisher_policy_or_catalog_requires_redispatch(self):
        for path in (".github/workflows/harbor-mirror.yml", "scripts/ci/harbor-publication-source.sh",
                     "scripts/ci/harbor-publish.sh", "scripts/ci/harbor-mirror-batches.jq",
                     "scripts/ci/install-kubeconfig.sh",
                     "scripts/ci/xerj-mcp-wrapper.sh", ".github/actions/setup-ci/mise.toml",
                     ".github/actions/setup-ci/mise.lock", ".github/actions/setup-ci/action.yml",
                     ".github/actions/setup-ci/install.sh", "policy/workflows.rego",
                     "scripts/config/harbor-images.json", "scripts/config/harbor-n8n-images.json"):
            with self.subTest(path=path):
                self.commit(path, "updated publication input")
                result = self.verify()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("publication inputs changed", result.stderr)
                self.git(self.main, "reset", "--hard", self.sha)

    def test_unclassified_input_and_rewritten_main_fail_closed(self):
        self.commit("unknown-input", "unclassified change")
        self.assertIn("publication inputs changed", self.verify("homepage").stderr)
        self.git(self.main, "checkout", "--orphan", "rewritten")
        self.commit("README.md", "new branch")
        self.git(self.main, "branch", "-M", "main")
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no longer a proven ancestor", result.stderr)

    def test_core_and_nofx_share_closed_classification(self):
        for scope, workflow, independent in (
            ("core", "harbor-core-images.yml", "builds/nofx/fixture"),
            ("nofx", "nofx-images.yml", "builds/harbor-core/fixture"),
        ):
            with self.subTest(scope=scope):
                self.env["GITHUB_WORKFLOW_REF"] = f"Stuhlmuller/homelab/.github/workflows/{workflow}@refs/heads/main"
                self.git(self.main, "reset", "--hard", self.sha)
                self.commit(independent, "independent recipe")
                self.assertEqual(self.verify(scope).returncode, 0)
                self.commit(".github/actions/setup-ci/mise.lock", "changed toolchain")
                self.assertNotEqual(self.verify(scope).returncode, 0)
                self.git(self.main, "revert", "--no-edit", "HEAD")
                self.assertNotEqual(self.verify(scope).returncode, 0)

    def test_rename_delete_and_type_change_are_not_inert(self):
        path = "README.md"
        self.commit(path, "reviewed documentation")
        self.git(self.checkout, "fetch", "--unshallow", "origin", "main")
        self.git(self.checkout, "checkout", "--detach", "FETCH_HEAD")
        self.env["GITHUB_SHA"] = self.git(self.main, "rev-parse", "HEAD").strip()
        for operation in ("rename", "delete", "type", "mode"):
            with self.subTest(operation=operation):
                self.git(self.main, "reset", "--hard", self.env["GITHUB_SHA"])
                target = self.main / path
                if operation == "rename":
                    target.rename(self.main / "RENAMED.md")
                elif operation == "delete":
                    target.unlink()
                elif operation == "type":
                    target.unlink()
                    target.symlink_to("other.md")
                else:
                    target.chmod(0o755)
                self.git(self.main, "add", "--all")
                self.git(self.main, "commit", "-m", operation)
                self.assertIn("publication inputs changed", self.verify().stderr)

    def test_canary_and_protected_main_identity_remain_exact(self):
        self.assertEqual(self.verify("image-updater-canary").returncode, 0)
        self.commit("README.md", "unrelated change")
        self.assertIn("mutable canary requires the exact current main commit",
                      self.verify("image-updater-canary").stderr)
        for key, wrong in (
            ("GITHUB_EVENT_NAME", "workflow_dispatch"),
            ("GITHUB_REF", "refs/heads/other"),
            ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main"),
        ):
            with self.subTest(key=key):
                original = self.env[key]
                self.env[key] = wrong
                self.assertIn("Invalid Harbor protected-main publication context", self.verify().stderr)
                self.env[key] = original
        self.assertEqual(self.verify("unknown").returncode, 2)
        self.git(self.checkout, "commit", "--allow-empty", "-m", "incorrect checkout")
        self.assertIn("checkout differs from the protected-main event commit", self.verify().stderr)

    def test_protected_push_and_schedule_require_exact_main_workflow_context(self):
        self.env.pop("EXPECTED_SHA", None)
        for event in ("push", "schedule"):
            with self.subTest(event=event):
                self.env["GITHUB_EVENT_NAME"] = event
                result = self.verify("all")
                self.assertEqual(result.returncode, 0, result.stderr)
        for key, bad_value in (
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_EVENT_NAME", "workflow_dispatch"),
            ("GITHUB_REF", "refs/heads/other"),
            ("GITHUB_REPOSITORY", "fork/homelab"),
            ("GITHUB_WORKFLOW_REF", "Stuhlmuller/homelab/.github/workflows/other.yml@refs/heads/main"),
            ("GITHUB_SHA", "not-a-commit"),
        ):
            with self.subTest(key=key):
                original = self.env[key]
                self.env["GITHUB_EVENT_NAME"] = "push"
                self.env[key] = bad_value
                self.assertIn("Invalid Harbor protected-main publication context", self.verify("all").stderr)
                self.env[key] = original


class ProtectedMainMirrorWorkflow(unittest.TestCase):
    def test_catalog_source_checked_before_setup_and_again_before_fanout(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml"),
        ], text=True))
        job = workflow["jobs"]["static-policy"]
        self.assertEqual(job["permissions"], {"contents": "read"})
        steps = job["steps"]
        names = [step["name"] for step in steps]
        checks = [i for i, step in enumerate(steps)
                  if step.get("run") == "bash scripts/ci/harbor-publication-source.sh verify"]
        self.assertEqual(checks, [names.index("Check Out Repository") + 1,
                                  names.index("Select Reviewed Publication Batches") - 1])
        self.assertLess(checks[0], names.index("Set Up CI Tools"))
        self.assertLess(names.index("Run Static Checks"), checks[1])
        for i in checks:
            self.assertEqual(set(steps[i]), {"name", "run"})


    def test_full_catalog_runs_on_reviewed_main_push_and_schedule(self):
        workflow = json.loads(subprocess.check_output([
            "yq", "-o=json", ".", str(ROOT / ".github/workflows/harbor-mirror.yml"),
        ], text=True))
        self.assertEqual(workflow["on"]["push"]["branches"], ["main"])
        self.assertIn("schedule", workflow["on"])
        self.assertEqual(workflow["on"]["schedule"], [{"cron": "23 7 * * 0"}])
        steps = workflow["jobs"]["static-policy"]["steps"]
        guard = next(step for step in steps if step["name"] == "Verify Protected Main Trigger")
        self.assertIn('[[ "$GITHUB_EVENT_NAME" == push || "$GITHUB_EVENT_NAME" == schedule ]]', guard["run"])
        self.assertIn('test "$GITHUB_REF" = refs/heads/main', guard["run"])
        self.assertIn('[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]'.replace('\\"', '"'), guard["run"])
        self.assertEqual(workflow["jobs"]["mirror"]["environment"]["name"], "homelab-production")
        self.assertEqual(workflow["jobs"]["mirror"]["permissions"], {"contents": "read", "id-token": "write"})


if __name__ == "__main__":
    unittest.main()
