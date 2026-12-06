#!/usr/bin/env python3
"""Require a fresh isolated Deluge rehearsal before switching the config claim."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import sys


VALUES = "clusters/homelab/apps/deluge/values.yaml"
LAUNCHER = Path(VALUES).with_name("run-qnap-deluge.sh")
TARGET = "deluge-config-qnap"
REHEARSAL = "deluge-config-restore-verification"
RECIPE = "deluge-restore-verification"


class CutoverUnqualified(ValueError):
    """A fixed diagnostic safe for the public workflow log."""


def timestamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def restore_passed(cron, jobs, backup, app_image, now):
    scheduled = cron["status"].get("lastScheduleTime")
    backup_done = backup["status"].get("lastSuccessfulTime")
    if cron["spec"].get("suspend") or not scheduled or not backup_done:
        return False
    scheduled = timestamp(scheduled)
    backup_done = timestamp(backup_done)
    for job in jobs:
        meta, status = job["metadata"], job["status"]
        annotation = meta.get("annotations", {}).get("batch.kubernetes.io/cronjob-scheduled-timestamp")
        if not annotation or timestamp(annotation) != scheduled:
            continue
        if not any(ref.get("controller") is True and ref.get("kind") == "CronJob"
                   and ref.get("uid") == cron["metadata"]["uid"] for ref in meta.get("ownerReferences", [])):
            continue
        if not any(item.get("type") == "Complete" and item.get("status") == "True"
                   for item in status.get("conditions", [])):
            continue
        if not now - timedelta(hours=24) <= backup_done <= scheduled <= timestamp(status["completionTime"]) <= now:
            continue
        pod = job["spec"]["template"]["spec"]
        inits = pod["initContainers"]
        volumes = pod["volumes"]
        if ([container["name"] for container in inits] == ["isolate-network", "restore-archive", "deluge"]
                and inits[2]["image"] == app_image and inits[2].get("restartPolicy") == "Always"
                and "/rehearsal/run-qnap-deluge.sh" in " ".join(inits[2]["command"])
                and pod["automountServiceAccountToken"] is False and not pod.get("hostNetwork")
                and any(v.get("configMap", {}).get("name") == RECIPE for v in volumes)
                and [v["persistentVolumeClaim"] for v in volumes if "persistentVolumeClaim" in v] == [
                    {"claimName": "deluge-config", "readOnly": True}, {"claimName": "deluge-restore-scratch"}
                ]):
            return True
    return False


def command(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True, timeout=25).stdout


def kube(*args):
    return json.loads(command("kubectl", "--request-timeout=15s", "-n", "media", "get", *args, "-o", "json"))


def check():
    live = kube("deployment", "deluge")
    pod = live["spec"]["template"]["spec"]
    app = next(c for c in pod["containers"] if c["name"] == "app")
    config_mount = next(v["name"] for v in app["volumeMounts"] if v["mountPath"] == "/config")
    active_claim = next(v["persistentVolumeClaim"]["claimName"] for v in pod["volumes"] if v["name"] == config_mount)
    if active_claim == TARGET:
        return "Deluge already uses its QNAP config claim."
    if (active_claim != "deluge-config-local" or live["status"].get("readyReplicas") != 1
            or live["spec"]["replicas"] != 1 or live["spec"]["strategy"]["type"] != "Recreate"):
        raise CutoverUnqualified("The original Deluge writer is not ready with the Recreate strategy.")
    claim = kube("pvc", TARGET)
    if claim["status"]["phase"] != "Bound" or claim["spec"]["storageClassName"] != "nfs-default":
        raise CutoverUnqualified("The Deluge target is not bound to nfs-default.")
    volume = kube("pv", claim["spec"]["volumeName"])["spec"]
    if volume["claimRef"]["uid"] != claim["metadata"]["uid"] or volume.get("nfs", {}).get("server") != "10.1.0.2":
        raise CutoverUnqualified("The Deluge target volume does not match its QNAP claim.")
    if kube("configmap", RECIPE)["data"][LAUNCHER.name] != LAUNCHER.read_text():
        raise CutoverUnqualified("The rehearsal launcher differs from the reviewed Deluge launcher.")
    cron = kube("cronjob", REHEARSAL)
    backup = kube("cronjob", "deluge-config-backup")
    jobs = kube("job", "-l", f"app.kubernetes.io/name={REHEARSAL}")["items"]
    if not restore_passed(cron, jobs, backup, app["image"], datetime.now(timezone.utc)):
        raise CutoverUnqualified(
            "Deluge needs a successful scheduled QNAP rehearsal after the latest backup and within 24 hours.")
    return "Deluge passed its scheduled QNAP rehearsal after the latest backup."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", required=True)
    args = parser.parse_args()
    try:
        diff = command("git", "diff", "--unified=0", f"{args.base_ref}...HEAD", "--", VALUES)
        if not re.search(r"^\+\s+existingClaim: deluge-config-qnap$", diff, re.MULTILINE):
            print("Deluge config claim transition not requested.")
            return 0
        print(check())
        return 0
    except CutoverUnqualified as error:
        print(f"::error::Deluge cutover check: {error}", file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError, AttributeError, KeyError, StopIteration, TypeError, ValueError):
        print("::error::Deluge cutover evidence unavailable.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
