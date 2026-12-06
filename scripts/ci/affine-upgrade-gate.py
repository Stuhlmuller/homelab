#!/usr/bin/env python3
"""Bind both AFFiNE images to a successful checkpoint of the fenced PR base."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timedelta, timezone

APP = "clusters/homelab/apps/affine"
WORKFLOW = ".github/workflows/affine-paired-checkpoint.yml"
ANNOTATION = "homelab.stuhlmuller.dev/affine-checkpoint-run"


def run(*args, **kwargs):
    return subprocess.check_output(args, timeout=90, **kwargs)


def deployment(directory):
    manifest = run("kustomize", "build", str(directory))
    selector = 'select(.kind == "Deployment" and .metadata.name == "affine")'
    return json.loads(run("yq", "-o=json", "-I=0", selector, input=manifest))


def images(obj):
    pod = obj["spec"]["template"]["spec"]
    return [next(c["image"] for c in pod[kind] if c["name"] == name)
            for kind, name in (("initContainers", "migration"), ("containers", "affine"))]


def require_receipt(base, candidate):
    selected = images(candidate)
    if images(base) == selected:
        return None
    if selected[0] != selected[1]:
        raise ValueError("AFFiNE migration and serving images must agree")
    annotation = candidate["metadata"].get("annotations", {}).get(ANNOTATION, "")
    if base["spec"].get("replicas") != 0 or not re.fullmatch("[1-9][0-9]{0,19}", str(annotation)):
        raise ValueError("AFFiNE image change needs a fenced base and its protected checkpoint run ID")
    return str(annotation)


def check_run(result, jobs, sha, now):
    expected = {"head_sha": sha, "head_branch": "main", "path": WORKFLOW, "event": "workflow_dispatch",
                "status": "completed", "conclusion": "success"}
    if any(result.get(k) != v for k, v in expected.items()):
        raise ValueError("checkpoint is not a successful protected dispatch at the exact base SHA")
    created = datetime.fromisoformat(result["created_at"].replace("Z", "+00:00"))
    if not timedelta() <= now - created <= timedelta(hours=30):
        raise ValueError("checkpoint is stale or future-dated")
    completed = [j for j in jobs if j["name"] == "checkpoint" and j.get("conclusion") == "success"]
    if len(completed) != 1 or not any(s["name"] == "Publish Recovery Locator" and s.get("conclusion") == "success"
                                      for s in completed[0]["steps"]):
        raise ValueError("checkpoint job lacks its successful final recovery receipt")


def main(sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid PR base revision")
    # Compare the checked-out test merge with its actual base. A source-only
    # change, the initial fence, or rollback to the same images needs no receipt.
    if not run("git", "diff", "--name-only", sha, "HEAD", "--", APP).strip():
        return
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "base.tar"
        subprocess.run(["git", "archive", "-o", str(archive), sha, "--", APP], check=True)
        with tarfile.open(archive, "r:") as tar:
            tar.extractall(tmp, filter="data")
        number = require_receipt(deployment(Path(tmp) / APP), deployment(Path(APP)))
    if number is None:
        return
    endpoint = f"repos/Stuhlmuller/homelab/actions/runs/{number}"
    receipt = json.loads(run("gh", "api", endpoint))
    attempt = int(receipt["run_attempt"])
    jobs = json.loads(run("gh", "api", f"{endpoint}/attempts/{attempt}/jobs?per_page=100"))
    check_run(receipt, jobs["jobs"], sha, datetime.now(timezone.utc))
    print(f"Verified AFFiNE checkpoint run {number} for {sha}")


if __name__ == "__main__":
    main(sys.argv[1])
