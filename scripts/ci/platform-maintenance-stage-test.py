#!/usr/bin/env python3
"""Fail-closed tests for the staged protected platform entry point."""

import base64
import hashlib
import ipaddress
import json
import os
import runpy
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "scripts/ci/platform-maintenance-stage.sh"
CONFIG = ROOT / "scripts/config/platform-maintenance.json"
SHA = "a" * 40


class PlatformStageTests(unittest.TestCase):
    def test_offline_validation_reuse_is_bound_to_main_push_job_and_attempt(self):
        verifier = ROOT / "scripts/ci/reuse-main-offline-validation.sh"
        dispatch_checks = subprocess.check_output([
            "yq", "-r", '.jobs.validate.steps[] | select(.name == "Run Static Checks") | .run',
            ROOT / ".github/workflows/deployment-checks.yml",
        ], text=True)
        repo = "Stuhlmuller/homelab"
        run = {"id": 123, "run_attempt": 2, "repository": {"full_name": repo},
               "head_repository": {"full_name": repo}, "head_sha": SHA,
               "head_branch": "main", "event": "push", "path": ".github/workflows/validate.yml",
               "status": "completed", "conclusion": "success"}
        step = {"name": "Verify Offline Checks", "status": "completed", "conclusion": "success"}
        job = {"name": "repo", "run_id": 123, "head_sha": SHA,
               "status": "completed", "conclusion": "success", "steps": [step]}
        cases = (
            ("success", {}, {}, 0, True),
            ("wrong head", {"head_sha": "b" * 40}, {}, 0, False),
            ("PR run", {"event": "pull_request"}, {}, 0, False),
            ("wrong branch", {"head_branch": "feature"}, {}, 0, False),
            ("fork run", {"head_repository": {"full_name": "fork/homelab"}}, {}, 0, False),
            ("wrong workflow", {"path": ".github/workflows/elsewhere.yml"}, {}, 0, False),
            ("failed run", {"conclusion": "failure"}, {}, 0, False),
            ("wrong job run", {}, {"run_id": 222}, 0, False),
            ("wrong job head", {}, {"head_sha": "b" * 40}, 0, False),
            ("missing step", {}, {"steps": []}, 0, False),
            ("skipped step", {}, {"steps": [dict(step, conclusion="skipped")]}, 0, False),
            ("no run", None, {}, 0, False),
            ("failed step", {}, {"steps": [dict(step, conclusion="failure")]}, 0, False),
            ("API error", {}, {}, 1, False),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            gh = path / "gh"
            gh.write_text(
                '#!/bin/sh\n'
                'case "$*" in\n'
                '  *"/actions/workflows/validate.yml/runs "*) cat "$RUN_JSON"; exit "$RUN_EXIT";;\n'
                '  *"/actions/runs/123/attempts/2/jobs?per_page=100") cat "$JOBS_JSON";;\n'
                '  *) exit 2;;\n'
                'esac\n'
            )
            gh.chmod(0o700)
            fixture_scripts = path / "scripts/ci"
            fixture_scripts.mkdir(parents=True)
            shutil.copy(verifier, fixture_scripts / verifier.name)
            static_checks = fixture_scripts / "static-checks.sh"
            static_checks.write_text(
                '#!/bin/bash\ntest -z "${GH_TOKEN+x}" || exit 99\n'
                'printf "%s\\n" "$@" >"$STATIC_ARGS"\n'
            )
            args = path / "static-args"
            runs, jobs = path / "runs.json", path / "jobs.json"
            for name, run_override, job_override, api_exit, valid in cases:
                with self.subTest(case=name):
                    runs.write_text(json.dumps({"workflow_runs": [] if run_override is None else [run | run_override]}))
                    jobs.write_text(json.dumps({"jobs": [job | job_override]}))
                    env = dict(os.environ, PATH=f"{path}:{os.environ['PATH']}",
                               GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main",
                               GITHUB_REPOSITORY=repo, GITHUB_SHA=SHA,
                               RUN_JSON=str(runs), JOBS_JSON=str(jobs), RUN_EXIT=str(api_exit))
                    result = subprocess.run(["bash", str(verifier)], env=env,
                                            capture_output=True, text=True, timeout=5)
                    self.assertEqual(result.returncode == 0, valid, result.stderr)
                    self.assertEqual("/actions/runs/123/attempts/2" in result.stdout, valid)
                    for eligible in ("true", "false"):
                        with self.subTest(reuse=eligible):
                            args.unlink(missing_ok=True)
                            subprocess.run(["bash", "-euc", dispatch_checks], cwd=path,
                                           env=dict(env, REUSE_MAIN_OFFLINE=eligible,
                                                    GH_TOKEN="fixture", STATIC_ARGS=str(args)),
                                           check=True, capture_output=True, timeout=5)
                            expected = []
                            if valid and eligible == "true":
                                expected.append("--offline-verified")
                            self.assertEqual(args.read_text().split(), expected)

    def run_stage(self, stage, canary_node=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            config = json.loads(CONFIG.read_text())
            config["activationEnabled"] = False
            config["canary"]["node"] = canary_node
            fixture = path / "scripts/config/platform-maintenance.json"
            fixture.parent.mkdir(parents=True)
            fixture.write_text(json.dumps(config))
            bin_dir = path / "bin"
            bin_dir.mkdir()
            (bin_dir / "gh").write_text(f"#!/bin/sh\nprintf '%s\\n' {SHA}\n")
            (bin_dir / "gh").chmod(0o700)
            marker = path / "external-command"
            for name in ("terragrunt", "aws", "talosctl", "kubectl", "octelium"):
                executable = bin_dir / name
                executable.write_text(f"#!/bin/sh\ntouch '{marker}'\nexit 99\n")
                executable.chmod(0o700)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main",
                       GITHUB_SHA=SHA, EXPECTED_SHA=SHA, GITHUB_RUN_ID="123",
                       RUN_STAGE=stage)
            result = subprocess.run(["bash", str(STAGE)], cwd=path, env=env,
                                    capture_output=True, text=True, timeout=10)
            return result, marker.exists()

    def test_unknown_stage_is_rejected_before_external_access(self):
        result, external = self.run_stage("talos-9.9.9")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(external)

    def test_disabled_config_blocks_all_mutating_stages(self):
        for stage in ("canary-admit", "canary-release", "qualify",
                      "ownership-capture", "ownership-approve", "owned-cleanup",
                      "talos-1.11.6",
                      "talos-1.12.12", "talos-1.13.11", "talos-1.14.4",
                      "kubernetes-1.35.9"):
            with self.subTest(stage=stage):
                result, external = self.run_stage(stage)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(external)

    def test_canary_with_reviewed_node_reaches_protected_entry_even_before_activation(self):
        for stage in ("canary-admit", "canary-release"):
            with self.subTest(stage=stage):
                result, external = self.run_stage(stage, "zimaboard-1")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(external)

    def test_protected_cilium_workflow_enforces_the_reviewed_merge(self):
        workflow = ROOT / ".github/workflows/cilium-migration-check.yml"
        command = ["conftest", "test", "--policy", "policy", "--no-color"]
        subprocess.run([*command, workflow], cwd=ROOT, check=True, capture_output=True, text=True)

        source = workflow.read_text()
        cases = (
            ("unprotected event", "github.event_name == 'push' && github.repository", "github.event_name == 'pull_request' && github.repository"),
            ("unrequested run", "contains(github.event.head_commit.message, '[cilium-preflight]')", "true"),
            ("shared Talos credential", "secrets.CILIUM_TALOSCONFIG_B64", "secrets.OCE_TALOSCONFIG_B64"),
            ("missing source checks", "needs: preflight-checks", "needs: []"),
            ("mutable stage", "RUN_STAGE: cilium-route-preflight", "RUN_STAGE: cilium-evacuate-worker"),
            ("wrong Tailnet identity", "--advertise-tags=tag:homelab-ci-apply", "--advertise-tags=tag:homelab-ci-plan"),
            ("unscoped subnet routes", "--accept-dns=false --accept-routes=false",
             "--accept-dns=false --accept-routes=true"),
        )
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / workflow.name
            for label, before, after in cases:
                with self.subTest(case=label):
                    self.assertIn(before, source)
                    candidate.write_text(source.replace(before, after))
                    result = subprocess.run([*command, candidate], cwd=ROOT, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("Cilium route preflight requires the exact reviewed", result.stdout)

    def test_cilium_join_passes_one_route_setting_to_the_client(self):
        workflow = ROOT / ".github/workflows/cilium-migration-check.yml"
        join = subprocess.check_output([
            "yq", "-er", '.jobs.route-preflight.steps[] | select(.name == "Join Tailnet for Protected Route Preflight") | .run',
            workflow,
        ], text=True)
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "args"
            env = dict(os.environ, TRACE=str(trace), TS_OIDC_CLIENT_ID="test-client",
                       ACTIONS_ID_TOKEN_REQUEST_URL="test-url", ACTIONS_ID_TOKEN_REQUEST_TOKEN="test-token",
                       GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="2")
            subprocess.run(["bash", "-c", 'sudo() { printf "%s\\n" "$@" >"$TRACE"; }\n' + join],
                           env=env, check=True)
            args = trace.read_text().splitlines()
        self.assertEqual(args[:3], ["--preserve-env=ACTIONS_ID_TOKEN_REQUEST_URL,ACTIONS_ID_TOKEN_REQUEST_TOKEN",
                                    "/usr/local/bin/tailscale", "up"])
        self.assertEqual([arg for arg in args if arg.startswith("--accept-routes")], ["--accept-routes=false"])
        self.assertIn("--accept-dns=false", args)
        self.assertIn("--client-id=test-client?preauthorized=true&ephemeral=true", args)
        self.assertIn("--audience=https://github.com/Stuhlmuller/homelab/tailscale/apply", args)
        self.assertNotIn("test-token", " ".join(args))

    def test_protected_route_step_checks_the_current_stage_before_execution(self):
        step = subprocess.check_output([
            "yq", "-r", '.jobs[].steps[] | select(.name == "Run Reviewed Route Preflight") | .run',
            ROOT / ".github/workflows/cilium-migration-check.yml",
        ], text=True)
        digest = hashlib.sha256(STAGE.read_bytes()).hexdigest()
        path = STAGE.relative_to(ROOT)
        commands = [line.strip() for line in step.splitlines()]
        launch = f"bash {path}"
        self.assertEqual(commands.count(launch), 1)
        self.assertEqual(commands[commands.index(launch) - 1],
                         f"sha256sum --check --status <<<'{digest}  {path}'")

    def test_cilium_route_preflight_reaches_read_only_entry_before_activation(self):
        result, external = self.run_stage("cilium-route-preflight")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(external)
        body = STAGE.read_text().split("  cilium-route-preflight)\n", 1)[1].split("    ;;", 1)[0]
        helper = STAGE.read_text().split("read_talos_routes() {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn('read_talos_routes "$node" "$address"', body)
        self.assertIn("get routes -o json", helper)
        self.assertIn("cilium-route-preflight.py", body)
        self.assertIn('endpoint="$(jq -er .expectedStart.nodes.acer.address "$config")"', body)
        self.assertNotIn("protectedTalosEndpoint", body)
        self.assertNotRegex(body + helper, r"kubectl\s+(apply|patch|delete|drain)|talosctl.*(reboot|apply-config)")

    def cilium_source_fixture(self):
        render = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["reviewed_sources"]
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        apps = Path("homelab/us-west-2/apps")
        files = [Path(name) for name in ("root.hcl", "kubernetes-provider.hcl", "stack-defaults.hcl",
                                          "homelab/account.hcl", "homelab/us-west-2/region.hcl")]
        files.extend(apps / name / file for name in ("platform-dns", "platform-cilium")
                     for file in ("stack.hcl", "terragrunt.stack.hcl"))
        for path in files:
            target = root / "IaC" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "IaC" / path, target)
        unit = Path("IaC/terragrunt-catalog/units/live/argocd-app")
        shutil.copytree(ROOT / unit, root / unit)
        return root, apps, render

    def test_pilot_sources_render_without_preexisting_generated_units(self):
        root, apps, render = self.cilium_source_fixture()
        chart, values = render(root)
        self.assertEqual((chart["repoURL"], chart["chart"]), ("harbor.stinkyboi.com/mirror/helm", "cilium"))
        self.assertRegex(chart["targetRevision"], r"^[0-9]+[.][0-9]+[.][0-9]+$")
        self.assertEqual(chart["helm"]["valueFiles"], [
            f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
            for name in ("migration", "homelab", "steady", "kube-proxy-replacement",
                         "policy-audit", "policy-enforcement")])
        self.assertEqual(values["targetRevision"], "main")
        self.assertTrue((root / "IaC" / apps / "platform-dns/argocd/terragrunt.hcl").is_file())
        # Preserve clean generation of the original pilot contract after
        # the current registration advances to a different manual stage.
        pilot = root / "IaC" / apps / "platform-cilium/stack.hcl"
        pilot.write_text("".join(
            line.replace("values-steady.yaml", "values-agentbox.yaml")
            .replace("harbor.stinkyboi.com/mirror/helm", "https://helm.cilium.io")
            for line in pilot.read_text().splitlines(keepends=True)
            if not any(f"values-{name}.yaml" in line
                       for name in ("kube-proxy-replacement", "policy-audit", "policy-enforcement"))))
        pilot_chart, pilot_values = render(root)
        self.assertEqual(pilot_chart["repoURL"], "https://helm.cilium.io")
        self.assertEqual(pilot_chart["helm"]["valueFiles"], [
            f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
            for name in ("migration", "homelab", "agentbox")])
        self.assertEqual(pilot_values, values)

    def test_pilot_route_receipt_requires_manual_current_enforcing_pilot(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_pilot_config"]
        chart = {"repoURL": "https://helm.cilium.io", "chart": "cilium", "targetRevision": "1.20.5",
                 "helm": {"releaseName": "cilium", "valueFiles": [
                     f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                     for name in ("migration", "homelab", "agentbox")]}}
        values = {"repoURL": "https://github.com/Stuhlmuller/homelab.git", "ref": "values", "targetRevision": "main"}
        app = {"spec": {"sources": [chart, values], "syncPolicy": {"automated": {"enabled": False}}},
               "status": {"sync": {"status": "Synced", "revisions": ["1.20.5", SHA]},
                          "operationState": {"phase": "Succeeded"}, "health": {"status": "Healthy"}}}
        config = {"data": {"routing-mode": "native", "cni-chaining-mode": "generic-veth",
                           "custom-cni-conf": "true", "enable-policy": "always",
                           "cluster-pool-ipv4-cidr": "10.245.0.0/16", "cluster-pool-ipv4-mask-size": "24",
                           "tunnel-port": "8473"}}
        declared = json.loads(json.dumps([chart, values]))
        check(app, config, SHA, declared)
        with self.assertRaises(ValueError):
            check(app, config, "b" * 40, declared)
        with mock.patch.dict(chart, targetRevision="1.20.6"), mock.patch.dict(
                app["status"]["sync"], revisions=["1.20.6", SHA]), self.assertRaises(ValueError):
            check(app, config, SHA, declared)
        for target, key, value in ((app["spec"]["syncPolicy"]["automated"], "enabled", True),
                                   (app["status"]["health"], "status", "Degraded"),
                                   (chart["helm"], "parameters", [{"name": "policyEnforcement", "value": "never"}]),
                                   (config["data"], "enable-policy", "never"),
                                   (config["data"], "routing-mode", "tunnel")):
            with self.subTest(key=key), mock.patch.dict(target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared)

    def test_staged_comparison_must_follow_a_real_enforcing_pilot_sync(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_pilot_config"]

        def sources(last):
            files = [f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                     for name in ("migration", "homelab", last)]
            return [{"repoURL": "https://helm.cilium.io", "chart": "cilium", "targetRevision": "1.20.5",
                     "helm": {"releaseName": "cilium", "valueFiles": files}},
                    {"repoURL": "https://github.com/Stuhlmuller/homelab.git", "ref": "values", "targetRevision": "main"}]

        candidate = sources("coexistence")
        destination = {"server": "https://kubernetes.default.svc", "namespace": "kube-system"}
        policy = {"automated": {"enabled": False, "prune": False, "selfHeal": False}, "retry": {"limit": 0}}
        result = {"sources": sources("agentbox"), "revisions": ["1.20.5", "b" * 40]}
        op = {"phase": "Succeeded", "operation": {"sync": {}}, "syncResult": result}
        sync = {"status": "OutOfSync", "revisions": ["1.20.5", SHA],
                "comparedTo": {"sources": sources("coexistence"), "destination": destination}}
        app = {"spec": {"sources": candidate, "syncPolicy": policy, "destination": destination},
               "status": {"sync": sync, "operationState": op, "health": {"status": "Healthy"}}}
        config = {"data": {"routing-mode": "native", "cni-chaining-mode": "generic-veth",
                           "custom-cni-conf": "true", "enable-policy": "always",
                           "cluster-pool-ipv4-cidr": "10.245.0.0/16", "cluster-pool-ipv4-mask-size": "24",
                           "tunnel-port": "8473"}}
        declared = sources("coexistence")
        check(app, config, SHA, declared, staged=True)
        with self.assertRaises(ValueError):
            check(app, config, SHA, declared)
        for target, key, value in (
                (app, "operation", {"sync": {}}), (app["status"], "conditions", [{"type": "ComparisonError"}]),
                (policy["automated"], "enabled", True), (policy["automated"], "prune", True),
                (policy["automated"], "selfHeal", True), (policy["retry"], "limit", 5),
                (sync, "status", "Synced"), (sync, "revisions", ["1.20.5", "b" * 40]),
                (sync["comparedTo"], "sources", sources("agentbox")), (op, "phase", "Running"),
                (op["operation"]["sync"], "dryRun", True), (result, "sources", candidate),
                (result, "revisions", ["1.20.5", "main"]), (result, "revisions", ["other", SHA]),
                (app["status"]["health"], "status", "Degraded"), (config["data"], "enable-policy", "never"),
                (config["data"], "routing-mode", "tunnel"), (candidate[0]["helm"], "parameters", [{}])):
            with self.subTest(key=key), mock.patch.dict(target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared, staged=True)

    def historical_cilium_sources(self):
        # These transitions predate the repository-only move to Harbor.
        # Keep checking their exact source instead of accepting both URLs.
        root, _, render = self.cilium_source_fixture()
        sources = render(root)
        self.assertEqual(sources[0]["repoURL"], "harbor.stinkyboi.com/mirror/helm")
        sources[0]["repoURL"] = "https://helm.cilium.io"
        self.assertTrue(sources[0]["helm"]["valueFiles"].pop().endswith("/values-policy-enforcement.yaml"))
        return sources

    def test_steady_transition_requires_manual_new_sources_over_current_coexistence(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_steady_transition"]

        declared = self.historical_cilium_sources()
        self.assertEqual(declared[0]["helm"]["valueFiles"].pop(),
                         "$values/clusters/homelab/platform/cilium/values-policy-audit.yaml")
        self.assertEqual(declared[0]["helm"]["valueFiles"].pop(),
                         "$values/clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml")
        version = declared[0]["targetRevision"]
        candidate = json.loads(json.dumps(declared))
        previous = json.loads(json.dumps(declared))
        paths = previous[0]["helm"]["valueFiles"]
        paths[-1] = paths[-1].replace("values-steady.yaml", "values-coexistence.yaml")
        destination = {"server": "https://kubernetes.default.svc", "namespace": "kube-system"}
        policy = {"automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": False},
                  "retry": {"backoff": {"duration": "30s", "factor": 2, "maxDuration": "2m"}, "limit": 0},
                  "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"]}
        result = {"sources": previous, "revisions": [version, "b" * 40]}
        operation = {"phase": "Succeeded", "operation": {"sync": {}}, "syncResult": result}
        app = {"metadata": {"name": "platform-cilium", "namespace": "argocd", "labels": {
                    "app.kubernetes.io/managed-by": "terragrunt", "app.kubernetes.io/part-of": "homelab"}},
               "spec": {"sources": candidate, "destination": destination, "syncPolicy": policy},
               "status": {"health": {"status": "Healthy"},
                          "sync": {"status": "OutOfSync", "revisions": [version, SHA],
                                   "comparedTo": {"sources": candidate, "destination": destination}},
                          "operationState": operation}}
        config = {"metadata": {"name": "cilium-config", "namespace": "kube-system", "labels": {},
                               "annotations": {"argocd.argoproj.io/tracking-id":
                                               "platform-cilium:/ConfigMap:kube-system/cilium-config"}},
                  "data": {"routing-mode": "tunnel", "tunnel-protocol": "vxlan",
                           "kube-proxy-replacement": "false", "custom-cni-conf": "true",
                           "enable-policy": "never"}}
        check(app, config, SHA, declared)
        mutations = (
            (candidate[0], "targetRevision", "other"),
            (app["status"]["sync"], "revisions", ["other", SHA]),
            (result, "revisions", ["other", "b" * 40]),
            (result, "revisions", [version, "b" * 40, "extra"]),
            (app["spec"]["syncPolicy"]["automated"], "prune", True),
            (app["status"]["sync"], "status", "Synced"),
            (app["status"]["sync"]["comparedTo"], "sources", previous),
            (result, "sources", candidate),
            (config["data"], "kube-proxy-replacement", "true"),
            (config["metadata"], "annotations", {}),
            (config["data"], "mtu", "1280"),
        )
        for target, key, value in mutations:
            with self.subTest(key=key), mock.patch.dict(target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared)

    def test_replacement_transition_requires_manual_overlay_over_successful_steady(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_steady_transition"]
        declared = self.historical_cilium_sources()
        audit = json.loads(json.dumps(declared))
        self.assertEqual(declared[0]["helm"]["valueFiles"].pop(),
                         "$values/clusters/homelab/platform/cilium/values-policy-audit.yaml")
        steady_declared = json.loads(json.dumps(declared))
        version = declared[0]["targetRevision"]
        paths = [f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                 for name in ("migration", "homelab", "steady")]
        replacement_paths = [*paths, "$values/clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml"]
        self.assertEqual(declared[0]["helm"], {"releaseName": "cilium", "valueFiles": replacement_paths})
        steady_declared[0]["helm"]["valueFiles"] = paths
        values = {"repoURL": "https://github.com/Stuhlmuller/homelab.git",
                  "ref": "values", "targetRevision": "main"}
        policy = {"automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": False},
                  "retry": {"backoff": {"duration": "30s", "factor": 2, "maxDuration": "2m"}, "limit": 0},
                  "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"]}
        destination = {"server": "https://kubernetes.default.svc", "namespace": "kube-system"}
        expected_config = {
            "routing-mode": "tunnel", "tunnel-protocol": "vxlan", "tunnel-port": "8473",
            "kube-proxy-replacement": "false", "custom-cni-conf": "false", "enable-policy": "never",
            "mtu": "1500", "bpf-lb-sock": "false", "cni-exclusive": "false",
            "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
        }

        def fixture():
            candidate = json.loads(json.dumps(declared))
            previous = [json.loads(json.dumps(steady_declared[0])), values]
            result = {"sources": previous, "revisions": [version, "b" * 40]}
            operation = {"phase": "Succeeded", "operation": {"sync": {}}, "syncResult": result}
            app = {"metadata": {"name": "platform-cilium", "namespace": "argocd", "labels": {
                        "app.kubernetes.io/managed-by": "terragrunt", "app.kubernetes.io/part-of": "homelab"}},
                   "spec": {"sources": candidate, "destination": destination, "syncPolicy": json.loads(json.dumps(policy))},
                   "status": {"health": {"status": "Healthy"},
                              "sync": {"status": "OutOfSync", "revisions": [version, SHA],
                                       "comparedTo": {"sources": candidate, "destination": destination}},
                              "operationState": operation}}
            config = {"metadata": {"name": "cilium-config", "namespace": "kube-system", "labels": {},
                                   "annotations": {"argocd.argoproj.io/tracking-id":
                                                   "platform-cilium:/ConfigMap:kube-system/cilium-config"}},
                      "data": dict(expected_config)}
            return app, config, candidate, previous[0], result

        app, config, _, _, _ = fixture()
        check(app, config, SHA, declared, stage="replacement")

        def audit_fixture():
            app, config, _, _, result = fixture()
            app["spec"]["sources"] = app["status"]["sync"]["comparedTo"]["sources"] = audit
            result["sources"] = json.loads(json.dumps(declared))
            config["data"].update({
                "kube-proxy-replacement": "true", "bpf-lb-sock": "true",
                "bpf-lb-sock-hostns-only": "true", "devices": "enp2s0+",
                "enable-k8s-networkpolicy": "true", "bpf-events-policy-verdict-enabled": "true",
            })
            return app, config

        app, config = audit_fixture()
        check(app, config, SHA, audit, stage="audit")
        for key, value in (("enable-policy", "default"), ("policy-audit-mode", "true"),
                           ("kube-proxy-replacement", "false"), ("bpf-lb-sock-hostns-only", "false"),
                           ("devices", "eth0"), ("enable-k8s-networkpolicy", "false"),
                           ("bpf-events-policy-verdict-enabled", "false")):
            with self.subTest(key=key), mock.patch.dict(config["data"], {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, audit, stage="audit")
        with self.assertRaises(ValueError):
            app["status"]["operationState"]["syncResult"]["sources"] = steady_declared
            check(app, config, SHA, audit, stage="audit")

        app, config = audit_fixture()
        app["status"]["operationState"]["syncResult"]["sources"] = json.loads(json.dumps(audit))
        config["data"].update({"enable-policy": "default", "policy-audit-mode": "true",
                               "enable-node-selector-labels": "false"})
        check(app, config, SHA, audit, stage="nodes")
        for key, value in (("enable-policy", "never"), ("policy-audit-mode", "false"),
                           ("enable-node-selector-labels", "true"), ("node-labels", "k8s:other"),
                           ("kube-proxy-replacement", "false")):
            with self.subTest(key=key), mock.patch.dict(config["data"], {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, audit, stage="nodes")
        app["status"]["operationState"]["syncResult"]["sources"] = declared
        with self.assertRaises(ValueError):
            check(app, config, SHA, audit, stage="nodes")

        cases = (
            (lambda app, config, candidate, previous, result: candidate[0]["helm"]["valueFiles"].reverse()),
            (lambda app, config, candidate, previous, result: previous["helm"]["valueFiles"].__setitem__(
                -1, paths[-1].replace("steady", "coexistence"))),
            (lambda app, config, candidate, previous, result: app["status"]["sync"].update({"status": "Synced"})),
            (lambda app, config, candidate, previous, result:
             app["spec"]["syncPolicy"]["automated"].update({"enabled": True})),
            (lambda app, config, candidate, previous, result: result["revisions"].__setitem__(1, "stale")),
            (lambda app, config, candidate, previous, result:
             config["data"].update({"kube-proxy-replacement": "true"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"mtu": "1280"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"bpf-lb-sock": "true"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"custom-cni-conf": "true"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"cni-exclusive": "true"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"cni-chaining-mode": "none"})),
            (lambda app, config, candidate, previous, result: config["data"].update({"bpf-lb-sock-hostns-only": "true"})),
            (lambda app, config, candidate, previous, result: config["metadata"].update({"annotations": {}})),
        )
        for mutate in cases:
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                app, config, candidate, previous, result = fixture()
                mutate(app, config, candidate, previous, result)
                check(app, config, SHA, declared, stage="replacement")

    def test_active_policy_inventory_requires_operator_validation(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["valid_policy_inventory"]
        meta = {"name": "webhook", "namespace": "platform", "uid": "id", "generation": 2}
        valid = {"type": "Valid", "status": "True"}
        good = {"metadata": meta, "status": {"conditions": [valid]}}
        cluster = dict(good, metadata={"name": "boundary", "uid": "other", "generation": 1})
        self.assertEqual(check([cluster, good]), {"id": 2, "other": 1})
        self.assertNotEqual(check([good]), check([dict(good, metadata=dict(meta, generation=3))]))
        for conditions in ([], [dict(valid, type="Ready")], [dict(valid, status="Unknown")],
                           [dict(valid, status="False")], [valid, valid]):
            with self.subTest(conditions=conditions), self.assertRaisesRegex(ValueError, "platform/webhook"):
                check([cluster, dict(good, status={"conditions": conditions})])
        for items in ([], [good, good], [{"metadata": meta}],
                      [dict(good, metadata=dict(meta, deletionTimestamp="now"))]):
            with self.assertRaises(ValueError):
                check(items)

    def test_local_policy_rollout_requires_exact_harbor_sources_and_shared_state(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_policy_rollout_baseline"]
        root, _, render = self.cilium_source_fixture()
        declared = render(root)
        audit = json.loads(json.dumps(declared))
        self.assertTrue(audit[0]["helm"]["valueFiles"].pop().endswith("/values-policy-enforcement.yaml"))
        version = audit[0]["targetRevision"]
        sources = json.loads(json.dumps(audit))
        destination = {"namespace": "kube-system", "server": "https://kubernetes.default.svc"}
        spec = {"project": "homelab", "sources": sources, "destination": destination, "syncPolicy": {
            "automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": False},
            "retry": {"backoff": {"duration": "30s", "factor": 2, "maxDuration": "2m"}, "limit": 0},
            "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"],
        }}
        comparison = {"sources": json.loads(json.dumps(sources)), "destination": destination}
        operation = {"phase": "Succeeded", "operation": {"sync": {}}, "syncResult": {
            "sources": json.loads(json.dumps(sources)), "revisions": [version, "b" * 40],
        }}
        app = {"metadata": {"name": "platform-cilium", "namespace": "argocd"}, "spec": spec,
               "status": {"health": {"status": "Healthy"}, "operationState": operation,
                          "sync": {"status": "Synced", "revisions": [version, SHA], "comparedTo": comparison}}}
        config = {"data": {
            "enable-policy": "default", "policy-audit-mode": "true", "enable-node-selector-labels": "true",
            "node-labels": "node:^node-role[.]kubernetes[.]io/control-plane$", "enable-k8s-networkpolicy": "true",
            "bpf-events-policy-verdict-enabled": "true", "routing-mode": "tunnel", "tunnel-protocol": "vxlan",
            "tunnel-port": "8473", "kube-proxy-replacement": "true", "bpf-lb-sock": "true",
            "bpf-lb-sock-hostns-only": "true", "mtu": "1500", "custom-cni-conf": "false",
            "cni-exclusive": "false", "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
        }}
        check(app, config, SHA, declared)
        with self.assertRaises(ValueError):
            check(app, config, SHA, audit)
        for target, key, value in (
            (spec, "sources", declared),
            (declared[0]["helm"], "valueFiles", list(reversed(declared[0]["helm"]["valueFiles"]))),
            (declared[0], "targetRevision", version + ".stale"),
            (spec["sources"][0], "repoURL", "https://helm.cilium.io"),
            (operation["syncResult"]["sources"][0], "repoURL", "https://helm.cilium.io"),
            (comparison["sources"][0], "targetRevision", version + ".stale"),
            (app, "operation", {"sync": {}}),
            (app["status"]["sync"], "revisions", [version, "b" * 40]),
            (operation["operation"]["sync"], "dryRun", True),
            (config["data"], "policy-audit-mode", "false"),
            (config["data"], "keep-config", "true"),
        ):
            with self.subTest(key=key), mock.patch.dict(target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared)

        sync = app["status"]["sync"]
        result = operation["syncResult"]
        spec["sources"] = comparison["sources"] = json.loads(json.dumps(declared))
        sync["status"] = "OutOfSync"
        check(app, config, SHA, declared, phase="staged")
        for target, key, value in (
            (result, "sources", declared),
            (sync, "status", "Synced"),
            (config["data"], "policy-audit-mode", "false"),
        ):
            with self.subTest(phase="staged", key=key), mock.patch.dict(
                    target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared, phase="staged")

        sync["status"] = "Synced"
        result["sources"] = json.loads(json.dumps(declared))
        config["data"]["policy-audit-mode"] = "false"
        check(app, config, SHA, declared, phase="active")
        for target, key, value in (
            (result, "sources", audit),
            (comparison, "sources", audit),
            (config["data"], "policy-audit-mode", "true"),
        ):
            with self.subTest(phase="active", key=key), mock.patch.dict(
                    target, {key: value}), self.assertRaises(ValueError):
                check(app, config, SHA, declared, phase="active")

    def test_local_policy_rollout_fails_for_unexpected_overrides(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_policy_rollout_overrides"]
        hosts = {"acer": {"address": "10.1.0.199"}, "zimaboard-0": {"address": "10.1.0.200"}}
        nodes = [{"metadata": {"name": name, "labels": {"kubernetes.io/hostname": name}},
                  "status": {"addresses": [{"type": "InternalIP", "address": item["address"]}],
                             "conditions": [{"type": "Ready", "status": "True"}]}}
                 for name, item in hosts.items()]
        canary = "zimaboard-0"
        override = {"apiVersion": "cilium.io/v2", "kind": "CiliumNodeConfig",
                    "metadata": {"name": f"homelab-policy-enforcement-{canary}", "namespace": "kube-system"},
                    "spec": {"nodeSelector": {"matchLabels": {"kubernetes.io/hostname": canary}},
                             "defaults": {"policy-audit-mode": "false"}}}
        check(nodes, [], hosts, set())
        check(nodes, [override], hosts, {canary})
        for overrides, enforcing in (([override], set()), ([], {canary}),
                                     ([override, override], {canary}), ([], {"other"})):
            with self.assertRaises(ValueError):
                check(nodes, overrides, hosts, enforcing)
        for key, value in (("nodeSelector", {}), ("nodeSelector", {"matchLabels": {"kubernetes.io/hostname": "acer"}}),
                           ("defaults", {"policy-audit-mode": "false", "keep-config": "true"})):
            with self.subTest(key=key), mock.patch.dict(override["spec"], {key: value}), self.assertRaises(ValueError):
                check(nodes, [override], hosts, {canary})

    def test_local_policy_rollout_requires_current_owned_agent_and_envoy_pods(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["policy_rollout_pods"]
        daemons = ("cilium", "cilium-envoy")
        daemonsets = {name: {"metadata": {"uid": f"daemon-{name}"}} for name in daemons}
        hosts = {"acer": {}}
        pods = [{"metadata": {"name": f"{name}-pod", "uid": f"pod-{name}", "labels": {"k8s-app": name},
                             "ownerReferences": [{"name": name, "kind": "DaemonSet", "controller": True,
                                                  "uid": f"daemon-{name}"}]},
                 "spec": {"nodeName": "acer"}, "status": {"conditions": [{"type": "Ready", "status": "True"}]}}
                for name in daemons]
        self.assertEqual(check(pods, hosts, daemonsets), {
            ("acer", name): (f"{name}-pod", f"pod-{name}") for name in daemons
        })
        with mock.patch.dict(pods[0]["metadata"]["ownerReferences"][0], uid="previous"), self.assertRaises(ValueError):
            check(pods, hosts, daemonsets)
        for changed in (pods[:1], [pods[0], *pods]):
            with self.assertRaises(ValueError):
                check(changed, hosts, daemonsets)

    def test_local_policy_rollout_checks_restored_endpoint_audit_and_coverage(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_policy_rollout_agent"]
        template = "EnablePolicy: default\nPolicyEnforcement: default\nKeepConfig: false\nPolicyAuditMode: {}\nPolicyAuditMode: {}"
        ip = "10.245.0.5"
        endpoint = {"id": 7, "status": {
            "state": "ready", "external-identifiers": {"cni-attachment-id": "sandbox:eth0"},
            "realized": {"options": {"PolicyAuditMode": "Disabled"}},
            "policy": {"realized": {"policy-enabled": "both"}},
            "networking": {"addressing": [{"ipv4": ip}]},
        }}
        config = template.format("false", "Disabled")
        check(config, [endpoint], [ip], node="zimaboard-0", audit=False)
        for settings, endpoints, ips in ((config.replace("KeepConfig: false", "KeepConfig: true"), [endpoint], [ip]),
                                         (config, [], [ip]), (config, [endpoint], ["10.245.0.6"]),
                                         (config, [endpoint, endpoint], [ip])):
            with self.assertRaises(ValueError):
                check(settings, endpoints, ips, node="zimaboard-0", audit=False)
        with mock.patch.dict(endpoint["status"]["realized"]["options"], PolicyAuditMode="Enabled"):
            with self.assertRaisesRegex(ValueError, "stale audit"):
                check(config, [endpoint], [ip], node="zimaboard-0", audit=False)
            with mock.patch.dict(endpoint["status"]["policy"]["realized"], {"policy-enabled": "audit-both"}):
                check(template.format("true", "Enabled"), [endpoint], [ip], node="zimaboard-1", audit=True)
        for mode in ("none", "audit-both", "ingress", "egress"):
            with mock.patch.dict(endpoint["status"]["policy"]["realized"], {"policy-enabled": mode}):
                with self.assertRaisesRegex(ValueError, "both ingress and egress"):
                    check(config, [endpoint], [ip], node="zimaboard-0", audit=False)
        with mock.patch.dict(endpoint["status"], state="restoring"), self.assertRaisesRegex(ValueError, "not ready"):
            check(config, [endpoint], [ip], node="zimaboard-0", audit=False)

    def test_steady_node_gate_rejects_drift_from_live_daemonset_shapes(self):
        verify = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check_steady_node_state"]
        hosts = ("acer", "zimaboard-0", "zimaboard-1", "zimaboard-2")
        nodes = [{"metadata": {"name": node, "labels": {
            "io.cilium.migration/cilium-default": "true",
            "homelab.stuhlmuller.dev/cilium-coexistence": "enabled"}}, "spec": {}, "status": {"conditions": [
                {"type": "Ready", "status": "True"}, {"type": "MemoryPressure", "status": "False"},
                {"type": "DiskPressure", "status": "False"}, {"type": "PIDPressure", "status": "False"}]}}
            for node in hosts]
        config = {"metadata": {"name": "homelab-primary-cni-cutover", "namespace": "kube-system"}, "spec": {
            "nodeSelector": {"matchLabels": {"io.cilium.migration/cilium-default": "true"}},
            "defaults": {"mtu": "1500", "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
                         "custom-cni-conf": "false", "cni-chaining-mode": "none", "cni-exclusive": "false"}}}
        shapes = {
            ("kube-system", "cilium"): ({"k8s-app": "cilium"},
                {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled", "kubernetes.io/os": "linux"}, 2),
            ("kube-system", "cilium-envoy"): ({"k8s-app": "cilium-envoy"},
                {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled", "kubernetes.io/os": "linux"}, 2),
            ("kube-system", "kube-flannel"): ({"k8s-app": "flannel", "tier": "node"}, {}, 1),
            ("kube-system", "kube-proxy"): ({"k8s-app": "kube-proxy", "tier": "node"}, {}, 1),
            ("kube-system", "kube-multus-ds"): ({"name": "multus"}, {}, 1),
            ("istio-system", "istio-cni-node"): ({"k8s-app": "istio-cni-node"}, {"kubernetes.io/os": "linux"}, 1),
            ("istio-system", "ztunnel"): ({"app": "ztunnel"}, {"kubernetes.io/os": "linux"}, 1),
        }
        daemonsets = []
        for (namespace, name), (selector, node_selector, unavailable) in shapes.items():
            daemonsets.append({"metadata": {"namespace": namespace, "name": name, "generation": 2},
                               "spec": {"selector": {"matchLabels": selector},
                                        "template": {"spec": {"nodeSelector": node_selector or None}},
                                        "updateStrategy": {"type": "RollingUpdate", "rollingUpdate": {
                                            "maxSurge": 0, "maxUnavailable": unavailable}}},
                               "status": {"observedGeneration": 2, "desiredNumberScheduled": 4,
                                          "currentNumberScheduled": 4, "numberReady": 4,
                                          "updatedNumberScheduled": 4, "numberAvailable": 4,
                                          "numberMisscheduled": 0}})
        operator = {"metadata": {"name": "cilium-operator", "namespace": "kube-system", "generation": 2},
                    "spec": {"replicas": 2, "selector": {"matchLabels": {
                        "io.cilium/app": "operator", "name": "cilium-operator"}},
                        "template": {"spec": {"affinity": {"nodeAffinity": {
                            "requiredDuringSchedulingIgnoredDuringExecution": {"nodeSelectorTerms": [{
                                "matchExpressions": [{"key": "kubernetes.io/hostname", "operator": "NotIn",
                                                      "values": ["zimaboard-2"]}]}]}}}}}},
                    "status": {"observedGeneration": 2, "replicas": 2, "readyReplicas": 2,
                               "updatedReplicas": 2, "availableReplicas": 2}}
        verify(nodes, [config], daemonsets, [operator])
        with self.assertRaisesRegex(ValueError, "all four reviewed nodes"):
            verify(nodes[:-1], [config], daemonsets, [operator])
        drifted = json.loads(json.dumps(daemonsets))
        drifted[0]["spec"]["template"]["spec"]["nodeSelector"] = {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled"}
        with self.assertRaisesRegex(ValueError, "differs from the ready live baseline"):
            verify(nodes, [config], drifted, [operator])

        replacement_nodes = json.loads(json.dumps(nodes))
        for node in replacement_nodes:
            node["metadata"]["labels"].pop("io.cilium.migration/cilium-default")
            node["metadata"]["labels"].pop("homelab.stuhlmuller.dev/cilium-coexistence")
        replacement_daemonsets = [json.loads(json.dumps(ds)) for ds in daemonsets
                                  if ds["metadata"]["name"] != "kube-flannel"]
        for ds in replacement_daemonsets:
            if ds["metadata"]["name"] in {"cilium", "cilium-envoy"}:
                ds["spec"]["template"]["spec"]["nodeSelector"] = {"kubernetes.io/os": "linux"}
                ds["spec"]["updateStrategy"] = {"type": "OnDelete"}
        verify(replacement_nodes, [], replacement_daemonsets, [operator], stage="replacement")

        with self.assertRaises(ValueError):
            verify(replacement_nodes, [], replacement_daemonsets, [operator], stage="audit")
        audit_ds = [ds for ds in replacement_daemonsets if ds["metadata"]["name"] != "kube-proxy"]
        verify(replacement_nodes, [], audit_ds, [operator], stage="audit")
        role = "node-role.kubernetes.io/control-plane"
        labeled = json.loads(json.dumps(replacement_nodes))
        control, = [n for n in labeled if n["metadata"]["name"] == "acer"]
        control["metadata"]["labels"][role] = ""
        verify(labeled, [], audit_ds, [operator], stage="nodes")
        with self.assertRaises(ValueError):
            verify(labeled, [], replacement_daemonsets, [operator], stage="nodes")
        other = next(n for n in labeled if n != control)
        with mock.patch.dict(other["metadata"]["labels"], {role: ""}), self.assertRaises(ValueError):
            verify(labeled, [], audit_ds, [operator], stage="nodes")
        del control["metadata"]["labels"][role]
        with self.assertRaises(ValueError):
            verify(labeled, [], audit_ds, [operator], stage="nodes")
        for ds in audit_ds:
            with self.subTest(missing=ds["metadata"]["name"]), self.assertRaises(ValueError):
                verify(replacement_nodes, [], [v for v in audit_ds if v != ds], [operator], stage="audit")

        def replacement_fixture():
            return [json.loads(json.dumps(replacement_nodes)), [],
                    json.loads(json.dumps(replacement_daemonsets)), [json.loads(json.dumps(operator))]]

        def remove_daemonset(name):
            def mutate(state):
                state[2][:] = [ds for ds in state[2] if ds["metadata"]["name"] != name]
            return mutate

        def alter_daemonset(name, **changes):
            def mutate(state):
                ds = next(ds for ds in state[2] if ds["metadata"]["name"] == name)
                ds["spec"].update(changes)
            return mutate

        mutations = (
            lambda state: state[0][0]["metadata"]["labels"].update({"io.cilium.migration/cilium-default": "true"}),
            lambda state: state[1].append(config),
            lambda state: state[2].append(next(ds for ds in daemonsets if ds["metadata"]["name"] == "kube-flannel")),
            lambda state: state[2][0]["spec"].update({"updateStrategy": {"type": "RollingUpdate"}}),
            alter_daemonset("cilium", template={"spec": {"nodeSelector": {"kubernetes.io/os": "windows"}}}),
            alter_daemonset("cilium-envoy", updateStrategy={"type": "RollingUpdate"}),
            alter_daemonset("cilium-envoy", template={"spec": {"nodeSelector": {"kubernetes.io/os": "windows"}}}),
            *(remove_daemonset(name) for name in (
                "kube-proxy", "kube-multus-ds", "istio-cni-node", "ztunnel")),
            lambda state: state[3].clear(),
        )
        for mutate in mutations:
            with self.subTest(replacement_mutation=mutate), self.assertRaises(ValueError):
                state = replacement_fixture()
                mutate(state)
                verify(*state, stage="replacement")

    def test_steady_routes_preserve_existing_prefix_checks_and_reject_new_overlap(self):
        api = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))
        check_routes = api["steady_routes"]
        check = api["check"]
        pool = ipaddress.ip_network("10.245.0.0/16")
        hosts = ("acer", "zimaboard-0", "zimaboard-1", "zimaboard-2")
        cilium_addresses = ("10.245.0.59", "10.245.1.101", "10.245.2.117", "10.245.3.92")
        nodes, cilium_nodes, snapshots = [], [], {}
        for i, (name, address) in enumerate(zip(hosts, cilium_addresses)):
            uid = f"node-{i}"
            nodes.append({"metadata": {"name": name, "uid": uid}, "spec": {"podCIDRs": [f"10.244.{i+1}.0/24"]}})
            cilium_nodes.append({"kind": "CiliumNode", "metadata": {"name": name, "ownerReferences": [
                {"kind": "Node", "name": name, "uid": uid}]}, "spec": {
                    "ipam": {"podCIDRs": [f"10.245.{i}.0/24"]},
                    "addresses": [{"type": "CiliumInternalIP", "ip": address}]}})
            snapshots[name] = [{"metadata": {"type": "RouteStatuses.net.talos.dev", "phase": "running"},
                                "spec": {"dst": "10.1.0.0/24", "type": "unicast", "table": "main", "gateway": "10.1.0.1"}},
                               {"metadata": {"type": "RouteStatuses.net.talos.dev", "phase": "running"},
                                "spec": {"dst": f"{address}/32", "src": address, "gateway": "", "family": "inet4",
                                         "outLinkName": "cilium_host", "table": "local", "type": "local",
                                         "scope": "host", "protocol": "kernel"}}]
            local = snapshots[name][-1]
            snapshots[name].append({"metadata": local["metadata"], "spec": {
                "dst": "", "family": "inet4", "flags": "", "gateway": "", "outLinkIndex": 1,
                "outLinkName": "lo", "priority": 0, "protocol": "kernel", "scope": "host",
                "src": "", "table": "RoutingTable(252)", "type": "local"}})
            snapshots[name].append({"metadata": local["metadata"], "spec": dict(
                local["spec"], table="main", type="unicast", scope="link", src="")})
            for j in range(4):
                snapshots[name].append({"metadata": local["metadata"], "spec": dict(
                    local["spec"], dst=f"10.245.{j}.0/24", table="main", type="unicast",
                    gateway=address, scope="global")})
        bad = json.loads(json.dumps(snapshots))
        bad["acer"][2]["spec"]["table"] = "main"
        with self.assertRaisesRegex(ValueError, "Unrecognized empty"):
            check_routes(pool, nodes, cilium_nodes, bad)
        for field, value in (("outLinkName", "eth0"), ("gateway", "10.1.0.1"), ("dst", "10.245.0.9/32")):
            bad = json.loads(json.dumps(snapshots))
            bad["acer"][-1]["spec"][field] = value
            with self.assertRaisesRegex(ValueError, "Unexpected host route"):
                check_routes(pool, nodes, cilium_nodes, bad)
        bad = json.loads(json.dumps(snapshots))
        bad["acer"].pop()
        with self.assertRaisesRegex(ValueError, "Missing Cilium"):
            check_routes(pool, nodes, cilium_nodes, bad)
        retained = check_routes(pool, nodes, cilium_nodes, snapshots)
        services = [{"metadata": {"name": "kubernetes"}, "spec": {"cidrs": ["10.96.0.0/12"]}}]
        self.assertEqual(check(pool, nodes, services, retained), [])
        overlap = [{"metadata": {"name": "kubernetes"}, "spec": {"cidrs": ["10.245.0.0/16"]}}]
        self.assertEqual(check(pool, nodes, overlap, retained), [("kubernetes Service CIDR", "10.245.0.0/16")])
        bad = json.loads(json.dumps(snapshots))
        bad["acer"].append({"metadata": {"type": "RouteStatuses.net.talos.dev", "phase": "running"},
                            "spec": {"dst": "10.245.99.0/24", "type": "unicast", "table": "main",
                                     "gateway": "10.1.0.1"}})
        with self.assertRaisesRegex(ValueError, "Unexpected host route inside"):
            check_routes(pool, nodes, cilium_nodes, bad)

    def test_steady_inspection_reuses_acer_endpoint_and_service_route_inventories(self):
        api = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))
        hosts = {name: f"10.1.0.{199 + index}" for index, name in enumerate(
            ("acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"))}
        nodes = {"items": [{"metadata": {"name": name}, "status": {"addresses": [
            {"type": "InternalIP", "address": address}]}} for name, address in hosts.items()]}
        payloads = {
            ("application.argoproj.io", "platform-cilium", "-n", "argocd"): {},
            ("configmap", "cilium-config", "-n", "kube-system"): {},
            ("nodes",): nodes,
            ("ciliumnodeconfigs", "-A"): {"items": []},
            ("daemonsets", "-A"): {"items": []},
            ("deployment", "cilium-operator", "-n", "kube-system"): {},
            ("ciliumnodes",): {"items": []},
            ("servicecidrs",): {"items": [{"metadata": {"name": "kubernetes"},
                                               "spec": {"cidrs": ["10.96.0.0/12"]}}]},
        }
        calls = []
        route_mock = mock.Mock(return_value={name: ["10.1.0.0/24"] for name in hosts})
        cidr_check_mock = mock.Mock(return_value=[])
        transition_mock = mock.Mock()
        node_state_mock = mock.Mock()
        def check_output(args, **kwargs):
            calls.append((args, kwargs))
            if args[0] == "git":
                return SHA
            if args[0] == "kubectl":
                key = tuple(args[3:-2])
                return json.dumps(payloads[key]).encode()
            if args[0] == "talosctl":
                return b"route-inventory\n"
            if args[0] == "jq":
                return b"[]"
            raise AssertionError(args[0])
        module_globals = api["inspect_staged_steady"].__globals__
        with (mock.patch.dict(module_globals, {"reviewed_sources": mock.Mock(return_value=[]),
                                   "check_steady_transition": transition_mock,
                                   "check_steady_node_state": node_state_mock,
                                   "steady_routes": route_mock,
                                   "check": cidr_check_mock}),
              mock.patch.object(api["subprocess"], "check_output", side_effect=check_output)):
            for stage in ("steady", "replacement", "audit", "nodes"):
                calls.clear()
                api["inspect_staged_steady"](ipaddress.ip_network("10.245.0.0/16"), Path("protected-reader"),
                                              stage=stage)
                self.assertEqual(transition_mock.call_args.kwargs["stage"], stage)
                self.assertEqual(node_state_mock.call_args.kwargs["stage"], stage)
                talos = [args for args, _ in calls if args[0] == "talosctl"]
                self.assertEqual(len(talos), 4)
                self.assertTrue(all(args[args.index("--endpoints") + 1] == hosts["acer"] for args in talos))
                self.assertEqual({args[args.index("--nodes") + 1] for args in talos}, set(hosts.values()))
                self.assertTrue(all("--talosconfig" in args for args in talos))
        self.assertEqual(route_mock.call_count, 4)
        self.assertEqual(cidr_check_mock.call_count, 4)
        self.assertEqual(cidr_check_mock.call_args.args[2], payloads[("servicecidrs",)]["items"])

    def test_replacement_cli_mode_selects_protected_replacement_inspection(self):
        api = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))
        inspect = mock.Mock()
        with (mock.patch.dict(api["main"].__globals__, {"inspect_staged_steady": inspect}),
              mock.patch("sys.argv", ["cilium-route-preflight.py", "--pool", "10.245.0.0/16",
                                      "--inspect-staged-replacement", "--protected-reader", "reader"])):
            api["main"]()
        inspect.assert_called_once_with(ipaddress.ip_network("10.245.0.0/16"), Path("reader"), stage="replacement")
        with (mock.patch.dict(api["main"].__globals__, {"inspect_staged_steady": inspect}),
              mock.patch("sys.argv", ["cilium-route-preflight.py", "--pool", "10.245.0.0/16",
                                      "--inspect-staged-audit", "--protected-reader", "reader"])):
            api["main"]()
        inspect.assert_called_with(ipaddress.ip_network("10.245.0.0/16"), Path("reader"), stage="audit")

    def test_live_pilot_route_requires_unique_exact_kernel_host_route_and_owner(self):
        api = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))
        inspect = api["pilot_routes"]
        pool = ipaddress.ip_network("10.245.0.0/16")
        names = ["acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"]
        nodes = [{"metadata": {"name": name, "uid": name}, "spec": {"podCIDRs": [f"10.244.{i}.0/24"]}}
                 for i, name in enumerate(names)]
        service = [{"metadata": {"name": "kubernetes"}, "spec": {"cidrs": ["10.96.0.0/12"]}}]
        cn = {"kind": "CiliumNode", "metadata": {"name": "acer", "ownerReferences": [
            {"kind": "Node", "name": "acer", "uid": "acer"}]}, "spec": {
                "ipam": {"podCIDRs": ["10.245.1.0/24"]},
                "addresses": [{"type": "CiliumInternalIP", "ip": "10.245.1.3"}]}}
        meta = {"type": "RouteStatuses.net.talos.dev", "phase": "running"}
        base = {"metadata": meta, "spec": {"dst": "10.1.0.0/24"}}
        pilot = {"metadata": meta, "spec": {
            "dst": "10.245.1.3/32", "src": "10.245.1.3", "gateway": "", "family": "inet4",
            "outLinkName": "cilium_host", "table": "local", "type": "local", "scope": "host", "protocol": "kernel"}}
        other = {n: [base] for n in names}
        routes = {**other, "acer": [base, pilot]}
        self.assertEqual(api["check"](pool, nodes, service, inspect(pool, nodes, [cn], routes)), [])
        for key in pilot["spec"]:
            changed = {**pilot, "spec": {**pilot["spec"], key: "unexpected"}}
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect(pool, nodes, [cn], {**other, "acer": [base, changed]})
        for snapshot in (other, {**other, "acer": [base, pilot, pilot]}, {**other, "zimaboard-0": [base, pilot]}):
            with self.assertRaises(ValueError):
                inspect(pool, nodes, [cn], snapshot)
        for cns in ([], [cn, cn], [{**cn, "metadata": {**cn["metadata"], "name": "worker"}}],
                    [{**cn, "spec": {**cn["spec"], "ipam": {"podCIDRs": ["10.245.2.0/24"]}}}]):
            with self.assertRaises(ValueError):
                inspect(pool, nodes, cns, routes)
        for node in names:
            conflicting = {**routes, node: [*routes[node], {"metadata": meta, "spec": {"dst": "10.0.0.0/8"}}]}
            result = api["check"](pool, nodes, service, inspect(pool, nodes, [cn], conflicting))
            self.assertEqual(result, [(f"{node} host route", "10.0.0.0/8")])
        nodes[0]["metadata"]["uid"] = "new-acer"
        with self.assertRaises(ValueError):
            inspect(pool, nodes, [cn], routes)

    def test_cilium_route_preflight_rejects_overlap_and_missing_nodes(self):
        check = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["check"]
        pool = ipaddress.ip_network("10.245.0.0/16")
        nodes = [{"metadata": {"name": "worker"}, "spec": {"podCIDRs": ["10.244.0.0/24"]}}]
        services = [{"metadata": {"name": "kubernetes"}, "spec": {"cidrs": ["10.96.0.0/12"]}}]
        self.assertEqual(check(pool, nodes, services, {"worker": ["0.0.0.0/0", "10.1.0.0/24"]}), [])
        self.assertEqual(check(pool, nodes, services, {"worker": ["10.0.0.0/8"]}),
                         [("worker host route", "10.0.0.0/8")])
        with self.assertRaisesRegex(ValueError, "exactly the nodes"):
            check(pool, nodes, services, {})
        with self.assertRaisesRegex(ValueError, "no nondefault routes"):
            check(pool, nodes, services, {"worker": ["0.0.0.0/0"]})

    def test_worker_evacuation_refuses_unready_overlay_or_another_cordoned_node(self):
        require_overlay = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["require_overlay"]
        app = {"spec": {"syncPolicy": {"automated": {"enabled": True}}},
               "status": {"sync": {"status": "Synced", "revisions": ["1.20.5", SHA]},
                          "health": {"status": "Healthy"}}}
        nodes = [{"metadata": {"name": node}, "spec": {}}
                 for node in ("acer", "zimaboard-0", "zimaboard-1", "zimaboard-2")]
        daemonset = {"metadata": {"name": "cilium", "generation": 1},
                     "status": {"observedGeneration": 1, "desiredNumberScheduled": 4,
                                "numberReady": 4, "updatedNumberScheduled": 4, "numberAvailable": 4}}
        require_overlay(app, nodes, [daemonset], SHA)
        with self.assertRaisesRegex(ValueError, "exact main revision"):
            require_overlay(app, nodes, [daemonset], "b" * 40)
        daemonset["status"]["numberReady"] = 3
        with self.assertRaisesRegex(ValueError, "not current and ready"):
            require_overlay(app, nodes, [daemonset], SHA)
        daemonset["status"]["numberReady"] = 4
        nodes[0]["spec"]["unschedulable"] = True
        with self.assertRaisesRegex(ValueError, "different node is already cordoned"):
            require_overlay(app, nodes, [daemonset], SHA)

    def test_worker_evacuation_checks_harbor_before_live_drain(self):
        evacuation = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["main"]
        kube = mock.Mock()

        def get(kind, *_args):
            if kind == "configmap":
                return {"data": {"enable-policy": "never", "custom-cni-conf": "true"}}
            return {"items": []}

        settings = {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": SHA}
        commands = {"run": mock.Mock(return_value=SHA), "get": get, "kube": kube,
                    "check_main": mock.Mock(), "require_overlay": mock.Mock(),
                    "ready_elsewhere": mock.Mock(side_effect=(True, False))}
        with (mock.patch.dict(os.environ, settings),
              mock.patch("sys.argv", ["evacuate", "--expected-sha", SHA]),
              mock.patch.dict(evacuation.__globals__, commands)):
            with self.assertRaisesRegex(SystemExit, "Harbor core Ready on a surviving node before evacuation"):
                evacuation()
        kube.assert_called_once()
        self.assertIn("--dry-run=server", kube.call_args.args)

    def test_worker_evacuation_requires_a_surviving_connector_before_and_after_live_drain(self):
        evacuation = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))["main"]
        settings = {"GITHUB_ACTIONS": "true", "GITHUB_SHA": SHA}
        router = ("pods", "-n", "tailscale", "-l",
                  "tailscale.com/parent-resource=homelab-exit-node,tailscale.com/parent-resource-type=connector")

        def pod(node, ready="True", deletion_timestamp=None):
            return {"metadata": {"deletionTimestamp": deletion_timestamp}, "spec": {"nodeName": node},
                    "status": {"conditions": [{"type": "Ready", "status": ready}]}}

        surviving = [pod("zimaboard-1")]
        unsafe = [pod("zimaboard-2"), pod("zimaboard-1", ready="False"),
                  pod("zimaboard-1", deletion_timestamp="2026-12-14T12:00:00Z")]
        for before, after, stage, last_command_count in (
                (unsafe, [], "before", 1),
                (surviving, [], "after", 2),
                (surviving, surviving, None, 3)):
            with self.subTest(failure_stage=stage):
                kube = mock.Mock()
                router_check_counts = []

                def get(*args):
                    if args == router:
                        router_check_counts.append(kube.call_count)
                        return {"items": before if kube.call_count == 1 else after}
                    if args[0] == "configmap":
                        return {"data": {"enable-policy": "never", "custom-cni-conf": "true"}}
                    return {"items": surviving if args[0] == "pods" else []}

                commands = {"run": mock.Mock(return_value=SHA), "get": get, "kube": kube,
                            "check_main": mock.Mock(), "require_overlay": mock.Mock()}
                with (mock.patch.dict(os.environ, settings), mock.patch("builtins.print"),
                      mock.patch("sys.argv", ["evacuate", "--expected-sha", SHA]),
                      mock.patch.dict(evacuation.__globals__, commands)):
                    if stage:
                        with self.assertRaisesRegex(SystemExit, f"homelab-exit-node.*{stage} evacuation"):
                            evacuation()
                    else:
                        evacuation()
                self.assertEqual(kube.call_count, last_command_count)
                self.assertEqual(router_check_counts, [1] if stage == "before" else [1, 2])
                self.assertIn("--dry-run=server", kube.call_args_list[0].args)
                if stage != "before":
                    self.assertEqual(kube.call_args_list[1].args[:2], ("drain", "zimaboard-2"))
                    self.assertNotIn("--dry-run=server", kube.call_args_list[1].args)

    def test_cilium_route_preflight_retains_exit_status_and_failure_phase(self):
        source = STAGE.read_text()
        start = "finish_cilium_preflight() {"
        finish = start + source.split(start, 1)[1].split("\n}\n", 1)[0] + "\n}"
        script = """set -euo pipefail
umask 077
work="$1"
stage=cilium-route-preflight
GITHUB_RUN_ID=123
GITHUB_SHA="$2"
preflight_attempt=2
preflight_phase="$3"
printf '%s' "$4" >"$work/cilium-route-check.log"
store_status="$5"
retain_result() {
  test "$2" = cilium-route-preflight-2
  ((store_status == 0))
  cat "$1"
}
cleanup() { touch "$work/cleaned"; }
""" + finish + '\ntrap \'finish_cilium_preflight "$?"\' EXIT\nexit "$6"\n'
        for phase, detail, stage_status, store_status in (
                ("route-check", "no overlap", 0, 0),
                ("route-check", "pool overlaps worker host route", 1, 0),
                ("inventory", "", 42, 0),
                ("route-check", "no overlap", 0, 1)):
            with self.subTest(phase=phase, stage_status=stage_status, store_status=store_status):
                with tempfile.TemporaryDirectory() as directory:
                    result = subprocess.run(["bash", "-c", script, "test", directory, SHA,
                                             phase, detail, str(store_status), str(stage_status)],
                                            capture_output=True, text=True, timeout=10)
                    self.assertTrue((Path(directory) / "cleaned").exists())
                self.assertEqual(result.returncode, store_status or stage_status, result.stderr)
                if store_status == 0:
                    self.assertEqual(json.loads(result.stdout), {
                        "format": 1, "stage": "cilium-route-preflight", "sourceSha": SHA,
                        "runId": "123", "runAttempt": "2", "phase": phase,
                        "exitCode": stage_status, "verified": stage_status == 0, "detail": detail,
                    })

    def test_cilium_route_preflight_identifies_inventory_failure_without_recording_stderr(self):
        source = STAGE.read_text()
        functions = []
        for start in ("connect_cilium_preflight() {", "finish_cilium_preflight() {", "read_cilium_api() {"):
            functions.append(start + source.split(start, 1)[1].split("\n}\n", 1)[0] + "\n}")
        body = source.split("  cilium-route-preflight)\n", 1)[1].split("    ;;", 1)[0]
        fixture = """
set -euo pipefail
umask 077
work="$1"
GITHUB_SHA="$2"
fixture_phase="$3"
GITHUB_EVENT_PATH="$work/event.json"
message='[cilium-preflight]'
if [[ "$fixture_phase" == pilot-* ]]; then message="$message [acer-pilot]"; fi
if [[ "$fixture_phase" == staged-* ]]; then message="$message [staged-coexistence]"; fi
if [[ "$fixture_phase" == steady-* ]]; then message="$message [steady-cni]"; fi
if [[ "$fixture_phase" == replacement-* ]]; then message="$message [service-replacement]"; fi
if [[ "$fixture_phase" == audit-* ]]; then message="$message [policy-audit]"; fi
if [[ "$fixture_phase" == nodes-* ]]; then message="$message [node-identities]"; fi
if [[ "$fixture_phase" == audit-both ]]; then message="$message [service-replacement]"; fi
if [[ "$fixture_phase" == nodes-both ]]; then message="$message [policy-audit]"; fi
if [[ "$fixture_phase" == audit-split ]]; then message=$'[cilium-preflight]\\n[policy-audit]'; fi
if [[ "$fixture_phase" == nodes-split ]]; then message=$'[cilium-preflight]\\n[node-identities]'; fi
if [[ "$fixture_phase" == staged-both ]]; then message="$message [acer-pilot]"; fi
if [[ "$fixture_phase" == replacement-both ]]; then message="$message [staged-coexistence]"; fi
if [[ "$fixture_phase" == staged-split ]]; then message=$'[cilium-preflight]\\n[staged-coexistence]'; fi
if [[ "$fixture_phase" == steady-split ]]; then message=$'[cilium-preflight]\\n[steady-cni]'; fi
if [[ "$fixture_phase" == steady-both ]]; then message="$message [staged-coexistence]"; fi
if [[ "$fixture_phase" == pilot-split ]]; then message=$'[acer-pilot]\\n[cilium-preflight]'; fi
if [[ "$fixture_phase" == replacement-split ]]; then message=$'[cilium-preflight]\\n[service-replacement]'; fi
jq -n --arg msg "$message" --arg sha "$GITHUB_SHA" \
  '{ref:"refs/heads/main",head_commit:{id:$sha,message:$msg}}' >"$GITHUB_EVENT_PATH"
python3() {
  expected=--inspect-acer-pilot
  if [[ "$fixture_phase" == staged-* ]]; then expected=--inspect-staged-coexistence; fi
  if [[ "$fixture_phase" == steady-* ]]; then expected=--inspect-staged-steady; fi
  if [[ "$fixture_phase" == audit-* ]]; then expected=--inspect-staged-audit; fi
  if [[ "$fixture_phase" == nodes-* ]]; then expected=--inspect-staged-nodes; fi
  if [[ "$fixture_phase" == replacement-* ]]; then expected=--inspect-staged-replacement; fi
  [[ "$1" == -I && "$2" == scripts/cilium-route-preflight.py && "$3" == --pool &&
     "$4" == 10.245.0.0/16 && "$5" == "$expected" && "$6" == --protected-reader &&
     "$7" == "$work/talosconfig" ]] || return 99
  echo private-output
  echo private-error >&2
  [[ "$fixture_phase" == pilot-matched || "$fixture_phase" == staged-matched ||
     "$fixture_phase" == steady-matched || "$fixture_phase" == replacement-matched || "$fixture_phase" == audit-matched || "$fixture_phase" == nodes-matched ]]
}
stage=cilium-route-preflight
GITHUB_RUN_ATTEMPT=1
GITHUB_RUN_ID=123
unset CILIUM_TALOSCONFIG_B64
retain_result() { cat "$1"; }
cleanup() { :; }
if [[ "$fixture_phase" != transport-inputs ]]; then
  connect_cilium_preflight() { :; }
fi
kubectl() {
  [[ "$1" == "--request-timeout=15s" ]]
  shift
  case "$*" in
    *"get daemonset cilium"*)
      case "$fixture_phase" in
        present|pilot-matched|pilot-drift|pilot-split|staged-both|staged-split|staged-matched|staged-drift|steady-both|steady-split|steady-matched|steady-drift|replacement-both|replacement-split|replacement-matched|replacement-drift|audit-both|audit-split|audit-matched|audit-drift|nodes-matched|nodes-drift|nodes-both|nodes-split) echo daemonset.apps/cilium;;
        dns) echo 'lookup sensitive-fixture: no such host' >&2; return 49;;
      esac
      return 0;;
    "get nodes -o json")
      if [[ "$fixture_phase" != kubernetes-node-inventory ]]; then printf '{}\\n'; return 0; fi;;
  esac
  printf 'sensitive fixture stderr\\n' >&2
  return 49
}
"""
        for case, phase, status, detail in (
                ("transport-inputs", "transport-inputs", 1, ""),
                ("present", "cilium-daemonset-check", 1, "daemonset-present\n"),
                ("staged-both", "cilium-daemonset-check", 1, ""),
                ("staged-split", "cilium-daemonset-check", 1, ""),
                ("staged-absent", "cilium-daemonset-check", 1, ""),
                ("staged-matched", "staged-route-check", 0, "verified-staged-coexistence-routes\n"),
                ("staged-drift", "staged-route-check", 1, "staged-verification-failed\n"),
                ("audit-both", "cilium-daemonset-check", 1, ""),
                ("nodes-both", "cilium-daemonset-check", 1, ""),
                ("audit-split", "cilium-daemonset-check", 1, ""),
                ("nodes-split", "cilium-daemonset-check", 1, ""),
                ("audit-absent", "cilium-daemonset-check", 1, ""),
                ("nodes-absent", "cilium-daemonset-check", 1, ""),
                ("audit-matched", "audit-route-check", 0, "verified-staged-policy-audit\n"),
                ("nodes-matched", "nodes-route-check", 0, "verified-staged-node-identities\n"),
                ("audit-drift", "audit-route-check", 1, "audit-verification-failed\n"),
                ("nodes-drift", "nodes-route-check", 1, "nodes-verification-failed\n"),
                ("replacement-both", "cilium-daemonset-check", 1, ""),
                ("replacement-split", "cilium-daemonset-check", 1, ""),
                ("replacement-absent", "cilium-daemonset-check", 1, ""),
                ("replacement-matched", "replacement-route-check", 0,
                 "verified-staged-service-replacement\n"),
                ("replacement-drift", "replacement-route-check", 1,
                 "replacement-verification-failed\n"),
                ("steady-matched", "steady-route-check", 0, "verified-staged-steady-cni\n"),
                ("steady-drift", "steady-route-check", 1, "steady-verification-failed\n"),
                ("steady-split", "cilium-daemonset-check", 1, ""),
                ("steady-both", "cilium-daemonset-check", 1, ""),
                ("pilot-split", "cilium-daemonset-check", 1, ""),
                ("pilot-absent", "cilium-daemonset-check", 1, ""),
                ("pilot-matched", "pilot-route-check", 0, "verified-scoped-acer-pilot\n"),
                ("pilot-drift", "pilot-route-check", 1, "pilot-verification-failed\n"),
                ("dns", "cilium-daemonset-check", 49, "dns\n"),
                ("kubernetes-node-inventory", "kubernetes-node-inventory", 49, "unclassified\n"),
                ("kubernetes-service-cidr-inventory", "kubernetes-service-cidr-inventory", 49, "unclassified\n")):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                result = subprocess.run(
                    ["bash", "-c", "\n".join([*functions, fixture, body]), "test", directory, SHA, case],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                self.assertEqual(result.returncode, status, result.stderr)
                receipt = json.loads(result.stdout)
                self.assertEqual((receipt["phase"], receipt["exitCode"], receipt["detail"]),
                                 (phase, status, detail))

    def test_cilium_preflight_verifies_kubernetes_before_accepting_subnet_route(self):
        source = STAGE.read_text()
        helper = "\n".join(start + source.split(start, 1)[1].split("\n}\n", 1)[0] + "\n}"
                           for start in ("connect_cilium_preflight() {", "scope_cilium_api_dns() {"))
        fixture = """
set -euo pipefail
work="$1"
identity_status="$2"
reader_role="$3"
reader_dates="$4"
CILIUM_TALOSCONFIG_B64=Zml4dHVyZQ==
sudo() {
  case "$*" in
    "resolvectl default-route tailscale0 false") echo scoped >"$work/default";;
    "resolvectl domain tailscale0 ~tail67beb.ts.net") echo scoped >"$work/domain";;
    "resolvectl dns tailscale0 100.100.100.100") echo scoped >"$work/dns";;
    *) return 1;;
  esac
}
resolvectl() {
  [[ "$*" == "query --interface=tailscale0 --cache=no --type=A homelab-ci-api.tail67beb.ts.net" ]]
  [[ -f "$work/default" && -f "$work/domain" && -f "$work/dns" ]]
}
getent() {
  [[ "$*" == "ahostsv4 homelab-ci-api.tail67beb.ts.net" ]]
  [[ -f "$work/dns" ]]
}
talosctl() { printf '{"roles":["%s"]}' "$reader_role"; }
yq() { printf Zml4dHVyZQ==; }
openssl() { printf '%s\\n' "$reader_dates"; }
bash() { [[ "$*" == "scripts/ci/install-kubeconfig.sh --tailscale" ]]; }
python3() {
  if [[ "$1 $2" == "-I -c" ]]; then command python3 "$@"; return; fi
  [[ "$*" == "-I scripts/ci/tailscale-access-check.py apply" ]]
  [[ -f "$work/dns" ]]
  printf '%s\\n' identity
  return "$identity_status"
}
enable_cilium_gateway_route() {
  rm "$work/default" "$work/domain" "$work/dns"
  printf '%s\\n' route
}
connect_cilium_preflight
[[ -f "$work/default" && -f "$work/domain" && -f "$work/dns" ]]
"""
        now = int(time.time())
        for status, role, start, end, expected, trace in (
                (0, "os:reader", -60, 3540, 0, ["identity", "route"]),
                (0, "os:reader", -86400, 300, 1, ["identity", "route"]),
                (0, "os:reader", -3601, -1, 1, ["identity", "route"]),
                (0, "os:reader", 60, 3660, 1, ["identity", "route"]),
                (0, "os:admin", -60, 3540, 1, ["identity", "route"]),
                (27, "os:reader", -60, 3540, 27, ["identity"])):
            dates = "\n".join(f"{name}={time.strftime('%b %d %H:%M:%S %Y GMT', time.gmtime(now + delta))}"
                              for name, delta in (("notBefore", start), ("notAfter", end)))
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                result = subprocess.run(
                    ["bash", "-c", helper + "\n" + fixture, "test", directory, str(status), role, dates],
                    capture_output=True, text=True, check=False, timeout=10,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(result.stdout.splitlines(), trace)
                self.assertEqual((Path(directory) / "talosconfig").exists(), status == 0)

    def test_native_gateway_subnet_is_limited_to_reviewed_router_and_routes(self):
        source = STAGE.read_text()
        helper = "enable_cilium_gateway_route() {" + source.split("enable_cilium_gateway_route() {", 1)[1].split("\n}\n", 1)[0] + "\n}"
        fixture = """
set -euo pipefail
RUNNER_TEMP="$1"
work="$1"
config="$2"
kubectl() {
  [[ "$*" == "--request-timeout=15s get proxygroup.tailscale.com homelab-ci-api -o json" ]] || return 92
  cat "$work/group.json"
}
sudo() {
  [[ "$1" == tailscale ]]
  shift
  if [[ "$1" == dns ]]; then
    [[ "$2 $3 $4" == "query --json homelab-ci-api.tail67beb.ts.net" ]] || return 91
    cat "$work/$5.json"
    return
  fi
  echo "$1" >>"$RUNNER_TEMP/trace"
  case "$1" in
    status) cat "$RUNNER_TEMP/status.json";;
    ping) [[ "$3" == --c=1 && "$5" == 100.64.0.44 && "$PING_RESULT" == success ]];;
    set)
      echo "$2" >>"$RUNNER_TEMP/trace"
      if [[ "$2" == --accept-routes=true && -f "$RUNNER_TEMP/updated.json" ]]; then
        cp "$RUNNER_TEMP/updated.json" "$RUNNER_TEMP/status.json"
      fi
      ;;
    *) return 93;;
  esac
}
ip() {
  [[ "$1 $2 $3" == "-j route get" ]]
  echo "route $4" >>"$RUNNER_TEMP/trace"
  jq -n --arg dst "$4" --arg dev "$DEVICE" '[{dst:$dst,dev:$dev}]'
}
enable_cilium_gateway_route
printf '%s' "$verified_api_host_count" >"$work/verified"
"""
        expected_peer = {"Online": True, "DNSName": "homelab-exit-node.tail67beb.ts.net.",
                         "Tags": ["tag:k8s"], "PrimaryRoutes": ["10.1.0.0/24"],
                         "AllowedIPs": ["100.64.0.44/32", "10.1.0.0/24", "0.0.0.0/0", "::/0"],
                         "TailscaleIPs": ["100.64.0.44"]}
        competing_peer = {"Online": True, "DNSName": "other", "Tags": ["tag:k8s"],
                          "PrimaryRoutes": [], "AllowedIPs": ["100.64.0.45/32", "10.1.0.199/32"],
                          "TailscaleIPs": ["100.64.0.45"]}
        api = "homelab-ci-api.tail67beb.ts.net"
        ips = ["100.64.1.10", "fd7a:115c:a1e0::10"]
        vips = ["100.64.1.20/32", "fd7a:115c:a1e0::20/128"]
        allowed = [ips[0] + "/32", ips[1] + "/128", *vips]
        proxy = {"ID": "service-host", "Online": True, "DNSName": "homelab-ci-api-0.tail67beb.ts.net.",
                 "Tags": ["tag:homelab-ci-api"], "TailscaleIPs": ips, "AllowedIPs": allowed,
                 "PrimaryRoutes": vips}
        service_cases = {
            "verified proxy": [proxy],
            "proxy missing AAAA": [proxy],
            "proxy wrong type": [proxy],
            "v4 proxy": [dict(proxy, AllowedIPs=allowed[:-1], PrimaryRoutes=[])],
            "two proxies": [proxy, proxy],
            "proxy changed": [proxy],
            "proxy lost": [proxy],
            "proxy rejected after enable": [proxy],
            "proxy mismatched group": [proxy],
            "proxy dns failure": [proxy],
            "proxy unexpected DNS": [proxy],
            "proxy expired": [dict(proxy, Expired=True)],
            "proxy offline": [dict(proxy, Online=False)],
            "proxy tag": [dict(proxy, Tags=["tag:k8s"])],
            "proxy name": [dict(proxy, DNSName="other")],
            "proxy identity": [dict(proxy, TailscaleIPs=["100.64.1.11", ips[1]])],
            "proxy another VIP": [dict(proxy, AllowedIPs=allowed + ["100.64.1.21/32"])],
            "proxy LAN": [dict(proxy, AllowedIPs=allowed + ["10.1.0.0/24"])],
            "proxy host route": [dict(proxy, AllowedIPs=allowed + ["10.1.0.199/32"])],
            "proxy default": [dict(proxy, AllowedIPs=allowed + ["::/0"])],
            "proxy wide": [dict(proxy, AllowedIPs=allowed + ["100.64.1.0/24"])],
            "proxy primary": [dict(proxy, PrimaryRoutes=["10.1.0.0/24"])],
            "proxy plus competing peer": [proxy, competing_peer],
        }
        for name, peers, tag, ping, device, expected in (
                *((label, [expected_peer, *items], "tag:homelab-ci-apply", "success", "tailscale0",
                   label == "verified proxy") for label, items in service_cases.items()),
                ("valid", [expected_peer], "tag:homelab-ci-apply", "success", "tailscale0", True),
                ("no primary metadata", [dict(expected_peer, PrimaryRoutes=[])],
                 "tag:homelab-ci-apply", "success", "tailscale0", True),
                ("missing allowed route", [dict(expected_peer, PrimaryRoutes=[], AllowedIPs=["100.64.0.44/32"])],
                 "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("competing host route", [expected_peer, competing_peer], "tag:homelab-ci-apply",
                 "success", "tailscale0", False),
                ("competing route after enable", [expected_peer], "tag:homelab-ci-apply",
                 "success", "tailscale0", False),
                ("missing router", [], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("two routers", [expected_peer, expected_peer], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("wider route", [dict(expected_peer, PrimaryRoutes=["10.0.0.0/8"])], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("wrong router", [dict(expected_peer, DNSName="other")], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("wrong tag", [dict(expected_peer, Tags=["tag:ci"])], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("offline", [dict(expected_peer, Online=False)], "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("wrong identity", [expected_peer], "tag:homelab-ci-plan", "success", "tailscale0", False),
                ("multiple IPv4 addresses", [dict(expected_peer, TailscaleIPs=["100.64.0.44", "100.64.0.45"])],
                 "tag:homelab-ci-apply", "success", "tailscale0", False),
                ("unreachable", [expected_peer], "tag:homelab-ci-apply", "failed", "tailscale0", False),
                ("wrong device", [expected_peer], "tag:homelab-ci-apply", "success", "eth0", False)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                status = {"BackendState": "Running", "Self": {"Tags": [tag]},
                          "Peer": {str(i): peer for i, peer in enumerate(peers)}}
                group_ips = ips if name != "proxy mismatched group" else ["100.64.1.11", ips[1]]
                group = {"metadata": {"name": "homelab-ci-api"},
                         "spec": {"type": "egress" if name == "proxy wrong type" else "kube-apiserver",
                                  "replicas": 1, "tags": ["tag:homelab-ci-api"], "kubeAPIServer": {"mode": "auth"}},
                         "status": {"url": "https://" + api, "devices": [
                    {"hostname": "homelab-ci-api-0", "tailnetIPs": group_ips}]}}
                (Path(tmp) / "group.json").write_text(json.dumps(group))
                for kind, vip in zip(("A", "AAAA"), vips, strict=True):
                    record = {"Name": api + ".", "Class": "ClassINET", "Type": "Type" + kind, "Body": vip.split("/")[0]}
                    if name == "proxy unexpected DNS" and kind == "A":
                        record["Body"] = "100.64.1.22"
                    response = {"Name": api, "QueryType": kind, "Answers": [record],
                                "ResponseCode": "RCodeNameError" if name == "proxy dns failure" else "RCodeSuccess"}
                    if name == "proxy missing AAAA" and kind == "AAAA":
                        response["Answers"] = []
                    (Path(tmp) / f"{kind}.json").write_text(json.dumps(response))
                (Path(tmp) / "trace").touch()
                (Path(tmp) / "status.json").write_text(json.dumps(status))
                if name in {"proxy changed", "proxy lost", "proxy rejected after enable"}:
                    if name == "proxy lost":
                        del status["Peer"]["1"]
                    elif name == "proxy changed":
                        status["Peer"]["1"] = dict(proxy, ID="other")
                    else:
                        status["Peer"]["1"] = dict(proxy, AllowedIPs=allowed + ["10.1.0.0/24"])
                    (Path(tmp) / "updated.json").write_text(json.dumps(status))
                if name == "competing route after enable":
                    status["Peer"]["1"] = competing_peer
                    (Path(tmp) / "updated.json").write_text(json.dumps(status))
                result = subprocess.run(["bash", "-c", helper + "\n" + fixture, "test", tmp, str(CONFIG)],
                                        env=dict(os.environ, PING_RESULT=ping, DEVICE=device),
                                        capture_output=True, text=True, timeout=15, check=False)
                self.assertEqual(result.returncode == 0, expected, result.stderr)
                trace = (Path(tmp) / "trace").read_text().splitlines()
                if expected:
                    self.assertEqual((Path(tmp) / "verified").read_text(), "1" if name in service_cases else "0")
                    self.assertEqual(trace, ["status", "ping", "set", "--accept-routes=true", "status",
                                             "route 10.1.0.199", "route 10.1.0.200",
                                             "route 10.1.0.201", "route 10.1.0.202"])
                elif name in {"wrong device", "competing route after enable", "proxy changed", "proxy lost",
                              "proxy rejected after enable"}:
                    self.assertEqual(trace[-2:], ["set", "--accept-routes=false"])
                    if name == "competing route after enable":
                        self.assertNotIn("route 10.1.0.199", trace)
                else:
                    self.assertNotIn("set", trace)
                diagnostic = Path(tmp) / "cilium-route-check.log"
                if name in {"proxy missing AAAA", "proxy wrong type", "proxy dns failure"}:
                    self.assertEqual(trace, [])
                    self.assertEqual(diagnostic.read_text().strip(), "api-device-or-dual-stack-dns-mismatch")
                elif name in service_cases and trace == ["status"]:
                    details = json.loads(diagnostic.read_text())
                    self.assertTrue(all(type(v) in (int, bool) for v in details.values()))
                    self.assertEqual(details["routeOwnerCount"], len(peers))
                    self.assertEqual(details["lanOwnerCount"], 2 if name in {"proxy LAN", "proxy primary"} else 1)
                    self.assertEqual(details["verifiedApiCount"], {"two proxies": 2, "proxy plus competing peer": 1}.get(name, 0))
                elif trace == ["status"]:
                    expected_routers = [peer for peer in peers if peer["DNSName"] == expected_peer["DNSName"]]
                    details = json.loads(diagnostic.read_text())
                    self.assertEqual(details.pop("routeOwnerCount"), {
                        "missing allowed route": 0, "competing host route": 2,
                    }.get(name, sum(bool(peer["PrimaryRoutes"]) for peer in peers)))
                    self.assertEqual(details.pop("expectedRouterAllowedRouteMatches"),
                                     bool(expected_routers) and name != "missing allowed route")
                    self.assertEqual(details, {
                        "runnerReady": True,
                        "apiNameCount": 0, "apiDeviceCount": 0, "apiHostCount": 0, "apiRouteCount": 0, "verifiedApiCount": 0,
                        "lanOwnerCount": sum("10.1.0.0/24" in peer["AllowedIPs"] for peer in peers),
                        "runnerTagMatches": tag == "tag:homelab-ci-apply",
                        "primaryOwnerCount": sum(bool(peer["PrimaryRoutes"]) for peer in peers),
                        "expectedRouterCount": len(expected_routers),
                        "expectedRouterOnline": any(peer["Online"] for peer in expected_routers),
                        "expectedRouterTagMatches": any(peer["Tags"] == expected_peer["Tags"] for peer in expected_routers),
                        "expectedRouterRouteMatches": any(peer["PrimaryRoutes"] == expected_peer["PrimaryRoutes"] for peer in expected_routers),
                        "expectedRouterIPv4Count": sum(
                            ip.startswith("100.") for peer in expected_routers for ip in peer["TailscaleIPs"]
                        ),
                    })
                else:
                    self.assertFalse(diagnostic.exists())

    def test_talos_route_read_preserves_exit_code_and_redacts_transport_errors(self):
        source = STAGE.read_text()
        helper = "read_talos_routes() {" + source.split("read_talos_routes() {", 1)[1].split("\n}\n", 1)[0] + "\n}"
        fixture = """
set -euo pipefail
work="$1"
endpoint=fixture
talosctl() { echo "$diagnostic_message" >&2; return 31; }
diagnostic_message="$2"
read_talos_routes acer fixture
"""
        for message, category in (
                ("x509: certificate has expired or is not yet valid", "certificate-validity"),
                ("authentication handshake failed: tls: bad certificate", "tls"),
                ("rpc error: code = PermissionDenied", "authorization"),
                ("rpc error: code = NotFound", "resource-not-found"),
                ("context deadline exceeded", "timeout"),
                ("dial tcp: connection refused", "connection"),
                ("unrecognized transport failure", "unclassified")):
            with self.subTest(category=category), tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(
                    ["bash", "-c", helper + "\n" + fixture, "test", tmp, message + " private payload"],
                    text=True, capture_output=True, check=False, timeout=10,
                )
                self.assertEqual(result.returncode, 31)
                self.assertEqual(result.stdout + result.stderr, "")
                self.assertEqual((Path(tmp) / "cilium-route-check.log").read_text(), f"acer {category}\n")

    def test_upgrade_executor_requires_protected_inputs(self):
        source = STAGE.read_text()
        self.assertIn("platform-maintenance.py execute", source)
        self.assertIn("OCE_OCTELIUM_CLIENT_AUTH_TOKEN", source)
        self.assertIn("OCE_CONTROLPLANE_CONFIG_B64", source)
        self.assertIn("--receipt-dir \"$work/receipts\"", source)
        self.assertIn("--publish talos-api-ci.homelab:127.0.0.1:15000", source)

    def test_inspect_installs_clientless_kubeconfig_before_cluster_inspection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            bin_dir = path / "bin"
            bin_dir.mkdir()
            trace = path / "trace"
            bash = shutil.which("bash")

            def executable(name, source):
                candidate = bin_dir / name
                candidate.write_text("#!/bin/sh\n" + source)
                candidate.chmod(0o700)

            executable("gh", f"printf '%s\\n' {SHA}\n")
            executable("aws", "case \"$*\" in\n"
                       "  *get-bucket-versioning*) echo Enabled;;\n"
                       "  *get-bucket-encryption*) echo aws:kms;;\n"
                       "  *) exit 99;;\n"
                       "esac\n")
            executable("bash", "case \"$1\" in\n"
                       "  scripts/ci/install-kubeconfig.sh) echo kubeconfig >>\"$TRACE\"; exit 0;;\n"
                       "  scripts/ci/install-octelium-client.sh) echo client >>\"$TRACE\"; exit 0;;\n"
                       "esac\n"
                       f"exec '{bash}' \"$@\"\n")
            executable("python3", "if [ \"$1\" = -I ]; then shift; fi\n"
                       "case \"$1\" in\n"
                       "  -) cat >/dev/null; exit 0;;\n"
                       "  scripts/platform-maintenance.py) echo inspect >>\"$TRACE\"; exit 42;;\n"
                       "esac\nexit 99\n")
            executable("sudo", "cat >/dev/null\n")
            client = path / ".local/bin/octelium"
            client.parent.mkdir(parents=True)
            client.write_text("#!/bin/sh\nexit 0\n")
            client.chmod(0o700)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       HOME=str(path), TRACE=str(trace), GITHUB_ACTIONS="true",
                       GITHUB_REF="refs/heads/main", GITHUB_SHA=SHA,
                       EXPECTED_SHA=SHA, GITHUB_RUN_ID="123", RUN_STAGE="inspect",
                       OCTELIUM_AUTH_TOKEN="clientless-test-token",
                       OCE_OCTELIUM_CLIENT_AUTH_TOKEN="client-test-token",
                       OCE_TALOSCONFIG_B64="Zm9v")
            result = subprocess.run([bash, str(STAGE)], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 42, result.stderr)
            self.assertEqual(trace.read_text().splitlines(),
                             ["kubeconfig", "client", "inspect"])

    def test_cleanup_retains_attempt_before_running_firewall_helper(self):
        source = STAGE.read_text()
        self.assertLess(source.index('retain_result "$work/cleanup-attempt.json" cleanup-attempt'),
                        source.index('python3 scripts/network-policy-cleanup.py'))

    def load_cleanup_receipt(self, versions=None, markers=None, body=b"reviewed receipt",
                             content_length=..., truncated=False):
        key = f"openclaw-enterprise/platform/receipts/{SHA}/firewall-ownership/8.json"
        version = "reviewed-version"
        versions = versions if versions is not None else [
            {"Key": key, "VersionId": version, "IsLatest": True}]
        payload = {"IsTruncated": truncated, "Versions": versions,
                   "DeleteMarkers": markers if markers is not None else []}
        checksum = base64.b64encode(hashlib.sha256(b"reviewed receipt").digest()).decode()
        metadata = {"VersionId": version, "ServerSideEncryption": "aws:kms",
                    "ChecksumSHA256": checksum}
        if content_length is ...:
            metadata["ContentLength"] = len(body)
        elif content_length is not None:
            metadata["ContentLength"] = content_length
        source = STAGE.read_text()
        function = "load_receipt() {" + source.split("load_receipt() {", 1)[1].split("\n}\n", 1)[0] + "\n}"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            bin_dir = path / "bin"
            bin_dir.mkdir()
            encoder = bin_dir / "base64"
            encoder.write_text("#!/usr/bin/env python3\nimport base64, sys\n"
                               "sys.stdout.write(base64.b64encode(sys.stdin.buffer.read()).decode())\n")
            encoder.chmod(0o700)
            target = path / "receipt.json"
            trace = path / "trace"
            script = """set -euo pipefail
bucket=test-bucket
aws() {
  case "$2" in
    list-object-versions)
      [[ " $* " == *" --no-paginate "* ]] || return 90
      printf '%s\\n' "$TEST_VERSIONS" ;;
    get-object)
      printf 'get\\n' >>"$TEST_TRACE"
      [[ " $* " == *" --version-id $TEST_VERSION "* ]] || return 90
      printf '%s' "$TEST_BODY" >"${@: -1}" ;;
    head-object)
      printf 'head\\n' >>"$TEST_TRACE"
      [[ " $* " == *" --version-id $TEST_VERSION "* ]] || return 90
      printf '%s\\n' "$TEST_METADATA" ;;
    *) return 99 ;;
  esac
}
""" + function + '\nload_receipt "$TEST_KEY" "$TEST_TARGET"\n'
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}",
                       TEST_VERSIONS=json.dumps(payload), TEST_METADATA=json.dumps(metadata),
                       TEST_VERSION=version, TEST_KEY=key, TEST_TARGET=str(target),
                       TEST_TRACE=str(trace), TEST_BODY=body.decode())
            result = subprocess.run([shutil.which("bash"), "-c", script], env=env,
                                    capture_output=True, text=True, timeout=10)
            return result, target.read_bytes() if target.exists() else None, \
                trace.read_text().splitlines() if trace.exists() else []

    def test_cleanup_receipt_requires_one_checksums_verified_version(self):
        result, content, trace = self.load_cleanup_receipt()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(content, b"reviewed receipt")
        self.assertEqual(trace, ["head", "get"])

        key = f"openclaw-enterprise/platform/receipts/{SHA}/firewall-ownership/8.json"
        for versions, markers in (
                ([{"Key": key, "VersionId": "reviewed-version", "IsLatest": True},
                  {"Key": key, "VersionId": "older-version", "IsLatest": False}], []),
                ([{"Key": key, "VersionId": "reviewed-version", "IsLatest": True}],
                 [{"Key": key, "VersionId": "deleted-version", "IsLatest": False}])):
            with self.subTest(versions=versions, markers=markers):
                result, _, trace = self.load_cleanup_receipt(versions, markers)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, [])

        for truncated in (True, None, "unknown"):
            with self.subTest(truncated=truncated):
                result, _, trace = self.load_cleanup_receipt(truncated=truncated)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, [])

        result, _, trace = self.load_cleanup_receipt(body=b"changed receipt")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(trace, ["head", "get"])

        for content_length in (0, 1048577, None):
            with self.subTest(content_length=content_length):
                result, _, trace = self.load_cleanup_receipt(content_length=content_length)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(trace, ["head"])

    def test_cleanup_loads_both_receipts_before_firewall_helper(self):
        source = STAGE.read_text().split('  owned-cleanup)\n', 1)[1]
        helper = source.index('python3 scripts/network-policy-cleanup.py')
        ownership = source.index('load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${CAPTURE_RUN_ID}.json"')
        placement = source.index('load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json"')
        self.assertLess(ownership, placement)
        self.assertLess(placement, helper)
        self.assertIn('[[ "${CAPTURE_RUN_ID:-}" =~ ^[1-9][0-9]*$ ]]', source)
        self.assertIn('--capture-run-id "$CAPTURE_RUN_ID"', source)

    def test_canary_release_loads_current_cleanup_then_ownership_then_prior_placement(self):
        source = STAGE.read_text().split('  canary-admit|canary-release)\n', 1)[1].split(
            '  qualify)\n', 1)[0]
        cleanup = source.index('load_receipt "openclaw-enterprise/platform/${GITHUB_SHA}/${CLEANUP_RUN_ID}/cleanup.json"')
        ownership = source.index('load_receipt "openclaw-enterprise/platform/receipts/${GITHUB_SHA}/firewall-ownership/${capture_run_id}.json"')
        placement = source.index('load_receipt "openclaw-enterprise/platform/receipts/${evidence_source_sha}/placement.json"')
        helper = source.index('python3 -I scripts/network-policy-canary-node.py')
        self.assertLess(cleanup, ownership)
        self.assertLess(ownership, placement)
        self.assertLess(placement, helper)

    def test_canary_retains_attempt_before_mutating_node(self):
        source = STAGE.read_text()
        self.assertLess(source.index('retain_result "$work/canary-attempt.json"'),
                        source.index('python3 -I scripts/network-policy-canary-node.py'))

    def test_ownership_stages_only_dispatch_protected_source(self):
        source = STAGE.read_text()
        self.assertIn('python3 -I scripts/network-policy-ownership.py capture', source)
        self.assertIn('python3 -I scripts/network-policy-ownership.py approve', source)
        self.assertIn('--evidence-source-sha "${EVIDENCE_SOURCE_SHA:-}"', source)
        self.assertIn("--reviewed-snapshot-sha256", source)


class FirstWorkerReadinessTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(ROOT / "scripts/cilium-evacuate-worker.py"))

    def pod(self, name, node="zimaboard-1", namespace="app", labels=None, owner="owner", kind="ReplicaSet"):
        return {"metadata": {"name": name, "namespace": namespace, "uid": name, "labels": labels or {"app": "sample"},
                             "ownerReferences": [{"kind": kind, "uid": owner, "controller": True}]},
                "spec": {"nodeName": node}, "status": {"phase": "Running", "podIPs": [{"ip": "10.244.1.2"}],
                                                            "conditions": [{"type": "Ready", "status": "True"}]}}

    def required_survivors(self):
        return [self.pod("dns", namespace="kube-system", labels={"k8s-app": "kube-dns"}),
                self.pod("adguard", namespace="automation", labels={"app.kubernetes.io/name": "adguard"}),
                self.pod("core", namespace="harbor", labels={"app": "harbor", "component": "core", "release": "harbor"}),
                self.pod("router", namespace="tailscale", labels={
                    "tailscale.com/parent-resource": "homelab-exit-node", "tailscale.com/parent-resource-type": "connector"})]

    def service_state(self):
        service = {"metadata": {"namespace": "app", "name": "sample", "uid": "service"},
                   "spec": {"selector": {"app": "sample"}, "ipFamilies": ["IPv4"],
                            "ports": [{"name": "http", "port": 80, "targetPort": 8080}]}}
        group = {"addressType": "IPv4", "metadata": {"namespace": "app", "name": "sample-slice",
                              "labels": {"kubernetes.io/service-name": "sample"},
                              "ownerReferences": [{"kind": "Service", "uid": "service"}]},
                 "ports": [{"name": "http", "port": 8080, "protocol": "TCP"}],
                 "endpoints": [{"nodeName": "zimaboard-1", "addresses": ["10.244.1.2"], "conditions": {"ready": True},
                                "targetRef": {"kind": "Pod", "namespace": "app", "name": "survivor", "uid": "survivor"}}]}
        return service, group

    def test_survival_requires_current_ready_endpoint_ownership_address_and_ports(self):
        service, group = self.service_state()
        pods = self.required_survivors() + [self.pod("target", "zimaboard-0"), self.pod("survivor")]
        verify = self.api["survival_findings"]
        self.assertEqual(verify(pods, [service], [group]), [])
        cases = (
            ("stale Service UID", lambda row: row["metadata"]["ownerReferences"][0].update(uid="old-service")),
            ("stale Pod UID", lambda row: row["endpoints"][0]["targetRef"].update(uid="old-pod")),
            ("false readiness", lambda row: row["endpoints"][0]["conditions"].update(ready=False)),
            ("unknown readiness", lambda row: row["endpoints"][0]["conditions"].pop("ready")),
            ("terminating", lambda row: row["endpoints"][0]["conditions"].update(terminating=True)),
            ("wrong node", lambda row: row["endpoints"][0].update(nodeName="zimaboard-0")),
            ("wrong address", lambda row: row["endpoints"][0].update(addresses=["10.244.1.99"])),
            ("missing service port", lambda row: row.update(ports=[])),
            ("stale target port", lambda row: row["ports"][0].update(port=9090)),
        )
        for name, mutate in cases:
            with self.subTest(case=name):
                changed = json.loads(json.dumps(group))
                mutate(changed)
                self.assertRegex("\n".join(verify(pods, [service], [changed])), "Service app/sample port 80")
        service["spec"]["ports"][0]["targetPort"] = "web"
        self.assertRegex("\n".join(verify(pods, [service], [group])), "Service app/sample port 80")
        pods[-1]["spec"]["containers"] = [{"ports": [{"name": "web", "containerPort": 8080}]}]
        self.assertEqual(verify(pods, [service], [group]), [])

    def test_survival_reports_singletons_and_unready_replacements_without_services(self):
        pods = self.required_survivors() + [self.pod("target", "zimaboard-0")]
        verify = self.api["survival_findings"]
        self.assertRegex("\n".join(verify(pods, [], [])), "Pod app/target")
        survivor = self.pod("survivor")
        survivor["metadata"]["deletionTimestamp"] = "now"
        self.assertRegex("\n".join(verify(pods + [survivor], [], [])), "Pod app/target")
        survivor["metadata"].pop("deletionTimestamp")
        survivor["metadata"]["ownerReferences"][0]["uid"] = "another-controller"
        self.assertRegex("\n".join(verify(pods + [survivor], [], [])), "Pod app/target")
        target = pods[-1]
        target["metadata"]["ownerReferences"][0]["kind"] = "DaemonSet"
        self.assertEqual(verify(pods, [], []), [])
        self.assertRegex("\n".join(verify([], [], [])), "Required kube-system")

    def test_required_survivors_use_verified_live_selectors_without_services(self):
        verify = self.api["survival_findings"]
        self.assertEqual(verify(self.required_survivors(), [], []), [])
        for index in range(4):
            with self.subTest(required_pod=index):
                pods = self.required_survivors()
                pods[index]["spec"]["nodeName"] = "zimaboard-0"
                self.assertTrue(any(line.startswith("Required ") for line in verify(pods, [], [])))
                pods = self.required_survivors()
                pods[index]["metadata"]["labels"] = {"component": "core"}
                self.assertTrue(any(line.startswith("Required ") for line in verify(pods, [], [])))

    def test_unrelated_or_inactive_services_do_not_block_worker_readiness(self):
        service, group = self.service_state()
        pods = self.required_survivors() + [self.pod("survivor")]
        verify = self.api["survival_findings"]
        # A pre-existing unhealthy Service on another node is not an evacuation loss.
        self.assertEqual(verify(pods, [service], []), [])
        group["endpoints"] = None
        self.assertEqual(verify(pods, [service], [group]), [])
        inactive = json.loads(json.dumps(service))
        inactive["metadata"].update(name="inactive", uid="inactive-service")
        inactive["spec"]["selector"] = {"app": "inactive"}
        self.assertEqual(verify(pods, [inactive], []), [])
        target = self.pod("target", "zimaboard-0", labels={"app": "other"}, kind="DaemonSet")
        self.assertEqual(verify(pods + [target], [service, inactive], []), [])

    def test_stale_selector_cannot_hide_current_target_endpoint_dependency(self):
        service, group = self.service_state()
        target = self.pod("survivor", "zimaboard-0", labels={"app": "old-label"}, kind="DaemonSet")
        group["endpoints"][0]["nodeName"] = "zimaboard-0"
        findings = self.api["survival_findings"](self.required_survivors() + [target], [service], [group])
        self.assertRegex("\n".join(findings), "Service app/sample port 80")

    def test_each_service_family_and_portless_endpoint_must_survive(self):
        service, group = self.service_state()
        pods = self.required_survivors() + [self.pod("target", "zimaboard-0"), self.pod("survivor")]
        verify = self.api["survival_findings"]
        service["spec"]["ipFamilies"] = ["IPv4", "IPv6"]
        self.assertRegex("\n".join(verify(pods, [service], [group])), r"port 80 \(IPv6\)")
        v6 = json.loads(json.dumps(group))
        v6["addressType"] = "IPv6"
        v6["endpoints"][0]["addresses"] = ["fd00::2"]
        pods[-1]["status"]["podIPs"].append({"ip": "fd00::2"})
        self.assertEqual(verify(pods, [service], [group, v6]), [])
        wrong = json.loads(json.dumps(v6))
        wrong["addressType"] = "IPv4"
        self.assertRegex("\n".join(verify(pods, [service], [group, wrong])), r"port 80 \(IPv6\)")
        service["spec"]["ports"] = None
        group["ports"] = None
        v6["ports"] = None
        self.assertEqual(verify(pods, [service], [group, v6]), [])
        self.assertRegex("\n".join(verify(pods, [service], [group])), "IPv6 has no current Ready endpoint")

    def test_downtime_check_rejects_terminating_job_pods_and_unretained_or_unbound_claims(self):
        pod = self.pod("target", "zimaboard-0")
        pod["spec"]["volumes"] = [{"name": "data", "persistentVolumeClaim": {"claimName": "data"}}]
        pvc = {"metadata": {"namespace": "app", "name": "data", "uid": "claim-uid"},
               "status": {"phase": "Bound"}, "spec": {"volumeName": "volume"}}
        pv = {"metadata": {"name": "volume"}, "status": {"phase": "Bound"},
              "spec": {"persistentVolumeReclaimPolicy": "Retain",
                       "claimRef": {"namespace": "app", "name": "data", "uid": "claim-uid"}}}
        verify = self.api["downtime_findings"]
        findings, claims = verify([pod], [pvc], [pv])
        self.assertEqual(findings, [])
        self.assertEqual(claims, {("app", "data")})

        terminating = json.loads(json.dumps(pod))
        terminating["metadata"]["deletionTimestamp"] = "now"
        job = json.loads(json.dumps(pod))
        job["metadata"]["ownerReferences"] = [{"kind": "Job", "uid": "job", "controller": True}]
        findings, _ = verify([terminating, job], [pvc], [pv])
        self.assertRegex("\n".join(findings), "already terminating")
        self.assertRegex("\n".join(findings), "Active batch Job Pod")

        cases = (
            ([], [pv], "missing PVC"),
            ([dict(pvc, status={"phase": "Pending"})], [pv], "not Bound"),
            ([pvc], [], "no matching PersistentVolume"),
            ([pvc], [dict(pv, spec={**pv["spec"], "persistentVolumeReclaimPolicy": "Delete"})],
             "reclaim policy is not Retain"),
            ([dict(pvc, metadata={**pvc["metadata"], "deletionTimestamp": "now"})], [pv],
             "PVC app/data is already terminating"),
            ([dict(pvc, metadata={key: value for key, value in pvc["metadata"].items() if key != "uid"})], [pv],
             "matching Bound PersistentVolume claim reference"),
            ([pvc], [dict(pv, metadata={**pv["metadata"], "deletionTimestamp": "now"})],
             "matching Bound PersistentVolume claim reference"),
            ([pvc], [dict(pv, spec={**pv["spec"], "claimRef": {"namespace": "app", "name": "other", "uid": "claim-uid"}})],
             "matching Bound PersistentVolume claim reference"),
        )
        for bad_pvcs, bad_pvs, expected in cases:
            with self.subTest(expected=expected):
                findings, _ = verify([pod], bad_pvcs, bad_pvs)
                self.assertRegex("\n".join(findings), expected)

    def test_downtime_impact_lists_related_services_without_empty_selector_matches(self):
        target = self.pod("target", "zimaboard-0")
        target["metadata"]["uid"] = "target-uid"
        target["metadata"]["labels"] = {"app": "sample"}
        selected = {"metadata": {"namespace": "app", "name": "selected"},
                    "spec": {"selector": {"app": "sample"}}}
        empty = {"metadata": {"namespace": "app", "name": "empty"}, "spec": {}}
        slice_for_target = {"metadata": {"namespace": "app", "labels": {"kubernetes.io/service-name": "endpoint-only"}},
                            "endpoints": [{"targetRef": {"kind": "Pod", "uid": "target-uid"}}]}
        affected_pods, affected_services = self.api["target_impact"](
            [target], [selected, empty], [slice_for_target])
        self.assertEqual(affected_pods, ["app/target"])
        self.assertEqual(affected_services, ["app/endpoint-only", "app/selected"])

    def test_downtime_check_skips_survivor_gate_and_never_drains(self):
        check = self.api["check_first_worker"]
        read = mock.Mock(return_value=[])
        kube, main, hold = mock.Mock(), mock.Mock(), mock.Mock()
        helpers = {"run": mock.Mock(return_value=SHA), "check_main": main,
                   "require_manual_overlay": mock.Mock(), "require_nodes_and_daemonsets": mock.Mock(),
                   "complete": read, "get": mock.Mock(), "survival_findings": mock.Mock(
                       side_effect=AssertionError("survivor gate must not run")), "kube": kube}
        loaded = {"reviewed_sources": mock.Mock(return_value=[]), "verify_agentbox_hold": hold}
        with (mock.patch.dict(check.__globals__, helpers), mock.patch("runpy.run_path", return_value=loaded),
              mock.patch("builtins.print") as output):
            check(SHA, allow_downtime=True)
        self.assertEqual(main.call_args_list, [mock.call(SHA), mock.call(SHA)])
        hold.assert_called_once()
        kube.assert_not_called()
        output.assert_any_call(mock.ANY)
        self.assertTrue(any("Downtime impact" in str(call.args[0]) for call in output.call_args_list))
        self.assertTrue(any("no drain or evictions requested" in str(call.args[0]) for call in output.call_args_list))
        self.assertIn(mock.call("persistentvolumeclaims", "-A"), read.call_args_list)
        self.assertIn(mock.call("persistentvolumes"), read.call_args_list)

    def test_downtime_claim_consumer_inventory_includes_off_worker_mounts(self):
        target = self.pod("target", "zimaboard-0")
        target["spec"]["volumes"] = [{"persistentVolumeClaim": {"claimName": "data"}}]
        other = self.pod("other", "zimaboard-1")
        other["spec"]["volumes"] = [{"persistentVolumeClaim": {"claimName": "data"}}]
        consumers = self.api["claim_consumers"]([target, other], {("app", "data")})
        self.assertEqual(consumers[("app", "data")], {"app/target@zimaboard-0", "app/other@zimaboard-1"})

    def overlay(self):
        sources = [{"repoURL": "https://helm.cilium.io", "chart": "cilium", "targetRevision": "1.20.5",
                    "helm": {"releaseName": "cilium", "valueFiles": [
                        f"$values/clusters/homelab/platform/cilium/values-{name}.yaml" for name in ("migration", "homelab", "coexistence")]}},
                   {"repoURL": "https://github.com/Stuhlmuller/homelab.git", "targetRevision": "main", "ref": "values"}]
        app = {"spec": {"sources": sources, "syncPolicy": {"automated": {"enabled": False}}},
               "status": {"health": {"status": "Healthy"}, "sync": {"status": "Synced", "revisions": ["1.20.5", SHA]},
                          "operationState": {"phase": "Succeeded"}}}
        config = {"data": {"enable-policy": "never", "custom-cni-conf": "true", "routing-mode": "tunnel",
                           "tunnel-protocol": "vxlan", "tunnel-port": "8473", "kube-proxy-replacement": "false",
                           "enable-hubble": "false", "unmanaged-pod-watcher-interval": "0"}}
        return app, config, json.loads(json.dumps(sources))

    def test_local_overlay_is_manual_exact_main_and_not_the_pilot_or_node_cutover(self):
        verify = self.api["require_manual_overlay"]
        app, config, declared = self.overlay()
        verify(app, config, declared, SHA)
        for key in ("set-cilium-node-taints", "remove-cilium-node-taints", "set-cilium-node-status",
                    "enable-policy-secrets-sync", "enable-hubble", "unmanaged-pod-watcher-interval"):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    verify(app, {"data": {**config["data"], key: "true"}}, declared, SHA)
        for last in (None, "agentbox"):
            modified, config, _ = self.overlay()
            values = modified["spec"]["sources"][0]["helm"]["valueFiles"]
            values.pop()
            if last:
                values.append(f"$values/clusters/homelab/platform/cilium/values-{last}.yaml")
            with self.assertRaises(ValueError):
                verify(modified, config, modified["spec"]["sources"], SHA)
        cases = (
            ("autosync", lambda app, cfg: app["spec"]["syncPolicy"]["automated"].update(enabled=True)),
            ("different main", lambda app, cfg: app["status"]["sync"].update(revisions=["1.20.5", "b" * 40])),
            ("operation", lambda app, cfg: app.update(operation={"sync": {}})),
            ("cutover", lambda app, cfg: app["status"].update(resources=[{"kind": "CiliumNodeConfig"}])),
            ("pilot", lambda app, cfg: app["spec"]["sources"][0]["helm"]["valueFiles"].append("values-agentbox.yaml")),
            ("proxy replacement", lambda app, cfg: cfg["data"].update({"kube-proxy-replacement": "true"})),
            ("policy", lambda app, cfg: cfg["data"].update({"enable-policy": "always"})),
        )
        for name, mutate in cases:
            with self.subTest(case=name):
                app, config, declared = self.overlay()
                mutate(app, config)
                with self.assertRaises(ValueError):
                    verify(app, config, declared, SHA)

    def node_state(self):
        hosts = json.loads(CONFIG.read_text())["expectedStart"]["nodes"]
        nodes = [{"metadata": {"name": name, "labels": {}}, "spec": {},
                  "status": {"addresses": [{"type": "InternalIP", "address": info["address"]}], "conditions": [
                      {"type": key, "status": "True" if key == "Ready" else "False"}
                      for key in ("Ready", "MemoryPressure", "DiskPressure", "PIDPressure")]}} for name, info in hosts.items()]
        identities = [("kube-system", name) for name in ("cilium", "cilium-envoy", "kube-flannel", "kube-multus-ds")]
        identities += [("istio-system", "istio-cni-node"), ("istio-system", "ztunnel"), ("kube-system", "kube-proxy")]
        daemonsets = [{"metadata": {"namespace": namespace, "name": name, "uid": name, "generation": 1},
                       "spec": {"selector": {"matchLabels": {"app" if name == "ztunnel" else "k8s-app": name}}},
                       "status": {"observedGeneration": 1, "desiredNumberScheduled": 4, "currentNumberScheduled": 4,
                                  "updatedNumberScheduled": 4, "numberReady": 4, "numberAvailable": 4}}
                      for namespace, name in identities]
        daemonsets[-1]["spec"]["selector"]["matchLabels"]["tier"] = "node"
        pods = [self.pod(f"{ds['metadata']['name']}-{node}", node, ds["metadata"]["namespace"],
                         labels=ds["spec"]["selector"]["matchLabels"].copy(), owner=ds["metadata"]["uid"], kind="DaemonSet")
                for ds in daemonsets for node in hosts]
        return nodes, daemonsets, pods

    def test_istio_daemonsets_require_owner_bound_ready_pods_on_every_node(self):
        verify = self.api["require_nodes_and_daemonsets"]
        for name in ("istio-cni-node", "ztunnel"):
            for failure in ("missing DaemonSet", "wrong DaemonSet namespace", "three-node desired coverage",
                            "missing Pod", "unready Pod", "terminating Pod", "foreign owner",
                            "noncontroller owner", "wrong owner kind", "wrong Pod namespace",
                            "selector mismatch", "duplicate coverage"):
                with self.subTest(daemonset=name, failure=failure):
                    nodes, daemonsets, pods = self.node_state()
                    ds = next(row for row in daemonsets if row["metadata"]["name"] == name)
                    pod = next(row for row in pods if row["metadata"]["name"] == f"{name}-zimaboard-0")
                    if failure == "missing DaemonSet":
                        daemonsets.remove(ds)
                    elif failure == "wrong DaemonSet namespace":
                        ds["metadata"]["namespace"] = "other"
                    elif failure == "three-node desired coverage":
                        ds["status"].update({key: 3 for key in (
                            "desiredNumberScheduled", "currentNumberScheduled", "updatedNumberScheduled",
                            "numberReady", "numberAvailable")})
                        pods.remove(pod)
                    elif failure == "missing Pod":
                        pods.remove(pod)
                    elif failure == "unready Pod":
                        pod["status"]["conditions"][0]["status"] = "False"
                    elif failure == "terminating Pod":
                        pod["metadata"]["deletionTimestamp"] = "now"
                    elif failure == "foreign owner":
                        pod["metadata"]["ownerReferences"][0]["uid"] = "previous-daemonset"
                    elif failure == "noncontroller owner":
                        pod["metadata"]["ownerReferences"][0]["controller"] = False
                    elif failure == "wrong owner kind":
                        pod["metadata"]["ownerReferences"][0]["kind"] = "ReplicaSet"
                    elif failure == "wrong Pod namespace":
                        pod["metadata"]["namespace"] = "other"
                    elif failure == "selector mismatch":
                        pod["metadata"]["labels"] = {"unrelated": name}
                    elif failure == "duplicate coverage":
                        pod["spec"]["nodeName"] = "zimaboard-1"
                    with self.assertRaises(ValueError):
                        verify(nodes, daemonsets, pods)

    def test_istio_coverage_is_required_on_each_expected_node(self):
        for name in ("istio-cni-node", "ztunnel"):
            for node in self.api["NODES"]:
                with self.subTest(daemonset=name, node=node):
                    nodes, daemonsets, pods = self.node_state()
                    pods = [pod for pod in pods if pod["metadata"]["name"] != f"{name}-{node}"]
                    with self.assertRaisesRegex(ValueError, f"istio-system/{name} lacks current Ready Pods"):
                        self.api["require_nodes_and_daemonsets"](nodes, daemonsets, pods)

    def test_nodes_daemonsets_and_proxy_require_current_four_node_coverage(self):
        verify = self.api["require_nodes_and_daemonsets"]
        verify(*self.node_state())
        cases = (
            ("wrong target", lambda ns, ds, ps: ns[0]["status"]["addresses"][0].update(address="10.1.0.99")),
            ("cordoned", lambda ns, ds, ps: ns[0]["spec"].update(unschedulable=True)),
            ("pressure", lambda ns, ds, ps: ns[0]["status"]["conditions"][1].update(status="True")),
            ("migration label", lambda ns, ds, ps: ns[0]["metadata"]["labels"].update({"io.cilium.migration/cilium-default": "true"})),
            ("stale DS", lambda ns, ds, ps: ds[0]["status"].update(observedGeneration=0)),
            ("stale Pod owner", lambda ns, ds, ps: ps[0]["metadata"]["ownerReferences"][0].update(uid="old")),
            ("proxy absent", lambda ns, ds, ps: ps.pop()),
            ("proxy DS absent", lambda ns, ds, ps: ds.pop()),
            ("proxy stale DS", lambda ns, ds, ps: ds[-1]["status"].update(observedGeneration=0)),
            ("proxy foreign owner", lambda ns, ds, ps: ps[-1]["metadata"]["ownerReferences"][0].update(uid="old-proxy")),
            ("proxy noncontroller", lambda ns, ds, ps: ps[-1]["metadata"]["ownerReferences"][0].update(controller=False)),
            ("proxy wrong labels", lambda ns, ds, ps: ps[-1]["metadata"]["labels"].update(tier="other")),
            ("proxy selector drift", lambda ns, ds, ps: ds[-1]["spec"]["selector"]["matchLabels"].pop("tier")),
            ("extra node", lambda ns, ds, ps: ns.append(json.loads(json.dumps(ns[0])))),
            ("missing node", lambda ns, ds, ps: ns.pop()),
            ("unexpected node", lambda ns, ds, ps: ns[0]["metadata"].update(name="unexpected")),
            ("duplicate node", lambda ns, ds, ps: ns.__setitem__(0, json.loads(json.dumps(ns[1])))),
            ("duplicate DS", lambda ns, ds, ps: ds.append(json.loads(json.dumps(ds[0])))),
            ("duplicate proxy Pod", lambda ns, ds, ps: ps.append(json.loads(json.dumps(ps[-1])))),
        )
        for name, mutate in cases:
            with self.subTest(case=name):
                state = self.node_state()
                mutate(*state)
                with self.assertRaises(ValueError):
                    verify(*state)

    def test_check_only_uses_reads_and_one_server_dry_run_and_rechecks_main(self):
        check = self.api["check_first_worker"]
        read = mock.Mock(return_value=[])
        kube, main, hold = mock.Mock(), mock.Mock(), mock.Mock()
        helpers = {"run": mock.Mock(return_value=SHA), "check_main": main,
                   "require_manual_overlay": mock.Mock(), "require_nodes_and_daemonsets": mock.Mock(),
                   "complete": read, "get": mock.Mock(), "survival_findings": mock.Mock(return_value=[]), "kube": kube}
        loaded = {"reviewed_sources": mock.Mock(return_value=[]), "verify_agentbox_hold": hold}
        with (mock.patch.dict(check.__globals__, helpers), mock.patch("runpy.run_path", return_value=loaded),
              mock.patch("builtins.print")):
            check(SHA)
        self.assertEqual(main.call_args_list, [mock.call(SHA), mock.call(SHA)])
        hold.assert_called_once()
        self.assertEqual(kube.call_count, 1)
        self.assertEqual(kube.call_args.args[:2], ("drain", "zimaboard-0"))
        self.assertIn("--dry-run=server", kube.call_args.args)
        self.assertIn(mock.call("ciliumnodeconfigs", "-A"), read.call_args_list)
        diff = helpers["run"].call_args_list[1].args
        for dependency in ("scripts/cilium-evacuate-worker.py", "scripts/cilium-cutover-check.py",
                           "scripts/cilium-route-preflight.py", "flake.nix", "flake.lock"):
            self.assertIn(dependency, diff)

    def test_main_local_check_cannot_fall_through_to_protected_evacuation(self):
        entry = self.api["main"]
        for local in (False, True):
            with self.subTest(local=local):
                inspector, command = mock.Mock(), mock.Mock()
                args = ["evacuate", "--expected-sha", SHA] + (["--check"] if local else [])
                with (mock.patch.dict(os.environ, {}, clear=True), mock.patch("sys.argv", args),
                      mock.patch.dict(entry.__globals__, {"check_first_worker": inspector, "run": command})):
                    if local:
                        entry()
                        inspector.assert_called_once_with(SHA)
                    else:
                        with self.assertRaisesRegex(SystemExit, "protected workflow"):
                            entry()
                        inspector.assert_not_called()
                command.assert_not_called()

    def test_allow_downtime_requires_read_only_check_flag(self):
        with (mock.patch("sys.argv", ["evacuate", "--expected-sha", SHA, "--allow-downtime"]),
              mock.patch.dict(os.environ, {}, clear=True),
              self.assertRaises(SystemExit) as raised):
            self.api["main"]()
        self.assertEqual(raised.exception.code, 2)

    def test_readiness_stops_before_dry_run_for_drift_nodeconfig_and_lost_holds(self):
        check = self.api["check_first_worker"]
        for failure in ("main drift", "NodeConfig", "hold lost"):
            with self.subTest(failure=failure):
                kube = mock.Mock()
                read = mock.Mock(return_value=[{}] if failure == "NodeConfig" else [])
                hold = mock.Mock(side_effect=ValueError("hold lost") if failure == "hold lost" else None)
                helpers = {"run": mock.Mock(return_value=SHA), "get": mock.Mock(), "complete": read, "kube": kube,
                           "check_main": mock.Mock(side_effect=ValueError("main drift") if failure == "main drift" else None),
                           "require_manual_overlay": mock.Mock(), "require_nodes_and_daemonsets": mock.Mock()}
                with (mock.patch.dict(check.__globals__, helpers), mock.patch("runpy.run_path", return_value={
                        "reviewed_sources": mock.Mock(return_value=[]), "verify_agentbox_hold": hold})):
                    with self.assertRaisesRegex(ValueError, failure):
                        check(SHA)
                kube.assert_not_called()

    def test_dependency_drift_is_rejected_before_loading_helpers_or_reading_cluster(self):
        check = self.api["check_first_worker"]
        query = mock.Mock()
        failure = subprocess.CalledProcessError(1, ["git", "diff", "--exit-code"])
        with (mock.patch.dict(check.__globals__, {
                "run": mock.Mock(side_effect=[SHA, failure]), "check_main": mock.Mock(),
                "get": query, "kube": query, "complete": query}), mock.patch("runpy.run_path") as load):
            with self.assertRaises(subprocess.CalledProcessError):
                check(SHA)
        query.assert_not_called()
        load.assert_not_called()

    def test_inventory_lists_must_be_complete(self):
        complete = self.api["complete"]
        for response in ({"metadata": {"continue": "next"}, "items": []},
                         {"metadata": {"remainingItemCount": 1}, "items": []},
                         {"items": None}):
            with self.subTest(response=response), mock.patch.dict(complete.__globals__, {"get": lambda *_: response}):
                with self.assertRaisesRegex(ValueError, "complete Kubernetes list"):
                    complete("pods", "-A")


if __name__ == "__main__":
    unittest.main()
