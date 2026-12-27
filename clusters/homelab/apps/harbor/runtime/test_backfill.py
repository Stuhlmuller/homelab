"""Harbor scan inventory request boundaries."""
import unittest
from unittest.mock import MagicMock, Mock

from reconcile_registry import BootstrapError, Client, backfill_scans


class BackfillTest(unittest.TestCase):
    def test_only_inventory_reads_get_the_longer_timeout(self):
        client = Client("unused")
        client.opener = MagicMock()
        response = client.opener.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b"[]"
        path = "/projects/homelab/repositories/nested%252Fimage/artifacts"
        for method, url, seconds in (
            ("GET", path + "?page=1", 30),
            ("GET", path + "/example", 10),
            ("POST", path + "/example/scan", 10),
            ("GET", path.replace("homelab", "other"), 10),
        ):
            with self.subTest(method=method, url=url):
                client.request(method, url)
                self.assertEqual(client.opener.open.call_args.kwargs["timeout"], seconds)

    def test_invalid_repositories_stop_before_artifact_lookup(self):
        for name in (None, "other/example", "homelab/"):
            with self.subTest(name=name):
                client = Mock()
                client.request.return_value = ([{"id": 1, "name": name}], {"X-Total-Count": "1"})
                with self.assertRaisesRegex(BootstrapError, "wrong image repository"):
                    backfill_scans(client)
                self.assertEqual(client.request.call_count, 1)
