"""Forward Argo completion events to DevLake and publish first-parent cohorts."""

import json
import re
import ssl
import subprocess
import time
import traceback
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from survival import analyze, survival_curve

REPO = "https://github.com/Stuhlmuller/homelab.git"
HOOK = "http://127.0.0.1:8080/plugins/webhook/connections"
AUTH = Path("/var/run/devlake")
WORK = Path("/tmp/history")


def post(url, body):
    request = Request(
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urlopen(request, timeout=15):
        pass


def deployment(event):
    msg = event["message"]
    finished = event.get("lastTimestamp") or event.get("eventTime")
    match = re.search(r"\b[0-9a-f]{40}\b", msg.split("failed")[0])
    result = (
        "SUCCESS" if event["type"] == "Normal" and "succeeded" in msg else "FAILURE"
    )
    dates = {"startedDate": finished, "finishedDate": finished, "result": result}
    return dict(
        dates,
        id=event["metadata"]["uid"] + "-" + str(event.get("count", 1)),
        name=event["involvedObject"]["name"],
        environment="PRODUCTION",
        deploymentCommits=[
            dict(
                dates,
                name=event["involvedObject"]["name"],
                repoUrl=REPO,
                commitSha=match[0] if match else "unknown",
            )
        ],
    )


def sync_events(seen):
    url = "https://kubernetes.default.svc/api/v1/namespaces/argocd/events"
    query = (
        "?fieldSelector=reason%3DOperationCompleted,involvedObject.kind%3DApplication"
    )
    request = Request(
        url + query, headers={"Authorization": "Bearer " + (AUTH / "token").read_text()}
    )
    with urlopen(
        request, context=ssl.create_default_context(cafile=AUTH / "ca.crt"), timeout=20
    ) as response:
        events = json.load(response)["items"]
    current = set()
    for event in events:
        if not event.get("message", "").lower().startswith("sync operation"):
            continue
        payload = deployment(event)
        current.add(payload["id"])
        if payload["id"] not in seen:
            post(HOOK + "/by-name/argocd/deployments", payload)
            seen.add(payload["id"])
    seen.intersection_update(current)


def publish(db):
    if not (WORK / "HEAD").exists():
        subprocess.run(["git", "init", "--bare", WORK], check=True)
    subprocess.run(
        ["git", "-C", WORK, "fetch", "--no-tags", REPO, "main"], timeout=300, check=True
    )
    now = int(time.time())
    cohorts = analyze(WORK, "FETCH_HEAD")
    with db.cursor() as cursor:
        cursor.execute("DELETE FROM reporting.cohorts")
        cursor.executemany(
            "INSERT INTO reporting.cohorts VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(*item.row(now), now) for item in cohorts],
        )
        cursor.execute("DELETE FROM reporting.survival")
        cursor.executemany(
            "INSERT INTO reporting.survival VALUES (%s,%s)",
            list(survival_curve(cohorts, now)),
        )
    db.commit()
    Path("/tmp/history-ok").touch()
    print(f"Published {len(cohorts)} revisions through {cohorts[-1].sha}", flush=True)


def connect():
    import pymysql

    return pymysql.connect(
        user="lake",
        password=Path("/auth/lake").read_text(),
        unix_socket="/var/run/mysqld/mysqld.sock",
        database="lake",
    )


def setup():
    with connect() as db, db.cursor() as cursor:
        cursor.execute("""CREATE TABLE IF NOT EXISTS reporting.cohorts (
            sha CHAR(40) PRIMARY KEY, born BIGINT, pr INT, attribution VARCHAR(24),
            added INT, remaining INT, d7 INT, d30 INT, d90 INT, d365 INT, sampled BIGINT)""")
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS reporting.survival (age_seconds BIGINT PRIMARY KEY, fraction DOUBLE)"
        )
        cursor.execute("""CREATE OR REPLACE VIEW reporting.syncs AS
            SELECT name AS app, result, finished_date AS finished, commit_sha AS sha,
                   cicd_deployment_id AS deployment
            FROM lake.cicd_deployment_commits WHERE cicd_scope_id LIKE 'webhook:%'""")
    try:
        with urlopen(HOOK + "/by-name/argocd", timeout=10):
            pass
    except HTTPError as error:
        if error.code != 404:
            raise
        post(HOOK, {"name": "argocd"})


if __name__ == "__main__":
    setup()
    seen_ids = set()
    next_refresh = 0
    while True:
        try:
            sync_events(seen_ids)
            Path("/tmp/events-ok").touch()
        except (OSError, ValueError):
            traceback.print_exc()
        if time.monotonic() >= next_refresh:
            try:
                with connect() as connection:
                    publish(connection)
                next_refresh = time.monotonic() + 3600
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                traceback.print_exc()
                next_refresh = time.monotonic() + 300
        time.sleep(30)
