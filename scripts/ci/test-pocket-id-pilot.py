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
