#!/usr/bin/env python3
"""Require a restored checkpoint of the exact PR base for AFFiNE or n8n image migrations."""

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
N8N_VALUES = "clusters/homelab/apps/n8n/values.yaml"
N8N_WORKFLOW = ".github/workflows/n8n-paired-checkpoint.yml"
N8N_ANNOTATION = "homelab.stuhlmuller.dev/n8n-checkpoint-run"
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


def check_run(result, jobs, sha, now, *, workflow=WORKFLOW, job_name="checkpoint",
              receipt_step="Publish Recovery Locator"):
    expected = {"head_sha": sha, "head_branch": "main", "path": workflow, "event": "workflow_dispatch",
                "status": "completed", "conclusion": "success"}
    if any(result.get(k) != v for k, v in expected.items()):
        raise ValueError("checkpoint is not a successful protected dispatch at the exact base SHA")
    created = datetime.fromisoformat(result["created_at"].replace("Z", "+00:00"))
    if not timedelta() <= now - created <= timedelta(hours=30):
        raise ValueError("checkpoint is stale or future-dated")
    completed = [j for j in jobs if j["name"] == job_name and j.get("conclusion") == "success"]
    if len(completed) != 1 or not any(s["name"] == receipt_step and s.get("conclusion") == "success"
                                      for s in completed[0]["steps"]):
        raise ValueError("checkpoint job lacks its successful final recovery receipt")


def affine_receipt(sha):
    # Compare the checked-out test merge with its actual base. A source-only
    # change, the initial fence, or rollback to the same images needs no receipt.
    if not run("git", "diff", "--name-only", sha, "HEAD", "--", APP).strip():
        return None
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "base.tar"
        subprocess.run(["git", "archive", "-o", str(archive), sha, "--", APP], check=True)
        with tarfile.open(archive, "r:") as tar:
            tar.extractall(tmp, filter="data")
        number = require_receipt(deployment(Path(tmp) / APP), deployment(Path(APP)))
    return number


def n8n_receipt(base_values, candidate_values):
    old = base_values["controllers"]["n8n"]
    new = candidate_values["controllers"]["n8n"]
    if new["containers"]["app"]["image"] == old["containers"]["app"]["image"]:
        return None
    annotation = new.get("annotations", {}).get(N8N_ANNOTATION, "")
    if not re.fullmatch("[1-9][0-9]{0,19}", str(annotation)):
        raise ValueError("n8n image change needs its restore-verified paired checkpoint run ID")
    return str(annotation)


def verify(number, sha, **contract):
    endpoint = f"repos/Stuhlmuller/homelab/actions/runs/{number}"
    receipt = json.loads(run("gh", "api", endpoint))
    attempt = int(receipt["run_attempt"])
    jobs = json.loads(run("gh", "api", f"{endpoint}/attempts/{attempt}/jobs?per_page=100"))
    check_run(receipt, jobs["jobs"], sha, datetime.now(timezone.utc), **contract)
    print(f"Verified paired checkpoint run {number} for {sha}")


def main(sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid PR base revision")
    number = affine_receipt(sha)
    if number:
        verify(number, sha)
    if run("git", "diff", "--name-only", sha, "HEAD", "--", N8N_VALUES).strip():
        base = run("git", "show", f"{sha}:{N8N_VALUES}")
        old = json.loads(run("yq", "-o=json", ".", input=base))
        new = json.loads(run("yq", "-o=json", ".", N8N_VALUES))
        number = n8n_receipt(old, new)
        if number:
            verify(number, sha, workflow=N8N_WORKFLOW, job_name="Protected n8n Paired Checkpoint",
                   receipt_step="Publish Sanitized Paired Receipt")


if __name__ == "__main__":
    main(sys.argv[1])
