#!/usr/bin/env python3
"""Guarded Cordium and Octelium resource retirement.

Default mode is read-only. --execute is reserved for an approved operator run
from a clean checkout at the exact reviewed main commit.
"""

import argparse
import http.client
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time


TARGETS = (
    ("clusterrolebinding", "cordium-genesis", "/apis/rbac.authorization.k8s.io/v1/clusterrolebindings/cordium-genesis"),
    ("clusterrole", "cordium-genesis", "/apis/rbac.authorization.k8s.io/v1/clusterroles/cordium-genesis"),
    ("serviceaccount", "cordium-genesis", "/api/v1/namespaces/octelium/serviceaccounts/cordium-genesis"),
)
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
RETAINED_PV_CLAIMS = {
    ("octelium", "octelium-logstore"),
    ("octelium", "octelium-metricstore"),
    ("octelium", "octelium-rscstore"),
    ("octelium-storage", "data-octelium-postgres-0"),
    ("octelium-storage", "data-octelium-redis-0"),
    ("octelium-storage", "octelium-postgres-backup"),
}
PV_PATH = "/api/v1/persistentvolumes"
NFS_SERVER = "10.1.0.2"
NFS_PROVISIONER = "k8s-sigs.io/qnap-nfs"
NFS_CLASS = "nfs-default"


def command(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=45, check=True).stdout


def kubectl_json(*args):
    return json.loads(command("kubectl", "--request-timeout=20s", *args, "-o", "json"))


def kubectl_raw_json(path):
    return json.loads(command("kubectl", "--request-timeout=20s", "get", "--raw", path))


PODS_PATH = "/api/v1/namespaces/octelium/pods?limit=500"
JOBS_PATH = "/apis/batch/v1/namespaces/octelium/jobs?limit=500"


def complete(items, kind):
    if (not isinstance(items, dict) or not isinstance(items.get("items"), list) or
            items.get("kind") != kind or not isinstance(items.get("metadata"), dict) or
            not isinstance(items["metadata"].get("resourceVersion"), str) or
            items["metadata"]["resourceVersion"] in {"", "0"} or
            items["metadata"].get("continue")):
        raise ValueError("Kubernetes inventory is incomplete")
    return items["items"]


def validate_snapshot(application, pods, jobs, resources, expected):
    status = application.get("status", {})
    operation = status.get("operationState", {})
    if (application.get("metadata", {}).get("name") != "cordium-bootstrap" or
            application.get("operation") is not None or
            application.get("spec", {}).get("syncPolicy", {}).get("automated", {}).get("enabled") is not False or
            operation.get("phase") != "Failed" or not operation.get("finishedAt") or
            status.get("sync", {}).get("status") != "Synced"):
        raise ValueError("Cordium bootstrap is not a finished failed sync")
    validate_quiescent(pods, jobs)
    for (kind, name, _), resource, uid in zip(TARGETS, resources, expected, strict=True):
        metadata = resource.get("metadata", {})
        if (metadata.get("name") != name or metadata.get("uid") != uid or
                metadata.get("labels", {}).get("app.kubernetes.io/name") != "cordium" or
                "PostSync" not in metadata.get("annotations", {}).get("argocd.argoproj.io/hook", "") or
                resource.get("kind", "").lower() != kind):
            raise ValueError("Bootstrap identity differs from reviewed target")


def validate_quiescent(pods, jobs):
    if any(p.get("spec", {}).get("serviceAccountName") == "cordium-genesis" and
           p.get("status", {}).get("phase") not in {"Succeeded", "Failed"} for p in pods):
        raise ValueError("A Pod still uses the bootstrap identity")
    if any(j.get("status", {}).get("active", 0) and
           (j.get("metadata", {}).get("name", "").startswith("cordium-genesis") or
            j.get("spec", {}).get("template", {}).get("spec", {}).get("serviceAccountName") == "cordium-genesis")
           for j in jobs):
        raise ValueError("A Cordium genesis Job is still active")


def source_guard(expected_sha):
    if command("git", "remote", "get-url", "origin").strip() != "https://github.com/Stuhlmuller/homelab.git":
        raise ValueError("Unexpected source repository")
    if command("git", "rev-parse", "HEAD").strip() != expected_sha:
        raise ValueError("Local checkout differs from reviewed commit")
    if command("git", "status", "--porcelain").strip():
        raise ValueError("Local checkout is dirty")
    remote = command("git", "ls-remote", "--exit-code", "origin", "refs/heads/main")
    if remote.strip() != f"{expected_sha}\trefs/heads/main":
        raise ValueError("Main differs from reviewed commit")


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path):
        super().__init__("localhost", timeout=30)
        self.socket_path = socket_path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)


def proxy_request(socket_path, method, path, body=None):
    connection = UnixHTTPConnection(socket_path)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        response.read()
        return response.status
    finally:
        connection.close()


def delete_with_uid(socket_path, path, uid, *, foreground=False, resource_version=None):
    options = {"apiVersion": "meta.k8s.io/v1", "kind": "DeleteOptions", "preconditions": {"uid": uid}}
    if resource_version is not None:
        options["preconditions"]["resourceVersion"] = resource_version
    if foreground:
        options["propagationPolicy"] = "Foreground"
    body = json.dumps(options).encode()
    if proxy_request(socket_path, "DELETE", path, body) not in {200, 202}:
        raise ValueError("Kubernetes did not accept the guarded deletion")


def verify_absent(socket_path, path):
    for _ in range(20):
        status = proxy_request(socket_path, "GET", path)
        if status == 404:
            return
        if status != 200:
            raise ValueError("Kubernetes object verification failed")
        time.sleep(1)
    raise ValueError("A retired resource remains after guarded deletion")


def proxy_start():
    private_dir = tempfile.mkdtemp(prefix="cordium-recovery-")
    socket_path = os.path.join(private_dir, "kubernetes.sock")
    try:
        process = subprocess.Popen(
            ["kubectl", "proxy", f"--unix-socket={socket_path}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        shutil.rmtree(private_dir)
        raise
    for _ in range(100):
        if process.poll() is not None:
            break
        if os.path.exists(socket_path) and stat.S_ISSOCK(os.stat(socket_path).st_mode):
            return process, socket_path, private_dir
        time.sleep(0.1)
    process.terminate()
    process.wait(timeout=5)
    shutil.rmtree(private_dir)
    raise ValueError("Private Kubernetes proxy did not start")


def octelium_default_targets(cluster_uid, job_uid, account_uid):
    actual = kubectl_json("get", "namespace", "kube-system")["metadata"]["uid"]
    if actual != cluster_uid:
        raise ValueError("Unexpected Kubernetes cluster")
    if command("kubectl", "--request-timeout=20s", "get", "namespace/octelium",
               "clusterrole/octelium-genesis", "clusterrolebinding/octelium-genesis",
               "--ignore-not-found", "-o", "name").strip():
        raise ValueError("Octelium namespace or bootstrap RBAC remains")

    name = "octelium-genesis"
    jobs_path = "/apis/batch/v1/namespaces/default/jobs"
    accounts_path = "/api/v1/namespaces/default/serviceaccounts"
    jobs = complete(kubectl_raw_json(jobs_path + "?limit=500"), "JobList")
    pods = complete(kubectl_raw_json("/api/v1/namespaces/default/pods?limit=500"), "PodList")
    accounts = complete(kubectl_raw_json(accounts_path + "?limit=500"), "ServiceAccountList")
    targets = []
    for job in jobs:
        meta, status = job["metadata"], job["status"]
        template = job["spec"]["template"]["spec"]
        account = template.get("serviceAccountName")
        if meta["name"] != name and account != name:
            continue
        if (meta["name"] != name or meta["uid"] != job_uid or account != name
                or status.get("active", 0) or template.get("volumes") or not any(
                    condition["type"] == "Complete" and condition["status"] == "True"
                    for condition in status.get("conditions", []))):
            raise ValueError("Unexpected default-namespace Octelium Job")
        targets.append((f"{jobs_path}/{name}", job_uid, True))

    for pod in pods:
        if pod["spec"].get("serviceAccountName") != name:
            continue
        if (not targets or pod["status"].get("phase") not in {"Succeeded", "Failed"}
                or any("persistentVolumeClaim" in v or "ephemeral" in v for v in pod["spec"].get("volumes", []))
                or not any(owner.get("kind") == "Job" and owner.get("name") == name
                           and owner.get("uid") == job_uid and owner.get("controller") is True
                           for owner in pod["metadata"].get("ownerReferences", []))):
            raise ValueError("Unexpected Pod uses the default Octelium bootstrap identity")

    for account in accounts:
        meta = account["metadata"]
        if meta["name"] == name:
            if meta["uid"] != account_uid or account.get("secrets"):
                raise ValueError("Unexpected default-namespace Octelium ServiceAccount")
            targets.append((f"{accounts_path}/{name}", account_uid, False))
    return targets


def retire_octelium_default(argv):
    parser = argparse.ArgumentParser(description="Retire the stopped Octelium default-namespace bootstrap.")
    parser.add_argument("expected_main_sha")
    parser.add_argument("cluster_uid")
    parser.add_argument("job_uid")
    parser.add_argument("serviceaccount_uid")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    identities = (args.cluster_uid, args.job_uid, args.serviceaccount_uid)
    if not SHA.fullmatch(args.expected_main_sha) or not all(UUID.fullmatch(uid) for uid in identities):
        parser.error("expected main SHA, kube-system namespace UID, Job UID and ServiceAccount UID are required")
    source_guard(args.expected_main_sha)
    targets = octelium_default_targets(*identities)
    if not args.execute or not targets:
        print(f"Default Octelium bootstrap resources matched: {len(targets)}.")
        return

    process, socket_path, private_dir = proxy_start()
    try:
        for index, (path, uid, foreground) in enumerate(targets):
            source_guard(args.expected_main_sha)
            if octelium_default_targets(*identities) != targets[index:]:
                raise ValueError("Default bootstrap targets changed during retirement")
            delete_with_uid(socket_path, path, uid, foreground=foreground)
            verify_absent(socket_path, path)
        if octelium_default_targets(*identities):
            raise ValueError("Default Octelium bootstrap artifacts remain")
    finally:
        try:
            process.terminate()
            process.wait(timeout=5)
        finally:
            shutil.rmtree(private_dir)
    print("Default Octelium bootstrap Job, owned Pods and ServiceAccount are absent.")


def retained_pv_receipt(entries):
    if not isinstance(entries, list) or len(entries) != len(RETAINED_PV_CLAIMS):
        raise ValueError("A receipt for all six Octelium NFS volumes is required")
    reviewed = {}
    claims = set()
    uids = set()
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        name = entry.get("pv")
        uid = entry.get("pv_uid")
        claim = entry.get("claim")
        if not isinstance(claim, dict):
            raise ValueError("The volume receipt lacks a claim identity")
        namespace, claim_name, claim_uid = (claim.get(key) for key in ("namespace", "name", "uid"))
        if (not all(isinstance(value, str) for value in (name, uid, namespace, claim_name, claim_uid))
                or (namespace, claim_name) not in RETAINED_PV_CLAIMS or (namespace, claim_name) in claims
                or not UUID.fullmatch(uid) or not UUID.fullmatch(claim_uid)
                or name != f"pvc-{claim_uid}" or name in reviewed or uid in uids
                or entry.get("reclaim") != "Retain" or entry.get("storage_class") != NFS_CLASS
                or entry.get("nfs") != {"server": NFS_SERVER, "path": f"/homelab/{namespace}-{claim_name}-{name}"}):
            raise ValueError("Unexpected Octelium NFS volume in the recovery receipt")
        claims.add((namespace, claim_name))
        uids.add(uid)
        reviewed[name] = entry
    return reviewed


def retained_pv_targets(cluster_uid, reviewed):
    if kubectl_json("get", "namespace", "kube-system")["metadata"]["uid"] != cluster_uid:
        raise ValueError("Unexpected Kubernetes cluster")
    if command("kubectl", "--request-timeout=20s", "get", "namespace/octelium", "namespace/octelium-storage",
               "--ignore-not-found", "-o", "name").strip():
        raise ValueError("Octelium storage namespaces remain")
    if command("kubectl", "--request-timeout=20s", "-n", "argocd", "get", "application",
               "octelium-enterprise", "octelium-cluster", "octelium-storage",
               "--ignore-not-found", "-o", "name").strip():
        raise ValueError("Octelium storage owners remain")
    pvcs = complete(kubectl_raw_json("/api/v1/persistentvolumeclaims"), "PersistentVolumeClaimList")
    if any(pvc["spec"].get("volumeName") in reviewed for pvc in pvcs):
        raise ValueError("A live claim still references a retired volume")

    backing_paths = {(entry["nfs"]["server"], entry["nfs"]["path"]) for entry in reviewed.values()}
    volumes = complete(kubectl_raw_json(PV_PATH), "PersistentVolumeList")
    targets = []
    for volume in volumes:
        metadata, spec = volume["metadata"], volume["spec"]
        name = metadata["name"]
        claim = spec.get("claimRef", {})
        claim_key = (claim.get("namespace"), claim.get("name"))
        nfs = spec.get("nfs", {})
        backing_path = (nfs.get("server"), nfs.get("path"))
        if name not in reviewed:
            if claim_key in RETAINED_PV_CLAIMS or backing_path in backing_paths:
                raise ValueError("Another PV references a retired claim or NFS path")
            continue
        entry = reviewed[name]
        version = metadata.get("resourceVersion")
        if (metadata.get("uid") != entry["pv_uid"] or metadata.get("deletionTimestamp")
                or not isinstance(version, str) or version in {"", "0"} or metadata.get("ownerReferences")
                or set(metadata.get("finalizers", [])) - {"kubernetes.io/pv-protection"}
                or metadata.get("annotations", {}).get("pv.kubernetes.io/provisioned-by") != NFS_PROVISIONER
                or volume.get("status", {}).get("phase") != "Released"
                or spec.get("persistentVolumeReclaimPolicy") != "Retain" or spec.get("storageClassName") != NFS_CLASS
                or any(claim.get(key) != entry["claim"][key] for key in ("namespace", "name", "uid"))
                or any(nfs.get(key) != entry["nfs"][key] for key in ("server", "path"))):
            raise ValueError("A live PV differs from the reviewed Released Retain volume")
        targets.append((name, metadata["uid"], version))
    return sorted(targets)


def retire_octelium_pvs(argv):
    parser = argparse.ArgumentParser(description="Retire six Octelium Retain NFS volume records.")
    parser.add_argument("expected_main_sha")
    parser.add_argument("cluster_uid")
    parser.add_argument("receipt")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    if not SHA.fullmatch(args.expected_main_sha) or not UUID.fullmatch(args.cluster_uid):
        parser.error("expected main SHA and kube-system namespace UID are required")
    source_guard(args.expected_main_sha)
    with open(args.receipt, encoding="utf-8") as receipt:
        reviewed = retained_pv_receipt(json.load(receipt))
    targets = retained_pv_targets(args.cluster_uid, reviewed)
    if not args.execute or not targets:
        print(f"Released Octelium PV records matched: {len(targets)}.")
        return

    process, socket_path, private_dir = proxy_start()
    try:
        for index, (name, uid, version) in enumerate(targets):
            source_guard(args.expected_main_sha)
            if retained_pv_targets(args.cluster_uid, reviewed) != targets[index:]:
                raise ValueError("The reviewed PV set changed during retirement")
            path = f"{PV_PATH}/{name}"
            delete_with_uid(socket_path, path, uid, resource_version=version)
            verify_absent(socket_path, path)
        if retained_pv_targets(args.cluster_uid, reviewed):
            raise ValueError("Released Octelium PV records remain")
    finally:
        try:
            process.terminate()
            process.wait(timeout=5)
        finally:
            shutil.rmtree(private_dir)
    print("All six Octelium PV records are absent.")


def main():
    if sys.argv[1:2] == ["retire-octelium-default"]:
        retire_octelium_default(sys.argv[2:])
        return
    if sys.argv[1:2] == ["retire-octelium-pvs"]:
        retire_octelium_pvs(sys.argv[2:])
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected_main_sha")
    parser.add_argument("clusterrolebinding_uid")
    parser.add_argument("clusterrole_uid")
    parser.add_argument("serviceaccount_uid")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    expected = (args.clusterrolebinding_uid, args.clusterrole_uid, args.serviceaccount_uid)
    if not SHA.fullmatch(args.expected_main_sha) or not all(UUID.fullmatch(uid) for uid in expected):
        parser.error("expected main SHA and all three exact resource UIDs are required")
    source_guard(args.expected_main_sha)
    app = kubectl_json("-n", "argocd", "get", "application", "cordium-bootstrap")
    pods = complete(kubectl_raw_json(PODS_PATH), "PodList")
    jobs = complete(kubectl_raw_json(JOBS_PATH), "JobList")
    resources = [kubectl_json(*(["-n", "octelium"] if kind == "serviceaccount" else []),
                              "get", kind, name) for kind, name, _ in TARGETS]
    validate_snapshot(app, pods, jobs, resources, expected)
    if not args.execute:
        print("Cordium bootstrap identity matches reviewed UIDs; no deletion performed.")
        return
    process, socket_path, private_dir = proxy_start()
    try:
        for (_, _, path), uid in zip(TARGETS, expected, strict=True):
            source_guard(args.expected_main_sha)
            current_app = kubectl_json("-n", "argocd", "get", "application", "cordium-bootstrap")
            if (current_app.get("operation") is not None or
                    current_app.get("spec", {}).get("syncPolicy", {}).get("automated", {}).get("enabled") is not False or
                    current_app.get("status", {}).get("operationState", {}).get("phase") != "Failed" or
                    not current_app.get("status", {}).get("operationState", {}).get("finishedAt")):
                raise ValueError("Cordium bootstrap operation changed during recovery")
            validate_quiescent(
                complete(kubectl_raw_json(PODS_PATH), "PodList"),
                complete(kubectl_raw_json(JOBS_PATH), "JobList"))
            delete_with_uid(socket_path, path, uid)
            verify_absent(socket_path, path)
        for _, _, path in TARGETS:
            verify_absent(socket_path, path)
        final_app = kubectl_json("-n", "argocd", "get", "application", "cordium-bootstrap")
        if (final_app.get("operation") is not None or
                final_app.get("spec", {}).get("syncPolicy", {}).get("automated", {}).get("enabled") is not False):
            raise ValueError("Cordium bootstrap sync state changed after recovery")
    finally:
        try:
            process.terminate()
            process.wait(timeout=5)
        finally:
            shutil.rmtree(private_dir)
    print("Cordium bootstrap identity deletion verified; detailed output withheld.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.SubprocessError, OSError, http.client.HTTPException) as error:
        print(f"Bootstrap recovery stopped: {type(error).__name__}; details withheld.", file=sys.stderr)
        sys.exit(1)
