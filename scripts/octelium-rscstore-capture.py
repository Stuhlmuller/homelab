#!/usr/bin/env python3
"""Validate and prove retrieval of archived Octelium resource-store data."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile

CAPTURE_ID_RE = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{64}")
ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "octelium"
CLAIM = "octelium-rscstore"
NODES = {"acer": "10.1.0.199", "zimaboard-0": "10.1.0.200",
         "zimaboard-1": "10.1.0.201", "zimaboard-2": "10.1.0.202"}
PARTS = ("rscstore.part01", "rscstore.part02")
MAX_ARCHIVE = 10 * 1024**3
MAX_OBJECT = 5 * 1024**3
CHUNK = 1024 * 1024
UID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")


class ScratchFailure(ValueError):
    pass


def require(condition, message, error=ValueError):
    if not condition:
        raise error(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def write_new(path, data):
    with path.open("xb") as stream:
        os.chmod(path, 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def private_parent(path):
    require(path.is_absolute(), "destination must be absolute", ScratchFailure)
    require(not any(parent.is_symlink() for parent in (path, *path.parents)),
            "destination must not contain symlinks", ScratchFailure)
    path = path.resolve(strict=True)
    info = path.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700,
            "destination must be an owned mode-0700 directory", ScratchFailure)
    require(not any((parent / ".git").exists() for parent in (path, *path.parents)),
            "destination must be outside Git", ScratchFailure)
    temp_roots = (Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"), Path("/tmp"))
    require(not any(path == root or root in path.parents for root in temp_roots),
            "destination must be durable, not temporary", ScratchFailure)
    require(local_mount(path), "destination must be on local off-NAS storage", ScratchFailure)
    return path


def local_mount(path):
    """Reject NFS/SMB and ephemeral mounts; the operator still owns durability."""
    mounts = []
    for line in subprocess.check_output(["mount"], text=True).splitlines():
        match = re.fullmatch(r"(.+) on (.+) type ([^ ]+) \(.*\)", line)
        if match:
            source, target, kind = match.groups()
        else:
            match = re.fullmatch(r"(.+) on (.+) \(([^,)]+)(?:,.*)?\)", line)
            if not match:
                continue
            source, target, kind = match.groups()
        mount_path = Path(target.replace(r"\040", " ")).resolve()
        if path == mount_path or mount_path in path.parents:
            mounts.append((len(mount_path.parts), source, kind.lower()))
    require(mounts, "destination mount could not be identified", ScratchFailure)
    _, source, kind = max(mounts)
    disallowed = ("nfs", "smb", "cifs", "afp", "fuse", "tmpfs", "ramfs", "overlay", "autofs", "devfs")
    return not kind.startswith(disallowed) and "10.1.0.2" not in source


class PartsReader:
    def __init__(self, directory):
        self.stack = ExitStack()
        self.files = [self.stack.enter_context((directory / name).open("rb")) for name in PARTS]
        self.index = 0

    def read(self, size=-1):
        if size < 0:
            size = CHUNK
        result = bytearray()
        while len(result) < size and self.index < len(self.files):
            chunk = self.files[self.index].read(size - len(result))
            if chunk:
                result.extend(chunk)
            else:
                self.index += 1
        return bytes(result)

    def close(self):
        self.stack.close()


def hash_parts(directory):
    digest, total = hashlib.sha256(), 0
    for name in PARTS:
        path = directory / name
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and 0 < info.st_size <= MAX_OBJECT, "invalid archive part")
        with path.open("rb") as stream:
            while chunk := stream.read(CHUNK):
                digest.update(chunk)
                total += len(chunk)
    require(total <= MAX_ARCHIVE, "PVC archive exceeds publication size")
    require(total % 512 == 0, "PVC tar blocks are incomplete")
    with (directory / PARTS[-1]).open("rb") as last:
        last.seek(-1024, os.SEEK_END)
        require(last.read(1024) == bytes(1024), "PVC tar trailer is incomplete")
    return {"bytes": total, "sha256": digest.hexdigest()}


def inspect_archive(directory, restore=None):
    seen, tree = set(), hashlib.sha256()
    files, bytes_total = 0, 0
    recovery_artifacts = {}
    reader = PartsReader(directory)
    try:
        with tarfile.open(fileobj=reader, mode="r|") as archive:
            for member in archive:
                name = member.name
                path = PurePosixPath(name)
                require(name == "." or name.startswith("./"), "archive path is not rooted at PVC")
                require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
                        "unsafe archive path")
                relative = str(path)
                require(relative not in seen, "duplicate archive path")
                seen.add(relative)
                require(member.isdir() or member.isfile(), "PVC has unsupported file type")
                target = restore.joinpath(*path.parts) if restore else None
                if member.isdir():
                    if target:
                        target.mkdir(mode=0o700, parents=True, exist_ok=True)
                    tree.update(canonical([relative, "directory", member.mode]))
                    continue
                files += 1
                bytes_total += member.size
                source = archive.extractfile(member)
                require(source is not None, "archive member cannot be read")
                digest = hashlib.sha256()
                if target:
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    output_file = target.open("xb")
                    os.chmod(target, 0o600)
                else:
                    output_file = None
                try:
                    while chunk := source.read(CHUNK):
                        digest.update(chunk)
                        if output_file:
                            output_file.write(chunk)
                    if output_file:
                        output_file.flush()
                        os.fsync(output_file.fileno())
                finally:
                    if output_file:
                        output_file.close()
                if target:
                    with target.open("rb") as reopened:
                        require(hashlib.file_digest(reopened, "sha256").hexdigest() == digest.hexdigest(),
                                "isolated extracted file differs from archive")
                if path.name.startswith("store.db.wal") or path.name.startswith(
                        ".homelab-rscstore-wal-recovery"):
                    recovery_artifacts[relative] = digest.hexdigest()
                tree.update(canonical([relative, "file", member.mode, member.size, digest.hexdigest()]))
        require(files > 0, "PVC archive contains no regular files")
        require("store.db" in seen, "PVC archive lacks the resource-store database")
        return {"file_count": files, "file_bytes": bytes_total,
                "tree_sha256": tree.hexdigest(),
                "recovery_artifacts": dict(sorted(recovery_artifacts.items()))}
    finally:
        reader.close()


def validate_bundle(directory, record=None):
    if record is None:
        record = json.loads((directory / "capture.json").read_text())
    require(record.get("format") == 1 and record.get("capture_method") == "complete-pvc-tar-v1"
            and re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", record.get("captured_at", ""))
            and record.get("writers_fenced") is True
            and re.fullmatch(r"[0-9a-f]{40}", record.get("approved_fence_reference", "")),
            "invalid stopped-writer capture receipt")
    source = record.get("source", {})
    require(source.get("namespace") == NAMESPACE and source.get("pvc_name") == CLAIM
            and all(UID.fullmatch(source.get(key, "")) for key in
                    ("pvc_uid", "pv_uid", "deployment_uid", "inspector_uid"))
            and isinstance(source.get("pv_name"), str) and source["pv_name"],
            "invalid source identity receipt")
    require(isinstance(source.get("node_boot_ids"), dict)
            and set(source["node_boot_ids"]) == set(NODES)
            and all(UID.fullmatch(value or "") for value in source["node_boot_ids"].values()),
            "invalid runtime fence receipt")
    archive = record.get("archive", {})
    require(archive.get("parts") == list(PARTS)
            and type(archive.get("bytes")) is int and 0 < archive["bytes"] <= MAX_ARCHIVE
            and all(SHA.fullmatch(archive.get(key, "")) for key in
                    ("before_sha256", "sha256", "after_sha256"))
            and archive["before_sha256"] == archive["sha256"] == archive["after_sha256"],
            "PVC changed across capture")
    require(hash_parts(directory) == {"bytes": archive["bytes"], "sha256": archive["sha256"]},
            "archive parts differ from source receipt")
    inspection = inspect_archive(directory)
    require(inspection == record.get("inspection"), "archive tree differs from source receipt")
    return record


def prove_retrieval(workspace, identifier, proof, aws_cli, profile):
    """Only publisher-verified, freshly downloaded S3 versions can get proof."""
    workspace = private_parent(workspace)
    require(CAPTURE_ID_RE.fullmatch(identifier or ""),
            "exact published backup ID required")
    require(proof.is_absolute() and private_parent(proof.parent) == workspace
            and not proof.exists(),
            "new proof directory must be inside the private workspace")
    require(aws_cli.is_absolute(), "AWS CLI path must be absolute")
    command = [sys.executable, "-I", str(ROOT / "scripts/application-backup.py"), "retrieve",
               "--app", "octelium-rscstore", "--workspace", str(workspace), "--id", identifier,
               "--profile", profile, "--aws-cli", str(aws_cli)]
    name = subprocess.check_output(command, text=True, timeout=7200,
                                   stderr=subprocess.DEVNULL).strip()
    require(re.fullmatch(r"retrieval-[A-Za-z0-9_-]+", name),
            "publisher returned an invalid retrieval directory")
    prove_downloaded_bundle(workspace / name, proof, identifier)


def prove_downloaded_bundle(retrieval, proof, expected_id):
    require(retrieval.is_absolute() and proof.is_absolute(), "private paths must be absolute")
    require(not retrieval.is_symlink(), "retrieval must not be a symlink")
    retrieval = retrieval.resolve(strict=True)
    private_parent(retrieval.parent)
    private_parent(proof.parent)
    info = retrieval.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700,
            "retrieval must be an owned mode-0700 directory")
    require(not proof.exists(), "proof directory already exists")
    marker = json.loads((retrieval / "complete.json").read_text())
    receipt = json.loads((retrieval / "retrieval.json").read_text())
    identifier = receipt.get("id", "")
    require(identifier == expected_id and marker.get("app") == "octelium-rscstore"
            and CAPTURE_ID_RE.fullmatch(identifier)
            and marker.get("captured_at") == identifier[:16]
            and isinstance(receipt.get("marker_version"), str)
            and receipt["marker_version"] not in ("", "null"),
            "retrieval is not versioned rscstore data")
    objects = marker.get("objects", {})
    require(set(objects) == {*PARTS, "capture.json"}, "retrieval has incomplete object set")
    for name, item in objects.items():
        require(isinstance(item.get("version_id"), str) and item["version_id"] not in ("", "null"),
                "retrieval object has no version")
        with (retrieval / name).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(item["digest"] == {"bytes": (retrieval / name).stat().st_size, "sha256": digest},
                "retrieved object differs from versioned marker")
    record = validate_bundle(retrieval)
    proof.mkdir(mode=0o700)
    restored = proof / "restored"
    restored.mkdir(mode=0o700)
    inspection = inspect_archive(retrieval, restored)
    require(inspection == record["inspection"], "isolated archive extraction differs")
    restored_files = 0
    for path in restored.rglob("*"):
        require(path.is_file() or path.is_dir(), "isolated extraction contains special file")
        if path.is_file():
            restored_files += 1
    require(restored_files == inspection["file_count"], "isolated extraction is incomplete")
    write_new(proof / "proof.json", canonical({
        "format": 1, "capture_id": identifier,
        "marker_version": receipt["marker_version"],
        "object_versions": {name: item["version_id"] for name, item in objects.items()},
        "archive_sha256": record["archive"]["sha256"],
        "inspection": inspection, "proof": "isolated-file-extraction-only",
    }))
    fsync_directory(proof)
    fsync_directory(proof.parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    proof_command = commands.add_parser("prove-retrieval")
    proof_command.add_argument("--workspace", type=Path, required=True)
    proof_command.add_argument("--id", required=True)
    proof_command.add_argument("--proof", type=Path, required=True)
    proof_command.add_argument("--aws-cli", type=Path, required=True)
    proof_command.add_argument("--profile", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        prove_retrieval(args.workspace, args.id, args.proof, args.aws_cli, args.profile)
        print("Versioned archive extraction proof complete; DuckDB reopen remains unverified.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, tarfile.TarError,
            subprocess.SubprocessError):
        print("Rscstore archive proof failed. Retain private scratch.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
