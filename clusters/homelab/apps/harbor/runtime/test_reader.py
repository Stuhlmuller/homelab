"""Harbor Pocket ID role reconciliation."""
import unittest
from unittest.mock import Mock, call

from reconcile_registry import BootstrapError, reconcile_reader


class ReaderTest(unittest.TestCase):
    def test_rejects_reused_identity(self):
        client = Mock()
        client.request.return_value = ({"username": "themanofrod"}, {})
        with self.assertRaises(BootstrapError):
            reconcile_reader(client)
        client.request.assert_called_once_with("GET", "/users/4", expected=(200, 404))

    def test_demotes_and_grants_only_guest(self):
        client = Mock()
        reader = {"username": "themanofrod", "oidc_user_meta": {"user_id": 4}, "sysadmin_flag": False}
        projects = ([{"project_id": 2}], {"X-Total-Count": "1"})
        guest = ([{"entity_type": "u", "entity_id": 4, "role_id": 3, "id": 42}], {"X-Total-Count": "1"})
        client.request.side_effect = [
            (dict(reader, sysadmin_flag=True), {}), None, (reader, {}), projects,
            ([], {"X-Total-Count": "0"}), None, guest,
            (reader, {}), projects, guest,
        ]
        reconcile_reader(client)
        reconcile_reader(client)
        self.assertEqual([c for c in client.request.call_args_list if c.args[0] != "GET"], [
            call("PUT", "/users/4/sysadmin", {"sysadmin_flag": False}, json_response=False),
            call("POST", "/projects/2/members", {"role_id": 3, "member_user": {"user_id": 4}},
                 expected=(201,), json_response=False),
        ])
