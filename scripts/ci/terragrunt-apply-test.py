#!/usr/bin/env python3
"""Exercise the actual apply shell offline; no cloud CLI is on the fixture PATH."""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SOURCE = Path(__file__).parent
FIXTURE_SHA = "f" * 40
REGISTRATION_PLAN_SPEC = importlib.util.spec_from_file_location(
    "argocd_registration_plan_check", SOURCE / "argocd-registration-plan-check.py")
REGISTRATION_PLAN_CHECK = importlib.util.module_from_spec(REGISTRATION_PLAN_SPEC)
REGISTRATION_PLAN_SPEC.loader.exec_module(REGISTRATION_PLAN_CHECK)
OIDC_ENVIRONMENT = {
    "ARM_CLIENT_ID": "fixture", "ARM_TENANT_ID": "fixture", "ARM_USE_OIDC": "true",
    "ARM_USE_CLI": "false", "ARM_USE_MSI": "false",
    "ACTIONS_ID_TOKEN_REQUEST_URL": "https://example.invalid/oidc",
    "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "fixture",
}
APPS = ["external-secrets", "cert-manager", "istio", "platform-storage"]
TRAEFIK_APPS = ["cert-manager", "istio", "tailscale"]
ADGUARD_APPS = ["external-secrets", "tailscale", "traefik", "tailnet-dns", "platform-storage",
                "platform-image-policy", "argocd-image-updater"]
CRDS = ["externalsecrets.external-secrets.io", "clustersecretstores.external-secrets.io",
        "authorizationpolicies.security.istio.io", "virtualservices.networking.istio.io"]
PROJECT = {"spec": {
    "sourceRepos": ["https://github.com/Stuhlmuller/homelab.git",
                    "harbor.stinkyboi.com/mirror/helm"],
    "destinations": [{"namespace": "langfuse", "server": "https://kubernetes.default.svc"}],
    "clusterResourceWhitelist": [{"group": "", "kind": "Namespace"}],
}}
TRAEFIK_PROJECT = {"spec": {
    "sourceRepos": ["https://github.com/Stuhlmuller/homelab.git",
                    "harbor.stinkyboi.com/mirror/helm"],
    "destinations": [{"namespace": "traefik", "server": "https://kubernetes.default.svc"}],
    "clusterResourceWhitelist": [{"group": "", "kind": "Namespace"}],
}}

# Every external operation is enumerated. Real Python and jq evaluate production
# guards; these stubs only provide inputs and verify saved-plan sequencing.
STUB = r'''
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(os.environ["FIXTURE_ROOT"])
config = json.loads((root / "fixture.json").read_text())
args = sys.argv[1:]
tool = Path(sys.argv[0]).name
assert "GH_TOKEN" not in os.environ
cwd = str(Path.cwd().relative_to(root))
units = {
    "IaC/homelab/us-west-2/bootstrap/argocd": "bootstrap",
    "IaC/homelab/us-west-2/shared/aws-ssm-parameters": "ssm",
    "IaC/homelab/us-west-2/apps/langfuse/blob-storage": "s3",
    "IaC/homelab/us-west-2/operator/media-backup-storage": "media-storage",
    "IaC/homelab/us-west-2/operator/application-backup-storage": "archive-bucket",
    "IaC/homelab/us-west-2/shared/kubernetes-node-labels": "nodes",
    "IaC/homelab/us-west-2/shared/kubernetes-secrets": "secrets",
    "IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth": "secret",
    "IaC/homelab/us-west-2/apps": "apps",
    "IaC/homelab/us-west-2/apps/langfuse/argocd": "repair",
    "IaC/homelab/us-west-2/apps/fleet/argocd": "repair",
    "IaC/homelab/us-west-2/apps/mastodon/argocd": "repair",
    "IaC/homelab/us-west-2/apps/traefik/argocd": "repair",
    "IaC/homelab/us-west-2/apps/uptime-kuma/argocd": "repair",
}
unit = units.get(cwd, cwd)
retired_units = config.get("retired_units", {})

def retirement_app(name):
    return {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "metadata": {
        "name": name, "namespace": "argocd", "finalizers": ["resources-finalizer.argocd.argoproj.io"],
    }}

def event(name):
    with (root / "calls.jsonl").open("a") as log:
        log.write(json.dumps({"event": name, "tool": tool, "args": args}) + "\n")
    if config.get("fail") == name:
        sys.exit(23)

def unexpected():
    event("UNEXPECTED")
    sys.exit(99)

def plan(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    actions = (["no-op"] if config.get("existing_only_noop") or config.get("full_reconcile_noop") else
               ["delete", "create"] if config.get("replacement") else ["create"])
    if unit == "apps" and "registration_changes" in config:
        path.write_text(json.dumps({"unit": unit, "resource_changes": config["registration_changes"]}))
        if "other_registration_changes" in config:
            other = path.parent.parent / "other" / "tfplan.json"
            other.parent.mkdir(parents=True, exist_ok=True)
            other.write_text(json.dumps({"unit": unit, "resource_changes": config["other_registration_changes"]}))
        return
    path.write_text(json.dumps({"unit": unit, "resource_changes": [
        {"type": "kubernetes_manifest", "change": {"actions": actions}}
    ] if unit == "apps" else []}))

def checked(path):
    data = path.read_bytes()
    assert path.name == ("tfplan" if unit == "apps" else "plan.out")
    assert json.loads(data)["unit"] == unit
    receipt = path.with_suffix(".json.checked")
    assert receipt.read_text() == hashlib.sha256(data).hexdigest()

def bulk_apply():
    if not config.get("simulate_bulk_units"):
        event(unit + ".apply")
        return
    for number in (1, 2):
        result = subprocess.run(["bash", str(root / "scripts/ci/terragrunt-current-main.sh")],
                                env=dict(os.environ, FIXTURE_BULK_UNIT="1"),
                                text=True, capture_output=True, check=False)
        if result.returncode:
            sys.stderr.write(result.stderr)
            sys.exit(result.returncode)
        event(f"{unit}.unit{number}.apply")

if tool == "git":
    if args[:1] == ["-C"]:
        assert args[1] == str(root)
        args = args[2:]
    if args[:2] == ["ls-remote", "--exit-code"]:
        assert args[2:] == ["https://github.com/Stuhlmuller/homelab.git", "refs/heads/main"]
        name = "unit.main.check" if os.environ.get("FIXTURE_BULK_UNIT") else "main.check"
        event(name)
        checks = sum(json.loads(line)["event"] == name
                     for line in (root / "calls.jsonl").read_text().splitlines())
        threshold = config.get("stale_at_unit" if name == "unit.main.check" else "stale_at", 1000)
        print(("e" * 40 if checks >= threshold else config["sha"])
              + "\trefs/heads/main")
    elif args == ["rev-parse", "--abbrev-ref", "origin/HEAD"]:
        print("origin/main")
    elif args[:1] == ["rev-parse"]:
        if args == ["rev-parse", "--show-toplevel"]:
            print(root)
        elif args[:3] == ["rev-parse", "--verify", "--quiet"]:
            print({"main": "base", "HEAD": "head"}.get(args[3], args[3].removesuffix("^{commit}")))
        else:
            unexpected()
    elif args[:2] == ["cat-file", "-e"]:
        pass
    elif args[:1] == ["show"] and args[1].endswith(":IaC/terragrunt.stack.hcl"):
        if config.get("inventory_error"):
            print('unit "partial" {\n  path = "live/argocd-apps/partial"\n}')
            sys.exit(23)
        if args[1] == "base:IaC/terragrunt.stack.hcl":
            for name in retired_units:
                print(f'unit "{name}" {{\n  path = "live/argocd-apps/{name}"\n}}')
    elif args[:2] == ["diff", "--name-only"]:
        pass
    else:
        unexpected()
elif tool == "kubectl":
    if args[:3] == ["-n", "argocd", "get"] and args[3] == "application" and args[5:] == ["--ignore-not-found", "-o", "json"]:
        name = args[4]
        assert name in retired_units
        event(f"retirement.{name}.live")
        if name in config.get("retirement_live_apps", []):
            print(json.dumps(retirement_app(name)))
    elif args[:5] == ["--request-timeout=15s", "-n", "argocd", "get", "applications"]:
        assert args[-3:] == ["--ignore-not-found", "-o", "name"]
        event("retirement.dependencies")
        for name in args[5:-3]:
            if name in config.get("retirement_live_apps", []):
                print("application.argoproj.io/" + name)
    elif args == ["--request-timeout=15s", "get", "namespace", "octelium", "--ignore-not-found", "-o", "name"]:
        event("retirement.namespace")
        if config.get("octelium_namespace"):
            print("namespace/octelium")
    elif args[:2] == ["--request-timeout=15s", "-n"] and args[2] in ("octelium", "octelium-storage") and args[3:] == ["get", "pvc", "-o", "json"]:
        event("retirement.claims")
        print('{"items":[]}')
    elif args == ["--request-timeout=15s", "get", "pv", "-o", "json"]:
        event("retirement.volumes")
        print('{"items":[]}')
    elif args == ["-n", "argocd", "get", "appproject",
                "homelab-workloads" if config["target"] in ("codex-cloud-signer", "adguard") else "homelab", "-o", "json"]:
        event("preflight.project")
        print(json.dumps(config["project"]))
    elif args == ["-n", "argocd", "get", "applications", "-o", "json"]:
        event("apps.live")
        print(json.dumps({"items": [{"metadata": {"name": name}} for name in config["live_apps"]]}))
    elif args == ["-n", "argocd", "get", "applications", *config["app_names"], "-o", "json"]:
        event("preflight.apps")
        print(json.dumps({"items": config["apps"]}))
    elif args == ["wait", "--for=condition=Established", "--timeout=0s",
                  *["crd/" + name for name in config["crds"]]]:
        event("preflight.crds")
    elif args == ["wait", "--for=condition=Ready", "--timeout=0s", "clustersecretstore/aws-ssm"]:
        event("preflight.store")
    elif args == ["wait", "--for=condition=Ready", "--timeout=0s", "clusterissuer/letsencrypt-cloudflare"]:
        event("preflight.issuer")
    elif args == ["get", "clustersecretstore", "aws-ssm", "-o", "json"]:
        event("preflight.store_scope")
        print(json.dumps(config["store"]))
    elif args == ["get", "storageclass", "nfs-default", "-o", "name"]:
        event("preflight.storage")
    elif args == ["-n", "traefik", "get", "deployment", "traefik", "-o", "json"]:
        event("preflight.traefik_deployment")
        print(json.dumps(config["traefik_deployment"]))
    elif args == ["-n", "traefik", "get", "certificate", "traefik", "-o", "json"]:
        event("preflight.traefik_certificate")
        print(json.dumps(config["traefik_certificate"]))
    elif args == ["get", "node", "acer", "-o", "json"]:
        event("preflight.node")
        print(json.dumps(config["node"]))
    elif args == ["get", "namespace", "monitoring", "-o", "name"]:
        event("preflight.namespace")
    elif args == ["get", "namespace", "automation", "-o", "name"]:
        event("preflight.namespace")
    elif args == ["get", "storageclass", "codex-cloud-signer-local", "-o", "name"]:
        event("preflight.local_storage")
    elif args == ["get", "pv", "codex-cloud-signer-local", "-o", "name"]:
        event("preflight.local_volume")
    elif args == ["apply", "-f", "clusters/homelab/apps/external-secrets/namespace.yaml"]:
        event("namespace.apply")
    elif args == ["-n", "external-secrets", "get", "secret", "aws-ssm-auth"]:
        event("secret.get")
    else:
        unexpected()
elif tool == "aws":
    expected = ["ssm", "describe-parameters", "--region", "us-west-2", "--parameter-filters"]
    if args[:5] != expected or args[6:] != ["--query", "Parameters[0].Name", "--output", "text"]:
        unexpected()
    event("ssm.lookup")
    print(args[5].split("Values=", 1)[1])
elif tool == "conftest":
    if args[:2] != ["test", "--policy"] or args[3:5] != ["--output", "github"]:
        unexpected()
    for name in args[5:]:
        path = Path(name)
        data = path.read_bytes()
        event(json.loads(data)["unit"] + ".policy")
        Path(str(path) + ".checked").write_text(hashlib.sha256(data).hexdigest())
elif tool == "terragrunt":
    command = [arg for arg in args if arg != "--log-disable"]
    if command == ["stack", "generate"] and cwd == "IaC":
        event("generate")
        for name in ("langfuse", "fleet", "mastodon", "traefik", "nofx", "codex-cloud-signer", "adguard", *([config["target"]] if config["target"] in {"immich", "sure", "uptime-kuma", "public-tunnel"} else [])):
            if name != config.get("missing_target"):
                path = root / "IaC/homelab/us-west-2/apps" / name / "argocd/terragrunt.hcl"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                stack = path.parent.parent / "terragrunt.stack.hcl"
                with stack.open("a") as out:
                    out.write('unit "app" {\n  path = "argocd"\n}\n')
    elif command == ["find", "--filter-affected", "--json", "--log-level", "warn"] and cwd == ".":
        selected = config.get("affected_units")
        if selected is None:
            deployment = root / "IaC/homelab/us-west-2"
            selected = [str(path.parent.relative_to(root)) for path in deployment.rglob("terragrunt.hcl")]
        print(json.dumps([{"type": "unit", "path": path} for path in selected]))
    elif command == ["init", "-no-color"]:
        event(unit + ".init")
    elif command == ["state", "list", "-no-color"]:
        event(unit + ".state")
        if unit == "bootstrap":
            print("helm_release.this")
        elif unit == "secret":
            print("kubernetes_secret_v1.this")
        elif unit != "ssm":
            unexpected()
    elif command[:2] == ["import", "-no-color"] and unit == "ssm":
        assert command[2] == 'aws_ssm_parameter.this["' + command[3] + '"]'
        assert command[3] in ["/homelab/github-actions-runner/registration-token",
                              "/homelab/cordium/agent-auth-token",
                              "/homelab/cordium-runners/github-app-private-key",
                              "/homelab/cordium-runners/auth-token"]
        event("ssm.import")
    elif command == ["run", "--", "untaint", "-no-color", "kubernetes_manifest.this"]:
        event("repair.untaint")
    elif command[:2] == ["plan", "-out"] and command[3] == "-no-color":
        if unit == "ssm" and config["target"] == "sure":
            assert command[4:] == [
                '-target=aws_ssm_parameter.generated["/homelab/sure/postgres-admin-password"]',
                '-target=aws_ssm_parameter.generated["/homelab/sure/postgres-app-password"]',
                '-target=aws_ssm_parameter.generated["/homelab/sure/secret-key-base"]',
            ]
        else:
            assert command[4:] == []
        event(unit + ".plan")
        plan(Path(command[2]))
    elif command[:2] == ["show", "-json"] and len(command) == 3:
        event(unit + ".show")
        print(Path(command[2]).read_text(), end="")
    elif command[:2] == ["apply", "-no-color"] and len(command) == 3:
        event(unit + ".apply")
        if unit == "bootstrap":
            assert command[2] == "-auto-approve"
        else:
            checked(Path(command[2]))
    elif command[:2] == ["run", "--all"] and "--filter-allow-destroy" in command:
        assert "--non-interactive" in command and "--filter-affected" in command
        filters = [command[index + 1] for index, arg in enumerate(command) if arg == "--filter"]
        name, = [name for name in retired_units if f"!./IaC/live/argocd-apps/{name}" not in filters]
        unit = f"retirement.{name}"
        path = Path(command[command.index("--out-dir") + 1]) / "@main" / "IaC/live/argocd-apps" / name / "tfplan.tfplan"
        tail = command[command.index("--") + 1:]
        if tail == ["plan", "-refresh=false", "-no-color"]:
            event(unit + ".plan")
            changes = []
            if retired_units[name]:
                app = retirement_app(name)
                changes.append({"address": "kubernetes_manifest.this", "mode": "managed", "type": "kubernetes_manifest",
                                "change": {"actions": ["delete"], "before": {"manifest": app, "object": app}}})
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"unit": unit, "resource_changes": changes}))
            plan_json = Path(command[command.index("--json-out-dir") + 1]) / path.relative_to(path.parents[5]).with_suffix(".json")
            plan_json.parent.mkdir(parents=True)
            plan_json.write_bytes(path.read_bytes())
        elif tail == ["apply", "-no-color"]:
            plan_json = path.parents[5].parent / "json" / path.relative_to(path.parents[5]).with_suffix(".json")
            assert Path(str(plan_json) + ".checked").read_text() == hashlib.sha256(path.read_bytes()).hexdigest()
            event(unit + ".apply")
        else:
            unexpected()
    elif command[:2] == ["run", "--all"]:
        filters = [command[index + 1] for index, arg in enumerate(command) if arg == "--filter"]
        assert filters and all(target.startswith("./") for target in filters)
        target = filters[0].removeprefix("./")
        if target.endswith("/azuread"):
            assert filters == ["./fleet/azuread"]
            unit = "azure"
        elif unit == "apps" and config["target"]:
            assert filters == ["./" + config["target"] + "/argocd"]
        elif unit == "apps":
            assert all(path.endswith("/argocd") for path in filters)
            if config.get("existing_argocd_only") == "true":
                assert filters == sorted("./" + app + "/argocd" for app in config["live_apps"])
        elif unit == "secrets":
            assert filters == ["./external-secrets-aws-ssm-auth"]
        assert "--non-interactive" in command and "--parallelism" in command
        tail = command[command.index("--") + 1:]
        if unit == "apps":
            path = Path(command[command.index("--out-dir") + 1]) / ("apps/argocd" if config.get("existing_argocd_only") == "true" else target) / "tfplan"
            if tail == ["plan", "-no-color"]:
                assert command[command.index("--json-out-dir") + 1] == str(path.parents[2])
                event("apps.plan")
                plan(path)
                path.with_suffix(".json").write_bytes(path.read_bytes())
            elif tail == ["apply", "-no-color"]:
                checked(path)
                bulk_apply()
            else:
                unexpected()
        elif unit in ("azure", "secrets") and tail == ["apply", "-no-color", "-auto-approve"]:
            bulk_apply()
        else:
            unexpected()
    else:
        unexpected()
else:
    unexpected()
'''


class TerragruntApplyTest(unittest.TestCase):
    def run_apply(self, target="langfuse", repair="false", scope="false", **overrides):
        project = json.loads(json.dumps(PROJECT))
        app_names = APPS
        crds = CRDS
        if target in ("fleet", "mastodon"):
            project["spec"]["destinations"][0]["namespace"] = target
            project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
            if target == "fleet":
                app_names = [*APPS, "traefik"]
            else:
                app_names = [*APPS, "octelium-public"]
                project["spec"]["clusterResourceWhitelist"] += [
                    {"group": "", "kind": "PersistentVolume"},
                    {"group": "storage.k8s.io", "kind": "StorageClass"},
                ]
        elif target == "public-tunnel":
            project["spec"]["destinations"][0]["namespace"] = target
            project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
        elif target == "immich":
            project["spec"]["destinations"][0]["namespace"] = target
            project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
            project["spec"]["clusterResourceWhitelist"] += [
                {"group": "", "kind": "PersistentVolume"},
                {"group": "storage.k8s.io", "kind": "StorageClass"},
            ]
            app_names = [*APPS, "traefik", "tailnet-dns"]
        elif target == "sure":
            project["spec"]["destinations"][0]["namespace"] = target
            project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
            app_names = [*APPS, "traefik", "tailnet-dns"]
        elif target == "uptime-kuma":
            project["spec"]["destinations"][0]["namespace"] = "monitoring"
            project["spec"]["clusterResourceWhitelist"] += [
                {"group": "", "kind": "PersistentVolume"},
                {"group": "storage.k8s.io", "kind": "StorageClass"},
            ]
            app_names = [*APPS, "prometheus", "traefik"]
        elif target in ("codex-cloud-signer", "adguard"):
            project["spec"]["destinations"][0]["namespace"] = "automation"
            project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
            project["spec"]["clusterResourceWhitelist"] = []
            app_names = ADGUARD_APPS if target == "adguard" else [
                "external-secrets", "tailscale", "traefik", "platform-storage"]
            crds = CRDS[:2]
        elif target == "traefik":
            project = json.loads(json.dumps(TRAEFIK_PROJECT))
            app_names = TRAEFIK_APPS
            crds = ["certificates.cert-manager.io", "clusterissuers.cert-manager.io",
                    "authorizationpolicies.security.istio.io"]
        config = {"target": target, "sha": FIXTURE_SHA, "project": project,
                  "full_reconcile_noop": not target and overrides.get("existing_argocd_only") != "true",
                  "live_apps": ["langfuse", "fleet", "mastodon", "traefik", "nofx", "codex-cloud-signer", "adguard"],
                  "traefik_deployment": {"metadata": {"generation": 4}, "spec": {"replicas": 1},
                      "status": {"observedGeneration": 4, "updatedReplicas": 1,
                                 "readyReplicas": 1, "availableReplicas": 1}},
                  "traefik_certificate": {"metadata": {"generation": 2},
                      "spec": {"secretName": "traefik-tls", "dnsNames": ["*.stinkyboi.com"]},
                      "status": {"conditions": [{"type": "Ready", "status": "True", "observedGeneration": 2}]}},
                  "app_names": app_names, "crds": crds,
                  "node": {"status": {"conditions": [{"type": "Ready", "status": "True"}]}},
                  "store": {"spec": {"conditions": [{"namespaces": ["automation" if target in ("codex-cloud-signer", "adguard") else "monitoring" if target == "uptime-kuma" else target]}]}},
                  "apps": [{"metadata": {"name": name}, "status": {
                      "sync": {"status": "Synced"}, "health": {"status": "Healthy"}
                  }} for name in app_names], **overrides}
        with tempfile.TemporaryDirectory(prefix="terragrunt-apply-test-") as tmp:
            root = Path(tmp).resolve()
            binaries = root / "bin"
            binaries.mkdir()
            for name in ("bash", "dirname", "find", "rm", "grep", "sort", "sed",
                         "awk", "comm", "cat", "mktemp", "jq", "python3"):
                executable = shutil.which(name)
                self.assertIsNotNone(executable, name + " is required for this offline test")
                (binaries / name).symlink_to(executable)
            for name in ("git", "terragrunt", "kubectl", "aws", "conftest", "helm"):
                path = binaries / name
                path.write_text(f"#!{sys.executable}\n" + STUB)
                path.chmod(0o700)
            scripts = root / "scripts/ci"
            scripts.mkdir(parents=True)
            for name in ("terragrunt-apply.sh", "terragrunt-filter-base.sh",
                         "terragrunt-current-main.sh", "argocd-registration-plan-check.py",
                         "terragrunt-affected-units.py", "octelium-dataplane-plan-check.py",
                         "descheduler-release-check.py", "descheduler-policy-check.py", "harbor-chart-publish.py"):
                shutil.copyfile(SOURCE / name, scripts / name)
            for name in ("network-policy-candidate-report.py", "network-policy-cleanup.py", "platform-maintenance.py"):
                shutil.copyfile(SOURCE.parent / name, scripts.parent / name)
            for unit in ("homelab/us-west-2/bootstrap/argocd",
                         "homelab/us-west-2/shared/aws-ssm-parameters",
                         "homelab/us-west-2/apps/langfuse/blob-storage",
                         "homelab/us-west-2/operator/media-backup-storage",
                         "homelab/us-west-2/operator/application-backup-storage",
                         "homelab/us-west-2/shared/kubernetes-node-labels",
                         "homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth",
                         "homelab/us-west-2/apps/fleet/azuread"):
                directory = root / "IaC" / unit
                directory.mkdir(parents=True, exist_ok=True)
                (directory / "terragrunt.hcl").touch()
                stack = directory.parent / "terragrunt.stack.hcl"
                with stack.open("a") as out:
                    out.write(f'unit "fixture" {{\n  path = "{directory.name}"\n}}\n')
            (root / "fixture.json").write_text(json.dumps(config))
            environment = {"PATH": str(binaries), "FIXTURE_ROOT": str(root),
                           "RUNNER_TEMP": str(root), "APPLY_BASE_SHA": "base",
                           "APPLY_HEAD_SHA": "head", "GITHUB_EVENT_NAME": "workflow_dispatch",
                           "TERRAGRUNT_ARGOCD_APP": target,
                           "TERRAGRUNT_RETIRE_ARGOCD_APP": config.get("retire_app", ""),
                           "TERRAGRUNT_EXISTING_ARGOCD_ONLY": config.get("existing_argocd_only", "false"),
                           "TERRAGRUNT_REPAIR_ARGOCD_APP_STATE": repair,
                           "TERRAGRUNT_APPLICATION_BACKUP_STORAGE": scope}
            if not config.get("without_azuread"):
                environment.update(config.get("azuread_environment", {
                    "ARM_CLIENT_ID": "fixture", "ARM_CLIENT_SECRET": "fixture",
                    "ARM_TENANT_ID": "fixture",
                }))
            if config.get("github_actions"):
                environment.update(GITHUB_ACTIONS="true", GITHUB_SHA=FIXTURE_SHA,
                                   GITHUB_REF="refs/heads/main", GITHUB_REPOSITORY="Stuhlmuller/homelab")
            result = subprocess.run(
                [str(binaries / "bash"), str(scripts / "terragrunt-apply.sh")],
                cwd=root, env=environment,
                text=True, capture_output=True, timeout=15, check=False)
            calls_file = root / "calls.jsonl"
            calls = [json.loads(line) for line in calls_file.read_text().splitlines()] if calls_file.exists() else []
            self.assertNotIn("UNEXPECTED", [call["event"] for call in calls], result.stderr)
            self.assertNotIn("Traceback", result.stderr, result.stderr)
            self.assertFalse(list((root / "IaC").rglob("plan.out")))
            self.assertFalse(list(root.glob("homelab-langfuse-plan.*")))
            self.assertFalse(list(root.glob("homelab-openclaw-archive-plan.*")))
            self.assertFalse(list(root.glob("terragrunt-argocd-apps.*")))
            return result, [call["event"] for call in calls]

    def test_langfuse_requires_the_harbor_chart_repository_before_any_write(self):
        project = copy.deepcopy(PROJECT)
        project["spec"]["sourceRepos"][1] = "ghcr.io/langfuse/langfuse-k8s/charts"
        result, events = self.run_apply(project=project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ["generate", "preflight.project"])

    def test_app_template_upstream_alone_cannot_authorize_apply(self):
        for target in ("traefik", "uptime-kuma"):
            with self.subTest(target=target):
                project = copy.deepcopy(TRAEFIK_PROJECT)
                project["spec"]["sourceRepos"][1] = "https://bjw-s-labs.github.io/helm-charts"
                if target == "uptime-kuma":
                    project["spec"]["destinations"][0]["namespace"] = "monitoring"
                    project["spec"]["clusterResourceWhitelist"] += [
                        {"group": "", "kind": "PersistentVolume"},
                        {"group": "storage.k8s.io", "kind": "StorageClass"},
                    ]
                result, events = self.run_apply(target=target, project=project)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("preflight.project", events)
                self.assertFalse(any(e.endswith((".apply", ".repair")) for e in events))

    def test_targeted_order_and_checked_saved_plans(self):
        result, events = self.run_apply()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, [
            "generate", "preflight.project", "preflight.apps", "preflight.crds",
            "preflight.store", "preflight.storage", "ssm.init", "ssm.state",
            "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import",
            "ssm.plan", "ssm.show", "ssm.policy", "ssm.apply", "s3.init",
            "s3.plan", "s3.show", "s3.policy", "s3.apply", "apps.plan", "apps.policy", "apps.apply",
        ])

    def test_retired_media_parameters_are_absent_from_reader_and_owned_parameters(self):
        repo = SOURCE.parent.parent
        result = subprocess.run(
            ["terragrunt", "--log-disable", "--working-dir",
             str(repo / "IaC/homelab/us-west-2/shared/aws-ssm-parameters"),
             "render", "--json", "--write=false", "--no-color"],
            cwd=repo, text=True, capture_output=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        inputs = json.loads(result.stdout)["inputs"]
        for name in ("ca-certificate", "ca-private-key", "repository-password"):
            parameter = "/homelab/media-backup/" + name
            self.assertNotIn(parameter, inputs["additional_parameter_reader_names"])
            self.assertNotIn(parameter, inputs["parameters"])

    def test_full_apply_never_manages_operator_media_storage(self):
        result, events = self.run_apply(target="", without_azuread=True,
            affected_units=["IaC/homelab/us-west-2/operator/media-backup-storage"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate"])

    def test_full_apply_waits_for_explicit_retirement_without_advancing_base(self):
        cluster = "octelium-cluster"
        enterprise = "octelium-enterprise"
        affected = [f"IaC/live/argocd-apps/{app}" for app in (cluster, enterprise)]
        affected.append("IaC/homelab/us-west-2/apps/fleet/argocd")
        for retired_units, live in (({cluster: False, enterprise: True}, []),
                                    ({cluster: False, enterprise: False}, [cluster])):
            with self.subTest(retired_units=retired_units, live=live):
                result, events = self.run_apply(target="", without_azuread=True, affected_units=affected,
                                               retired_units=retired_units, retirement_live_apps=live)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Full apply requires completed named retirement", result.stderr)
                self.assertFalse(any(event.endswith(".apply") or event.endswith(".import") for event in events), events)

        result, events = self.run_apply(target="", without_azuread=True,
                                       affected_units=affected, retired_units={cluster: False, enterprise: False})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"retirement.{cluster}.live", events)
        self.assertIn(f"retirement.{enterprise}.live", events)
        self.assertEqual([event for event in events if event.endswith(".apply")], ["apps.apply"])

    def test_named_retirement_checks_live_foreground_prerequisites_before_write(self):
        blocked = {
            "cordium": ["cordium-bootstrap"],
            "octelium-cluster": ["cordium", "octelium", "octelium-enterprise"],
            "octelium-enterprise": ["cordium"],
            "octelium-storage": ["octelium-cluster", "octelium-enterprise"],
        }
        for app, dependencies in blocked.items():
            scope = dict(target="", without_azuread=True, retire_app=app, retired_units={app: True},
                         affected_units=[f"IaC/live/argocd-apps/{app}"])
            for dependency in dependencies:
                with self.subTest(app=app, dependency=dependency):
                    result, events = self.run_apply(**scope, retirement_live_apps=[app, dependency])
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("requires completed foreground deletion of:", result.stderr)
                    self.assertIn("retirement.dependencies", events)
                    self.assertFalse(any(event.endswith(".apply") for event in events), events)
            if app == "cordium":
                continue
            result, events = self.run_apply(**scope, retirement_live_apps=[app])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertLess(events.index("retirement.dependencies"), events.index(f"retirement.{app}.apply"))

        app = "octelium-storage"
        result, events = self.run_apply(target="", without_azuread=True, retire_app=app, retired_units={app: True},
                                       affected_units=[f"IaC/live/argocd-apps/{app}"],
                                       retirement_live_apps=[app], octelium_namespace=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires the native namespace to be absent", result.stderr)
        self.assertNotIn(f"retirement.{app}.apply", events)

        result, events = self.run_apply(target="", inventory_error=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("No deleted Terragrunt units", result.stdout)
        self.assertFalse(any(event.endswith((".import", ".apply", ".plan")) for event in events), events)

    def test_github_apply_checks_current_main_before_each_mutation(self):
        for target in ("langfuse", ""):
            with self.subTest(target=target):
                result, events = self.run_apply(target=target, github_actions=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                writes = [index for index, event in enumerate(events)
                          if event.endswith((".import", ".apply", ".untaint"))]
                self.assertTrue(writes)
                self.assertTrue(all(events[index - 1] == "main.check" for index in writes), events)

    def test_main_advancing_between_stages_blocks_later_apply(self):
        result, events = self.run_apply(github_actions=True, stale_at=6)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ssm.apply", events)
        self.assertEqual(events[-1], "main.check")
        self.assertNotIn("s3.apply", events)
        self.assertNotIn("apps.apply", events)
        self.assertIn("Main advanced after dispatch", result.stderr)

    def test_main_lookup_failure_blocks_first_write(self):
        result, events = self.run_apply(github_actions=True, fail="main.check")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events[-1], "main.check")
        self.assertFalse(any(event.endswith((".import", ".apply")) for event in events))
        self.assertIn("Unable to verify current main", result.stderr)

    def test_each_bulk_unit_rechecks_main_without_provider_token(self):
        for stale_at, allowed, denied in (
            (2, "azure.unit1.apply", "azure.unit2.apply"),
            (4, "apps.unit1.apply", "apps.unit2.apply"),
            (6, "secrets.unit1.apply", "secrets.unit2.apply"),
        ):
            with self.subTest(stale_at=stale_at):
                result, events = self.run_apply(target="", github_actions=True,
                                                simulate_bulk_units=True, stale_at_unit=stale_at)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(allowed, events)
                self.assertNotIn(denied, events)
                self.assertEqual(events[-1], "unit.main.check")
                self.assertIn("Main advanced after dispatch", result.stderr)

    def test_bulk_unit_main_lookup_failure_blocks_first_unit(self):
        result, events = self.run_apply(target="", github_actions=True,
                                        simulate_bulk_units=True, fail="unit.main.check")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events[-1], "unit.main.check")
        self.assertNotIn("azure.unit1.apply", events)
        self.assertIn("Unable to verify current main", result.stderr)

    def test_root_hook_reaches_each_bulk_apply_family(self):
        repo = SOURCE.parent.parent
        guard = (repo / "scripts/ci/terragrunt-current-main.sh").resolve()
        for unit in ("homelab/us-west-2/apps/grafana/azuread", "homelab/us-west-2/apps/n8n/argocd",
                     "homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth"):
            with self.subTest(unit=unit):
                result = subprocess.run(
                    ["terragrunt", "--log-disable", "--working-dir", str(repo / "IaC" / unit),
                     "render", "--json", "--write=false", "--no-color"],
                    cwd=repo, text=True, capture_output=True, timeout=10, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                hook = json.loads(result.stdout)["terraform"]["before_hook"]["verify_current_main_before_apply"]
                self.assertEqual(hook["commands"], ["apply"])
                self.assertEqual(Path(hook["execute"][1]).resolve(), guard)

    def test_argocd_root_release_preserves_the_registration_manifests(self):
        repo = SOURCE.parent.parent
        unit = repo / "IaC/homelab/us-west-2/bootstrap/argocd"
        result = subprocess.run(
            ["terragrunt", "--log-disable", "--working-dir", str(unit),
             "render", "--json", "--write=false", "--no-color"],
            cwd=repo, text=True, capture_output=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        rendered = json.loads(result.stdout)
        self.assertNotIn("apply_self_management_application", rendered["terraform"].get("after_hook") or {})
        self.assertIn("verify_current_main_before_apply", rendered["terraform"]["before_hook"])
        release = rendered["generate"]["root_registration"]["contents"]
        self.assertIn("depends_on = [helm_release.this]", release)
        self.assertIn("take_ownership = true", release)
        lines = release.splitlines()
        values_line = next(line for line in lines if line.strip().startswith("values "))
        values_yaml, = json.loads(values_line.partition("=")[2])
        values = json.loads(subprocess.check_output(
            ["yq", "-o=json", "."], input=values_yaml, text=True))
        template, = values["itemTemplates"]
        self.assertEqual(template["template"], "{{ toYaml .manifest }}")
        source = repo / "clusters/homelab/argocd/self-management"
        expected = []
        for name in ("appproject.yaml", "workloads-appproject.yaml", "application.yaml"):
            manifest = json.loads(subprocess.check_output(["yq", "-o=json", str(source / name)], text=True))
            manifest["metadata"]["annotations"]["helm.sh/resource-policy"] = "keep"
            expected.append({"manifest": manifest})
        self.assertEqual(template["items"], expected)

        args_line = next(line for line in lines if line.strip().startswith("args "))
        postrender = ["bash", *json.loads(args_line.partition("=")[2])]
        with tempfile.TemporaryDirectory(prefix="argocd-root-registration-") as tmp:
            git = Path(tmp) / "git"
            git.write_text('#!/usr/bin/env bash\nprintf "%s\\trefs/heads/main\\n" "$REMOTE_MAIN"\n')
            git.chmod(0o700)
            environment = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"],
                               GITHUB_ACTIONS="true", GITHUB_SHA=FIXTURE_SHA,
                               GITHUB_REPOSITORY="Stuhlmuller/homelab")
            for ref, remote_sha, allowed in (
                ("refs/heads/main", FIXTURE_SHA, True),
                ("refs/heads/main", "e" * 40, False),
                ("refs/pull/1/merge", "e" * 40, True),
            ):
                with self.subTest(ref=ref, remote_sha=remote_sha):
                    result = subprocess.run(
                        postrender, cwd=repo, env=dict(environment, GITHUB_REF=ref, REMOTE_MAIN=remote_sha),
                        input="manifest", text=True, capture_output=True, timeout=10, check=False)
                    self.assertEqual(result.returncode == 0, allowed, result.stderr)
                    self.assertEqual(result.stdout, "manifest" if allowed else "")

    def test_missing_target_and_invalid_repair_do_not_write(self):
        for options in ({"missing_target": "langfuse"}, {"repair": "invalid"},
                        {"target": "fleet", "missing_target": "fleet"},
                        {"target": "traefik", "missing_target": "traefik"}):
            with self.subTest(options=options):
                result, events = self.run_apply(**options)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events, ["generate"])

    def test_preflight_fails_before_repair_or_prerequisite_writes(self):
        variants = []
        for field in ("sourceRepos", "destinations", "clusterResourceWhitelist"):
            project = json.loads(json.dumps(PROJECT))
            project["spec"][field] = []
            variants.append({"project": project})
        for source in PROJECT["spec"]["sourceRepos"]:
            project = json.loads(json.dumps(PROJECT))
            project["spec"]["sourceRepos"].remove(source)
            variants.append({"project": project})
        for field, key in (("destinations", "namespace"), ("destinations", "server"),
                           ("clusterResourceWhitelist", "group"),
                           ("clusterResourceWhitelist", "kind")):
            project = json.loads(json.dumps(PROJECT))
            project["spec"][field][0][key] = "wrong"
            variants.append({"project": project})
        variants.append({"apps": []})
        for field, status in (("sync", "OutOfSync"), ("health", "Degraded")):
            apps = [{"status": {"sync": {"status": "Synced"},
                                "health": {"status": "Healthy"}}} for _ in APPS]
            apps[0]["status"][field]["status"] = status
            variants.append({"apps": apps})
        variants.extend({"fail": "preflight." + name}
                        for name in ("project", "apps", "crds", "store", "storage"))
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(event == "generate" or event.startswith("preflight.")
                                    for event in events), events)

    def test_plan_or_policy_failure_stops_later_stages(self):
        for stage in ("ssm", "s3", "apps"):
            for operation in ("plan", "policy"):
                with self.subTest(stage=stage, operation=operation):
                    result, events = self.run_apply(fail=stage + "." + operation)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(events[-1], stage + "." + operation)
                    self.assertNotIn(stage + ".apply", events)

    @staticmethod
    def proxy_reader_reference(project, namespace="argocd"):
        return ":".join(("pullsecret", f"{namespace}/harbor-{project}-pull"))

    @classmethod
    def registration_transition(cls, action="delete", app_action="update", clear=False, proxy_project=None):
        app = {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
               "metadata": {"name": "fixture", "namespace": "argocd"},
               "spec": {"source": {"helm": {}}}}
        after = copy.deepcopy(app)
        if clear:
            after["spec"]["source"]["helm"]["parameters"] = []
        image = {"alias": "app", "imageName": "example/app:mutable",
                 "manifestTargets": {"helm": {"spec": "image", "name": None, "tag": None},
                                     "kustomize": {"name": None}}}
        if proxy_project:
            image["imageName"] = f"harbor.stinkyboi.com/{proxy_project}/org/image:mutable"
            image["commonUpdateSettings"] = {"updateStrategy": "digest",
                                             "pullSecret": cls.proxy_reader_reference(proxy_project)}
            if proxy_project == "homelab":
                image["imageName"] = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
                image["imagesVerification"] = {
                    "enabled": True, "cosignKey": {"secretName": "harbor-image-verifier", "key": "cosign.pub"}}
        updater = {"apiVersion": "argocd-image-updater.argoproj.io/v1alpha1",
                   "kind": "ImageUpdater", "metadata": app["metadata"], "spec": {
                       "writeBackConfig": {"method": "argocd"},
                       "commonUpdateSettings": {"updateStrategy": "digest", "ignoreTags": ["*"]},
                       "applicationRefs": [{"namePattern": "fixture", "useAnnotations": False,
                                            "commonUpdateSettings": None,
                                            "images": [image]}]}}
        return [{"address": "kubernetes_manifest.this", "type": "kubernetes_manifest", "mode": "managed",
                 "change": {"actions": [app_action], "before": {"manifest": app},
                            "after": {"manifest": after}}},
                {"address": "kubernetes_manifest.image_updater", "type": "kubernetes_manifest", "mode": "managed",
                 "change": {"actions": [action],
                            "before": {"manifest": copy.deepcopy(updater), "object": copy.deepcopy(updater)},
                            "after": {"manifest": copy.deepcopy(updater)} if action == "create" else None}}]

    def test_native_registration_handoffs_and_existing_enrollment(self):
        for clear in (False, True):
            for app_action in ("no-op", "update"):
                with self.subTest(clear=clear, app_action=app_action):
                    result, events = self.run_apply(target="nofx", registration_changes=
                                                    self.registration_transition(app_action=app_action, clear=clear))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("apps.apply", events)
        for paused in (False, True):
            changes = self.registration_transition("create")
            changes[1]["change"]["before"] = None
            changes[1]["change"]["after"]["manifest"]["spec"]["commonUpdateSettings"]["ignoreTags"] = ["*"] if paused else []
            result, events = self.run_apply(target="", existing_argocd_only="true", registration_changes=changes)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("apps.apply", events)
        changes = self.registration_transition("create", proxy_project="proxy-ghcr")
        changes[1]["change"]["before"] = None
        result, events = self.run_apply(target="", existing_argocd_only="true", registration_changes=changes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("apps.apply", events)
        changes = self.registration_transition("delete", proxy_project="proxy-ghcr")
        result, events = self.run_apply(target="nofx", registration_changes=changes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("apps.apply", events)

    def test_native_registration_invalid_transitions_stop_before_apply(self):
        mutations = {
            "unpaused_object": lambda c: c[1]["change"]["before"]["object"]["spec"]["commonUpdateSettings"].update(ignoreTags=[]),
            "missing_object": lambda c: c[1]["change"]["before"].pop("object"),
            "unknown_object": lambda c: c[1]["change"]["before"].update(object=None),
            "wrong_kind": lambda c: c[1]["change"]["before"]["object"].update(kind="Secret"),
            "wrong_api": lambda c: c[1]["change"]["before"]["manifest"].update(apiVersion="wrong/v1"),
            "wrong_address": lambda c: c[1].update(address="kubernetes_manifest.other"),
            "mapping": lambda c: c[1]["change"]["before"]["object"]["spec"]["applicationRefs"][0].update(namePattern="*"),
            "pause_override": lambda c: c[1]["change"]["before"]["object"]["spec"]["applicationRefs"][0].update(commonUpdateSettings={"ignoreTags": []}),
            "cr_replace": lambda c: c[1]["change"].update(actions=["delete", "create"]),
            "app_replace": lambda c: c[0]["change"].update(actions=["delete", "create"]),
            "app_delete": lambda c: c[0]["change"].update(actions=["delete"]),
            "app_create": lambda c: c[0]["change"].update(actions=["create"]),
            "app_rename": lambda c: c[0]["change"]["after"]["manifest"]["metadata"].update(name="other"),
            "app_unknown": lambda c: c[0]["change"].update(after=None),
            "app_absent": lambda c: c.pop(0),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                changes = self.registration_transition()
                mutate(changes)
                result, events = self.run_apply(target="nofx", registration_changes=changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("apps.apply", events)
        for action in ("delete", "create"):
            changes = self.registration_transition(action)
            result, events = self.run_apply(target="", existing_argocd_only="true",
                                            registration_changes=[changes[1]], other_registration_changes=[changes[0]])
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("apps.apply", events)
        for bad in ("address", "kind", "identity", "mapping"):
            changes = self.registration_transition("create")
            manifest = changes[1]["change"]["after"]["manifest"]
            if bad == "address":
                changes[1]["address"] = "kubernetes_manifest.other"
            elif bad == "kind":
                manifest["kind"] = "Secret"
            elif bad == "identity":
                manifest["metadata"]["name"] = None
            else:
                manifest["spec"]["applicationRefs"][0]["namePattern"] = "other"
            result, events = self.run_apply(target="", existing_argocd_only="true", registration_changes=changes)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("apps.apply", events)

    def test_signed_reader_registration_transitions(self):
        for action in ("create", "delete"):
            changes = self.registration_transition(action, proxy_project="homelab")
            transition = changes[1]["change"]
            if action == "create":
                transition["before"] = None
            else:
                observed = transition["before"]["object"]["spec"]["applicationRefs"][0]["images"][0]
                observed["commonUpdateSettings"]["forceUpdate"] = False
            REGISTRATION_PLAN_CHECK.validate({"resource_changes": changes}, existing_only=True)
            for side in (["manifest"] if action == "create" else ["manifest", "object"]):
                for label, mutate in {
                    "unsigned": lambda i: i.pop("imagesVerification"),
                    "wrong channel": lambda i: i.update(imageName=i["imageName"].replace(":stable", ":latest")),
                    "foreign project": lambda i: i.update(imageName=i["imageName"].replace("/homelab/", "/other/")),
                    "no reader": lambda i: i.pop("commonUpdateSettings"),
                    "wrong reader": lambda i: i["commonUpdateSettings"].update(
                        pullSecret=self.proxy_reader_reference("proxy-ghcr")),
                    "missing strategy": lambda i: i["commonUpdateSettings"].pop("updateStrategy"),
                    "forced": lambda i: i["commonUpdateSettings"].update(forceUpdate=True),
                    "disabled": lambda i: i["imagesVerification"].update(enabled=False),
                    "wrong key": lambda i: i["imagesVerification"]["cosignKey"].update(key="other"),
                    "wrong verifier": lambda i: i["imagesVerification"]["cosignKey"].update(secretName="other"),
                }.items():
                    with self.subTest(action=action, side=side, label=label):
                        invalid = copy.deepcopy(changes)
                        state = invalid[1]["change"]["after" if action == "create" else "before"]
                        mutate(state[side]["spec"]["applicationRefs"][0]["images"][0])
                        with self.assertRaises(ValueError):
                            REGISTRATION_PLAN_CHECK.validate({"resource_changes": invalid}, existing_only=True)

    def test_proxy_reader_registration_rejects_unmatched_settings(self):
        for project in ("proxy-dockerhub", "proxy-ghcr", "proxy-quay"):
            other_project = next(item for item in ("proxy-dockerhub", "proxy-ghcr", "proxy-quay") if item != project)
            mutations = {
                "mismatched project": lambda image, other=other_project: image.update(
                    imageName=f"harbor.stinkyboi.com/{other}/org/image:mutable"),
                "non-proxy image": lambda image: image.update(imageName="example/app:mutable"),
                "lookalike project": lambda image: image.update(
                    imageName="harbor.stinkyboi.com/proxy-ghcrish/org/image:mutable"),
                "lookalike host": lambda image: image.update(
                    imageName="harbor.stinkyboi.com.evil/proxy-ghcr/org/image:mutable"),
                "traversal": lambda image: image.update(
                    imageName="harbor.stinkyboi.com/proxy-ghcr/org/../image:mutable"),
                "dot component": lambda image: image.update(
                    imageName="harbor.stinkyboi.com/proxy-quay/org/./image:mutable"),
                "empty component": lambda image: image.update(
                    imageName="harbor.stinkyboi.com/proxy-dockerhub/org//image:mutable"),
                "wrong namespace": lambda image: image["commonUpdateSettings"].update(
                    pullSecret=self.proxy_reader_reference(project, "monitoring")),
                "wrong project secret": lambda image, other=other_project: image["commonUpdateSettings"].update(
                    pullSecret=self.proxy_reader_reference(other)),
                "wrong access type": lambda image: image["commonUpdateSettings"].update(
                    pullSecret=self.proxy_reader_reference(project).replace("pullsecret:", "secret:")),
                "trailing path": lambda image: image["commonUpdateSettings"].update(
                    pullSecret=self.proxy_reader_reference(project) + "/other"),
                "implicit strategy": lambda image: image["commonUpdateSettings"].pop("updateStrategy"),
                "wrong strategy": lambda image: image["commonUpdateSettings"].update(updateStrategy="semver"),
                "verification on proxy": lambda image: image.update(imagesVerification={"enabled": False}),
                "extra per-image setting": lambda image: image["commonUpdateSettings"].update(ignoreTags=[]),
            }
            for action in ("create", "delete"):
                with self.subTest(project=project, action=action, name="valid"):
                    changes = self.registration_transition(action, proxy_project=project)
                    if action == "create":
                        changes[1]["change"]["before"] = None
                    REGISTRATION_PLAN_CHECK.validate(
                        {"resource_changes": changes}, existing_only=action == "create")
                for name, mutate in mutations.items():
                    with self.subTest(project=project, action=action, name=name):
                        changes = self.registration_transition(action, proxy_project=project)
                        image_paths = ([changes[1]["change"]["before"][side]["spec"]["applicationRefs"][0]["images"][0]
                                        for side in ("manifest", "object")] if action == "delete" else [
                                            changes[1]["change"]["after"]["manifest"]["spec"]["applicationRefs"][0]["images"][0]])
                        for image in image_paths:
                            mutate(image)
                        if action == "create":
                            changes[1]["change"]["before"] = None
                        with self.assertRaises(ValueError):
                            REGISTRATION_PLAN_CHECK.validate(
                                {"resource_changes": changes}, existing_only=action == "create")

    def test_forced_proxy_registration_requires_one_combined_helm_target(self):
        for action in ("create", "delete"):
            changes = self.registration_transition(action, proxy_project="proxy-ghcr")
            transition = changes[1]["change"]
            if action == "create":
                transition["before"] = None
                payloads = [transition["after"]["manifest"]]
            else:
                payloads = list(transition["before"].values())
            for payload in payloads:
                target = payload["spec"]["applicationRefs"][0]["images"][0]
                target["commonUpdateSettings"]["forceUpdate"] = True
            REGISTRATION_PLAN_CHECK.validate({"resource_changes": changes}, existing_only=True)
            for payload in payloads:
                for mapping in ({"helm": {"name": "image.repository", "tag": "image.tag"}},
                                {"kustomize": {"name": "image"}}):
                    with self.subTest(action=action, mapping=mapping):
                        target = payload["spec"]["applicationRefs"][0]["images"][0]
                        original = target["manifestTargets"]
                        target["manifestTargets"] = mapping
                        with self.assertRaises(ValueError):
                            REGISTRATION_PLAN_CHECK.validate({"resource_changes": changes}, existing_only=True)
                        target["manifestTargets"] = original
                defaults = payload["spec"]["commonUpdateSettings"]
                defaults["forceUpdate"] = True
                with self.assertRaises(ValueError):
                    REGISTRATION_PLAN_CHECK.validate({"resource_changes": changes}, existing_only=True)
                defaults.pop("forceUpdate")

    def test_application_replacement_is_rejected(self):
        result, events = self.run_apply(replacement=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events[-1], "apps.policy")
        self.assertNotIn("apps.apply", events)

    def test_unrelated_target_has_no_langfuse_prerequisites(self):
        result, events = self.run_apply(target="nofx")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate", "apps.plan", "apps.policy", "apps.apply"])

    def test_adguard_checks_namespaced_prerequisites_before_ssm_and_registration(self):
        result, events = self.run_apply(target="adguard", without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events[:7], [
            "generate", "preflight.namespace", "preflight.project", "preflight.apps",
            "preflight.crds", "preflight.store", "preflight.store_scope",
        ])
        self.assertLess(events.index("preflight.storage"), events.index("ssm.init"))
        self.assertLess(events.index("ssm.policy"), events.index("ssm.apply"))
        self.assertLess(events.index("ssm.apply"), events.index("apps.plan"))
        self.assertEqual(events[-3:], ["apps.plan", "apps.policy", "apps.apply"])
        self.assertFalse(any(event.startswith(("s3.", "secrets.", "bootstrap.")) for event in events))
        self.assertNotIn("preflight.local_volume", events)

    def test_adguard_rejects_unhealthy_dependencies_and_wrong_scope_before_writes(self):
        variants = [{"project": PROJECT}, {"apps": []},
                    {"store": {"spec": {"conditions": [{"namespaces": ["adguard"]}]}}},
                    {"store": {"spec": {"conditions": []}}}]
        for name in ADGUARD_APPS:
            for field, value in (("sync", "OutOfSync"), ("health", "Progressing")):
                apps = [{"metadata": {"name": app}, "status": {
                    "sync": {"status": "Synced"}, "health": {"status": "Healthy"}
                }} for app in ADGUARD_APPS]
                next(app for app in apps if app["metadata"]["name"] == name)["status"][field]["status"] = value
                variants.append({"apps": apps})
        variants.extend({"fail": "preflight." + name}
                        for name in ("namespace", "project", "apps", "crds", "store", "store_scope", "storage"))
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(target="adguard", repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(event == "generate" or event.startswith("preflight.")
                                    for event in events), events)

    def test_adguard_preserves_current_main_guard_and_unrelated_target_exclusion(self):
        result, events = self.run_apply(target="adguard", github_actions=True, stale_at=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("ssm.apply", events)
        self.assertNotIn("apps.apply", events)
        result, events = self.run_apply(target="nofx")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate", "apps.plan", "apps.policy", "apps.apply"])

    def test_codex_signer_uses_automation_project_store_and_local_volume(self):
        result, events = self.run_apply(target="codex-cloud-signer", without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("preflight.namespace", events)
        self.assertIn("preflight.store_scope", events)
        self.assertIn("preflight.local_storage", events)
        self.assertIn("preflight.local_volume", events)
        self.assertNotIn("preflight.storage", events)
        self.assertLess(events.index("ssm.apply"), events.index("apps.apply"))
        self.assertNotIn("s3.apply", events)

    def test_codex_signer_denies_wrong_namespace_or_missing_local_state_before_writes(self):
        variants = [{"project": PROJECT}, {"apps": []},
                    {"store": {"spec": {"conditions": [{"namespaces": ["codex-cloud-signer"]}]}}},
                    {"fail": "preflight.namespace"},
                    {"fail": "preflight.local_storage"}, {"fail": "preflight.local_volume"}]
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(target="codex-cloud-signer", repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(event == "generate" or event.startswith("preflight.")
                                    for event in events), events)

    def test_traefik_checks_only_its_platform_prerequisites_before_saved_plan(self):
        result, events = self.run_apply(target="traefik", without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, [
            "generate", "preflight.project", "preflight.apps", "preflight.crds",
            "preflight.issuer", "apps.plan", "apps.policy", "apps.apply",
        ])

    def test_traefik_prerequisites_fail_before_repair_or_any_apply(self):
        variants = [{"project": PROJECT}, {"apps": []}]
        for source in TRAEFIK_PROJECT["spec"]["sourceRepos"]:
            project = json.loads(json.dumps(TRAEFIK_PROJECT))
            project["spec"]["sourceRepos"].remove(source)
            variants.append({"project": project})
        for field in ("destinations", "clusterResourceWhitelist"):
            project = json.loads(json.dumps(TRAEFIK_PROJECT))
            project["spec"][field] = []
            variants.append({"project": project})
        for name in TRAEFIK_APPS:
            for field, status in (("sync", "OutOfSync"), ("health", "Degraded")):
                apps = [{"metadata": {"name": app}, "status": {
                    "sync": {"status": "Synced"}, "health": {"status": "Healthy"},
                }} for app in TRAEFIK_APPS]
                next(app for app in apps if app["metadata"]["name"] == name)["status"][field]["status"] = status
                variants.append({"apps": apps})
        variants.extend({"fail": "preflight." + name}
                        for name in ("project", "apps", "crds", "issuer"))
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(target="traefik", repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(event == "generate" or event.startswith("preflight.")
                                    for event in events), events)

    def test_generated_secret_apps_check_ssm_then_only_target_without_azuread(self):
        for target in ("fleet", "mastodon", "public-tunnel"):
            with self.subTest(target=target):
                result, events = self.run_apply(target=target, without_azuread=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(events, [
                    "generate", "preflight.project", "preflight.apps", "preflight.crds",
                    "preflight.store", "preflight.store_scope", "preflight.storage",
                    "ssm.init", "ssm.state", "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import", "ssm.lookup", "ssm.import",
                    "ssm.plan", "ssm.show", "ssm.policy", "ssm.apply",
                    "apps.plan", "apps.policy", "apps.apply",
                ])

    def test_generated_secret_apps_missing_prerequisites_fail_before_any_write(self):
        for target, access_app in (("fleet", "traefik"), ("mastodon", "octelium-public"), ("public-tunnel", None)):
            app_names = [*APPS, *([access_app] if access_app else [])]
            variants = [
                {"project": PROJECT},  # Project permits Langfuse, not this target.
                {"apps": []},
                {"store": {"spec": {"conditions": [{"namespaces": ["langfuse"]}]}}},
                {"store": {"spec": {}}},
                {"fail": "preflight.crds"},
                {"fail": "preflight.store_scope"},
            ]
            for name in app_names:
                apps = [{"metadata": {"name": app}, "status": {
                    "sync": {"status": "OutOfSync" if app == name else "Synced"},
                    "health": {"status": "Healthy"},
                }} for app in app_names]
                variants.append({"apps": apps})
            for options in variants:
                with self.subTest(target=target, options=options):
                    result, events = self.run_apply(target=target, repair="true", **options)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertTrue(all(event == "generate" or event.startswith("preflight.")
                                        for event in events), events)

    def test_generated_secret_apps_failures_stop_later_stages(self):
        for target in ("fleet", "mastodon", "public-tunnel"):
            for failure in ("ssm.plan", "ssm.policy", "ssm.apply", "apps.plan", "apps.policy"):
                with self.subTest(target=target, failure=failure):
                    result, events = self.run_apply(target=target, fail=failure)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(events[-1], failure)
                    self.assertNotIn("apps.apply", events)

    def test_mastodon_requires_cluster_storage_permissions_before_any_write(self):
        for missing in ("PersistentVolume", "StorageClass"):
            project = json.loads(json.dumps(PROJECT))
            project["spec"]["destinations"][0]["namespace"] = "mastodon"
            project["spec"]["clusterResourceWhitelist"] += [
                {"group": "", "kind": "PersistentVolume"},
                {"group": "storage.k8s.io", "kind": "StorageClass"},
            ]
            project["spec"]["clusterResourceWhitelist"] = [
                resource for resource in project["spec"]["clusterResourceWhitelist"]
                if resource["kind"] != missing
            ]
            result, events = self.run_apply(target="mastodon", project=project)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(events, ["generate", "preflight.project"])

    def test_immich_applies_saved_ssm_plan_before_registration(self):
        result, events = self.run_apply(target="immich")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("preflight.node", events)
        self.assertIn("preflight.store_scope", events)
        self.assertLess(events.index("ssm.policy"), events.index("ssm.apply"))
        self.assertLess(events.index("ssm.apply"), events.index("apps.plan"))

    def test_immich_preflight_fails_closed(self):
        for prerequisite in ("project", "apps", "store_scope", "node", "storage"):
            with self.subTest(prerequisite=prerequisite):
                result, events = self.run_apply(target="immich", fail=f"preflight.{prerequisite}")
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(e == "generate" or e.startswith("preflight.")
                                    for e in events), events)

    def test_sure_checks_store_scope_and_applies_ssm_before_registration(self):
        result, events = self.run_apply(target="sure")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(events.index("preflight.store_scope"), events.index("ssm.plan"))
        self.assertNotIn("ssm.lookup", events)
        self.assertLess(events.index("ssm.policy"), events.index("ssm.apply"))
        self.assertLess(events.index("ssm.apply"), events.index("apps.plan"))
        result, events = self.run_apply(target="sure", fail="preflight.store_scope")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("ssm.plan", events)
        self.assertNotIn("apps.plan", events)

    def test_uptime_kuma_checks_monitoring_then_saved_ssm_and_application(self):
        result, events = self.run_apply(target="uptime-kuma", without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("preflight.node", events)
        self.assertIn("preflight.namespace", events)
        self.assertIn("preflight.store_scope", events)
        self.assertEqual([e for e in events if e.endswith(".apply")],
                         ["ssm.apply", "apps.apply"])
        self.assertLess(events.index("ssm.policy"), events.index("ssm.apply"))
        self.assertLess(events.index("ssm.apply"), events.index("apps.plan"))

    def test_uptime_kuma_preflight_denies_before_any_mutation(self):
        variants = [{"project": PROJECT}, {"apps": []},
                    {"store": {"spec": {"conditions": [{"namespaces": ["uptime-kuma"]}]}}},
                    {"node": {"spec": {"unschedulable": True}, "status": {
                        "conditions": [{"type": "Ready", "status": "True"}]}}},
                    {"node": {"status": {"conditions": [{"type": "Ready", "status": "False"}]}}},
                    {"fail": "preflight.namespace"}, {"fail": "preflight.storage"}]
        project = json.loads(json.dumps(TRAEFIK_PROJECT))
        project["spec"]["destinations"][0]["namespace"] = "monitoring"
        project["spec"]["clusterResourceWhitelist"] += [
            {"group": "", "kind": "PersistentVolume"},
            {"group": "storage.k8s.io", "kind": "StorageClass"},
        ]
        for missing in ("PersistentVolume", "StorageClass"):
            altered = json.loads(json.dumps(project))
            altered["spec"]["clusterResourceWhitelist"] = [
                item for item in altered["spec"]["clusterResourceWhitelist"]
                if item["kind"] != missing]
            variants.append({"project": altered})
        project["spec"]["sourceRepos"] = project["spec"]["sourceRepos"][:1]
        variants.append({"project": project})
        for unhealthy in ("prometheus", "external-secrets"):
            variants.append({"apps": [{"metadata": {"name": name}, "status": {
                "sync": {"status": "Synced"},
                "health": {"status": "Degraded" if name == unhealthy else "Healthy"},
            }} for name in [*APPS, "prometheus", "traefik"]]})
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(target="uptime-kuma", repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(e == "generate" or e.startswith("preflight.")
                                    for e in events), events)

    def test_uptime_kuma_uses_routing_readiness_despite_unrelated_ingress_health(self):
        apps = [{"metadata": {"name": name}, "status": {
            "sync": {"status": "Synced"},
            "health": {"status": "Progressing" if name == "traefik" else "Healthy"},
        }} for name in [*APPS, "prometheus", "traefik"]]
        result, events = self.run_apply(target="uptime-kuma", apps=apps)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(events.index("preflight.traefik_certificate"), events.index("ssm.plan"))
        apps[-1]["status"]["sync"]["status"] = "OutOfSync"
        result, events = self.run_apply(target="uptime-kuma", apps=apps)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("ssm.plan", events)

    def test_uptime_kuma_routing_dependency_failures_precede_all_mutations(self):
        deployment = {"metadata": {"generation": 4}, "spec": {"replicas": 1},
                      "status": {"observedGeneration": 4, "updatedReplicas": 1,
                                 "readyReplicas": 1, "availableReplicas": 1}}
        certificate = {"metadata": {"generation": 2},
                       "spec": {"secretName": "traefik-tls", "dnsNames": ["*.stinkyboi.com"]},
                       "status": {"conditions": [{"type": "Ready", "status": "True", "observedGeneration": 2}]}}
        variants = [{"fail": "preflight.traefik_deployment"},
                    {"fail": "preflight.traefik_certificate"},
                    {"traefik_deployment": {}}, {"traefik_certificate": {}}]
        for key, value in (("observedGeneration", 3), ("updatedReplicas", 0),
                           ("readyReplicas", 0), ("availableReplicas", 0)):
            item = dict(deployment, status={**deployment["status"], key: value})
            variants.append({"traefik_deployment": item})
        item = dict(deployment, spec=dict(deployment["spec"], replicas=0))
        variants.append({"traefik_deployment": item})
        for key, value in (("status", "False"), ("observedGeneration", 1)):
            condition = {**certificate["status"]["conditions"][0], key: value}
            item = dict(certificate, status={"conditions": [condition]})
            variants.append({"traefik_certificate": item})
        for key, value in (("secretName", "unrelated"), ("dnsNames", ["unrelated.invalid"])):
            item = dict(certificate, spec={**certificate["spec"], key: value})
            variants.append({"traefik_certificate": item})
        for options in variants:
            with self.subTest(options=options):
                result, events = self.run_apply(target="uptime-kuma", repair="true", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(all(e == "generate" or e.startswith("preflight.") for e in events), events)

    def test_other_targets_still_require_aggregate_traefik_health(self):
        apps = [{"metadata": {"name": name}, "status": {
            "sync": {"status": "Synced"},
            "health": {"status": "Progressing" if name == "traefik" else "Healthy"},
        }} for name in [*APPS, "traefik"]]
        result, events = self.run_apply(target="fleet", apps=apps)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("preflight.traefik_deployment", events)
        self.assertNotIn("ssm.plan", events)

    def test_uptime_kuma_failed_secret_plan_cannot_register_application(self):
        for failure in ("ssm.plan", "ssm.policy", "ssm.apply"):
            with self.subTest(failure=failure):
                result, events = self.run_apply(target="uptime-kuma", fail=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("apps.plan", events)
                self.assertNotIn("apps.apply", events)

    def test_full_apply_still_requires_changed_azuread_credentials(self):
        result, events = self.run_apply(target="", without_azuread=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ["generate"])
        self.assertIn("AzureAD credentials are required", result.stderr)

    def test_full_apply_uses_github_oidc_without_a_client_secret(self):
        result, events = self.run_apply(target="", azuread_environment=OIDC_ENVIRONMENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("azure.apply", events)

    def test_incomplete_oidc_stops_full_apply_before_any_write(self):
        for missing in ("ARM_CLIENT_ID", "ARM_TENANT_ID", "ACTIONS_ID_TOKEN_REQUEST_URL",
                        "ACTIONS_ID_TOKEN_REQUEST_TOKEN"):
            with self.subTest(missing=missing):
                environment = {key: value for key, value in OIDC_ENVIRONMENT.items() if key != missing}
                # Selecting OIDC must not silently fall back to a client secret.
                environment.update(ARM_CLIENT_SECRET="fixture")
                result, events = self.run_apply(target="", azuread_environment=environment)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events, ["generate"])
                self.assertIn("AzureAD credentials are required", result.stderr)

    def test_full_sequence_is_unchanged(self):
        result, events = self.run_apply(target="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(event.startswith("preflight.") for event in events))
        self.assertEqual([event for event in events if event.endswith(".apply")], [
            "archive-bucket.apply", "bootstrap.apply", "ssm.apply", "s3.apply", "nodes.apply", "azure.apply",
            "apps.apply", "namespace.apply", "secrets.apply",
        ])

    def test_full_apply_with_no_affected_units_skips_production_phases(self):
        result, events = self.run_apply(target="", affected_units=[], without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate"])

    def test_full_apply_selects_only_affected_app_without_azuread(self):
        result, events = self.run_apply(
            target="", affected_units=["IaC/homelab/us-west-2/apps/fleet/argocd"],
            without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate", "apps.plan", "apps.policy", "apps.apply"])

    def test_existing_only_skips_absent_apps_and_reuses_plan_filter(self):
        result, events = self.run_apply(
            target="", existing_argocd_only="true", existing_only_noop=True,
            live_apps=["fleet", "langfuse", "mastodon"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events.count("apps.live"), 1)
        self.assertIn("apps.apply", events)
        self.assertIn("Skipping absent Argo CD Application nofx", result.stdout)
        self.assertIn("Skipping absent Argo CD Application adguard", result.stdout)

    def test_existing_only_rejects_create_plan(self):
        result, events = self.run_apply(
            target="", existing_argocd_only="true", live_apps=["fleet", "langfuse", "mastodon"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("would create an Application", result.stderr)
        self.assertNotIn("apps.apply", events)

    def test_full_apply_requires_targeted_activation_for_new_registration(self):
        result, events = self.run_apply(
            target="", affected_units=["IaC/homelab/us-west-2/apps/nofx/argocd"],
            full_reconcile_noop=False, without_azuread=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("would create an Application", result.stderr)
        self.assertNotIn("apps.apply", events)
        targeted, targeted_events = self.run_apply(target="nofx", without_azuread=True)
        self.assertEqual(targeted.returncode, 0, targeted.stderr)
        self.assertIn("apps.apply", targeted_events)

    def test_existing_only_rejects_backup_scope(self):
        result, events = self.run_apply(target="", scope="true", existing_argocd_only="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot be combined", result.stderr)
        self.assertEqual(events, [])

    def test_backup_storage_scope_is_isolated_and_checks_saved_plan(self):
        result, events = self.run_apply(target="", scope="true", without_azuread=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["generate", "archive-bucket.init", "archive-bucket.plan",
                                  "archive-bucket.show", "archive-bucket.policy", "archive-bucket.apply"])
        for failure in ("archive-bucket.plan", "archive-bucket.policy"):
            with self.subTest(failure=failure):
                result, events = self.run_apply(target="", scope="true", fail=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events[-1], failure)
                self.assertNotIn("archive-bucket.apply", events)

    def test_backup_storage_scope_rejects_other_targets_before_write(self):
        for options in ({"target": "openclaw", "scope": "true"},
                        {"target": "", "repair": "true", "scope": "true"},
                        {"target": "", "scope": "invalid"}):
            with self.subTest(options=options):
                result, events = self.run_apply(**options)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events, [])


class AzureADCredentialsTest(unittest.TestCase):
    def test_plan_and_apply_readiness(self):
        secret = {"ARM_CLIENT_ID": "fixture", "ARM_TENANT_ID": "fixture",
                  "ARM_CLIENT_SECRET": "fixture"}
        cases = [(OIDC_ENVIRONMENT, True), (secret, True), ({}, False),
                 ({**secret, "ARM_USE_OIDC": "invalid"}, False),
                 ({**secret, "ARM_USE_OIDC": "true"}, False)]
        for missing in ("ARM_CLIENT_ID", "ARM_TENANT_ID", "ACTIONS_ID_TOKEN_REQUEST_URL",
                        "ACTIONS_ID_TOKEN_REQUEST_TOKEN"):
            cases.append(({key: value for key, value in OIDC_ENVIRONMENT.items()
                           if key != missing}, False))
        for script in ("terragrunt-plan.sh", "terragrunt-apply.sh"):
            source = (SOURCE / script).read_text()
            start = source.index("azuread_credentials_available() {")
            end = source.index("\n}", start) + 2
            command = source[start:end] + "\nazuread_credentials_available\n"
            for environment, expected in cases:
                with self.subTest(script=script, keys=sorted(environment), expected=expected):
                    result = subprocess.run([shutil.which("bash"), "-c", command],
                                            env=environment, text=True, capture_output=True,
                                            timeout=5, check=False)
                    self.assertEqual(result.returncode == 0, expected, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, "")


class ApplyCheckpointTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.workflow = Path(".github/workflows/terragrunt-apply.yml")
        source = (SOURCE.parents[1] / self.workflow).read_text()
        self.resolve = textwrap.dedent(source.split(
            "      - name: Resolve Last Successful Apply\n", 1
        )[1].split("        run: |\n", 1)[1].split("\n      - name:", 1)[0])
        self.environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull,
                            "GIT_CONFIG_NOSYSTEM": "1", "GITHUB_REPOSITORY": "Stuhlmuller/homelab",
                            "GITHUB_ENV": str(self.root / "github.env")}
        self.git("init", "-qb", "main")
        # Finish commit maintenance before TemporaryDirectory removes .git.
        self.git("config", "maintenance.autoDetach", "false")
        (self.root / self.workflow.parent).mkdir(parents=True)
        self.legacy = self.commit("on: workflow_dispatch\n")
        self.ambiguous = self.commit("on:\n  workflow_dispatch:\n    inputs:\n      existing_argocd_only: {}\n")
        self.head = self.commit(source)
        self.environment["GITHUB_SHA"] = self.head
        gh = self.root / "gh"
        gh.write_text("#!/bin/bash\n"
                      '[[ "$1 $2 $3" = "api --paginate --slurp" ]] || exit 22\n'
                      'printf "%s\\n" "$FIXTURE_RUN_PAGES"\n')
        gh.chmod(0o700)
        self.environment["PATH"] = f"{self.root}{os.pathsep}{os.environ['PATH']}"

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *arguments], cwd=self.root, env=self.environment,
            text=True).strip()

    def commit(self, workflow):
        (self.root / self.workflow).write_text(workflow)
        self.git("add", str(self.workflow))
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def run_record(self, number, sha, title="Full", **changes):
        return {"path": str(self.workflow), "head_branch": "main", "status": "completed",
                "conclusion": "success", "event": "workflow_dispatch", "head_sha": sha,
                "display_title": f"{title} @ {sha}", "run_number": number, **changes}

    def checkpoint(self, *pages, expected=None):
        count = sum(len(page) for page in pages)
        response = [{"workflow_runs": page, "total_count": count} for page in pages]
        output = Path(self.environment["GITHUB_ENV"])
        output.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", self.resolve], cwd=self.root,
            env={**self.environment, "FIXTURE_RUN_PAGES": json.dumps(response)},
            capture_output=True, text=True, timeout=10, check=False,
        )
        if expected is None:
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(output.read_text(), f"APPLY_BASE_SHA={expected}\n")

    def test_ambiguous_legacy_dispatch_cannot_hide_older_checkpoint_on_next_page(self):
        self.checkpoint([self.run_record(3, self.ambiguous)],
                        [self.run_record(1, self.legacy)], expected=self.legacy)

    def test_latest_confirmed_full_dispatch_wins_over_scoped_and_mismatched_titles(self):
        prior = self.run_record(1, self.legacy)
        scope = [self.run_record(6, self.head, "Existing Argo CD"),
                 self.run_record(5, self.head, "Targeted app"),
                 self.run_record(4, self.head, display_title=f"Full apply @ {self.legacy}")]
        confirmed = self.run_record(3, self.ambiguous, "Full apply")
        self.checkpoint([confirmed, *scope], [prior], expected=self.ambiguous)

    def test_historical_push_and_missing_or_unreachable_checkpoint(self):
        self.checkpoint([self.run_record(2, self.legacy, "Historical title", event="push")],
                        expected=self.legacy)
        self.checkpoint([self.run_record(2, self.ambiguous)])
        self.checkpoint([self.run_record(2, "f" * 40, "Full apply")],
                        [self.run_record(1, self.legacy)])


class ApplyDiagnosticsTest(unittest.TestCase):
    def test_workflow_prints_only_verified_failure_phase(self):
        workflow = SOURCE.parents[1] / ".github/workflows/terragrunt-apply.yml"
        run = textwrap.dedent(workflow.read_text().split(
            "      - name: Run Live Terragrunt Apply\n", 1
        )[1].split("        run: |\n", 1)[1])
        failure = "::error::Terragrunt apply failed; private diagnostics withheld.\n"
        cases = (
            (False, 0, 0, ""),
            (False, 1, 1, "Live apply last recognized stage: retirement; details withheld.\n" + failure),
            (True, 1, 1, failure),
        )
        for modified, status, expected_status, expected_output in cases:
            with self.subTest(modified=modified, status=status), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                helper = root / "scripts/ci/terragrunt-plan-stage.sh"
                helper.parent.mkdir(parents=True)
                helper.write_bytes((SOURCE / helper.name).read_bytes() + (b"\n" if modified else b""))
                apply = helper.with_name("terragrunt-apply.sh")
                apply.write_text(
                    "#!/bin/bash\n"
                    "echo SYNTHETIC_PRIVATE_STDOUT\n"
                    "echo '::group::Deleted Terragrunt unit state destroy: SYNTHETIC_PRIVATE_UNIT'\n"
                    "echo SYNTHETIC_PRIVATE_STDERR >&2\n"
                    f"exit {status}\n"
                )
                temp = root / "tmp"
                temp.mkdir()
                result = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", run], cwd=root,
                    env={**os.environ, "TMPDIR": str(temp)},
                    text=True, capture_output=True, timeout=10, check=False,
                )
                self.assertEqual(result.returncode, expected_status)
                self.assertEqual(result.stdout, expected_output)
                self.assertEqual(result.stderr, "")
                self.assertEqual(list(temp.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
