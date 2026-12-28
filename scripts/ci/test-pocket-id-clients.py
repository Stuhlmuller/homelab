"""Registration must reject unexpected principals before granting access."""

import runpy
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

clients = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pocket-id-clients.py"))


class ClientRegistrationTest(unittest.TestCase):
    expected = {
        "infrastructure-admins": {"owner"},
        "media-admins": {"owner"},
        "homelab-users": {"owner", "reader"},
    }

    def test_argocd_is_restricted_to_infrastructure_admins(self):
        with patch.dict(clients["register"].__globals__, provision_client=Mock()) as scope:
            clients["register"](self.fail, "argocd", self.expected, "unused")
            scope["provision_client"].assert_called_once_with(
                self.fail, "argocd", "unused", self.expected, ("infrastructure-admins",),
                ["https://argocd.stinkyboi.com/api/dex/callback"],
            )

    def test_compass_requires_all_three_client_bindings(self):
        self.assertEqual(set(clients["ACCESS"]["compass"]), set(self.expected))
        self.assertEqual(clients["NATIVE_CLIENTS"]["compass"], [
            "https://compass.stinkyboi.com/api/auth/callback/homepage-oidc",
        ])

    def test_shelfmark_native_client(self):
        register = clients["register"]
        provision = Mock()
        with patch.dict(register.__globals__, {"provision_client": provision}):
            register(self.fail, "shelfmark", self.expected, "generated-placeholder")
        provision.assert_called_once_with(
            self.fail, "shelfmark", "generated-placeholder", self.expected,
            ("media-admins", "homelab-users"), ["https://shelfmark.stinkyboi.com/api/auth/oidc/callback"],
        )

    def test_unsupported_clients_never_touch_the_api(self):
        for app in ("radarr", "sonarr", "prowlarr", "deluge", "seerr"):
            with self.subTest(app=app), self.assertRaisesRegex(ValueError, "Unsupported"):
                clients["register"](self.fail, app, self.expected, "unused")

    def test_user_access_is_limited_to_approved_apps(self):
        readers = {app for app, groups in clients["ACCESS"].items() if "homelab-users" in groups}
        self.assertEqual(readers, {
            "seerr", "shelfmark", "calibre-web", "plex", "immich", "home-assistant",
            "affine", "opengym", "dawarich", "compass",
        })
        for app in clients["MEDIA"] + ("maintainerr", "grafana", "harbor", "argocd"):
            self.assertNotIn("homelab-users", clients["ACCESS"][app])
        self.assertNotIn("unknown", clients["ACCESS"])

    def test_media_gateways_have_no_direct_browser_routes(self):
        import yaml

        apps = Path(__file__).resolve().parents[2] / "clusters/homelab/apps"
        routes = yaml.safe_load((apps / "traefik/route-config/routes.yaml").read_text())
        for app in (*clients["MEDIA"], "maintainerr"):
            with self.subTest(app=app):
                host = f"{app}.stinkyboi.com"
                self.assertNotIn(host, str(routes["http"]["routers"]))
                if app == "maintainerr":
                    self.assertNotIn("maintainerr.media.svc", str(routes["http"]["services"]))
                resources = list(yaml.safe_load_all(subprocess.check_output(
                    ["kubectl", "kustomize", str(apps / app)]
                )))
                self.assertFalse(any(obj["kind"] == "VirtualService" for obj in resources))
                route, = [obj for obj in resources if obj["kind"] == "HTTPRoute"]
                policy, = [obj["spec"] for obj in resources if obj["kind"] == "SecurityPolicy"]
                self.assertEqual(route["spec"]["hostnames"], [host])
                self.assertEqual(policy["targetRefs"], [{
                    "group": "gateway.networking.k8s.io", "kind": "HTTPRoute",
                    "name": route["metadata"]["name"],
                }])
                oidc = policy["oidc"]
                self.assertEqual(oidc["provider"]["issuer"], "https://id.stinkyboi.com")
                self.assertEqual(oidc["redirectURL"], f"https://{host}/oauth2/callback")
                self.assertEqual(oidc["clientIDRef"], {"name": app + ".oidc"})
                self.assertEqual(oidc["clientSecret"], oidc["clientIDRef"])

    def test_maintainerr_route_covers_dashboard_and_api_on_the_same_host(self):
        import yaml

        overlay = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/maintainerr"
        resources = list(yaml.safe_load_all(subprocess.check_output(
            ["kubectl", "kustomize", str(overlay)]
        )))
        route, = [obj for obj in resources if obj["kind"] == "HTTPRoute"]
        self.assertEqual(route["metadata"]["namespace"], "media")
        self.assertEqual(route["spec"]["parentRefs"], [{
            "group": "gateway.networking.k8s.io", "kind": "Gateway",
            "name": "maintainerr", "sectionName": "https",
        }])
        rule, = route["spec"]["rules"]
        self.assertEqual(rule["matches"], [{"path": {"type": "PathPrefix", "value": "/"}}])
        self.assertEqual(rule["backendRefs"], [{
            "group": "", "kind": "Service", "name": "maintainerr", "port": 6246, "weight": 1,
        }])
        secret, = [obj for obj in resources if obj["kind"] == "ExternalSecret"]
        self.assertEqual(secret["metadata"]["namespace"], "media")
        self.assertEqual(secret["spec"]["target"]["name"], "maintainerr.oidc")
        self.assertEqual(secret["spec"]["target"]["template"]["data"], {
            "client-id": "homelab-maintainerr", "client-secret": "{{ .password }}",
        })

    def test_maintainerr_rejects_an_unexpected_member_before_client_writes(self):
        register = clients["register_maintainerr"]
        api = Mock(side_effect=[
            {"data": [{"name": "media-admins", "id": "g"}]},
            {"name": "media-admins", "notes": clients["MARKER"], "users": [{"id": "outsider"}]},
        ])
        with patch.dict(register.__globals__, {"password": Mock(return_value="generated-placeholder")}):
            with self.assertRaisesRegex(ValueError, "membership"):
                register(api, self.expected)
        self.assertEqual([call.args for call in api.call_args_list], [
            ("user-groups?limit=100",), ("user-groups/g",),
        ])

    def test_media_registration_scope(self):
        self.assertEqual(set(clients["MEDIA"]), {"radarr", "sonarr", "prowlarr", "deluge"})
        for app in ("compass", "seerr", "grafana"):
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                clients["register"](self.fail, app, self.expected, "unused", media=True)

        def api(path):
            if path == "user-groups?limit=100":
                return {"data": [{"name": "media-admins", "id": "g"}]}
            self.assertEqual(path, "user-groups/g")
            return {"name": "media-admins", "notes": clients["MARKER"],
                    "users": [{"id": "owner"}, {"id": "other"}]}

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](api, "deluge", self.expected, "unused", media=True)

    def test_calibre_web_allows_readers(self):
        register = clients["register_calibre_web"]
        password = Mock(return_value="generated-placeholder")
        provision = Mock()
        with patch.dict(register.__globals__, {"password": password, "provision_client": provision}):
            register(self.fail, self.expected)

        password.assert_called_once_with("media", "calibre-web.oidc", "client-secret")
        provision.assert_called_once_with(
            self.fail, "calibre-web", "generated-placeholder", self.expected,
            ("media-admins", "homelab-users"), ["https://calibre-web.stinkyboi.com/oauth2/callback"],
        )

    def test_maintainerr_registers_only_the_media_admin_client(self):
        register = clients["register_maintainerr"]
        password = Mock(return_value="generated-placeholder")
        provision = Mock()
        with patch.dict(register.__globals__, {"password": password, "provision_client": provision}):
            register(self.fail, self.expected)

        password.assert_called_once_with("media", "maintainerr.oidc", "client-secret")
        provision.assert_called_once_with(
            self.fail, "maintainerr", "generated-placeholder", self.expected,
            ("media-admins",), ["https://maintainerr.stinkyboi.com/oauth2/callback"],
        )

    def test_empty_group_is_rejected_without_assignment(self):
        reads = []

        def api(path):
            if path == "user-groups?limit=100":
                return {"data": [{"id": "g", "name": "homelab-users"}]}
            self.assertEqual(path, "user-groups/g")
            reads.append(path)
            return {"notes": clients["MARKER"], "name": "homelab-users", "users": []}

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](api, "immich", self.expected, "unused")
        self.assertEqual(len(reads), 1)

    def test_user_membership_drift_blocks_registration(self):
        group = {"name": "homelab-users", "id": "g", "notes": clients["MARKER"],
                 "users": [{"id": "owner"}, {"id": "stranger"}]}
        api = Mock(side_effect=[{"data": [group]}, group])
        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](api, "immich", self.expected, "unused")
        self.assertEqual(api.call_count, 2)

    def test_unexpected_member(self):
        group = {
            "name": "infrastructure-admins", "id": "g", "notes": clients["MARKER"],
            "users": [{"id": "other"}],
        }

        def read_only(path):
            return {"user-groups?limit=100": {"data": [group]}, "user-groups/g": group}[path]

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](read_only, "grafana", self.expected, "unused")


if __name__ == "__main__":
    unittest.main()
