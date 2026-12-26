"""Registration must reject unexpected principals before granting access."""

import runpy
import unittest
from pathlib import Path

pilot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pocket-id-pilot.py"))


class PilotTest(unittest.TestCase):
    def test_compass_rejects_different_callback(self):
        def read_only(path):
            return {"notes": pilot["MARKER"], "callbackURLs": ["https://other.invalid"]}

        with self.assertRaisesRegex(ValueError, "registration"):
            pilot["retire_compass"](read_only)

    def test_unsupported_clients_never_touch_the_api(self):
        for app in ("compass", "radarr", "sonarr", "prowlarr", "deluge", "seerr"):
            with self.subTest(app=app), self.assertRaisesRegex(ValueError, "Unsupported"):
                pilot["register"](self.fail, app, "owner", "unused")

    def test_media_registration_scope(self):
        self.assertEqual(set(pilot["MEDIA"]), {"radarr", "sonarr", "prowlarr", "deluge"})
        for app in ("compass", "seerr", "grafana"):
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                pilot["register"](self.fail, app, "owner", "unused", media=True)

        def api(path):
            if path == "user-groups":
                return {"data": [{"name": "media-admins", "id": "g"}]}
            self.assertEqual(path, "user-groups/g")
            return {"name": "media-admins", "notes": pilot["MARKER"],
                    "users": [{"id": "owner"}, {"id": "other"}]}

        with self.assertRaisesRegex(ValueError, "membership"):
            pilot["register"](api, "deluge", "owner", "unused", media=True)

    def test_empty_group_is_read_back_before_registration(self):
        reads = []

        def api(path, method="GET", payload=None):
            if path == "user-groups":
                return {"data": [{"id": "g", "name": "immich-pilot"}]}
            self.assertEqual(path, "user-groups/g/users" if method == "PUT" else "user-groups/g")
            if method == "PUT":
                self.assertEqual(payload, {"userIds": ["owner"]})
                return None
            reads.append(path)
            return {"notes": pilot["MARKER"], "name": "immich-pilot", "users": []}

        with self.assertRaisesRegex(ValueError, "membership"):
            pilot["register"](api, "immich", "owner", "unused")
        self.assertEqual(len(reads), 2)

    def test_unexpected_member(self):
        group = {
            "name": "grafana-pilot", "id": "g", "notes": pilot["MARKER"],
            "users": [{"id": "other"}],
        }

        def read_only(path):
            return {"user-groups": {"data": [group]}, "user-groups/g": group}[path]

        with self.assertRaisesRegex(ValueError, "membership"):
            pilot["register"](read_only, "grafana", "owner", "unused")


if __name__ == "__main__":
    unittest.main()
