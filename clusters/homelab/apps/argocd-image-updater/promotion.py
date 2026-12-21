"""Pod-local read-only registry view for Image Updater's digest strategy."""

import hashlib
import json
import os
import re
import ssl
import threading
import time
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HARBOR = "harbor.stinkyboi.com"
ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
STATE = Path("/history")
WAIT = 7 * 86400
LOCK = threading.Lock()
RELEASE = "stable-semver-"
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = re.compile(rf"v?{NUMBER}\.{NUMBER}\.{NUMBER}")
SIGNATURE = r"sha256-[0-9a-f]{64}(?:\.sig)?"
DIGEST = r"sha256:[0-9a-f]{64}"
ACCEPT = (
    "application/vnd.oci.image.index.v1+json, "
    "application/vnd.oci.image.manifest.v1+json, "
    "application/vnd.docker.distribution.manifest.list.v2+json, "
    "application/vnd.docker.distribution.manifest.v2+json"
)


def version(tag):
    """Only canonical X.Y.Z or vX.Y.Z release tags, never variants or builds."""
    if not VERSION.fullmatch(tag):
        raise ValueError("not a release")
    return tuple(map(int, tag.removeprefix("v").split(".")))


def select_digest(
    channel, now, digest=None, release=None, installed=(), minimum=(0, 0, 0)
):
    """Keep the latest eligible observation and all subsequent changes."""
    path = STATE / hashlib.sha256(channel.encode()).hexdigest()
    with LOCK:
        try:
            history = json.loads(path.read_text())
        except FileNotFoundError:
            history = []
        if history and now < history[-1][0]:
            raise ValueError("clock moved backwards")
        queue = history.copy()
        if release:
            # Keep the release mapping even after a newer version becomes
            # eligible. A delayed rollout may still report an earlier digest.
            known = {item[1]: version(item[2]) for item in history}
            minimum = max([minimum, *(known[d] for d in installed)])
            if history and version(release) < version(history[-1][2]):
                raise ValueError("release list regressed")
            if not queue or queue[-1][1:] != [digest, release]:
                queue.append([now, digest, release])
        elif digest and (not queue or queue[-1][1] != digest):
            queue.append([now, digest])
        while not release and len(queue) > 1 and queue[1][0] <= now - WAIT:
            queue.pop(0)
        if queue != history:
            tmp = path.with_suffix(".tmp")
            with tmp.open("w") as stream:
                json.dump(queue, stream)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(path)
            print("history", channel, queue[-1], flush=True)
        for entry in reversed(queue):
            if entry[0] > now - WAIT:
                continue
            if release and version(entry[2]) < minimum:
                return None
            approved = entry[1]
            if not re.fullmatch(DIGEST, approved):
                raise ValueError("invalid digest")
            return approved
        return None


def fetch(host, path, headers, context=None):
    # Never follow redirects with the caller's authorization header.
    conn = HTTPSConnection(host, timeout=20, context=context)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        data = response.read(16 * 1024 * 1024 + 1)
        if len(data) > 16 * 1024 * 1024:
            raise ValueError("oversized metadata")
        return response.status, response.headers, data
    finally:
        conn.close()


def kubernetes(path):
    status, _, data = fetch(
        "kubernetes.default.svc",
        path,
        {"Authorization": "Bearer " + (ACCOUNT / "token").read_text().strip()},
        ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt")),
    )
    if status != 200:
        raise ValueError("cannot read Kubernetes resource")
    return json.loads(data)


def channels(repository):
    resources = kubernetes(
        "/apis/argocd-image-updater.argoproj.io/v1alpha1/namespaces/argocd/imageupdaters"
    )
    result = {}
    for item in resources["items"]:
        spec = item["spec"]
        for ref in spec["applicationRefs"]:
            for image in ref.get("images", []):
                settings = {
                    **spec.get("commonUpdateSettings", {}),
                    **ref.get("commonUpdateSettings", {}),
                    **image.get("commonUpdateSettings", {}),
                }
                name, _, tag = image["imageName"].rpartition(":")
                if (
                    name == HARBOR + "/" + repository
                    and settings.get("updateStrategy") == "digest"
                    and "*" not in settings.get("ignoreTags", [])
                    and not re.fullmatch(SIGNATURE, tag)
                    and re.fullmatch(r"[\w][\w.-]{0,127}", tag, re.ASCII)
                ):
                    result.setdefault(tag, []).append(
                        (ref["namePattern"], image, settings.get("forceUpdate", False))
                    )
    return result


def verified(data, digest):
    if digest != "sha256:" + hashlib.sha256(data).hexdigest():
        raise ValueError("manifest digest mismatch")


def current_images(repository, targets):
    """Check live Pods and overrides, including zero-replica Kustomize apps."""
    prefix = HARBOR + "/" + repository + ":"
    for name, image, force in targets:
        if not re.fullmatch(r"[a-z0-9][-a-z0-9]*", name):
            raise ValueError("expected an exact Application")
        app = kubernetes(
            "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/" + name
        )
        summary = app["status"].get("summary", {}).get("images", [])
        active = [ref[len(prefix) :] for ref in summary if ref.startswith(prefix)]
        renderer = image["manifestTargets"]
        spec = app["spec"]
        source = spec["sources"][0] if spec.get("sources") else spec["source"]
        if "kustomize" in renderer:
            if renderer["kustomize"]["name"] != prefix[:-1]:
                raise ValueError("expected exact Kustomize image")
            for override in source["kustomize"].get("images", []):
                if override.startswith(prefix[:-1] + "="):
                    target = override.split("=", 1)[1]
                    if not target.startswith(prefix):
                        raise ValueError("unexpected override repository")
                    yield target[len(prefix) :]
        else:
            key = renderer["helm"]["tag"]
            for param in source["helm"].get("parameters", []):
                if param["name"] == key:
                    yield param["value"]
        if not active and not (force and "kustomize" in renderer and not summary):
            raise ValueError("missing installed release")
        yield from active


class HarborError(Exception):
    """Preserve Harbor's challenge and status on failed lookups."""


def manifest_digest(base, tag, headers):
    status, fields, data = fetch(HARBOR, base + tag, {**headers, "Accept": ACCEPT})
    if status != 200:
        raise HarborError(status, fields, data)
    digest = fields["Docker-Content-Digest"]
    verified(data, digest)
    return digest


def stable_digest(repository, channel, targets, headers):
    """Resolve the highest stable tag through Harbor before starting its wait."""
    floor = channel.removeprefix(RELEASE)
    minimum = version(floor)
    base = "/v2/" + repository + "/manifests/"
    status, fields, data = fetch(HARBOR, "/v2/" + repository + "/tags/list", headers)
    if status != 200:
        raise HarborError(status, fields, data)
    if fields.get("Link"):
        raise ValueError("incomplete tag list")
    tags = json.loads(data)["tags"]
    candidates = [
        tag
        for tag in tags
        if VERSION.fullmatch(tag) and tag.startswith("v") == floor.startswith("v")
    ]
    latest = max(candidates, key=version)
    installed = set()
    digest = manifest_digest(base, latest, headers)
    for ref in set(current_images(repository, targets)):
        tag, sep, pinned = ref.partition("@")
        if not sep or not re.fullmatch(DIGEST, pinned):
            raise ValueError("unverified installed image")
        if tag == channel:
            installed.add(pinned)
        else:
            minimum = max(minimum, version(tag))
            if tag.startswith("v") != floor.startswith("v") or pinned != (
                digest if tag == latest else manifest_digest(base, tag, headers)
            ):
                raise ValueError("installed release mismatch")
    if version(latest) < minimum:
        raise ValueError("release below installed version")
    return select_digest(
        base + channel, time.time(), digest, latest, installed, minimum
    )


class Registry(BaseHTTPRequestHandler):
    def reply(self, status, headers, data):
        self.send_response(status)
        for key in (
            "Content-Type",
            "Docker-Content-Digest",
            "WWW-Authenticate",
            "Docker-Distribution-Api-Version",
        ):
            if headers.get(key):
                self.send_header(key, headers[key])
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            self.serve_metadata()
        except HarborError as exc:
            self.reply(*exc.args)
        except (
            HTTPException,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
        ) as exc:
            self.send_error(503, type(exc).__name__)

    def serve_metadata(self):
        headers = {"Accept": ", ".join(self.headers.get_all("Accept", ["*/*"]))}
        if self.headers.get("Authorization"):
            headers["Authorization"] = self.headers["Authorization"]
        path = urlsplit(self.path).path
        if path == "/v2/":
            return self.reply(*fetch(HARBOR, path, headers))
        match = re.fullmatch(
            r"/v2/([a-z0-9][a-z0-9._/-]*)/(tags/list|manifests/[^/]+|blobs/[^/]+|referrers/[^/]+)",
            path,
        )
        if not match or ".." in path:
            return self.send_error(404)
        repository, operation = match.groups()
        base = "/v2/" + repository + "/manifests/"
        if operation == "tags/list":
            eligible = []
            for tag, targets in channels(repository).items():
                if tag.startswith(RELEASE):
                    if stable_digest(repository, tag, targets, headers):
                        eligible.append(tag)
                    continue
                digest = manifest_digest(base, tag, headers)
                if select_digest(base + tag, time.time(), digest):
                    eligible.append(tag)
            return self.reply(
                200,
                {"Content-Type": "application/json"},
                json.dumps({"name": repository, "tags": eligible}).encode(),
            )
        reference = operation.split("/")[1]
        # Preserve immutable child manifests and both Cosign fallback tags.
        if (
            operation.startswith("manifests/")
            and not re.fullmatch(DIGEST, reference)
            and not re.fullmatch(SIGNATURE, reference)
        ):
            if reference.startswith(RELEASE):
                targets = channels(repository)[reference]
                reference = stable_digest(repository, reference, targets, headers)
            else:
                reference = select_digest(path, time.time())
            if not reference:
                return self.send_error(404)
            path = base + reference
        status, fields, data = fetch(HARBOR, path, headers)
        if (
            status == 200
            and operation.startswith("manifests/")
            and re.fullmatch(DIGEST, reference)
        ):
            verified(data, reference)
        self.reply(status, fields, data)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 5080), Registry).serve_forever()
