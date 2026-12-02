#!/usr/bin/env python3
"""Verify the protected backup preflight before a PR stops the Octelium writer."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
APP = "clusters/homelab/apps/octelium-enterprise"
WORKFLOW = ".github/workflows/octelium-rscstore-backup.yml"
RECEIPT = runpy.run_path(str(Path(__file__).with_name("octelium-rscstore-backup-receipt.py")))
BACKUP = RECEIPT["backup"]
CAPTURE = BACKUP.RSC
PLATFORM = runpy.run_path(str(ROOT / "scripts/platform-maintenance.py"))
# Keep aligned with the backup workflow's compatibility check, exercised in the release test.
INPUTS = (
    WORKFLOW, "flake.nix", "flake.lock", "scripts/octelium-rscstore-capture.py",
    "scripts/application-backup.py", "scripts/etcd-offsite-backup.py", "scripts/talos-etcd-backup.py",
    "scripts/ci/octelium-rscstore-backup.sh", "scripts/ci/octelium-rscstore-backup-receipt.py",
    "scripts/ci/install-kubeconfig.sh", "scripts/ci/install-octelium-client.sh",
    "IaC/application-backup-storage.hcl", "IaC/homelab/us-west-2/operator/application-backup-storage.hcl",
    f"{APP}/capture-stage/inspector.yaml", f"{APP}/capture-stage/inspector-networkpolicy.yaml",
    "IaC/terragrunt-catalog/modules/aws-octelium-rscstore-backup",
)


def replicas(app):
    manifest = subprocess.check_output(["kubectl", "kustomize", str(app)], stderr=subprocess.DEVNULL)
    query = ('select(.apiVersion == "apps/v1" and .kind == "Deployment" and .metadata.namespace == "octelium"'
             ' and .metadata.name == "octeliumee-rscstore") | .spec.replicas')
    value = subprocess.check_output(["yq", "ea", "-r", query, "-"], input=manifest).decode().strip()
    if not re.fullmatch(r"0|[1-9][0-9]*|null", value):
        raise ValueError("Resource-store writer absent or ambiguous")
    return 1 if value == "null" else int(value)


def activating(base, workspace):
    paths = subprocess.check_output(["git", "diff", "--name-only", base, "HEAD", "--", APP], text=True)
    if not any(not path.endswith(".md") for path in paths.splitlines()):
        return False
    if replicas(ROOT / APP) != 0:
        return False
    archive = workspace / "base.tar"
    subprocess.run(["git", "archive", "--format=tar", f"--output={archive}", base, "--", APP], check=True)
    with tarfile.open(archive) as bundle:
        bundle.extractall(workspace / "base", filter="data")
    return replicas(workspace / "base" / APP) != 0


def successful_preflight(runs, now):
    for run in runs:
        sha = run.get("head_sha", "")
        if (run.get("head_branch") != "main" or run.get("event") != "workflow_dispatch"
                or run.get("status") != "completed" or run.get("conclusion") != "success"
                or run.get("path") != WORKFLOW or not re.fullmatch(r"[a-f0-9]{40}", sha)
                or run.get("display_title") != "Octelium rscstore preflight @ " + sha):
            continue
        completed = datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00"))
        if 0 <= (now - completed).total_seconds() <= RECEIPT["MAX_PREFLIGHT_AGE"]:
            return str(run["id"]), sha
    raise ValueError("No fresh successful protected resource-store preflight")


def verify_storage(receipt):
    context = CAPTURE.ACTIONS_CONTEXT
    read = CAPTURE.json_output
    prefix = ("kubectl", "--context", context, "-n", CAPTURE.NAMESPACE, "get")
    deployment = read(*prefix, "deployment", CAPTURE.DEPLOYMENT, "-o", "json")
    claim = read(*prefix, "pvc", CAPTURE.CLAIM, "-o", "json")
    volume = read("kubectl", "--context", context, "get", "pv", claim["spec"]["volumeName"], "-o", "json")
    inventory = read("kubectl", "--context", context, "get", "--raw",
                     f"/api/v1/namespaces/{CAPTURE.NAMESPACE}/pods")
    if (inventory.get("kind") != "PodList" or not inventory["metadata"].get("resourceVersion")
            or inventory["metadata"].get("continue")):
        raise ValueError("Incomplete Pod inventory")
    pods = inventory["items"]
    writer = CAPTURE.writer_guard(context, deployment, pods)
    CAPTURE.inspector_guard(deployment, claim, volume, pods, receipt["pvc_uid"], receipt["pv_uid"], writer=writer)


def check(base, workspace):
    if not activating(base, workspace):
        return
    url = ("https://api.github.com/repos/Stuhlmuller/homelab/actions/workflows/"
           "octelium-rscstore-backup.yml/runs?branch=main&event=workflow_dispatch&status=success&per_page=100")
    with urlopen(url, timeout=20) as response:
        run, sha = successful_preflight(json.load(response)["workflow_runs"], datetime.now(timezone.utc))
    subprocess.run(["git", "merge-base", "--is-ancestor", sha, base], check=True)
    subprocess.run(["git", "diff", "--quiet", sha, "HEAD", "--", *INPUTS], check=True)
    # The PR plan has its existing ambient read credentials; it does not assume the backup publisher role.
    store = PLATFORM["DurableReceipts"](BACKUP.target())
    RECEIPT["verify_preflight"](store, workspace, run, sha)
    verify_storage(RECEIPT["read_private_json"](workspace / "authorized-preflight.json"))
    print(f"Verified protected Octelium preflight run {run} and the current writer, inspector and storage binding.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", required=True)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as private:
            check(args.base_ref, Path(private))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as err:
        # Public output and GitHub annotations must exclude the private receipt and Kubernetes responses.
        print(f"Octelium writer-fence preflight blocked ({type(err).__name__}).", file=sys.stderr)
        sys.exit(1)
