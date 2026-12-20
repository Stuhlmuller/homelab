#!/usr/bin/env python3
"""Exercise the protected AgentBox workflow and its public digest receipt."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/agentbox-images.yml"
SHA = "1" * 40
REFERENCE = f"harbor.stinkyboi.com/agentbox/agentbox-runtime:homelab-{SHA}@sha256:{'a' * 64}"


class AgentBoxWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow_json = subprocess.check_output(
            ["yq", "-o=json", ".", str(WORKFLOW)], text=True,
        )
        cls.workflow = json.loads(cls.workflow_json)

    def test_pr_build_and_public_receipt_have_no_production_credentials(self):
        workflow = self.workflow
        self.assertEqual(workflow["permissions"], {})
        trial = workflow["jobs"]["test-build"]
        self.assertEqual(trial["if"], "github.event_name == 'pull_request'")
        self.assertEqual(trial["permissions"], {"contents": "read"})
        self.assertNotIn("environment", trial)
        trial_json = json.dumps(trial)
        self.assertNotIn("secrets.", trial_json)
        self.assertNotIn("harbor-publish.sh", trial_json)
        receipt = workflow["jobs"]["published-digest"]
        self.assertEqual(receipt["needs"], ["publish"])
        self.assertEqual(receipt["permissions"], {})
        self.assertNotIn("environment", receipt)
        self.assertNotIn("secrets.", json.dumps(receipt))
        artifact = receipt["steps"][1]["with"]
        self.assertEqual(artifact["path"], "${{ runner.temp }}/agentbox-published-image.txt")
        self.assertFalse(artifact["include-hidden-files"])

    def test_build_and_current_main_recheck_precede_credentials(self):
        publish = self.workflow["jobs"]["publish"]
        self.assertEqual(publish["if"], "github.repository == 'Stuhlmuller/homelab' && "
                         "github.ref == 'refs/heads/main' && github.event_name == 'workflow_dispatch'")
        self.assertEqual(publish["environment"], {"name": "homelab-production"})
        steps = publish["steps"]
        names = [step["name"] for step in steps]
        build = names.index("Build And Test AgentBox Runtime Before Registry Credentials")
        recheck = names.index("Verify Current Main Commit")
        tailnet = names.index("Join Tailnet for Harbor Publication")
        aws = names.index("Configure AWS Credentials")
        self.assertLess(build, recheck)
        self.assertLess(recheck, tailnet)
        self.assertLess(tailnet, aws)
        self.assertEqual(steps[build]["run"], "bash builds/agentbox/build.sh")
        self.assertIn('test "${ACTUAL_SHA}" = "${current_main_sha}"', steps[recheck]["run"])
        session = json.loads(steps[aws]["with"]["inline-session-policy"])
        self.assertEqual(session["Statement"], [
            {"Effect": "Allow", "Action": "ssm:GetParameter", "Resource": [
                "arn:aws:ssm:us-west-2:*:parameter/homelab/harbor/agentbox-robot-push-password",
                "arn:aws:ssm:us-west-2:*:parameter/homelab/harbor/agentbox-robot-pull-password",
            ]},
            {"Effect": "Allow", "Action": "kms:Decrypt", "Resource": "*", "Condition": {
                "StringEquals": {"kms:ViaService": "ssm.us-west-2.amazonaws.com"},
            }},
        ])

    def test_policy_accepts_reviewed_workflow_and_rejects_weakened_contracts(self):
        variants = {}
        for name in ("pr-publish", "no-environment", "private-log", "broad-ssm", "artifact-glob"):
            variants[name] = json.loads(self.workflow_json)
        variants["pr-publish"]["jobs"]["publish"]["if"] = "github.event_name == 'pull_request'"
        del variants["no-environment"]["jobs"]["publish"]["environment"]
        publication = next(step for step in variants["private-log"]["jobs"]["publish"]["steps"]
                           if step.get("id") == "publication")
        publication["run"] += '\ncat "$private_log"\n'
        aws = next(step for step in variants["broad-ssm"]["jobs"]["publish"]["steps"]
                   if step["name"] == "Configure AWS Credentials")
        del aws["with"]["inline-session-policy"]
        variants["artifact-glob"]["jobs"]["published-digest"]["steps"][1]["with"]["path"] = "${{ runner.temp }}/*"
        with tempfile.TemporaryDirectory(prefix="agentbox-policy-") as directory:
            paths = []
            for name, document in {"accepted": self.workflow, **variants}.items():
                path = Path(directory) / f"{name}.json"
                path.write_text(json.dumps(document))
                paths.append(str(path))
            result = subprocess.run([
                "conftest", "test", "--policy", str(ROOT / "policy/workflows.rego"),
                "--output", "json", *paths,
            ], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            results = {Path(entry["filename"]).stem: entry for entry in json.loads(result.stdout)}
            self.assertFalse(results["accepted"].get("failures"), results["accepted"])
            for name in variants:
                messages = [failure["msg"] for failure in results[name].get("failures", [])]
                self.assertIn("Tailnet workflow access requires an exact reviewed workflow contract", messages)

    def run_receipt(self, directory, reference):
        body = self.workflow["jobs"]["published-digest"]["steps"][0]["run"]
        return subprocess.run(["bash", "-c", body], check=False, capture_output=True, text=True,
                              env={**os.environ, "RUNNER_TEMP": str(directory),
                                   "GITHUB_SHA": SHA, "IMAGE_REFERENCE": reference})

    def test_receipt_records_only_verified_current_image_and_never_overwrites(self):
        with tempfile.TemporaryDirectory(prefix="agentbox-receipt-") as directory:
            path = Path(directory) / "agentbox-published-image.txt"
            result = self.run_receipt(directory, REFERENCE)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(path.read_text(), REFERENCE + "\n")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            second = self.run_receipt(directory, REFERENCE)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(path.read_text(), REFERENCE + "\n")

    def test_receipt_rejects_other_projects_revisions_and_extra_output(self):
        for reference in ("", REFERENCE.replace("/agentbox/", "/homelab/"),
                          REFERENCE.replace(SHA, "2" * 40), REFERENCE.split("@")[0],
                          REFERENCE + "\nprivate-value", REFERENCE + "; echo private-value"):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory(prefix="agentbox-receipt-") as directory:
                self.assertNotEqual(self.run_receipt(directory, reference).returncode, 0)
                self.assertFalse((Path(directory) / "agentbox-published-image.txt").exists())

    def test_failed_publication_withholds_both_output_streams_and_cleans_log(self):
        body = next(step["run"] for step in self.workflow["jobs"]["publish"]["steps"]
                    if step.get("id") == "publication")
        with tempfile.TemporaryDirectory(prefix="agentbox-private-output-") as directory:
            root = Path(directory)
            binary = root / "bash"
            binary.write_text("#!/bin/sh\ncat >/dev/null\necho private-output-sentinel\n"
                              "echo private-error-sentinel >&2\nexit 17\n")
            binary.chmod(0o700)
            result = subprocess.run(["/bin/bash", "-c", body], check=False, capture_output=True, text=True,
                                    env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                                         "TMPDIR": str(root)})
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("private-output-sentinel", result.stdout + result.stderr)
            self.assertNotIn("private-error-sentinel", result.stdout + result.stderr)
            self.assertIn("private transport and registry output withheld", result.stdout)
            self.assertEqual(list(root.iterdir()), [binary])


if __name__ == "__main__":
    unittest.main()
