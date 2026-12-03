#!/usr/bin/env python3
"""Produce and verify protected cold-pull evidence for the Homepage pilot."""

import argparse
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "Stuhlmuller/homelab"
WORKFLOW = ".github/workflows/harbor-proxy-pilot.yml"
STATE = "scripts/config/harbor-proxy-pilot.json"
ARTIFACT = "harbor-proxy-pilot.json"
PILOT = "clusters/homelab/apps/homepage/deployment.yaml"
UPSTREAM = "ghcr.io/gethomepage/homepage"
PROJECT = "proxy-ghcr"
IMAGE_REPOSITORY = f"{PROJECT}/gethomepage/homepage"
REGISTRY = "harbor.stinkyboi.com"
ROBOT = "robot$proxy-ghcr+pull"
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
SHA = re.compile(r"[a-f0-9]{40}")
REPORT = "application/vnd.security.vulnerability.report; version=1.1"
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
MAX_PREFLIGHT_AGE = timedelta(hours=2)
API = f"/projects/{PROJECT}/repositories/gethomepage%252Fhomepage/artifacts"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


provenance = load("harbor_receipt_provenance", Path(__file__).with_name("harbor-native-chainguard-receipt-import.py"))
gitops = load("verify_gitops", ROOT / "scripts/verify-gitops.py")
require = provenance.require


def positive(value):
    return type(value) is int and value > 0


def timestamp(value):
    result = datetime.fromisoformat(value)
    require(result.tzinfo is not None, "evidence timestamp must include timezone")
    return result


def output(*args, input_data=None):
    result = subprocess.run(args, input=input_data, cwd=ROOT, capture_output=True, check=True, timeout=30)
    require(len(result.stdout) <= provenance.MAX_ARTIFACT_BYTES, "command output exceeds limit")
    return result.stdout


def kubernetes(namespace, kind, *arguments):
    return json.loads(output("kubectl", "--request-timeout=15s", "-n", namespace,
                             "get", kind, *arguments, "-o", "json"))


def harbor(path):
    # Curl keeps production authentication out of arguments and logs. TLS still
    # verifies the production hostname through the fixed private port-forward.
    password = Path(os.environ["HARBOR_PILOT_READER_FILE"]).read_text().rstrip("\n")
    require(re.fullmatch(r"[A-Za-z0-9]{8,128}", password), "pilot reader credential is invalid")
    auth = json.dumps(f"robot$proxy-ghcr+pilot-evidence:{password}")
    body = output("curl", "--disable", "--config", "-", "--silent", "--show-error",
                  "--noproxy", "*", "--max-time", "15", "--max-filesize", "1048576",
                  "--connect-to", f"{REGISTRY}:443:127.0.0.1:18443",
                  "--write-out", "\n%{http_code}", f"https://{REGISTRY}/api/v2.0{path}",
                  input_data=f"user = {auth}\n".encode())
    data, _, status = body.rpartition(b"\n")
    return int(status), json.loads(data)


def artifact(read, digest, query=""):
    require(DIGEST.fullmatch(digest), "invalid artifact digest")
    status, body = read(f"{API}/{digest}{query}")
    require(status == 200 and isinstance(body, dict) and body.get("digest") == digest,
            "Harbor artifact is unavailable or mismatched")
    return body


def current_pilot(revision):
    require(SHA.fullmatch(revision), "invalid pilot commit")
    source = output("git", "show", f"{revision}:{PILOT}")
    deployment = json.loads(output("yq", "-o=json", ".", "-", input_data=source))
    image, = gitops.images(deployment["spec"]["template"]).values()
    match = re.fullmatch(re.escape(f"{REGISTRY}/{IMAGE_REPOSITORY}") + r"(?::[\w.-]+)?@(sha256:[a-f0-9]{64})", image)
    require(match, "pilot manifest does not use the fixed digest-pinned proxy route")
    catalog = json.loads(output("git", "show", f"{revision}:scripts/config/harbor-homepage-images.json"))
    approved, = catalog["images"]
    source_name, _, digest = approved["source"].partition("@")
    require(source_name.startswith(UPSTREAM + ":") and match[1] == digest,
            "pilot image is not the approved Homepage digest")
    return image


def pull_request(client, number):
    require(positive(number), "invalid pilot pull request")
    candidate = client.json(f"/repos/{REPOSITORY}/pulls/{number}")
    require(candidate["base"]["ref"] == "main" and candidate["head"]["repo"]["full_name"] == REPOSITORY
            and SHA.fullmatch(candidate["head"]["sha"]), "pilot PR must target main from this repository")
    return candidate


def preflight(client, read, number, head, revision):
    candidate = pull_request(client, number)
    require(candidate["state"] == "open" and candidate["head"]["sha"] == head
            and candidate["base"]["sha"] == revision,
            "pilot PR changed before preflight")
    output("git", "fetch", "--no-tags", "origin", f"refs/pull/{number}/head")
    require(output("git", "rev-parse", "FETCH_HEAD").decode().strip() == head,
            "fetched pilot PR head changed")
    image = current_pilot(head)
    digest = image.rsplit("@", 1)[1]
    require(read(f"/projects/{PROJECT}/repositories?page_size=1")[0] == 200,
            "Harbor project inventory access denied")
    status, body = read(f"{API}/{digest}")
    require(status == 404 and any(error.get("code") == "NOT_FOUND" for error in body.get("errors", [])),
            "Harbor did not return an authorized artifact absence")
    after = pull_request(client, number)
    require(after["state"] == "open" and after["head"]["sha"] == head and after["base"]["sha"] == revision,
            "pilot PR changed during preflight")
    return {"phase": "preflight", "revision": revision, "pilot_pr": number, "head": head,
            "image": image, "absent_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def protected_receipt(client, run_id, revision, phase):
    data, metadata, run = provenance.read_workflow_artifact(
        client, REPOSITORY, run_id, revision, WORKFLOW, f"harbor-proxy-pilot-{phase}", ARTIFACT,
    )
    require(data["phase"] == phase and data["revision"] == revision, "receipt phase or revision is invalid")
    key = "absent_at" if phase == "preflight" else "verified_at"
    require(timestamp(run["run_started_at"]) <= timestamp(data[key]) <= timestamp(run["updated_at"]),
            "receipt observation is outside its protected run")
    return data, metadata


def validated_preflight(client, run_id, revision):
    data, metadata = protected_receipt(client, run_id, revision, "preflight")
    pr = pull_request(client, data["pilot_pr"])
    require(pr["merged"] is True and pr["head"]["sha"] == data["head"]
            and SHA.fullmatch(pr["merge_commit_sha"]), "pilot PR did not merge at the checked head")
    absent, merged = timestamp(data["absent_at"]), timestamp(pr["merged_at"])
    require(absent < merged <= absent + MAX_PREFLIGHT_AGE, "pilot PR did not merge within the cold-pull window")
    return data, metadata, pr


def check_pull(logs, digest, created, now):
    require(isinstance(logs, list), "Harbor audit response is invalid")
    for entry in logs:
        if (entry.get("username") == ROBOT and entry.get("operation") == "pull"
                and entry.get("operation_result") is True
                and entry.get("operation_description") == f"pull artifact: {IMAGE_REPOSITORY}@{digest}"
                and positive(entry.get("id")) and created <= timestamp(entry["op_time"]) <= now):
            return entry["id"], entry["op_time"]
    raise provenance.ImportError("no matching authenticated pilot pull was observed")


def platform_digest(index, os_name, architecture):
    if not index.get("references"):
        return index["digest"]
    matches = [ref["child_digest"] for ref in index["references"]
               if (ref.get("platform") or {}).get("os") == os_name
               and (ref.get("platform") or {}).get("architecture") == architecture]
    require(len(matches) == 1 and DIGEST.fullmatch(matches[0]), "platform manifest is ambiguous")
    return matches[0]


def verify(client, read, revision, preflight_run, preflight_revision):
    before, metadata, pr = validated_preflight(client, preflight_run, preflight_revision)
    output("git", "merge-base", "--is-ancestor", pr["merge_commit_sha"], revision)
    image = current_pilot(revision)
    require(image == before["image"], "deployed source uses a different image from preflight")
    digest = image.rsplit("@", 1)[1]
    receipt = gitops.verify("compass", revision, ["monitoring/homepage"], kubernetes)
    deployment, = receipt["deployments"]
    identity, = deployment["pods"]
    pod = kubernetes("monitoring", "pod", identity["name"])
    require(pod["metadata"]["uid"] == identity["uid"] and gitops.images(pod) == {"homepage": image}
            and pod["spec"]["imagePullSecrets"] == [{"name": "homepage-harbor-pull"}],
            "running pilot Pod does not have the reviewed image and pull credential")
    started = timestamp(pod["metadata"]["creationTimestamp"])
    now = datetime.now(timezone.utc)
    require(timestamp(pr["merged_at"]) <= started <= now, "pilot Pod predates the merge")
    node = kubernetes("monitoring", "node", pod["spec"]["nodeName"])["status"]["nodeInfo"]
    index = artifact(read, digest)
    child = platform_digest(index, node["operatingSystem"], node["architecture"])
    running = identity["image_digests"]["homepage"]
    if running != child:
        raw = output("skopeo", "inspect", "--raw", f"docker://{UPSTREAM}@{child}")
        require(provenance.digest(raw) == child and json.loads(raw)["config"]["digest"] == running,
                "running image ID does not identify the verified platform manifest")
    status, logs = read(f"/projects/{PROJECT}/auditlog-exts?sort=-op_time&page_size=100")
    require(status == 200, "Harbor project audit log is unavailable")
    pull_id, pulled_at = check_pull(logs, child, started, now)
    platform = artifact(read, child, "?with_scan_overview=true")
    pushed = timestamp(platform["push_time"])
    require(started <= timestamp(index["push_time"]) <= now and started <= pushed <= timestamp(pulled_at),
            "cache entries were not created during the pilot Pod rollout")
    report = platform["scan_overview"][REPORT]
    require(report["scan_status"] == "Success" and report["scanner"]["name"].casefold() == "trivy"
            and UUID.fullmatch(report["report_id"])
            and pushed <= timestamp(report["end_time"]) <= now,
            "no completed Trivy report for the running platform digest")
    after = gitops.verify("compass", revision, ["monitoring/homepage"], kubernetes)["deployments"][0]
    require(after["uid"] == deployment["uid"] and after["generation"] == deployment["generation"]
            and after["pods"][0]["uid"] == identity["uid"]
            and after["pods"][0]["image_digests"] == identity["image_digests"], "pilot changed during verification")
    return {"phase": "verified", "revision": revision, "image": image, "preflight": before,
            "preflight_provenance": metadata, "merge_sha": pr["merge_commit_sha"], "pod_uid": identity["uid"],
            "platform_digest": child, "running_digest": running, "pull_identity": ROBOT, "pull_id": pull_id,
            "pulled_at": pulled_at, "report_id": report["report_id"], "report_end": report["end_time"],
            "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def check_promotion(client, state):
    require(set(state) == {"run_id", "revision", "artifact_sha256"} and positive(state["run_id"])
            and SHA.fullmatch(state["revision"]) and DIGEST.fullmatch(state["artifact_sha256"]),
            "pilot promotion state is malformed")
    receipt, metadata = protected_receipt(client, state["run_id"], state["revision"], "verified")
    require(metadata["artifact_sha256"] == state["artifact_sha256"], "promotion checksum does not match")
    prior = receipt["preflight_provenance"]
    before, verified_prior, pr = validated_preflight(client, prior["run_id"], receipt["preflight"]["revision"])
    require(prior == verified_prior and before == receipt["preflight"] and receipt["image"] == before["image"]
            and receipt["merge_sha"] == pr["merge_commit_sha"] and receipt["pull_identity"] == ROBOT
            and positive(receipt["pull_id"]) and UUID.fullmatch(receipt["pod_uid"])
            and UUID.fullmatch(receipt["report_id"]) and DIGEST.fullmatch(receipt["platform_digest"])
            and DIGEST.fullmatch(receipt["running_digest"])
            and timestamp(pr["merged_at"]) <= timestamp(receipt["pulled_at"]) <= timestamp(receipt["verified_at"])
            and timestamp(before["absent_at"]) < timestamp(receipt["report_end"]) <= timestamp(receipt["verified_at"]),
            "pilot receipt did not verify the same image, pull and scan as preflight")
    output("git", "merge-base", "--is-ancestor", receipt["merge_sha"], state["revision"])
    require(current_pilot(state["revision"]) == receipt["image"], "pilot evidence does not match deployed source")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("preflight", "verify", "promotion"))
    parser.add_argument("--state", type=Path, default=ROOT / STATE)
    args = parser.parse_args()
    try:
        client = provenance.GitHubActionsClient(os.environ["GH_TOKEN"])
        if args.phase == "promotion":
            state = provenance.read_json(args.state)
            check_promotion(client, state)
            print("Protected Harbor pilot provenance verified")
            return
        revision = os.environ["GITHUB_SHA"]
        require(os.environ["GITHUB_REF"] == "refs/heads/main" and os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch"
                and os.environ["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{WORKFLOW}@refs/heads/main"
                and os.environ["EXPECTED_SHA"] == revision and SHA.fullmatch(revision)
                and output("git", "rev-parse", "HEAD").decode().strip() == revision
                and client.json(f"/repos/{REPOSITORY}/commits/main")["sha"] == revision,
                "pilot evidence must run from the expected current main")
        receipt = (preflight(client, harbor, int(os.environ["PILOT_PR"]), os.environ["PILOT_HEAD"], revision)
                   if args.phase == "preflight" else
                   verify(client, harbor, revision, int(os.environ["PREFLIGHT_RUN"]), os.environ["PREFLIGHT_SHA"]))
        require(client.json(f"/repos/{REPOSITORY}/commits/main")["sha"] == revision,
                "main changed during pilot evidence collection")
        provenance.write_json(Path(os.environ["RUNNER_TEMP"]) / ARTIFACT, receipt)
    except provenance.ImportError as error:
        sys.exit(str(error))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        sys.exit("Harbor pilot evidence could not be verified")


if __name__ == "__main__":
    main()
