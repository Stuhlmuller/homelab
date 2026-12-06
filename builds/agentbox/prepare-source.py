#!/usr/bin/env python3
"""Download and unpack the reviewed public AgentBox provider source."""

import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

REPOSITORY = "https://github.com/SilverC/agentbox-provider-k8s"
ARCHIVE_BASE = "https://codeload.github.com/SilverC/agentbox-provider-k8s/tar.gz/"
MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_SOURCE_BYTES = 64 * 1024 * 1024


def read_contract():
    contract = json.loads(Path(__file__).with_name("source.json").read_text())
    if (set(contract) != {"repository", "revision", "archive_url", "archive_sha256", "license"}
            or contract["repository"] != REPOSITORY
            or not re.fullmatch(r"[0-9a-f]{40}", contract["revision"])
            or contract["archive_url"] != ARCHIVE_BASE + contract["revision"]
            or not re.fullmatch(r"[0-9a-f]{64}", contract["archive_sha256"])
            or contract["license"] != "GPL-3.0-only"):
        raise ValueError("invalid pinned AgentBox source contract")
    return contract


def extract_source(archive, destination, revision):
    expected_root = "agentbox-provider-k8s-" + revision
    with tarfile.open(archive, "r:gz") as source:
        members = []
        names = set()
        total_size = 0
        for member in source:
            path = PurePosixPath(member.name)
            if (not path.parts or path.parts[0] != expected_root or path.is_absolute()
                    or ".." in path.parts or "\\" in member.name
                    or not (member.isfile() or member.isdir()) or path in names):
                raise ValueError("unsafe or duplicate AgentBox source archive entry")
            names.add(path)
            total_size += member.size
            members.append(member)
            if len(members) > 2048 or total_size > MAX_SOURCE_BYTES:
                raise ValueError("AgentBox source archive exceeds extraction limits")
        required = {"LICENSE", ".dockerignore", "runtime/Dockerfile",
                    "scripts/check-build-context.sh"}
        files = {str(PurePosixPath(member.name).relative_to(expected_root))
                 for member in members if member.isfile()}
        if not required <= files:
            raise ValueError("AgentBox source lacks its runtime build contract")
        source.extractall(destination, members=members, filter="data")
    (destination / expected_root).rename(destination / "source")


def prepare(destination):
    contract = read_contract()
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("build context must be empty")
    with tempfile.TemporaryDirectory(prefix="agentbox-source-") as temporary:
        archive = Path(temporary) / "source.tar.gz"
        # Ignore curl's user configuration: this public fetch needs no credential.
        subprocess.run([
            "curl", "--disable", "--fail", "--silent", "--show-error",
            "--proto", "=https", "--connect-timeout", "15", "--max-time", "120",
            "--max-filesize", str(MAX_ARCHIVE_BYTES), "--output", str(archive),
            contract["archive_url"],
        ], check=True, timeout=130)
        if archive.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("AgentBox source download exceeds size limit")
        if hashlib.sha256(archive.read_bytes()).hexdigest() != contract["archive_sha256"]:
            raise ValueError("AgentBox source archive SHA-256 mismatch")
        extract_source(archive, destination, contract["revision"])
    return contract["revision"]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: prepare-source.py EMPTY_BUILD_CONTEXT")
    print(prepare(Path(sys.argv[1]).resolve()))
