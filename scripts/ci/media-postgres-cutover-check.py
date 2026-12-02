#!/usr/bin/env python3
"""Require a verified scheduled QNAP restore before changing the media database claim."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys


WRITER = "clusters/homelab/apps/media-postgres/statefulset.yaml"
NAMESPACE = "media"
STATEFULSET = "media-postgres-local"
TARGET = "media-postgres-qnap"
BACKUP_CLAIM = "data-media-postgres-0"
VERIFY = "media-postgres-restore-verification"


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def active_claim(statefulset):
    pod = statefulset["spec"]["template"]["spec"]
    postgres = next(container for container in pod["containers"] if container["name"] == "postgres")
    name = next(mount["name"] for mount in postgres["volumeMounts"]
                if mount["mountPath"] == "/var/lib/postgresql/data")
    return next(volume["persistentVolumeClaim"]["claimName"] for volume in pod["volumes"] if volume["name"] == name)


def qualified_restore(cron, jobs, backup, now):
    scheduled_at = cron["status"].get("lastScheduleTime")
    if cron["spec"].get("suspend") or not scheduled_at or not backup["status"].get("lastSuccessfulTime"):
        return False
    backup_completed = stamp(backup["status"]["lastSuccessfulTime"])
    scheduled = stamp(scheduled_at)
    for job in jobs:
        meta, status = job["metadata"], job["status"]
        job_schedule = meta.get("annotations", {}).get("batch.kubernetes.io/cronjob-scheduled-timestamp")
        if not job_schedule or stamp(job_schedule) != scheduled:
            continue
        if not any(owner.get("controller") is True and owner.get("kind") == "CronJob"
                   and owner.get("uid") == cron["metadata"]["uid"]
                   for owner in meta.get("ownerReferences", [])):
            continue
        if not any(c.get("type") == "Complete" and c.get("status") == "True"
                   for c in status.get("conditions", [])):
            continue
        completed = stamp(status["completionTime"])
        if not now - timedelta(hours=24) <= backup_completed <= scheduled <= completed <= now:
            continue
        pod = job["spec"]["template"]["spec"]
        claims = [v["persistentVolumeClaim"] for v in pod["volumes"] if "persistentVolumeClaim" in v]
        if (claims == [{"claimName": BACKUP_CLAIM, "readOnly": True}, {"claimName": TARGET}]
                and pod["automountServiceAccountToken"] is False
                and pod["containers"][0]["securityContext"]["seccompProfile"]["localhostProfile"]
                == "profiles/media-postgres-unix-only.json"):
            return True
    return False


def command(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=25, check=True).stdout


def kube(*args):
    return json.loads(command("kubectl", "--request-timeout=15s", "-n", NAMESPACE, "get", *args, "-o", "json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", required=True)
    args = parser.parse_args()
    try:
        paths = command("git", "diff", "--name-only", f"{args.base_ref}...HEAD", "--", WRITER)
        if not paths or f"claimName: {TARGET}" not in map(str.strip, Path(WRITER).read_text().splitlines()):
            print("Media PostgreSQL claim transition not requested.")
            return 0
        live = kube("statefulset", STATEFULSET)
        source = active_claim(live)
        if source == TARGET:
            print("Media PostgreSQL already uses its QNAP claim.")
            return 0
        if source != STATEFULSET or live["spec"]["replicas"] != 1 or live["status"].get("readyReplicas") != 1:
            print("::error::Media PostgreSQL source writer is not ready on its original claim.", file=sys.stderr)
            return 1
        claim = kube("pvc", TARGET)
        if claim["status"]["phase"] != "Bound" or claim["spec"]["storageClassName"] != "nfs-default":
            print("::error::Media PostgreSQL target claim is not bound to nfs-default.", file=sys.stderr)
            return 1
        volume = kube("pv", claim["spec"]["volumeName"])["spec"]
        if (volume["claimRef"]["uid"] != claim["metadata"]["uid"]
                or volume.get("nfs", {}).get("server") != "10.1.0.2"):
            print("::error::Media PostgreSQL target volume does not match the QNAP claim.", file=sys.stderr)
            return 1
        backup = kube("cronjob", "media-postgres-backup")
        if [v["persistentVolumeClaim"]["claimName"]
                for v in backup["spec"]["jobTemplate"]["spec"]["template"]["spec"]["volumes"]
                if "persistentVolumeClaim" in v] != [BACKUP_CLAIM]:
            print("::error::Media PostgreSQL backup still depends on the old database claim.", file=sys.stderr)
            return 1
        verifier = kube("cronjob", VERIFY)
        jobs = kube("jobs", "-l", f"app.kubernetes.io/name={VERIFY}")["items"]
        if qualified_restore(verifier, jobs, backup, datetime.now(timezone.utc)):
            print("Media PostgreSQL passed its scheduled QNAP restore after the latest backup.")
            return 0
        print("::error::Media PostgreSQL needs a successful scheduled restore on the QNAP target "
              "after the latest backup and within 24 hours.", file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError, AttributeError, KeyError, StopIteration, TypeError, ValueError):
        print("::error::Media PostgreSQL cutover evidence unavailable.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
