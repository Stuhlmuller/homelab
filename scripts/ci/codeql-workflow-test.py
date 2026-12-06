#!/usr/bin/env python3
"""Keep required Python analysis executable on every main-bound PR, including forks."""

import copy
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


def validate(workflow):
    """Fail closed on changes that can strand or falsely satisfy the required check."""
    events = workflow.get("on", {})
    assert "pull_request" in events, "normal pull_request trigger is required"
    assert "pull_request_target" not in events, "untrusted analysis must use pull_request"
    trigger = events["pull_request"]
    assert trigger.get("branches") == ["main"], "all main-bound PRs must run"
    assert not any(key in trigger for key in ("paths", "paths-ignore", "branches-ignore")), "no PR filters"
    assert {"opened", "synchronize", "reopened"} <= set(trigger.get("types", [])), "fresh PR events required"
    jobs = workflow.get("jobs", {})
    assert "analyze-actions" in jobs, "preserve the existing Actions check"
    job = jobs.get("analyze-python", {})
    assert job.get("name") == "CodeQL Python", "exact required Python context is missing"
    assert "if" not in job, "Python analysis must include fork PRs"
    assert not job.get("continue-on-error"), "analysis failure must fail the check"
    assert job.get("permissions") == {"contents": "read", "security-events": "write"}, "minimal permissions"
    steps = job.get("steps", [])
    assert len(steps) == 3, "checkout, init and analyze only; no repository execution"
    for step in steps:
        assert "if" not in step, "analysis steps must not be skipped"
        assert not step.get("continue-on-error"), "step failures must propagate"
        assert "run" not in step, "do not execute untrusted repository scripts"
    expected = ("actions-checkout", "github-codeql-action/init", "github-codeql-action/analyze")
    for step, action in zip(steps, expected, strict=True):
        uses = step.get("uses", "")
        prefix, _, revision = uses.partition("@")
        assert prefix == f"chainguard-actions/{action}", "real analysis actions required"
        assert len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "pin actions"
    assert steps[0].get("with", {}).get("persist-credentials") is False, "do not persist checkout token"
    assert "ref" not in steps[0].get("with", {}), "analyze the event merge revision"
    assert steps[1].get("with") == {"languages": "python", "build-mode": "none", "queries": "security-and-quality"}, "buildless Python extraction"
    assert steps[2].get("with", {}).get("upload", "always") == "always", "upload analysis results"


class CodeQLWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(subprocess.check_output(
            ["yq", "-o=json", ".", str(ROOT / ".github/workflows/codeql.yml")], text=True
        ))

    def test_repository_workflow(self):
        validate(self.workflow)

    def test_rejects_missing_or_renamed_context(self):
        for change in (lambda jobs: jobs.pop("analyze-python"),
                       lambda jobs: jobs["analyze-python"].update(name="Python scan")):
            with self.subTest(change=change):
                workflow = copy.deepcopy(self.workflow)
                change(workflow["jobs"])
                with self.assertRaises(AssertionError):
                    validate(workflow)

    def test_rejects_skipped_or_nonblocking_analysis(self):
        for key, value in (("if", "github.event.pull_request.head.repo.fork == false"),
                           ("continue-on-error", True)):
            for target in ("job", "init", "analyze"):
                with self.subTest(key=key, target=target):
                    workflow = copy.deepcopy(self.workflow)
                    job = workflow["jobs"]["analyze-python"]
                    node = job if target == "job" else job["steps"][1 if target == "init" else 2]
                    node[key] = value
                    with self.assertRaises(AssertionError):
                        validate(workflow)

    def test_rejects_filtered_or_privileged_events(self):
        for change in (lambda events: events.pop("pull_request"),
                       lambda events: events.update(pull_request_target={}),
                       lambda events: events["pull_request"].update(paths=["**/*.py"]),
                       lambda events: events["pull_request"].update(types=["edited"])):
            with self.subTest(change=change):
                workflow = copy.deepcopy(self.workflow)
                change(workflow["on"])
                with self.assertRaises(AssertionError):
                    validate(workflow)

    def test_rejects_missing_analysis_or_upload(self):
        for change in (lambda steps: steps.pop(),
                       lambda steps: steps[1]["with"].update(languages="actions"),
                       lambda steps: steps[2].update({"with": {"upload": "never"}}),
                       lambda steps: steps[0]["with"].update(ref="main"),
                       lambda steps: steps.append({"run": "python untrusted.py"})):
            with self.subTest(change=change):
                workflow = copy.deepcopy(self.workflow)
                change(workflow["jobs"]["analyze-python"]["steps"])
                with self.assertRaises(AssertionError):
                    validate(workflow)


if __name__ == "__main__":
    unittest.main()
