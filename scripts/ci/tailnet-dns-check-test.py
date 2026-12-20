#!/usr/bin/env python3
"""Focused read-only DNS handoff checks with no cluster or tailnet writes."""
import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("dns_check", ROOT / "scripts/tailnet-dns-check.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
INVENTORY = json.loads((ROOT / "scripts/config/tailscale-private-dns.json").read_text())
NAMES = [name for name in INVENTORY["hostnames"] if name not in INVENTORY["retired_private_hostnames"]]
SEERR = "100.99.16.77"
SEERR_NAME = "seerr.stinkyboi.com"
PRIVATE_PROBE = next(name for name in NAMES if not name.startswith("*."))
AGENT_WILDCARD = "*.agents.oce.stinkyboi.com"
SERVER = "100.99.16.75"
TRAEFIK = "100.99.16.74"


def services():
    return {
        "tailnet-dns": {"metadata": {"annotations": {
            "tailscale.com/hostname": "homelab-dns", "tailscale.com/tags": "tag:homelab-ingress"}},
            "spec": {"type": "LoadBalancer", "loadBalancerClass": "tailscale", "ports": [
                {"port": 53, "protocol": "TCP"}, {"port": 53, "protocol": "UDP"}]},
            "status": {"loadBalancer": {"ingress": [
                {"hostname": "homelab-dns.tail67beb.ts.net"}, {"ip": SERVER}]}}},
        "traefik-private": {"metadata": {"labels": {"homelab.rst.io/private-dns": "approved"},
            "annotations": {"coredns.io/hostname": ",".join(NAMES)}},
            "status": {"loadBalancer": {"ingress": [
                {"hostname": "homelab-ingress.tail67beb.ts.net"}, {"ip": TRAEFIK}]}}},
        "seerr-tailnet": {"metadata": {"labels": {"homelab.rst.io/private-dns": "approved"},
            "annotations": {"coredns.io/hostname": SEERR_NAME}},
            "spec": {"type": "LoadBalancer", "loadBalancerClass": "tailscale",
                "allocateLoadBalancerNodePorts": False, "ports": [{"port": 443, "protocol": "TCP"}]},
            "status": {"loadBalancer": {"ingress": [{"ip": SEERR}]}}},
    }


def answer(server, hostname, kind, tcp=False):
    if server == "1.1.1.1" or kind in ("MX", "TXT") or hostname == "unrelated.stinkyboi.com":
        if kind == "A":
            return "NXDOMAIN", {"qr", "ra"}, set()
        return "NOERROR", {"qr", "ra"}, {(kind, "public-record")}
    if kind == "AAAA":
        return "NOERROR", {"qr", "aa"}, set()
    return "NOERROR", {"qr", "aa"}, {("A", SEERR if hostname == SEERR_NAME else TRAEFIK)}


class DnsTransport(unittest.TestCase):
    def test_udp_does_not_fall_back_to_tcp_on_truncation(self):
        truncated = ";; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 42\n;; flags: qr tc aa; QUERY: 1"
        with patch.object(CHECK, "run", return_value=truncated) as query:
            with self.assertRaisesRegex(RuntimeError, "Truncated DNS response"):
                CHECK.dns_answer(SERVER, SEERR_NAME, "A")
        self.assertEqual(query.call_args.args[-2:], ("+notcp", "+ignore"))


class DirectDnsCheck(unittest.TestCase):
    def setUp(self):
        self.services = services()
        self.patches = [
            patch.object(CHECK, "service", side_effect=lambda _, name: self.services[name]),
            patch.object(CHECK, "selected_services", return_value={("traefik", "traefik-private"), ("envoy-gateway-system", "seerr-tailnet")}),
            patch.object(CHECK.SIGNER, "inspect_service_identity", side_effect=lambda target: {
                "lock_enabled": True, "signed": True, "dns": target[3] + ".tail67beb.ts.net"}),
            patch.object(CHECK, "dns_answer", side_effect=answer),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_checks_all_names_and_both_transports(self):
        with redirect_stdout(io.StringIO()) as output:
            CHECK.verify(SERVER)
        self.assertIn(f"{len(NAMES) + 1} approved names", output.getvalue())
        CHECK.SIGNER.inspect_service_identity.assert_any_call(CHECK.SIGNER.DNS_TARGET)
        CHECK.SIGNER.inspect_service_identity.assert_any_call(CHECK.SIGNER.SEERR_TARGET)
        for name in [*NAMES, SEERR_NAME]:
            query = name.replace("*.", "dns-preflight.", 1)
            for kind in ("A", "AAAA"):
                for tcp in (False, True):
                    CHECK.dns_answer.assert_any_call(SERVER, query, kind, tcp)

    def test_routine_check_follows_later_approved_names(self):
        self.services["traefik-private"]["metadata"]["annotations"]["coredns.io/hostname"] = (
            f"{PRIVATE_PROBE},new-app.foo.stinkyboi.com")
        CHECK.verify(SERVER)
        self.assertTrue(any(call.args[1] == "new-app.foo.stinkyboi.com"
                            for call in CHECK.dns_answer.call_args_list))

    def test_mastodon_is_private_after_migration(self):
        self.services["traefik-private"]["metadata"]["annotations"]["coredns.io/hostname"] += ",mastodon.stinkyboi.com"
        CHECK.verify(SERVER)
        for kind in ("A", "AAAA"):
            for tcp in (False, True):
                CHECK.dns_answer.assert_any_call(SERVER, "mastodon.stinkyboi.com", kind, tcp)
        self.assertFalse(any(call.args[:2] == ("1.1.1.1", "mastodon.stinkyboi.com")
                             for call in CHECK.dns_answer.call_args_list))

    def test_wrong_service_or_peer_identity_fails_before_dns(self):
        CHECK.selected_services.return_value.add(("another", "service"))
        with self.assertRaisesRegex(RuntimeError, "Private DNS publishers differ"):
            CHECK.verify(SERVER)
        CHECK.selected_services.return_value.remove(("another", "service"))
        with self.assertRaisesRegex(RuntimeError, "differs"):
            CHECK.verify("100.99.16.76")
        CHECK.SIGNER.inspect_service_identity.side_effect = RuntimeError("required node signature is absent")
        with self.assertRaisesRegex(RuntimeError, "signature"):
            CHECK.verify(SERVER)

    def test_legacy_publisher_does_not_pass_seerr_cutover_verification(self):
        CHECK.selected_services.return_value.remove(("envoy-gateway-system", "seerr-tailnet"))
        with self.assertRaisesRegex(RuntimeError, "Private DNS publishers differ"):
            CHECK.verify(SERVER)

    def test_dedicated_service_publishes_only_seerr(self):
        annotations = self.services["traefik-private"]["metadata"]["annotations"]
        annotations["coredns.io/hostname"] += "," + SEERR_NAME
        with self.assertRaisesRegex(RuntimeError, "Duplicate private DNS publisher"):
            CHECK.verify(SERVER)
        annotations["coredns.io/hostname"] = ",".join(NAMES)
        CHECK.dns_answer.side_effect = lambda server, hostname, kind, tcp=False: (
            ("NOERROR", {"qr", "aa"}, {("A", TRAEFIK)})
            if server == SERVER and hostname == SEERR_NAME and kind == "A"
            else answer(server, hostname, kind, tcp))
        with self.assertRaisesRegex(RuntimeError, SEERR_NAME):
            CHECK.verify(SERVER)
        CHECK.dns_answer.side_effect = answer
        CHECK.verify(SERVER)

    def test_unlocked_publisher_requires_its_exact_peer_address(self):
        addresses = {CHECK.SIGNER.DNS_TARGET: SERVER, CHECK.SIGNER.SEERR_TARGET: SEERR}

        def observe(target):
            return {"lock_enabled": False, "signed": False, "dns": target[3] + ".tail67beb.ts.net",
                    "addresses": [addresses[target]]}

        CHECK.SIGNER.inspect_service_identity.side_effect = observe
        CHECK.verify(SERVER)
        addresses[CHECK.SIGNER.SEERR_TARGET] = TRAEFIK
        with self.assertRaisesRegex(RuntimeError, "verified Tailscale peer"):
            CHECK.verify(SERVER)

    def test_public_fallthrough_cannot_pass_private_answer(self):
        for cached in (False, True):
            def leaked(server, hostname, kind, tcp=False):
                status, flags, records = answer(server, hostname, kind, tcp)
                if hostname == PRIVATE_PROBE and kind == "A" and server == SERVER:
                    return status, {"qr", "ra"} | ({"aa"} if cached else set()), records
                return status, flags, records
            CHECK.dns_answer.side_effect = leaked
            with self.subTest(cached=cached), self.assertRaisesRegex(RuntimeError, "fell through"):
                CHECK.verify(SERVER)

    def test_recursive_empty_aaaa_cannot_pass_private_answer(self):
        def leaked(server, hostname, kind, tcp=False):
            status, flags, records = answer(server, hostname, kind, tcp)
            if hostname == PRIVATE_PROBE and kind == "AAAA" and server == SERVER:
                return status, {"qr", "aa", "ra"}, records
            return status, flags, records
        CHECK.dns_answer.side_effect = leaked
        with self.assertRaisesRegex(RuntimeError, "Private AAAA"):
            CHECK.verify(SERVER)

    def test_missing_wildcard_answer_fails(self):
        self.services["traefik-private"]["metadata"]["annotations"]["coredns.io/hostname"] = AGENT_WILDCARD
        query = AGENT_WILDCARD.replace("*.", "dns-preflight.", 1)

        def missing(server, hostname, kind, tcp=False):
            if hostname == query and kind == "A":
                return "NXDOMAIN", {"qr", "aa"}, set()
            return answer(server, hostname, kind, tcp)
        CHECK.dns_answer.side_effect = missing
        with self.assertRaisesRegex(RuntimeError, "dns-preflight.agents"):
            CHECK.verify(SERVER)

    def test_tcp_or_udp_failure_fails(self):
        for failed_tcp in (False, True):
            def unavailable(server, hostname, kind, tcp=False):
                if server == SERVER and hostname == PRIVATE_PROBE and kind == "A" and tcp == failed_tcp:
                    raise RuntimeError("DNS transport unavailable")
                return answer(server, hostname, kind, tcp)
            CHECK.dns_answer.side_effect = unavailable
            with self.subTest(tcp=failed_tcp), self.assertRaisesRegex(RuntimeError, "transport"):
                CHECK.verify(SERVER)

    def test_public_records_must_match(self):
        def changed(server, hostname, kind, tcp=False):
            if server == SERVER and hostname == "stinkyboi.com" and kind == "MX":
                return "NOERROR", {"qr", "ra"}, {("MX", "wrong")}
            return answer(server, hostname, kind, tcp)
        CHECK.dns_answer.side_effect = changed
        with self.assertRaisesRegex(RuntimeError, "Public fallthrough"):
            CHECK.verify(SERVER)

    def test_cached_public_records_may_have_authoritative_flag(self):
        def cached(server, hostname, kind, tcp=False):
            status, flags, records = answer(server, hostname, kind, tcp)
            if server == SERVER and (kind in ("MX", "TXT") or hostname == "unrelated.stinkyboi.com"):
                return status, flags | {"aa"}, records
            return status, flags, records
        CHECK.dns_answer.side_effect = cached
        CHECK.verify(SERVER)


if __name__ == "__main__":
    unittest.main()
