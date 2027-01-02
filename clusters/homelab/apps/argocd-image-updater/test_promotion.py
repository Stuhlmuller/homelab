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


def registry_client(self, base=BASE):
    server = p.ThreadingHTTPServer(("127.0.0.1", 0), p.Registry)
    self.addCleanup(server.server_close)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    self.addCleanup(server.shutdown)
    client = HTTPConnection(*server.server_address, timeout=3)
    self.addCleanup(client.close)

    def get(endpoint, expected=200):
        client.request("GET", base + endpoint)
        response = client.getresponse()
        self.assertEqual(response.status, expected)
        return response.read()

    return get


class PromotionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(p, "STATE", Path(temp.name)))

    def test_bootstrap_discovery_preserves_node_pull_names(self):
        body = b"manifest"
        for repo, upstream in p.BOOTSTRAP.items():
            mirror = "mirror/" + upstream
            get = registry_client(self, "/v2/" + repo + "/")

            def lookup(host, path, headers):
                self.assertEqual(host, p.HARBOR)
                if path.startswith("/service/token?"):
                    self.assertTrue(path.endswith("repository:" + mirror + ":pull"))
                    self.assertEqual(headers, {})
                    return 200, {}, b'{"token":"public"}'
                self.assertTrue(path.startswith("/v2/" + mirror + "/manifests/"))
                self.assertEqual(headers["Authorization"], "Bearer public")
                return 200, {"Docker-Content-Digest": digest(body)}, body

            spec = {
                "commonUpdateSettings": {"updateStrategy": "digest"},
                "applicationRefs": [
                    {"namePattern": "test", "images": [{"imageName": upstream + ":v1"}]}
                ],
            }
            with (
                patch.object(p, "fetch", side_effect=lookup),
                patch.object(p, "kubernetes", return_value={"items": [{"spec": spec}]}),
                patch.object(p.time, "time", return_value=10) as clock,
            ):
                self.assertEqual(
                    json.loads(get("tags/list")), {"name": repo, "tags": []}
                )
                get("manifests/v1", 404)
                clock.return_value += p.WAIT
                self.assertEqual(json.loads(get("tags/list"))["tags"], ["v1"])
                self.assertEqual(get("manifests/v1"), body)

    def test_harbor_dhi_proxy_requires_recent_postgres_backup(self):
        candidate = digest(b"harbor")
        with (
            patch.object(p, "fetch", return_value=(200, {}, b'{"tags":["1-debian13","2-debian13"]}')),
            patch.object(p, "manifest", return_value=(candidate, b"{}")),
            patch.object(p, "scanned_dhi", return_value=True),
            patch.object(p, "select_digest", return_value=candidate),
            patch.object(p, "latest_success") as backup,
        ):
            for image in ("nginx", "harbor-portal", "harbor-jobservice", "harbor-registry",
                          "harbor-registryctl", "harbor-redis", "harbor-trivy-adapter", "harbor-exporter"):
                with self.subTest(image=image):
                    tag = "1-debian13" if image == "nginx" else "2-debian13"
                    repo = "proxy-dhi/" + image
                    backup.return_value = None
                    self.assertIsNone(p.dhi_candidate(repo, tag, [], {}))
                    backup.return_value = 1
                    self.assertEqual(p.dhi_candidate(repo, tag, [], {}), candidate)
                    self.assertEqual(backup.call_args.args[0], "harbor-postgres-backup")
                    self.assertEqual(backup.call_args.kwargs["namespace"], "harbor")

    def test_dhi_proxy_only_offers_a_cached_scanned_platform_digest(self):
        repository = "proxy-dhi/uptime-kuma"
        tag = "2-debian13"
        base = f"/v2/{repository}/"
        get = registry_client(self, base)
        child = b'{"schemaVersion":2}'
        amd64 = digest(child)
        index = json.dumps({"manifests": [
            {"digest": digest(b"arm64"), "platform": {"os": "linux", "architecture": "arm64"}},
            {"digest": amd64, "platform": {"os": "linux", "architecture": "amd64"}},
        ]}).encode()
        scan = None
        warmed = []

        def lookup(host, path, headers):
            self.assertEqual(host, p.HARBOR)
            if path == base + "tags/list":
                return 200, {}, json.dumps({"tags": [tag]}).encode()
            if path == base + "manifests/" + tag:
                return 200, {"Docker-Content-Digest": digest(index)}, index
            if path == base + "manifests/" + amd64:
                warmed.append(path)
                return 200, {"Docker-Content-Digest": amd64}, child
            self.assertEqual(
                path,
                f"/api/v2.0/projects/proxy-dhi/repositories/uptime-kuma/artifacts/{amd64}?with_scan_overview=true",
            )
            self.assertEqual(headers, {"Authorization": "Basic test-credential"})
            if scan is None:
                return 404, {}, b""
            return 200, {}, json.dumps({
                "digest": amd64,
                "extra_attrs": {"os": "linux", "architecture": "amd64"},
                "scan_overview": {"report": scan},
            }).encode()

        auth = p.STATE / "auth"
        auth.write_text("test-credential")
        targets = [("uptime-kuma", {}, False)]
        with (
            patch.object(p, "DHI_SCAN_AUTH", auth),
            patch.object(p, "channels", return_value={tag: targets}),
            patch.object(p, "fetch", side_effect=lookup),
            patch.object(p, "require_recovery", return_value=amd64) as recovery,
            patch.object(p.time, "time", return_value=10) as clock,
        ):
            self.assertEqual(json.loads(get("tags/list"))["tags"], [])
            self.assertEqual(warmed, [base + "manifests/" + amd64])
            clock.return_value += p.WAIT
            scan = {"scan_status": "Pending"}
            self.assertEqual(json.loads(get("tags/list"))["tags"], [])
            get("manifests/" + tag, 404)
            get("manifests/" + amd64, 404)
            recovery.assert_not_called()

            scan = {"scan_status": "Success", "complete_percent": 100, "scanner": {"name": "Trivy"}}
            self.assertEqual(json.loads(get("tags/list"))["tags"], [tag])
            self.assertEqual(get("manifests/" + tag), child)
            recovery.assert_called_with("mirror/dhi.io/uptime-kuma", tag, amd64, targets)
            scan = {**scan, "scan_status": "Error"}
            get("manifests/" + tag, 404)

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

    def test_skip_monitor_excludes_pauses_and_honors_first_wait(self):
        image = {"imageName": p.HARBOR + "/example:stable", "alias": "server"}
        settings = {"updateStrategy": "digest"}
        ref = {"namePattern": "test", "images": [image], "commonUpdateSettings": settings}
        item = {"spec": {"applicationRefs": [ref]}, "status": {"imagesManaged": 1}}
        path = "/v2/example/manifests/stable"
        with patch.object(p, "kubernetes", return_value={"items": [item]}), patch.dict(p.SERVED, clear=True):
            self.assertIn('alias="server"} 0\n', p.metrics())
            p.select_digest(path, 10, digest(b"a"))
            self.assertIn(" 604810\n", p.metrics())
            p.SERVED[path] = 604820
            self.assertIn(" 604820\n", p.metrics())
            settings["ignoreTags"] = ["*"]
            self.assertNotIn('alias="server"', p.metrics())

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
        self.assertEqual(p.SERVED[BASE + "manifests/stable"], clock.return_value)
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

    def test_multus_mirror_requires_exact_approved_thick_digest(self):
        self.repo = "k8snetworkplumbingwg/multus-cni"
        upstream = "ghcr.io/" + self.repo
        self.channel = "stable-semver-v4.3.0-thick"
        self.image.update(imageName=upstream + ":" + self.channel,
                          manifestTargets={"kustomize": {"name": upstream}})
        self.app["spec"]["sources"] = [{"kustomize": {}}]
        self.summary[:] = [upstream + ":v4.3.0-thick@" + digest(b"v4.3.0-thick")]
        self.tags = ["v4.3.0-thick", "v4.3.2-thick", "v5.0.0", "v6.0.0-rc.1-thick"]
        expected = digest(b"v4.3.2-thick")
        policy = {"spec": {"variables": [{"name": "multus", "expression": repr(self.summary[0])}]}}
        get = registry_client(self, "/v2/" + self.repo + "/")
        with (
            patch.object(p, "bootstrap_headers", return_value={}),
            patch.object(p, "kubernetes", side_effect=lambda path:
                         policy if path.endswith("/harbor-system-images") else
                         self.app if path.endswith("/example") else self.registration),
        ):
            self.assertEqual(json.loads(get("tags/list"))["tags"], [])
            history = p.history_path("/v2/mirror/" + self.image["imageName"].replace(":", "/manifests/"))
            self.assertEqual(json.loads(history.read_text())[0][1], expected)
            self.clock.return_value += p.WAIT
            self.assertEqual(json.loads(get("tags/list"))["tags"], [])
            policy["spec"]["variables"][0]["expression"] = repr(self.image["imageName"] + "@" + expected)
            self.assertEqual(json.loads(get("tags/list"))["tags"], [self.channel])

    def test_istio_distroless_waits_for_chart_and_checks_full_image(self):
        self.repo = "mirror/docker.io/istio/pilot"
        self.name = p.HARBOR + "/" + self.repo
        self.channel = "stable-semver-1.27.3-distroless"
        self.image.update(imageName=self.name + ":" + self.channel,
                          manifestTargets={"helm": {"spec": "pilot.image"}})
        self.tags = ["1.27.3-distroless", "1.32.2-distroless", "1.33.0", "1.34.0-rc.1-distroless"]
        self.summary[:] = [self.name + ":1.27.3-distroless@" + digest(b"1.27.3-distroless")]
        source = self.app["spec"]["sources"][0]
        source["targetRevision"] = "1.27.3"
        source["helm"]["parameters"] = [{"name": "pilot.image", "value": self.summary[0]}]
        self.assertIsNone(self.resolve())
        self.clock.return_value += p.WAIT
        self.assertIsNone(self.resolve())
        source["targetRevision"] = "1.32.2"
        self.assertEqual(self.resolve(), digest(b"1.32.2-distroless"))
        source["helm"]["parameters"][0]["value"] = "foreign/" + self.summary[0]
        with self.assertRaises(ValueError):
            self.resolve()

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

    def test_stable_curl_checks_grafana_before_releasing_digest(self):
        self.repo = "proxy-dockerhub/curlimages/curl"
        self.name = p.HARBOR + "/" + self.repo
        self.image["imageName"] = self.name + ":" + self.channel
        self.summary[:] = [self.name + ":1.0.0@" + digest(b"1.0.0")]
        self.registration["items"][0]["spec"]["applicationRefs"][0]["namePattern"] = (
            "grafana"
        )
        with (
            patch.object(
                p, "current_images", return_value=["1.0.0@" + digest(b"1.0.0")]
            ),
            patch.object(p, "archive_current", return_value=False) as check,
        ):
            self.assertIsNone(self.resolve())
            self.clock.return_value += p.WAIT
            self.assertIsNone(self.resolve())
            check.assert_called_once_with(
                "proxy-dockerhub/grafana/grafana", self.clock.return_value
            )
            check.return_value = True
            self.assertEqual(self.resolve(), digest(b"1.10.0"))

    def test_grafana_requires_current_archive_on_both_channels(self):
        self.repo = "proxy-dockerhub/grafana/grafana"
        self.name = p.HARBOR + "/" + self.repo
        self.image["imageName"] = self.name + ":" + self.channel
        self.summary[:] = [self.name + ":1.0.0@" + digest(b"1.0.0")]
        path = "/v2/" + self.repo + "/manifests/1.0.0"
        self.assertIsNone(self.resolve())
        self.assertIsNone(p.delayed_digest(self.repo, "1.0.0", path, digest(b"1.0.0")))
        self.clock.return_value += p.WAIT
        job = {"spec": {}, "status": {}}
        lookup = p.kubernetes

        def read(resource):
            if (
                resource
                == "/apis/batch/v1/namespaces/monitoring/cronjobs/grafana-backup"
            ):
                return job
            return lookup(resource)

        with patch.object(p, "kubernetes", side_effect=read):
            self.assertIsNone(self.resolve())
            self.assertIsNone(p.delayed_digest(self.repo, "1.0.0", path))
            job["status"] = {
                "lastScheduleTime": "1970-01-08T00:00:00Z",
                "lastSuccessfulTime": "1970-01-08T00:00:01Z",
            }
            self.assertEqual(self.resolve(), digest(b"1.10.0"))
            self.assertEqual(
                p.delayed_digest(self.repo, "1.0.0", path), digest(b"1.0.0")
            )
            job["status"]["active"] = [{}]
            self.assertIsNone(self.resolve())
            del job["status"]["active"]
            self.clock.return_value += 30 * 3600
            self.assertIsNone(self.resolve())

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

    def test_syncstorage_uses_exact_restic_cronjob_pin_between_runs(self):
        repo = "proxy-dockerhub/restic/restic"
        name = p.HARBOR + "/" + repo
        image = {"manifestTargets": {"kustomize": {"name": name}}}
        targets = [("syncstorage", image, True)]
        self.app["spec"] = {"source": {"kustomize": {}}}
        ref = "0.20.0@" + digest(b"restic")
        backup = {"name": "backup", "image": name + ":" + ref}
        pod = {"containers": [backup]}
        objects = {
            "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/syncstorage": self.app,
            "/apis/batch/v1/namespaces/automation/cronjobs/syncstorage-postgres-backup": {
                "spec": {"jobTemplate": {"spec": {"template": {"spec": pod}}}}
            },
        }
        with patch.object(p, "kubernetes", side_effect=objects.__getitem__):
            self.assertEqual(list(p.current_images(repo, targets)), [ref])
            for invalid in (
                [],
                [backup, backup],
                [backup | {"name": "other"}],
                [backup | {"image": name + "-other:" + ref}],
            ):
                pod["containers"] = invalid
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    list(p.current_images(repo, targets))

    def test_agentbox_reads_named_deployment_when_summary_is_missing(self):
        name = "agentbox-local-path-provisioner"
        repo = "proxy-dockerhub/rancher/local-path-provisioner"
        ref = "v0.0.36@" + digest(b"release")
        container = {"name": "local-path-provisioner", "image": f"{p.HARBOR}/{repo}:{ref}"}
        pod = {"containers": [container]}
        helm = {"name": "image.repository", "tag": "image.tag"}
        targets = [(name, {"manifestTargets": {"helm": helm}}, True)]
        objects = {
            f"/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/{name}": {
                "spec": {"source": {"helm": {}}}, "status": {}
            },
            f"/apis/apps/v1/namespaces/agentbox-storage/deployments/{name}": {
                "spec": {"template": {"spec": pod}}
            },
        }
        with patch.object(p, "kubernetes", side_effect=objects.__getitem__):
            self.assertEqual(list(p.current_images(repo, targets)), [ref])
            for invalid in (
                [],
                [container, container],
                [container | {"name": "other"}],
                [container | {"image": f"{p.HARBOR}/{repo}-other:{ref}"}],
            ):
                pod["containers"] = invalid
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    list(p.current_images(repo, targets))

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


class MediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(p, "STATE", Path(temp.name)))
        self.notify = p.alert_pause
        self.alert = self.enterContext(patch.object(p, "alert_pause"))
        self.now = self.enterContext(patch.object(p.time, "time", return_value=1000))
        self.old, self.new = digest(b"old"), digest(b"new")
        self.param = {
            "name": "controllers.sonarr.defaultContainerOptions.image.tag",
            "value": "latest@" + self.old,
        }
        self.reconcile = self.enterContext(patch.object(p, "reconcile_override"))
        self.app = {
            "metadata": {"uid": "app-uid", "resourceVersion": "10"},
            "spec": {"sources": [{"helm": {"parameters": [self.param]}}]},
            "status": {
                "health": {"status": "Healthy"},
                "sync": {"status": "Synced"},
                "operationState": {"phase": "Succeeded"},
            },
        }
        self.container = {
            "name": "app",
            "image": p.HARBOR + "/proxy-ghcr/linuxserver/sonarr:latest@" + self.old,
        }
        self.deploy = {
            "metadata": {"uid": "uid", "generation": 1},
            "spec": {
                "replicas": 1,
                "template": {"spec": {"containers": [self.container]}},
            },
            "status": {
                "observedGeneration": 1,
                "readyReplicas": 1,
                "updatedReplicas": 1,
                "replicas": 1,
            },
        }
        self.job = {
            "spec": {},
            "status": {
                "lastScheduleTime": "1970-01-01T00:00:00Z",
                "lastSuccessfulTime": "1970-01-01T00:00:01Z",
            },
        }
        self.restore = {
            "spec": {},
            "status": {
                "lastScheduleTime": "1970-01-01T00:00:02Z",
                "lastSuccessfulTime": "1970-01-01T00:00:03Z",
            },
        }
        self.enterContext(
            patch.object(
                p,
                "kubernetes",
                side_effect=lambda path: (
                    self.restore
                    if path.endswith("-restore-verification")
                    else self.job
                    if "cronjobs/" in path
                    else self.deploy
                    if "deployments/" in path
                    else self.app
                ),
            )
        )
        self.blobs = {}
        self.verify = p.verified
        self.enterContext(patch.object(p, "verified"))
        self.labels = {
            digest(b"amd64"): "4.1.0.1234-ls3",
            digest(b"arm64"): "4.1.0.1234-ls3",
        }
        self.enterContext(patch.object(p, "fetch", side_effect=self.harbor))

    def harbor(self, host, path, headers):
        self.assertIn("/v2/proxy-ghcr/linuxserver/", path)
        key = path.split("/")[-1]
        if key in (self.old, self.new):
            refs = [
                {
                    "platform": {"architecture": arch, "os": "linux"},
                    "digest": digest(arch.encode()) if key == self.new else digest(b"previous"),
                }
                for arch in ("amd64", "arm64")
            ]
            return 200, {}, json.dumps({"manifests": refs}).encode()
        if "/blobs/" in path:
            return 200, {}, self.blobs[key]
        label = "4.0.20.3014-ls10" if key == digest(b"previous") else self.labels[key]
        blob = json.dumps({"config": {"Labels": {"org.opencontainers.image.version": label}}}).encode()
        self.blobs[digest(blob)] = blob
        return 200, {}, json.dumps({"config": {"digest": digest(blob)}}).encode()

    def test_reject_wrong_proxy_digest(self):
        with patch.object(p, "verified", self.verify):
            with self.assertRaisesRegex(ValueError, "manifest digest mismatch"):
                p.media_version("sonarr", self.new)

    def test_version_and_backup_gates(self):
        for label in ("3.9.9.9999-ls9", "4.0.19.3000-ls8", "4.0.20.3014-ls10"):
            self.labels = dict.fromkeys(self.labels, label)
            self.assertIsNone(p.media_digest("sonarr", self.new))
        for label in ("4.0.21.3-beta-ls1", "4.0.21.3-ls1"):
            self.labels[digest(b"arm64")] = label
            with self.assertRaises(ValueError):
                p.media_digest("sonarr", self.new)
        self.labels = dict.fromkeys(self.labels, "v1.6.3-ls378")
        self.assertEqual(p.media_version("bazarr", self.new), (1, 6, 3, 378))
        self.labels = dict.fromkeys(self.labels, "5.0.0.1-ls1")
        self.job["spec"]["suspend"] = True
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.job["spec"]["suspend"] = False
        self.now.return_value = 110000
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.now.return_value = 1000
        self.assertEqual(p.media_digest("sonarr", self.new), self.new)

    def test_archive_check_uses_only_the_matching_job(self):
        for repo, namespace, job in (
            ("proxy-ghcr/immich-app/immich-server", "immich", "immich-postgres-backup"),
            ("proxy-ghcr/immich-app/postgres", "immich", "immich-postgres-backup"),
            ("proxy-dockerhub/grafana/grafana", "monitoring", "grafana-backup"),
            ("proxy-dockerhub/freqtradeorg/freqtrade", "automation", "freqtrade-backup"),
            ("mirror/dhi.io/uptime-kuma", "monitoring", "uptime-kuma-backup"),
            ("proxy-dockerhub/seerr/seerr", "media", "seerr-backup"),
            ("proxy-ghcr/calibrain/shelfmark-lite", "media", "shelfmark-database-backup"),
            ("proxy-ghcr/kieraneglin/pinchflat", "media", "pinchflat-database-backup"),
            ("proxy-ghcr/maintainerr/maintainerr", "media", "maintainerr-config-backup"),
            ("proxy-ghcr/n8n-io/n8n", "automation", "n8n-postgres-backup"),
            (
                "proxy-ghcr/mozilla-services/syncstorage-rs/syncserver-postgres",
                "automation",
                "syncstorage-postgres-backup",
            ),
            ("proxy-dockerhub/restic/restic", "automation", "syncstorage-postgres-backup"),
            ("proxy-ghcr/berriai/litellm-database", "ai", "litellm-postgres-backup"),
            ("homelab/homelab-harbor-core", "harbor", "harbor-postgres-backup"),
            ("homelab/dhi/harbor-registry", "harbor", "harbor-postgres-backup"),
            ("homelab/dhi/nginx", "harbor", "harbor-postgres-backup"),
            (
                "proxy-ghcr/pocket-id/pocket-id",
                "pocket-id",
                "pocket-id-postgres-backup",
            ),
        ):
            with self.subTest(repo=repo):
                path = f"/apis/batch/v1/namespaces/{namespace}/cronjobs/{job}"
                with patch.object(p, "kubernetes", return_value=self.job) as lookup:
                    self.job["spec"]["suspend"] = True
                    self.assertIsNone(p.require_archive(repo, self.new))
                    lookup.assert_called_once_with(path)
                    self.job["spec"]["suspend"] = False
                    with patch.object(p.time, "time", return_value=30 * 3600) as now:
                        self.assertEqual(p.require_archive(repo, self.new), self.new)
                        now.return_value += 1
                        self.assertIsNone(p.require_archive(repo, self.new))

    def test_deluge_images_require_a_restore_after_the_backup(self):
        targets = [("deluge", {}, False)]
        for repo in (
            "proxy-ghcr/linuxserver/deluge",
            "proxy-ghcr/qdm12/gluetun",
            "proxy-dockerhub/library/busybox",
        ):
            with self.subTest(repo=repo):
                self.assertEqual(
                    p.require_recovery(repo, "tag", self.new, targets), self.new
                )
                p.kubernetes.assert_called_with(
                    "/apis/batch/v1/namespaces/media/cronjobs/deluge-config-restore-verification"
                )
                with patch.dict(
                    self.restore["status"],
                    lastScheduleTime=self.job["status"]["lastSuccessfulTime"],
                ):
                    self.assertIsNone(
                        p.require_recovery(repo, "tag", self.new, targets)
                    )
                with patch.dict(self.job["status"], lastScheduleTime=None):
                    self.assertIsNone(
                        p.require_recovery(repo, "tag", self.new, targets)
                    )

    def test_helper_images_wait_for_all_active_consumers(self):
        for repo, names, jobs in (
            ("mirror/dhi.io/busybox", ["uptime-kuma"], ["uptime-kuma-backup"]),
            ("proxy-dockerhub/curlimages/curl", ["grafana"], ["grafana-backup"]),
            (
                "proxy-dockerhub/library/busybox",
                ["bazarr", "radarr", "sonarr", "seerr", "maintainerr", "freqtrade"],
                [
                    "bazarr-config-backup",
                    "radarr-config-backup",
                    "sonarr-config-backup",
                    "seerr-backup",
                    "maintainerr-config-backup",
                    "freqtrade-backup",
                    "media-postgres-backup",
                    "media-postgres-restore-verification",
                ],
            ),
        ):
            targets = [(name, {}, False) for name in names]
            registrations = {
                "shared": targets,
                "latest": [("image-updater-canary", {}, False)],
            }
            with (
                self.subTest(repo=repo),
                patch.object(p, "channels", return_value=registrations),
                patch.object(p, "select_digest", return_value=self.new),
            ):
                self.assertEqual(p.delayed_digest(repo, "shared", "path"), self.new)
                lookup = p.kubernetes
                for job in jobs:
                    with patch.object(
                        p,
                        "kubernetes",
                        side_effect=lambda path: (
                            {"spec": {}, "status": {}}
                            if path.endswith("/" + job)
                            else lookup(path)
                        ),
                    ):
                        self.assertIsNone(p.delayed_digest(repo, "shared", "path"))
                        if "curlimages" in repo:
                            self.assertEqual(
                                p.delayed_digest(repo, "latest", "path"), self.new
                            )
                targets.append(("unknown", {}, False))
                self.assertIsNone(p.delayed_digest(repo, "shared", "path"))

    def test_pinchflat_python_requires_its_own_scheduled_backup(self):
        targets = [("pinchflat", {}, False), ("devlake", {}, False)]
        self.assertEqual(
            p.require_recovery(p.PYTHON, "shared", self.new, targets), self.new
        )
        p.kubernetes.assert_any_call(
            "/apis/batch/v1/namespaces/media/cronjobs/pinchflat-database-backup"
        )
        self.now.return_value = 110000
        self.assertIsNone(p.require_recovery(p.PYTHON, "shared", self.new, targets))
        self.assertIsNone(
            p.require_recovery("proxy-ghcr/kieraneglin/pinchflat", "latest", self.new)
        )
        self.assertEqual(
            p.require_recovery(p.PYTHON, "other", self.new, targets[1:]), self.new
        )

    def test_openclaw_and_harbor_share_only_one_python_tag(self):
        python = "proxy-dockerhub/library/python"
        shared = [("openclaw", {}, False), ("harbor-runtime", {}, False)]
        shared.append(("argocd-image-updater", {}, False))
        channels = {"shared": shared, "other": [("devlake", {}, False)]}
        with patch.object(p, "channels", return_value=channels):
            self.assertEqual(p.require_recovery(python, "shared", self.new), self.new)
            for job in (
                "ai/cronjobs/openclaw-runtime-backup",
                "harbor/cronjobs/harbor-postgres-backup",
            ):
                p.kubernetes.assert_any_call("/apis/batch/v1/namespaces/" + job)
            self.job["spec"]["suspend"] = True
            self.assertIsNone(p.require_recovery(python, "shared", self.new))
            self.assertEqual(p.require_recovery(python, "other", self.new), self.new)
            for repo in ("proxy-ghcr/openclaw/openclaw", "proxy-dockerhub/nixos/nix"):
                self.assertIsNone(p.require_recovery(repo, "tag", self.new, shared[:1]))
            channels["other"].append(("unknown", {}, False))
            self.assertIsNone(p.require_recovery(python, "other", self.new))

    def test_langfuse_requires_scheduled_recovery_for_all_images(self):
        targets = [("langfuse", {}, False)]
        for repo in (
            "proxy-dockerhub/langfuse/langfuse",
            "proxy-dockerhub/langfuse/langfuse-worker",
            "proxy-dockerhub/clickhouse/clickhouse-server",
            "proxy-dockerhub/pgvector/pgvector",
            "mirror/dhi.io/pgvector",
            "proxy-dockerhub/valkey/valkey",
        ):
            with self.subTest(repo=repo):
                self.assertEqual(
                    p.require_recovery(repo, "tag", self.new, targets), self.new
                )
                p.kubernetes.assert_called_with(
                    "/apis/batch/v1/namespaces/langfuse/cronjobs/langfuse-backup"
                )
                with patch.dict(self.job["status"], lastScheduleTime=None):
                    self.assertIsNone(
                        p.require_recovery(repo, "tag", self.new, targets)
                    )
                self.assertIsNone(p.require_recovery(repo, "tag", self.new, []))
                self.assertIsNone(
                    p.require_recovery(
                        repo, "tag", self.new, targets + [("unknown", {}, False)]
                    )
                )

    def test_cloudnativepg_tools_require_each_active_consumers_backup(self):
        repo = "proxy-ghcr/cloudnative-pg/postgresql"
        tag = "18.7-standard-trixie"
        jobs = {
            "litellm-postgres": "ai/cronjobs/litellm-postgres-backup",
            "media-postgres": "media/cronjobs/media-postgres-backup",
            "n8n-postgres": "automation/cronjobs/n8n-postgres-backup",
            "syncstorage": "automation/cronjobs/syncstorage-postgres-backup",
            "harbor-runtime": "harbor/cronjobs/harbor-postgres-backup",
            "pocket-id": "pocket-id/cronjobs/pocket-id-postgres-backup",
        }
        targets = [(name, {}, True) for name in jobs]
        self.assertEqual(p.require_recovery(repo, tag, self.new, targets), self.new)
        healthy = p.kubernetes
        restore = ("media-postgres", "media/cronjobs/media-postgres-restore-verification")
        for name, job in (*jobs.items(), restore):
            with (
                self.subTest(job=job),
                patch.object(
                    p,
                    "kubernetes",
                    side_effect=lambda path: (
                        {"spec": {"suspend": True}} if path.endswith(job) else healthy(path)
                    ),
                ),
            ):
                self.assertIsNone(p.require_recovery(repo, tag, self.new, targets))
                others = targets.copy()
                others.remove((name, {}, True))
                self.assertEqual(
                    p.require_recovery(repo, tag, self.new, others), self.new
                )
        targets.append(("unknown", {}, True))
        self.assertIsNone(p.require_recovery(repo, tag, self.new, targets))

    def test_postgres_checks_all_consumers_of_only_the_requested_tag(self):
        repo = "proxy-dockerhub/library/postgres"
        shared = [("n8n-postgres", {}, False), ("pocket-id", {}, False)]
        shared.append(("harbor-runtime", {}, False))
        channels = {"18": shared, "14": [("media-postgres", {}, False)]}
        with (
            patch.object(p, "channels", return_value=channels),
            patch.object(p, "select_digest", return_value=self.new),
        ):
            self.assertEqual(p.delayed_digest(repo, "18", "path"), self.new)
            for job in (
                "harbor/cronjobs/harbor-postgres-backup",
                "automation/cronjobs/n8n-postgres-backup",
                "pocket-id/cronjobs/pocket-id-postgres-backup",
            ):
                lookup = p.kubernetes
                with patch.object(
                    p,
                    "kubernetes",
                    side_effect=lambda path: (
                        {"spec": {}, "status": {}}
                        if path.endswith(job)
                        else lookup(path)
                    ),
                ):
                    self.assertIsNone(p.delayed_digest(repo, "18", "path"))
                    self.assertEqual(p.delayed_digest(repo, "14", "path"), self.new)
            self.restore["spec"]["suspend"] = True
            self.assertIsNone(p.delayed_digest(repo, "14", "path"))
            self.assertEqual(p.delayed_digest(repo, "18", "path"), self.new)
            shared.append(("unknown", {}, False))
            self.assertIsNone(p.delayed_digest(repo, "18", "path"))
            self.assertIsNone(p.delayed_digest(repo, "missing", "path"))

    def test_every_media_app_requires_its_own_config_backup(self):
        for name in p.MEDIA:
            with self.subTest(name=name):
                self.assertTrue(p.backups_current(name, 1000))
                lookup = p.kubernetes
                expected = (
                    "/apis/batch/v1/namespaces/media/cronjobs/"
                    + name
                    + "-config-backup"
                )
                with patch.object(
                    p,
                    "kubernetes",
                    side_effect=lambda path: (
                        {"spec": {}, "status": {}} if path == expected else lookup(path)
                    ),
                ):
                    self.assertFalse(p.backups_current(name, 1000))

    def test_hardened_postgres_requires_each_active_writer(self):
        repo, tag = "mirror/dhi.io/postgres", "18-debian13"
        databases = {"media-postgres"}
        archives = {
            "harbor-runtime", "litellm-postgres", "n8n-postgres", "pocket-id", "syncstorage"
        }
        targets = [(name, {}, False) for name in databases | archives]
        self.assertEqual(p.require_recovery(repo, tag, self.new, targets), self.new)
        for target in targets:
            writer = target[0]
            check = "restore_current" if writer in databases else "archive_current"
            key = p.APPLICATION_ARCHIVES.get(writer, writer)
            with (
                self.subTest(writer=writer),
                patch.object(p, check, side_effect=lambda value, now: value != key),
            ):
                self.assertIsNone(p.require_recovery(repo, tag, self.new, targets))
                others = targets.copy()
                others.remove(target)
                self.assertEqual(
                    p.require_recovery(repo, tag, self.new, others), self.new
                )
        targets.append(("unknown", {}, False))
        self.assertIsNone(p.require_recovery(repo, tag, self.new, targets))

    def test_restore_must_start_after_latest_backup(self):
        self.job["status"]["lastSuccessfulTime"] = "1970-01-01T00:00:03Z"
        for name in ("sonarr", "radarr", "prowlarr"):
            self.assertFalse(p.backups_current(name, 1000))
        self.assertTrue(p.backups_current("bazarr", 1000))

    def test_latest_scheduled_attempt_must_succeed(self):
        for job in (self.job, self.restore):
            with patch.dict(job["status"], lastScheduleTime="1970-01-01T00:01:00Z"):
                self.assertFalse(p.backups_current("sonarr", 1000))
            with patch.dict(job["status"], active=[{"name": "running"}]):
                self.assertFalse(p.backups_current("sonarr", 1000))
            with patch.dict(job["status"], clear=True):
                self.assertFalse(p.backups_current("sonarr", 1000))

    def test_delayed_completion_cannot_refresh_an_old_schedule(self):
        self.assertTrue(p.backups_current("sonarr", 30 * 3600))
        self.assertFalse(p.backups_current("sonarr", 30 * 3600 + 1))

    def test_pending_digest_rechecks_recovery(self):
        self.assertEqual(p.media_digest("sonarr", self.new), self.new)
        self.restore["spec"]["suspend"] = True
        self.assertIsNone(p.media_digest("sonarr", self.new))

    def test_delayed_release_and_completion(self):
        repo = "proxy-ghcr/linuxserver/sonarr"
        path = "/v2/" + repo + "/manifests/latest"
        self.assertIsNone(p.delayed_digest(repo, "latest", path, self.new))
        self.now.return_value += p.WAIT
        for job in (self.job, self.restore):
            for key, value in job["status"].items():
                job["status"][key] = value.replace("1970-01-01", "1970-01-08")
        self.assertEqual(p.delayed_digest(repo, "latest", path, self.new), self.new)
        self.assertEqual(p.delayed_digest(repo, "latest", path), self.new)
        self.param["value"] = "latest@" + self.new
        self.container["image"] = self.container["image"].replace(self.old, self.new)
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.assertEqual(json.loads(next(p.STATE.glob("media-*.json")).read_text()), {})

    def failed_sync(self):
        self.assertEqual(p.media_digest("sonarr", self.new), self.new)
        self.param["value"] = "latest@" + self.new
        self.app["status"]["operationState"] = {
            "phase": "Failed",
            "syncResult": {"sources": self.app["spec"]["sources"]},
        }

    def test_changed_deployment_never_rolls_back(self):
        self.failed_sync()
        self.deploy["metadata"]["generation"] += 1
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.deploy["metadata"]["generation"] -= 1
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.reconcile.assert_not_called()
        self.assertEqual(self.alert.call_count, 2)

    def test_unrelated_sync_cannot_authorize_recovery(self):
        self.failed_sync()
        self.app["status"]["operationState"]["syncResult"] = {}
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.reconcile.assert_not_called()

    def test_failed_write_is_not_retried(self):
        self.failed_sync()
        self.reconcile.side_effect = ValueError
        with self.assertRaises(ValueError):
            p.media_digest("sonarr", self.new)
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.reconcile.assert_called_once()
        self.assertEqual(self.alert.call_count, 2)

    def test_mismatched_override_blocks_promotion(self):
        self.param["value"] = "latest@" + digest(b"unrelated")
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.reconcile.assert_not_called()

    def test_pause_after_timeout(self):
        p.media_digest("sonarr", self.new)
        self.now.return_value += 1800
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.alert.assert_called_once_with("sonarr")

    def test_recovered_digest_stays_quarantined(self):
        self.failed_sync()
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.reconcile.assert_called_once_with("sonarr", self.app, self.new, self.old)
        self.app["status"]["operationState"]["phase"] = "Succeeded"
        self.param["value"] = "latest@" + self.old
        self.assertIsNone(p.media_digest("sonarr", self.new))
        self.assertIsNone(p.media_digest("sonarr", self.new))

    def test_alert_delivery(self):
        with patch.object(p, "HTTPConnection") as client:
            conn = client.return_value
            conn.getresponse.return_value.status = 200
            self.notify("radarr")
            method, path, data, _ = conn.request.call_args.args
            self.assertEqual((method, path), ("POST", "/api/v2/alerts"))
            self.assertEqual(
                json.loads(data)[0]["labels"]["alertname"], "RadarrImageUpdatePaused"
            )
            conn.getresponse.return_value.status = 403
            with self.assertRaises(ValueError):
                self.notify("bazarr")


class RecoveryWriteTests(unittest.TestCase):
    def test_only_the_existing_tag_is_replaced(self):
        old, running = digest(b"old"), digest(b"running")
        root = "controllers.radarr.defaultContainerOptions.image."
        params = [
            {
                "name": root + "repository",
                "value": p.HARBOR + "/proxy-ghcr/linuxserver/radarr",
            },
            {"name": root + "tag", "value": "latest@" + old},
            {
                "name": "controllers.radarr.initContainers.prepare-config.image.tag",
                "value": "1.38.0@" + digest(b"busybox"),
            },
        ]
        app = {
            "metadata": {"resourceVersion": "12"},
            "spec": {"sources": [{"helm": {"parameters": params}}]},
        }
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(p, "ACCOUNT", Path(temp)),
            patch.object(p.ssl, "create_default_context"),
            patch.object(p, "HTTPSConnection") as client,
        ):
            (Path(temp) / "token").write_text("fixture")
            conn = client.return_value
            conn.getresponse.return_value.status = 200
            p.reconcile_override("radarr", app, old, running)
            method, path, data, _ = conn.request.call_args.args
            self.assertEqual(method, "PATCH")
            self.assertTrue(path.endswith("/applications/radarr"))
            field = "/spec/sources/0/helm/parameters/1/value"
            self.assertEqual(
                json.loads(data),
                [
                    {"op": "test", "path": "/metadata/resourceVersion", "value": "12"},
                    {"op": "test", "path": field, "value": "latest@" + old},
                    {"op": "replace", "path": field, "value": "latest@" + running},
                ],
            )
            conn.getresponse.return_value.status = 409
            with self.assertRaises(ValueError):
                p.reconcile_override("radarr", app, old, running)
            params.append(params[1])
            with self.assertRaises(ValueError):
                p.reconcile_override("radarr", app, old, running)
            params.pop()
            params[0]["value"] = "unrelated"
            with self.assertRaises(ValueError):
                p.reconcile_override("radarr", app, old, running)
            self.assertEqual(conn.request.call_count, 2)
