"""Receive Argo CD health notifications and send only fixed facts to Kagent."""

import hashlib
import http.client
import json
import re
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

A2A_HOST = "kagent-controller.kagent.svc.cluster.local"
A2A_PATH = "/api/a2a/kagent/homelab-assistant"
MAX_BODY = 256 * 1024
MAX_RETAINED = 8192
RETENTION = 24 * 60 * 60
RULES = {
    "ArgoCDApplicationUnhealthy": {"Degraded", "Missing", "Unknown"},
    "ArgoCDApplicationProgressingStuck": {"Progressing"},
    "KagentArgoCDHealthSynthetic": {"Degraded"},
}
IDENTITY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,252}")


def events(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("alerts"), list):
        raise ValueError("invalid webhook")
    observations = set()
    for alert in payload["alerts"]:
        if not isinstance(alert, dict) or not isinstance(alert.get("labels"), dict):
            raise ValueError("invalid alert")
        labels = alert["labels"]
        rule = labels.get("alertname")
        health = labels.get("health_status")
        state = alert.get("status")
        app = labels.get("name")
        if not all(isinstance(value, str) for value in (rule, health, state, app)):
            raise ValueError("missing health alert fields")
        if (health not in RULES.get(rule, ()) or state not in ("firing", "resolved")
                or not IDENTITY.fullmatch(app)):
            raise ValueError("unexpected health alert")
        synthetic = rule == "KagentArgoCDHealthSynthetic"
        if synthetic and app != "synthetic-app":
            raise ValueError("unexpected synthetic alert")
        started = alert.get("startsAt")
        if not isinstance(started, str) or not 20 <= len(started) <= 40:
            raise ValueError("invalid alert start")
        # Keep correlation local. Neither labels nor their hashes reach the model.
        incident = hashlib.sha256(json.dumps((rule, app, health, started)).encode()).digest()
        observations.add((incident, health, state, synthetic))
    if not observations or payload.get("truncatedAlerts", 0) != 0:
        raise ValueError("empty or truncated webhook")
    return observations


def send_a2a(observations, host=A2A_HOST, port=8083):
    # The only model-visible fields are fixed enums and a synthetic marker.
    facts = sorted({(health, state, synthetic) for _, health, state, synthetic in observations})
    summary = "\n".join(
        f"Argo CD application health: {health}; alert {state}; synthetic: {'yes' if synthetic else 'no'}."
        for health, state, synthetic in facts
    )
    identifier = str(uuid.uuid4())
    request = {
        "jsonrpc": "2.0",
        "id": identifier,
        "method": "message/send",
        "params": {
            "message": {
                "kind": "message",
                "role": "user",
                "messageId": identifier,
                "parts": [{"kind": "text", "text": (
                    "Use only these sanitized observations. Briefly suggest read-only triage "
                    "and distinguish firing from resolved. Do not request logs, names, or secrets.\n"
                    + summary
                )}],
            },
            "configuration": {"blocking": True},
        },
    }
    connection = http.client.HTTPConnection(host, port, timeout=45)
    try:
        connection.request("POST", A2A_PATH, json.dumps(request), {
            "Content-Type": "application/json",
            "X-User-Id": "argocd-health-triage",
        })
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("gateway HTTP status")
        body = response.read(MAX_BODY + 1)
    finally:
        connection.close()
    if len(body) > MAX_BODY:
        raise ValueError("oversized gateway response")
    reply = json.loads(body)
    if (not isinstance(reply, dict) or reply.get("id") != identifier
            or reply.get("jsonrpc") != "2.0" or "error" in reply):
        raise ValueError("gateway JSON-RPC response")
    result = reply.get("result")
    if not isinstance(result, dict):
        raise ValueError("missing agent result")
    if result.get("kind") == "message" and result.get("role") == "agent" and result.get("parts"):
        return
    task_status = result.get("status")
    if (result.get("kind") == "task" and isinstance(task_status, dict)
            and task_status.get("state") == "completed"):
        return
    raise ValueError("agent did not complete")


class Adapter(ThreadingHTTPServer):
    def __init__(self, address, deliver=send_a2a):
        super().__init__(address, Handler)
        self.deliver = deliver
        self.delivered = {}
        self.delivery_lock = threading.Lock()

    def handle_error(self, request, client_address):
        print("triage request interrupted", file=sys.stderr, flush=True)

    def process(self, observed):
        # Keep HTTP health checks responsive while one batch waits for Kagent.
        # Alertmanager can retry busy requests without parallel duplicate calls.
        if not self.delivery_lock.acquire(blocking=False):
            raise RuntimeError("another batch is being delivered")
        try:
            now = time.monotonic()
            self.delivered = {event: until for event, until in self.delivered.items() if until > now}
            pending = observed.difference(self.delivered)
            if not pending:
                return
            if len(self.delivered) + len(pending) > MAX_RETAINED:
                raise RuntimeError("deduplication capacity reached")
            self.deliver(pending)
            self.delivered.update(dict.fromkeys(pending, time.monotonic() + RETENTION))
            for _, state, synthetic in sorted({event[1:] for event in pending}):
                print(f"triage delivered state={state} synthetic={str(synthetic).lower()}", flush=True)
        finally:
            self.delivery_lock.release()


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass  # Request targets and raw payloads must stay out of logs.

    def respond(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self.respond(200 if self.path == "/healthz" else 404)

    def do_POST(self):
        if self.path != "/alerts":
            self.respond(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BODY or self.headers.get_content_type() != "application/json":
                raise ValueError("invalid body headers")
            observed = events(json.loads(self.rfile.read(size)))
        except (ValueError, OSError):
            self.respond(400)
            return
        try:
            self.server.process(observed)
        except (ValueError, RuntimeError, OSError, http.client.HTTPException):
            print("triage delivery failed", file=sys.stderr, flush=True)
            self.respond(503)
            return
        self.respond(204)


if __name__ == "__main__":
    Adapter(("0.0.0.0", 8080)).serve_forever()
