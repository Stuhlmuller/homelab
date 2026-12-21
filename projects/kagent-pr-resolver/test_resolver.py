"""Exercise Git's real conflict engine and the publisher's trust boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publisher
from merge import resolve_tree, Unresolved


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError("unexpected network request")))

    def make_repo(self, ours, theirs, ancestor="start\nend\n", name="list.txt"):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def git(*args):
            return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
                                            "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                                            *args], cwd=root, stderr=subprocess.PIPE, text=True).strip()

        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        git("init", "-q", "-b", "topic")
        path.write_text(ancestor)
        git("add", "--", name)
        git("commit", "-qm", "test: fork")

        def commit(contents):
            path.write_text(contents)
            git("commit", "-qam", "test: fixture")

        commit(ours)
        git("checkout", "-q", "-b", "target", "HEAD^")
        commit(theirs)
        head, base = git("rev-parse", "topic", "HEAD").splitlines()
        return root, head, base, git

    def test_concurrent_insertions_preserve_both_and_unconflicted_text(self):
        root, head, base, git = self.make_repo("start\nours\nend\n", "start\ntheirs\nend\n")
        choose = Mock(return_value=["H1", "B1"])
        tree = resolve_tree(root, head, base, choose)
        self.assertEqual(git("show", tree + ":list.txt"), "start\nours\ntheirs\nend")
        self.assertEqual(choose.call_args.args[0]["ancestor"], "")
        for invalid in (None, [], ["H1"], ["B1", "H2"], ["H1", "H1", "B1"], ["new line"]):
            with self.subTest(invalid=invalid), self.assertRaises(Unresolved):
                resolve_tree(root, head, base, lambda _: invalid)

    def test_parallel_blocks_keep_both_closing_delimiters(self):
        root, head, base, git = self.make_repo("start\na {\n}\nend\n", "start\nb {\n}\nend\n")
        tree = resolve_tree(root, head, base, lambda _: ["H1", "H2", "B1", "B2"])
        self.assertEqual(git("show", tree + ":list.txt"), "start\na {\n}\nb {\n}\nend")
        with self.assertRaises(Unresolved):
            resolve_tree(root, head, base, lambda _: ["H1", "B1", "H2"])

    def test_workflow_and_structural_conflicts_are_deferred(self):
        root, head, base, _ = self.make_repo("ours\n", "theirs\n", name=".github/workflows/example.yml")
        with self.assertRaises(Unresolved):
            resolve_tree(root, head, base, self.fail)

    def test_same_repo_lease_snapshot_preserves_stack_base(self):
        repo = {"id": publisher.REPO_ID, "default_branch": "main"}
        pr = {"state": "open", "mergeable": False, "labels": [],
              "head": {"ref": "topic", "sha": "a" * 40, "repo": repo},
              "base": {"ref": "parent", "sha": "b" * 40, "repo": repo}}
        tips = {"topic": {"commit": {"sha": "a" * 40}, "protected": False},
                "parent": {"commit": {"sha": "d" * 40}, "protected": False}}
        self.enterContext(patch.object(
            publisher, "github", side_effect=lambda method, path, token: tips[path.rsplit("/", 1)[-1]]
        ))
        initial = publisher.snapshot(pr, "fixture")
        self.assertEqual(initial, ("topic", "a" * 40, "parent", "d" * 40))
        tips["parent"]["commit"]["sha"] = "c" * 40
        self.assertNotEqual(publisher.snapshot(pr, "fixture"), initial)
        for head_ref in ("main", "parent"):
            pr["head"]["ref"] = head_ref
            self.assertIsNone(publisher.snapshot(pr, "fixture"))
        pr["head"]["ref"] = "topic"
        pr["labels"] = [{"name": "delivery/hold"}]
        self.assertIsNone(publisher.snapshot(pr, "fixture"))
        pr["labels"] = []
        pr["head"]["repo"] = {"id": 123, "default_branch": "main"}
        self.assertIsNone(publisher.snapshot(pr, "fixture"))

    def test_tree_entries_reuse_remote_blobs_and_upload_local_resolution(self):
        root, head, base, git = self.make_repo("head\n", "base\n", ancestor="ancestor\n")
        tree = resolve_tree(root, head, base, lambda _: ["H1", "B1"])
        with patch.object(publisher, "github", return_value={"sha": git("rev-parse", tree + ":list.txt")}) as api:
            entries = publisher.tree_entries(root, head, base, tree, "fixture")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["path"], "list.txt")
        self.assertEqual(api.call_count, 1)
        self.assertEqual(entries[0]["sha"], git("rev-parse", tree + ":list.txt"))

    def test_verified_fast_forward_or_no_publication(self):
        head, base, tree, oid = [digit * 40 for digit in "abcd"]
        snapshot = ("topic", head, "parent", base)
        for scenario in ("success", "unsigned", "wrong-parent", "moved"):
            with self.subTest(scenario=scenario):
                commit = {"sha": oid, "tree": {"sha": tree},
                          "parents": [{"sha": head}, {"sha": base}],
                          "verification": {"verified": scenario != "unsigned"}}
                if scenario == "wrong-parent":
                    commit["parents"].reverse()
                pre_push = None if scenario == "moved" else snapshot
                with patch.object(publisher, "git", return_value=tree.encode()) as git_call, \
                        patch.object(publisher, "resolve_tree", return_value=tree), \
                        patch.object(publisher, "tree_entries", return_value=[]), \
                        patch.object(publisher, "snapshot", side_effect=[snapshot, pre_push]), \
                        patch.object(publisher, "github", side_effect=[{}, commit, {}]):
                    if scenario == "success":
                        publisher.repair(42, snapshot, "fixture", "fixture")
                    else:
                        with self.assertRaises((RuntimeError, Unresolved)):
                            publisher.repair(42, snapshot, "fixture", "fixture")
                pushes = [call for call in git_call.call_args_list if call.args[1] == "push"]
                if scenario == "success":
                    self.assertEqual(len(pushes), 1)
                    self.assertIn("--force-with-lease=refs/heads/topic:" + head, pushes[0].args)
                    self.assertIn(oid + ":refs/heads/topic", pushes[0].args)
                else:
                    self.assertEqual(pushes, [])

    def test_readiness_after_authenticated_poll_before_individual_repairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp, "ready")
            def endpoint(_method, path, _token):
                if path.endswith("page=1"):
                    self.assertFalse(ready.exists())
                    return [{"number": 42, "head": {"repo": {"id": publisher.REPO_ID}}}]
                self.assertTrue(ready.is_file())
                return {}
            with patch.object(publisher, "installation_token", return_value="fixture"), \
                    patch.object(publisher, "github", side_effect=endpoint), \
                    patch.object(publisher, "snapshot", return_value=None), \
                    patch.object(publisher, "LIVE", Path(tmp, "live")), patch.object(publisher, "READY", ready):
                publisher.scan({})
                self.assertTrue(ready.is_file())

    def test_a2a_completed_artifact_and_request_id(self):
        req_id = "resolver-fixture"
        reply = {"id": req_id, "result": {"kind": "task", "status": {"state": "completed"},
                 "artifacts": [{"parts": [{"kind": "text", "text": '["H1","B1"]'}]}]}}
        response = Mock(status=200)
        conn = Mock()
        conn.getresponse.return_value = response
        with patch.object(publisher.http.client, "HTTPConnection", return_value=conn), \
                patch.object(publisher.uuid, "uuid4", return_value=req_id):
            response.read.return_value = json.dumps(reply).encode()
            self.assertEqual(publisher.ask_agent({"file": "fixture"}), ["H1", "B1"])
            message = json.loads(conn.request.call_args.args[2])["params"]["message"]["parts"][0]["text"]
            instruction, payload = message.split("\n", 1)
            self.assertIn("unattended", instruction)
            self.assertEqual(json.loads(payload), {"file": "fixture"})
            reply["result"]["status"]["state"] = "input-required"
            response.read.return_value = json.dumps(reply).encode()
            with self.assertRaisesRegex(Unresolved, "agent requested human input"):
                publisher.ask_agent({"file": "fixture"})
            reply["result"]["status"]["state"] = "completed"
            reply["id"] = "other"
            response.read.return_value = json.dumps(reply).encode()
            with self.assertRaises(Unresolved):
                publisher.ask_agent({"file": "fixture"})


if __name__ == "__main__":
    unittest.main()
