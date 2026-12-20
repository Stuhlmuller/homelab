#!/usr/bin/env python3
"""Verify the Harbor mirror catalog or manage reviewed Talos mirror configuration."""
import argparse
import base64
import contextlib
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
NODES = {"10.1.0.199": "acer", "10.1.0.200": "zimaboard-0",
         "10.1.0.201": "zimaboard-1", "10.1.0.202": "zimaboard-2"}
REPOSITORY = "Stuhlmuller/homelab"
FULL_PUBLICATION_JOB = "Verify All Publication Batches Completed (full)"
TALOSCTL = "talosctl"
REGISTRY_HOST = "harbor.stinkyboi.com"
REGISTRY_USERNAME = "robot$mirror+pull"
MIRROR_CATALOG = Path("scripts/config/harbor-images.json")
SHA256 = re.compile(r"sha256:[0-9a-f]{64}")
REPOSITORY_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
IMAGE_TAG = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}"
CATALOG_SOURCE = re.compile(
    rf"(?P<repository>[a-z0-9.-]+(?:/{REPOSITORY_COMPONENT})+)"
    rf"(?::(?P<tag>{IMAGE_TAG}))?@(?P<digest>{SHA256.pattern})"
)
BOOTSTRAP_IMAGE = re.compile(
    rf"(?:[a-z0-9][a-z0-9.-]*:[0-9]+/)?{REPOSITORY_COMPONENT}(?:/{REPOSITORY_COMPONENT})*"
    rf"(?::{IMAGE_TAG})?(?:@{SHA256.pattern})?"
)
INDEX_TYPES = (
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
)
MANIFEST_TYPES = (
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
)
IMAGE_CONFIG_TYPES = (
    "application/vnd.oci.image.config.v1+json",
    "application/vnd.docker.container.image.v1+json",
)
IMAGE_LAYER_TYPES = (
    "application/vnd.oci.image.layer.v1.tar",
    "application/vnd.oci.image.layer.v1.tar+gzip",
    "application/vnd.oci.image.layer.v1.tar+zstd",
    "application/vnd.oci.image.layer.nondistributable.v1.tar",
    "application/vnd.oci.image.layer.nondistributable.v1.tar+gzip",
    "application/vnd.oci.image.layer.nondistributable.v1.tar+zstd",
    "application/vnd.docker.image.rootfs.diff.tar",
    "application/vnd.docker.image.rootfs.diff.tar.gzip",
    "application/vnd.docker.image.rootfs.foreign.diff.tar.gzip",
)
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
PRIVATE_REGISTRY_HOST = {"ip": "10.96.0.50", "aliases": [REGISTRY_HOST]}
BOOTSTRAP_WORKLOADS = {
    "kube-system": ("daemonset/cilium", "daemonset/cilium-envoy", "deployment/cilium-operator",
                    "daemonset/kube-multus-ds", "deployment/coredns"),
    "argocd": ("statefulset/argocd-application-controller", "deployment/argocd-repo-server", "deployment/argocd-redis"),
    "cert-manager": ("deployment/cert-manager", "deployment/cert-manager-cainjector", "deployment/cert-manager-webhook"),
    "external-secrets": ("deployment/external-secrets", "deployment/external-secrets-cert-controller",
                         "deployment/external-secrets-webhook"),
    "istio-system": ("daemonset/istio-cni-node", "daemonset/ztunnel", "deployment/istiod"),
    "storage": ("deployment/nfs-subdir-external-provisioner",),
    "traefik": ("deployment/traefik",),
    "harbor": ("deployment/harbor-core", "deployment/harbor-nginx", "deployment/harbor-jobservice",
               "deployment/harbor-registry", "statefulset/harbor-postgres", "statefulset/harbor-redis"),
}
RETIRED_BOOTSTRAP_WORKLOADS = ("daemonset/kube-flannel", "daemonset/kube-proxy")
BOOTSTRAP_DAEMONSET_INVENTORIES = {
    "kube-system": tuple(name for name in BOOTSTRAP_WORKLOADS["kube-system"] if name.startswith("daemonset/")),
}
BOOTSTRAP_HOOKS = {
    "bootstrap-job.yaml": "job/harbor-bootstrap",
    "backup-job.yaml": "job/harbor-postgres-backup-initial",
}
BOOTSTRAP_KINDS = {
    "DaemonSet": "apps/v1",
    "Deployment": "apps/v1",
    "StatefulSet": "apps/v1",
    "Job": "batch/v1",
}
TALOS_CONTROL_PLANE_IMAGES = {
    "apiServer": "registry.k8s.io/kube-apiserver",
    "controllerManager": "registry.k8s.io/kube-controller-manager",
    "scheduler": "registry.k8s.io/kube-scheduler",
    "etcd": "gcr.io/etcd-development/etcd",
}
_UNCHANGED = object()


class BootstrapRouteError(RuntimeError):
    """A safe-to-report rejection of a Harbor-dependent boot image route."""


class CatalogVerificationError(RuntimeError):
    """A safe-to-report rejection of full-catalog readback."""


class CacheVerificationError(RuntimeError):
    """A safe-to-report rejection of offline image cache verification."""


def run(*command, binary=False):
    if command[0] == "talosctl":
        command = (TALOSCTL, *command[1:])
    return subprocess.run(command, cwd=ROOT, check=True, capture_output=True,
                          text=not binary, timeout=180).stdout


def verify_main(expected):
    if not expected or not re.fullmatch(r"[0-9a-f]{40}", expected):
        raise RuntimeError("Execution requires the full reviewed main SHA")
    if run("git", "status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"):
        raise RuntimeError("Execution requires a clean checkout")
    if (run("git", "rev-parse", "HEAD").strip() != expected or
            run("git", "ls-remote", f"https://github.com/{REPOSITORY}.git",
                "refs/heads/main").split()[0] != expected):
        raise RuntimeError("Checkout and current main must match the reviewed SHA")


def prepull_origin_images(client, node, sources, execute):
    for source in sources:
        tagged, digest = source.rsplit("@", 1)
        repository, _ = tagged.rsplit(":", 1)
        alias = f"{repository}@{digest}"
        listed = {line.split()[1] for line in run(*client, "image", "list").splitlines()[1:] if len(line.split()) > 1}
        result = "cached"
        if alias not in listed:
            if not execute:
                print(f"{NODES[node]}: missing {alias}")
                continue
            run(*client, "image", "pull", source)
            listed = {line.split()[1] for line in run(*client, "image", "list").splitlines()[1:] if len(line.split()) > 1}
            if alias not in listed:
                raise RuntimeError("Harbor image pull did not populate the node cache")
            result = "pulled and verified"
        print(f"{NODES[node]}: {result} {alias}")


def prepull_registry_runtime(node, execute, expected, talosconfig):
    images = json.loads((ROOT / "scripts/config/harbor-runtime-images.json").read_text())["images"]
    selected = [item["source"] for item in images if item["source"].startswith(
        ("docker.io/goharbor/registry-photon:", "docker.io/goharbor/harbor-registryctl:"))]
    if {source.split("/")[2].split(":")[0] for source in selected} != {"registry-photon", "harbor-registryctl"} or any(
            not re.fullmatch(r"docker\.io/goharbor/(registry-photon|harbor-registryctl):v2\.15\.4@sha256:[0-9a-f]{64}", source)
            for source in selected):
        raise RuntimeError("The reviewed Harbor registry image scope changed")
    client = ("talosctl", "--talosconfig", str(talosconfig), "--endpoints", "10.1.0.199", "--nodes", node)
    if execute:
        verify_main(expected)
    prepull_origin_images(client, node, selected, execute)


def maintenance_images():
    components = {
        "harbor-registry": {"registry-photon", "harbor-registryctl"},
        "harbor-jobservice": {"harbor-jobservice"},
    }
    catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]
    reviewed = {item["source"] for item in catalog}
    deployments = json.loads(run("kubectl", "-n", "harbor", "get", "deployment", *components, "-o", "json"))["items"]
    if len(deployments) != len(components) or {item["metadata"]["name"] for item in deployments} != components.keys():
        raise RuntimeError("Harbor maintenance workload inventory is incomplete")
    images = []
    for item in deployments:
        pod = item["spec"]["template"]["spec"]
        names = components[item["metadata"]["name"]]
        containers = pod["containers"] + pod.get("initContainers", [])
        if len(containers) != len(names):
            raise RuntimeError("Harbor maintenance container scope changed")
        for container in containers:
            image = container["image"]
            match = re.fullmatch(r"docker\.io/goharbor/([a-z-]+):v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}", image)
            if (not match or match[1] not in names or image not in reviewed
                    or container.get("imagePullPolicy") != "IfNotPresent"):
                raise RuntimeError("Harbor maintenance requires the reviewed Docker Hub pins with IfNotPresent")
            names.remove(match[1])
            images.append(image)
    return sorted(images)


def prepull_maintenance_runtime(node, execute, expected, talosconfig):
    client = ("talosctl", "--talosconfig", str(talosconfig), "--endpoints", "10.1.0.199", "--nodes", node)
    if execute:
        verify_main(expected)
    images = maintenance_images()
    active = json.loads(run(*client, "get", "machineconfig", "v1alpha1", "-o", "json"))
    mirrors = json.loads(subprocess.run(
        ["yq", "-o=json", "select(.version == \"v1alpha1\") | .machine.registries.mirrors // {}", "-"],
        input=active["spec"], text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    docker_hub = mirrors.get("docker.io", mirrors.get("*", {}))
    endpoints = docker_hub.get("endpoints", [])
    if ((not endpoints and docker_hub.get("skipFallback", False))
            or any(endpoint.rstrip("/") != "https://registry-1.docker.io/v2" for endpoint in endpoints)):
        raise BootstrapRouteError("Harbor maintenance requires a direct Docker Hub image route")
    prepull_origin_images(client, node, images, execute)


def prepull_active_harbor_runtime(node, execute, expected, talosconfig):
    images = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]
    selected = [item["source"] for item in images if re.fullmatch(
        r"docker\.io/goharbor/[a-z-]+:v2\.15\.2@sha256:[0-9a-f]{64}", item["source"])]
    expected_names = {"harbor-core", "harbor-exporter", "harbor-jobservice", "harbor-portal",
                      "harbor-registryctl", "nginx-photon", "registry-photon",
                      "trivy-adapter-photon", "valkey-photon"}
    if {source.split("/")[-1].split(":")[0] for source in selected} != expected_names or len(selected) != 9:
        raise RuntimeError("The reviewed active Harbor runtime image scope changed")
    client = ("talosctl", "--talosconfig", str(talosconfig), "--endpoints", "10.1.0.199", "--nodes", node)
    if execute:
        verify_main(expected)
    for source in selected:
        target = "harbor.stinkyboi.com/mirror/" + source
        repository, digest = target.split(":v2.15.2@", 1)
        alias = repository + "@" + digest
        listed = {line.split()[1] for line in run(*client, "image", "list").splitlines()[1:] if len(line.split()) > 1}
        if target not in listed and alias not in listed:
            if not execute:
                print(f"{NODES[node]}: missing {target}")
                continue
            run(*client, "image", "pull", target)
            listed = {line.split()[1] for line in run(*client, "image", "list").splitlines()[1:] if len(line.split()) > 1}
            if target not in listed and alias not in listed:
                raise RuntimeError("Harbor runtime pull did not populate the node cache")
        print(f"{NODES[node]}: cached {target}")


def private_directory(path):
    """Require a canonical owner-only directory outside a Git checkout."""
    path = Path(path)
    if not path.is_absolute():
        raise RuntimeError("Registry credential directory must be absolute")
    path = Path(os.path.abspath(path))
    try:
        resolved = path.resolve(strict=True)
        info = path.lstat()
    except OSError:
        raise RuntimeError("Registry credential directory is unavailable") from None
    if (resolved != path or not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise RuntimeError("Registry credential directory must be owner-only and not a symlink")
    if (resolved.is_relative_to(ROOT)
            or any((parent / ".git").exists() for parent in (resolved, *resolved.parents))):
        raise RuntimeError("Registry credential directory must be outside Git checkouts")
    return resolved


def read_registry_auth(path):
    """Read the one robot credential from a private, non-symlinked file."""
    path = Path(path)
    if not path.is_absolute():
        raise RuntimeError("Registry credential file must be absolute")
    path = Path(os.path.abspath(path))
    private_directory(path.parent)
    try:
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid()
                or before.st_nlink != 1 or stat.S_IMODE(before.st_mode) != 0o600):
            raise ValueError
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as source:
            after = os.fstat(source.fileno())
            if (not stat.S_ISREG(after.st_mode) or after.st_uid != os.getuid()
                    or after.st_nlink != 1 or stat.S_IMODE(after.st_mode) != 0o600
                    or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)):
                raise ValueError
            raw = source.read(16385)
        if not raw or len(raw) > 16384:
            raise ValueError
        value = json.loads(raw)
        if (not isinstance(value, dict) or set(value) != {"username", "password"}
                or value.get("username") != REGISTRY_USERNAME
                or not isinstance(value.get("password"), str) or not value["password"]
                or len(value["password"].encode("utf-8")) > 4096
                or any(ord(character) < 32 or ord(character) == 127 for character in value["password"])):
            raise ValueError
        return value
    except (OSError, ValueError, UnicodeError, json.JSONDecodeError):
        raise RuntimeError("Registry credential file must be one private robot credential") from None


def write_private_text(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(value)


def write_private_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, separators=(",", ":"))


def catalog_targets(raw):
    entries = json.loads(raw)["images"]
    if not isinstance(entries, list) or not entries:
        raise CatalogVerificationError("Mirror catalog must contain images")
    targets = {}
    aliases = {}
    for entry in entries:
        match = CATALOG_SOURCE.fullmatch(entry["source"])
        if match is None:
            raise CatalogVerificationError("Mirror catalog contains an invalid pinned image")
        repository, tag, digest = match.groups()
        target = (f"mirror/{repository}", tag, digest)
        if target in targets:
            raise CatalogVerificationError("Mirror catalog contains a duplicate image")
        targets[target] = None
        for alias in (digest[7:], tag) if tag else (digest[7:],):
            if aliases.setdefault((target[0], alias), digest) != digest:
                raise CatalogVerificationError("Mirror catalog assigns conflicting digests to the same tag")
    return list(targets)


def registry_get(connection, path, authorization, accept):
    # http.client connects to the fixed TLS host without proxy settings and
    # returns redirects as responses. Never follow a redirect or OCI descriptor URL.
    connection.request("GET", path, headers={"Authorization": authorization, "Accept": accept})
    response = connection.getresponse()
    if response.status != 200:
        response.close()
        raise CatalogVerificationError("Harbor did not return HTTP 200 for a required object")
    return response


def registry_manifest(connection, base, authorization, reference, digest, size=None, media_type=None):
    path = f"{base}/manifests/{reference}"
    accept = ", ".join((*INDEX_TYPES, *MANIFEST_TYPES))
    with registry_get(connection, path, authorization, accept) as response:
        body = response.read(MAX_MANIFEST_BYTES + 1)
        content_type = response.headers.get_content_type()
    if (len(body) > MAX_MANIFEST_BYTES or (size is not None and len(body) != size)
            or "sha256:" + hashlib.sha256(body).hexdigest() != digest):
        raise CatalogVerificationError("Harbor manifest does not match its required digest or size")
    if content_type not in (*INDEX_TYPES, *MANIFEST_TYPES) or (media_type is not None and content_type != media_type):
        raise CatalogVerificationError("Harbor returned an unsupported or unexpected manifest media type")
    return body, content_type


def mirror_descriptor(descriptor):
    digest, size, media_type = (descriptor[key] for key in ("digest", "size", "mediaType"))
    if SHA256.fullmatch(digest) is None or type(size) is not int or size < 0 or not isinstance(media_type, str):
        raise CatalogVerificationError("Harbor returned an invalid OCI descriptor")
    return digest, size, media_type


def verify_mirror_target(connection, basic, repository, tag, digest):
    query = urllib.parse.urlencode({"service": "harbor-registry", "scope": f"repository:{repository}:pull"})
    with registry_get(connection, "/service/token?" + query, basic, "application/json") as response:
        body = response.read(32769)
    if len(body) > 32768:
        raise CatalogVerificationError("Harbor pull token response is too large")
    token = json.loads(body)["token"]
    if not isinstance(token, str) or not 1 <= len(token) <= 16384 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
        raise CatalogVerificationError("Harbor returned an invalid pull token")
    authorization = f"Bearer {token}"
    base = "/v2/" + urllib.parse.quote(repository, safe="/")
    pending = [(digest, None, None)]
    manifests = {}
    blobs = {}
    while pending:
        child, size, media_type = pending.pop()
        if child in manifests:
            if manifests[child] != (size, media_type):
                raise CatalogVerificationError("Harbor index contains conflicting manifest descriptors")
            continue
        body, content_type = registry_manifest(connection, base, authorization, child, child, size, media_type)
        manifests[child] = (len(body), content_type)
        document = json.loads(body)
        if document["schemaVersion"] != 2 or document.get("mediaType", content_type) != content_type:
            raise CatalogVerificationError("Harbor returned an invalid manifest document")
        if content_type in INDEX_TYPES:
            children = document["manifests"]
            if not isinstance(children, list) or not children:
                raise CatalogVerificationError("Harbor index does not contain image manifests")
            pending.extend(mirror_descriptor(item) for item in children)
            continue
        layers = document["layers"]
        if not isinstance(layers, list):
            raise CatalogVerificationError("Harbor image manifest has invalid layers")
        for item in [document["config"], *layers]:
            blob, size, _ = mirror_descriptor(item)
            if blob in blobs:
                if blobs[blob] != size:
                    raise CatalogVerificationError("Harbor manifest contains conflicting blob sizes")
                continue
            path = f"{base}/blobs/{blob}"
            remaining = size
            digest_hash = hashlib.sha256()
            with registry_get(connection, path, authorization, "application/octet-stream") as response:
                while chunk := response.read(min(1024 * 1024, remaining + 1)):
                    remaining -= len(chunk)
                    if remaining < 0:
                        break
                    digest_hash.update(chunk)
            if remaining != 0 or "sha256:" + digest_hash.hexdigest() != blob:
                raise CatalogVerificationError("Harbor blob does not match its required digest or size")
            blobs[blob] = size
    for alias in dict.fromkeys((digest[7:], tag) if tag else (digest[7:],)):
        registry_manifest(connection, base, authorization, alias, digest)


def verify_catalog(expected, registry_auth_file):
    verify_main(expected)
    registry_auth = read_registry_auth(registry_auth_file)
    secret = f"{REGISTRY_USERNAME}:{registry_auth['password']}".encode()
    basic = "Basic " + base64.b64encode(secret).decode()
    catalog = (ROOT / MIRROR_CATALOG).read_bytes()
    verifier = Path(__file__).read_bytes()
    targets = catalog_targets(catalog)
    # One connection and one catalog entry at a time. No Kubernetes API or
    # port-forward traffic is involved.
    connection = http.client.HTTPSConnection(REGISTRY_HOST, timeout=60)
    try:
        for number, target in enumerate(targets, 1):
            try:
                verify_mirror_target(connection, basic, *target)
            except CatalogVerificationError as error:
                raise CatalogVerificationError(f"Harbor catalog entry {number} of {len(targets)}: {error}") from None
            except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
                raise CatalogVerificationError(f"Harbor catalog verification failed at entry {number} of {len(targets)}") from None
    finally:
        connection.close()
    verify_main(expected)
    if catalog != (ROOT / MIRROR_CATALOG).read_bytes() or verifier != Path(__file__).read_bytes():
        raise CatalogVerificationError("Mirror catalog or verifier changed during readback")
    print(json.dumps({"kind": "harbor-mirror-catalog-readback-v1", "main_sha": expected,
                      "catalog_sha256": hashlib.sha256(catalog).hexdigest(),
                      "verifier_sha256": hashlib.sha256(verifier).hexdigest(),
                      "verified_images": len(targets)}, sort_keys=True))


def full_publication_attempt(item):
    """Require exact-attempt evidence that a push verified the full catalog."""
    run_id, attempt = item.get("id"), item.get("run_attempt")
    if type(run_id) is not int or run_id < 1 or type(attempt) is not int or attempt < 1:
        return False
    try:
        pages = json.loads(run(
            "gh", "api", "--paginate", "--slurp",
            f"repos/{REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}/jobs",
        ))
    except (subprocess.CalledProcessError, json.JSONDecodeError, TypeError, ValueError):
        return False
    if not isinstance(pages, list) or not pages:
        return False
    jobs = []
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("jobs"), list):
            return False
        if any(not isinstance(job, dict) for job in page["jobs"]):
            return False
        jobs.extend(page["jobs"])
    matching = [job for job in jobs if job.get("name") == FULL_PUBLICATION_JOB]
    return (len(matching) == 1 and matching[0].get("status") == "completed"
            and matching[0].get("conclusion") == "success" and matching[0].get("run_id") == run_id
            and matching[0].get("head_sha") == item.get("head_sha"))


def verify_copies(expected, registry_auth=None, registry_auth_file=None):
    pages = json.loads(run("gh", "api", "--paginate", "--slurp",
                           f"repos/{REPOSITORY}/actions/workflows/harbor-mirror.yml/runs"
                           "?branch=main&status=success&per_page=100"))
    published = False
    for item in (item for page in pages for item in page["workflow_runs"]):
        if (not isinstance(item, dict) or item.get("head_branch") != "main" or
                item.get("event") not in {"push", "schedule"} or item.get("status") != "completed" or
                item.get("conclusion") != "success" or not isinstance(item.get("head_sha"), str) or
                not re.fullmatch(r"[0-9a-f]{40}", item["head_sha"])):
            continue
        revision = item["head_sha"]
        event, title = item.get("event"), item.get("display_title")
        if event == "schedule":
            if title != f"Mirror all @ {revision}":
                continue
        elif event == "push":
            if title != f"Mirror push @ {revision}" or not full_publication_attempt(item):
                continue
        else:
            continue
        try:
            run("git", "merge-base", "--is-ancestor", revision, expected)
            published = all(run("git", "show", f"{revision}:{path}", binary=True) ==
                            run("git", "show", f"{expected}:{path}", binary=True) for path in (
                                "scripts/config/harbor-images.json", ".github/workflows/harbor-mirror.yml",
                                "scripts/ci/harbor-publish.sh", "scripts/ci/harbor-publication-source.sh",
                                "scripts/ci/harbor-mirror-scope.py",
                                "scripts/ci/harbor-mirror-batches.jq",
                                "scripts/ci/install-kubeconfig.sh", ".github/actions/setup-ci/action.yml",
                                ".github/actions/setup-ci/install.sh", ".github/actions/setup-ci/mise.toml", ".github/actions/setup-ci/mise.lock"))
        except subprocess.CalledProcessError:
            continue  # Missing local history or blobs cannot establish publication provenance.
        if published:
            break
    if not published:
        raise RuntimeError("No successful full-catalog Harbor mirror workflow for this publication bundle")
    if registry_auth_file is not None:
        if registry_auth is not None:
            raise RuntimeError("Registry credential inputs are ambiguous")
        registry_auth = read_registry_auth(registry_auth_file)
    images = json.loads((ROOT / MIRROR_CATALOG).read_text())["images"]
    if not images:
        raise RuntimeError("Mirror inventory is empty")
    curl = ("curl", "--disable", "--fail", "--silent", "--show-error", "--noproxy", "*",
            "--max-time", "30", "--proto", "=https")
    accept = ", ".join(("application/vnd.oci.image.index.v1+json", "application/vnd.oci.image.manifest.v1+json",
                        "application/vnd.docker.distribution.manifest.list.v2+json",
                        "application/vnd.docker.distribution.manifest.v2+json"))
    with tempfile.TemporaryDirectory(prefix="harbor-manifests-") as temporary:
        directory = Path(temporary)
        directory.chmod(0o700)
        headers = directory / "headers"
        auth_headers = None
        if registry_auth is not None:
            if (not isinstance(registry_auth, dict) or set(registry_auth) != {"username", "password"}
                    or registry_auth.get("username") != REGISTRY_USERNAME
                    or not isinstance(registry_auth.get("password"), str)):
                raise RuntimeError("Registry credential is invalid")
            auth_headers = directory / "auth-headers"
            basic = base64.b64encode(f"{REGISTRY_USERNAME}:{registry_auth['password']}".encode()).decode()
            write_private_text(auth_headers, f"Authorization: Basic {basic}\n")
        for image in images:
            source, digest = image["source"].split("@")
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise RuntimeError("Mirror inventory requires SHA-256 digests")
            repository, separator, tag = source.rpartition(":")
            if not separator or "/" in tag:
                repository, tag = source, ""
            query = urllib.parse.urlencode({"service": "harbor-registry", "scope": f"repository:mirror/{repository}:pull"})
            token_command = [*curl]
            if auth_headers is not None:
                token_command += ["--header", "@" + str(auth_headers)]
            token = json.loads(run(*token_command, "https://harbor.stinkyboi.com/service/token?" + query)).get("token")
            if not isinstance(token, str) or not 1 <= len(token) <= 16384 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                raise RuntimeError("Harbor returned an invalid Bearer token")
            if headers.exists():
                headers.unlink()
            write_private_text(headers, f"Authorization: Bearer {token}\nAccept: {accept}\n")
            destination = "https://harbor.stinkyboi.com/v2/mirror/" + urllib.parse.quote(repository, safe="/")
            for reference in (digest[7:], *([tag] if tag else [])):
                manifest = run(*curl, "--header", "@" + str(headers),
                               destination + "/manifests/" + urllib.parse.quote(reference, safe=""), binary=True)
                if "sha256:" + hashlib.sha256(manifest).hexdigest() != digest:
                    raise RuntimeError("Harbor destination manifest digest differs")
    return registry_auth


def documents(path):
    value = json.loads(run("yq", "ea", "-o=json", "-I=0",
                          ". as $item ireduce ([]; . + [$item])", str(path)))
    if not isinstance(value, list) or not value or any(not isinstance(item, dict) for item in value):
        raise RuntimeError("Invalid Talos document stream")
    return value


def image_routes_to_harbor(image, mirrors):
    first, separator, _ = image.partition("/")
    if not separator or ("." not in first and ":" not in first and first != "localhost"):
        first = "docker.io"
    registry = "docker.io" if first == "index.docker.io" else first.lower()
    mirror = mirrors.get(registry, mirrors.get("*", {}))
    endpoints = {(urllib.parse.urlsplit(endpoint).hostname or "").rstrip(".")
                 for endpoint in mirror.get("endpoints", [])}
    harbor_hosts = {REGISTRY_HOST, PRIVATE_REGISTRY_HOST["ip"]}
    return registry.split(":", 1)[0].rstrip(".") in harbor_hosts or bool(endpoints & harbor_hosts)


def bootstrap_pod_images(resources, namespace, selectors):
    """Verify the exact workload set and retain every requested image slot."""
    remaining = set(selectors)
    incomplete = f"Incomplete Harbor bootstrap workload inventory in {namespace}"
    if not isinstance(resources, list):
        raise RuntimeError(incomplete)
    for resource in resources:
        if not isinstance(resource, dict) or not isinstance(resource.get("metadata"), dict):
            raise RuntimeError(incomplete)
        kind = resource.get("kind")
        metadata = resource["metadata"]
        if (not isinstance(kind, str) or kind not in BOOTSTRAP_KINDS
                or resource.get("apiVersion") != BOOTSTRAP_KINDS[kind]
                or metadata.get("namespace") != namespace
                or not isinstance(metadata.get("name"), str)):
            raise RuntimeError(incomplete)
        selector = f"{kind.lower()}/{metadata['name']}"
        if selector not in remaining:
            raise RuntimeError(incomplete)
        remaining.remove(selector)
        owner = f"{namespace}/{selector}"
        pod = resource["spec"]["template"]["spec"]
        if not isinstance(pod, dict):
            raise RuntimeError(f"Invalid pod template for {owner}")
        names = set()
        for field in ("containers", "initContainers"):
            containers = pod.get(field, [])
            if not isinstance(containers, list) or (field == "containers" and not containers):
                raise RuntimeError(f"Invalid {field} for {owner}")
            for container in containers:
                if not isinstance(container, dict):
                    raise RuntimeError(f"Invalid {field} entry for {owner}")
                name, image = container.get("name"), container.get("image")
                if (not isinstance(name, str) or not re.fullmatch(r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?", name)
                        or name in names or not isinstance(image, str) or not BOOTSTRAP_IMAGE.fullmatch(image)):
                    raise RuntimeError(f"Invalid or duplicate {field} entry for {owner}")
                names.add(name)
                yield owner, f"{field}/{name}", image
    if remaining:
        raise RuntimeError(incomplete)


def bootstrap_daemonset_images(result, namespace, selectors):
    """Validate the complete namespace DaemonSet inventory and collect declared image slots."""
    incomplete = f"Incomplete Harbor bootstrap workload inventory in {namespace}"
    if (not isinstance(result, dict) or result.get("apiVersion") != "v1" or result.get("kind") != "List"
            or not isinstance(result.get("items"), list) or not result["items"]):
        raise RuntimeError(incomplete)
    retired_names = {selector.split("/", 1)[1] for selector in RETIRED_BOOTSTRAP_WORKLOADS}
    for resource in result["items"]:
        metadata = resource.get("metadata") if isinstance(resource, dict) else None
        name = metadata.get("name") if isinstance(metadata, dict) else None
        if isinstance(name, str) and name in retired_names:
            raise RuntimeError("Retired Harbor bootstrap workloads are still present in kube-system")
    return list(bootstrap_pod_images(result["items"], namespace, selectors))


def bootstrap_images(config):
    """Collect the Talos roots, live workload templates and committed Harbor hooks."""
    machine = config["machine"]
    role = machine["type"]
    if role not in ("worker", "controlplane"):
        raise RuntimeError("Invalid Talos node role for Harbor bootstrap inventory")
    defaults = run("talosctl", "images", "default").splitlines()

    def talos_image(component, repository, configured=""):
        if configured == "":
            matches = [image for image in defaults if image.rpartition(":")[0] == repository]
            if len(matches) != 1:
                raise RuntimeError(f"Expected one Talos default image for {component}")
            configured = matches[0]
        if not isinstance(configured, str) or not BOOTSTRAP_IMAGE.fullmatch(configured):
            raise RuntimeError(f"Invalid Talos image for {component}")
        return f"Talos {component}", "image", configured

    images = [
        talos_image("pod sandbox", "registry.k8s.io/pause"),
        talos_image("kubelet", "ghcr.io/siderolabs/kubelet", machine.get("kubelet", {}).get("image", "")),
    ]
    for component, repository in TALOS_CONTROL_PLANE_IMAGES.items():
        image = config.get("cluster", {}).get(component, {}).get("image", "")
        # Keep checking explicit references on workers without inventing control-plane defaults for them.
        if role == "controlplane" or image != "":
            images.append(talos_image(component, repository, image))
    for namespace, names in BOOTSTRAP_WORKLOADS.items():
        daemonsets = BOOTSTRAP_DAEMONSET_INVENTORIES.get(namespace, ())
        if daemonsets:
            result = json.loads(run("kubectl", "get", "daemonsets.apps", "--namespace", namespace, "-o", "json"))
            images.extend(bootstrap_daemonset_images(result, namespace, daemonsets))
            names = tuple(name for name in names if name not in daemonsets)
        result = json.loads(run("kubectl", "get", "--namespace", namespace, *names, "-o", "json"))
        if not isinstance(result, dict):
            raise RuntimeError(f"Incomplete Harbor bootstrap workload inventory in {namespace}")
        images.extend(bootstrap_pod_images(result.get("items", [result]), namespace, names))
    for filename, selector in BOOTSTRAP_HOOKS.items():
        hooks = documents(ROOT / "clusters/homelab/apps/harbor" / filename)
        images.extend(bootstrap_pod_images(hooks, "harbor", (selector,)))
    return sorted(images)


def require_independent_bootstrap(mirrors, config):
    """Refuse registry routes that make the Harbor startup path depend on Harbor."""
    blocked = {owner for owner, _, image in bootstrap_images(config) if image_routes_to_harbor(image, mirrors)}
    if blocked:
        raise BootstrapRouteError("Harbor bootstrap image routes depend on Harbor: " + ", ".join(sorted(blocked)))


def registry_auth_config(registries, registry_auth, rollback):
    """Change only this rollout's Harbor credential, preserving other hosts."""
    configs = registries.get("config", {})
    if not isinstance(configs, dict):
        raise RuntimeError("Existing registry configuration is invalid")
    result = copy.deepcopy(configs)
    harbor = result.get(REGISTRY_HOST, {})
    if not isinstance(harbor, dict):
        raise RuntimeError("Existing Harbor registry configuration is invalid")
    current = harbor.get("auth")
    if rollback:
        if current is None:
            return _UNCHANGED
        if not isinstance(current, dict) or set(current) != {"username", "password"}:
            raise RuntimeError("Existing Harbor registry credential is invalid")
        if current["username"] != REGISTRY_USERNAME:
            return _UNCHANGED
        if not isinstance(current["password"], str) or not current["password"]:
            raise RuntimeError("Existing Harbor registry credential is invalid")
        harbor.pop("auth")
        if harbor:
            result[REGISTRY_HOST] = harbor
        else:
            result.pop(REGISTRY_HOST, None)
        return result
    if registry_auth is None:
        return _UNCHANGED
    if current is not None:
        if (not isinstance(current, dict) or set(current) != {"username", "password"}
                or current.get("username") != REGISTRY_USERNAME):
            raise RuntimeError("Refusing to replace an unrelated Harbor registry credential")
    harbor["auth"] = copy.deepcopy(registry_auth)
    result[REGISTRY_HOST] = harbor
    return result


def owned_registry_auth(registries):
    """Return the existing reader credential only when this rollout owns it."""
    configs = registries.get("config", {})
    if not isinstance(configs, dict):
        raise RuntimeError("Existing registry configuration is invalid")
    harbor = configs.get(REGISTRY_HOST, {})
    if not isinstance(harbor, dict):
        raise RuntimeError("Existing Harbor registry configuration is invalid")
    auth = harbor.get("auth")
    if auth is None:
        return None
    if (not isinstance(auth, dict) or set(auth) != {"username", "password"}
            or not isinstance(auth.get("password"), str) or not auth["password"]):
        raise RuntimeError("Existing Harbor registry credential is invalid")
    return copy.deepcopy(auth) if auth["username"] == REGISTRY_USERNAME else None


def mirrors_only(before, after, wanted, registry_config=_UNCHANGED):
    original, candidate = copy.deepcopy(before), copy.deepcopy(after)
    for stream in (original, candidate):
        configs = [item for item in stream if item.get("version") == "v1alpha1"]
        if len(configs) != 1:
            raise RuntimeError("Expected exactly one v1alpha1 document")
        registries = configs[0]["machine"].setdefault("registries", {})
        if not isinstance(registries, dict):
            raise RuntimeError("Existing registry configuration is invalid")
        if stream is candidate:
            if registries.get("mirrors") != wanted:
                raise RuntimeError("Rendered registry mirrors do not match the declared patch")
            if registry_config is not _UNCHANGED and registries.get("config", {}) != registry_config:
                raise RuntimeError("Rendered Harbor registry credential does not match the declared patch")
        registries.pop("mirrors", None)
        if registry_config is not _UNCHANGED:
            registries.pop("config", None)
    if original != candidate:
        raise RuntimeError("Refusing changes outside Harbor mirrors and its owned registry credential")


def registry_hosts(entries, declaration, rollback):
    if declaration != [PRIVATE_REGISTRY_HOST]:
        raise RuntimeError("Unexpected private registry host declaration")
    result = []
    for entry in entries:
        aliases = entry["aliases"]
        if "harbor.stinkyboi.com" not in aliases:
            result.append(copy.deepcopy(entry))
            continue
        if entry["ip"] != declaration[0]["ip"]:
            raise RuntimeError("Conflicting Harbor host mapping; refusing to replace operator state")
        aliases = [alias for alias in aliases if alias != "harbor.stinkyboi.com"]
        if aliases:
            result.append({**entry, "aliases": aliases})
    return result if rollback else result + copy.deepcopy(declaration)


def require_private_registry_host(entries):
    if not isinstance(entries, list):
        raise RuntimeError("Existing Harbor hostname mapping is invalid")
    mappings = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("aliases"), list):
            raise RuntimeError("Existing Harbor hostname mapping is invalid")
        if REGISTRY_HOST in entry["aliases"]:
            mappings.append(entry)
    if mappings != [PRIVATE_REGISTRY_HOST]:
        raise RuntimeError("Executing Harbor mirror rollout requires the exact private Harbor hostname mapping")


def hosts_only(before, after, wanted):
    original, candidate = copy.deepcopy(before), copy.deepcopy(after)
    for stream in (original, candidate):
        configs = [item for item in stream if item.get("version") == "v1alpha1"]
        if len(configs) != 1:
            raise RuntimeError("Expected exactly one v1alpha1 document")
        machine = configs[0]["machine"]
        network = machine.setdefault("network", {})
        if stream is candidate and network.get("extraHostEntries", []) != wanted:
            raise RuntimeError("Rendered Harbor hostname entries do not match the declared patch")
        network.pop("extraHostEntries", None)
        if not network:
            machine.pop("network")
    if original != candidate:
        raise RuntimeError("Refusing changes outside machine.network.extraHostEntries")


def active_harbor_mirrors(machine, wanted):
    """Return whether active node config has the complete private mirror route."""
    if not isinstance(machine, dict):
        return False
    registries = machine.get("registries", {})
    if not isinstance(registries, dict) or registries.get("mirrors") != wanted:
        return False
    try:
        if owned_registry_auth(registries) is None:
            return False
    except (KeyError, TypeError, RuntimeError):
        return False
    harbor = registries.get("config", {}).get(REGISTRY_HOST, {})
    tls = harbor.get("tls", {}) if isinstance(harbor, dict) else None
    if not isinstance(tls, dict) or tls.get("insecureSkipVerify", False) is not False:
        return False
    network = machine.get("network", {})
    entries = network.get("extraHostEntries", []) if isinstance(network, dict) else []
    if not isinstance(entries, list):
        return False
    matches = [entry for entry in entries if isinstance(entry, dict)
               and isinstance(entry.get("aliases"), list) and REGISTRY_HOST in entry["aliases"]]
    return matches == [PRIVATE_REGISTRY_HOST]


def verify_registry_route():
    service = json.loads(run("kubectl", "-n", "traefik", "get", "service", "traefik-registry", "-o", "json"))
    config = service["spec"]
    if (config.get("clusterIP") != "10.96.0.50" or config.get("type") != "ClusterIP"
            or config.get("externalIPs") or len(config.get("ports", [])) != 1
            or config["ports"][0]["port"] != 443 or config["ports"][0]["targetPort"] != 9443
            or config.get("selector", {}).get("app.kubernetes.io/name") != "traefik"):
        raise RuntimeError("Private registry Service does not match its fixed node-access contract")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="harbor-node-route-") as temporary:
        with (Path(temporary) / "forward.log").open("wb") as log:
            forward = subprocess.Popen(["kubectl", "-n", "traefik", "port-forward", "--address", "127.0.0.1",
                                        "service/traefik-registry", f"{port}:443"], stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 30
                while True:
                    if forward.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("Private registry TLS port-forward did not become ready")
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=1):
                            break
                    except OSError:
                        time.sleep(0.2)
                curl = ("curl", "--disable", "--silent", "--show-error", "--noproxy", "*", "--max-time", "15",
                        "--proto", "=https", "--connect-to", f"harbor.stinkyboi.com:443:127.0.0.1:{port}")
                headers = run(*curl, "--dump-header", "-", "--output", "/dev/null", "https://harbor.stinkyboi.com/v2/")
                if (not re.search(r"^HTTP/\S+ 401\b", headers, re.MULTILINE)
                        or not re.search(r'^www-authenticate:\s*Bearer [^\r\n]*realm="https://harbor\.stinkyboi\.com/service/token"', headers, re.IGNORECASE | re.MULTILINE)):
                    raise RuntimeError("Private registry route did not preserve Harbor's TLS Bearer challenge")
                token = json.loads(run(*curl, "--fail", "https://harbor.stinkyboi.com/service/token?service=harbor-registry&scope=repository:mirror/registry.k8s.io/pause:pull"))
                if not isinstance(token.get("token"), str) or not token["token"]:
                    raise RuntimeError("Private registry token route failed")
                for url in ("https://harbor.stinkyboi.com/", "https://harbor.stinkyboi.com/api/v2.0/projects",
                            "https://grafana.stinkyboi.com/"):
                    code = run(*curl, "--connect-to", f"grafana.stinkyboi.com:443:127.0.0.1:{port}",
                               "--output", "/dev/null", "--write-out", "%{http_code}", url)
                    if code != "404":
                        raise RuntimeError("Private registry entrypoint exposes a non-registry route")
            finally:
                forward.terminate()
                try:
                    forward.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    forward.kill()
                    forward.wait()


def ready(node):
    document = json.loads(run("kubectl", "get", "node", NODES[node], "-o", "json"))
    status = document["status"]
    if (document["metadata"]["name"] != NODES[node] or
            not any(item["type"] == "InternalIP" and item["address"] == node for item in status["addresses"]) or
            not any(item["type"] == "Ready" and item["status"] == "True" for item in status["conditions"])):
        raise RuntimeError("Target node identity or Ready check failed")
    boot = status["nodeInfo"]["bootID"]
    if not boot:
        raise RuntimeError("Target node boot identity is unavailable")
    return boot


def talos_boot(client):
    boot = run(*client, "read", "/proc/sys/kernel/random/boot_id").strip()
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot):
        raise RuntimeError("Talos boot identity is unavailable")
    return boot


def reconcile(node, execute, expected, rollback, talosconfig=None, registry_host_only=False, registry_auth_file=None,
              audit=False):
    if audit and (execute or rollback or registry_host_only or registry_auth_file is not None):
        raise RuntimeError("Harbor mirror audit cannot combine with rollout options")
    if audit:
        verify_main(expected)
    if registry_auth_file is not None and registry_host_only:
        raise RuntimeError("Registry credentials cannot be combined with registry-host-only mode")
    if registry_auth_file is not None and rollback:
        raise RuntimeError("Rollback removes the owned registry credential without a credential file")
    registry_auth = read_registry_auth(registry_auth_file) if registry_auth_file is not None and not execute else None
    talosconfig = Path(talosconfig or ROOT / ".talos/talosconfig").expanduser().resolve()
    if not talosconfig.is_file():
        raise RuntimeError("The selected Talos client configuration is unavailable")
    verify_talos_client()
    if execute:
        verify_main(expected)
        if not rollback and registry_host_only:
            verify_registry_route()
    client = ["talosctl", "--talosconfig", str(talosconfig), "--endpoints", "10.1.0.199", "--nodes", node]
    # Recovery must work while Harbor-dependent Kubernetes components are down.
    def check_boot():
        return talos_boot(client) if rollback else ready(node)

    boot = check_boot()
    patch = ROOT / ("clusters/homelab/talos/patches/harbor-registry-host.yaml" if registry_host_only else
                    "clusters/homelab/talos/patches/harbor-mirrors-rollback.yaml" if rollback else
                    "clusters/homelab/talos/patches/harbor-mirrors.yaml")
    declaration = documents(patch)[0]["machine"]
    wanted = declaration["network"]["extraHostEntries"] if registry_host_only else declaration["registries"]["mirrors"]
    with tempfile.TemporaryDirectory(prefix="talos-harbor-") as temporary:
        directory = Path(temporary)
        directory.chmod(0o700)
        original, normalized, candidate = (directory / name for name in ("original.yaml", "normalized.yaml", "candidate.yaml"))

        def capture(path):
            # STATE-only boot publishes v1alpha1 but no persistent resource.
            # Read the full document stream; never silently discard staged/try state.
            stream = run(*client, "get", "machineconfig", "-o", "json").strip()
            resources = {}
            decoder = json.JSONDecoder()
            while stream:
                resource, end = decoder.raw_decode(stream)
                metadata = resource["metadata"]
                identity = metadata["id"]
                if (identity not in ("v1alpha1", "persistent") or identity in resources
                        or metadata.get("namespace") != "config"
                        or metadata.get("type") != "MachineConfigs.config.talos.dev"
                        or metadata.get("phase") != "running"
                        or not isinstance(resource.get("spec"), str)):
                    raise RuntimeError("Unexpected machine configuration resource")
                resources[identity] = resource
                stream = stream[end:].strip()
            active = resources.get("v1alpha1")
            if active is None:
                raise RuntimeError("Active machine configuration is unavailable")
            if "persistent" not in resources and active["metadata"].get("version") != 1:
                raise RuntimeError("Active configuration changed since boot without a persistent counterpart")
            path.write_text(active["spec"])
            path.chmod(0o600)
            if "persistent" in resources:
                persisted = path.with_suffix(".persistent.yaml")
                persisted.write_text(resources["persistent"]["spec"])
                persisted.chmod(0o600)
                if documents(path) != documents(persisted):
                    raise RuntimeError("Active and persistent configurations differ; resolve staged or try changes first")

        capture(original)
        if audit:
            active = documents(original)
            configs = [item for item in active if item.get("version") == "v1alpha1"]
            machine = configs[0].get("machine") if len(configs) == 1 else None
            if not active_harbor_mirrors(machine, wanted):
                print(f"{NODES[node]}: active Harbor mirror configuration does not match declaration")
                raise RuntimeError("Active Harbor mirror configuration does not match declaration")
            print(f"{NODES[node]}: active Harbor mirror configuration matches declaration")
            return
        # Normalize defaults with the same local parser, preserving every document.
        run("talosctl", "machineconfig", "patch", str(original), "--patch", "[]", "--output", str(normalized))
        before = documents(normalized)
        configs = [item for item in before if item.get("version") == "v1alpha1"]
        if len(configs) != 1:
            raise RuntimeError("Expected exactly one v1alpha1 document")
        # Strategic merge appends endpoint lists; JSON Patch replaces them on repeat/rollback.
        section = "network" if registry_host_only else "registries"
        field = "extraHostEntries" if registry_host_only else "mirrors"
        if registry_host_only:
            wanted = registry_hosts(configs[0]["machine"].get("network", {}).get("extraHostEntries", []), wanted, rollback)
        registries = configs[0]["machine"].get("registries", {})
        if not isinstance(registries, dict):
            raise RuntimeError("Existing registry configuration is invalid")
        if execute and not rollback and not registry_host_only:
            require_independent_bootstrap(wanted, configs[0])
            require_private_registry_host(configs[0]["machine"].get("network", {}).get("extraHostEntries", []))
            if registry_auth_file is not None:
                registry_auth = verify_copies(expected, registry_auth_file=registry_auth_file)
            else:
                registry_auth = owned_registry_auth(registries)
                if registry_auth is None:
                    raise RuntimeError("Executing Harbor mirror rollout requires the mirror reader credential")
                verify_copies(expected, registry_auth)
        registry_config = (_UNCHANGED if registry_host_only else
                           registry_auth_config(registries, registry_auth, rollback))
        operations = [] if section in configs[0]["machine"] else [
            {"op": "add", "path": f"/machine/{section}", "value": {}}]
        operations.append({"op": "add", "path": f"/machine/{section}/{field}", "value": wanted})
        if registry_config is not _UNCHANGED:
            if registry_config:
                operations.append({"op": "add", "path": "/machine/registries/config", "value": registry_config})
            elif "config" in registries:
                operations.append({"op": "remove", "path": "/machine/registries/config"})
        patch_file = directory / "patch.json"
        write_private_json(patch_file, operations)
        run("talosctl", "machineconfig", "patch", str(normalized), "--patch", "@" + str(patch_file), "--output", str(candidate))
        after = documents(candidate)
        if registry_host_only:
            hosts_only(before, after, wanted)
        else:
            mirrors_only(before, after, wanted, registry_config)
        run("talosctl", "validate", "--config", str(candidate), "--mode", "metal", "--strict")
        if execute:
            verify_main(expected)
            if check_boot() != boot:
                raise RuntimeError("Node rebooted during preflight")
            capture(original)
            run("talosctl", "machineconfig", "patch", str(original), "--patch", "[]", "--output", str(normalized))
            if documents(normalized) != before:
                raise RuntimeError("Machine configuration changed during preflight")
            run(*client, "apply-config", "--mode", "no-reboot", "--file", str(candidate))
            if not rollback:
                run("kubectl", "wait", "--for=condition=Ready", "node/" + NODES[node], "--timeout=120s")
            capture(original)
            run("talosctl", "machineconfig", "patch", str(original), "--patch", "[]", "--output", str(normalized))
            if documents(normalized) != after or check_boot() != boot:
                raise RuntimeError("Post-apply configuration or no-reboot verification failed")
            if not rollback:
                image = "harbor.stinkyboi.com/mirror/registry.k8s.io/pause:3.10" if registry_host_only else "registry.k8s.io/pause:3.10"
                run(*client, "image", "pull", "--namespace", "system", image)
    print(f"{NODES[node]}: {'config applied; no reboot verified' if execute else 'config validated only'} Harbor {'hostname' if registry_host_only else 'mirrors'}{' rollback' if rollback else ''}")


def verify_talos_client():
    if not re.search(r"^Talos v1\.11\.3$", run("talosctl", "version", "--client", "--short"), re.MULTILINE):
        raise RuntimeError("This rollout requires talosctl 1.11.3")


def expected_control_plane_endpoint():
    address, = [address for address, node in NODES.items() if node == "acer"]
    return f"https://{address}:6443"


def valid_bootstrap_node(node, role):
    return (isinstance(node, str) and node in NODES.values()
            and role == ("controlplane" if node == "acer" else "worker"))


def report_bootstrap_inventory(path):
    verify_talos_client()
    run("talosctl", "validate", "--config", str(path), "--mode", "metal", "--strict")
    configs = [document for document in documents(path) if document.get("version") == "v1alpha1"]
    if len(configs) != 1:
        raise RuntimeError("Expected exactly one v1alpha1 document")
    config = configs[0]
    machine = config.get("machine")
    if not isinstance(machine, dict) or machine.get("type") not in ("worker", "controlplane"):
        raise RuntimeError("Talos machine configuration has an invalid role")
    network = machine.get("network")
    if network is not None and not isinstance(network, dict):
        raise RuntimeError("Talos machine configuration has an invalid network identity")
    hostname = network.get("hostname") if isinstance(network, dict) else None
    cluster = config.get("cluster")
    control_plane = cluster.get("controlPlane") if isinstance(cluster, dict) else None
    endpoint = control_plane.get("endpoint") if isinstance(control_plane, dict) else None
    expected_endpoint = expected_control_plane_endpoint()
    if not isinstance(endpoint, str) or endpoint != expected_endpoint:
        raise RuntimeError("Talos machine configuration has an unexpected control-plane endpoint")
    # The sole control plane gets its hostname at runtime.
    node = "acer" if hostname is None and machine["type"] == "controlplane" else hostname
    if not valid_bootstrap_node(node, machine["type"]):
        raise RuntimeError("Talos node identity does not match the machine configuration role")
    images = bootstrap_images(config)
    print(json.dumps({"node": node, "machine_type": machine["type"],
                      "control_plane_endpoint": endpoint,
                      "images": [{"owner": owner, "slot": slot, "reference": image}
                                 for owner, slot, image in images]}, indent=2))


def cache_json(raw):
    def unique_object(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise CacheVerificationError("Offline verification JSON contains duplicate keys")
        return result

    try:
        document = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise CacheVerificationError("Invalid offline verification JSON") from None
    if not isinstance(document, dict):
        raise CacheVerificationError("Expected an offline verification JSON object")
    return document


@contextlib.contextmanager
def regular_cache_file(path, directory=None):
    before = os.stat(path, dir_fd=directory, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise CacheVerificationError("Offline verification requires regular files")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory), "rb") as source:
        after = os.fstat(source.fileno())
        if not stat.S_ISREG(after.st_mode) or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
            raise CacheVerificationError("Offline verification requires regular files")
        yield source


def cache_input(path):
    with regular_cache_file(path.expanduser()) as source:
        raw = source.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise CacheVerificationError("Offline verification JSON exceeds the size limit")
    return cache_json(raw)


def valid_cache_reference(reference):
    return isinstance(reference, str) and len(reference) <= 512 and BOOTSTRAP_IMAGE.fullmatch(reference) is not None


def cache_requirements(reports, maps):
    expected_nodes = set(NODES.values())
    if len(reports) != len(expected_nodes):
        raise CacheVerificationError("Exactly one Talos bootstrap inventory per node is required")
    workloads = {f"{namespace}/{selector}" for namespace, selectors in BOOTSTRAP_WORKLOADS.items()
                 for selector in selectors}
    workloads.update(f"harbor/{selector}" for selector in BOOTSTRAP_HOOKS.values())
    references = set()
    nodes = set()
    expected_endpoint = expected_control_plane_endpoint()
    for report in reports:
        node, role = report.get("node"), report.get("machine_type")
        endpoint, entries = report.get("control_plane_endpoint"), report.get("images")
        if (not valid_bootstrap_node(node, role) or node in nodes or endpoint != expected_endpoint
                or not isinstance(entries, list)):
            raise CacheVerificationError("Invalid Talos bootstrap inventory report")
        nodes.add(node)
        roots = {("Talos pod sandbox", "image"), ("Talos kubelet", "image")}
        if role == "controlplane":
            roots.update((f"Talos {component}", "image") for component in TALOS_CONTROL_PLANE_IMAGES)
        slots = set()
        owners = set()
        for row in entries:
            if not isinstance(row, dict) or set(row) != {"owner", "slot", "reference"}:
                raise CacheVerificationError("Invalid Talos bootstrap inventory entry")
            owner, slot, reference = row["owner"], row["slot"], row["reference"]
            if (not isinstance(owner, str) or not owner or not isinstance(slot, str) or not slot
                    or (owner, slot) in slots or not valid_cache_reference(reference)):
                raise CacheVerificationError("Invalid or repeated Talos bootstrap inventory entry")
            if owner in workloads:
                if not re.fullmatch(r"(?:containers|initContainers)/[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?", slot):
                    raise CacheVerificationError("Invalid workload slot in Talos bootstrap inventory")
            elif slot != "image" or owner not in {"Talos kubelet", "Talos pod sandbox",
                                                 *(f"Talos {name}" for name in TALOS_CONTROL_PLANE_IMAGES)}:
                raise CacheVerificationError("Unexpected Talos bootstrap inventory owner or slot")
            slots.add((owner, slot))
            if slot.startswith("containers/"):
                owners.add(owner)
            references.add(reference)
        if not roots <= slots or not workloads <= owners:
            raise CacheVerificationError("Talos bootstrap inventory is missing required image slots")

    if nodes != expected_nodes:
        raise CacheVerificationError("Talos bootstrap inventories do not cover every node")
    installer, mapping = maps.get("installer"), maps.get("images")
    if (set(maps) != {"installer", "images"} or not valid_cache_reference(installer)
            or not isinstance(mapping, dict) or installer not in mapping or installer in references):
        raise CacheVerificationError("Expected an installer and exact image references in the reviewed digest map")
    for reference, digest in mapping.items():
        if not valid_cache_reference(reference) or not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise CacheVerificationError("Invalid reference or SHA-256 digest in the reviewed digest map")
        pinned = reference.partition("@")[2]
        if pinned and pinned != digest:
            raise CacheVerificationError(f"Reviewed digest conflicts with pinned reference: {reference}")
    if missing := references - mapping.keys():
        raise CacheVerificationError(f"Reviewed digest missing for: {min(missing)}")
    return mapping


def cache_reference_path(reference):
    # Registryd uses the Docker-normalized repository and FAT-compatible port encoding.
    name, _, digest = reference.partition("@")
    path, separator, leaf = name.rpartition("/")
    image, _, tag = leaf.partition(":")
    repository = f"{path}/{image}" if separator else image
    first, separator, rest = repository.partition("/")
    if separator and ("." in first or ":" in first or first == "localhost"):
        registry, repository = first, rest
    else:
        registry = "docker.io"
    # Talos rewriteRegistry preserves an explicitly supplied index.docker.io.
    if registry in ("docker.io", "index.docker.io") and "/" not in repository:
        repository = "library/" + repository
    if ":" in registry:
        host, port = registry.rsplit(":", 1)
        registry = f"{host}_{port}_"
    return ("manifests", registry, *repository.split("/")), tag or ("" if digest else "latest")


@contextlib.contextmanager
def cache_subdirectory(parent, name):
    child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield child
    finally:
        os.close(child)


def cache_file(root, path, digest, size=None, *, structured=False):
    name, *tail = path
    if name not in os.listdir(root):
        kind = "directory" if tail else "file"
        raise CacheVerificationError(f"Required cache {kind} is missing")
    if tail:
        with cache_subdirectory(root, name) as child:
            return cache_file(child, tail, digest, size, structured=structured)

    computed = hashlib.sha256()
    with regular_cache_file(name, root) as source:
        file_size = os.fstat(source.fileno()).st_size
        if size is not None and file_size != size:
            raise CacheVerificationError("Cached file size differs from its descriptor")
        if structured:
            raw = source.read(MAX_MANIFEST_BYTES + 1)
            if len(raw) > MAX_MANIFEST_BYTES:
                raise CacheVerificationError("Cached JSON exceeds the size limit")
            computed.update(raw)
            length = len(raw)
        else:
            length = 0
            while chunk := source.read(1024 * 1024):
                length += len(chunk)
                if length > file_size:
                    raise CacheVerificationError("Cached file changed during verification")
                computed.update(chunk)
        if length != file_size or "sha256:" + computed.hexdigest() != digest:
            raise CacheVerificationError("Cached file bytes differ from the required digest")
    return cache_json(raw) if structured else None


def cache_descriptor(descriptor):
    if not isinstance(descriptor, dict):
        raise CacheVerificationError("Invalid cache descriptor")
    digest, size, media_type = (descriptor.get(key) for key in ("digest", "size", "mediaType"))
    if (not isinstance(digest, str) or not SHA256.fullmatch(digest) or type(size) is not int
            or size < 0 or not isinstance(media_type, str) or not media_type):
        raise CacheVerificationError("Invalid cache descriptor")
    return digest, size, media_type


def linux_amd64(platform):
    return isinstance(platform, dict) and platform.get("os") == "linux" and platform.get("architecture") == "amd64"


def verify_cached_image(root, reference, digest, verified_layers):
    repository, tag = cache_reference_path(reference)
    path = (*repository, "digest", digest.replace(":", "-"))
    manifest = cache_file(root, path, digest, structured=True)
    if tag:
        cache_file(root, (*repository, "reference", tag), digest, structured=True)
    media_type = manifest.get("mediaType")
    if type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"] != 2:
        raise CacheVerificationError("Unsupported cache manifest schema")
    if media_type in INDEX_TYPES:
        children = manifest.get("manifests")
        if not isinstance(children, list) or any(not isinstance(child, dict) for child in children):
            raise CacheVerificationError("Invalid cache image index")
        # The generator treats a missing platform as linux/amd64.
        candidates = [child for child in children if child.get("platform") is None or linux_amd64(child["platform"])]
        if len(candidates) != 1:
            raise CacheVerificationError("Cache index must identify exactly one linux/amd64 image")
        if (candidates[0].get("platform") or {}).get("variant") not in (None, "", "v1"):
            raise CacheVerificationError("Cache index requires a non-baseline amd64 variant")
        child_digest, size, media_type = cache_descriptor(candidates[0])
        child_path = (*repository, "digest", child_digest.replace(":", "-"))
        manifest = cache_file(root, child_path, child_digest, size, structured=True)
    layers = manifest.get("layers")
    if (media_type not in MANIFEST_TYPES or manifest.get("mediaType") != media_type
            or type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"] != 2
            or not isinstance(layers, list)):
        raise CacheVerificationError("Expected an OCI or Docker v2 image manifest in the cache")
    config_digest, config_size, config_type = cache_descriptor(manifest.get("config"))
    if config_type not in IMAGE_CONFIG_TYPES:
        raise CacheVerificationError("Unsupported cache image config media type")
    config = cache_file(root, ("blob", config_digest.replace(":", "-")), config_digest, config_size, structured=True)
    if not linux_amd64(config) or config.get("variant") not in (None, "", "v1"):
        raise CacheVerificationError("Cached image config does not declare linux/amd64")
    rootfs = config.get("rootfs")
    diff_ids = rootfs.get("diff_ids") if isinstance(rootfs, dict) and rootfs.get("type") == "layers" else None
    if (not isinstance(diff_ids, list) or len(diff_ids) != len(layers)
            or any(not isinstance(value, str) or not SHA256.fullmatch(value) for value in diff_ids)):
        raise CacheVerificationError("Cached image config does not describe the manifest layers")
    for descriptor in layers:
        layer, size, media_type = cache_descriptor(descriptor)
        if media_type not in IMAGE_LAYER_TYPES:
            raise CacheVerificationError("Unsupported cache image layer media type")
        if (layer, size) not in verified_layers:
            cache_file(root, ("blob", layer.replace(":", "-")), layer, size)
            verified_layers.add((layer, size))


def verify_bootstrap_cache(cache, reports, digest_map, required_references=()):
    images = cache_requirements([cache_input(report) for report in reports], cache_input(digest_map))
    for reference in required_references:
        if not valid_cache_reference(reference):
            raise CacheVerificationError("Invalid explicitly required bootstrap reference")
        if reference not in images:
            raise CacheVerificationError(f"Reviewed digest missing for explicitly required reference: {reference}")
    verified_layers = set()
    root = os.open(cache.expanduser(), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for reference, digest in sorted(images.items()):
            try:
                verify_cached_image(root, reference, digest, verified_layers)
            except CacheVerificationError as error:
                raise CacheVerificationError(f"{reference}: {error}") from None
            except OSError:
                raise CacheVerificationError(f"{reference}: required cache file is missing or unsafe") from None
    finally:
        os.close(root)
    print(f"Verified {len(images)} exact bootstrap cache references for linux/amd64")


def main():
    global TALOSCTL
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--node", choices=NODES)
    target.add_argument("--verify-catalog", action="store_true",
                        help="Read and verify every cataloged mirror image through Harbor without using Talos")
    target.add_argument("--bootstrap-inventory", type=Path, metavar="MACHINE_CONFIG",
                        help="Report bootstrap image slots from a local Talos config and live Kubernetes workloads")
    target.add_argument("--verify-bootstrap-cache", type=Path, metavar="DIRECTORY",
                        help="Verify an unpacked Talos image cache offline")
    parser.add_argument("--inventory", action="append", type=Path, metavar="REPORT",
                        help="Bootstrap inventory JSON report (repeat for each node)")
    parser.add_argument("--digest-map", type=Path, metavar="FILE", help="Reviewed offline image digest map")
    parser.add_argument("--require-reference", action="append", default=[], metavar="IMAGE",
                        help="Require a prospective exact image reference in the verified Talos cache "
                             "(repeat for each reference)")
    parser.add_argument("--talosconfig", type=Path, default=ROOT / ".talos/talosconfig",
                        help="Private Talos client config (default: repository .talos/talosconfig)")
    parser.add_argument("--talosctl", default="talosctl", help="Talos 1.11.3 executable (default: talosctl on PATH)")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--audit", action="store_true",
                        help="Read active Harbor mirror state without rendering or applying a patch")
    parser.add_argument("--expected-sha")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--registry-host-only", action="store_true",
                        help="Change only Harbor's private node hostname mapping; preserve all registry mirrors")
    prepull = parser.add_mutually_exclusive_group()
    prepull.add_argument("--prepull-registry-runtime", action="store_true",
                         help="Verify or pull both reviewed Harbor registry images into this node's CRI cache")
    prepull.add_argument("--prepull-active-harbor-runtime", action="store_true",
                         help="Verify or pull all nine active Harbor 2.15.2 images through Harbor")
    prepull.add_argument("--prepull-maintenance-runtime", action="store_true",
                         help="Verify or pull the deployed Harbor registry and Jobservice pins from Docker Hub")
    parser.add_argument("--registry-auth-file", type=Path,
                        help="Absolute 0600 robot credential file in a private directory")
    args = parser.parse_args()
    TALOSCTL = args.talosctl
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lambda signum, _: sys.exit(128 + signum))
    if args.verify_bootstrap_cache:
        if not args.inventory or not args.digest_map:
            parser.error("--verify-bootstrap-cache requires four --inventory reports and --digest-map")
        if any((args.execute, args.audit, args.expected_sha, args.rollback, args.registry_host_only,
                args.registry_auth_file, args.prepull_registry_runtime, args.prepull_active_harbor_runtime,
                args.prepull_maintenance_runtime)):
            parser.error("--verify-bootstrap-cache cannot be combined with mirror, catalog or pre-pull options")
        verify_bootstrap_cache(args.verify_bootstrap_cache, args.inventory, args.digest_map, args.require_reference)
        return
    if args.inventory or args.digest_map or args.require_reference:
        parser.error("--inventory, --digest-map and --require-reference require --verify-bootstrap-cache")
    if args.verify_catalog:
        if not args.expected_sha or not args.registry_auth_file:
            parser.error("--verify-catalog requires --expected-sha and --registry-auth-file")
        if any((args.execute, args.audit, args.rollback, args.registry_host_only, args.prepull_registry_runtime,
                args.prepull_active_harbor_runtime, args.prepull_maintenance_runtime)):
            parser.error("--verify-catalog cannot be combined with node operations")
        verify_catalog(args.expected_sha, args.registry_auth_file)
        return
    if args.bootstrap_inventory:
        if any((args.execute, args.audit, args.expected_sha, args.rollback, args.registry_host_only,
                args.registry_auth_file, args.prepull_registry_runtime, args.prepull_active_harbor_runtime,
                args.prepull_maintenance_runtime)):
            parser.error("--bootstrap-inventory cannot be combined with mirror, catalog or pre-pull options")
        report_bootstrap_inventory(args.bootstrap_inventory.expanduser().resolve())
        return
    if args.prepull_registry_runtime or args.prepull_active_harbor_runtime or args.prepull_maintenance_runtime:
        if args.audit or args.rollback or args.registry_host_only or args.registry_auth_file:
            raise RuntimeError("Registry pre-pull cannot be combined with mirror operations")
        if args.prepull_registry_runtime:
            prepull_registry_runtime(args.node, args.execute, args.expected_sha, args.talosconfig)
        elif args.prepull_maintenance_runtime:
            prepull_maintenance_runtime(args.node, args.execute, args.expected_sha, args.talosconfig)
        else:
            prepull_active_harbor_runtime(args.node, args.execute, args.expected_sha, args.talosconfig)
    else:
        reconcile(args.node, args.execute, args.expected_sha, args.rollback, args.talosconfig,
                  args.registry_host_only, args.registry_auth_file, args.audit)


if __name__ == "__main__":
    if not sys.flags.isolated:
        raise SystemExit("Run this operator command with python3 -I")
    try:
        main()
    except (BootstrapRouteError, CatalogVerificationError, CacheVerificationError) as error:
        raise SystemExit(str(error)) from None
    except (RuntimeError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError, OSError):
        raise SystemExit("Talos Harbor mirror operation failed; private command output withheld") from None
