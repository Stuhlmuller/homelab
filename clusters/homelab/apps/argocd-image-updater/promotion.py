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
SIGNATURE = r"sha256-[0-9a-f]{64}(?:\.sig)?"
DIGEST = r"sha256:[0-9a-f]{64}"
ACCEPT = (
    "application/vnd.oci.image.index.v1+json, "
    "application/vnd.oci.image.manifest.v1+json, "
    "application/vnd.docker.distribution.manifest.list.v2+json, "
    "application/vnd.docker.distribution.manifest.v2+json"
)


def select_digest(channel, now, digest=None):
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
        if digest and (not queue or queue[-1][1] != digest):
            queue.append([now, digest])
        while len(queue) > 1 and queue[1][0] <= now - WAIT:
            queue.pop(0)
        if queue != history:
            tmp = path.with_suffix(".tmp")
            with tmp.open("w") as stream:
                json.dump(queue, stream)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(path)
            print("history", channel, queue[-1], flush=True)
        if queue and queue[0][0] <= now - WAIT:
            approved = queue[0][1]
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


def channels(repository):
    status, _, data = fetch(
        "kubernetes.default.svc",
        "/apis/argocd-image-updater.argoproj.io/v1alpha1/namespaces/argocd/imageupdaters",
        {"Authorization": "Bearer " + (ACCOUNT / "token").read_text().strip()},
        ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt")),
    )
    if status != 200:
        raise ValueError("cannot read registrations")
    for item in json.loads(data)["items"]:
        spec = item["spec"]
        for ref in spec["applicationRefs"]:
            for image in ref.get("images", []):
                settings = {
                    **spec.get("commonUpdateSettings", {}),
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
                    yield tag


def verified(data, digest):
    if digest != "sha256:" + hashlib.sha256(data).hexdigest():
        raise ValueError("manifest digest mismatch")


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
            for tag in sorted(set(channels(repository))):
                status, fields, data = fetch(
                    HARBOR, base + tag, {**headers, "Accept": ACCEPT}
                )
                if status != 200:
                    return self.reply(status, fields, data)
                digest = fields["Docker-Content-Digest"]
                verified(data, digest)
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
