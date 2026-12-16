#!/usr/bin/env python3
"""Exercise delivery decisions and interruption-safe branch ownership."""

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("delivery", Path(__file__).resolve().parents[1] / "pr-delivery.py")
DELIVERY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DELIVERY)
HEAD = "a" * 40
BASE = "b" * 40


def pull(number, **changes):
    value = {"number": number, "body": "", "state": "open", "draft": False,
             "head": {"ref": f"branch-{number}", "sha": HEAD,
                      "repo": {"full_name": DELIVERY.REPO}},
             "base": {"ref": "main", "sha": BASE}, "merged_at": None,
             "mergeable": True, "mergeable_state": "clean", "checks": {"gate": "success"}}
    value.update(changes)
    return value


def snapshot(*prs, integration=None):
    return {"required_checks": [{"context": "gate", "integration_id": integration}],
            "pull_requests": list(prs)}


def check_run(number, integration, outcome):
    return {"id": number, "name": "gate", "app": {"id": integration},
            "conclusion": outcome if outcome in DELIVERY.PASSED | DELIVERY.FAILED else None,
            "status": "completed" if outcome in DELIVERY.PASSED | DELIVERY.FAILED else outcome}


class DeliveryTests(unittest.TestCase):
    def actions(self, data, roots=None, records=None):
        return DELIVERY.make_plan(data, roots, records)["actions"]

    def inspect_checks(self, runs, integration=None, statuses=None):
        pr = pull(1)
        responses = [[pr], pr, statuses or [],
                     [{"type": "required_status_checks", "parameters": {
                         "required_status_checks": [{"context": "gate", "integration_id": integration}]}}]]
        # Split the response across pages so older and newer App runs are not
        # assumed to arrive together or in ID order.
        pages = [{"check_runs": runs[:1]}, {"check_runs": runs[1:]}]
        with patch.object(DELIVERY, "api", side_effect=responses), \
                patch.object(DELIVERY, "command", return_value=json.dumps(pages)):
            return DELIVERY.live_snapshot([1])

    def inspect_stack(self, open_pulls, history_pages):
        pulls = {pr["number"]: pr for pr in [*open_pulls, *(pr for page in history_pages for pr in page)]}
        responses = {f"pulls/{number}": pr for number, pr in pulls.items()}
        responses.update({
            "pulls?state=open&per_page=100": open_pulls,
            f"commits/{HEAD}/statuses?per_page=100": [],
            "rules/branches/main": [{"type": "required_status_checks", "parameters": {
                "required_status_checks": [{"context": "gate"}]}}],
        })
        lookups = []

        def gh(*arguments):
            if "--method" in arguments:
                self.assertIn("head=Stuhlmuller:branch-1", arguments)
                lookups.append(arguments)
                return json.dumps(history_pages)
            return json.dumps([{"check_runs": []}])

        with patch.object(DELIVERY, "api", side_effect=lambda route, *_: responses[route]), \
                patch.object(DELIVERY, "command", side_effect=gh):
            result = self.actions(DELIVERY.live_snapshot([2]), [2])
        return result, len(lookups)

    def test_conflicting_draft_ancestor_is_repaired_before_child(self):
        parent = pull(1, draft=True, mergeable=False)
        child = pull(2, base={"ref": "branch-1", "sha": HEAD})
        rows = self.actions(snapshot(child, parent, pull(3)), [2])
        self.assertEqual([(r["number"], r["action"]) for r in rows],
                         [(1, "repair-conflicts"), (2, "wait-parent")])

    def test_parent_merge_restacks_child_then_refreshes_checks(self):
        parent = pull(1, state="closed", merged_at="2026-11-01")
        child = pull(2, base={"ref": "branch-1", "sha": HEAD})
        self.assertEqual(self.actions(snapshot(parent, child), [2])[0]["action"], "restack")
        child["base"] = {"ref": "main", "sha": BASE}
        child["checks"] = {}
        self.assertEqual(self.actions(snapshot(parent, child), [2])[0]["action"], "inspect-missing-checks")
        child["checks"] = {"gate": "success"}
        self.assertEqual(self.actions(snapshot(parent, child), [2])[0]["action"], "verify-and-merge")

    def test_fork_branch_collision_does_not_hide_an_open_or_historical_parent(self):
        parent = pull(1)
        child = pull(2, base={"ref": "branch-1", "sha": BASE})
        fork = pull(3, head={"ref": "branch-1", "sha": HEAD, "repo": {"full_name": "fork/homelab"}})
        actions, lookups = self.inspect_stack([child, fork, parent], [])
        self.assertEqual([(row["number"], row["action"]) for row in actions],
                         [(1, "inspect-missing-checks"), (2, "wait-parent")])
        self.assertEqual(lookups, 0)

        merged = pull(1, state="closed", merged_at="2026-11-01")
        actions, lookups = self.inspect_stack([child, fork], [[], [merged]])
        self.assertEqual([(row["number"], row["action"], row["parents"]) for row in actions],
                         [(2, "restack", [1])])
        self.assertEqual(lookups, 1)

    def test_multiple_same_repository_parents_remain_ambiguous(self):
        parent = pull(1)
        child = pull(2, base={"ref": "branch-1", "sha": BASE})
        same_branch = pull(3, head=copy.deepcopy(parent["head"]))
        with self.assertRaisesRegex(ValueError, "base needs manual identification"):
            self.inspect_stack([child, parent, same_branch], [])

        parent.update(state="closed", merged_at="2026-11-01")
        same_branch.update(state="closed", merged_at="2026-10-20")
        with self.assertRaisesRegex(ValueError, "base branch has ambiguous history"):
            self.inspect_stack([child], [[parent], [same_branch]])

    def test_failed_pending_missing_and_recovered_checks(self):
        for checks, expected in [({"gate": "failure"}, "repair-checks"),
                                 ({"gate": "queued"}, "wait-checks"),
                                 ({}, "inspect-missing-checks"),
                                 ({"gate": "success"}, "verify-and-merge")]:
            with self.subTest(checks=checks):
                self.assertEqual(self.actions(snapshot(pull(1, checks=checks)))[0]["action"], expected)

    def test_draft_and_explicit_hold_never_become_merge_candidates(self):
        self.assertEqual(self.actions(snapshot(pull(1, draft=True)))[0]["action"], "review-draft")
        self.assertEqual(self.actions(snapshot(pull(1, labels=[{"name": "delivery/hold"}])))[0]["action"], "external-hold")

    def test_cycles_missing_closed_and_malformed_dependencies_stop(self):
        cases = [snapshot(pull(1, body="Depends-On: #2"), pull(2, body="Depends-On: #1")),
                 snapshot(pull(1, body="Depends-On: #2")),
                 snapshot(pull(1, body="Depends-On: #2"), pull(2, state="closed")),
                 snapshot(pull(1, body="Depends-On: $(touch /tmp/unsafe)"))]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.actions(case)

    def test_merge_into_feature_branch_is_not_delivery_to_main(self):
        parent = pull(1, state="closed", merged_at="2026-11-01",
                      base={"ref": "another-feature", "sha": BASE})
        child = pull(2, body="Depends-On: #1")
        with self.assertRaisesRegex(ValueError, "merged off main"):
            self.actions(snapshot(parent, child), [2])

    def test_other_mentions_do_not_create_dependencies(self):
        self.assertEqual(len(self.actions(snapshot(pull(1, body="Compare #999. `$(anything)`")))), 1)

    def test_fork_unknown_base_and_missing_rules_are_not_ready(self):
        fork = pull(1)
        fork["head"]["repo"] = None
        self.assertEqual(self.actions(snapshot(fork))[0]["action"], "inspect-fork")
        with self.assertRaises(ValueError):
            self.actions(snapshot(pull(1, base={"ref": "unknown", "sha": BASE})))
        with self.assertRaises(ValueError):
            self.actions({"pull_requests": [pull(1)], "required_checks": []})

    def test_checkpoint_survives_restart_and_prevents_competing_owner(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            DELIVERY.checkpoint(directory, 1, HEAD, "owner-a", "wait for gate", "CI", HEAD, BASE)
            saved = json.loads((directory / "state.json").read_text())
            self.assertEqual(saved["1"]["next_action"], "wait for gate")
            with self.assertRaises(ValueError):
                DELIVERY.checkpoint(directory, 1, HEAD, "owner-b", "edit", "none", HEAD, BASE)
            self.assertEqual(json.loads((directory / "state.json").read_text()), saved)
            with self.assertRaises(ValueError):
                DELIVERY.release(directory, 1, "owner-b")
            DELIVERY.release(directory, 1, "owner-a")
            DELIVERY.checkpoint(directory, 1, HEAD, "owner-b", "edit", "none", HEAD, BASE)

    def test_stale_head_refuses_checkpoint_and_marks_old_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with self.assertRaises(ValueError):
                DELIVERY.checkpoint(directory, 1, HEAD, "owner", "merge", "none", "c" * 40)
            self.assertFalse((directory / "state.json").exists())
        row = self.actions(snapshot(pull(1)), records={"1": {"head": "c" * 40, "base": BASE}})[0]
        self.assertTrue(row["checkpoint_stale"])

    def test_same_name_status_and_check_must_both_pass(self):
        for status, check, expected in [
            ("success", "failure", "repair-checks"),
            ("failure", "success", "repair-checks"),
            ("pending", "failure", "repair-checks"),
            ("failure", "in_progress", "repair-checks"),
            ("success", "in_progress", "wait-checks"),
            ("pending", "success", "wait-checks"),
            ("success", "success", "verify-and-merge"),
        ]:
            for integration in (None, 1):
                with self.subTest(status=status, check=check, integration=integration):
                    data = self.inspect_checks([check_run(1, 1, "failure"), check_run(2, 1, check)],
                                               integration, [{"context": "gate", "state": status}])
                    self.assertEqual(self.actions(data)[0]["action"], expected)

    def test_required_app_outcome_is_not_replaced_by_another_app(self):
        for required, unrelated, expected in [
            ("failure", "success", "repair-checks"),
            ("in_progress", "success", "wait-checks"),
            ("success", "failure", "verify-and-merge"),
            ("success", "in_progress", "verify-and-merge"),
        ]:
            with self.subTest(required=required, unrelated=unrelated):
                data = self.inspect_checks([check_run(10, 1, required), check_run(20, 2, unrelated)], 1)
                row = self.actions(data)[0]
                self.assertEqual(row["action"], expected)
                self.assertEqual(row["unverified_checks"], [])
                self.assertEqual(len(data["pull_requests"][0]["checks"]["gate"]), 2)
                # An offline replay retains the same issuer-bound decision.
                self.assertEqual(self.actions(json.loads(json.dumps(data)))[0]["action"], expected)

    def test_latest_rerun_is_selected_independently_for_each_app(self):
        for latest, expected in [("success", "verify-and-merge"),
                                 ("in_progress", "wait-checks")]:
            with self.subTest(latest=latest):
                data = self.inspect_checks([check_run(30, 2, "failure"),
                                            check_run(10, 1, "failure"), check_run(20, 1, latest)], 1)
                self.assertEqual(self.actions(data)[0]["action"], expected)

    def test_unbound_rule_retains_failures_and_pending_from_each_app(self):
        for outcome, expected in [("failure", "repair-checks"), ("queued", "wait-checks"),
                                  ("success", "verify-and-merge")]:
            with self.subTest(outcome=outcome):
                data = self.inspect_checks([check_run(10, 1, outcome), check_run(20, 2, "success")])
                self.assertEqual(self.actions(data)[0]["action"], expected)

    def test_missing_or_unknown_required_issuer_is_not_ready(self):
        for runs in [[check_run(1, 2, "success")], [check_run(1, None, "success")],
                     [check_run(1, 1, "success"), check_run(2, None, "success")],
                     [check_run(1, True, "success")]]:
            with self.subTest(runs=runs):
                row = self.actions(self.inspect_checks(runs, 1))[0]
                self.assertEqual(row["action"], "inspect-check-issuers")
                self.assertEqual(row["unverified_checks"], ["gate"])

    def test_unknown_issuer_does_not_hide_a_known_failure(self):
        for known, unknown in [("failure", "success"), ("success", "failure")]:
            with self.subTest(known=known, unknown=unknown):
                row = self.actions(self.inspect_checks([check_run(1, 1, known),
                                                       check_run(2, None, unknown)], 1))[0]
                self.assertEqual(row["action"], "repair-checks")
                self.assertEqual(row["failed_checks"], ["gate"])
                self.assertEqual(row["unverified_checks"], ["gate"])

    def test_status_creator_and_legacy_snapshot_do_not_prove_app_identity(self):
        status = {"context": "gate", "state": "success", "creator": {"id": 1}}
        data = self.inspect_checks([], 1, [status])
        for candidate in [data, snapshot(pull(1), integration=1)]:
            with self.subTest(candidate=candidate):
                row = self.actions(candidate)[0]
                self.assertEqual(row["action"], "inspect-check-issuers")
                self.assertEqual(row["unverified_checks"], ["gate"])

    def test_multiple_required_apps_with_one_context_are_each_evaluated(self):
        data = self.inspect_checks([check_run(1, 1, "success"), check_run(2, 2, "failure")], 1)
        data["required_checks"].append({"context": "gate", "integration_id": 2})
        row = self.actions(data)[0]
        self.assertEqual(row["action"], "repair-checks")
        self.assertEqual(row["failed_checks"], ["gate"])
        data["required_checks"].append({"context": "gate", "integration_id": 3})
        self.assertEqual(self.actions(data)[0]["unverified_checks"], ["gate"])

    def test_latest_status_overrides_only_the_older_status(self):
        data = self.inspect_checks([check_run(1, 1, "success")], 1,
                                   [{"context": "gate", "state": "pending"},
                                    {"context": "gate", "state": "success"}])
        self.assertEqual(self.actions(data)[0]["action"], "wait-checks")

    def test_fetches_pages_and_rejects_head_changed_during_inspection(self):
        with patch.object(DELIVERY, "command", return_value='[[1,2],[3]]') as command:
            self.assertEqual(DELIVERY.api("pulls", True), [1, 2, 3])
            self.assertIn("--paginate", command.call_args.args)
        old, new = pull(1), pull(1)
        new["head"] = copy.deepcopy(new["head"])
        new["head"]["sha"] = "c" * 40
        with patch.object(DELIVERY, "api", side_effect=[[old], new]), self.assertRaises(ValueError):
            DELIVERY.live_snapshot([1])


if __name__ == "__main__":
    unittest.main()
