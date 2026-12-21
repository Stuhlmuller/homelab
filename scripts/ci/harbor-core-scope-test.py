"""Test publication scope with real Git trees and fixture GitHub responses."""

import importlib.util
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError, URLError


spec = importlib.util.spec_from_file_location(
    "harbor_core_scope", Path(__file__).with_name("harbor-core-scope.py"),
)
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)


class CorePublicationScopeTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(scratch.name)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit(scope.WORKFLOW, "reviewed workflow")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *args], text=True,
        ).strip()

    def commit(self, path, content):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def run_record(self, sha, number=1, attempt=1, conclusion="success"):
        return {
            "id": 100 + number,
            "run_number": number,
            "run_attempt": attempt,
            "head_sha": sha,
            "path": scope.WORKFLOW,
            "event": "push",
            "head_branch": "main",
            "status": "completed",
            "conclusion": conclusion,
            "repository": {"full_name": scope.REPOSITORY},
            "head_repository": {"full_name": scope.REPOSITORY},
        }

    def attempt_jobs(self, run, publish="success", receipt="success", resolve="success"):
        return [
            {
                "name": name,
                "status": "completed",
                "conclusion": outcome,
                "head_sha": run["head_sha"],
                "run_id": run["id"],
            }
            for name, outcome in (
                (scope.SCOPE_JOB, resolve),
                (scope.PUBLISH_JOB, publish),
                (scope.RECEIPT_JOB, receipt),
            )
        ]

    def test_no_prior_success_needs_publication(self):
        with patch.object(scope, "github_rows", return_value=[]):
            self.assertTrue(scope.needs_publication(self.base, 1))

    def test_unrelated_push_recovers_superseded_build(self):
        changed = self.commit("builds/harbor-core/patches/fix.patch", "reviewed fix")
        head = self.commit("README.md", "unrelated merge")
        runs = [self.run_record(changed, 2, conclusion="failure"), self.run_record(self.base)]
        with patch.object(scope, "github_rows", return_value=runs) as api:
            self.assertTrue(scope.needs_publication(head, 3))
        api.assert_called_once()

    def test_scoped_inputs_cover_workflow_shared_files_and_top_level_glob(self):
        base = self.base
        for path in (scope.WORKFLOW, ".github/actions/setup-ci/mise.lock", "scripts/ci/harbor-core-cache-test.py",
                     "scripts/ci/tailscale-access-check.py"):
            with self.subTest(path=path):
                head = self.commit(path, "updated input")
                with patch.object(scope, "github_rows", return_value=[self.run_record(base)]):
                    self.assertTrue(scope.needs_publication(head, 2))
                base = head

    def test_removed_scoped_input_needs_publication(self):
        source = "builds/harbor-core/fix.patch"
        base = self.commit(source, "now obsolete")
        self.git("rm", source)
        head = self.commit("README.md", "also changed")
        with patch.object(scope, "github_rows", return_value=[self.run_record(base)]):
            self.assertTrue(scope.needs_publication(head, 2))

    def test_recent_success_missing_from_status_index(self):
        prior = self.commit("builds/harbor-core/fix.patch", "published input")
        head = self.commit("README.md", "unrelated change")
        success = self.run_record(prior, 2)
        running = {**self.run_record(head, 4), "status": "in_progress", "conclusion": None}
        failed = self.run_record(prior, 3, conclusion="failure")

        def rows(url, key):
            if key == "workflow_runs":
                if "status=" in url:
                    return [self.run_record(self.base)]
                return [running, failed, success, self.run_record(self.base)]
            self.assertEqual(url, "/runs/102/attempts/1/jobs?per_page=100")
            return self.attempt_jobs(success)

        with patch.object(scope, "github_rows", side_effect=rows):
            self.assertFalse(scope.needs_publication(head, 4))

    def test_existing_receipt_skips_control_only_changes_but_controls_fence_writes(self):
        head = self.commit("policy/workflows.rego", "new approval contract")
        run = self.run_record(self.base)
        with patch.object(scope, "github_rows", side_effect=[[run], self.attempt_jobs(run)]):
            self.assertFalse(scope.needs_publication(head, 2))
        result = subprocess.run(["bash", str(scope.SOURCE_GUARD), "--equivalent", "core", self.base, head],
                                check=False)
        self.assertEqual(result.returncode, 1)

    def test_signing_template_change_demands_new_receipt(self):
        head = self.commit("clusters/homelab/apps/harbor/signing-job.yaml", "changed signer")
        with patch.object(scope, "github_rows", return_value=[self.run_record(self.base)]):
            self.assertTrue(scope.needs_publication(head, 2))

    def test_nofx_reuses_only_its_own_completed_receipt(self):
        run = {**self.run_record(self.base), "path": scope.NOFX.workflow}
        jobs = self.attempt_jobs(run)
        core_job_names = (scope.SCOPE_JOB, scope.PUBLISH_JOB, scope.RECEIPT_JOB)
        nofx_job_names = (scope.NOFX.scope_job, scope.NOFX.publish_job, scope.NOFX.receipt_job)
        job_names = dict(zip(core_job_names, nofx_job_names, strict=True))
        nofx_jobs = [{**job, "name": job_names[job["name"]]} for job in jobs]
        head = self.commit("README.md", "documentation")
        with patch.object(scope, "github_rows", side_effect=[[run], jobs]):
            self.assertTrue(scope.needs_publication(head, 2, scope.NOFX))
        with patch.object(scope, "github_rows", side_effect=[[run], nofx_jobs]):
            self.assertFalse(scope.needs_publication(head, 2, scope.NOFX))

    def test_nofx_recovers_unpublished_recipe_after_a_control_change(self):
        run = {**self.run_record(self.base), "path": scope.NOFX.workflow}
        self.commit("builds/nofx/patches/fix.patch", "unpublished recipe")
        head = self.commit("policy/workflows.rego", "new approval contract")
        with patch.object(scope, "github_rows", return_value=[run]) as api:
            self.assertTrue(scope.needs_publication(head, 3, scope.NOFX))
        self.assertTrue(api.call_args.kwargs["anonymous"])

    def test_history_is_bounded_to_twenty_successful_attempts(self):
        head = self.commit("README.md", "unrelated change")
        runs = [self.run_record(self.base, i) for i in range(1, 22)]
        with patch.object(scope, "github_rows", side_effect=[runs] + [[] for _ in range(20)]) as api:
            self.assertTrue(scope.needs_publication(head, 22))
        self.assertEqual(api.call_count, 21)

    def test_unrelated_push_uses_prior_exact_attempt(self):
        head = self.commit("README.md", "unrelated")
        run = self.run_record(self.base, attempt=2)
        with patch.object(scope, "github_rows", side_effect=[[run], self.attempt_jobs(run)]) as api:
            self.assertFalse(scope.needs_publication(head, 2))
        api.assert_called_with("/runs/101/attempts/2/jobs?per_page=100", "jobs")

    def test_intentional_noop_is_transitive_proof(self):
        head = self.commit("README.md", "unrelated")
        run = self.run_record(self.base)
        with patch.object(scope, "github_rows", side_effect=[
            [run], self.attempt_jobs(run, publish="skipped", receipt="skipped"),
        ]):
            self.assertFalse(scope.needs_publication(head, 2))

    def test_skipped_scope_cancelled_publication_and_partial_rerun_supply_no_proof(self):
        head = self.commit("README.md", "unrelated")
        run = self.run_record(self.base, attempt=2)
        for jobs in (
            self.attempt_jobs(run, resolve="skipped", publish="skipped", receipt="skipped"),
            self.attempt_jobs(run, publish="cancelled", receipt="skipped"),
            self.attempt_jobs(run)[1:],
        ):
            with self.subTest(jobs=jobs):
                with patch.object(scope, "github_rows", side_effect=[[run], jobs]):
                    self.assertTrue(scope.needs_publication(head, 2))

    def test_reject_other_workflow_fork_same_revision_and_nonancestor(self):
        side = self.commit("docs/side.md", "unrelated")
        self.git("reset", "--hard", self.base)
        head = self.commit("README.md", "unrelated")
        runs = [
            self.run_record(head, 4),
            self.run_record(side, 3),
            {**self.run_record(self.base, 2), "path": ".github/workflows/other.yml"},
            {**self.run_record(self.base), "head_repository": {"full_name": "fork/homelab"}},
        ]
        with patch.object(scope, "github_rows", return_value=runs) as api:
            self.assertTrue(scope.needs_publication(head, 4))
        api.assert_called_once()

    def test_missing_candidate_git_object_is_an_error(self):
        run = self.run_record("f" * 40)
        with patch.object(scope, "github_rows", return_value=[run]):
            with self.assertRaisesRegex(ValueError, "Unable to compare reviewed Git revisions"):
                scope.needs_publication(self.base, 2)

    def test_api_error_emits_no_decision(self):
        output = io.StringIO()
        with patch.dict(os.environ, {
            "PATH": os.environ["PATH"],
            "GITHUB_REPOSITORY": scope.REPOSITORY,
            "GITHUB_WORKFLOW_REF": scope.WORKFLOW_REF,
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": self.base,
            "GITHUB_RUN_NUMBER": "1",
        }, clear=True):
            with patch.object(scope, "github_rows", side_effect=URLError("unavailable")), redirect_stdout(output):
                with self.assertRaises(URLError):
                    scope.main()
        self.assertEqual(output.getvalue(), "")


class ScopeDiagnosticsTest(unittest.TestCase):
    def test_history_failure_reports_only_safe_category(self):
        for failure, reason in (
            (HTTPError("private", 403, "private", {"X-RateLimit-Remaining": "0"}, None), "rate limit"),
            (HTTPError("private", 404, "private", {}, None), "HTTP 404"),
            (URLError("private"), "transport"),
            (ValueError("private"), "metadata"),
            (KeyError("private"), "metadata"),
        ):
            with self.subTest(reason=reason):
                out, err = io.StringIO(), io.StringIO()
                with patch.object(scope, "main", side_effect=failure), redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(scope.cli(), 1)
                self.assertEqual(out.getvalue(), "")
                self.assertIn(reason, err.getvalue())
                self.assertNotIn("private", err.getvalue())

    def test_missing_push_context_has_a_distinct_diagnostic(self):
        err = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(err):
            self.assertEqual(scope.cli(), 1)
        self.assertIn("protected main push", err.getvalue())

    def test_retries_only_transient_history_failures(self):
        for status, headers, attempts in (
            (403, {}, 1), (429, {}, 1), (503, {}, 3), (503, {"Retry-After": "90"}, 1),
        ):
            with self.subTest(status=status), patch.object(scope, "urlopen") as http, patch("time.sleep"), \
                    patch.dict(os.environ, {"GH_TOKEN": "fixture"}):
                http.side_effect = HTTPError("private", status, "private", headers, None)
                with self.assertRaises(HTTPError):
                    scope.github_rows("/runs", "jobs")
                self.assertEqual(http.call_count, attempts)

    def test_transient_transport_retry_uses_real_response(self):
        with patch.object(scope, "urlopen") as http, patch("time.sleep") as sleep, \
                patch.dict(os.environ, {"GH_TOKEN": "fixture"}):
            http.side_effect = [URLError("private"), io.BytesIO(b'{"jobs":[{"id":42}]}')]
            self.assertEqual(scope.github_rows("/runs", "jobs"), [{"id": 42}])
            sleep.assert_called_once_with(1)
            request = http.call_args.args[0]
            self.assertEqual(request.get_header("Authorization"), "Bearer fixture")
            self.assertNotIn("Authorization", request.headers)
            self.assertEqual(request.full_url, scope.ACTIONS_URL + "/runs")

    def test_history_refuses_anonymous_requests(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(scope, "urlopen") as http:
            with self.assertRaisesRegex(scope.ScopeError, "Actions read token"):
                scope.github_rows("/runs", "jobs")
            http.assert_not_called()

    def test_git_does_not_inherit_actions_token(self):
        with patch.dict(os.environ, {"GH_TOKEN": "fixture"}), patch.object(scope.subprocess, "run") as run:
            scope.git("rev-parse", "HEAD")
            self.assertNotIn("GH_TOKEN", run.call_args.kwargs["env"])


if __name__ == "__main__":
    unittest.main()
