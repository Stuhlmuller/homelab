#!/usr/bin/env python3
"""Offline coverage for CI network boundaries, identity and the no-op denial probe."""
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


CONFIG = Path(__file__).resolve().parents[1] / "config"


class AccessCheckTest(unittest.TestCase):
    def test_operator_policy_preserves_talos_routes_and_scopes_member_destinations(self):
        policy = json.loads((CONFIG / "tailscale-policy.json").read_text())
        hosts = {"homelab-control-plane": "10.1.0.199", **{
            f"homelab-worker-{i}": f"10.1.0.{200+i}" for i in range(3)
        }}
        self.assertEqual(policy["hosts"], hosts)
        self.assertEqual(policy["acls"], [])
        self.assertFalse(any("*" in grant["dst"] for grant in policy["grants"]))
        destinations = [
            "autogroup:member", "autogroup:internet", "10.1.0.0/24",
            "tag:k8s-operator", "tag:k8s", "tag:ci", "tag:homelab-ingress",
            "tag:homelab-funnel", "tag:homelab-ci-plan", "tag:homelab-ci-apply",
            "tag:homelab-ci-cordium", "tag:codex-cloud", "tag:codex-cloud-signer",
        ]
        self.assertEqual([g for g in policy["grants"] if "*" in g["ip"]],
                         [{"src": ["autogroup:member"], "dst": destinations, "ip": ["*"]}])
        member = [g for g in policy["grants"] if "autogroup:member" in g["src"]]
        self.assertEqual({dst for g in member for dst in g["dst"]}, set(destinations))
        self.assertEqual([g for g in policy["grants"] if "tag:homelab-ci-apply" in g["src"]], [
            {"src": ["tag:homelab-ci-plan", "tag:homelab-ci-apply"],
             "dst": ["tag:k8s-operator"], "ip": ["tcp:443"]},
            {"src": ["tag:homelab-ci-apply", "tag:homelab-ci-cordium"],
             "dst": ["tag:homelab-ingress"], "ip": ["tcp:443"]},
            {"src": ["tag:homelab-ci-apply"], "dst": ["tag:homelab-ingress"], "ip": ["tcp:53", "udp:53"]},
            {"src": ["tag:homelab-ci-apply"], "dst": list(hosts), "ip": ["tcp:50000"]},
            {"src": ["tag:homelab-ci-plan", "tag:homelab-ci-apply"],
             "dst": ["svc:homelab-ci-api"], "ip": ["tcp:443"]},
        ])
        self.assertFalse({"tag:homelab-ci-renovate", "tag:homelab-harbor-registry"} & policy["tagOwners"].keys())
        for src in ("tag:ci", "tag:k8s", "tag:k8s-operator"):
            self.assertFalse(any(src in g["src"] for g in policy["grants"]))
        tests = next(t for t in policy["tests"] if t["src"] == "tag:homelab-ci-apply" and not t.get("proto"))
        self.assertTrue({host + ":50000" for host in hosts}.issubset(tests["accept"]))
        self.assertTrue({"10.1.0.2:2049", "homelab-control-plane:6443",
                         "tag:homelab-ingress:80", "tag:codex-cloud:443",
                         "tag:homelab-ci-cordium:443"}.issubset(tests["deny"]))

    def test_staged_grants_stay_separate_and_preserve_their_boundaries(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "config/tailscale-policy.json").read_text())
        stage = json.loads((CONFIG / "tailscale-policy-staged.json").read_text())
        self.assertEqual(set(stage), {"hosts", "tagOwners", "grants", "tests"})
        policy["hosts"].update(stage["hosts"])
        policy["grants"].extend(stage["grants"])
        policy["tests"] = stage["tests"] + policy["tests"]
        self.assertEqual(stage["tagOwners"], {
            "tag:homelab-ci-renovate": ["autogroup:admin"], "tag:homelab-harbor-registry": ["autogroup:admin"]})
        self.assertEqual([g for g in stage["grants"] if "tag:homelab-ci-renovate" in g["src"]], [
            {"src": ["tag:homelab-ci-renovate"], "dst": ["tag:homelab-harbor-registry"], "ip": ["tcp:443"]}])
        relay = next(t for t in stage["tests"] if t["src"] == "tag:homelab-ci-renovate")
        self.assertEqual(relay["accept"], ["tag:homelab-harbor-registry:443"])
        self.assertTrue({"svc:homelab-ci-api:443", "tag:homelab-ci-api:443",
                         "homelab-nas-lan:2049", "homelab-control-plane:6443"}.issubset(relay["deny"]))
        self.assertEqual(policy["tagOwners"]["tag:homelab-ingress"], ["tag:k8s-operator"])
        self.assertFalse(any("autogroup:member" in grant["src"] for grant in stage["grants"]))
        for grant in policy["grants"]:
            if "autogroup:member" in grant["src"]:
                self.assertTrue({"*", "tag:homelab-ci-api", "svc:homelab-ci-api"}.isdisjoint(grant["dst"]))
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
            "svc:homelab-ci-api",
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

    def test_api_service_approval_and_access_do_not_include_raw_proxy_devices(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "config/tailscale-policy.json").read_text())
        service, tag = "svc:homelab-ci-api", "tag:homelab-ci-api"
        sources = ["tag:homelab-ci-plan", "tag:homelab-ci-apply"]
        self.assertEqual(policy["tagOwners"][tag], ["tag:k8s-operator"])
        self.assertEqual(policy["autoApprovers"]["services"], {
            "tag:ci": ["tag:ci"], service: [tag],
        })
        # The isolated proxy identity must not inherit route/exit-node approval
        # or broad outbound authority from the ordinary tag:k8s proxy default.
        self.assertNotIn(tag, policy["autoApprovers"]["exitNode"])
        self.assertTrue(all(tag not in owners for owners in policy["autoApprovers"]["routes"].values()))
        self.assertFalse(any(tag in owners for owners in policy["tagOwners"].values()))
        self.assertFalse(any(tag in grant["src"] or tag in grant["dst"] for grant in policy["grants"]))
        self.assertEqual([grant for grant in policy["grants"] if service in grant["dst"]], [
            {"src": sources, "dst": [service], "ip": ["tcp:443"]},
        ])
        for source in sources:
            # A wildcard destination would bypass the exact-Service boundary.
            self.assertFalse(any("*" in grant["dst"] for grant in policy["grants"]
                                 if source in grant["src"]))
            tcp = next(test for test in policy["tests"]
                       if test["src"] == source and test.get("proto") == "tcp")
            self.assertEqual(tcp["accept"], [service + ":443"])
            self.assertEqual(set(tcp["deny"]), {service + ":53", service + ":80", tag + ":443"})
            udp = next(test for test in policy["tests"]
                       if test["src"] == source and test.get("proto") == "udp")
            self.assertEqual(udp["deny"], [service + ":443"])
        for source in ("tag:ci", "tag:k8s", "tag:k8s-operator", "tag:homelab-ci-cordium", "tag:codex-cloud"):
            tests = next(test for test in policy["tests"] if test["src"] == source)
            self.assertTrue({service + ":443", tag + ":443"}.issubset(tests["deny"]))
        isolated = next(test for test in policy["tests"] if test["src"] == tag)
        self.assertTrue({"tag:k8s-operator:443", "tag:homelab-ingress:443",
                         "tag:homelab-ingress:53", "homelab-control-plane:6443",
                         "10.1.0.2:2049"}.issubset(isolated["deny"]))

    def test_codex_dns_exception_does_not_expand_ci_or_lan_access(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "config/tailscale-policy.json").read_text())
        self.assertEqual(policy["tagOwners"]["tag:codex-cloud"], ["autogroup:admin"])
        grants = [grant for grant in policy["grants"] if "tag:codex-cloud" in grant["src"]]
        self.assertEqual(grants, [
            {"src": ["tag:codex-cloud"], "dst": ["tag:homelab-ingress"],
             "ip": ["tcp:443", "tcp:53", "udp:53"]},
            {"src": ["tag:codex-cloud"], "dst": ["tag:k8s-operator"], "ip": ["tcp:443"]},
        ])

    def run_check(self, identity="plan", *, denial=True, message=None, groups=None, credentials=None,
                  mode="auth", candidate_url=MODULE.DEDICATED_SERVER, candidate_fail=False,
                  candidate_message=None, observed=1, available='True'):
        calls = []
        def fake(args, server=None):
            calls.append((args, server))
            if args[:2] == ["config", "view"]:
                user = {"username": "tailscale"} if credentials is None else credentials
                result = {"clusters": [{"cluster": {"server": MODULE.SERVER}}], "users": [{"user": user}]}
            elif args[:3] == ["get", "proxygroup.tailscale.com", "homelab-ci-api"]:
                conditions = [{"type": k, "status": "True", "observedGeneration": observed}
                              for k in ("ProxyGroupReady", "KubeAPIServerProxyConfigured", "KubeAPIServerProxyValid")]
                conditions.append({"type": "ProxyGroupAvailable", "status": available})
                result = {"metadata": {"generation": 1}, "status": {"url": candidate_url, "conditions": conditions},
                          "spec": {"type": "kube-apiserver", "tags": ["tag:homelab-ci-api"],
                                   "proxyClass": "homelab-ci-api",
                                   "kubeAPIServer": {"mode": mode, "hostname": "homelab-ci-api"}}}
            elif args[:2] == ["auth", "whoami"]:
                result = {"status": {"userInfo": {"groups": groups or [f"tag:homelab-ci-{identity}", "system:authenticated"]}}}
            elif args[:2] == ["auth", "can-i"]:
                return subprocess.CompletedProcess(args, 0 if not candidate_fail or server is None else 1,
                                                   "yes\n" if not candidate_fail or server is None else "", "")
            elif "patch" in args and "--dry-run=server" not in args:
                denied = denial if identity == "plan" else True
                stderr = candidate_message if server is not None and candidate_message is not None else message
                if stderr is None:
                    stderr = "homelab-ci-plan-dry-run: "+MODULE.DENIAL
                return subprocess.CompletedProcess(args, 1 if denied else 0, "", stderr)
            else:
                return subprocess.CompletedProcess(args, 0, "application.argoproj.io/tailscale", "")
            return subprocess.CompletedProcess(args, 0, json.dumps(result), "")
        output = io.StringIO()
        with patch.object(MODULE, "command", side_effect=fake), redirect_stdout(output), redirect_stderr(output):
            status = MODULE.main([identity])
        return status, output.getvalue(), calls

    def test_missing_availability_or_stale_conditions_stop_before_dedicated_access(self):
        for case in ({"observed": 0}, {"available": "False"}):
            status, _, calls = self.run_check(**case)
            self.assertEqual(status, 1)
            self.assertFalse(any(server for _, server in calls))

    def test_plan_requires_successful_dry_run_then_specific_real_write_denial(self):
        status, output, calls = self.run_check()
        self.assertEqual(status, 0, output)
        patches = [call for call, server in calls if server is None and "patch" in call]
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
            self.assertFalse(any("patch" in call for call, _ in calls))
            self.assertNotIn("synthetic-private-token", output)

    def test_apply_uses_only_dry_run_and_checks_cluster_permission(self):
        status, output, calls = self.run_check("apply")
        self.assertEqual(status, 0, output)
        self.assertEqual(len([call for call, server in calls if server is None and "patch" in call]), 1)
        self.assertIn((["auth", "can-i", "*", "*", "--all-namespaces"], None), calls)

    def test_dedicated_endpoint_requires_auth_mode_before_connection(self):
        status, _, calls = self.run_check(mode="noauth")
        self.assertEqual(status, 1)
        self.assertFalse(any(server for _, server in calls))

    def test_dual_plan_verifies_observed_fixed_endpoint_and_exact_boundary_twice(self):
        status, output, calls = self.run_check()
        self.assertEqual(status, 0, output)
        self.assertTrue(all(server in (None, MODULE.DEDICATED_SERVER) for _, server in calls))
        self.assertIn((["get", "proxygroup.tailscale.com", "homelab-ci-api", "-o", "json"], None), calls)
        for server in (None, MODULE.DEDICATED_SERVER):
            with self.subTest(server=server):
                self.assertIn((["auth", "whoami", "-o", "json"], server), calls)
                patches = [(args, endpoint) for args, endpoint in calls
                           if "patch" in args and endpoint == server]
                self.assertEqual(len(patches), 2)
                self.assertIn("--dry-run=server", patches[0][0])
                self.assertNotIn("--dry-run=server", patches[1][0])
                self.assertTrue(all("--patch=[]" in args for args, _ in patches))

    def test_dual_apply_checks_both_endpoints_without_real_patch(self):
        status, output, calls = self.run_check("apply")
        self.assertEqual(status, 0, output)
        for server in (None, MODULE.DEDICATED_SERVER):
            patches = [(args, endpoint) for args, endpoint in calls
                       if "patch" in args and endpoint == server]
            self.assertEqual(len(patches), 1)
            self.assertIn("--dry-run=server", patches[0][0])
            self.assertIn((["auth", "can-i", "*", "*", "--all-namespaces"], server), calls)

    def test_candidate_url_mismatch_blocks_candidate_and_dynamic_server_input(self):
        status, output, calls = self.run_check(candidate_url="https://unexpected.example")
        self.assertEqual(status, 1)
        self.assertIn("status URL does not match", output)
        self.assertFalse(any(server == MODULE.DEDICATED_SERVER for _, server in calls))
        output = io.StringIO()
        with patch.object(MODULE, "command") as command, redirect_stdout(output), redirect_stderr(output):
            with self.assertRaises(SystemExit) as error:
                MODULE.main(["plan", "--server=https://untrusted.example"])
        status = error.exception.code
        self.assertEqual(status, 2)
        command.assert_not_called()

    def test_dual_plan_rejects_wrong_specific_denial_on_candidate(self):
        status, output, calls = self.run_check(candidate_message="Forbidden by another policy")
        self.assertEqual(status, 1)
        self.assertIn("Expected plan write admission denial", output)
        self.assertTrue(any(server == MODULE.DEDICATED_SERVER and "patch" in args
                            and "--dry-run=server" not in args for args, server in calls))

    def test_primary_failure_prevents_candidate_lookup_or_fallback(self):
        status, output, calls = self.run_check(denial=False)
        self.assertEqual(status, 1)
        self.assertFalse(any(args[:2] == ["get", "proxygroup.tailscale.com"] for args, _ in calls))
        self.assertFalse(any(server == MODULE.DEDICATED_SERVER for _, server in calls))

    def test_candidate_failure_stops_without_fallback(self):
        status, output, calls = self.run_check("apply", candidate_fail=True)
        self.assertEqual(status, 1)
        self.assertIn("private output withheld", output)
        self.assertTrue(any(server == MODULE.DEDICATED_SERVER for _, server in calls))
        self.assertEqual(calls[-1][1], MODULE.DEDICATED_SERVER)


if __name__ == "__main__":
    unittest.main()
