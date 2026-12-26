#!/usr/bin/env python3
"""Negative tests for deleted-unit Terragrunt apply range selection."""

import importlib.util
import unittest
from pathlib import Path


script = Path(__file__).with_name("terragrunt_apply_range.py")
spec = importlib.util.spec_from_file_location("terragrunt_apply_range", script)
apply_range = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply_range)

BASE = "1" * 40
HEAD = "2" * 40


class ApplyRangeTests(unittest.TestCase):
    def test_push_range_allows_deleted_units_only_for_ancestor(self):
        self.assertEqual(
            apply_range.apply_args("push", {"before": BASE}, HEAD, lambda base, head: True),
            ["--filter", f"[{BASE}...HEAD]", "--filter-allow-destroy"],
        )

    def test_dispatch_can_replay_a_previously_skipped_retirement(self):
        event = {"inputs": {"apply_from_sha": BASE}}
        self.assertEqual(
            apply_range.apply_args("workflow_dispatch", event, HEAD, lambda base, head: True),
            ["--filter", f"[{BASE}...HEAD]", "--filter-allow-destroy"],
        )

    def test_dispatch_without_range_is_a_current_full_apply(self):
        self.assertEqual(
            apply_range.apply_args("workflow_dispatch", {"inputs": {}}, HEAD, lambda *_: False),
            [],
        )

    def test_schedule_is_a_current_full_apply(self):
        self.assertEqual(apply_range.apply_args("schedule", {}, HEAD, lambda *_: False), [])

    def test_non_ancestor_range_is_rejected(self):
        event = {"inputs": {"apply_from_sha": BASE}}
        with self.assertRaisesRegex(ValueError, "ancestor"):
            apply_range.apply_args("workflow_dispatch", event, HEAD, lambda base, head: False)

    def test_malformed_sha_is_rejected(self):
        event = {"inputs": {"apply_from_sha": "not-a-commit"}}
        with self.assertRaisesRegex(ValueError, "full lowercase commit SHAs"):
            apply_range.apply_args("workflow_dispatch", event, HEAD, lambda *_: True)

    def test_same_commit_range_is_rejected(self):
        event = {"inputs": {"apply_from_sha": HEAD}}
        with self.assertRaisesRegex(ValueError, "start before"):
            apply_range.apply_args("workflow_dispatch", event, HEAD, lambda *_: True)


if __name__ == "__main__":
    unittest.main()
