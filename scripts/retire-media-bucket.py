#!/usr/bin/env python3
"""Drain the retired media Restic repository from reviewed main."""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "IaC/homelab/us-west-2/operator/media-backup-storage.hcl"
ACCOUNT = "716182248480"
REGION = "us-east-1"
BUCKET = "homelab-media-backups-716182248480-us-east-1"
REPO = "https://github.com/Stuhlmuller/homelab.git"


def read(*args, payload=None):
    return subprocess.check_output(args, cwd=ROOT, text=True, input=payload).strip()


def validate_destination(config):
    for key, value in (("account_id", ACCOUNT), ("region", REGION), ("bucket", BUCKET)):
        if re.findall(r'^\s*' + key + r'\s*=\s*"([^"]+)"\s*$', config, re.M) != [value]:
            raise ValueError("Unexpected media backup " + key)


def check_main(expected):
    if (not re.fullmatch(r"[0-9a-f]{40}", expected)
            or read("git", "rev-parse", "HEAD") != expected
            or read("git", "ls-remote", REPO, "refs/heads/main").split()[0] != expected
            or read("git", "status", "--porcelain", "--untracked-files=all")):
        raise ValueError("Execution requires a clean checkout of exact current main")


def check_writers():
    def get(resource, *filters):
        return json.loads(read("kubectl", "-n", "media", "get", resource, *filters, "-o", "json"))

    app = json.loads(read("kubectl", "-n", "argocd", "get", "application", "media-backup", "-o", "json"))
    if (app["spec"]["sources"] != [{"path": "clusters/homelab/apps/media-backup",
                                     "repoURL": REPO, "targetRevision": "main"}]
            or app["spec"]["destination"] != {"namespace": "media", "server": "https://kubernetes.default.svc"}
            or app.get("operation") or app["status"]["operationState"]["phase"] != "Succeeded"
            or app["status"]["sync"]["status"] != "Synced"):
        raise ValueError("Media backup application must be synced from the reviewed repository")
    revisions = app["status"]["sync"]["revisions"]
    if len(revisions) != 1 or not re.fullmatch(r"[0-9a-f]{40}", revisions[0]):
        raise ValueError("Unverified media backup source revision")
    read("git", "merge-base", "--is-ancestor", revisions[0], "HEAD")
    read("git", "diff", "--exit-code", "--quiet", revisions[0], "HEAD", "--", "clusters/homelab/apps/media-backup")
    runtime = get("configmap", "homelab-media-backup-runtime")
    if runtime["data"]["repository"] != f"s3:s3.{REGION}.amazonaws.com/{BUCKET}/restic/":
        raise ValueError("Unexpected cluster backup destination")
    cron = get("cronjob", "media-cloud-backup")
    if cron["spec"].get("suspend") is not True or cron.get("status", {}).get("active"):
        raise ValueError("Media schedule still active")
    selector = ["-l", "app.kubernetes.io/name=media-backup"]
    for job in get("jobs", *selector)["items"]:
        if not any(c["type"] in {"Complete", "Failed"} and c["status"] == "True"
                   for c in job.get("status", {}).get("conditions", [])):
            raise ValueError("Unfinished media backup Job")
    for pod in get("pods", *selector)["items"]:
        if pod["metadata"].get("deletionTimestamp") or pod["status"]["phase"] not in {"Succeeded", "Failed"}:
            raise ValueError("Media backup Pod still active")


def s3(operation, *args, payload=None):
    output = read("aws", "s3api", operation, "--bucket", BUCKET, "--expected-bucket-owner", ACCOUNT,
                  "--region", REGION, "--output", "json", "--no-paginate", *args, payload=payload)
    return json.loads(output) if output else {}


def drain():
    while uploads := s3("list-multipart-uploads", "--encoding-type", "url").get("Uploads"):
        for upload in uploads:
            s3("abort-multipart-upload", "--key", unquote(upload["Key"]), "--upload-id", upload["UploadId"])
    while True:
        page = s3("list-object-versions", "--encoding-type", "url")
        objects = [{"Key": unquote(item["Key"]), "VersionId": item["VersionId"]}
                   for item in page.get("Versions", []) + page.get("DeleteMarkers", [])]
        if not objects:
            break
        response = s3("delete-objects", "--delete", "file:///dev/stdin",
                      payload=json.dumps({"Objects": objects, "Quiet": True}))
        if response.get("Errors"):
            raise ValueError("S3 reported partial deletion")
    if s3("list-multipart-uploads").get("Uploads") or s3("list-objects-v2").get("Contents"):
        raise ValueError("Bucket is still in use")


BUCKET_RESOURCES = {
    "aws_s3_bucket", "aws_s3_bucket_lifecycle_configuration",
    "aws_s3_bucket_ownership_controls", "aws_s3_bucket_policy",
    "aws_s3_bucket_public_access_block", "aws_s3_bucket_server_side_encryption_configuration",
    "aws_s3_bucket_versioning",
}
UNIT = "IaC/homelab/us-west-2/operator/media-backup-storage"


def validate_plan(plan, *, bucket_absent=False):
    addresses = set()
    for resource in plan["resource_changes"]:
        change = resource["change"]
        if change["actions"] == ["no-op"]:
            continue
        kind = resource["type"]
        before = change["before"] or {}
        if (change["actions"] != ["delete"] or kind not in BUCKET_RESOURCES
                or resource["address"] != kind + ".backup" or before.get("bucket") != BUCKET
                or before.get("region") != REGION):
            raise ValueError("Unexpected operator plan change at " + resource["address"])
        addresses.add(resource["address"])
    if bucket_absent and addresses:
        raise ValueError("Unexpected S3 changes for an absent bucket")
    if not bucket_absent and "aws_s3_bucket.backup" not in addresses:
        raise ValueError("Missing dedicated bucket deletion")


def retire(expected, execute, bucket_absent):
    tg = ["terragrunt", "--working-dir", UNIT, "--log-disable"]
    with tempfile.TemporaryDirectory(prefix="media-retire-") as private:
        plan = pathlib.Path(private) / "plan.out"
        report = plan.with_suffix(".json")
        read(*tg, "plan", "-input=false", "-out", str(plan))
        report.write_text(read(*tg, "show", "-json", str(plan)))
        validate_plan(json.loads(report.read_text()), bucket_absent=bucket_absent)
        read("conftest", "test", "--policy", "policy", str(report))
        if bucket_absent:
            print("Verified bucket already absent and no pending retirement changes")
            return
        check_writers()
        if execute:
            check_main(expected)
            drain()
            check_writers()
            check_main(expected)
            read(*tg, "apply", "-input=false", str(plan))
            print("Deleted", BUCKET)
        else:
            print("Validated dedicated bucket retirement plan for", BUCKET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--expected-sha", required=True)
    args = parser.parse_args()
    check_main(args.expected_sha)
    validate_destination(CONFIG.read_text())
    if read("aws", "sts", "get-caller-identity", "--region", REGION, "--query", "Account", "--output", "text") != ACCOUNT:
        raise ValueError("Unexpected AWS account")
    location = subprocess.run(
        ["aws", "s3api", "get-bucket-location", "--bucket", BUCKET, "--expected-bucket-owner",
         ACCOUNT, "--region", REGION, "--output", "json"], capture_output=True, text=True, check=False)
    absent = location.returncode != 0 and "(NoSuchBucket)" in location.stderr
    if location.returncode and not absent:
        sys.exit("Bucket inspection failed: " + location.stderr.strip())
    if not absent and json.loads(location.stdout)["LocationConstraint"] is not None:
        raise ValueError("Unexpected bucket region")
    retire(args.expected_sha, args.execute, absent)


if __name__ == "__main__":
    if not sys.flags.isolated:
        sys.exit("Run with python3 -I")
    main()
