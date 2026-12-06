#!/usr/bin/env python3
"""Rehearse the reviewed database restore without syncing Mastodon clients."""
import json
from pathlib import Path
import runpy
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
RELEASE = runpy.run_path(str(ROOT / "scripts/ci/mastodon-release-check.py"))
CLIENTS = {"mastodon-web", "mastodon-sidekiq", "mastodon-streaming"}
APP = "clusters/homelab/apps/mastodon"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def command(*args, data=None):
    return subprocess.run(args, input=data, cwd=ROOT, text=True, capture_output=True,
                          check=True, timeout=680).stdout.strip()


def snapshot():
    read = RELEASE["read_json"]
    application = read("-n", "argocd", "get", "app", "mastodon")
    require(application["spec"]["syncPolicy"]["automated"]["enabled"] is False
            and not application.get("operation"), "Mastodon sync must be idle and manual.")
    clients = read("-n", "mastodon", "get", "deployments")["items"]
    require({d["metadata"]["name"] for d in clients} == CLIENTS and all(
        d["spec"]["replicas"] == 0 and not d["status"].get("replicas")
        and d["metadata"]["generation"] == d["status"]["observedGeneration"] for d in clients),
        "All three client Deployments must be stopped.")
    cron = read("-n", "mastodon", "get", "cronjob", "mastodon-backup")
    jobs = read("-n", "mastodon", "get", "jobs")["items"]
    backups = [j for j in jobs if any(o.get("controller") and o["kind"] == "CronJob"
               and o["uid"] == cron["metadata"]["uid"] for o in j["metadata"].get("ownerReferences", []))]
    require(backups and not cron["spec"]["suspend"], "Scheduled backup evidence missing.")
    backup = max(backups, key=lambda j: j["metadata"]["creationTimestamp"])
    require(RELEASE["completed_at"](backup, datetime.now(timezone.utc)), "Latest backup is stale or incomplete.")
    return backup, cron


def main():
    sha = command("git", "rev-parse", "HEAD")
    require(not command("git", "status", "--porcelain", "--untracked-files=all")
            and command("git", "ls-remote", "origin", "refs/heads/main").split()[0] == sha,
            "Use a clean checkout of protected main.")
    require(command("kubectl", "config", "current-context") == "admin@homelab", "Unexpected cluster context.")
    rendered = command("kubectl", "kustomize", APP)
    job_template = json.loads(command("yq", "eval", "-o=json",
        'select(.kind == "CronJob" and .metadata.name == "mastodon-restore-verification") | .spec.jobTemplate',
        "-", data=rendered))
    pod = job_template["spec"]["template"]["spec"]
    # The backup PVC is shared NFS. Only relax the historical restore hostname pin.
    if pod.get("nodeSelector", {}).get("kubernetes.io/hostname") == "acer":
        del pod["nodeSelector"]["kubernetes.io/hostname"]
    backup, cron = snapshot()
    job = {"apiVersion": "batch/v1", "kind": "Job", **job_template}
    job["metadata"].update(namespace="mastodon", generateName="mastodon-paused-restore-")
    job["spec"]["ttlSecondsAfterFinished"] = 86400
    encoded = json.dumps(job)
    create = ("kubectl", "-n", "mastodon", "create", "-f", "-")
    command(*create, "--dry-run=server", data=encoded)
    name = command(*create, "-o", "name", data=encoded)
    print(name, flush=True)
    command("kubectl", "-n", "mastodon", "wait", "--for=condition=Complete", "--timeout=650s", name)
    latest, current_cron = snapshot()
    require(latest["metadata"]["uid"] == backup["metadata"]["uid"]
            and current_cron["metadata"]["uid"] == cron["metadata"]["uid"], "Backup changed during restore.")
    restored = RELEASE["read_json"]("-n", "mastodon", "get", name)
    # Argo reconciliation is checked independently by the application release gate.
    errors = RELEASE["recovery_failures"](current_cron, [latest, restored], datetime.now(timezone.utc))
    require(not errors, "Fresh isolated restore evidence missing.")
    print(f"Verified {name} after {latest['metadata']['name']}. All three clients are paused.")


if __name__ == "__main__":
    main()
