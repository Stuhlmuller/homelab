#!/usr/bin/env python3
"""Offline coverage for live identity verification and the no-op denial probe."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("access_check", Path(__file__).with_name("tailscale-access-check.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AccessCheckTest(unittest.TestCase):
    def test_existing_ingress_tag_limits_mirror_dns_to_production_ci(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "config/tailscale-policy.json").read_text())
        self.assertEqual(policy["tagOwners"]["tag:homelab-ingress"], ["tag:k8s-operator"])
        self.assertTrue(any("autogroup:member" in grant["src"] and "*" in grant["dst"]
                            and "*" in grant["ip"] for grant in policy["grants"]))
        self.assertFalse(any("tag:homelab-dns" in grant["dst"] for grant in policy["grants"]))
        ci_dns = [grant for grant in policy["grants"]
                  if any(src.startswith("tag:homelab-ci-") for src in grant["src"])
                  and set(grant["ip"]) & {"udp:53", "tcp:53", "*"}]
        self.assertEqual({tuple(grant["src"]) for grant in ci_dns}, {("tag:homelab-ci-apply",)})
        self.assertEqual(policy["hosts"]["homelab-nas"], "100.111.238.93")
        self.assertEqual(policy["hosts"]["homelab-nas-lan"], "10.1.0.2")
        expected_apply_destinations = {
            "tag:homelab-ingress", "tag:k8s-operator", "tag:k8s", "tag:homelab-funnel",
            "homelab-nas", "homelab-nas-lan", "homelab-control-plane",
            "homelab-worker-0", "homelab-worker-1", "homelab-worker-2",
        }
        apply_destinations = {dst for grant in policy["grants"]
                              if "tag:homelab-ci-apply" in grant["src"] for dst in grant["dst"]}
        self.assertEqual(apply_destinations, expected_apply_destinations)
        for grant in ci_dns:
            self.assertNotIn("*", grant["dst"])
            self.assertNotIn("autogroup:member", grant["dst"])
        apply_tests = next(test for test in policy["tests"] if test["src"] == "tag:homelab-ci-apply")
        self.assertIn("homelab-nas:443", apply_tests["accept"])
        self.assertIn("homelab-control-plane:6443", apply_tests["accept"])
        self.assertIn("100.64.0.1:443", apply_tests["deny"])

    def test_codex_dns_exception_does_not_expand_ci_or_lan_access(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "config/tailscale-policy.json").read_text())
        self.assertEqual(policy["tagOwners"]["tag:codex-cloud"], ["autogroup:admin"])
        grants = [grant for grant in policy["grants"] if "tag:codex-cloud" in grant["src"]]
        self.assertEqual(grants, [
            {"src": ["tag:codex-cloud"], "dst": ["tag:homelab-ingress"],
             "ip": ["tcp:443", "tcp:53", "udp:53"]},
            {"src": ["tag:codex-cloud"], "dst": ["tag:k8s-operator"], "ip": ["tcp:443"]},
        ])

    def run_check(self, identity="plan", *, denial=True, message=None, groups=None, credentials=None):
        calls = []
        def fake(args):
            calls.append(args)
            if args[:2] == ["config", "view"]:
                user = {"username": "tailscale"} if credentials is None else credentials
                result = {"clusters": [{"cluster": {"server": MODULE.SERVER}}], "users": [{"user": user}]}
            elif args[:2] == ["auth", "whoami"]:
                result = {"status": {"userInfo": {"groups": groups or [f"tag:homelab-ci-{identity}", "system:authenticated"]}}}
            elif args[:2] == ["auth", "can-i"]:
                return subprocess.CompletedProcess(args, 0, "yes\n", "")
            elif "patch" in args and "--dry-run=server" not in args:
                return subprocess.CompletedProcess(args, 1 if denial else 0, "", message if message is not None else "homelab-ci-plan-dry-run: "+MODULE.DENIAL)
            else:
                return subprocess.CompletedProcess(args, 0, "application.argoproj.io/tailscale", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(result), "")
        output = io.StringIO()
        with patch.object(MODULE, "command", side_effect=fake), redirect_stdout(output), redirect_stderr(output):
            status = MODULE.main([identity])
        return status, output.getvalue(), calls

    def test_plan_requires_successful_dry_run_then_specific_real_write_denial(self):
        status, output, calls = self.run_check()
        self.assertEqual(status, 0, output)
        patches = [call for call in calls if "patch" in call]
        self.assertEqual(len(patches), 2)
        self.assertIn("--dry-run=server", patches[0])
        self.assertNotIn("--dry-run=server", patches[1])
        self.assertTrue(all("--patch=[]" in call for call in patches))
        self.assertTrue(all(call[1:5] == ["argocd", "patch", "application", "tailscale"] for call in patches))

    def test_missing_admission_or_unrelated_failures_do_not_pass(self):
        for kwargs in [{"denial": False}, {"message": "Forbidden by RBAC"}, {"message": "dial tcp: timeout"}]:
            with self.subTest(kwargs=kwargs):
                status, _, _ = self.run_check(**kwargs)
                self.assertEqual(status, 1)

    def test_wrong_identity_or_bearer_token_never_reaches_patch(self):
        for kwargs in [{"groups": ["tag:homelab-ci-apply"]}, {"groups": ["tag:homelab-ci-plan", "system:masters"]},
                       {"credentials": {"token": "synthetic-private-token"}}]:
            status, output, calls = self.run_check(**kwargs)
            self.assertEqual(status, 1)
            self.assertFalse(any("patch" in call for call in calls))
            self.assertNotIn("synthetic-private-token", output)

    def test_apply_uses_only_dry_run_and_checks_cluster_permission(self):
        status, output, calls = self.run_check("apply")
        self.assertEqual(status, 0, output)
        self.assertEqual(len([call for call in calls if "patch" in call]), 1)
        self.assertIn(["auth", "can-i", "*", "*", "--all-namespaces"], calls)


if __name__ == "__main__":
    unittest.main()
