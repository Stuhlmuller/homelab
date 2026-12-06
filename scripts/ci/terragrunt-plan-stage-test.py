#!/usr/bin/env python3
"""Ensure private plan output can produce only fixed diagnostic labels."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import textwrap
import unittest

HELPER = Path(__file__).with_name("terragrunt-plan-stage.sh")
WORKFLOW = HELPER.parents[2] / ".github/workflows/terragrunt-plan.yml"
PLAN_RUNNER = HELPER.with_name("terragrunt-plan.sh")
MARKERS = {
    "": "nix",
    "::group::Kubeconfig setup": "kubeconfig",
    "::group::Kubernetes API check": "api",
    "::group::Argo CD bootstrap plan": "bootstrap",
    "::group::Argo CD Application registration plan": "app",
    "::group::AzureAD application registration plan": "azuread",
    "::group::Terraform plan Conftest policies": "policy",
}


class PrivatePlanStageTest(unittest.TestCase):
    def test_deleted_inventory_failure_stops_plan_consumer(self):
        section = PLAN_RUNNER.read_text().split("deleted_plan_units=()", 1)[1]
        section = "deleted_plan_units=()" + section.split(
            'echo "::group::AzureAD application registration plan"', 1)[0]
        for output, status in (("", 0), ("", 23), ("IaC/live/argocd-apps/partial", 23)):
            with self.subTest(output=output, status=status):
                script = ('set -euo pipefail\n'
                          f'terragrunt_deleted_unit_paths() {{ printf "%s" "{output}"; return {status}; }}\n'
                          'plan_deleted_terragrunt_units() { printf "consumed=%s\\n" "$#"; }\n'
                          'consume() {\n' + section + '\n}\n'
                          'if consume; then echo continued; else exit 1; fi\n')
                result = subprocess.run(["bash", "-c", script], text=True,
                                        capture_output=True, timeout=5, check=False)
                self.assertEqual(result.returncode, 0 if status == 0 else 1, result.stderr)
                self.assertEqual(result.stdout, "consumed=0\ncontinued\n" if status == 0 else "")

    def assert_stage(self, private_output, stage, reason="unknown", *,
                     azuread_report=None, azuread_unit=None):
        environment = dict(os.environ)
        if azuread_report is not None:
            environment["HOMELAB_AZUREAD_PLAN_REPORT_FILE"] = str(azuread_report)
        result = subprocess.run(["bash", str(HELPER)], input=private_output,
                                text=True, capture_output=True, timeout=5, check=False,
                                env=environment)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        expected = (f"Live plan last recognized stage: {stage}; details withheld.\n"
                    f"Live plan failure hint: {reason}; details withheld.\n")
        if azuread_unit is not None:
            expected += f"Live plan first failed AzureAD unit: {azuread_unit}; details withheld.\n"
        self.assertEqual(result.stdout, expected)

    def test_only_fixed_labels_leave_private_output(self):
        secret = "SYNTHETIC_PRIVATE_VALUE_DO_NOT_EMIT"
        for marker, stage in MARKERS.items():
            # Even an exact marker in secret output can disclose only a label.
            self.assert_stage(f"{secret}\n{marker}\n::error::{secret}\n{secret}", stage)
        for marker in list(MARKERS)[1:]:
            for forged in (marker + secret, secret + marker,
                           "\x1b[31m" + marker, marker + "$(echo " + secret + ")"):
                self.assert_stage(forged, "nix")
        self.assert_stage("\n".join(MARKERS), "policy")

    def test_only_fixed_reasons_leave_private_output(self):
        secret = "SYNTHETIC_PRIVATE_VALUE_DO_NOT_EMIT"
        fragments = {
            "AccessDenied": "aws-auth",
            "ExpiredToken": "aws-auth",
            "InvalidClientTokenId": "aws-auth",
            "the server has asked for the client to provide credentials": "kubernetes-auth",
            "Error from server (Unauthorized)": "kubernetes-auth",
            "Error from server (Forbidden)": "kubernetes-auth",
            "TLS handshake timeout": "network",
            "i/o timeout": "network",
            "context deadline exceeded": "network",
            "connection refused": "network",
            "Plugin did not respond": "provider",
            "Failed to load plugin schemas": "provider",
            "Failed to query available provider packages": "provider",
            "Failed to install provider": "provider",
        }
        for fragment, reason in fragments.items():
            with self.subTest(fragment=fragment):
                self.assert_stage(f"{secret}\n::group::Argo CD Application registration plan\n"
                                  f"{secret} {fragment} {secret}\n", "app", reason)
        self.assert_stage(f"::group::Terraform plan Conftest policies\n"
                          f"::error file={secret},line=1::{secret}", "policy", "policy")
        self.assert_stage(f"::error file={secret},line=1::{secret}", "nix")
        # First recognized fragment wins; arbitrary text never becomes a label.
        self.assert_stage(f"i/o timeout\nAccessDenied\n{secret}", "nix", "network")

    def test_azuread_failure_categories_and_private_report_unit_are_allowlisted(self):
        secret = "SYNTHETIC_PRIVATE_VALUE_DO_NOT_EMIT"
        fragments = {
            "Authorization_RequestDenied": "entra-authorization",
            "Insufficient privileges to complete the operation": "entra-authorization",
            "InvalidAuthenticationToken": "entra-authentication",
            "AADSTS700213": "entra-authentication",
            "Request_ResourceNotFound": "entra-resource-not-found",
            "404 Not Found": "entra-resource-not-found",
            "TooManyRequests": "entra-throttled",
            "429 Too Many Requests": "entra-throttled",
        }
        for fragment, reason in fragments.items():
            with self.subTest(fragment=fragment):
                self.assert_stage("::group::AzureAD application registration plan\n"
                                  f"{secret} {fragment} {secret}\n", "azuread", reason)

        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            report.write_text(json.dumps([{
                "Name": "fleet", "Result": "failed", "Cause": secret,
            }]))
            self.assert_stage("::group::AzureAD application registration plan\n"
                              f"{secret}\n", "azuread", azuread_report=report,
                              azuread_unit="fleet")

            for records in (
                [{"Name": "fleet", "Result": "succeeded", "Cause": secret}],
                [{"Name": "unknown", "Result": "failed", "Cause": secret}],
                [{"Name": "fleet", "Result": "failed", "Cause": secret},
                 {"Name": "grafana", "Result": "failed", "Cause": secret}],
            ):
                report.write_text(json.dumps(records))
                self.assert_stage("::group::AzureAD application registration plan\n"
                                  f"{secret}\n", "azuread", azuread_report=report,
                                  azuread_unit="fleet" if len(records) == 2 else None)
            report.write_text("not-json " + secret)
            self.assert_stage("::group::AzureAD application registration plan\n"
                              f"{secret}\n", "azuread", azuread_report=report)

    def test_azuread_plan_passes_the_private_report_only_to_terragrunt(self):
        runner = PLAN_RUNNER.read_text()
        self.assertIn('if [[ -n "${HOMELAB_AZUREAD_PLAN_REPORT_FILE:-}" ]]; then', runner)
        self.assertIn('--report-file "$HOMELAB_AZUREAD_PLAN_REPORT_FILE"', runner)
        self.assertIn('--report-format json', runner)
        self.assertIn('"${azuread_report_args[@]}" -- plan -lock=false -out plan.out -no-color', runner)

    def test_scope_requires_a_valid_diff_and_checks_the_source_of_a_rename(self):
        workflow = WORKFLOW.read_text()
        scope = textwrap.dedent(workflow.split(
            "      - name: Detect Live Terragrunt Plan Scope\n", 1)[1]
            .split("\n  terragrunt-plan:\n", 1)[0]
            .split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / "policy").mkdir()
            original = "policy/terraform.rego"
            (root / original).write_text("package fixture\n")
            subprocess.run(["git", "add", original], cwd=root, check=True)
            commit = ["git", "-c", "user.name=Fixture",
                      "-c", "user.email=fixture@example.invalid",
                      "-c", "commit.gpgsign=false", "commit", "-qm"]
            subprocess.run([*commit, "fixture"], cwd=root, check=True)
            output = root / "github-output"
            scope_args = ["bash", "-euo", "pipefail", "-c", scope]
            scope_kwargs = dict(cwd=root, capture_output=True, text=True, timeout=5,
                                env={**os.environ, "BASE_REF": "main",
                                     "GITHUB_OUTPUT": str(output)})
            result = subprocess.run(scope_args, **scope_kwargs)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Unable to determine live Terragrunt plan scope", result.stderr)
            self.assertFalse(output.exists())

            subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"],
                           cwd=root, check=True)
            subprocess.run(["git", "config", "diff.renames", "true"], cwd=root, check=True)
            subprocess.run(["git", "mv", original, "policy/tofu.rego"], cwd=root, check=True)
            subprocess.run([*commit, "rename"], cwd=root, check=True)
            result = subprocess.run(scope_args, **scope_kwargs)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(output.read_text(), "requires-live-plan=true\nrequires-runtime-check=false\n")

    def test_workflow_contract_rejects_unsafe_cache_and_missing_static_checks(self):
        source = HELPER.with_name("offline-checks.sh").read_text()
        gate = source.split('echo "::group::Terragrunt pull request gate"', 1)[1]
        gate = gate.split("scope_body_sha256=", 1)[0]
        original = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(WORKFLOW)], text=True))
        validation_workflow = WORKFLOW.with_name("validate.yml")
        for mutation in (None, "path", "action", "credentials", "non-main-base",
                         "unrestricted-plan-trigger", "static-checks-skipped"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                document = json.loads(json.dumps(original))
                cache = next(step for step in document["jobs"]["terragrunt-plan"]["steps"]
                             if step["name"] == "Cache Terragrunt Providers")
                if mutation == "path":
                    cache["with"]["path"] = "IaC/**/.terragrunt-cache"
                elif mutation == "action":
                    cache["uses"] = "actions/cache@main"
                elif mutation == "credentials":
                    cache["env"] = {"EXTRA_CREDENTIAL": "fixture"}
                elif mutation == "non-main-base":
                    job = document["jobs"]["terragrunt-plan"]
                    job["if"] = job["if"].replace("github.base_ref == 'main' && ", "")
                elif mutation == "unrestricted-plan-trigger":
                    document["on"]["pull_request"].pop("branches")
                target = Path(tmp) / ".github/workflows/terragrunt-plan.yml"
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(document))
                validation = validation_workflow.read_text()
                if mutation == "static-checks-skipped":
                    validation = validation.replace(
                        "- name: Run Static Checks\n        if: github.event_name == 'pull_request'",
                        "- name: Run Static Checks\n        if: github.event_name == 'push'",
                    )
                target.with_name(validation_workflow.name).write_text(validation)
                result = subprocess.run(["bash", "-euo", "pipefail", "-c", gate],
                                        cwd=tmp, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode == 0, mutation is None, result.stderr)

    def test_workflow_streams_plan_output_and_keeps_artifacts_private(self):
        workflow = WORKFLOW.read_text()
        run = workflow.split("      - name: Run Live Terragrunt Plan\n", 1)[1]
        run = run.split("\n  terragrunt-gate:", 1)[0]
        self.assertIn("HOMELAB_AZUREAD_PLAN_REPORT_FILE=\"$azuread_report\" nix develop --command bash <<'EOF'", run)
        self.assertNotIn('private_log', run)
        self.assertNotIn('details withheld', run)
        self.assertIn("trap 'rm -rf -- \"$private_dir\"' EXIT", run)
        self.assertIn('bash scripts/ci/terragrunt-plan.sh', run)
        self.assertNotIn('>/dev/null', PLAN_RUNNER.read_text().split('terragrunt plan -destroy', 1)[1].split('\n', 1)[0])


if __name__ == "__main__":
    unittest.main()
