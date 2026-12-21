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

BASE = "/v2/proxy-ghcr/example/app/"


def digest(body):
    return "sha256:" + hashlib.sha256(body).hexdigest()


def registry_client(self):
    server = p.ThreadingHTTPServer(("127.0.0.1", 0), p.Registry)
    self.addCleanup(server.server_close)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    self.addCleanup(server.shutdown)
    client = HTTPConnection(*server.server_address, timeout=3)
    self.addCleanup(client.close)

    def get(endpoint, expected=200):
        client.request("GET", BASE + endpoint)
        response = client.getresponse()
        self.assertEqual(response.status, expected)
        return response.read()

    return get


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
        get = registry_client(self)
        self.enterContext(patch.object(p, "channels", return_value={"stable": []}))
        upstream = self.enterContext(patch.object(p, "fetch"))
        clock = self.enterContext(patch.object(p.time, "time", return_value=10))
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"a")
        self.assertEqual(json.loads(get("tags/list"))["tags"], [])
        get("manifests/stable", 404)
        clock.return_value += 604800
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"b")}, b"b")
        self.assertEqual(json.loads(get("tags/list"))["tags"], ["stable"])
        get("manifests/stable", 503)
        self.assertEqual(upstream.call_args.args[1], BASE + "manifests/" + digest(b"a"))
        upstream.return_value = (404, {}, b"")
        get("manifests/stable", 404)
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"a")
        self.assertEqual(get("manifests/stable"), b"a")
        upstream.return_value = (200, {"Docker-Content-Digest": digest(b"a")}, b"x")
        get("tags/list", 503)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(p, "STATE", Path(tmp.name)))
        self.clock = self.enterContext(patch.object(p.time, "time", return_value=10))
        self.repo = "proxy-ghcr/example/app"
        self.name = p.HARBOR + "/" + self.repo
        self.channel = "stable-semver-1.0.0"
        self.tags = [
            "latest",
            "2.0.0-rc.1",
            "1.9.9",
            "1.10.0",
            "3.1",
            "v4.2.1",
            "01.2.3",
            "5.6.7-alpine",
            "1.0.0",
        ]
        self.image = {
            "imageName": self.name + ":" + self.channel,
            "manifestTargets": {"helm": {"tag": "image.tag"}},
        }
        self.settings = {"updateStrategy": "digest"}
        self.registration = {
            "items": [
                {
                    "spec": {
                        "commonUpdateSettings": self.settings,
                        "applicationRefs": [
                            {"namePattern": "example", "images": [self.image]}
                        ],
                    }
                }
            ]
        }
        self.summary = [self.name + ":1.0.0@" + digest(b"1.0.0")]
        self.app = {
            "spec": {"sources": [{"helm": {}}]},
            "status": {"summary": {"images": self.summary}},
        }
        self.enterContext(
            patch.object(
                p,
                "kubernetes",
                side_effect=lambda path: (
                    self.app if path.endswith("/example") else self.registration
                ),
            )
        )
        self.headers = {}
        self.enterContext(patch.object(p, "fetch", side_effect=self.harbor))

    def harbor(self, host, path, headers):
        self.assertEqual(host, p.HARBOR)
        if path.endswith("/tags/list"):
            return 200, self.headers, json.dumps({"tags": self.tags}).encode()
        tag = path.split("/")[-1]
        data = b"1.10.0" if tag == digest(b"1.10.0") else tag.encode()
        return 200, {"Docker-Content-Digest": digest(data)}, data

    def resolve(self):
        return p.stable_digest(
            self.repo, self.channel, p.channels(self.repo)[self.channel], {}
        )

    def test_release_order_major_and_delay(self):
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT - 1
        self.tags += ["1.8.1", "2.0.0"]
        self.assertIsNone(self.resolve())
        self.clock.return_value += 1
        self.assertEqual(self.resolve(), digest(b"1.10.0"))
        self.summary[:] = [self.name + ":" + self.channel + "@" + digest(b"1.10.0")]
        self.clock.return_value += p.WAIT
        self.assertEqual(self.resolve(), digest(b"2.0.0"))
        self.tags.remove("2.0.0")
        with self.assertRaises(ValueError):
            self.resolve()

    def test_unsafe_sources_and_lost_history(self):
        self.headers["Link"] = "partial"
        with self.assertRaises(ValueError):
            self.resolve()
        self.headers.clear()
        for tag in (
            "1.0.0@" + digest(b"wrong"),
            "2.0.0@" + digest(b"2.0.0"),
            "latest",
            "1.0.0",
        ):
            self.summary[:] = [self.name + ":" + tag]
            with self.assertRaises(ValueError):
                self.resolve()
        self.summary[:] = [self.name + ":" + self.channel + "@" + digest(b"unknown")]
        with self.assertRaises(KeyError):
            self.resolve()
        self.assertFalse(list(p.STATE.iterdir()))
        self.settings["ignoreTags"] = ["*"]
        self.assertEqual(p.channels(self.repo), {})

    def test_installed_override_blocks_older_eligible_release(self):
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT
        self.tags.append("2.0.0")
        self.app["spec"]["sources"][0]["helm"]["parameters"] = [
            {"name": "image.tag", "value": "2.0.0@" + digest(b"2.0.0")}
        ]
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT
        self.assertEqual(self.resolve(), digest(b"2.0.0"))

    def test_prefixed_single_source_and_verified_unlisted_pin(self):
        self.channel = "stable-semver-v0.0.36"
        self.image["imageName"] = self.name + ":" + self.channel
        self.app["spec"] = {"source": {"helm": {}}}
        self.summary[:] = [self.name + ":v0.0.36@" + digest(b"v0.0.36")]
        self.tags = ["1.0.0", "v0.0.39", "v0.0.40-beta"]
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT
        self.assertEqual(self.resolve(), digest(b"v0.0.39"))

    def test_force_requires_empty_summary_and_exact_kustomize_override(self):
        self.summary.clear()
        self.image["manifestTargets"] = {"kustomize": {"name": self.name}}
        self.app["spec"] = {"source": {"kustomize": {}}}
        with self.assertRaises(ValueError):
            self.resolve()
        self.settings["forceUpdate"] = True
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT
        self.assertEqual(self.resolve(), digest(b"1.10.0"))
        self.app["spec"]["source"]["kustomize"]["images"] = [
            self.name + "=" + self.name + ":" + self.channel + "@" + digest(b"unknown")
        ]
        with self.assertRaises(KeyError):
            self.resolve()

    def test_registry_verifies_delayed_digest_and_forwards_challenge(self):
        get = registry_client(self)
        with patch.object(
            p, "fetch", return_value=(401, {"WWW-Authenticate": "Bearer"}, b"")
        ):
            get("tags/list", 401)
        self.assertEqual(json.loads(get("tags/list"))["tags"], [])
        get("manifests/" + self.channel, 404)
        self.clock.return_value += p.WAIT
        self.assertEqual(json.loads(get("tags/list"))["tags"], [self.channel])
        self.assertEqual(get("manifests/" + self.channel), b"1.10.0")
        self.settings["ignoreTags"] = ["*"]
        self.assertEqual(json.loads(get("tags/list"))["tags"], [])
        get("manifests/" + self.channel, 503)
