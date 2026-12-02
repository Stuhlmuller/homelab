#!/usr/bin/env python3
"""Capture a stopped AFFiNE instance and prove restoration on an isolated runner."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from datetime import datetime, timezone


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("publication", HERE.parent / "application-backup.py")
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
READER = "affine-checkpoint-reader"
POSTGRES = "affine-postgres-0"
CLAIMS = {"affine-storage", "affine-config", "data-affine-postgres-0"}
PG_DIGEST = "sha256:16e62164a405447dca191079a924ee5b8a9dbf04fe53128701ffbea857b37782"
PG_IMAGE = "docker.io/pgvector/pgvector@" + PG_DIGEST
MAX_BYTES = publication.MAX_SET_BYTES["affine"]


def require(value, message):
    if not value:
        raise ValueError(message)


def output(*args):
    return subprocess.check_output(args, timeout=60)


def kube(kind, name=None, namespace="affine"):
    cmd = ["kubectl", "--request-timeout=30s"]
    if namespace:
        cmd += ["-n", namespace]
    return json.loads(output(*cmd, "get", kind, *([name] if name else []), "-o", "json"))


def check_writer_fence(deployment, pods, jobs, cronjobs):
    spec, status = deployment["spec"], deployment["status"]
    require(spec["replicas"] == 0 and status.get("replicas", 0) == 0
            and status.get("readyReplicas", 0) == 0
            and status["observedGeneration"] == deployment["metadata"]["generation"],
            "AFFiNE writer fence has not reconciled")
    require(not any(j.get("status", {}).get("active", 0) for j in jobs)
            and not any(not j["spec"].get("suspend", False) for j in cronjobs),
            "active Job or CronJob in AFFiNE namespace")
    names = {p["metadata"]["name"] for p in pods}
    require(names == {READER, POSTGRES, "affine-redis-0"}, "unexpected or absent AFFiNE Pod")
    for p in pods:
        require(not p["metadata"].get("deletionTimestamp") and p["status"]["phase"] == "Running",
                "unstable Pod in AFFiNE namespace")
        if p["metadata"]["name"] != READER:
            continue
        require(any(c["name"] == "reader" and c["ready"] for c in p["status"]["containerStatuses"]),
                "checkpoint reader is not ready")
        ps = p["spec"]
        require(ps.get("automountServiceAccountToken") is False
                and not ps.get("initContainers") and not ps.get("ephemeralContainers")
                and len(ps["containers"]) == 1, "unexpected reader configuration")
        container = ps["containers"][0]
        require(container["name"] == "reader" and container["image"] ==
                "harbor.stinkyboi.com/mirror/docker.io/library/busybox:1.38.0@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e",
                "unexpected reader image")
        require({(v["name"], v["persistentVolumeClaim"]["claimName"],
                  v["persistentVolumeClaim"]["readOnly"]) for v in ps["volumes"]}
                == {("blobs", "affine-storage", True), ("config", "affine-config", True)}
                and {(m["name"], m["mountPath"], m["readOnly"]) for m in container["volumeMounts"]}
                == {("blobs", "/source/blobs", True), ("config", "/source/config", True)},
                "unexpected reader mounts")


def listed(kind):
    prefix = "/api/v1" if kind == "pods" else "/apis/batch/v1"
    value = json.loads(output("kubectl", "--request-timeout=30s", "get", "--raw",
                              f"{prefix}/namespaces/affine/{kind}?limit=500"))
    require(value["metadata"]["resourceVersion"] not in ("", "0")
            and not value["metadata"].get("continue"), "incomplete Kubernetes list")
    return value["items"]


def storage_bindings():
    claims = {}
    for name in sorted(CLAIMS):
        pvc = kube("pvc", name)
        uid = pvc["metadata"]["uid"]
        volume = pvc["spec"]["volumeName"]
        pv = kube("pv", volume, namespace=None)
        claim = pv["spec"]["claimRef"]
        require(not pvc["metadata"].get("deletionTimestamp") and not pv["metadata"].get("deletionTimestamp")
                and pvc["status"]["phase"] == pv["status"]["phase"] == "Bound"
                and pvc["spec"]["storageClassName"] == pv["spec"]["storageClassName"] == "nfs-default"
                and pv["spec"]["persistentVolumeReclaimPolicy"] == "Retain"
                and claim["name"] == name and claim["namespace"] == "affine" and claim["uid"] == uid
                and volume == "pvc-" + uid and pv["spec"]["nfs"]["server"] == "10.1.0.2"
                and pv["spec"]["nfs"]["path"] == f"/homelab/affine-{name}-{volume}",
                "unexpected storage binding")
        claims[name] = [uid, pv["metadata"]["uid"]]
    return claims


def fence(sha):
    subprocess.run(["bash", "scripts/ci/terragrunt-current-main.sh"], check=True)
    app = kube("application", "affine", "argocd")["status"]
    sync = app["sync"]
    revisions = sync.get("revisions") or [sync.get("revision")]
    require(revisions == [sha] and sync["status"] == "Synced" and app["health"]["status"] == "Healthy"
            and app["operationState"]["phase"] == "Succeeded",
            "AFFiNE has not reconciled the checkpoint revision")
    deployment = kube("deployment", "affine")
    pods = listed("pods")
    check_writer_fence(deployment, pods, listed("jobs"), listed("cronjobs"))
    postgres = next(p for p in pods if p["metadata"]["name"] == POSTGRES)
    require(any(s["name"] == "postgres" and s["ready"] for s in postgres["status"]["containerStatuses"])
            and any(c["name"] == "postgres" and c["image"].endswith("@" + PG_DIGEST)
                    for c in postgres["spec"]["containers"])
            and any(v.get("persistentVolumeClaim", {}).get("claimName") == "data-affine-postgres-0"
                    for v in postgres["spec"]["volumes"]), "unexpected PostgreSQL source")
    require(kube("externalsecret", "affine-secrets")["spec"]["target"]["deletionPolicy"] == "Retain",
            "external signing-key source is not retained")
    policy = kube("networkpolicy", READER)["spec"]
    require(policy["podSelector"] == {"matchLabels": {"app.kubernetes.io/name": READER}}
            and set(policy["policyTypes"]) == {"Ingress", "Egress"}
            and not policy.get("ingress") and not policy.get("egress"), "reader policy is missing")
    others = output("kubectl", "--request-timeout=30s", "-n", "affine", "exec", POSTGRES,
                    "-c", "postgres", "--", "psql", "-XAt", "-w", "-U", "affine", "-d", "affine",
                    "-c", "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
                    "AND backend_type='client backend' AND pid<>pg_backend_pid()")
    require(others.strip() == b"0", "unexpected PostgreSQL client while AFFiNE is fenced")
    claims = storage_bindings()
    binding_hash = hashlib.sha256(publication.canonical(claims)).hexdigest()
    require(binding_hash == os.environ["EXPECTED_BINDINGS_SHA256"], "source bindings differ from inventory")
    return {"claims": claims, "pods": {p["metadata"]["name"]: p["metadata"]["uid"] for p in pods},
            "deployment_generation": deployment["metadata"]["generation"]}


def capture_file(path, pod, container, args):
    # Limit each stream before accepting runner disk usage; tar/pg_dump failures propagate.
    with path.open("xb") as out:
        subprocess.run(["prlimit", f"--fsize={MAX_BYTES}:{MAX_BYTES}", "--", "kubectl", "-n", "affine", "--request-timeout=15m", "exec", pod, "-c",
                        container, "--", *args], stdout=out, check=True, timeout=920)
    require(0 < path.stat().st_size <= MAX_BYTES, "capture is empty or too large")


def extract(archive_path, target):
    target.mkdir(mode=0o700)
    seen = set()
    total = 0
    with tarfile.open(archive_path, mode="r:") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in member.name
                    and path not in seen and len(seen) < 100_000 and (member.isdir() or member.isreg())
                    and not member.issparse(), "unsafe archive member")
            seen.add(path)
            dest = target.joinpath(*path.parts)
            total += member.size
            require(total <= MAX_BYTES, "archive exceeds restore budget")
            if member.isdir():
                dest.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with archive.extractfile(member) as source, dest.open("xb") as out:
                    shutil.copyfileobj(source, out)
                require(dest.stat().st_size == member.size, "archive member is incomplete")
    require(bool(seen), "archive has no root")


def capture(root, sha):
    mark = fence(sha)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    source = root / stamp
    source.mkdir(mode=0o700)
    for file, args in [
        ("globals.sql", ["pg_dumpall", "--no-role-passwords", "--globals-only", "-w", "-U", "affine"]),
        ("affine.dump", ["pg_dump", "-Fc", "-w", "-U", "affine", "-d", "affine"]),
    ]:
        capture_file(source / file, POSTGRES, "postgres", args)
    for name in ("blobs", "config"):
        capture_file(source / (name + ".tar"), READER, "reader", ["tar", "-C", "/source/" + name, "-cf", "-", "."])
    require(fence(sha) == mark, "writer fence or source identity changed during capture")
    metadata = {"captured_at": stamp, "writers_fenced": True, "approved_fence_reference": sha, **mark}
    (source / "capture.json").write_bytes(publication.canonical(metadata))
    names = publication.CONTRACTS["affine"]
    (source / "SHA256SUMS").write_text("".join(
        f"{publication.OFFSITE.digest(source / n)['sha256']}  {n}\n" for n in names))
    return publication.prepare(source, root, "affine")


def verify_blob(root, record):
    workspace, key, size = record
    require(isinstance(workspace, str) and isinstance(key, str) and isinstance(size, int)
            and workspace not in ("", ".", "..") and "/" not in workspace
            and not PurePosixPath(key).is_absolute()
            and all(part not in ("", ".", "..") for part in key.split("/")),
            "invalid restored blob reference")
    file = root / "blobs" / workspace / key
    require(file.is_file() and file.stat().st_size == size, "missing or invalid workspace blob")


def restore(backup, root):
    for name in ("blobs", "config"):
        extract(backup / (name + ".tar"), root / name)
    container = output("docker", "run", "--detach", "--rm", "--network", "none",
                       "--memory", "3g", "--cpus", "2", "--pids-limit", "256",
                       "-e", "POSTGRES_USER=restore_admin", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
                       "--pull", "never", PG_IMAGE).decode().strip()
    require(re.fullmatch("[0-9a-f]{64}", container), "invalid isolated restore container")
    try:
        for _ in range(60):
            if subprocess.run(["docker", "exec", container, "pg_isready", "-h", "127.0.0.1", "-U", "restore_admin"],
                              timeout=5, stdout=subprocess.DEVNULL).returncode == 0:
                break
            time.sleep(1)
        else:
            raise ValueError("isolated restore database did not become ready")
        prefix = ["docker", "exec", "-i", container]
        for name, args in [
            ("globals.sql", ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "restore_admin", "-d", "postgres"]),
            ("affine.dump", ["pg_restore", "--create", "--exit-on-error", "-U", "restore_admin", "-d", "postgres"]),
        ]:
            with (backup / name).open("rb") as data:
                subprocess.run([*prefix, *args], stdin=data, check=True, timeout=900, stdout=subprocess.DEVNULL)
        result = output(*prefix, "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-U", "affine", "-d", "affine",
                        "-c", "SELECT EXISTS (SELECT 1 FROM workspaces) AND "
                        "EXISTS (SELECT 1 FROM pg_extension WHERE extname='vector')")
        require(result.strip() == b"t", "restored database lacks workspace or pgvector")
        query = ("SELECT json_build_array(workspace_id,key,size) FROM blobs "
                 "WHERE deleted_at IS NULL AND status='completed'")
        with tempfile.TemporaryFile(dir=root) as refs:
            subprocess.run([*prefix, "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-U", "affine",
                            "-d", "affine", "-c", query], stdout=refs, check=True, timeout=180)
            refs.seek(0)
            for row in refs:
                verify_blob(root / "blobs", json.loads(row))
    finally:
        subprocess.run(["docker", "rm", "-fv", container], check=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["inventory", "capture", "verify", "confirm"])
    parser.add_argument("workspace", type=Path, nargs="?")
    args = parser.parse_args()
    os.umask(0o077)
    if args.phase == "inventory":
        print(hashlib.sha256(publication.canonical(storage_bindings())).hexdigest())
        return
    require(args.workspace is not None, "private workspace is required")
    sha = os.environ["GITHUB_SHA"]
    require(re.fullmatch("[0-9a-f]{40}", sha) and os.environ["EXPECTED_SHA"] == sha
            and os.environ["GITHUB_WORKFLOW_SHA"] == sha and os.environ["GITHUB_ACTIONS"] == "true"
            and os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch"
            and os.environ["GITHUB_WORKFLOW_REF"] ==
            "Stuhlmuller/homelab/.github/workflows/affine-paired-checkpoint.yml@refs/heads/main",
            "unexpected dispatch identity")
    subprocess.run(["bash", "scripts/ci/terragrunt-current-main.sh"], check=True)
    if args.phase == "capture":
        root = args.workspace
        root.mkdir(mode=0o700)
        prepared = capture(root, sha)
        (root / "capture-id").write_text(prepared.name)
        return
    root = publication.OFFSITE.backup.private_directory(args.workspace)
    identifier = (root / "capture-id").read_text()
    require(publication.ID.fullmatch(identifier), "invalid capture id")
    source = root / identifier
    if args.phase == "confirm":
        saved = json.loads((source / "capture.json").read_text())
        require(all(saved[k] == value for k, value in fence(sha).items()),
                "fence or identity changed after restore")
        receipt = json.loads((root / "verified.json").read_text())
        require(receipt["id"] == identifier and receipt["sha"] == sha, "restore proof mismatch")
        print(f"Verified AFFiNE paired checkpoint {identifier} at {sha}; marker version {receipt['version']}")
        return
    subprocess.run(["docker", "pull", PG_IMAGE], check=True, timeout=600)
    aws = publication.OFFSITE.AWS(Path(shutil.which("aws")), "affine-checkpoint", publication.target())
    publication.publish(source, root, aws, create_only=True)
    retrieved = publication.retrieve("affine", identifier, root, aws)
    pub = json.loads((source / "publication.json").read_text())
    read = json.loads((retrieved / "retrieval.json").read_text())
    require(pub["marker_version"] == read["marker_version"], "completion marker version changed")
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        restore(retrieved, Path(scratch))
    subprocess.run(["bash", "scripts/ci/terragrunt-current-main.sh"], check=True)
    (root / "verified.json").write_bytes(publication.canonical(
        {"id": identifier, "sha": sha, "version": read["marker_version"]}))


if __name__ == "__main__":
    main()
