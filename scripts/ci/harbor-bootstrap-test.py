#!/usr/bin/env python3
"""Exercise the Harbor bootstrap against a local HTTP API, without credentials."""

import base64
import contextlib
import copy
import importlib.util
import io
from itertools import combinations
import json
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("harbor_bootstrap", ROOT / "clusters/homelab/apps/harbor/bootstrap.py")
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)
ADMIN = "TestAdmin1-do-not-log"
PASSWORDS = {("homelab", "pull"): "TestPull1-do-not-log",
             ("homelab", "publisher"): "TestPush1-do-not-log",
             ("homelab", "scan"): "TestScan1-do-not-log",
             ("mirror", "pull"): "TestMirrorPull1-do-not-log",
             ("mirror", "publisher"): "TestMirrorPush1-do-not-log",
             ("agentbox", "pull"): "TestAgentBoxPull1-do-not-log",
             ("agentbox", "publisher"): "TestAgentBoxPush1-do-not-log",
             **{(project, "pull"): f"TestProxyPull1-{project}" for project in bootstrap.PROXY_CACHES}}


class HarborAPI:
    def __init__(self):
        self.config = {"self_registration": {"value": True},
                       "project_creation_restriction": {"value": "everyone"},
                       "robot_name_prefix": {"value": "robot$"}}
        self.projects = {}
        self.robots = {}
        self.passwords = {}
        self.repositories = []
        self.artifacts = {}
        self.immutable_rules = {}
        self.registries = {"cgr.dev": {"id": 42, "name": "cgr.dev", "url": "https://cgr.dev",
                                        "type": "docker-registry", "insecure": False}}
        self.replication_policies = {}
        self.scan_schedule = None
        self.requests = []
        self.override = None

    def respond(self, method, path, body):
        self.requests.append((method, path, copy.deepcopy(body)))
        if self.override:
            result = self.override(method, path, body)
            if result:
                return result
        if path == "/system/scanAll/schedule":
            if method == "PUT":
                self.scan_schedule = copy.deepcopy(body)
                return 200, b"", {}
            return 200, self.scan_schedule, {}
        if path == "/configurations":
            if method == "PUT":
                for key, value in body.items():
                    self.config[key]["value"] = value
                return 200, b"", {}
            return 200, self.config, {}
        if path.startswith("/registries?"):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
            registry = self.registries.get(query.get("name", [""])[0])
            return 200, ([registry] if registry else None), {"X-Total-Count": "1" if registry else "0"}
        if path.startswith("/registries/"):
            identifier = int(path.rsplit("/", 1)[1])
            registry = next((item for item in self.registries.values() if item["id"] == identifier), None)
            if registry is None:
                return 404, {}, {}
            if method == "PUT":
                registry.update({key: copy.deepcopy(value) for key, value in body.items() if key != "credential"})
                return 200, b"", {}
            return 200, registry, {}
        if path == "/registries" and method == "POST":
            identifier = max((item["id"] for item in self.registries.values()), default=0) + 1
            self.registries[body["name"]] = {**copy.deepcopy(body), "id": identifier}
            return 201, b"", {"Location": f"/api/v2.0/registries/{identifier}"}
        if path.startswith("/replication/policies?"):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
            policy = self.replication_policies.get(query.get("name", [""])[0])
            return 200, ([policy] if policy else []), {}
        if path == "/replication/policies" and method == "POST":
            if len(body["trigger"]["trigger_settings"]["cron"].split()) != 6:
                return 400, {"error": "invalid cron string"}, {}
            identifier = max(self.replication_policies.values(), key=lambda item: item["id"], default={"id": 0})["id"] + 1
            self.replication_policies[body["name"]] = {**copy.deepcopy(body), "id": identifier}
            return 201, b"", {"Location": f"/api/v2.0/replication/policies/{identifier}"}
        if path.startswith("/replication/policies/"):
            identifier = int(path.rsplit("/", 1)[1])
            policy = next((item for item in self.replication_policies.values() if item["id"] == identifier), None)
            if policy is None:
                return 404, {}, {}
            if method == "PUT":
                policy.clear()
                policy.update({**copy.deepcopy(body), "id": identifier})
                return 200, b"", {}
            return 200, policy, {}
        if path == "/projects" and method == "POST":
            name = body["project_name"]
            if name in self.projects:
                return 409, {"error": "already exists"}, {}
            self.projects[name] = {"name": name, "project_id": len(self.projects) + 7,
                                   "metadata": copy.deepcopy(body["metadata"]),
                                   "registry_id": body.get("registry_id")}
            return 201, b"", {}
        rules_path = "/projects/mirror/immutabletagrules"
        if path.startswith(rules_path + "?") and method == "GET":
            rules = [{key: value for key, value in rule.items()
                      if key != "project_id" and not (key in {"disabled", "priority"} and not value)}
                     for rule in self.immutable_rules.values()]
            return 200, rules, {"X-Total-Count": str(len(rules))}
        if path == rules_path and method == "POST":
            identifier = max(self.immutable_rules, default=0) + 1
            self.immutable_rules[identifier] = {**copy.deepcopy(body), "id": identifier}
            return 201, b"", {}
        if path.startswith(rules_path + "/") and method == "PUT":
            identifier = int(path.rsplit("/", 1)[1])
            self.immutable_rules[identifier] = copy.deepcopy(body)
            return 200, b"", {}
        if path.startswith("/projects/homelab/repositories"):
            parsed = urllib.parse.urlsplit(path)
            query = urllib.parse.parse_qs(parsed.query)
            parts = parsed.path.split("/")
            if len(parts) == 4:
                objects = self.repositories
            else:
                name = urllib.parse.unquote(urllib.parse.unquote(parts[4]))
                objects = self.artifacts.get(name, [])
                if len(parts) > 6:
                    artifact = next(item for item in objects if item["digest"] == parts[6])
                    if method == "POST" and parts[-1] == "scan":
                        if body["scan_type"] == "sbom":
                            artifact["sbom_overview"] = {"scan_status": "Pending"}
                        else:
                            artifact["scan_overview"] = {"vulnerability": {"scan_status": "Pending"}}
                        return 202, b"", {}
                    return 200, artifact, {}
            page = int(query.get("page", ["1"])[0])
            size = int(query.get("page_size", ["100"])[0])
            return 200, objects[(page - 1) * size:page * size], {"X-Total-Count": str(len(objects))}
        if path.startswith("/projects/"):
            project = self.projects.get(path.rsplit("/", 1)[1])
            if not project:
                return 404, {}, {}
            if method == "PUT":
                project["metadata"].update(body["metadata"])
                return 200, b"", {}
            return 200, project, {}
        if path.startswith("/robots?"):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
            project = next((project for project in self.projects.values() if query.get("q") ==
                            [f"Level=project,ProjectID={project['project_id']}"]), None)
            if project is None:
                return 400, {"error": "incorrect project robot query"}, {}
            # Scope fixture robots by name so malformed permissions remain visible
            # to the identity checks exercised below.
            robots = [robot for robot in self.robots.values()
                      if robot["name"].startswith(f"robot${project['name']}+")]
            return 200, robots or None, {"X-Total-Count": str(len(robots))}
        if path == "/robots" and method == "POST":
            identifier = max(self.robots, default=0) + 1
            name = bootstrap.robot_name(body["name"], body["permissions"][0]["namespace"])
            if any(robot["name"] == name for robot in self.robots.values()):
                return 409, {"error": "already exists"}, {}
            self.robots[identifier] = {**copy.deepcopy(body), "id": identifier, "name": name, "editable": True}
            # Harbor 2.15.2 ignores caller-supplied creation secrets.
            self.passwords[identifier] = "Generated-do-not-log1"
            return 201, {"id": identifier, "name": name, "secret": self.passwords[identifier]}, {}
        if path.startswith("/robots/"):
            identifier = int(path.rsplit("/", 1)[1])
            if identifier not in self.robots:
                return 404, {}, {}
            if method == "GET":
                return 200, self.robots[identifier], {}
            if method == "PUT":
                self.robots[identifier].update(copy.deepcopy(body))
                return 200, b"", {}
            if method == "PATCH":
                self.passwords[identifier] = body["secret"]
                return 200, {"secret": ""}, {}
        return 400, {"error": "unsupported operation"}, {}


class KubernetesTagClient:
    def __init__(self):
        self.digests = dict(bootstrap.KUBERNETES_TAG_DIGESTS)
        self.rules = []
        self.calls = []
        self.report_immutable = True

    def request(self, method, path, body=None, expected=(200,), json_response=True):
        self.calls.append((method, path, copy.deepcopy(body)))
        artifact_prefix = "/projects/mirror/repositories/"
        rules_path = "/projects/mirror/immutabletagrules"
        if method == "GET" and path.startswith(artifact_prefix):
            encoded = path[len(artifact_prefix):].split("/artifacts/", 1)[0]
            repository = urllib.parse.unquote(urllib.parse.unquote(encoded))
            desired = bootstrap.mirror_immutable_rule(repository, bootstrap.KUBERNETES_TAG, 7)
            locked = any(all(rule.get(key) == value for key, value in desired.items())
                         for rule in self.rules)
            return {"digest": self.digests[repository], "tags": [
                {"name": bootstrap.KUBERNETES_TAG,
                 "immutable": locked and self.report_immutable}]}, {}
        if method == "GET" and path.startswith(rules_path + "?"):
            return [{key: copy.deepcopy(value) for key, value in rule.items()
                     if key != "project_id"} for rule in self.rules], {
                         "X-Total-Count": str(len(self.rules))}
        if method == "POST" and path == rules_path:
            self.rules.append({**copy.deepcopy(body), "id": len(self.rules) + 1})
            return None, {}
        if method == "PUT" and path.startswith(rules_path + "/"):
            identifier = int(path.rsplit("/", 1)[1])
            self.rules[identifier - 1] = copy.deepcopy(body)
            return None, {}
        raise AssertionError("unexpected Harbor API request")


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        self.api = HarborAPI()
        api = self.api

        class Handler(BaseHTTPRequestHandler):
            def handle_api(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                body = json.loads(body) if body else None
                auth = base64.b64encode(f"admin:{ADMIN}".encode()).decode()
                if self.headers.get("Authorization") != f"Basic {auth}":
                    status, document, headers = 401, {"credential": ADMIN}, {}
                else:
                    path = self.path.removeprefix("/api/v2.0")
                    status, document, headers = api.respond(self.command, path, body)
                payload = document if isinstance(document, bytes) else json.dumps(document).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)

            do_GET = do_POST = do_PUT = do_PATCH = handle_api

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = f"http://127.0.0.1:{self.server.server_port}"
        self.client = bootstrap.Client(ADMIN, self.endpoint)

    def test_chainguard_policy_is_exact_hourly_and_non_destructive(self):
        self.assertTrue(bootstrap.validate_replication_policy())
        desired = bootstrap.desired_replication_policy(bootstrap.CHAINGUARD_REPLICATION["rules"][0], 42)
        self.assertEqual(desired["src_registry"], {"id": 42})
        self.assertEqual(desired["trigger"]["trigger_settings"], {"cron": "0 0 * * * *"})
        self.assertFalse(desired["replicate_deletion"])
        self.assertTrue(desired["override"])
        self.assertTrue(desired["enabled"])
        bad = copy.deepcopy(bootstrap.CHAINGUARD_REPLICATION)
        bad["rules"] = ({**bad["rules"][0], "delete": True},)
        with self.assertRaises(bootstrap.BootstrapError):
            bootstrap.validate_replication_policy(bad)

    def test_kubernetes_tag_lock_pins_match_platform_and_catalog(self):
        platform = json.loads((ROOT / "scripts/config/platform-maintenance.json").read_text())
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())
        pins = platform["kubernetesStage"]["images"].values()
        expected = {source.split(":v1.35.9@", 1)[0]: source.split("@", 1)[1]
                    for source in pins}
        self.assertEqual(bootstrap.KUBERNETES_TAG_DIGESTS, expected)
        self.assertTrue({entry["source"] for entry in catalog["images"]}.issuperset(pins))
        self.assertFalse(bootstrap.KUBERNETES_TAG_LOCK_ENABLED)

    def test_mirror_locks_chart_versions_without_locking_image_aliases(self):
        client = KubernetesTagClient()
        bootstrap.reconcile_mirror_tag_locks(client, 7)
        self.assertEqual(len(client.rules), 1)
        self.assertEqual([item["pattern"] for item in client.rules[0]["scope_selectors"]["repository"]], ["helm/**"])
        self.assertEqual([item["pattern"] for item in client.rules[0]["tag_selectors"]], ["**"])
        self.assertFalse(any("/artifacts/" in path for _, path, _ in client.calls))

    def test_mirror_tag_locks_reject_ambiguous_existing_rule(self):
        client = KubernetesTagClient()
        rule = bootstrap.mirror_immutable_rule("helm/**", "**", 7)
        client.rules = [{**rule, "id": identifier} for identifier in (1, 2)]
        with self.assertRaisesRegex(bootstrap.BootstrapError, "ambiguous"):
            bootstrap.reconcile_mirror_tag_locks(client, 7)
        self.assertTrue(all(method == "GET" for method, _, _ in client.calls))

    def test_kubernetes_tag_lock_prechecks_all_digests_before_writing(self):
        client = KubernetesTagClient()
        client.digests["ghcr.io/siderolabs/kubelet"] = "sha256:" + "0" * 64
        with patch.object(bootstrap, "KUBERNETES_TAG_LOCK_ENABLED", True), \
                self.assertRaises(bootstrap.BootstrapError):
            bootstrap.reconcile_mirror_tag_locks(client, 7)
        self.assertFalse([call for call in client.calls if call[0] != "GET"])

    def test_kubernetes_tag_lock_reads_back_and_repairs_exact_rules(self):
        client = KubernetesTagClient()
        with patch.object(bootstrap, "KUBERNETES_TAG_LOCK_ENABLED", True):
            bootstrap.reconcile_mirror_tag_locks(client, 7)
            self.assertEqual(len(client.rules), 6)
            self.assertEqual(len([call for call in client.calls if call[0] == "POST"]), 6)
            client.calls.clear()
            bootstrap.reconcile_mirror_tag_locks(client, 7)
            self.assertFalse([call for call in client.calls if call[0] != "GET"])
            client.rules[0]["disabled"] = True
            client.calls.clear()
            bootstrap.reconcile_mirror_tag_locks(client, 7)
            self.assertEqual(len([call for call in client.calls if call[0] == "PUT"]), 1)

    def test_kubernetes_tag_lock_rejects_missing_immutable_readback(self):
        client = KubernetesTagClient()
        client.report_immutable = False
        with patch.object(bootstrap, "KUBERNETES_TAG_LOCK_ENABLED", True), \
                self.assertRaisesRegex(bootstrap.BootstrapError, "digest or lock"):
            bootstrap.reconcile_mirror_tag_locks(client, 7)

    def test_paused_policy_disables_native_rules(self):
        rule = bootstrap.CHAINGUARD_REPLICATION["rules"][0]
        desired = bootstrap.desired_replication_policy(rule, 42, paused=True)
        self.assertFalse(desired["enabled"])

    def test_native_policy_omits_false_replication_flag(self):
        desired = bootstrap.desired_replication_policy(bootstrap.CHAINGUARD_REPLICATION["rules"][0], 42)
        actual = copy.deepcopy(desired)
        actual.pop("replicate_deletion")
        self.assertTrue(bootstrap.replication_matches(actual, desired))
        actual["replicate_deletion"] = None
        self.assertTrue(bootstrap.replication_matches(actual, desired))
        actual["replicate_deletion"] = True
        self.assertFalse(bootstrap.replication_matches(actual, desired))

    def test_creation_location_is_scoped_to_the_requested_endpoint(self):
        self.assertEqual(bootstrap.created_id({"Location": "/api/v2.0/registries/42"}, "/registries"), 42)
        for location in ("", "/api/v2.0/registries/0", "/api/v2.0/robots/42",
                         "https://example.invalid/api/v2.0/registries/42",
                         "/api/v2.0/registries/42?redirect=true"):
            with self.subTest(location=location), self.assertRaises(bootstrap.BootstrapError):
                bootstrap.created_id({"Location": location}, "/registries")

    def test_empty_or_duplicate_replication_rules_are_rejected(self):
        empty = copy.deepcopy(bootstrap.CHAINGUARD_REPLICATION)
        empty["rules"] = ()
        with self.assertRaises(bootstrap.BootstrapError):
            bootstrap.validate_replication_policy(empty)
        duplicate = copy.deepcopy(bootstrap.CHAINGUARD_REPLICATION)
        duplicate["rules"] = (duplicate["rules"][0], duplicate["rules"][0])
        with self.assertRaises(bootstrap.BootstrapError):
            bootstrap.validate_replication_policy(duplicate)

    def test_native_replication_reconciles_exact_rules_without_deletes(self):
        class Client:
            def __init__(self):
                self.calls = []
                self.policies = {}

            def request(self, method, path, body=None, expected=(200,), json_response=True):
                self.calls.append((method, path, body))
                if path == "/registries?name=cgr.dev":
                    return [{"id": 42, "name": "cgr.dev", "url": "https://cgr.dev",
                             "type": "docker-registry", "insecure": False}], {}
                if path == "/registries/42":
                    return {"id": 42, "name": "cgr.dev", "url": "https://cgr.dev",
                            "type": "docker-registry", "insecure": False}, {}
                if path.startswith("/replication/policies?name=chainguard-"):
                    name = path.split("=", 1)[1]
                    return ([self.policies[name]] if name in self.policies else []), {}
                if path == "/replication/policies" and method == "POST":
                    if len(body["trigger"]["trigger_settings"]["cron"].split()) != 6:
                        raise bootstrap.APIError(400)
                    assert json_response is False
                    policy = {**body, "id": 7 + len(self.policies)}
                    self.policies[body["name"]] = policy
                    return None, {"Location": f"/api/v2.0/replication/policies/{policy['id']}"}
                if path.startswith("/replication/policies/") and method == "PUT":
                    identifier = int(path.rsplit("/", 1)[1])
                    assert self.policies[body["name"]]["id"] == identifier
                    self.policies[body["name"]] = {**body, "id": identifier}
                    return None, {}
                if path.startswith("/replication/policies/") and method == "GET":
                    identifier = int(path.rsplit("/", 1)[1])
                    policy = next(policy for policy in self.policies.values() if policy["id"] == identifier)
                    response = {**policy, "src_registry": {**policy["src_registry"], "name": "cgr.dev"},
                                "dest_registry": None}
                    response.pop("replicate_deletion")
                    return response, {}
                raise AssertionError((method, path))

        client = Client()
        bootstrap.reconcile_replication(client, bootstrap.CHAINGUARD_REPLICATION)
        self.assertEqual([call[0:2] for call in client.calls], [
            ("GET", "/registries?name=cgr.dev"),
            ("GET", "/registries/42"),
            ("GET", "/replication/policies?name=chainguard-python"),
            ("POST", "/replication/policies"),
            ("GET", "/replication/policies/7"),
            ("GET", "/replication/policies?name=chainguard-curl"),
            ("POST", "/replication/policies"),
            ("GET", "/replication/policies/8"),
        ])
        policy = client.policies["chainguard-python"]
        self.assertEqual(policy["trigger"]["trigger_settings"], {"cron": "0 0 * * * *"})
        self.assertFalse(policy["replicate_deletion"])
        self.assertTrue(policy["override"])
        self.assertEqual(policy["dest_namespace"], "homelab")
        self.assertEqual(policy["dest_namespace_replace_count"], 0)
        policy["dest_namespace_replace_count"] = -1
        client.calls.clear()
        bootstrap.reconcile_replication(client, bootstrap.CHAINGUARD_REPLICATION)
        writes = [(method, path, body["dest_namespace_replace_count"])
                  for method, path, body in client.calls if method in {"POST", "PUT", "DELETE"}]
        self.assertEqual(writes, [("PUT", "/replication/policies/7", 0)])
        client.calls.clear()
        bootstrap.reconcile_replication(client, bootstrap.CHAINGUARD_REPLICATION)
        self.assertFalse(any(method in {"POST", "PUT", "DELETE"} for method, _, _ in client.calls))
        self.assertFalse(any(method == "DELETE" for method, _, _ in client.calls))

    def test_missing_chainguard_registry_is_created_before_policy_use(self):
        class Client:
            def __init__(self):
                self.calls = []
                self.registry = None

            def request(self, method, path, body=None, expected=(200,), json_response=True):
                self.calls.append((method, path))
                if path == "/registries?name=cgr.dev":
                    return ([] if self.registry is None else [self.registry]), {}
                if path == "/registries" and method == "POST":
                    assert json_response is False
                    self.registry = {**body, "id": 42}
                    return None, {"Location": "/api/v2.0/registries/42"}
                if path == "/registries/42":
                    return self.registry, {}
                raise AssertionError((method, path))

        client = Client()
        registry = bootstrap.reconcile_registry(client, "cgr.dev")
        self.assertEqual(registry["name"], "cgr.dev")
        self.assertEqual(client.calls, [
            ("GET", "/registries?name=cgr.dev"),
            ("POST", "/registries"),
            ("GET", "/registries/42"),
        ])

    def test_harbor_null_insecure_registry_field_matches_false(self):
        class Client:
            def request(self, method, path, body=None, expected=(200,), json_response=True):
                registry = {"id": 42, "name": "cgr.dev", "url": "https://cgr.dev",
                            "type": "docker-registry", "insecure": None,
                            "credential": None}
                if path == "/registries?name=cgr.dev" or path == "/registries/42":
                    return ([registry] if "?" in path else registry), {}
                raise AssertionError((method, path))

        registry = bootstrap.reconcile_registry(Client(), "cgr.dev")
        self.assertIsNone(registry["insecure"])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def reconcile(self):
        with contextlib.redirect_stdout(io.StringIO()):
            bootstrap.reconcile(self.client, PASSWORDS)

    def main(self, *args, omit_proxy=False):
        output = io.StringIO()
        client_class = bootstrap.Client
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            (directory / "admin-password").write_text(ADMIN)
            replication = directory / "chainguard-replication.json"
            if not args:
                for name, filename in bootstrap.SECRET_FILES.items():
                    if omit_proxy and name[0] in bootstrap.PROXY_CACHES:
                        continue
                    (directory / filename).write_text(PASSWORDS[name])

                replication.write_text(json.dumps(bootstrap.CHAINGUARD_REPLICATION))
            with patch.object(bootstrap, "SECRET_DIRECTORY", directory), \
                    patch.object(bootstrap, "REPLICATION_FILE", replication), \
                    patch.object(bootstrap, "Client", lambda password: client_class(password, self.endpoint)), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                result = bootstrap.main(args) if args else bootstrap.main()
        self.assert_no_credentials(output.getvalue())
        return result, output.getvalue()

    def assert_no_credentials(self, text):
        for secret in (ADMIN, *PASSWORDS.values(), "Generated-do-not-log1"):
            self.assertNotIn(secret, text)
            self.assertNotIn(base64.b64encode(f"admin:{secret}".encode()).decode(), text)

    def mutations(self):
        return [(method, path, body) for method, path, body in self.api.requests if method != "GET"]

    def test_initial_bootstrap_and_repeat_preserve_identities_and_least_privilege(self):
        self.assertEqual(self.main()[0], 0)
        self.assertEqual(len(self.api.immutable_rules), 1)
        self.assertEqual(self.api.projects["homelab"]["metadata"], {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true"})
        self.assertFalse(self.api.config["self_registration"]["value"])
        self.assertEqual(self.api.config["project_creation_restriction"]["value"], "adminonly")
        original = copy.deepcopy(self.api.robots)
        self.assertEqual(len(original), 10)
        self.assertEqual(self.api.projects["mirror"]["metadata"], {"public": "true", "auto_scan": "true", "auto_sbom_generation": "true"})
        self.assertEqual(bootstrap.PROXY_CACHES["proxy-quay"],
                         ("https://quay.io", "docker-registry"))
        for name, (url, provider) in bootstrap.PROXY_CACHES.items():
            registry = self.api.registries[name]
            self.assertEqual((registry["url"], registry["type"], registry["insecure"]), (url, provider, False))
            self.assertFalse(registry.get("credential"))
            self.assertEqual(self.api.projects[name]["registry_id"], registry["id"])
            self.assertEqual(self.api.projects[name]["metadata"], bootstrap.PROXY_METADATA)
            robot = next(item for item in original.values() if item["name"] == f"robot${name}+pull")
            self.assertEqual(robot["permissions"], [{"kind": "project", "namespace": name, "access": [
                {"resource": "repository", "action": "pull", "effect": "allow"}]}])
            self.assertEqual(self.api.passwords[robot["id"]], PASSWORDS[(name, "pull")])
        for project_name, settings in bootstrap.PROJECTS.items():
            for name in settings["robots"]:
                robot = next(robot for robot in original.values()
                             if robot["name"] == bootstrap.robot_name(name, project_name))
                self.assertEqual(robot["permissions"], bootstrap.permissions(name, project_name))
                self.assertEqual(self.api.passwords[robot["id"]], PASSWORDS[(project_name, name)])
        scan = next(robot for robot in original.values() if robot["name"] == "robot$homelab+scan")
        self.assertEqual(scan["permissions"], [{"kind": "project", "namespace": "homelab", "access": [
            {"resource": "artifact", "action": "read", "effect": "allow"}]}])
        self.assertEqual(len(set(self.api.passwords.values())), len(self.api.passwords))
        self.api.requests.clear()
        self.reconcile()
        self.assertEqual(self.api.robots, original)
        self.assertEqual([(method, path) for method, path, _ in self.mutations()],
                         [("PATCH", f"/robots/{identifier}") for identifier in range(1, 11)]
                         + [("PUT", "/system/scanAll/schedule")])

    def test_only_robot_refresh_patch_uses_thirty_second_transport_timeout(self):
        class Client:
            def __init__(self):
                self.calls = []

            def request(self, method, path, body=None, **kwargs):
                self.calls.append((method, path, copy.deepcopy(body), kwargs))
                return ({}, {}) if method == "GET" else (None, {})

        client = Client()
        desired = {"name": "robot$homelab+pull"}
        with patch.object(bootstrap, "desired_robot", return_value=desired), \
                patch.object(bootstrap, "validate_robot", return_value=42), \
                patch.object(bootstrap, "robot_matches", return_value=True):
            bootstrap.reconcile_robot(client, "homelab", "pull", {}, PASSWORDS[("homelab", "pull")])
        self.assertEqual(client.calls, [
            ("GET", "/robots/42", None, {}),
            ("PATCH", "/robots/42", {"secret": PASSWORDS[("homelab", "pull")]},
             {"transport_timeout": 30}),
            ("GET", "/robots/42", None, {}),
        ])

    def test_robot_refresh_timeout_is_single_attempt_and_redacts_transport_details(self):
        client = bootstrap.Client(ADMIN, "https://harbor.example")
        diagnostics = io.StringIO()
        with patch.object(client.opener, "open",
                          side_effect=bootstrap.urllib.error.URLError(ADMIN)) as opened, \
                patch.object(bootstrap.time, "monotonic_ns", side_effect=(10_000_000, 15_000_000)), \
                contextlib.redirect_stderr(diagnostics):
            with self.assertRaisesRegex(bootstrap.BootstrapError, "^Harbor API connection failed$"):
                client.request("PATCH", "/robots/42", {"secret": ADMIN}, transport_timeout=30)
        self.assertEqual(opened.call_count, 1)
        request = opened.call_args.args[0]
        self.assertEqual(request.method, "PATCH")
        self.assertEqual(request.full_url, "https://harbor.example/api/v2.0/robots/42")
        self.assertEqual(opened.call_args.kwargs, {"timeout": 30})
        self.assertEqual(diagnostics.getvalue(),
                         "Harbor API transport diagnostic: family=robots phase=open elapsed_ms=5\n")
        self.assert_no_credentials(diagnostics.getvalue())

    def test_agentbox_repairs_privacy_and_reader_permissions_without_changing_other_projects(self):
        self.reconcile()
        other_projects = {name: copy.deepcopy(project) for name, project in self.api.projects.items()
                          if name != "agentbox"}
        other_robots = {key: copy.deepcopy(robot) for key, robot in self.api.robots.items()
                        if not robot["name"].startswith("robot$agentbox+")}
        reader = next(robot for robot in self.api.robots.values() if robot["name"] == "robot$agentbox+pull")
        publisher = next(robot for robot in self.api.robots.values()
                         if robot["name"] == "robot$agentbox+publisher")
        self.api.projects["agentbox"]["metadata"]["public"] = "true"
        reader["disable"] = True
        reader["permissions"][0]["access"].append(
            {"resource": "repository", "action": "push", "effect": "allow"})
        self.reconcile()
        self.assertEqual(self.api.projects["agentbox"]["metadata"], {
            "public": "false", "auto_scan": "true", "auto_sbom_generation": "true"})
        self.assertEqual(reader["permissions"], [{"kind": "project", "namespace": "agentbox", "access": [
            {"resource": "repository", "action": "pull", "effect": "allow"}]}])
        self.assertEqual(publisher["permissions"], [{"kind": "project", "namespace": "agentbox", "access": [
            {"resource": "repository", "action": "pull", "effect": "allow"},
            {"resource": "repository", "action": "push", "effect": "allow"}]}])
        self.assertFalse(reader["disable"])
        self.assertEqual({name: project for name, project in self.api.projects.items()
                          if name != "agentbox"}, other_projects)
        self.assertEqual({key: robot for key, robot in self.api.robots.items()
                          if not robot["name"].startswith("robot$agentbox+")}, other_robots)

    def test_agentbox_cross_project_robot_identity_fails_before_any_mutation(self):
        self.reconcile()
        for role in ("pull", "publisher"):
            with self.subTest(role=role):
                robot = next(robot for robot in self.api.robots.values()
                             if robot["name"] == f"robot$agentbox+{role}")
                robot["permissions"][0]["namespace"] = "homelab"
                self.api.requests.clear()
                self.assertEqual(self.main()[0], 1)
                self.assertEqual(self.mutations(), [])
                robot["permissions"][0]["namespace"] = "agentbox"

    def test_daily_scan_schedule_repairs_drift_and_verifies_readback(self):
        self.assertEqual(self.main()[0], 0)
        desired = {"schedule": {"type": "Daily", "cron": "0 0 0 * * *"}}
        self.assertEqual(self.api.scan_schedule, desired)
        self.api.scan_schedule = {"schedule": {"type": "Weekly", "cron": "0 0 0 * * 6"}}
        self.assertEqual(self.main()[0], 0)
        self.assertEqual(self.api.scan_schedule, desired)
        self.api.override = lambda method, path, _: (
            (200, {"schedule": {"type": "Weekly"}}, {})
            if method == "GET" and path == "/system/scanAll/schedule" else None
        )
        self.assertEqual(self.main()[0], 1)

    def test_proxy_robot_permission_drift_is_repaired(self):
        self.reconcile()
        robot = next(item for item in self.api.robots.values() if item["name"] == "robot$proxy-ghcr+pull")
        robot["permissions"][0]["access"].append(
            {"resource": "repository", "action": "push", "effect": "allow"})
        self.reconcile()
        self.assertEqual(robot["permissions"], bootstrap.permissions("pull", "proxy-ghcr"))

    def test_reconciles_public_project_and_robot_drift_without_touching_other_robots(self):
        self.reconcile()
        self.api.projects["homelab"]["metadata"].update(public="true", auto_scan="true")
        self.api.robots[1]["disable"] = True
        self.api.robots[1]["permissions"][0]["access"].append(
            {"resource": "repository", "action": "delete", "effect": "allow"})
        other = copy.deepcopy(self.api.robots[2])
        other.update(id=30, name="robot$homelab+other")
        self.api.robots[30] = other
        self.api.requests.clear()
        self.reconcile()
        self.assertEqual(self.api.robots[30], other)
        self.assertEqual(self.api.projects["homelab"]["metadata"], {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true"})
        self.assertEqual(self.api.robots[1]["permissions"], bootstrap.permissions("pull", "homelab"))
        self.assertFalse(self.api.robots[1]["disable"])
        self.assertFalse(any(method == "DELETE" for method, _, _ in self.mutations()))

    def test_mirror_repair_preserves_private_project_and_rejects_cross_project_scope(self):
        self.reconcile()
        self.api.projects["mirror"]["metadata"].update(public="false", auto_scan="false")
        homelab = copy.deepcopy(self.api.projects["homelab"])
        private_robots = copy.deepcopy({key: self.api.robots[key] for key in (1, 2, 3)})
        self.reconcile()
        self.assertEqual(self.api.projects["mirror"]["metadata"], {"public": "true", "auto_scan": "true", "auto_sbom_generation": "true"})
        self.assertEqual(self.api.projects["homelab"], homelab)
        self.assertEqual({key: self.api.robots[key] for key in (1, 2, 3)}, private_robots)
        mirror_pull = self.api.robots[4]
        self.assertEqual(mirror_pull["name"], "robot$mirror+pull")
        self.assertEqual(mirror_pull["permissions"], [{"kind": "project", "namespace": "mirror", "access": [
            {"resource": "repository", "action": "pull", "effect": "allow"}]}])
        mirror_publisher = self.api.robots[5]
        self.assertEqual(mirror_publisher["name"], "robot$mirror+publisher")
        self.assertEqual(mirror_publisher["permissions"], [{"kind": "project", "namespace": "mirror", "access": [
            {"resource": "repository", "action": "pull", "effect": "allow"},
            {"resource": "repository", "action": "push", "effect": "allow"}]}])
        mirror_publisher["permissions"][0]["namespace"] = "homelab"
        self.api.requests.clear()
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.mutations(), [])

    def test_existing_proxy_cache_project_fails_before_mutation(self):
        self.reconcile()
        self.api.projects["mirror"]["registry_id"] = 12
        self.api.requests.clear()
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.mutations(), [])

    def test_proxy_reconciliation_rejects_conflicting_registry_or_project(self):
        bootstrap.reconcile_proxy_caches(self.client)
        for target, field, value in (
            (self.api.registries["proxy-dockerhub"], "insecure", True),
            (self.api.registries["proxy-dockerhub"], "credential", {"access_key": "unexpected"}),
            (self.api.projects["proxy-ghcr"], "registry_id", self.api.registries["proxy-quay"]["id"]),
            (self.api.projects["proxy-ghcr"], "registry_id", 0),
        ):
            with self.subTest(field=field, value=value), patch.dict(target, {field: value}):
                self.api.requests.clear()
                with self.assertRaises(bootstrap.BootstrapError):
                    bootstrap.reconcile_proxy_caches(self.client)
                self.assertEqual(self.mutations(), [])

    def test_proxy_reconciliation_handles_partial_create_and_repairs_privacy(self):
        bootstrap.reconcile_proxy_caches(self.client)
        del self.api.projects["proxy-dockerhub"]
        self.api.projects["proxy-quay"]["metadata"]["public"] = "true"
        self.api.requests.clear()
        bootstrap.reconcile_proxy_caches(self.client)
        self.assertEqual([(method, path) for method, path, _ in self.mutations()],
                         [("POST", "/projects"), ("PUT", "/projects/proxy-quay")])
        self.assertEqual(self.api.projects["proxy-quay"]["metadata"]["public"], "false")

    def test_enables_missing_or_disabled_scanning_and_preserves_other_metadata(self):
        for metadata in ({"public": "false"}, {"public": "false", "auto_scan": "false"}):
            with self.subTest(metadata=metadata):
                self.api.projects["homelab"] = {"project_id": 7, "name": "homelab",
                                                 "metadata": {**metadata, "severity": "high"}}
                self.reconcile()
                self.assertEqual(self.api.projects["homelab"]["metadata"],
                                 {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true", "severity": "high"})

    def test_ignored_scanning_update_fails_verification(self):
        self.api.projects["homelab"] = {"project_id": 7, "name": "homelab",
                                         "metadata": {"public": "false", "auto_scan": "false"}}
        self.api.override = lambda method, path, body: (
            (200, b"", {}) if method == "PUT" and path == "/projects/homelab" else None)
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.api.robots, {})

    def image(self, identifier, **changes):
        return {"id": identifier, "type": "IMAGE", "digest": f"sha256:{identifier:064x}",
                "media_type": "application/vnd.oci.image.config.v1+json",
                "extra_attrs": {"os": "linux", "architecture": "amd64"},
                "sbom_overview": {"scan_status": "Success"}, **changes}

    def test_backfill_only_missing_private_image_scans_and_repeat_skips_pending(self):
        self.reconcile()
        self.api.requests.clear()
        self.api.repositories = [{"id": 1, "name": "homelab/nested/app"}]
        artifacts = [self.image(1), self.image(2, scan_overview={}),
                     self.image(3, scan_overview=None, media_type="application/vnd.docker.container.image.v1+json")]
        artifacts += [self.image(index, scan_overview={"vulnerability": {"scan_status": status}})
                      for index, status in enumerate(("Success", "Running", "Pending", "Error"), 4)]
        artifacts += [self.image(8, type="CHART"),
                      self.image(9, media_type="application/vnd.oci.image.index.v1+json"),
                      self.image(10, media_type="application/vnd.in-toto+json"),
                      self.image(11, extra_attrs={"os": "unknown", "architecture": "unknown"}),
                      self.image(12, extra_attrs={}), self.image(13),
                      self.image(14, accessories=[{"artifact_id": 13}],
                                 scan_overview={"vulnerability": {"scan_status": "Success"}})]
        self.api.artifacts["nested/app"] = artifacts
        self.assertEqual(self.main("--backfill-scans")[0], 0)
        scans = [(path, body) for method, path, body in self.api.requests if path.endswith("/scan")]
        self.assertEqual(scans, [(f"/projects/homelab/repositories/nested%252Fapp/artifacts/sha256:{i:064x}/scan",
                                 {"scan_type": "vulnerability"}) for i in (1, 2, 3)])
        self.assertEqual(self.mutations(), [("POST", path, body) for path, body in scans])
        self.assertFalse(any(path.startswith("/projects/mirror/repositories") for _, path, _ in self.api.requests))
        self.api.requests.clear()
        self.assertEqual(self.main("--backfill-scans")[0], 0)
        self.assertFalse(any(path.endswith("/scan") for _, path, _ in self.api.requests))

    def test_list_transport_recovery_repeats_only_interrupted_page(self):
        client = Mock()
        headers = {"X-Total-Count": "2"}
        client.request.side_effect = [
            ([{"id": 1}], headers),
            bootstrap.TransportError("Harbor API connection failed"),
            bootstrap.APIError(502),
            ([{"id": 2}], headers),
        ]
        with patch.object(bootstrap.time, "sleep") as wait:
            items = bootstrap.read_pages(client, "/repositories", {}, page_size=1)
        self.assertEqual(items, [{"id": 1}, {"id": 2}])
        self.assertEqual(client.request.call_args_list, [
            call("GET", "/repositories?page=1&page_size=1"),
            *[call("GET", "/repositories?page=2&page_size=1")] * 3,
        ])
        self.assertEqual(wait.call_args_list, [call(1), call(2)])

    def test_page_retries_fail_closed_on_drift_and_nontransient_errors(self):
        for error in [bootstrap.APIError(code) for code in (401, 403, 404, 500)] + [
                bootstrap.BootstrapError("Harbor API returned malformed JSON")]:
            client = Mock()
            client.request.side_effect = error
            with self.assertRaises(bootstrap.BootstrapError):
                bootstrap.read_pages(client, "/repositories", {})
            client.request.assert_called_once()
        client = Mock()
        client.request.side_effect = [
            ([{"id": 1}], {"X-Total-Count": "2"}),
            bootstrap.APIError(504),
            ([{"id": 2}], {"X-Total-Count": "3"}),
        ]
        with patch.object(bootstrap.time, "sleep"), self.assertRaisesRegex(bootstrap.BootstrapError, "listing changed"):
            bootstrap.read_pages(client, "/repositories", {}, page_size=1)

    def test_backfill_inventory_failure_does_not_block_policy_bootstrap(self):
        inventory = "/projects/homelab/repositories"
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        self.api.override = lambda method, path, body: (
            (503, None, {}) if path.startswith(inventory) and "/artifacts?" in path else None)
        result, output = self.main()
        self.assertEqual(result, 0, output)
        self.assertFalse(any(path.startswith(inventory) for _, path, _ in self.api.requests))
        self.api.requests.clear()
        with patch.object(bootstrap.time, "sleep") as wait:
            result, output = self.main("--backfill-scans")
        self.assertEqual(result, 1)
        self.assertIn("Harbor scan backfill failed", output)
        self.assertEqual(sum("/artifacts?" in path for _, path, _ in self.api.requests), 3)
        self.assertEqual(wait.call_args_list, [call(1), call(2)])
        self.assertEqual(self.mutations(), [])

    def test_backfill_rejects_unverified_private_project_policy(self):
        self.reconcile()
        for key in ("public", "auto_scan", "auto_sbom_generation"):
            with self.subTest(key=key):
                self.api.requests.clear()
                metadata = self.api.projects["homelab"]["metadata"]
                original = metadata[key]
                metadata[key] = "false" if original == "true" else "true"
                result, output = self.main("--backfill-scans")
                self.assertEqual(result, 1)
                self.assertIn("Harbor private project scan policy is not ready", output)
                self.assertFalse(any("/repositories" in path for _, path, _ in self.api.requests))
                self.assertEqual(self.mutations(), [])
                metadata[key] = original

    def test_backfill_paginates_repositories_and_artifacts(self):
        self.api.repositories = [{"id": i, "name": f"homelab/app{i}"} for i in range(1, 102)]
        self.api.artifacts["app101"] = [self.image(i, scan_overview={"vulnerability": {"scan_status": "Success"}})
                                        for i in range(1, 101)] + [self.image(101)]
        bootstrap.backfill_scans(self.client)
        scans = [path for _, path, _ in self.api.requests if path.endswith("/scan")]
        self.assertEqual(scans, [f"/projects/homelab/repositories/app101/artifacts/sha256:{101:064x}/scan"])
        self.assertTrue(any(path.startswith("/projects/homelab/repositories?") and "page=2" in path
                            for _, path, _ in self.api.requests))
        self.assertTrue(any("/app101/artifacts?" in path and "page=2" in path
                            for _, path, _ in self.api.requests))
        self.assertTrue(all("page_size=10" in path for _, path, _ in self.api.requests
                            if "/artifacts?" in path))

    def test_backfill_scans_missing_image_after_one_thousand_artifacts(self):
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        self.api.artifacts["app"] = [self.image(i, scan_overview={"vulnerability": {"scan_status": "Success"}})
                                     for i in range(1, 1001)] + [self.image(1001)]
        bootstrap.backfill_scans(self.client)
        scans = [path for _, path, _ in self.api.requests if path.endswith("/scan")]
        self.assertEqual(scans, [f"/projects/homelab/repositories/app/artifacts/sha256:{1001:064x}/scan"])
        self.assertTrue(any("/app/artifacts?" in path and "page=101" in path
                            for _, path, _ in self.api.requests))

    def test_backfill_rechecks_reports_before_requesting_scan(self):
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        self.api.artifacts["app"] = [self.image(1)]
        self.api.override = lambda method, path, body: (
            (200, self.image(1, scan_overview={"vulnerability": {"scan_status": "Running"}}), {})
            if "?with_scan_overview=true" in path else None)
        bootstrap.backfill_scans(self.client)
        self.assertEqual(self.mutations(), [])

    def test_backfill_rejects_incomplete_inventory_before_scanning(self):
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        for document, count in (([self.image(1)], "2"), ([self.image(1), self.image(1)], "2"),
                                ([], "invalid"), ([], "1001")):
            with self.subTest(count=count):
                self.api.requests.clear()
                self.api.override = lambda method, path, body: (
                    (200, document, {"X-Total-Count": count}) if "/artifacts?" in path else None)
                with self.assertRaises(bootstrap.BootstrapError):
                    bootstrap.backfill_scans(self.client)
                self.assertEqual(self.mutations(), [])

    def test_sbom_backfill_is_independent_and_idempotent(self):
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        self.api.artifacts["app"] = [self.image(1, scan_overview={"complete": {}}, sbom_overview=None)] + [
            self.image(i, scan_overview={"complete": {}}, sbom_overview={"scan_status": status})
            for i, status in enumerate(("Success", "Running", "Pending", "Error"), 2)]
        bootstrap.backfill_scans(self.client)
        self.assertEqual([(path, body) for _, path, body in self.mutations()], [
            ("/projects/homelab/repositories/app/artifacts/sha256:" + f"{1:064x}" + "/scan", {"scan_type": "sbom"})])
        self.api.requests.clear()
        bootstrap.backfill_scans(self.client)
        self.assertEqual(self.mutations(), [])

    def test_backfill_limit_is_checked_before_scan_submission(self):
        self.api.repositories = [{"id": 1, "name": "homelab/app"}]
        self.api.override = lambda method, path, body: (
            (200, [self.image(1)], {"X-Total-Count": str(bootstrap.MAX_SCAN_ARTIFACTS + 1)})
            if "/artifacts?" in path else None)
        with self.assertRaises(bootstrap.BootstrapError):
            bootstrap.backfill_scans(self.client)
        self.assertEqual(self.mutations(), [])

    def test_readiness_transport_error_preserves_retry_budget_and_redacts_details(self):
        with patch.object(bootstrap.urllib.request.OpenerDirector, "open",
                          side_effect=bootstrap.urllib.error.URLError(ADMIN)) as opened, \
                patch.object(bootstrap, "time") as clock:
            clock.monotonic_ns.return_value = 0
            result, output = self.main()
        self.assertEqual(result, 1)
        self.assertEqual(opened.call_count, 12)
        self.assertTrue(all(request.kwargs == {"timeout": 10} for request in opened.call_args_list))
        self.assertEqual(clock.sleep.call_args_list, [call(5)] * 11)
        self.assertEqual(output.splitlines(), [
            "Harbor API transport diagnostic: family=readiness phase=open elapsed_ms=0",
        ] * 12 + ["Harbor bootstrap failed: Harbor API connection failed"])

    def test_transport_body_read_only_reports_allowlisted_family_and_elapsed_time(self):
        private_value = "synthetic-private-response"
        body_value = "synthetic-private-request-body"
        artifact_path = f"/projects/homelab/repositories/{private_value}/artifacts"
        cases = (
            ("GET", f"{artifact_path}?token={ADMIN}", None, "artifact-list"),
            ("POST", f"{artifact_path}/sha256:{'a' * 64}/scan?token={ADMIN}",
             {"private": body_value}, "artifact-action"),
            ("GET", f"/{private_value}?token={ADMIN}", None, "other"),
            ("GET", "/configurations", None, "configuration"),
        )
        for method, request_path, body, family in cases:
            with self.subTest(family=family):
                response = Mock(status=200, headers={"X-Private": private_value})
                response.read.side_effect = TimeoutError(f"{private_value}: {ADMIN}")
                output = io.StringIO()
                diagnostics = io.StringIO()
                with patch.object(self.client.opener, "open", return_value=contextlib.nullcontext(response)), \
                        patch.object(bootstrap.time, "monotonic_ns", side_effect=(10_000_000, 17_000_000)), \
                        contextlib.redirect_stdout(output), contextlib.redirect_stderr(diagnostics):
                    with self.assertRaisesRegex(bootstrap.BootstrapError, "^Harbor API connection failed$"):
                        self.client.request(method, request_path, body)
                self.assertEqual(output.getvalue(), "")
                self.assert_no_credentials(diagnostics.getvalue())
                self.assertNotIn(private_value, diagnostics.getvalue())
                self.assertNotIn(body_value, diagnostics.getvalue())
                self.assertEqual(diagnostics.getvalue(),
                                 f"Harbor API transport diagnostic: family={family} phase=body-read elapsed_ms=7\n")

    def test_denied_admin_and_unexpected_response_never_log_credentials(self):
        for status in (401, 403, 500):
            with self.subTest(status=status):
                self.api.requests.clear()
                self.api.override = lambda *_args: (status, {"secret": ADMIN}, {})
                result, output = self.main()
                self.assertEqual(result, 1)
                self.assertEqual(output, f"Harbor bootstrap failed: Harbor API returned HTTP {status}\n")
                self.assertEqual(self.mutations(), [])

    def test_malformed_configuration_and_wrong_prefix_fail_before_mutation(self):
        for document in ([], {}, {**self.api.config, "self_registration": {"value": "false"}},
                         {**self.api.config, "robot_name_prefix": {"value": "unexpected$"}},
                         b"malformed " + ADMIN.encode()):
            with self.subTest(document_type=type(document).__name__):
                self.api.requests.clear()
                self.api.override = lambda *_args: (200, document, {})
                self.assertEqual(self.main()[0], 1)
                self.assertEqual(self.mutations(), [])

    def test_redirect_is_rejected_without_forwarding_credentials(self):
        self.api.override = lambda *_args: (302, {}, {"Location": self.endpoint + "/sink"})
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(len(self.api.requests), 1)

    def test_null_registry_listing_requires_explicit_zero_count(self):
        for headers in ({}, {"X-Total-Count": "1"}):
            with self.subTest(headers=headers):
                self.api.override = lambda method, path, body: (
                    (200, None, headers) if path == "/registries?name=proxy-quay" else None)
                with self.assertRaises(bootstrap.BootstrapError):
                    bootstrap.find_registry(self.client, "proxy-quay")
                self.assertEqual(self.mutations(), [])

    def test_ambiguous_robot_listing_fails_before_mutation(self):
        self.reconcile()
        robot = self.api.robots[1]
        self.api.requests.clear()
        self.api.override = lambda method, path, body: (
            (200, [robot, {**robot, "id": 99}], {"X-Total-Count": "2"}) if path.startswith("/robots?") else None)
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.mutations(), [])

    def test_malformed_or_truncated_robot_listing_fails_before_mutation(self):
        self.reconcile()
        for document, count in (({}, "1"), (None, "1"), ([], "1"), ([], "invalid"), ([], "1001")):
            with self.subTest(count=count):
                self.api.requests.clear()
                self.api.override = lambda method, path, body: (
                    (200, document, {"X-Total-Count": count}) if path.startswith("/robots?") else None)
                self.assertEqual(self.main()[0], 1)
                self.assertEqual(self.mutations(), [])

    def test_wrong_project_or_robot_scope_fails_before_mutation(self):
        self.reconcile()
        self.api.requests.clear()
        self.api.projects["homelab"]["name"] = "another-project"
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.mutations(), [])
        self.api.projects["homelab"]["name"] = "homelab"
        self.api.robots[1]["permissions"][0]["namespace"] = "another-project"
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.mutations(), [])

    def test_robot_id_read_must_match_expected_name_and_id(self):
        self.reconcile()
        for replacement in ({"name": "robot$homelab+other"}, {"id": 99}):
            with self.subTest(replacement=replacement):
                self.api.requests.clear()
                self.api.override = lambda method, path, body: (
                    (200, {**self.api.robots[1], **replacement}, {}) if path == "/robots/1" else None)
                self.assertEqual(self.main()[0], 1)
                self.assertEqual(self.mutations(), [])

    def test_project_privacy_is_verified_before_robot_creation(self):
        self.api.projects["homelab"] = {"project_id": 7, "name": "homelab", "metadata": {"public": "true"}}
        self.api.override = lambda method, path, body: (
            (200, b"", {}) if method == "PUT" and path == "/projects/homelab" else None)
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.api.robots, {})

    def test_missing_proxy_parameters_fail_before_network(self):
        result, output = self.main(omit_proxy=True)
        self.assertEqual(result, 1)
        self.assertIn("credential file is unavailable", output)
        self.assertEqual(self.api.requests, [])

    def test_shared_robot_secret_fails_before_network(self):
        for first, second in combinations(PASSWORDS, 2):
            with self.subTest(first=first, second=second), patch.dict(PASSWORDS, {second: PASSWORDS[first]}):
                self.assertEqual(self.main()[0], 1)
        self.assertEqual(self.api.requests, [])

    def test_invalid_secret_fails_without_network_or_leak(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            for value in ("short", "lowercaseonly", "WITH-NO-lower-1\n", "a" * 129):
                (directory / "robot-pull-password").write_text(value)
                with patch.object(bootstrap, "SECRET_DIRECTORY", directory):
                    with self.assertRaises(bootstrap.BootstrapError) as caught:
                        bootstrap.read_secret("robot-pull-password")
                    self.assertNotIn(value, str(caught.exception))
        self.assertEqual(self.api.requests, [])


if __name__ == "__main__":
    unittest.main()
