#!/usr/bin/env python3
"""Reconcile the fixed Harbor projects and project-scoped robots.

Run only as the repository-owned PostSync Job. Credentials come from mounted
Secret files; desired state is code, never process environment or CLI input.
Harbor 2.15.2 advertises RobotCreate.secret but ignores it in the handler, so
creation is followed by PATCH of the supplied secret. Every sync reapplies that
same secret because Harbor never returns existing password hashes for comparison.
"""

import base64
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


ENDPOINT = "http://harbor-core.harbor.svc.cluster.local"
SECRET_DIRECTORY = Path("/secrets")
REPLICATION_FILE = Path("/replication/chainguard-replication.json")
PREFIX = "robot$"
PROJECTS = {
    "homelab": {"metadata": {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true"},
                "robots": ("pull", "publisher", "scan")},
    "mirror": {"metadata": {"public": "true", "auto_scan": "true", "auto_sbom_generation": "true"},
               "robots": ("pull", "publisher")},
    "agentbox": {"metadata": {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true"},
                 "robots": ("pull", "publisher")},
}
SETTINGS = {"self_registration": False, "project_creation_restriction": "adminonly"}
PROXY_CACHES = {
    "proxy-k8s": ("https://registry.k8s.io", "docker-registry"),
    "proxy-codeberg": ("https://codeberg.org", "docker-registry"),
    "proxy-dockerhub": ("https://hub.docker.com", "docker-hub"),
    "proxy-ghcr": ("https://ghcr.io", "github-ghcr"),
    "proxy-quay": ("https://quay.io", "docker-registry"),
}
DAILY_SCAN = {"type": "Daily", "cron": "0 0 0 * * *"}
PROXY_ROBOTS = {project: ("pull",) for project in PROXY_CACHES}
PROXY_METADATA = {"public": "false", "auto_scan": "true", "auto_sbom_generation": "true"}
CHAINGUARD_REPLICATION = {
    "schedule": "0 0 * * * *",
    "source_registry": "cgr.dev",
    "paused": True,
    "rules": (
        {"repository": "chainguard/python", "source_tag": "latest",
         "destination": "homelab/chainguard/python", "override": True,
         "delete": False, "flatten": False, "access_class": "public"},
        {"repository": "chainguard/curl", "source_tag": "latest",
         "destination": "homelab/chainguard/curl", "override": True,
         "delete": False, "flatten": False, "access_class": "public"},
    ),
}
NATIVE_REGISTRY_DEFAULTS = {
    "type": "docker-registry",
    "insecure": False,
    "credential": {"type": "basic", "access_key": "", "access_secret": ""},
}
ROBOTS = {
    "pull": (("repository", "pull"),),
    "publisher": (("repository", "pull"), ("repository", "push")),
    "scan": (("artifact", "read"),),
}
SECRET_FILES = {
    ("homelab", "pull"): "robot-pull-password",
    ("homelab", "publisher"): "robot-push-password",
    ("homelab", "scan"): "robot-scan-password",
    ("mirror", "pull"): "mirror-robot-pull-password",
    ("mirror", "publisher"): "mirror-robot-push-password",
    ("agentbox", "pull"): "agentbox-robot-pull-password",
    ("agentbox", "publisher"): "agentbox-robot-push-password",
    **{(project, "pull"): f"{project}-pull-password" for project in PROXY_CACHES},
}
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_SCAN_REPOSITORIES = 1000
MAX_SCAN_ARTIFACTS = 10000
# Enable only after the protected full mirror receipt for these exact digests.
KUBERNETES_TAG_LOCK_ENABLED = False
KUBERNETES_TAG = "v1.35.9"
KUBERNETES_TAG_DIGESTS = {
    "registry.k8s.io/kube-apiserver": "sha256:32abf8e4e2ae679b35c719a04902c2ae1a98a5b8648ac034a4672e39660f8a73",
    "registry.k8s.io/kube-controller-manager": "sha256:d7e4983f79ee763f7c56226395ab9c55261ff6035df5ed23eef9bd26b63eb140",
    "registry.k8s.io/kube-scheduler": "sha256:d96574ba699bc887eeefcc05d9f7828b4df5ba75feac6f20b98097aa85d1ed22",
    "registry.k8s.io/kube-proxy": "sha256:d08adb0c8c2c68075f1e6fa6c4c82880c5af54c1686ac20d22af612082c32a31",
    "ghcr.io/siderolabs/kubelet": "sha256:40c4200b8163a952bbde447febd9822cb986b70ec785f39c4cfcb8e377b05b55",
}


class BootstrapError(Exception):
    """Safe diagnostic assembled from repository-owned text only."""


class TransportError(BootstrapError):
    """The API did not return a complete response."""


class APIError(BootstrapError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Harbor API returned HTTP {status}")


def validate_replication_policy(policy=CHAINGUARD_REPLICATION):
    """Validate exact-name, non-destructive Chainguard replication intent."""
    if policy.get("source_registry") != "cgr.dev" or policy.get("schedule") != "0 0 * * * *":
        raise BootstrapError("Chainguard replication schedule/source changed")
    if type(policy.get("paused")) is not bool or not isinstance(policy.get("rules"), (list, tuple)):
        raise BootstrapError("Chainguard replication policy is malformed")
    if not policy["rules"]:
        raise BootstrapError("Chainguard replication policy has no rules")
    repositories = set()
    destinations = set()
    for rule in policy["rules"]:
        if set(rule) != {"repository", "source_tag", "destination", "override", "delete", "flatten", "access_class"}:
            raise BootstrapError("Chainguard replication rule fields are not explicit")
        if not re.fullmatch(r"chainguard/[a-z0-9][a-z0-9.-]*", rule["repository"]):
            raise BootstrapError("Chainguard replication repository is not exact")
        if rule["destination"] != "homelab/" + rule["repository"]:
            raise BootstrapError("Chainguard destination must preserve the source path")
        if rule["repository"] in repositories or rule["destination"] in destinations:
            raise BootstrapError("Chainguard replication rules must be unique")
        repositories.add(rule["repository"])
        destinations.add(rule["destination"])
        if rule["source_tag"] != "latest" or rule["access_class"] not in {"public", "restricted"}:
            raise BootstrapError("Chainguard replication must use stable exact tags")
        if type(rule["override"]) is not bool or type(rule["delete"]) is not bool or type(rule["flatten"]) is not bool:
            raise BootstrapError("Chainguard replication flags are malformed")
        if rule["delete"] or rule["flatten"] or not rule["override"]:
            raise BootstrapError("Chainguard replication must preserve content and paths")
    return True


def desired_replication_policy(rule, source_registry_id, paused=None):
    """Build Harbor's native policy payload from one reviewed exact rule."""
    if paused is None:
        paused = CHAINGUARD_REPLICATION["paused"]
    validate_replication_policy({**CHAINGUARD_REPLICATION, "paused": paused, "rules": (rule,)})
    if type(source_registry_id) is not int or source_registry_id <= 0:
        raise BootstrapError("Chainguard source registry ID is required")
    return pull_policy(
        f"chainguard-{rule['repository'].split('/', 1)[1]}",
        "Repository-managed Chainguard import; exact stable tag",
        source_registry_id, rule["repository"], rule["source_tag"],
        rule["destination"].split("/", 1)[0], CHAINGUARD_REPLICATION["schedule"], paused,
    )


def pull_policy(name, description, source_registry_id, repository, tag, namespace, schedule, paused,
                *, override=True):
    return {
        "name": name,
        "description": description,
        "dest_namespace": namespace,
        "dest_namespace_replace_count": 0,
        "dest_registry": {"id": 0},
        "src_registry": {"id": source_registry_id},
        "trigger": {"type": "scheduled", "trigger_settings": {"cron": schedule}},
        "enabled": not paused,
        "replicate_deletion": False,
        "override": override,
        "filters": [{"type": "name", "value": repository},
                     {"type": "tag", "value": tag}],
    }


def read_replication_policy(path=None):
    path = REPLICATION_FILE if path is None else path
    try:
        policy = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        raise BootstrapError("Chainguard replication policy is unavailable") from None
    validate_replication_policy(policy)
    return policy


# Moving runtime tags stay separate from deployment pins and versioned rollback tags.
DHI_CHANNELS = (
    ("harbor-core", "2-debian13", "homelab/dhi"),
    ("harbor-exporter", "2-debian13", "homelab/dhi"),
    ("harbor-jobservice", "2-debian13", "homelab/dhi"),
    ("harbor-portal", "2-debian13", "homelab/dhi"),
    ("harbor-redis", "2-debian13", "homelab/dhi"),
    ("harbor-registry", "2-debian13", "homelab/dhi"),
    ("harbor-registryctl", "2-debian13", "homelab/dhi"),
    ("harbor-trivy-adapter", "2-debian13", "homelab/dhi"),
    ("nginx", "1-debian13", "homelab/dhi"),
    ("alertmanager", "0-debian13", "mirror/dhi.io"),
    ("busybox", "1-alpine3.24", "mirror/dhi.io"),
    ("coredns", "1-debian13", "mirror/dhi.io"),
    ("dex", "2-debian13", "mirror/dhi.io"),
    ("external-secrets", "2-debian13", "mirror/dhi.io"),
    ("kube-state-metrics", "2-debian13", "mirror/dhi.io"),
    ("metrics-server", "0-debian13", "mirror/dhi.io"),
    ("prometheus", "3-debian13", "mirror/dhi.io"),
    ("redis", "8-alpine3.24", "mirror/dhi.io"),
    ("uptime-kuma", "2-debian13", "mirror/dhi.io"),
    ("argocd", "{3.4,3.5,3.6}-debian13", "mirror/dhi.io"),
    ("mysql", "8.4-debian13", "mirror/dhi.io"),
    ("vpa-recommender", "1-debian13", "mirror/dhi.io"),
    ("postgres", "{17,18}-debian13", "mirror/dhi.io"),
    ("pgvector", "pg{16,17}-debian13", "mirror/dhi.io"),
    ("descheduler", "0.37-debian13", "mirror/dhi.io"),
    ("istio-pilot", "{1.31,1.32}-debian13", "mirror/dhi.io"),
    ("istio-proxyv2", "{1.31,1.32}-debian13", "mirror/dhi.io"),
    ("istio-install-cni", "{1.31,1.32}-debian13", "mirror/dhi.io"),
    ("ztunnel", "{1.31,1.32}-debian13", "mirror/dhi.io"),
)


def reconcile_dhi(client):
    # Preserve the original three-minute offsets, then fill unused minutes.
    minutes = (*range(1, 60, 3), *range(2, 60, 3), *range(0, 60, 3))
    if len(DHI_CHANNELS) > len(minutes):
        raise BootstrapError("No free hourly DHI replication slot")

    try:
        config = json.loads(Path("/dhi/.dockerconfigjson").read_text(encoding="utf-8"))
        auth = config["auths"]["dhi.io"]["auth"]
        user, _, token = base64.b64decode(auth, validate=True).decode().partition(":")
        if not user or not token or any(c.isspace() for c in user + token):
            raise ValueError
    except (OSError, KeyError, ValueError, TypeError):
        raise BootstrapError("Invalid DHI pull credential") from None

    desired = {"name": "dhi.io", "url": "https://dhi.io", "type": "docker-registry", "insecure": False}
    registry = find_registry(client, desired["name"])
    if registry is None:
        credential = {"type": "basic", "access_key": user, "access_secret": token}
        identifier = create_registry(client, {**desired, "credential": credential})
    else:
        identifier = registry["id"]
        current, _ = client.request("GET", f"/registries/{identifier}")
        if not registry_matches(current, desired) or current.get("ca_certificate"):
            raise BootstrapError("Unexpected DHI registry endpoint or trust settings")
        # Harbor masks secrets on read and uses flat credential fields for updates.
        client.request("PUT", f"/registries/{identifier}",
                       {"credential_type": "basic", "access_key": user, "access_secret": token},
                       json_response=False)
    verified, _ = client.request("GET", f"/registries/{identifier}")
    if not registry_matches(verified, desired) or verified.get("ca_certificate"):
        raise BootstrapError("DHI registry verification failed")

    for index, (repository, tag, namespace) in enumerate(DHI_CHANNELS):
        reconcile_pull_policy(client, pull_policy(
            f"dhi-{repository}-stable", f"Mirror dhi.io/{repository}:{tag}",
            identifier, repository, tag, namespace, f"0 {minutes[index]} * * * *",
            paused=repository in {
                "alertmanager", "busybox", "kube-state-metrics", "metrics-server", "prometheus",
                "uptime-kuma", "mysql", "vpa-recommender", "postgres", "pgvector", "descheduler",
            },
        ))

    reconcile_mesh_releases(client, identifier, "dhi", "homelab/dhi", 13, DHI_MESH_RELEASES)
    proxy_secrets = Path("/dhi-proxy")
    if (proxy_secrets / "proxy-dhi-pull-password").is_file():
        reconcile_dhi_proxy(client, identifier, proxy_secrets)


# Retain exact intermediate releases separately from moving update channels.
DHI_MESH_RELEASES = (
    ("istio-pilot", "{1.29.10,1.30.10}-debian13"),
    ("istio-proxyv2", "1.30.10-debian13"),
    ("istio-install-cni", "1.30.10-debian13"),
    ("ztunnel", "{1.29.10,1.30.10}-debian13"),
)
# No matching community DHI at these mesh versions.
UPSTREAM_MESH_RELEASES = (
    ("istio/install-cni", "1.29.10-distroless"),
    ("istio/proxyv2", "1.29.10-distroless"),
    ("istio/pilot", "1.32.2-distroless"),
)


def reconcile_mesh_releases(client, identifier, source, namespace, start, releases):
    for minute, (repository, tag) in enumerate(releases, start=start):
        reconcile_pull_policy(client, pull_policy(
            f"{source}-{repository.replace('/', '-')}-releases", f"Retain {repository}:{tag}",
            identifier, repository, tag, namespace, f"0 {minute} 17 * * *",
            paused=False, override=False,
        ))


def desired_registry(name):
    if name not in ("cgr.dev", "registry-1.docker.io"):
        raise BootstrapError("unsupported replication registry")
    return {**NATIVE_REGISTRY_DEFAULTS, "name": name, "url": f"https://{name}"}


def registry_matches(actual, desired):
    """Compare Harbor registry fields after its null-to-default normalization."""
    for key, value in desired.items():
        if key == "credential":
            continue
        actual_value = actual.get(key)
        if key == "insecure" and actual_value is None:
            actual_value = False
        if actual_value != value:
            return False
    return True


def find_registry(client, name):
    query = urllib.parse.urlencode({"name": name})
    registries, headers = client.request("GET", "/registries?" + query)
    # Harbor serializes an empty registry slice as null.
    if registries is None and headers.get("X-Total-Count") == "0":
        return None
    if not isinstance(registries, list) or len(registries) > 1:
        raise BootstrapError("Harbor upstream registry is ambiguous")
    if registries:
        registry = registries[0]
        if not isinstance(registry, dict) or registry.get("name") != name:
            raise BootstrapError("Harbor returned the wrong source registry")
        positive_id(registry.get("id"))
        return registry
    return None


def create_registry(client, desired):
    _, headers = client.request("POST", "/registries", desired, expected=(201,), json_response=False)
    return created_id(headers, "/registries")


def reconcile_registry(client, name):
    desired = desired_registry(name)
    registry = find_registry(client, name)
    if registry is None:
        identifier = create_registry(client, desired)
    else:
        identifier = registry["id"]
        if not registry_matches(registry, desired):
            client.request("PUT", f"/registries/{identifier}", desired, json_response=False)
    verified, _ = client.request("GET", f"/registries/{identifier}")
    if not isinstance(verified, dict) or not registry_matches(verified, desired):
        raise BootstrapError("Harbor source registry verification failed")
    return verified


def replication_matches(actual, desired):
    # Harbor omits false policy flags from its JSON readback.
    return all((actual.get(key) or {}).get("id", 0) == value["id"]
               if key in {"src_registry", "dest_registry"}
               else (actual.get(key) == value or (value is False and actual.get(key) is None))
               for key, value in desired.items())


def reconcile_replication(client, policy):
    """Reconcile exact native Harbor rules without deleting other policies."""
    validate_replication_policy(policy)
    source = reconcile_registry(client, policy["source_registry"])
    for rule in policy["rules"]:
        desired = desired_replication_policy(rule, source["id"], policy["paused"])
        reconcile_pull_policy(client, desired)


def reconcile_pull_policy(client, desired):
    query = urllib.parse.urlencode({"name": desired["name"]})
    policies, headers = client.request("GET", "/replication/policies?" + query)
    if policies is None and headers.get("X-Total-Count") == "0":
        policies = []
    if not isinstance(policies, list) or len(policies) > 1:
        raise BootstrapError("Harbor replication policy is missing or ambiguous")
    if not policies:
        _, headers = client.request("POST", "/replication/policies", desired,
                                    expected=(201,), json_response=False)
        identifier = created_id(headers, "/replication/policies")
    else:
        current = policies[0]
        if current.get("name") != desired["name"]:
            raise BootstrapError("Harbor returned a different replication policy")
        identifier = positive_id(current.get("id"))
        if not replication_matches(current, desired):
            client.request("PUT", f"/replication/policies/{identifier}", desired, json_response=False)
    verified, _ = client.request("GET", f"/replication/policies/{identifier}")
    if not isinstance(verified, dict) or not replication_matches(verified, desired):
        raise BootstrapError("Harbor replication policy verification failed")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the Basic credential to another endpoint.
        return None


def request_family(path):
    # Classify the route shape, never its project, repository, ID or query values.
    parts = path.partition("?")[0].removeprefix("/").split("/")
    if parts[0] == "projects":
        if parts[2:3] == ["repositories"]:
            if parts[4:5] == ["artifacts"]:
                return {5: "artifact-list", 6: "artifact-read", 7: "artifact-action"}.get(
                    len(parts), "artifacts")
            return "repositories"
        if parts[2:3] == ["immutabletagrules"]:
            return "tag-locks"
    return {
        "configurations": "configuration",
        "projects": "projects",
        "registries": "registries",
        "replication": "replication",
        "robots": "robots",
    }.get(parts[0], "other")


class Client:
    def __init__(self, admin_password, endpoint=ENDPOINT):
        self.endpoint = endpoint
        credential = base64.b64encode(f"admin:{admin_password}".encode()).decode()
        self.headers = {"Authorization": f"Basic {credential}", "Accept": "application/json"}
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, method, path, body=None, expected=(200,), json_response=True, *, readiness=False,
                transport_timeout=10):
        # Policy reconciliation and scan-summary pages can exceed ten seconds during imports.
        if path.startswith("/replication/policies") or (
            method == "GET" and path.startswith("/projects/homelab/repositories/")
            and request_family(path) == "artifact-list"
        ):
            transport_timeout = 30
        headers = dict(self.headers)
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.endpoint + "/api/v2.0" + path,
                                     data=data, headers=headers, method=method)
        started = time.monotonic_ns()
        phase = "open"
        try:
            with self.opener.open(req, timeout=transport_timeout) as response:
                status = response.status
                phase = "body-read"
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                phase = "response-close"
                response_headers = response.headers
        except urllib.error.HTTPError as error:
            status = error.code
            error.close()
            if status == 404 and 404 in expected:
                return None, {}
            raise APIError(status) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            family = "readiness" if readiness else request_family(path)
            elapsed_ms = (time.monotonic_ns() - started) // 1_000_000
            print(f"Harbor API transport diagnostic: family={family} phase={phase} elapsed_ms={elapsed_ms}",
                  file=sys.stderr)
            raise TransportError("Harbor API connection failed") from None
        if status not in expected:
            raise APIError(status)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise BootstrapError("Harbor API response exceeded the size limit")
        if not json_response:
            return None, response_headers
        try:
            return json.loads(raw), response_headers
        except (ValueError, UnicodeError):
            raise BootstrapError("Harbor API returned malformed JSON") from None


def positive_id(value):
    if type(value) is not int or value <= 0:
        raise BootstrapError("Harbor returned an invalid object ID")
    return value


def created_id(headers, path):
    # Harbor returns an empty 201 body; Location identifies the object to verify.
    match = re.fullmatch(re.escape("/api/v2.0" + path) + r"/([1-9][0-9]*)", headers.get("Location", ""))
    if not match:
        raise BootstrapError("Harbor create response lacks a valid object location")
    return int(match[1])


def config_values(document):
    if not isinstance(document, dict):
        raise BootstrapError("Harbor configuration response is not an object")
    values = {}
    for key in (*SETTINGS, "robot_name_prefix"):
        entry = document.get(key)
        if not isinstance(entry, dict) or "value" not in entry:
            raise BootstrapError("Harbor configuration response lacks required settings")
        values[key] = entry["value"]
    if type(values["self_registration"]) is not bool or values["project_creation_restriction"] not in (
        "adminonly", "everyone"
    ):
        raise BootstrapError("Harbor configuration response has invalid setting types")
    if values["robot_name_prefix"] != PREFIX:
        raise BootstrapError("Harbor robot prefix does not match the declared credential contract")
    return values


def read_project(client, project_name, *, proxy=False):
    project, _ = client.request("GET", f"/projects/{project_name}", expected=(200, 404))
    if project is None:
        return None
    if not isinstance(project, dict) or project.get("name") != project_name:
        raise BootstrapError("Harbor returned the wrong project")
    positive_id(project.get("project_id"))
    if proxy:
        positive_id(project.get("registry_id"))
    elif project.get("registry_id") not in (None, 0):
        raise BootstrapError("Harbor project must not be a proxy cache")
    metadata = project.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("public") not in ("true", "false"):
        raise BootstrapError("Harbor project lacks a valid privacy setting")
    return project


def reconcile_dhi_proxy(client, registry_id, secrets):
    name = "proxy-dhi"
    project = read_project(client, name, proxy=True)
    if project is None:
        client.request(
            "POST", "/projects",
            {"project_name": name, "registry_id": registry_id, "metadata": PROXY_METADATA},
            expected=(201,), json_response=False,
        )
        project = read_project(client, name, proxy=True)
    if project["registry_id"] != registry_id or project["metadata"]["public"] != "false":
        raise BootstrapError("DHI proxy registry or privacy setting differs")
    if any(project["metadata"].get(key) != value for key, value in PROXY_METADATA.items()):
        client.request("PUT", f"/projects/{name}", {"metadata": PROXY_METADATA}, json_response=False)
        project = read_project(client, name, proxy=True)
    if any(project["metadata"].get(key) != value for key, value in PROXY_METADATA.items()):
        raise BootstrapError("DHI proxy scan policy failed verification")

    # DHI platform manifests are untagged. The default proxy policy expires
    # entries after seven days, including digests that workloads still pin.
    retention_id = positive_id(int(project["metadata"]["retention_id"]))
    path = f"/retentions/{retention_id}"
    retention, _ = client.request("GET", path)
    if retention["scope"] != {"level": "project", "ref": project["project_id"]}:
        raise BootstrapError("DHI retention policy belongs to a different project")
    if retention["trigger"]["kind"] == "Schedule":
        client.request("PUT", path, {**retention, "trigger": {"kind": "Manual"}}, json_response=False)
    verified, _ = client.request("GET", path)
    if verified["trigger"]["kind"] != "Manual":
        raise BootstrapError("DHI proxy retention can still expire pinned digests")

    passwords = {role: read_secret(f"proxy-dhi-{role}-password", secrets) for role in ("pull", "scan")}
    if len(set(passwords.values())) != len(passwords):
        raise BootstrapError("DHI proxy robots require separate credentials")
    robots = read_robots(client, project["project_id"])
    for role, password in passwords.items():
        reconcile_robot(client, name, role, robots.get(robot_name(role, name)), password)


def verify_proxy_registry(registry, desired, identifier):
    if (not isinstance(registry, dict) or registry.get("id") != identifier
            or not registry_matches(registry, desired)):
        raise BootstrapError("Harbor proxy endpoint does not match its declared upstream")
    credential = registry.get("credential") or {}
    if (not isinstance(credential, dict) or credential.get("access_key")
            or credential.get("access_secret") or registry.get("ca_certificate")):
        raise BootstrapError("Harbor proxy endpoint must use anonymous upstream TLS")


def reconcile_proxy_caches(client):
    caches = []
    for name, (url, provider) in PROXY_CACHES.items():
        desired = {"name": name, "url": url, "type": provider, "insecure": False}
        registry = find_registry(client, name)
        project = read_project(client, name, proxy=True)
        identifier = registry["id"] if registry else None
        if identifier is not None:
            registry, _ = client.request("GET", f"/registries/{identifier}")
            verify_proxy_registry(registry, desired, identifier)
        if project and project["registry_id"] != identifier:
            raise BootstrapError("Harbor proxy project is linked to a different upstream")
        caches.append((name, desired, identifier, project))

    for name, desired, identifier, project in caches:
        if identifier is None:
            identifier = create_registry(client, desired)
            registry, _ = client.request("GET", f"/registries/{identifier}")
            verify_proxy_registry(registry, desired, identifier)
        if project is None:
            client.request("POST", "/projects", {"project_name": name, "registry_id": identifier,
                                                   "metadata": PROXY_METADATA},
                           expected=(201,), json_response=False)
        elif any(project["metadata"].get(key) != value for key, value in PROXY_METADATA.items()):
            client.request("PUT", f"/projects/{name}", {"metadata": PROXY_METADATA}, json_response=False)
        verified = read_project(client, name, proxy=True)
        if (verified is None or verified["registry_id"] != identifier
                or any(verified["metadata"].get(key) != value for key, value in PROXY_METADATA.items())):
            raise BootstrapError("Harbor proxy project verification failed")
        if name == "proxy-ghcr":
            reconcile_pull_policy(client, pull_policy(
                "n8n-stable", "Mirror the stable n8n channel for Argo CD Image Updater",
                identifier, "n8n-io/n8n", "stable", "mirror", "0 */10 * * * *", paused=True,
            ))
            # Preserve staggered schedules for rollback without repopulating mirror.
            for minute, (repository, tag) in enumerate((
                ("linuxserver/bazarr", "latest"),
                ("linuxserver/deluge", "latest"),
                ("linuxserver/prowlarr", "latest"),
                ("linuxserver/radarr", "latest"),
                ("linuxserver/sonarr", "latest"),
                ("renovatebot/renovate", "latest"),
                ("home-assistant/home-assistant", "stable"),
                ("toeverything/affine", "stable"),
                ("immich-app/immich-server", "release"),
            ), start=1):
                reconcile_pull_policy(client, pull_policy(
                    repository.replace("/", "-") + "-stable",
                    f"Mirror the stable {repository} channel for Argo CD Image Updater",
                    identifier, repository, tag, "mirror", f"0 {minute}/10 * * * *", paused=True,
                ))


def kubernetes_tag_artifact(client, repository, expected_digest, immutable=False):
    encoded = urllib.parse.quote(urllib.parse.quote(repository, safe=""), safe="")
    path = f"/projects/mirror/repositories/{encoded}/artifacts/{KUBERNETES_TAG}"
    artifact, _ = client.request("GET", path + "?with_tag=true&with_immutable_status=true")
    tags = artifact.get("tags") if isinstance(artifact, dict) else None
    if (not isinstance(artifact, dict) or artifact.get("digest") != expected_digest or
            not isinstance(tags, list) or
            len([tag for tag in tags if isinstance(tag, dict) and tag.get("name") == KUBERNETES_TAG and
                 (not immutable or tag.get("immutable") is True)]) != 1):
        raise BootstrapError("Kubernetes mirror tag does not match the reviewed digest or lock")


def mirror_immutable_rule(repository, tag, project_id):
    return {"project_id": positive_id(project_id), "priority": 0, "disabled": False,
            "action": "immutable", "template": "immutable_template",
            "tag_selectors": [{"kind": "doublestar", "decoration": "matches", "pattern": tag}],
            "scope_selectors": {"repository": [
                {"kind": "doublestar", "decoration": "repoMatches", "pattern": repository}]}}


def reconcile_mirror_tag_locks(client, project_id):
    locks = [mirror_immutable_rule("helm/**", "**", project_id)]
    if KUBERNETES_TAG_LOCK_ENABLED:
        if any(not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
               for digest in KUBERNETES_TAG_DIGESTS.values()):
            raise BootstrapError("Kubernetes mirror digest pin is invalid")
        # Inspect every alias before the first write: a wrong alias must remain repairable.
        for repository, digest in KUBERNETES_TAG_DIGESTS.items():
            kubernetes_tag_artifact(client, repository, digest)
            locks.append(mirror_immutable_rule(repository, KUBERNETES_TAG, project_id))
    path = "/projects/mirror/immutabletagrules"
    rules = read_immutable_rules(client, path)
    planned = []
    for desired in locks:
        matches = [rule for rule in rules if rule.get("tag_selectors") == desired["tag_selectors"] and
                   rule.get("scope_selectors") == desired["scope_selectors"]]
        if len(matches) > 1:
            raise BootstrapError("Harbor mirror tag lock is ambiguous")
        rule = matches[0] if matches else None
        if rule and any(rule.get(key) != value for key, value in desired.items()
                        if key not in ("disabled", "project_id")):
            raise BootstrapError("Harbor mirror tag lock differs from reviewed policy")
        planned.append((desired, rule))
    if len(rules) + sum(rule is None for _, rule in planned) > 15:
        raise BootstrapError("Harbor immutability rule capacity is exhausted")
    for desired, rule in planned:
        if rule:
            if rule.get("disabled") is not False:
                client.request("PUT", f"{path}/{rule['id']}", {**desired, "id": rule["id"]},
                               json_response=False)
        else:
            client.request("POST", path, desired, expected=(201,), json_response=False)
        rules = read_immutable_rules(client, path)
        if sum(all(rule.get(key) == value for key, value in desired.items()
                   if key != "project_id") for rule in rules) != 1:
            raise BootstrapError("Harbor mirror tag lock readback failed")
    if KUBERNETES_TAG_LOCK_ENABLED:
        for repository, digest in KUBERNETES_TAG_DIGESTS.items():
            kubernetes_tag_artifact(client, repository, digest, immutable=True)


def read_immutable_rules(client, path):
    # Harbor can omit zero-value fields in the Swagger response.
    return [{"disabled": False, "priority": 0, **rule}
            for rule in read_pages(client, path, {}, max_count=15)]


def robot_name(name, project_name):
    return f"{PREFIX}{project_name}+{name}"


def read_page(client, url):
    # A Core rollout can interrupt a single page after many successful reads.
    # Repeat only that GET. The caller still checks totals, IDs and page sizes.
    for delay in (1, 2):
        try:
            return client.request("GET", url)
        except APIError as error:
            if error.status not in (502, 503, 504):
                raise
        except TransportError:
            pass
        time.sleep(delay)
    return client.request("GET", url)


def read_pages(client, path, parameters, max_count=None, page_size=100, *, id_key="id"):
    objects = []
    seen_ids = set()
    expected_total = None
    count = 0
    page = 1
    while True:
        query = urllib.parse.urlencode({**parameters, "page": page, "page_size": page_size})
        document, headers = read_page(client, path + "?" + query)
        try:
            total = int(headers.get("X-Total-Count", ""))
        except (ValueError, TypeError):
            raise BootstrapError("Harbor object list lacks a valid total count") from None
        if total < 0 or (max_count is not None and total > max_count) or (
            expected_total is not None and total != expected_total
        ):
            raise BootstrapError("Harbor object listing changed or exceeded its bounded limit")
        expected_total = total
        # Harbor's Go handler serializes an empty result slice as null.
        if document is None and total == 0:
            document = []
        if not isinstance(document, list) or len(document) > page_size:
            raise BootstrapError("Harbor object listing is malformed")
        for item in document:
            if not isinstance(item, dict):
                raise BootstrapError("Harbor object listing contains an invalid object")
            identifier = positive_id(item.get(id_key))
            if identifier in seen_ids:
                raise BootstrapError("Harbor object listing is ambiguous")
            seen_ids.add(identifier)
            objects.append(item)
        count += len(document)
        if count == total:
            return objects
        if not document or count > total:
            raise BootstrapError("Harbor object pagination is inconsistent")
        page += 1


def read_robots(client, project_id):
    # Harbor defaults /robots to system robots; project filtering is explicit.
    robots = {}
    for robot in read_pages(client, "/robots", {"q": f"Level=project,ProjectID={project_id}"}, max_count=1000):
        name = robot.get("name")
        if not isinstance(name, str) or name in robots:
            raise BootstrapError("Harbor robot listing is ambiguous")
        robots[name] = robot
    return robots


def missing_image_scan(artifact, scan_type):
    attributes = artifact.get("extra_attrs") or {}
    return (artifact.get("type") == "IMAGE" and artifact.get("media_type") in (
        "application/vnd.oci.image.config.v1+json", "application/vnd.docker.container.image.v1+json"
    ) and isinstance(attributes, dict) and all(
        isinstance(attributes.get(key), str) and attributes[key] not in ("", "unknown")
        for key in ("os", "architecture")
    ) and artifact.get("scan_overview" if scan_type == "vulnerability" else "sbom_overview") in (None, {}))


def backfill_scans(client):
    # Only private application image manifests: scanning an index would also
    # rescan its already-scanned children. Signatures/attestations are excluded.
    pending = []
    inventoried = 0
    for repository in read_pages(client, "/projects/homelab/repositories", {"sort": "id"},
                                 max_count=MAX_SCAN_REPOSITORIES):
        name = repository.get("name")
        if not isinstance(name, str) or not name.startswith("homelab/"):
            raise BootstrapError("Harbor returned the wrong image repository")
        relative = name.removeprefix("homelab/")
        if not relative:
            raise BootstrapError("Harbor returned the wrong image repository")
        encoded = urllib.parse.quote(urllib.parse.quote(relative, safe=""), safe="")
        path = f"/projects/homelab/repositories/{encoded}/artifacts"
        # Scan-summary assembly exceeds the request timeout on large pages.
        artifacts = read_pages(client, path, {"sort": "id", "with_scan_overview": "true",
                                              "with_sbom_overview": "true",
                                              "with_accessory": "true", "with_tag": "false"},
                               max_count=MAX_SCAN_ARTIFACTS, page_size=10)
        inventoried += len(artifacts)
        if inventoried > MAX_SCAN_ARTIFACTS:
            raise BootstrapError("Harbor image scan inventory exceeds its fixed limit")
        accessories = {item["artifact_id"] for artifact in artifacts
                       for item in (artifact.get("accessories") or [])}
        for artifact in artifacts:
            missing = [scan_type for scan_type in ("vulnerability", "sbom")
                       if missing_image_scan(artifact, scan_type)]
            if artifact["id"] in accessories or not missing:
                continue
            digest = artifact.get("digest")
            if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise BootstrapError("Harbor returned an invalid image digest")
            pending.append((f"{path}/{digest}", artifact["id"], missing))
    queued = {"vulnerability": 0, "sbom": 0}
    for path, identifier, missing in pending:
        # A push or another bootstrap may have started scanning since listing.
        artifact, _ = client.request("GET", path + "?with_scan_overview=true&with_sbom_overview=true")
        if not isinstance(artifact, dict) or artifact.get("id") != identifier or (
            artifact.get("digest") != path.rsplit("/", 1)[1]
        ):
            raise BootstrapError("Harbor returned the wrong image artifact")
        for scan_type in missing:
            if missing_image_scan(artifact, scan_type):
                client.request("POST", path + "/scan", {"scan_type": scan_type},
                               expected=(202,), json_response=False)
                queued[scan_type] += 1
    print(f"Harbor queued {queued['vulnerability']} missing vulnerability scans and "
          f"{queued['sbom']} missing SBOM generations for homelab images.")


def permissions(name, project_name):
    return [{"kind": "project", "namespace": project_name,
             "access": [{"resource": resource, "action": action, "effect": "allow"}
                        for resource, action in ROBOTS[name]]}]


def validate_robot(robot, name, project_name, identifier=None):
    if not isinstance(robot, dict) or robot.get("name") != robot_name(name, project_name):
        raise BootstrapError("Harbor returned the wrong robot name")
    actual_id = positive_id(robot.get("id"))
    if identifier is not None and actual_id != identifier:
        raise BootstrapError("Harbor returned the wrong robot ID")
    if robot.get("level") != "project" or robot.get("editable") is not True:
        raise BootstrapError("Harbor robot is not an editable project robot")
    scopes = robot.get("permissions")
    if not isinstance(scopes, list) or len(scopes) != 1 or not isinstance(scopes[0], dict):
        raise BootstrapError("Harbor robot has an ambiguous permission scope")
    if scopes[0].get("kind") != "project" or scopes[0].get("namespace") != project_name:
        raise BootstrapError("Harbor robot belongs to a different permission scope")
    access = scopes[0].get("access")
    if not isinstance(access, list) or any(not isinstance(item, dict) for item in access):
        raise BootstrapError("Harbor robot permissions are malformed")
    return actual_id


def desired_robot(name, project_name):
    return {"name": robot_name(name, project_name), "level": "project", "duration": -1,
            "description": f"Repository-managed {project_name} {name} robot", "disable": False,
            "permissions": permissions(name, project_name)}


def robot_matches(robot, desired):
    # API permission order is not stable; implicit effect means allow.
    actual = robot["permissions"][0]["access"]
    wanted = desired["permissions"][0]["access"]
    def normalize(items):
        return sorted(json.dumps({**item, "effect": item.get("effect") or "allow"},
                                 sort_keys=True) for item in items)
    return all(robot.get(key) == value for key, value in desired.items() if key != "permissions") and (
        normalize(actual) == normalize(wanted)
    )


def reconcile_robot(client, project_name, name, robot, password):
    desired = desired_robot(name, project_name)
    if robot is None:
        created, _ = client.request("POST", "/robots", {**desired, "name": name}, expected=(201,))
        if not isinstance(created, dict) or created.get("name") != robot_name(name, project_name):
            raise BootstrapError("Harbor created an unexpected robot")
        identifier = positive_id(created.get("id"))
    else:
        identifier = validate_robot(robot, name, project_name)
    path = f"/robots/{identifier}"
    # Re-read by immutable ID before mutating credentials or permissions.
    robot, _ = client.request("GET", path)
    validate_robot(robot, name, project_name, identifier)
    if not robot_matches(robot, desired):
        client.request("PUT", path, desired, json_response=False)
    client.request("PATCH", path, {"secret": password}, transport_timeout=30)
    verified, _ = client.request("GET", path)
    validate_robot(verified, name, project_name, identifier)
    if not robot_matches(verified, desired):
        raise BootstrapError("Harbor robot desired-state verification failed")


def reconcile_daily_scan(client):
    path = "/system/scanAll/schedule"
    # Harbor's PUT upserts the schedule and preserves an identical entry.
    client.request("PUT", path, {"schedule": DAILY_SCAN}, json_response=False)
    response, _ = client.request("GET", path)
    schedule = response.get("schedule") if isinstance(response, dict) else None
    if not isinstance(schedule, dict) or any(schedule.get(key) != value for key, value in DAILY_SCAN.items()):
        raise BootstrapError("Harbor daily scan schedule verification failed")


def reconcile_reader(client):
    # Pin the enrolled Pocket ID user. Never transfer access to a reused name.
    user, _ = client.request("GET", "/users/4", expected=(200, 404))
    if user is None:
        return
    if user.get("username") != "themanofrod" or not user.get("oidc_user_meta"):
        raise BootstrapError("Harbor reader identity changed")
    if user["sysadmin_flag"]:
        client.request("PUT", "/users/4/sysadmin", {"sysadmin_flag": False}, json_response=False)
        user, _ = client.request("GET", "/users/4")
        if user["sysadmin_flag"]:
            raise BootstrapError("Harbor reader still has administrator access")

    guest = 3
    for project in read_pages(client, "/projects", {}, id_key="project_id"):
        path = f"/projects/{project['project_id']}/members"
        members = read_pages(client, path, {})
        member = next((m for m in members if m["entity_type"] == "u" and m["entity_id"] == 4), None)
        if member is None:
            client.request("POST", path, {"role_id": guest, "member_user": {"user_id": 4}},
                           expected=(201,), json_response=False)
        elif member["role_id"] != guest:
            client.request("PUT", f"{path}/{member['id']}", {"role_id": guest}, json_response=False)
        else:
            continue
        if not any(m["entity_type"] == "u" and m["entity_id"] == 4 and m["role_id"] == guest
                   for m in read_pages(client, path, {})):
            raise BootstrapError("Harbor reader membership verification failed")


def reconcile(client, robot_passwords, replication_policy=None):
    # Finish the relevant read-only identity and schema checks before writing.
    print("Harbor bootstrap is checking project and robot policies.", flush=True)
    config, _ = client.request("GET", "/configurations")
    current = config_values(config)
    projects = {}
    project_robots = {}
    for project_name, settings in PROJECTS.items():
        project = read_project(client, project_name)
        projects[project_name] = project
        robots = read_robots(client, project["project_id"]) if project else {}
        project_robots[project_name] = robots
        for name in settings["robots"]:
            robot = robots.get(robot_name(name, project_name))
            if robot:
                validate_robot(robot, name, project_name)

    changes = {key: value for key, value in SETTINGS.items() if current[key] != value}
    if changes:
        client.request("PUT", "/configurations", changes, json_response=False)
    for project_name, settings in PROJECTS.items():
        project = projects[project_name]
        metadata = settings["metadata"]
        if project is None:
            client.request("POST", "/projects", {"project_name": project_name, "metadata": metadata},
                           expected=(201,), json_response=False)
        elif any(project["metadata"].get(key) != value for key, value in metadata.items()):
            client.request("PUT", f"/projects/{project_name}", {"metadata": metadata},
                           json_response=False)
        project = read_project(client, project_name)
        if project is None or any(project["metadata"].get(key) != value for key, value in metadata.items()):
            raise BootstrapError("Harbor project privacy or automatic scanning verification failed")
        projects[project_name] = project

        robots = project_robots[project_name]
        for name in settings["robots"]:
            reconcile_robot(client, project_name, name, robots.get(robot_name(name, project_name)),
                            robot_passwords[(project_name, name)])

    config, _ = client.request("GET", "/configurations")
    current = config_values(config)
    if any(current[key] != value for key, value in SETTINGS.items()):
        raise BootstrapError("Harbor configuration verification failed")
    print("Harbor bootstrap is reconciling tag locks, replication, and proxy caches.", flush=True)
    reconcile_mirror_tag_locks(client, projects["mirror"]["project_id"])
    if replication_policy is not None:
        reconcile_replication(client, replication_policy)
    # Docker Hub's catalog denies anonymous page two. The native Registry V2
    # adapter resolves an exact repository directly without listing the namespace.
    docker = reconcile_registry(client, "registry-1.docker.io")
    reconcile_pull_policy(client, pull_policy(
        "python-alpine-stable", "Mirror the official stable Python Alpine runtime",
        docker["id"], "library/python", "alpine", "mirror", "0 5/10 * * * *", paused=True,
    ))
    reconcile_mesh_releases(client, docker["id"], "dockerhub", "mirror/docker.io", 10,
                            UPSTREAM_MESH_RELEASES)
    reconcile_proxy_caches(client)
    print("Harbor homelab and agentbox are private, mirror is public; project-scoped robots reconciled.")
    proxy_robots = {}
    for project_name, names in PROXY_ROBOTS.items():
        project = read_project(client, project_name, proxy=True)
        if project is None:
            raise BootstrapError("Harbor proxy project is missing")
        robots = read_robots(client, project["project_id"])
        for name in names:
            robot = robots.get(robot_name(name, project_name))
            if robot is not None:
                validate_robot(robot, name, project_name)
            proxy_robots[(project_name, name)] = robot
    for (project_name, name), robot in proxy_robots.items():
        reconcile_robot(client, project_name, name, robot, robot_passwords[(project_name, name)])
    reconcile_reader(client)
    reconcile_daily_scan(client)
    print("Harbor reconciled project credentials and verified the daily scan schedule.", flush=True)



def read_secret(name, directory=SECRET_DIRECTORY):
    try:
        value = (directory / name).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise BootstrapError("A required Harbor credential file is unavailable") from None
    if not 8 <= len(value) <= 128 or any(char.isspace() for char in value):
        raise BootstrapError("A Harbor credential has an invalid length or whitespace")
    if name != "admin-password" and not all(re.search(pattern, value) for pattern in ("[a-z]", "[A-Z]", "[0-9]")):
        raise BootstrapError("A Harbor robot credential lacks required character classes")
    return value


def main(args=()):
    backfill = tuple(args) == ("--backfill-scans",)
    operation = "Harbor scan backfill" if backfill else "Harbor bootstrap"
    try:
        if tuple(args) == ("--sync-dhi",):
            operation = "Harbor DHI sync"
            reconcile_dhi(Client(read_secret("admin-password")))
            count = len(DHI_CHANNELS) + len(DHI_MESH_RELEASES)
            print(f"Verified DHI registry and {count} scheduled pull policies.")
            return 0
        if backfill:
            client = Client(read_secret("admin-password"))
            project = read_project(client, "homelab")
            metadata = PROJECTS["homelab"]["metadata"]
            if project is None or any(project["metadata"].get(key) != value for key, value in metadata.items()):
                raise BootstrapError("Harbor private project scan policy is not ready")
            print("Harbor scan backfill is checking retained image reports.", flush=True)
            backfill_scans(client)
            return 0
        if args:
            raise BootstrapError("Harbor bootstrap mode is invalid")
        read_replication_policy()
        admin_password = read_secret("admin-password")
        passwords = {name: read_secret(filename) for name, filename in SECRET_FILES.items()}
        if len(set(passwords.values())) != len(passwords):
            raise BootstrapError("Harbor robots require separate credentials")
        client = Client(admin_password)
        # Retry only transient reads. Auth/schema/write failures never trigger a
        # fallback identity or a retry that might duplicate a created resource.
        for attempt in range(12):
            try:
                config, _ = client.request("GET", "/configurations", readiness=True)
                config_values(config)
                break
            except APIError as error:
                if error.status not in (502, 503, 504) or attempt == 11:
                    raise
            except TransportError:
                if attempt == 11:
                    raise
            time.sleep(5)
        print("Harbor bootstrap verified API readiness.", flush=True)
        reconcile(client, passwords, read_replication_policy())
    except BootstrapError as error:
        print(f"{operation} failed: {error}", file=sys.stderr)
        return 1
    except Exception:
        # Do not print exception repr, response bodies, headers, or tracebacks:
        # all can contain credentials supplied by Harbor or mounted secrets.
        print(f"{operation} failed: unexpected local error", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
