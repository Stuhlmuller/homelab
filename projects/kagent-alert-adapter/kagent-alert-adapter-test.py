"""Test the Alertmanager HTTP endpoint and its legacy Kagent gateway client."""

from concurrent.futures import ThreadPoolExecutor
import contextlib
import http.client
import json
import runpy
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ADAPTER = runpy.run_path(str(Path(__file__).with_name("alert-adapter.py")))


@contextlib.contextmanager
def serve(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, alert):
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as connection:
        connection.request("POST", "/alerts", json.dumps(alert),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        response.read()
        return response.status


def alert(state="firing", name="private-app"):
    return {"alerts": [{
        "labels": {"alertname": "ArgoCDApplicationUnhealthy", "health_status": "Degraded",
                   "name": name, "cluster": "private-cluster", "project": "private-project"},
        "annotations": {"description": "private secret or log"},
        "status": state, "startsAt": "2026-12-02T01:02:03Z",
        "generatorURL": "https://private-host.example",
    }]}


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        received = json.loads(body)
        self.server.calls.append((self.path, self.headers["X-User-Id"], received))
        output = json.dumps({"jsonrpc": "2.0", "id": received["id"],
                             "result": {"kind": "task", "status": {"state": self.server.state}}})
        self.send_response(200)
        self.end_headers()
        self.wfile.write(output.encode())


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.gateway = HTTPServer(("127.0.0.1", 0), Gateway)
        self.gateway.calls = []
        self.gateway.state = "completed"
        self.gateway_port = self.enterContext(serve(self.gateway))
        self.adapter = ADAPTER["Adapter"](("127.0.0.1", 0), self.send)
        self.port = self.enterContext(serve(self.adapter))

    def send(self, pending):
        ADAPTER["send_a2a"](pending, host="127.0.0.1", port=self.gateway_port)

    def test_batch_redaction_dedup_and_resolution(self):
        payload = alert()
        payload["alerts"] += alert(name="second-private-app")["alerts"]
        self.assertEqual(request(self.port, payload), 204)
        self.assertEqual(request(self.port, payload), 204)
        self.assertEqual(request(self.port, alert("resolved")), 204)
        self.assertEqual(len(self.gateway.calls), 2)
        for state, (path, user_id, event) in zip(("firing", "resolved"), self.gateway.calls):
            self.assertEqual(path, "/api/a2a/kagent/homelab-assistant")
            self.assertEqual(user_id, "argocd-health-triage")
            self.assertEqual(event["method"], "message/send")
            self.assertTrue(event["params"]["configuration"]["blocking"])
            self.assertIn(f"alert {state}", event["params"]["message"]["parts"][0]["text"])
            self.assertNotIn("private", json.dumps(event))
            self.assertNotIn("2026-12-02", json.dumps(event))

    def test_busy_adapter_stays_healthy_and_deduplicates_retry(self):
        started = threading.Event()
        release = threading.Event()

        def slow_delivery(pending):
            started.set()
            if not release.wait(timeout=10):
                raise TimeoutError("delivery was never released")
            self.send(pending)

        self.adapter.deliver = slow_delivery
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(request, self.port, alert())
            try:
                self.assertTrue(started.wait(timeout=5))
                with contextlib.closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)) as health:
                    health.request("GET", "/healthz")
                    with health.getresponse() as response:
                        self.assertEqual(response.status, 200)
                self.assertEqual(request(self.port, alert()), 503)
            finally:
                release.set()
            self.assertEqual(first.result(), 204)
        self.assertEqual(request(self.port, alert()), 204)
        self.assertEqual(len(self.gateway.calls), 1)

    def test_downstream_failed_task_is_retryable(self):
        self.gateway.state = "failed"
        self.assertEqual(request(self.port, alert()), 503)
        self.gateway.state = "completed"
        self.assertEqual(request(self.port, alert()), 204)
        self.assertEqual(len(self.gateway.calls), 2)

    def test_refuses_unrelated_or_injected_health(self):
        payload = alert()
        payload["alerts"][0]["labels"]["alertname"] = "ArgoCDApplicationOutOfSync"
        self.assertEqual(request(self.port, payload), 400)
        payload = alert()
        payload["alerts"][0]["labels"]["health_status"] = "Degraded; raw payload"
        self.assertEqual(request(self.port, payload), 400)
        self.assertEqual(request(self.port, {"alerts": [], "truncatedAlerts": 1}), 400)
        self.assertEqual(self.gateway.calls, [])

    def test_synthetic_firing_and_resolved(self):
        for state in ("firing", "resolved"):
            payload = alert(state, name="synthetic-app")
            payload["alerts"][0]["labels"]["alertname"] = "KagentArgoCDHealthSynthetic"
            self.assertEqual(request(self.port, payload), 204)
        self.assertEqual(len(self.gateway.calls), 2)
        for _, _, event in self.gateway.calls:
            self.assertIn("synthetic: yes", event["params"]["message"]["parts"][0]["text"])


if __name__ == "__main__":
    unittest.main()
