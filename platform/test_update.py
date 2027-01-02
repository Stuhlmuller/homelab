import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import update as u


class Tests(unittest.TestCase):
    def setUp(self):
        self.current = {"talos": "v1.11.3", "kubernetes": "v1.34.11"}
        self.api = self.current["kubernetes"]
        self.nodes = {name: ("v1.11.3", name) for name in u.NODES}

    def test_guard(self):
        with patch.object(u, "datetime") as clock, patch.object(u, "run", return_value="main refs/heads/main"):
            now = clock.now.return_value
            now.weekday.return_value = 2
            now.hour = 7
            u.guard("main")
            now.hour = 8
            u.guard("main")
            with self.assertRaisesRegex(ValueError, "main advanced"):
                u.guard("stale")
            now.hour = 9
            with self.assertRaisesRegex(ValueError, "outside"):
                u.guard("main")

    def test_critical_alert(self):
        alerts = {"status": "success", "data": {"alerts": [
            {"state": "firing", "labels": {"severity": "critical"}}]}}
        with patch.object(u, "talos"), patch.object(u, "run", side_effect=["ok", u.json.dumps(alerts)]):
            with self.assertRaisesRegex(ValueError, "critical alert"):
                u.healthy()

    def test_harbor_remediation(self):
        labels = {"alertname": "HarborRunningImageCriticalFindings", "severity": "critical", "app": "harbor"}
        alerts = {"status": "success", "data": {"alerts": [{"state": "firing", "labels": labels}]}}
        scans = {"status": "success", "data": {"result": [
            {"metric": {"digest": "one", "namespace": "media"}}]}}
        with patch.object(u, "run", side_effect=[u.json.dumps(r) for r in (alerts, scans, alerts, scans)]):
            self.assertEqual(u.check_alerts(None), {("media", "one")})
            with self.assertRaisesRegex(ValueError, "new critical"):
                u.check_alerts(set())

    def test_health_check_never_applies(self):
        with patch.object(u.sys, "argv", ["update.py", "--check"]), patch.object(
                u, "observe", return_value=(self.nodes, self.api)), patch.object(
                u, "healthy") as health, patch.object(u, "execute") as execute:
            u.main()
            health.assert_called_once_with()
            execute.assert_not_called()

    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(u, "installer", return_value="verified"):
            out = Path(tmp) / "patches"
            u.render(self.current, out)
            self.assertEqual(len(list(out.iterdir())), 3)
            worker = (out / "worker-kubernetes-1.34.11.yaml").read_text()
            control = (out / "kubernetes-1.34.11.yaml").read_text()
            self.assertTrue(control.startswith(worker))
            self.assertEqual(control.count(self.api), 4)
            self.assertNotIn("proxy", control)
            with self.assertRaises(FileExistsError):
                u.render(self.current, out)

    def test_installer_mirror(self):
        digest = "sha256:f4f6b6f6e515c9fbbd68e0effc78e549827a5d316df8a3476206c44f009ae4a5"
        source = u.INSTALLER + "@" + digest
        with patch.object(u, "run", return_value=digest) as run:
            self.assertEqual(u.installer("v1.11.6"), "harbor.stinkyboi.com/mirror/" + source)
            self.assertEqual(run.call_args.args[-1], source)
            self.assertEqual(u.installer("v1.11.6", offline=True), source)

    def test_pin_mismatch(self):
        with patch.object(u, "run", return_value="sha256:" + "0" * 64):
            with self.assertRaisesRegex(ValueError, "offline pin"):
                u.installer("v1.11.6")

    def test_missing_pin_blocks_apply(self):
        with patch.object(u, "run", return_value="sha256:" + "0" * 64):
            with self.assertRaisesRegex(ValueError, "offline pin"):
                u.installer("v1.11.999")

    def test_unknown_node(self):
        node = {"metadata": {"name": "other", "labels": {}}, "status": {"addresses": []}}
        with self.assertRaisesRegex(ValueError, "unexpected node identity"):
            u.inventory([node] * len(u.NODES), self.api)

    def test_plan(self):
        self.assertIsNone(u.choose(self.current, self.current))
        both = {"talos": "v1.11.6", "kubernetes": "v1.34.12"}
        self.assertEqual(u.choose(self.current, both), "talos")
        self.assertEqual(u.choose(dict(self.current, talos=both["talos"]), both), "kubernetes")

    def test_unsafe_targets(self):
        for version in ("v1.11.2", "v1.12.0", "v2.0.0"):
            with self.assertRaises(ValueError):
                u.choose(self.current, dict(self.current, talos=version))
        for text in ("", "talos: v1.11.3\nkubernetes: v1.34.013",
                     "talos: v1.11.3\ntalos: v1.11.4", "talos: v1.11.4-rc.1", "other: v1.2.3"):
            with self.assertRaises(ValueError):
                u.versions(text)

    def simulate(self, key="talos", fail=""):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        actions = []
        digest = "sha256:" + "a" * 64
        ref = u.INSTALLER + "@" + digest

        def run(*args, **kwargs):
            if args[1] == "version":
                return "Client:\nTalos v1.11.3"
            if "backup" in args:
                actions.append("backup")
                if fail == "backup":
                    raise subprocess.CalledProcessError(1, "backup")
            if "drain" in args and fail == "drain":
                raise subprocess.CalledProcessError(1, "drain")
            return ""

        def talos(node, action, *args, **kwargs):
            if action == "image":
                return f"{ref} {digest}"
            if action == "upgrade-k8s":
                self.assertEqual(args[:4], ("--from", "1.34.11", "--to", "1.34.12"))
            actions.append((node, action, "--dry-run" in args))
            if fail == "preview" and "--dry-run" in args:
                raise subprocess.CalledProcessError(1, "upgrade-k8s")
            return ""

        def wait(expected, api, baseline, reboot=None):
            if fail == "recovery":
                raise TimeoutError()
            self.nodes.update({n: (v, n) for n, v in expected.items()})

        with patch.multiple(u, guard=lambda _: None, healthy=lambda baseline=None: set(),
                            observe=lambda: (self.nodes, self.api), installer=lambda _: ref,
                            run=run, talos=talos, wait_ready=wait), patch.dict(
                                u.os.environ, TALOSCONFIG="/private"):
            target = "v1.11.6" if key == "talos" else "v1.34.12"
            try:
                u.execute(key, target, self.nodes, self.api, "abc", state)
            except (subprocess.CalledProcessError, TimeoutError):
                if not fail:
                    raise
            self.assertEqual((state / "platform-update.pending").exists(),
                             fail in ("recovery", "drain", "preview"))
            self.assertEqual(bool(list(state.glob("*.verified"))), not fail)
            return actions

    def test_worker_order(self):
        self.assertEqual(self.simulate(), ["backup"] + [
            (n, "upgrade", False) for n in ("zimaboard-0", "zimaboard-1", "zimaboard-2", "acer")])

    def test_kubernetes(self):
        self.assertEqual(self.simulate("kubernetes"), [
            "backup", ("acer", "upgrade-k8s", True), ("acer", "upgrade-k8s", False)])

    def test_failed_preview_blocks_another_attempt(self):
        self.assertEqual(self.simulate("kubernetes", fail="preview"),
                         ["backup", ("acer", "upgrade-k8s", True)])

    def test_backup_and_drain(self):
        self.assertEqual(self.simulate("kubernetes", fail="backup"), ["backup"])
        for failure in ("backup", "drain"):
            self.assertEqual(self.simulate(fail=failure), ["backup"])

    def test_stop_after_failed_canary(self):
        self.assertEqual(self.simulate(fail="recovery"), ["backup", ("zimaboard-0", "upgrade", False)])


if __name__ == "__main__":
    unittest.main()
