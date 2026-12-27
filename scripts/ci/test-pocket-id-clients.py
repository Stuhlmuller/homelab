"""Registration must reject unexpected principals before granting access."""

import runpy
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

clients = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pocket-id-clients.py"))


class ClientRegistrationTest(unittest.TestCase):
    def test_argocd_is_restricted_to_infrastructure_admins(self):
        with patch.dict(clients["register"].__globals__, provision_client=Mock()) as scope:
            clients["register"](self.fail, "argocd", "owner", "unused")
            scope["provision_client"].assert_called_once_with(
                self.fail, "argocd", "unused", "owner", ("infrastructure-admins",),
                ["https://argocd.stinkyboi.com/api/dex/callback"],
            )

    def test_shelfmark_native_client(self):
        register = clients["register"]
        provision = Mock()
        with patch.dict(register.__globals__, {"provision_client": provision}):
            register(self.fail, "shelfmark", "owner", "generated-placeholder")
        provision.assert_called_once_with(
            self.fail, "shelfmark", "generated-placeholder", "owner",
            ("media-admins",), ["https://shelfmark.stinkyboi.com/api/auth/oidc/callback"],
        )

    def test_unsupported_clients_never_touch_the_api(self):
        for app in ("compass", "radarr", "sonarr", "prowlarr", "deluge", "seerr"):
            with self.subTest(app=app), self.assertRaisesRegex(ValueError, "Unsupported"):
                clients["register"](self.fail, app, "owner", "unused")

    def test_shelfmark_requester_cannot_be_an_admin(self):
        api = Mock(return_value={"id": "member", "isAdmin": True})
        with self.assertRaisesRegex(ValueError, "non-admin"):
            clients["grant_shelfmark_requester"](api, "member")
        api.assert_called_once_with("users/member")

    def test_shelfmark_requester_does_not_change_other_clients(self):
        admins = {"id": "admins", "name": "media-admins"}
        requesters = {"id": "requesters", "name": "shelfmark-requesters"}
        client = {
            "id": "homelab-shelfmark",
            "notes": clients["MARKER"],
            "callbackURLs": clients["NATIVE_CLIENTS"]["shelfmark"],
            "isPublic": False,
            "isGroupRestricted": True,
            "pkceEnabled": True,
            "tokenSigningAlg": "RS256",
            "allowedUserGroups": [admins],
        }
        group = {
            "name": "shelfmark-requesters",
            "notes": clients["MARKER"],
            "allowedClients": [],
            "users": [],
        }
        api = Mock(side_effect=[
            {"id": "member", "isAdmin": False}, client,
            {"data": [admins, requesters]}, group, None, None,
            {**client, "allowedUserGroups": [admins, requesters]},
            {**group, "users": [{"id": "member"}]},
        ])
        clients["grant_shelfmark_requester"](api, "member")
        writes = [call.args for call in api.call_args_list if len(call.args) > 1]
        self.assertEqual(writes, [
            ("user-groups/requesters/users", "PUT", {"userIds": ["member"]}),
            ("clients/homelab-shelfmark/allowed-user-groups", "PUT",
             {"userGroupIds": ["admins", "requesters"]}),
        ])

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
                register(api, "owner")
        self.assertEqual([call.args for call in api.call_args_list], [
            ("user-groups?limit=100",), ("user-groups/g",),
        ])

    def test_media_registration_scope(self):
        self.assertEqual(set(clients["MEDIA"]), {"radarr", "sonarr", "prowlarr", "deluge"})
        for app in ("compass", "seerr", "grafana"):
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                clients["register"](self.fail, app, "owner", "unused", media=True)

        def api(path):
            if path == "user-groups?limit=100":
                return {"data": [{"name": "media-admins", "id": "g"}]}
            self.assertEqual(path, "user-groups/g")
            return {"name": "media-admins", "notes": clients["MARKER"],
                    "users": [{"id": "owner"}, {"id": "other"}]}

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](api, "deluge", "owner", "unused", media=True)

    def test_calibre_web_registers_only_the_media_admin_client(self):
        register = clients["register_calibre_web"]
        password = Mock(return_value="generated-placeholder")
        provision = Mock()
        with patch.dict(register.__globals__, {"password": password, "provision_client": provision}):
            register(self.fail, "owner")

        password.assert_called_once_with("media", "calibre-web.oidc", "client-secret")
        provision.assert_called_once_with(
            self.fail, "calibre-web", "generated-placeholder", "owner",
            ("media-admins",), ["https://calibre-web.stinkyboi.com/oauth2/callback"],
        )

    def test_maintainerr_registers_only_the_media_admin_client(self):
        register = clients["register_maintainerr"]
        password = Mock(return_value="generated-placeholder")
        provision = Mock()
        with patch.dict(register.__globals__, {"password": password, "provision_client": provision}):
            register(self.fail, "owner")

        password.assert_called_once_with("media", "maintainerr.oidc", "client-secret")
        provision.assert_called_once_with(
            self.fail, "maintainerr", "generated-placeholder", "owner",
            ("media-admins",), ["https://maintainerr.stinkyboi.com/oauth2/callback"],
        )

    def test_empty_group_is_rejected_without_assignment(self):
        reads = []

        def api(path):
            if path == "user-groups?limit=100":
                return {"data": [{"id": "g", "name": "photos-users"}]}
            self.assertEqual(path, "user-groups/g")
            reads.append(path)
            return {"notes": clients["MARKER"], "name": "photos-users", "users": []}

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](api, "immich", "owner", "unused")
        self.assertEqual(len(reads), 1)

    def test_unexpected_member(self):
        group = {
            "name": "monitoring-users", "id": "g", "notes": clients["MARKER"],
            "users": [{"id": "other"}],
        }

        def read_only(path):
            return {"user-groups?limit=100": {"data": [group]}, "user-groups/g": group}[path]

        with self.assertRaisesRegex(ValueError, "membership"):
            clients["register"](read_only, "grafana", "owner", "unused")


if __name__ == "__main__":
    unittest.main()
