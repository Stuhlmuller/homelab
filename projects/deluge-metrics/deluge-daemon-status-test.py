"""Exercise the direct RPC coroutine without Deluge or Twisted installed."""

import contextlib
import importlib.util
import io
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, mock_open, patch

SCRIPT = Path(__file__).with_name("daemon-status.py")
PRIVATE = "PRIVATE_DETAIL_DO_NOT_PRINT"


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.connect.return_value = "connecting"
        self.client.core.get_torrents_status.return_value = "querying"
        self.client.disconnect.return_value = "disconnecting"
        modules = {
            "deluge": SimpleNamespace(),
            "deluge.ui": SimpleNamespace(),
            "deluge.ui.client": SimpleNamespace(client=self.client),
            "twisted": SimpleNamespace(),
            "twisted.internet": SimpleNamespace(
                defer=SimpleNamespace(inlineCallbacks=lambda function: function),
                task=SimpleNamespace(react=Mock()),
            ),
        }
        spec = importlib.util.spec_from_file_location("daemon_status", SCRIPT)
        self.helper = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules), patch("logging.disable"):
            spec.loader.exec_module(self.helper)
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.stdout))
        self.enterContext(contextlib.redirect_stderr(self.stderr))
        self.auth = self.enterContext(patch("builtins.open", mock_open(
            read_data=f"# comment\nother:ignored:5\nlocalclient:{PRIVATE}:10\n")))

    def assert_failed(self, generator):
        with self.assertRaises(SystemExit) as raised:
            generator.send(None)
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(self.stderr.getvalue(), "Deluge daemon RPC health check failed\n")
        self.assertNotIn(PRIVATE, self.stdout.getvalue() + self.stderr.getvalue())
        self.client.disconnect.assert_called_once_with()

    def connected(self):
        generator = self.helper.status(None)
        self.assertEqual(next(generator), "connecting")
        self.client.connect.assert_called_once_with("127.0.0.1", 58846, "localclient", PRIVATE)
        self.auth.assert_called_once_with("/config/auth", encoding="utf-8")
        self.assertEqual(generator.send(10), "querying")
        self.client.core.get_torrents_status.assert_called_once_with({}, ["state"])
        return generator

    def test_success_counts_only_after_disconnect(self):
        generator = self.connected()
        self.assertEqual(generator.send({
            PRIVATE: {"state": "Error"}, "other": {"state": "Seeding"},
        }), "disconnecting")
        self.assertEqual(self.stdout.getvalue(), "")
        with self.assertRaises(StopIteration):
            generator.send(None)
        self.assertEqual(self.stdout.getvalue(), "Total torrents: 2\nError: 1\n")
        self.assertEqual(self.stderr.getvalue(), "")
        self.client.disconnect.assert_called_once_with()

    def test_empty_catalog_is_healthy(self):
        generator = self.connected()
        self.assertEqual(generator.send({}), "disconnecting")
        with self.assertRaises(StopIteration):
            generator.send(None)
        self.assertEqual(self.stdout.getvalue(), "Total torrents: 0\nError: 0\n")

    def test_auth_failures_disconnect_without_connecting(self):
        for data in ("other:ignored:5\n", "localclient:broken\n", "localclient::10\n"):
            with self.subTest(data=data), patch("builtins.open", mock_open(read_data=data)):
                self.client.reset_mock()
                self.stderr.truncate(0)
                self.stderr.seek(0)
                generator = self.helper.status(None)
                self.assertEqual(next(generator), "disconnecting")
                self.assert_failed(generator)
                self.client.connect.assert_not_called()

    def test_missing_auth_file_fails(self):
        with patch("builtins.open", side_effect=FileNotFoundError(PRIVATE)):
            generator = self.helper.status(None)
            self.assertEqual(next(generator), "disconnecting")
            self.assert_failed(generator)
            self.client.connect.assert_not_called()

    def test_connection_failure_is_redacted_and_disconnects(self):
        generator = self.helper.status(None)
        self.assertEqual(next(generator), "connecting")
        self.assertEqual(generator.throw(ConnectionError(PRIVATE)), "disconnecting")
        self.assert_failed(generator)
        self.client.core.get_torrents_status.assert_not_called()

    def test_query_failure_or_timeout_is_redacted_and_disconnects(self):
        for error in (RuntimeError(PRIVATE), TimeoutError(PRIVATE)):
            with self.subTest(error=type(error).__name__):
                self.client.reset_mock()
                self.auth.reset_mock()
                self.stderr.truncate(0)
                self.stderr.seek(0)
                generator = self.connected()
                self.assertEqual(generator.throw(error), "disconnecting")
                self.assert_failed(generator)

    def test_malformed_status_does_not_report_health(self):
        generator = self.connected()
        self.assertEqual(generator.send({PRIVATE: {}}), "disconnecting")
        self.assert_failed(generator)

    def test_disconnect_failure_does_not_report_health(self):
        generator = self.connected()
        self.assertEqual(generator.send({}), "disconnecting")
        with self.assertRaises(SystemExit) as raised:
            generator.throw(ConnectionError(PRIVATE))
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(self.stderr.getvalue(), "Deluge daemon RPC health check failed\n")


class SidecarSignalTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.project = SCRIPT.parent
        self.app = self.project.parents[1] / "clusters/homelab/apps/deluge"
        self.marker = self.root / "configured"
        self.child = self.root / "child"
        self.child_stopped = self.root / "child-stopped"
        self.env = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(self.project),
            "DELUGE_INCOMING_PORT": "5983",
            "CHILD_STARTED": str(self.child),
            "CHILD_STOPPED": str(self.child_stopped),
            "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
        }

    def stage_script(self, path):
        (self.root / path.name).write_bytes(path.read_bytes())

    def start(self, snippet):
        # Exercise the API surface of the Deluge image even on a newer CI Python.
        snippet = """
import http.server
from pathlib import Path
import subprocess

if hasattr(http.server, "ThreadingHTTPServer"):
    del http.server.ThreadingHTTPServer
original_unlink = Path.unlink
Path.unlink = lambda self: original_unlink(self)
original_popen = subprocess.Popen
def compatible_popen(*args, **kwargs):
    if "text" in kwargs:
        raise TypeError("Python 3.6 needs universal_newlines")
    return original_popen(*args, **kwargs)
subprocess.Popen = compatible_popen
""" + snippet
        process = subprocess.Popen([sys.executable, "-c", snippet], cwd=self.root, env=self.env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.cleanup_process, process)
        return process

    def cleanup_process(self, process):
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if self.child.exists() and not self.child_stopped.exists():
            with contextlib.suppress(ProcessLookupError):
                os.killpg(int(self.child.read_text()), signal.SIGKILL)

    def wait_for(self, marker, process):
        deadline = time.monotonic() + 5
        while not marker.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists(), f"{marker.name} readiness missing, process status {process.poll()}")

    def stop(self, process):
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=4), 0)

    def install_waiting_child(self, filename):
        path = self.root / filename
        path.write_text(f"#!{sys.executable}\n" + """
import os
from pathlib import Path
import signal

def stop(*args):
    Path(os.environ["CHILD_STOPPED"]).touch()
    raise SystemExit(0)

signal.signal(signal.SIGTERM, stop)
Path(os.environ["CHILD_STARTED"]).write_text(str(os.getpid()))
while True:
    signal.pause()
""", encoding="utf-8")
        path.chmod(0o700)

    def install_config(self, ready):
        package = self.root / "deluge"
        package.mkdir()
        (package / "__init__.py").touch()
        (package / "config.py").write_text(
            "class Config:\n"
            "    def __init__(self, *args, **kwargs): pass\n"
            "    def get(self, key, default=None):\n"
            f"        return {{'listen_ports': [5983, 5983], 'random_port': False, "
            f"'random_outgoing_ports': {ready!r}}}.get(key, default)\n",
            encoding="utf-8",
        )

    def start_port_config(self):
        self.stage_script(self.app / "port-config.py")
        return self.start("""
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("port_config", "port-config.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.MARKER = Path("configured")
raise SystemExit(module.main())
""")

    def test_port_sidecar_exits_from_reconciliation_wait_and_clears_marker(self):
        self.install_config(ready=True)
        process = self.start_port_config()
        self.wait_for(self.marker, process)
        self.stop(process)
        self.assertFalse(self.marker.exists())

    def test_port_sidecar_terminates_active_console(self):
        self.install_config(ready=False)
        self.install_waiting_child("deluge-console")
        process = self.start_port_config()
        self.wait_for(self.child, process)
        self.stop(process)
        self.assertTrue(self.child_stopped.exists())
        self.assertFalse(self.marker.exists())

    def test_captured_rpc_output_is_decoded(self):
        process = self.start("""
import sys
from sidecar import run_child
result = run_child([sys.executable, "-c", "print('Total torrents: 7')"], timeout=3, capture=True)
assert result.returncode == 0 and result.stdout.strip() == "Total torrents: 7"
""")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_metrics_serve_initial_and_refreshed_bodies(self):
        self.stage_script(self.project / "daemon-metrics.py")
        process = self.start(r"""
import importlib.util
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location("daemon_metrics", "daemon-metrics.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
handler = Mock(path="/metrics")
module.MetricsHandler.do_GET(handler)
handler.send_response.assert_called_once_with(200)
initial = handler.wfile.write.call_args[0][0]
assert b"deluge_torrents_total 0\n" in initial

module.deluge_status = lambda: (1, 48, 3)
module.vpn_healthy = lambda: 1
module.STOP.wait = lambda _seconds: module.STOP.set()
module.refresh_metrics()
module.MetricsHandler.do_GET(handler)
body = handler.wfile.write.call_args[0][0]
assert b"deluge_daemon_rpc_healthy 1\n" in body
assert b"deluge_vpn_healthy 1\n" in body
assert b"deluge_torrents_total 48\n" in body
assert b"deluge_torrents_error 3\n" in body
handler.send_header.assert_any_call("Content-Length", str(len(body)))
""")
        self.assertEqual(process.wait(timeout=5), 0)

    def test_metrics_sidecar_terminates_active_rpc_probe(self):
        self.stage_script(self.project / "daemon-metrics.py")
        self.install_waiting_child("daemon-status.py")
        process = self.start("""
import http.server
import runpy
import time
class FixtureServer:
    def __init__(self, *args):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def handle_request(self):
        time.sleep(0.02)
http.server.HTTPServer = FixtureServer
runpy.run_path("daemon-metrics.py", run_name="__main__")
""")
        self.wait_for(self.child, process)
        self.stop(process)
        self.assertTrue(self.child_stopped.exists())


if __name__ == "__main__":
    unittest.main()
