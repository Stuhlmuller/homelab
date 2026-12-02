#!/usr/bin/env python3
"""Drain the retired media Restic repository from reviewed main."""
import json
import pathlib
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parents[4]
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


NAME = "homelab-media-backup"
ROLE = f"arn:aws:iam::{ACCOUNT}:role/{NAME}"


def validate_identity_plan(plan):
    for resource in plan["resource_changes"]:
        address = resource["address"]
        change = resource["change"]
        if change["actions"] == ["no-op"]:
            continue
        if change["actions"] != ["delete"]:
            raise ValueError("Unexpected action at " + address)
        before = change["before"]
        identities = {
            "aws_iam_role.backup": ("arn", ROLE),
            "aws_iam_role_policy.backup": ("id", NAME + ":repository-backup"),
            "aws_iam_policy.boundary": ("arn", f"arn:aws:iam::{ACCOUNT}:policy/{NAME}-boundary"),
            "kubernetes_config_map_v1.runtime": ("id", "media/" + NAME + "-runtime"),
        }
        for key in ("ca_certificate", "ca_private_key", "repository_password"):
            identities[f'aws_ssm_parameter.runtime["{key}"]'] = (
                "arn", f"arn:aws:ssm:us-west-2:{ACCOUNT}:parameter/homelab/media-backup/{key.replace('_', '-')}")
        if address in identities:
            field, expected = identities[address]
            if before.get(field) == expected:
                continue
        if address in ("aws_rolesanywhere_profile.backup", "aws_rolesanywhere_trust_anchor.backup"):
            kind = "profile" if resource["type"] == "aws_rolesanywhere_profile" else "trust-anchor"
            if (before["name"] == NAME and before["tags"].get("Purpose") == "media-offsite-backup"
                    and before["arn"] == f"arn:aws:rolesanywhere:{REGION}:{ACCOUNT}:{kind}/{before['id']}"):
                continue
        if address in {"tls_private_key.ca", "tls_self_signed_cert.ca", "random_password.repository"}:
            continue
        raise ValueError("Unexpected retirement target at " + address)


def saved_plan(args):
    if args[:1] == ["apply"]:
        args = args[1:]
    if len(args) != 1 or not pathlib.Path(args[0]).is_absolute() or not pathlib.Path(args[0]).is_file():
        raise ValueError("Retirement requires apply of one absolute saved plan")
    return pathlib.Path(args[0])


def orphan_job(job):
    metadata = job["metadata"]
    name = metadata["name"]
    modes = {"media-backup-initialize": "initialize",
             "media-probe-20261130210914": "probe", "media-verify-20261201072731": "verify"}
    if (name not in modes or metadata["namespace"] != "media" or metadata.get("ownerReferences")
            or metadata["labels"].get("app.kubernetes.io/name") != "media-backup"
            or job["spec"]["template"]["spec"]["containers"][0]["command"]
            != ["/tools/busybox", "sh", "/script/backup.sh", modes[name]]
            or not any(c["type"] in {"Complete", "Failed"} and c["status"] == "True"
                       for c in job["status"].get("conditions", []))):
        raise ValueError("Unexpected Job remaining after Application retirement")
    return name, metadata["uid"]


def remove_orphans():
    jobs = json.loads(read("kubectl", "-n", "media", "get", "jobs", "-l",
                           "app.kubernetes.io/name=media-backup", "-o", "json"))
    targets = []
    for job in jobs["items"]:
        name, uid = orphan_job(job)
        targets.append((f"/apis/batch/v1/namespaces/media/jobs/{name}", uid))
    # Project metadata only. The leaf Secret can outlive its Certificate.
    leaf = read("kubectl", "-n", "media", "get", "secret/media-restic", "--ignore-not-found",
                "-o", 'go-template={{.metadata.uid}} {{.type}} {{index .metadata.annotations "cert-manager.io/certificate-name"}} {{index .metadata.annotations "cert-manager.io/issuer-name"}}')
    if leaf:
        uid, *identity = leaf.split()
        if identity != ["kubernetes.io/tls", "media-restic", "media-backup"]:
            raise ValueError("Unexpected media-restic Secret identity")
        targets.append(("/api/v1/namespaces/media/secrets/media-restic", uid))
    for path, uid in targets:
        options = {"apiVersion": "v1", "kind": "DeleteOptions", "propagationPolicy": "Foreground",
                   "preconditions": {"uid": uid}}
        read("kubectl", "delete", "--raw", path, "-f", "-", payload=json.dumps(options))


def main():
    plan = saved_plan(sys.argv[1:])
    expected = read("git", "rev-parse", "HEAD")
    check_main(expected)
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
    report = subprocess.check_output(["tofu", "show", "-json", str(plan)], text=True)
    if not absent:
        raise ValueError("Bucket retirement must finish before identity removal")
    for namespace, resource in (("argocd", "application/media-backup"),
                                ("media", "cronjob/media-cloud-backup"),
                                ("media", "certificate/media-restic"),
                                ("media", "issuer/media-backup")):
        if read("kubectl", "-n", namespace, "get", resource, "--ignore-not-found", "-o", "name"):
            raise ValueError("Application retirement pending for " + resource)
    validate_identity_plan(json.loads(report))
    read("conftest", "test", "--parser", "json", "--policy", str(ROOT / "policy"), "-", payload=report)
    check_main(expected)
    remove_orphans()
    print("Validated saved media identity retirement plan")


if __name__ == "__main__":
    if not sys.flags.isolated:
        sys.exit("Run with python3 -I")
    main()
