"""Local registry contract tests. Run with python3 -m unittest in this directory."""

import hashlib
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

import promotion as p


def digest(body):
    return "sha256:" + hashlib.sha256(body).hexdigest()


class PromotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(p, "STATE", Path(temp.name)))

    def test_queue_survives_reopen_and_skips_intermediate_releases(self):
        select = p.select_digest
        a, b, c = map(digest, [b"a", b"b", b"c"])
        self.assertIsNone(select("one", 0, a))
        self.assertIsNone(select("one", 1, a))
        self.assertIsNone(select("one", 2, b))
        self.assertIsNone(select("one", 604799, c))
        self.assertEqual(select("one", 604800), a)
        self.assertEqual(select("one", 604802), b)
        self.assertEqual(select("one", 1209599), c)
        self.assertIsNone(select("other", 1209599, c))
        with self.assertRaises(ValueError):
            select("one", 1)
        for path in p.STATE.iterdir():
            path.write_text("broken")
        with self.assertRaises(ValueError):
            select("one", 1300000, b)

    def test_registry_serves_only_verified_eligible_bytes(self):
        server = p.ThreadingHTTPServer(("127.0.0.1", 0), p.Registry)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        client = HTTPConnection(*server.server_address, timeout=3)
        self.addCleanup(client.close)
        base = "/v2/proxy-ghcr/example/app/"

        def get(endpoint, expected=200):
            client.request("GET", base + endpoint)
            response = client.getresponse()
            self.assertEqual(response.status, expected)
            return response.read()

        self.enterContext(patch.object(p, "channels", return_value=["stable"]))
        upstream = self.enterContext(patch.object(p, "fetch"))
        clock = self.enterContext(patch.object(p.time, "time", return_value=10))
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"a")
        self.assertEqual(json.loads(get("tags/list"))["tags"], [])
        get("manifests/stable", 404)
        clock.return_value += 604800
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"b")}, b"b")
        self.assertEqual(json.loads(get("tags/list"))["tags"], ["stable"])
        get("manifests/stable", 503)
        self.assertEqual(upstream.call_args.args[1], base + "manifests/" + digest(b"a"))
        upstream.return_value = (404, {}, b"")
        get("manifests/stable", 404)
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"a")
        self.assertEqual(get("manifests/stable"), b"a")
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"x")
        get("tags/list", 503)
