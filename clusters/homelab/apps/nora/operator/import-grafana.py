"""Operator-only import of verified Grafana artifacts into NORA raw storage."""

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from urllib import parse, request


class GrafanaRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = parse.urlsplit(newurl)
        if (
            url.scheme != "https"
            or url.hostname not in {"grafana.com", "storage.googleapis.com"}
            or url.port not in (None, 443)
        ):
            raise ValueError("Unexpected Grafana download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def source(name):
    dashboard = re.fullmatch(r"(\d+)-(\d+)\.json", name)
    if dashboard:
        return f"dashboards/{dashboard[1]}/revisions/{dashboard[2]}/download"
    plugin = re.fullmatch(r"([a-z0-9-]+)-(\d+\.\d+\.\d+)\.zip", name)
    if plugin:
        return f"plugins/{plugin[1]}/versions/{plugin[2]}/download?os=linux&arch=amd64"
    raise ValueError(name)


def verify(path, digest):
    def open_artifact(filename, flags):
        return os.open(filename, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    with open(path, "rb", opener=open_artifact) as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"Unexpected file type or link count for {path.name}")
        if hashlib.file_digest(handle, "sha256").hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {path.name}")
        if stat.S_IMODE(info.st_mode) != 0o600:
            os.fchmod(handle.fileno(), 0o600)


def stage(name, digest):
    url = "https://grafana.com/api/" + source(name)
    target = Path("/artifacts") / name
    if target.exists():
        verify(target, digest)
        print("Verified", name, flush=True)
        return
    # Publish a complete inode without replacing any prior version.
    with tempfile.NamedTemporaryFile(dir=target.parent) as pending:
        with request.build_opener(GrafanaRedirect).open(url, timeout=60) as response:
            shutil.copyfileobj(response, pending)
        pending.flush()
        os.fsync(pending.fileno())
        verify(Path(pending.name), digest)
        os.link(pending.name, target)
    print("Imported", name, flush=True)


if __name__ == "__main__":
    for row in Path("/input/grafana.sha256").read_text().splitlines():
        checksum, filename = row.split()
        stage(filename, checksum)
