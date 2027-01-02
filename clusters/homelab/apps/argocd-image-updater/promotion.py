"""Pod-local registry view for Image Updater's digest strategy."""

import hashlib
import json
import os
import re
import ssl
import threading
import time
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HARBOR = "harbor.stinkyboi.com"
DHI_PROXY = "proxy-dhi/"
DHI_SCAN_AUTH = Path("/dhi-scan/auth")
ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
STATE = Path("/history")
WAIT = 7 * 86400
LOCK = threading.Lock()
RELEASE = "stable-semver-"
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = re.compile(rf"v?{NUMBER}\.{NUMBER}\.{NUMBER}")
SIGNATURE = r"sha256-[0-9a-f]{64}(?:\.sig)?"
DIGEST = r"sha256:[0-9a-f]{64}"
ACCEPT = (
    "application/vnd.oci.image.index.v1+json, "
    "application/vnd.oci.image.manifest.v1+json, "
    "application/vnd.docker.distribution.manifest.list.v2+json, "
    "application/vnd.docker.distribution.manifest.v2+json"
)


def version(tag):
    """Only canonical X.Y.Z or vX.Y.Z release tags, never variants or builds."""
    if not VERSION.fullmatch(tag):
        raise ValueError("not a release")
    return tuple(map(int, tag.removeprefix("v").split(".")))


def history_path(channel):
    return STATE / hashlib.sha256(channel.encode()).hexdigest()


def select_digest(
    channel, now, digest=None, release=None, installed=(), minimum=(0, 0, 0)
):
    """Keep the latest eligible observation and all subsequent changes."""
    path = history_path(channel)
    with LOCK:
        try:
            history = json.loads(path.read_text())
        except FileNotFoundError:
            history = []
        if history and now < history[-1][0]:
            raise ValueError("clock moved backwards")
        queue = history.copy()
        if release:
            # Keep the release mapping even after a newer version becomes
            # eligible. A delayed rollout may still report an earlier digest.
            known = {item[1]: version(item[2]) for item in history}
            minimum = max([minimum, *(known[d] for d in installed)])
            if history and version(release) < version(history[-1][2]):
                raise ValueError("release list regressed")
            if not queue or queue[-1][1:] != [digest, release]:
                queue.append([now, digest, release])
        elif digest and (not queue or queue[-1][1] != digest):
            queue.append([now, digest])
        while not release and len(queue) > 1 and queue[1][0] <= now - WAIT:
            queue.pop(0)
        if queue != history:
            tmp = path.with_suffix(".tmp")
            with tmp.open("w") as stream:
                json.dump(queue, stream)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(path)
            print("history", channel, queue[-1], flush=True)
        entry = next((item for item in reversed(queue) if item[0] <= now - WAIT), None)
        if entry is None or (release and version(entry[2]) < minimum):
            return None
        approved = entry[1]
        if not re.fullmatch(DIGEST, approved):
            raise ValueError("invalid digest")
        return approved


def fetch(host, path, headers, context=None):
    # Never follow redirects with the caller's authorization header.
    conn = HTTPSConnection(host, timeout=20, context=context)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        data = response.read(16 * 1024 * 1024 + 1)
        if len(data) > 16 * 1024 * 1024:
            raise ValueError("oversized metadata")
        return response.status, response.headers, data
    finally:
        conn.close()


def kubernetes(path):
    status, _, data = fetch(
        "kubernetes.default.svc",
        path,
        {"Authorization": "Bearer " + (ACCOUNT / "token").read_text().strip()},
        ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt")),
    )
    if status != 200:
        raise ValueError("cannot read Kubernetes resource")
    return json.loads(data)


def registrations():
    resources = kubernetes(
        "/apis/argocd-image-updater.argoproj.io/v1alpha1/namespaces/argocd/imageupdaters"
    )
    for item in resources["items"]:
        spec = item["spec"]
        for ref in spec["applicationRefs"]:
            for image in ref.get("images", []):
                settings = {
                    **spec.get("commonUpdateSettings", {}),
                    **ref.get("commonUpdateSettings", {}),
                    **image.get("commonUpdateSettings", {}),
                }
                name, _, tag = image["imageName"].rpartition(":")
                if (
                    settings.get("updateStrategy") == "digest"
                    and "*" not in settings.get("ignoreTags", [])
                    and not re.fullmatch(SIGNATURE, tag)
                    and re.fullmatch(r"[\w][\w.-]{0,127}", tag, re.ASCII)
                ):
                    yield name, tag, ref["namePattern"], image, settings, item.get("status", {})


def channels(repository):
    result = {}
    for name, tag, app, image, settings, _ in registrations():
        if name == BOOTSTRAP.get(repository, HARBOR + "/" + repository):
            result.setdefault(tag, []).append((app, image, settings.get("forceUpdate", False)))
    return result


def verified(data, digest):
    if digest != "sha256:" + hashlib.sha256(data).hexdigest():
        raise ValueError("manifest digest mismatch")


def single_image(pod, name, prefix):
    (container,) = pod["containers"]
    if container["name"] != name or not container["image"].startswith(prefix):
        raise ValueError("unexpected workload container")
    return container["image"].removeprefix(prefix)


def current_images(repository, targets):
    """Check live Pods and overrides, including zero-replica Kustomize apps."""
    prefix = BOOTSTRAP.get(repository, HARBOR + "/" + repository) + ":"
    for name, image, force in targets:
        if not re.fullmatch(r"[a-z0-9][-a-z0-9]*", name):
            raise ValueError("expected an exact Application")
        app = kubernetes(
            "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/" + name
        )
        summary = app["status"].get("summary", {}).get("images", [])
        active = [ref.removeprefix(prefix) for ref in summary if ref.startswith(prefix)]
        renderer = image["manifestTargets"]
        spec = app["spec"]
        source = spec["sources"][0] if spec.get("sources") else spec["source"]
        if "kustomize" in renderer:
            if renderer["kustomize"]["name"] != prefix.removesuffix(":"):
                raise ValueError("expected exact Kustomize image")
            # CronJob images disappear from the Application summary between runs.
            if force and name == "syncstorage" and repository == RESTIC:
                namespace, job = ARCHIVES[RESTIC]
                cron = kubernetes(f"/apis/batch/v1/namespaces/{namespace}/cronjobs/{job}")
                pod = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
                active.append(single_image(pod, "backup", prefix))
            for override in source["kustomize"].get("images", []):
                if override.startswith(prefix.removesuffix(":") + "="):
                    target = override.partition("=")[2]
                    if not target.startswith(prefix):
                        raise ValueError("unexpected override repository")
                    yield target.removeprefix(prefix)
        else:
            if (
                force
                and name == "agentbox-local-path-provisioner"
                and repository == "proxy-dockerhub/rancher/local-path-provisioner"
            ):
                deployment = kubernetes(f"/apis/apps/v1/namespaces/agentbox-storage/deployments/{name}")
                pod = deployment["spec"]["template"]["spec"]
                active.append(single_image(pod, "local-path-provisioner", prefix))
            helm = renderer["helm"]
            key = helm.get("spec") or helm["tag"]
            for param in source["helm"].get("parameters", []):
                if param["name"] == key:
                    value = param["value"]
                    if helm.get("spec"):
                        if not value.startswith(prefix):
                            raise ValueError("unexpected Helm image repository")
                        value = value.removeprefix(prefix)
                    yield value
        if not active and not (force and "kustomize" in renderer and not summary):
            raise ValueError("missing installed release")
        yield from active


class HarborError(Exception):
    """Preserve Harbor's challenge and status on failed lookups."""


def manifest(base, reference, headers):
    status, fields, data = fetch(HARBOR, base + reference, {**headers, "Accept": ACCEPT})
    if status != 200:
        raise HarborError(status, fields, data)
    digest = fields["Docker-Content-Digest"]
    verified(data, digest)
    return digest, data


def manifest_digest(base, tag, headers):
    return manifest(base, tag, headers)[0]


def scanned_dhi(repository, digest):
    if not re.fullmatch(r"proxy-dhi/[a-z0-9][a-z0-9-]*", repository) or not re.fullmatch(DIGEST, digest):
        raise ValueError("invalid DHI artifact")
    name = repository.removeprefix(DHI_PROXY)
    path = f"/api/v2.0/projects/proxy-dhi/repositories/{name}/artifacts/{digest}?with_scan_overview=true"
    status, _, data = fetch(
        HARBOR, path, {"Authorization": "Basic " + DHI_SCAN_AUTH.read_text().strip()}
    )
    if status == 404:
        return None
    if status != 200:
        raise ValueError("cannot read DHI artifact scan")
    artifact = json.loads(data)
    platform = artifact.get("extra_attrs") or {}
    if artifact.get("digest") != digest or platform.get("os") != "linux" or platform.get("architecture") != "amd64":
        raise ValueError("DHI artifact differs from the expected platform and digest")
    return any(
        scan.get("scan_status") == "Success"
        and scan.get("complete_percent") == 100
        and (scan.get("scanner") or {}).get("name") == "Trivy"
        for scan in (artifact.get("scan_overview") or {}).values()
    )


def dhi_candidate(repository, tag, targets, headers):
    base = "/v2/" + repository + "/manifests/"
    status, fields, data = fetch(HARBOR, "/v2/" + repository + "/tags/list", headers)
    if status != 200:
        raise HarborError(status, fields, data)
    if tag not in (json.loads(data)["tags"] or []):
        return None
    digest, raw = manifest(base, tag, headers)
    content = json.loads(raw)
    if "manifests" in content:
        # Harbor cannot persist the upstream OCI index. Prime the exact runnable
        # manifest and let Harbor fetch its dependencies and trigger Trivy.
        digest, = [
            item["digest"]
            for item in content["manifests"]
            if item.get("platform", {}).get("os") == "linux"
            and item.get("platform", {}).get("architecture") == "amd64"
        ]
    recently_cached = scanned_dhi(repository, digest)
    if recently_cached is None and manifest_digest(base, digest, headers) != digest:
        raise ValueError("DHI proxy returned a different manifest")
    candidate = select_digest(base + tag, time.time(), digest)
    if not candidate or not (recently_cached if candidate == digest else scanned_dhi(repository, candidate)):
        return None
    # Preserve the recovery policy of the original replicated DHI channel.
    name = repository.removeprefix(DHI_PROXY)
    mirror = HARBOR_DHI_MIRRORS.get(name, "mirror/dhi.io/" + name)
    return require_recovery(mirror, tag, candidate, targets)


def stable_digest(repository, channel, targets, headers):
    """Resolve the highest stable tag through Harbor before starting its wait."""
    storage = "mirror/" + BOOTSTRAP[repository] if repository in BOOTSTRAP else repository
    suffix = NETWORK_VARIANTS.get(storage, "")
    floor = channel.removeprefix(RELEASE).removesuffix(suffix)
    minimum = version(floor)
    base = "/v2/" + storage + "/manifests/"
    status, fields, data = fetch(HARBOR, "/v2/" + storage + "/tags/list", headers)
    if status != 200:
        raise HarborError(status, fields, data)
    if fields.get("Link"):
        raise ValueError("incomplete tag list")
    tags = json.loads(data)["tags"]
    candidates = [
        release
        for tag in tags
        if tag.endswith(suffix)
        and VERSION.fullmatch(release := tag.removesuffix(suffix))
        and release.startswith("v") == floor.startswith("v")
    ]
    latest = max(candidates, key=version)
    installed = set()
    digest = manifest_digest(base, latest + suffix, headers)
    for ref in set(current_images(repository, targets)):
        tag, sep, pinned = ref.partition("@")
        if not sep or not re.fullmatch(DIGEST, pinned):
            raise ValueError("unverified installed image")
        if tag == channel:
            installed.add(pinned)
        else:
            if not tag.endswith(suffix):
                raise ValueError("installed variant mismatch")
            release = tag.removesuffix(suffix)
            minimum = max(minimum, version(release))
            if tag.startswith("v") != floor.startswith("v") or pinned != (
                digest if release == latest else manifest_digest(base, tag, headers)
            ):
                raise ValueError("installed release mismatch")
    if version(latest) < minimum:
        raise ValueError("release below installed version")
    candidate = select_digest(
        base + channel, time.time(), digest, latest, installed, minimum
    )
    if suffix:
        # Never promote an older queued digest against a newer chart or policy.
        if candidate != digest:
            return None
        if suffix == "-distroless":
            for name, image, _ in targets:
                if "helm" in image["manifestTargets"]:
                    app = kubernetes("/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/" + name)
                    if app["spec"]["sources"][0]["targetRevision"] != latest:
                        return None
        if repository in BOOTSTRAP:
            policy = kubernetes(
                "/apis/admissionregistration.k8s.io/v1/validatingadmissionpolicies/harbor-system-images"
            )
            pins = {v["name"]: v["expression"] for v in policy["spec"]["variables"]}
            expected = BOOTSTRAP[repository] + ":" + channel + "@" + candidate
            if pins.get(BOOTSTRAP_PINS[repository]) != repr(expected):
                return None
    return require_recovery(repository, channel, candidate, targets)


MEDIA = {"radarr", "sonarr", "prowlarr", "bazarr"}
MEDIA_LOCK = threading.Lock()


def media_version(name, digest, headers=None):
    """Require the same stable LinuxServer release on both Linux platforms."""
    if name not in MEDIA:
        raise ValueError("unexpected media repository")
    base = f"/v2/proxy-ghcr/linuxserver/{name}/"

    def artifact(ref, kind="manifests"):
        if not re.fullmatch(DIGEST, ref):
            raise ValueError("invalid media digest")
        status, _, data = fetch(
            HARBOR, base + kind + "/" + ref, {**(headers or {}), "Accept": ACCEPT}
        )
        if status != 200:
            raise ValueError("missing Harbor artifact")
        verified(data, ref)
        return json.loads(data)

    versions = {}
    for item in artifact(digest)["manifests"]:
        platform = item["platform"]
        arch = platform["architecture"]
        if platform["os"] != "linux" or arch not in ("amd64", "arm64"):
            continue
        config = artifact(item["digest"])["config"]["digest"]
        labels = artifact(config, "blobs")["config"]["Labels"]
        label = labels["org.opencontainers.image.version"]
        pattern = (
            r"v?(\d+\.\d+\.\d+)-ls(\d+)"
            if name == "bazarr"
            else r"(\d+\.\d+\.\d+\.\d+)-ls(\d+)"
        )
        match = re.fullmatch(pattern, label, re.ASCII)
        if not match or arch in versions:
            raise ValueError("ambiguous or non-stable media release")
        versions[arch] = tuple(map(int, match[1].split("."))) + (int(match[2]),)
    if len(versions) != 2 or versions["amd64"] != versions["arm64"]:
        raise ValueError("missing or inconsistent platform versions")
    return versions["amd64"]


def latest_success(job, now, after=None, namespace="media"):
    obj = kubernetes(f"/apis/batch/v1/namespaces/{namespace}/cronjobs/{job}")
    status = obj.get("status", {})
    if obj["spec"].get("suspend") or status.get("active"):
        return None
    if not status.get("lastScheduleTime") or not status.get("lastSuccessfulTime"):
        return None
    scheduled = datetime.fromisoformat(status["lastScheduleTime"]).timestamp()
    finished = datetime.fromisoformat(status["lastSuccessfulTime"]).timestamp()
    if not now - 30 * 3600 <= scheduled <= finished <= now:
        return None
    if after is not None and scheduled <= after:
        return None
    return finished


def backups_current(name, now):
    return media_backups_current({name}, now)


def media_backups_current(names, now):
    return all(
        latest_success(name + "-config-backup", now) is not None for name in names
    ) and (not names - {"bazarr"} or restore_current("media-postgres", now))


RESTORE_JOBS = {
    "media-postgres": ("media", "media-postgres"),
    "deluge": ("media", "deluge-config"),
}


def restore_current(name, now):
    namespace, prefix = RESTORE_JOBS[name]
    backup = latest_success(prefix + "-backup", now, namespace=namespace)
    return (
        backup is not None
        and latest_success(
            prefix + "-restore-verification", now, after=backup, namespace=namespace
        )
        is not None
    )


N8N = "proxy-ghcr/n8n-io/n8n"
FREQTRADE = "proxy-dockerhub/freqtradeorg/freqtrade"
MAINTAINERR = "proxy-ghcr/maintainerr/maintainerr"
PINCHFLAT = "proxy-ghcr/kieraneglin/pinchflat"
LANGFUSE = "proxy-dockerhub/langfuse/langfuse"
OPENCLAW = "proxy-ghcr/openclaw/openclaw"
POCKET_ID = "proxy-ghcr/pocket-id/pocket-id"
RESTIC = "proxy-dockerhub/restic/restic"
SYNCSTORAGE = "proxy-ghcr/mozilla-services/syncstorage-rs/syncserver-postgres"
ARCHIVES = {
    **dict.fromkeys(
        (SYNCSTORAGE, RESTIC),
        ("automation", "syncstorage-postgres-backup"),
    ),
    **dict.fromkeys(
        ("proxy-ghcr/immich-app/immich-server", "proxy-ghcr/immich-app/postgres"),
        ("immich", "immich-postgres-backup"),
    ),
    **dict.fromkeys(
        (
            "homelab/homelab-harbor-core",
            "homelab/dhi/nginx",
            "homelab/dhi/harbor-portal",
            "homelab/dhi/harbor-jobservice",
            "homelab/dhi/harbor-registry",
            "homelab/dhi/harbor-registryctl",
            "homelab/dhi/harbor-redis",
            "homelab/dhi/harbor-trivy-adapter",
            "homelab/dhi/harbor-exporter",
        ),
        ("harbor", "harbor-postgres-backup"),
    ),
    "proxy-dockerhub/grafana/grafana": ("monitoring", "grafana-backup"),
    "mirror/dhi.io/uptime-kuma": ("monitoring", "uptime-kuma-backup"),
    "proxy-dockerhub/seerr/seerr": ("media", "seerr-backup"),
    "proxy-ghcr/calibrain/shelfmark-lite": ("media", "shelfmark-database-backup"),
    POCKET_ID: ("pocket-id", "pocket-id-postgres-backup"),
    N8N: ("automation", "n8n-postgres-backup"),
    FREQTRADE: ("automation", "freqtrade-backup"),
    MAINTAINERR: ("media", "maintainerr-config-backup"),
    PINCHFLAT: ("media", "pinchflat-database-backup"),
    LANGFUSE: ("langfuse", "langfuse-backup"),
    OPENCLAW: ("ai", "openclaw-runtime-backup"),
    "proxy-ghcr/berriai/litellm-database": ("ai", "litellm-postgres-backup"),
}

HARBOR_DHI_MIRRORS = {
    repo.removeprefix("homelab/dhi/"): repo
    for repo in ARCHIVES
    if repo.startswith("homelab/dhi/")
}


def archive_current(repository, now):
    namespace, job = ARCHIVES[repository]
    return latest_success(job, now, namespace=namespace) is not None


def require_archive(repository, candidate):
    if (
        candidate
        and repository in ARCHIVES
        and not archive_current(repository, time.time())
    ):
        return None
    return candidate


def alert_pause(name):
    """Refresh a bounded alert via the existing Alertmanager Discord receiver."""
    conn = HTTPConnection(
        "prometheus-kube-prometheus-alertmanager.monitoring.svc", 9093, timeout=5
    )
    alert = {
        "labels": {
            "alertname": name.capitalize() + "ImageUpdatePaused",
            "namespace": "media",
            "severity": "critical",
        },
        "endsAt": (datetime.now(UTC) + timedelta(minutes=30)).isoformat(),
    }
    try:
        conn.request(
            "POST",
            "/api/v2/alerts",
            json.dumps([alert]),
            {"Content-Type": "application/json"},
        )
        if conn.getresponse().status != 200:
            raise ValueError("Alertmanager rejected pause")
    finally:
        conn.close()


def reconcile_override(name, app, old, running):
    """Correct only the tag parameter when the desired digest is already running."""
    if (
        name not in MEDIA
        or "operation" in app
        or not all(re.fullmatch(DIGEST, d) for d in (old, running))
    ):
        raise ValueError("invalid media recovery")
    source = app["spec"]["sources"][0]
    params = source["helm"]["parameters"]
    root = f"controllers.{name}.defaultContainerOptions.image."
    expected = {
        root + "repository": f"{HARBOR}/proxy-ghcr/linuxserver/{name}",
        root + "tag": "latest@" + old,
    }
    # Image Updater can also own the prepare-config init container.
    init = f"controllers.{name}.initContainers.prepare-config.image."
    allowed = set(expected) | {init + "repository", init + "tag"}
    names = [param["name"] for param in params]
    if len(set(names)) != len(names) or not set(names) <= allowed:
        raise ValueError("unexpected Helm parameters")
    if {p["name"]: p["value"] for p in params if p["name"] in expected} != expected:
        raise ValueError("unexpected Helm overrides")
    index = next(i for i, param in enumerate(params) if param["name"] == root + "tag")
    field = f"/spec/sources/0/helm/parameters/{index}/value"
    changes = [
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": app["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": field, "value": "latest@" + old},
        {"op": "replace", "path": field, "value": "latest@" + running},
    ]
    conn = HTTPSConnection(
        "kubernetes.default.svc",
        timeout=10,
        context=ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt")),
    )
    try:
        conn.request(
            "PATCH",
            "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/" + name,
            json.dumps(changes),
            {
                "Authorization": "Bearer " + (ACCOUNT / "token").read_text().strip(),
                "Content-Type": "application/json-patch+json",
            },
        )
        if conn.getresponse().status != 200:
            raise ValueError("media override changed or rejected")
    finally:
        conn.close()


def media_digest(name, candidate, headers=None):
    """Only roll back while the healthy baseline is still untouched."""
    with MEDIA_LOCK:
        path = STATE / f"media-{name}-v1.json"
        state = json.loads(path.read_text()) if path.exists() else {}

        def save(**record):
            tmp = path.with_suffix(".tmp")
            with tmp.open("w") as stream:
                json.dump(record, stream)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(path)
            print("media", name, record, flush=True)

        if state.get("paused"):
            alert_pause(name)
            return None
        app = kubernetes(
            "/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/" + name
        )
        deploy = kubernetes("/apis/apps/v1/namespaces/media/deployments/" + name)
        meta, spec, status = deploy["metadata"], deploy["spec"], deploy["status"]
        identity = [meta["uid"], meta["generation"]]
        replicas = spec["replicas"]
        ready = (
            status["observedGeneration"] == meta["generation"]
            and replicas
            == status.get("readyReplicas", 0)
            == status.get("updatedReplicas", 0)
            == status.get("replicas", 0)
            and (replicas == 1 or (name == "bazarr" and replicas == 0))
        )
        images = spec["template"]["spec"]["containers"]
        (image,) = [c["image"] for c in images if c["name"] == "app"]
        prefix = f"{HARBOR}/proxy-ghcr/linuxserver/{name}:latest@"
        current = image.removeprefix(prefix)
        if not re.fullmatch(DIGEST, current) or current == image:
            raise ValueError("unexpected media runtime image")
        params = app["spec"]["sources"][0]["helm"].get("parameters", [])
        key = f"controllers.{name}.defaultContainerOptions.image.tag"
        desired = next(
            (p["value"].removeprefix("latest@") for p in params if p["name"] == key),
            current,
        )
        observed = app["status"]
        phase = observed.get("operationState", {}).get("phase")
        healthy = (
            ready
            and observed["sync"]["status"] == "Synced"
            and observed["health"]["status"] == "Healthy"
            and phase == "Succeeded"
        )
        now = time.time()
        if state:
            previous, target = state["previous"], state["target"]
            if healthy and current == desired == target:
                save()
                return None
            failed = (
                phase in ("Failed", "Error")
                or observed["health"]["status"] == "Degraded"
                or now - state["started"] >= 1800
            )
            if failed:
                # A changed generation could have run migrations, even if the
                # replacement is now unready. Never infer safety from a probe.
                # Persist quarantine first. A restart or failed conditional
                # write must never cause a second attempt.
                save(paused=True, failed=target, previous=previous)
                try:
                    if (
                        ready
                        and identity == state["identity"]
                        and current == previous
                        and desired == target
                        and phase in ("Failed", "Error")
                        and "operation" not in app
                        and app["metadata"]["uid"] == state["app_uid"]
                        and observed["operationState"]
                        .get("syncResult", {})
                        .get("sources")
                        == app["spec"]["sources"]
                    ):
                        reconcile_override(name, app, target, previous)
                finally:
                    alert_pause(name)
                return None
            if (
                healthy
                and current == desired == previous
                and backups_current(name, now)
            ):
                return target
            return None
        if not healthy or not candidate or desired != current or candidate == current:
            return None
        release = media_version(name, candidate, headers)
        installed = media_version(name, current, headers)
        if release <= installed:
            print("media review required", name, installed, release, flush=True)
            return None
        if not backups_current(name, now):
            print("media recovery check pending", name, flush=True)
            return None
        save(
            previous=current,
            target=candidate,
            identity=identity,
            started=now,
            app_uid=app["metadata"]["uid"],
        )
        return candidate


# A tag resolves to a single digest for every active consumer, including
# init containers. Unknown consumers must declare their recovery requirements.
PYTHON = "proxy-dockerhub/library/python"
PYTHON_HELPERS = {
    "adguard",
    "argocd-image-updater",
    "devlake",
    "platform-image-policy",
    "platform-storage",
}
SHARED = {
    "proxy-ghcr/cloudnative-pg/postgresql": {
        "litellm-postgres",
        "media-postgres",
        "harbor-runtime",
        "n8n-postgres",
        "pocket-id",
        "syncstorage",
    },
    OPENCLAW: {"openclaw"},
    "proxy-dockerhub/nixos/nix": {"openclaw"},
    PYTHON: PYTHON_HELPERS | {"openclaw", "harbor-runtime", "pinchflat"},
    "mirror/dhi.io/postgres:18-debian13": {
        "harbor-runtime",
        "litellm-postgres",
        "media-postgres",
        "n8n-postgres",
        "pocket-id",
        "syncstorage",
    },
    LANGFUSE: {"langfuse"},
    "proxy-dockerhub/langfuse/langfuse-worker": {"langfuse"},
    "proxy-dockerhub/clickhouse/clickhouse-server": {"langfuse"},
    "proxy-dockerhub/pgvector/pgvector": {"langfuse"},
    "mirror/dhi.io/pgvector": {"langfuse"},
    "proxy-dockerhub/valkey/valkey": {"langfuse"},
    "proxy-dockerhub/library/postgres": {
        "harbor-runtime",
        "litellm-postgres",
        "media-postgres",
        "n8n",
        "n8n-postgres",
        "pocket-id",
    },
    "proxy-ghcr/linuxserver/deluge": {"deluge"},
    "proxy-ghcr/qdm12/gluetun": {"deluge"},
    "proxy-dockerhub/library/busybox": MEDIA
    | {"seerr", "maintainerr", "deluge", "freqtrade"},
    "proxy-dockerhub/curlimages/curl": {"grafana", "image-updater-canary"},
    "mirror/dhi.io/busybox": {"uptime-kuma"},
}
APPLICATION_ARCHIVES = {
    "openclaw": OPENCLAW,
    "langfuse": LANGFUSE,
    "harbor-runtime": "homelab/homelab-harbor-core",
    "litellm-postgres": "proxy-ghcr/berriai/litellm-database",
    "grafana": "proxy-dockerhub/grafana/grafana",
    "uptime-kuma": "mirror/dhi.io/uptime-kuma",
    "seerr": "proxy-dockerhub/seerr/seerr",
    "maintainerr": MAINTAINERR,
    "pinchflat": PINCHFLAT,
    "n8n": N8N,
    "freqtrade": FREQTRADE,
    "n8n-postgres": N8N,
    "syncstorage": SYNCSTORAGE,
    "pocket-id": POCKET_ID,
}


def require_recovery(repository, tag, candidate, targets=None):
    allowed = SHARED.get(repository, SHARED.get(f"{repository}:{tag}"))
    if not candidate or allowed is None:
        return require_archive(repository, candidate)
    if targets is None:
        targets = channels(repository).get(tag, ())
    names = {name for name, _, _ in targets}
    if not names or names - allowed:
        return None
    now = time.time()
    if not all(restore_current(name, now) for name in names & RESTORE_JOBS.keys()):
        return None
    if not media_backups_current(names & MEDIA, now):
        return None
    remaining = names - MEDIA - RESTORE_JOBS.keys() - {"image-updater-canary"}
    if repository == PYTHON:
        remaining -= PYTHON_HELPERS
    if remaining - APPLICATION_ARCHIVES.keys():
        return None
    archives = {APPLICATION_ARCHIVES[name] for name in remaining}
    return candidate if all(archive_current(repo, now) for repo in archives) else None


def delayed_digest(repository, tag, path, digest=None, headers=None):
    candidate = select_digest(path, time.time(), digest)
    name = repository.removeprefix("proxy-ghcr/linuxserver/")
    if name in MEDIA and repository == "proxy-ghcr/linuxserver/" + name:
        return media_digest(name, candidate, headers) if tag == "latest" else None
    return require_recovery(repository, tag, candidate)


# Nodes must be able to start networking without a working in-cluster registry.
# Only discovery uses the public mirror. Preserve upstream names in write-back.
BOOTSTRAP = {
    "istio/install-cni": "docker.io/istio/install-cni",
    "istio/ztunnel": "docker.io/istio/ztunnel",
    "k8snetworkplumbingwg/multus-cni": "ghcr.io/k8snetworkplumbingwg/multus-cni",
}


NETWORK_VARIANTS = {
    "mirror/ghcr.io/k8snetworkplumbingwg/multus-cni": "-thick",
    **{f"mirror/docker.io/istio/{image}": "-distroless"
       for image in ("install-cni", "ztunnel", "pilot", "proxyv2")},
}
BOOTSTRAP_PINS = {
    "istio/install-cni": "istioCni",
    "istio/ztunnel": "ztunnel",
    "k8snetworkplumbingwg/multus-cni": "multus",
}


def bootstrap_headers(mirror):
    # A client token scoped to the upstream name cannot read the mirror.
    status, _, data = fetch(
        HARBOR, "/service/token?service=harbor-registry&scope=repository:" + mirror + ":pull", {}
    )
    if status != 200:
        raise ValueError("public mirror authorization failed")
    return {"Accept": ACCEPT, "Authorization": "Bearer " + json.loads(data)["token"]}


SERVED = {}


def metrics():
    lines = ["# TYPE homelab_image_promotion_progress_timestamp_seconds gauge"]
    for name, tag, app, image, settings, status in registrations():
        if status.get("imagesManaged") == 0 and not settings.get("forceUpdate"):
            continue
        repo = name.removeprefix(HARBOR + "/") if name.startswith(HARBOR + "/") else "mirror/" + name
        path = f"/v2/{repo}/manifests/{tag}"
        try:
            first = json.loads(history_path(path).read_text())[0][0]
            progress = max(first + WAIT, SERVED.get(path, 0))
        except FileNotFoundError:
            progress = 0
        labels = f'application={json.dumps(app)},alias={json.dumps(image["alias"])}'
        lines.append(f"homelab_image_promotion_progress_timestamp_seconds{{{labels}}} {progress}")
    return "\n".join(lines) + "\n"


class Metrics(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            return self.send_error(404)
        try:
            body = metrics().encode()
        except (HTTPException, OSError, ValueError, KeyError, TypeError, IndexError):
            return self.send_error(503)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Registry(BaseHTTPRequestHandler):
    def reply(self, status, headers, data):
        self.send_response(status)
        for key in (
            "Content-Type",
            "Docker-Content-Digest",
            "WWW-Authenticate",
            "Docker-Distribution-Api-Version",
        ):
            if headers.get(key):
                self.send_header(key, headers[key])
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            self.serve_metadata()
        except HarborError as exc:
            self.reply(*exc.args)
        except (
            HTTPException,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
        ) as exc:
            self.send_error(503, type(exc).__name__)

    def serve_metadata(self):
        headers = {"Accept": ", ".join(self.headers.get_all("Accept", ["*/*"]))}
        if self.headers.get("Authorization"):
            headers["Authorization"] = self.headers["Authorization"]
        path = urlsplit(self.path).path
        if path == "/v2/":
            return self.reply(*fetch(HARBOR, path, headers))
        match = re.fullmatch(
            r"/v2/([a-z0-9][a-z0-9._/-]*)/(tags/list|manifests/[^/]+|blobs/[^/]+|referrers/[^/]+)",
            path,
        )
        if not match or ".." in path:
            return self.send_error(404)
        repository, operation = match.groups()
        storage = repository
        if repository in BOOTSTRAP:
            storage = "mirror/" + BOOTSTRAP[repository]
            headers = bootstrap_headers(storage)
            path = "/v2/" + storage + "/" + operation
        base = "/v2/" + storage + "/manifests/"
        if operation == "tags/list":
            eligible = []
            for tag, targets in channels(repository).items():
                if repository.startswith(DHI_PROXY):
                    if dhi_candidate(repository, tag, targets, headers):
                        eligible.append(tag)
                    continue
                if tag.startswith(RELEASE):
                    if stable_digest(repository, tag, targets, headers):
                        eligible.append(tag)
                    continue
                digest = manifest_digest(base, tag, headers)
                if delayed_digest(repository, tag, base + tag, digest, headers):
                    eligible.append(tag)
            return self.reply(
                200,
                {"Content-Type": "application/json"},
                json.dumps({"name": repository, "tags": eligible}).encode(),
            )
        reference = operation.split("/")[1]
        # Preserve immutable child manifests and both Cosign fallback tags.
        if (
            operation.startswith("manifests/")
            and not re.fullmatch(DIGEST, reference)
            and not re.fullmatch(SIGNATURE, reference)
        ):
            if repository.startswith(DHI_PROXY):
                targets = channels(repository).get(reference)
                reference = dhi_candidate(repository, reference, targets, headers) if targets else None
            elif reference.startswith(RELEASE):
                targets = channels(repository)[reference]
                reference = stable_digest(repository, reference, targets, headers)
            else:
                reference = delayed_digest(repository, reference, path, headers=headers)
            if not reference:
                return self.send_error(404)
            path = base + reference
        if (repository.startswith(DHI_PROXY) and operation.startswith("manifests/")
                and re.fullmatch(DIGEST, reference) and not scanned_dhi(repository, reference)):
            return self.send_error(404)
        status, fields, data = fetch(HARBOR, path, headers)
        if (
            status == 200
            and operation.startswith("manifests/")
            and re.fullmatch(DIGEST, reference)
        ):
            verified(data, reference)
            if operation != "manifests/" + reference:
                SERVED[base + operation.removeprefix("manifests/")] = time.time()
        self.reply(status, fields, data)


if __name__ == "__main__":
    monitor = ThreadingHTTPServer(("0.0.0.0", 9091), Metrics)
    threading.Thread(target=monitor.serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 5080), Registry).serve_forever()
