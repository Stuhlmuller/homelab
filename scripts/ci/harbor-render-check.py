#!/usr/bin/env python3
"""Check cold-start prerequisites in the combined Harbor Helm/Kustomize render.

Read a JSON array from stdin. This checks declared availability and Argo sync
ordering; controller readiness and registry acceptance still need live checks.
"""

import argparse
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path


NAMESPACE = "harbor"
WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "Pod"}
PREREQUISITES = {"Secret", "ConfigMap", "PersistentVolumeClaim"}
PHASES = {"PreSync": 0, "Sync": 1, "PostSync": 2}
MAX_INPUT_BYTES = 4 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUTOMATION = ROOT / "clusters/homelab/apps/harbor/image-automation.json"
DEFAULT_STATE = ROOT / "scripts/config/image-automation-state.json"
DEFAULT_CHAINGUARD_REPLICATION = ROOT / "clusters/homelab/apps/harbor/chainguard-replication.json"
DEFAULT_CHAINGUARD_CATALOG = ROOT / "scripts/config/harbor-chainguard-images.json"
NATIVE_RECEIPT_SPEC = importlib.util.spec_from_file_location(
    "harbor_native_chainguard_receipt", Path(__file__).with_name("harbor-native-chainguard-receipt.py")
)
NATIVE_RECEIPT = importlib.util.module_from_spec(NATIVE_RECEIPT_SPEC)
NATIVE_RECEIPT_SPEC.loader.exec_module(NATIVE_RECEIPT)
NATIVE_RECEIPT_IMPORT_SPEC = importlib.util.spec_from_file_location(
    "harbor_native_chainguard_receipt_import",
    Path(__file__).with_name("harbor-native-chainguard-receipt-import.py"),
)
NATIVE_RECEIPT_IMPORT = importlib.util.module_from_spec(NATIVE_RECEIPT_IMPORT_SPEC)
NATIVE_RECEIPT_IMPORT_SPEC.loader.exec_module(NATIVE_RECEIPT_IMPORT)
HARBOR_PULL_SECRET = "harbor-pull"
CORE_ACCOUNT = "harbor-core"
CORE_REPOSITORY = "harbor.stinkyboi.com/homelab/homelab-harbor-core"
DOCKERHUB_READER_NAME = "harbor-proxy-dockerhub-pull"
ECR_READER = "harbor-core-ecr-reader"
ECR_PULL = "harbor-core-ecr-pull"
ECR_ACCOUNT = "harbor-core-bootstrap"
ECR_API = "generators.external-secrets.io/v1alpha1"
ECR_REGISTRY = "716182248480.dkr.ecr.us-west-2.amazonaws.com"
ECR_DOCKER_CONFIG = ('{"auths":{"' + ECR_REGISTRY + '":{"auth":"'
                     '{{ printf "%s:%s" .username .password | b64enc }}"}}}')
HARBOR_PULL_PARAMETER = "/homelab/harbor/robot-pull-password"
EXCLUSIVE_BATCH_LABEL = "homelab.stuhlmuller.dev/batch"
BATCH_MEMORY_LABEL = "homelab.stuhlmuller.dev/batch-memory"
HARBOR_BATCH_CRONJOBS = {"harbor-postgres-backup", "harbor-scan-backfill"}
HARBOR_PULL_TEMPLATE = (
    '{"auths":{"harbor.stinkyboi.com":{"username":"robot$homelab+pull",'
    '"password":{{ .password | toJson }},"auth":"'
    '{{ printf "robot$homelab+pull:%s" .password | b64enc }}"}}}'
)


def identity(resource):
    metadata = resource.get("metadata", {})
    return (resource.get("kind"), metadata.get("namespace") or NAMESPACE, metadata.get("name"))


def label(key):
    kind, namespace, name = key
    return f"{kind} {namespace}/{name}"


def sync_order(resource):
    annotations = resource.get("metadata", {}).get("annotations", {}) or {}
    hook = annotations.get("argocd.argoproj.io/hook", "Sync")
    if hook in {"Skip", "SyncFail", "PostDelete"}:
        return None  # These resources do not run during a successful installation.
    if hook not in PHASES:
        raise ValueError(f"{label(identity(resource))} has an unsupported sync hook")
    try:
        wave = int(annotations.get("argocd.argoproj.io/sync-wave", "0"))
    except (TypeError, ValueError):
        raise ValueError(f"{label(identity(resource))} has an invalid sync wave") from None
    return PHASES[hook], wave


def pod_template(resource):
    if resource["kind"] == "Pod":
        return resource
    spec = resource.get("spec", {})
    if resource["kind"] == "CronJob":
        spec = spec.get("jobTemplate", {}).get("spec", {})
    return spec.get("template", {})


def pod_spec(resource):
    return pod_template(resource).get("spec", {})


def required_references(pod):
    """Only Kubernetes references that can block these pods from starting."""
    references = set()

    def add(kind, reference, name_key="name"):
        if reference is not None and reference.get("optional") is not True:
            references.add((kind, reference.get(name_key)))

    for volume in pod.get("volumes", []):
        add("Secret", volume.get("secret"), "secretName")
        add("ConfigMap", volume.get("configMap"))
        add("PersistentVolumeClaim", volume.get("persistentVolumeClaim"), "claimName")
        for source in volume.get("projected", {}).get("sources", []):
            add("Secret", source.get("secret"))
            add("ConfigMap", source.get("configMap"))
    for reference in pod.get("imagePullSecrets", []):
        add("Secret", reference)
    for field in ("containers", "initContainers", "ephemeralContainers"):
        for container in pod.get(field, []):
            for variable in container.get("env", []):
                source = variable.get("valueFrom", {})
                add("Secret", source.get("secretKeyRef"))
                add("ConfigMap", source.get("configMapKeyRef"))
            for source in container.get("envFrom", []):
                add("Secret", source.get("secretRef"))
                add("ConfigMap", source.get("configMapRef"))
    return references


def validate(resources):
    if not isinstance(resources, list) or len(resources) > 1000:
        raise ValueError("expected a JSON array of at most 1000 rendered resources")
    if any(not isinstance(resource, dict) for resource in resources):
        raise ValueError("every rendered resource must be a JSON object")
    providers = {}
    workloads = []
    errors = []
    for resource in resources:
        key = identity(resource)
        kind, namespace, name = key
        if namespace != NAMESPACE:
            continue
        if kind not in PREREQUISITES | WORKLOADS | {"ExternalSecret", "Certificate"}:
            continue
        if not isinstance(name, str) or not name:
            raise ValueError("a Harbor prerequisite or workload lacks metadata.name")
        order = sync_order(resource)
        if order is None:
            continue
        if kind in WORKLOADS:
            workloads.append((resource, order))
        produced = None
        if kind in PREREQUISITES:
            produced = key
        elif kind == "ExternalSecret":
            target = resource.get("spec", {}).get("target", {})
            # Merge/None do not create a missing Secret on a fresh cluster.
            if target.get("creationPolicy", "Owner") in {"Owner", "Orphan"}:
                produced = ("Secret", namespace, target.get("name") or name)
        elif kind == "Certificate":
            produced = ("Secret", namespace, resource.get("spec", {}).get("secretName"))
        if produced is not None:
            if not isinstance(produced[2], str) or not produced[2]:
                errors.append(f"{label(key)} has no target Secret name")
            elif produced in providers:
                errors.append(f"{label(produced)} has multiple producers in the combined render")
            else:
                providers[produced] = (order, key)
    if not workloads:
        errors.append("the combined render contains no Harbor workloads")
    for resource, consumer_order in workloads:
        consumer = label(identity(resource))
        pod = pod_spec(resource)
        if not pod.get("containers"):
            errors.append(f"{consumer} has no rendered pod containers")
        for kind, name in sorted(required_references(pod), key=lambda ref: (ref[0], str(ref[1]))):
            prerequisite = (kind, NAMESPACE, name)
            if prerequisite not in providers:
                errors.append(f"{consumer} requires {label(prerequisite)}, absent from the combined render")
                continue
            producer_order, producer = providers[prerequisite]
            if producer_order > consumer_order:
                errors.append(
                    f"{consumer} requires {label(prerequisite)} before its producer "
                    f"{label(producer)} is applied (phase/wave {producer_order} > {consumer_order})"
                )
    return errors


def postgres_storage_errors(resources):
    key = ("StatefulSet", NAMESPACE, "harbor-postgres")
    matches = [resource for resource in resources if identity(resource) == key]
    if len(matches) != 1:
        return ["Harbor requires exactly one PostgreSQL StatefulSet"]
    pod = pod_spec(matches[0])
    data = [volume for volume in pod.get("volumes", []) if volume.get("name") == "data"]
    claim = {"name": "data", "persistentVolumeClaim": {"claimName": "harbor-postgres-qnap"}}
    if data != [claim]:
        return ["Harbor PostgreSQL data must use the retained QNAP claim"]
    security = pod.get("securityContext", {})
    if any(security.get(field) != 65534 for field in ("runAsUser", "runAsGroup", "fsGroup")):
        return ["Harbor PostgreSQL must use the QNAP guest UID and GID"]
    return []


def batch_placement_errors(resources):
    expected_rule = {
        "topologyKey": "kubernetes.io/hostname",
        "namespaceSelector": {},
        "labelSelector": {"matchLabels": {EXCLUSIVE_BATCH_LABEL: "exclusive"}},
    }
    expected_affinity = {"podAntiAffinity": {
        "requiredDuringSchedulingIgnoredDuringExecution": [expected_rule],
    }}
    errors = []
    required = [("CronJob", NAMESPACE, name) for name in sorted(HARBOR_BATCH_CRONJOBS)]
    required.append(("Job", NAMESPACE, "harbor-postgres-backup-initial"))
    jobs_by_key = {key: [] for key in required}
    for resource in resources:
        key = identity(resource)
        if key in jobs_by_key:
            jobs_by_key[key].append(resource)
    for key, matches in jobs_by_key.items():
        if len(matches) != 1:
            errors.append(f"Harbor requires exactly one {label(key)}")
            continue
        job = matches[0]
        if job.get("metadata", {}).get("labels", {}).get(EXCLUSIVE_BATCH_LABEL) != "exclusive":
            errors.append(f"{label(key)} must join the shared exclusive batch")
        template = pod_template(job)
        pod = template.get("spec", {})
        if pod.get("nodeSelector") != {BATCH_MEMORY_LABEL: "6gi-plus"}:
            errors.append(f"{label(key)} must target 6gi-plus batch-memory nodes")
        if template.get("metadata", {}).get("labels", {}).get(EXCLUSIVE_BATCH_LABEL) != "exclusive":
            errors.append(f"{label(key)} Pod template must carry the shared exclusive batch label")
        if pod.get("affinity") != expected_affinity:
            errors.append(f"{label(key)} must use the shared cross-namespace hostname anti-affinity")
    return errors


def maintenance_fence_errors(resources):
    stopped = ("harbor-core", "harbor-registry", "harbor-jobservice", "harbor-exporter")
    expected = {
        **{("Deployment", name): (("spec", "replicas"), 0) for name in stopped},
        ("StatefulSet", "harbor-postgres"): (("spec", "replicas"), 1),
        ("CronJob", "harbor-postgres-backup"): (("spec", "suspend"), True),
        ("CronJob", "harbor-scan-backfill"): (("spec", "suspend"), True),
        ("Job", "harbor-bootstrap"): (("metadata", "annotations", "argocd.argoproj.io/hook"), "Skip"),
        ("Job", "harbor-postgres-backup-initial"): (("metadata", "annotations", "argocd.argoproj.io/hook"), "Skip"),
    }
    indexed = {}
    for resource in resources:
        indexed.setdefault(identity(resource), []).append(resource)
    errors = []
    for (kind, name), (fields, wanted) in expected.items():
        key = (kind, NAMESPACE, name)
        matches = indexed.get(key, [])
        if len(matches) != 1:
            errors.append(f"maintenance fence requires exactly one {label(key)}")
            continue
        value = matches[0]
        for field in fields:
            value = value.get(field) if isinstance(value, dict) else None
        if type(value) is not type(wanted) or value != wanted:
            errors.append(f"maintenance fence requires {label(key)} {'.'.join(fields)} = {wanted}")
    return errors


def _images(value):
    if isinstance(value, dict):
        for key in ("containers", "initContainers", "ephemeralContainers"):
            for container in value.get(key, []):
                image = container.get("image")
                if isinstance(image, str):
                    yield image
        for child in value.values():
            yield from _images(child)
    elif isinstance(value, list):
        for child in value:
            yield from _images(child)


def image_repository(image):
    return image.split("@", 1)[0].rsplit(":", 1)[0]


def harbor_pull_secret_errors(resources):
    """Require the staged native Harbor credential and keep pull credentials kubelet-only."""
    providers = [resource for resource in resources
                 if resource.get("kind") == "ExternalSecret"
                 and identity(resource) == ("ExternalSecret", NAMESPACE, HARBOR_PULL_SECRET)]
    errors = []
    if len(providers) != 1:
        errors.append(f"expected one ExternalSecret {NAMESPACE}/{HARBOR_PULL_SECRET}")
    else:
        secret = providers[0]
        spec = secret.get("spec", {})
        revision = secret.get("metadata", {}).get("annotations", {}).get(
            "homelab.stuhlmuller.dev/generated-secret-revision")
        if spec.get("refreshPolicy") != "OnChange" or not revision:
            errors.append("Harbor pull auth must retain its generated-secret revision refresh contract")
        if spec.get("secretStoreRef") != {"kind": "ClusterSecretStore", "name": "aws-ssm"}:
            errors.append("Harbor pull auth must use the aws-ssm ClusterSecretStore")
        if spec.get("data") != [{"secretKey": "password", "remoteRef": {
                "key": HARBOR_PULL_PARAMETER, "conversionStrategy": "Default",
                "decodingStrategy": "None", "metadataPolicy": "None"}}] or spec.get("dataFrom"):
            errors.append("Harbor pull auth must read only the Harbor pull-password parameter")
        target = spec.get("target", {})
        if (target.get("name") != HARBOR_PULL_SECRET or target.get("creationPolicy") != "Owner"
                or target.get("deletionPolicy") != "Retain"):
            errors.append("Harbor pull auth must own and retain its target Secret")
        template = target.get("template", {})
        if (template.get("engineVersion") != "v2" or template.get("mergePolicy", "Replace") != "Replace"
                or template.get("type") != "kubernetes.io/dockerconfigjson"
                or template.get("data") != {".dockerconfigjson": HARBOR_PULL_TEMPLATE}
                or template.get("templateFrom")):
            errors.append("Harbor pull auth must render only the read-only robot Docker config")
        if sync_order(secret) != (PHASES["Sync"], -5):
            errors.append("Harbor pull auth must precede Harbor workloads at sync wave -5")
    pull_credentials = {HARBOR_PULL_SECRET, DOCKERHUB_READER_NAME, ECR_READER, ECR_PULL}
    for resource in resources:
        if resource.get("kind") not in WORKLOADS or identity(resource)[1] != NAMESPACE:
            continue
        pod = pod_spec(resource)
        for volume in pod.get("volumes", []):
            refs = [volume.get("secret", {}).get("secretName")]
            refs += [source.get("secret", {}).get("name")
                     for source in volume.get("projected", {}).get("sources", [])]
            if protected := pull_credentials.intersection(refs):
                errors.append(f"{label(identity(resource))} must not mount {', '.join(sorted(protected))}")
        containers = pod.get("containers", []) + pod.get("initContainers", [])
        containers += pod.get("ephemeralContainers", [])
        for container in containers:
            refs = [entry.get("secretRef", {}).get("name") for entry in container.get("envFrom", [])]
            refs += [entry.get("valueFrom", {}).get("secretKeyRef", {}).get("name")
                     for entry in container.get("env", [])]
            if protected := pull_credentials.intersection(refs):
                errors.append(f"{label(identity(resource))} must not expose {', '.join(sorted(protected))} as environment")
    return errors


def proxy_pull_errors(resources):
    """Portal, Valkey, the exporter, hooks and scheduled jobs use the scoped proxy reader."""
    key = DOCKERHUB_READER_NAME
    objects = {identity(item): item for item in resources}
    if len(objects) != len(resources):
        return ["Harbor render contains duplicate object identities"]
    secret = objects.get(("ExternalSecret", NAMESPACE, key))
    if not secret or sync_order(secret) is None:
        return ["Harbor requires the Docker Hub proxy reader"]
    spec = secret["spec"]
    target = spec.get("target", {})
    template = target.get("template", {})
    if (spec.get("secretStoreRef") != {"kind": "ClusterSecretStore", "name": "aws-ssm"}
            or spec.get("refreshPolicy") != "OnChange" or target.get("name") != key
            or template.get("type") != "kubernetes.io/dockerconfigjson"
            or not template.get("data", {}).get(".dockerconfigjson", "").startswith(
                '{"auths":{"harbor.stinkyboi.com/proxy-dockerhub":{"username":"robot$proxy-dockerhub+pull",')
            or [row.get("remoteRef", {}).get("key") for row in spec.get("data", [])]
            != ["/homelab/harbor/proxy-dockerhub-pull-password"]):
        return ["Harbor requires the scoped Docker Hub proxy reader"]
    errors = []
    for kind, name, account_name, repo in [
        ("Deployment", "harbor-portal", "harbor-portal", "goharbor/harbor-portal"),
        ("StatefulSet", "harbor-redis", "harbor-valkey", "goharbor/valkey-photon"),
        ("Deployment", "harbor-vulnerability-exporter", "harbor-vulnerability-exporter", "library/python"),
        ("Job", "harbor-bootstrap", "harbor-bootstrap", "library/python"),
        ("CronJob", "harbor-scan-backfill", "harbor-scan-backfill", "library/python"),
        ("Job", "harbor-postgres-backup-initial", "harbor-postgres-backup", "library/postgres"),
        ("CronJob", "harbor-postgres-backup", "harbor-postgres-backup", "library/postgres"),
    ]:
        resource = objects.get((kind, NAMESPACE, name))
        account = objects.get(("ServiceAccount", NAMESPACE, account_name))
        if not resource or not account:
            errors.append(f"{name} requires a workload and its proxy identity")
            continue
        pod = pod_spec(resource)
        containers = pod.get("containers", [])
        prefix = re.escape("harbor.stinkyboi.com/proxy-dockerhub/" + repo)
        if (len(containers) != 1 or containers[0].get("imagePullPolicy") != "IfNotPresent"
                or not re.fullmatch(prefix + r"(?::[a-zA-Z0-9_.-]+)?@sha256:[a-f0-9]{64}",
                                    containers[0].get("image", ""))):
            errors.append(f"{name} requires a cached Docker Hub proxy digest with IfNotPresent")
        if (pod.get("serviceAccountName") != account_name or pod.get("imagePullSecrets")
                or pod.get("automountServiceAccountToken") is not False
                or account.get("automountServiceAccountToken") is not False
                or account.get("imagePullSecrets") != [{"name": key}]):
            errors.append(f"{name} requires its tokenless proxy reader identity")
        order = sync_order(resource)
        if (sync_order(account) is None or not sync_order(secret) < sync_order(account)
                or (order is None and kind != "Job")
                or (order is not None and not sync_order(account) < order)):
            errors.append(f"{name} requires its proxy reader and account before startup")
    return errors


def bootstrap_auth_errors(resources):
    candidates = {identity(resource): resource for resource in resources}
    chain = [("ExternalSecret", NAMESPACE, ECR_READER), ("ECRAuthorizationToken", NAMESPACE, ECR_PULL),
             ("ExternalSecret", NAMESPACE, ECR_PULL), ("ServiceAccount", NAMESPACE, ECR_ACCOUNT)]
    core = candidates.get(("Deployment", NAMESPACE, "harbor-core"))
    uses_ecr = core and any(image_repository(image) == ECR_REGISTRY + "/homelab-harbor-core"
                            for image in _images(pod_spec(core)))
    if not uses_ecr and not any(key in candidates for key in chain):
        return []
    if not all(key in candidates for key in chain):
        return ["Harbor bootstrap ECR requires the reader, generator, pull Secret and ServiceAccount"]
    reader, generator, pull, account = (candidates[key] for key in chain)
    if [sync_order(item) for item in (reader, generator, pull, account)] != [
        (PHASES["Sync"], wave) for wave in (-5, -4, -3, -2)
    ]:
        return ["Harbor bootstrap ECR credentials must reconcile before the Core workload"]
    keys = {"accessKeyIDSecretRef": "access-key-id", "secretAccessKeySecretRef": "secret-access-key"}
    expected_reader = {"refreshInterval": "1h", "secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
                       "target": {"name": ECR_READER, "creationPolicy": "Owner", "deletionPolicy": "Retain"},
                       "data": [{"secretKey": key, "remoteRef": {
                           "key": "/homelab/harbor/ecr-pull/" + key, "conversionStrategy": "Default",
                           "decodingStrategy": "None", "metadataPolicy": "None",
                       }} for key in keys.values()]}
    expected_generator = {"region": "us-west-2", "auth": {"secretRef": {
        name: {"name": ECR_READER, "key": key} for name, key in keys.items()}}}
    if reader["spec"] != expected_reader or generator["spec"] != expected_generator or generator["apiVersion"] != ECR_API:
        return ["Harbor bootstrap ECR generator must use only its dedicated SSM reader "
                "with explicit ExternalSecret API defaults"]
    spec = pull["spec"]
    target = spec.get("target", {})
    template = target.get("template", {})
    source = {"sourceRef": {"generatorRef": {"apiVersion": ECR_API, "kind": "ECRAuthorizationToken", "name": ECR_PULL}}}
    if (set(spec) != {"refreshInterval", "target", "dataFrom"} or spec["refreshInterval"] != "1h"
            or spec["dataFrom"] != [source] or target.get("creationPolicy") != "Owner" or target.get("name") != ECR_PULL
            or template.get("type") != "kubernetes.io/dockerconfigjson" or template.get("engineVersion") != "v2"
            or template.get("data") != {".dockerconfigjson": ECR_DOCKER_CONFIG} or template.get("templateFrom")):
        return ["Harbor bootstrap ECR pull Secret must refresh hourly and scope the token to its registry"]
    if account.get("automountServiceAccountToken") is not False or account.get("imagePullSecrets") != [{"name": ECR_PULL}]:
        return ["Harbor bootstrap ServiceAccount must expose only its ECR kubelet pull Secret"]
    if uses_ecr and (pod_spec(core).get("serviceAccountName") != ECR_ACCOUNT
                     or (sync_order(core) or (-1, 0)) <= sync_order(account)):
        return ["Harbor Core must use its dedicated ECR ServiceAccount after credentials reconcile"]
    return []


def core_harbor_pull_errors(resources):
    objects = {identity(resource): resource for resource in resources}
    account = objects.get(("ServiceAccount", NAMESPACE, CORE_ACCOUNT))
    if (not account or account.get("automountServiceAccountToken") is not False or account.get("secrets")
            or account.get("imagePullSecrets") != [{"name": HARBOR_PULL_SECRET}]):
        return ["Harbor Core requires its tokenless ServiceAccount with only the harbor-pull kubelet Secret"]
    account_order = sync_order(account)
    if account_order != (PHASES["Sync"], -2):
        return ["Harbor Core's Harbor pull ServiceAccount must reconcile at sync wave -2"]

    core = objects.get(("Deployment", NAMESPACE, CORE_ACCOUNT))
    if not core:
        return []
    pod = pod_spec(core)
    if not any(image_repository(image) == CORE_REPOSITORY for image in _images(pod)):
        return []

    if (pod.get("serviceAccountName") != CORE_ACCOUNT or pod.get("imagePullSecrets")
            or pod.get("automountServiceAccountToken") is not False):
        return ["Harbor-hosted Core must use its dedicated tokenless ServiceAccount for image pulls"]
    core_order = sync_order(core)
    if core_order is None or core_order <= account_order:
        return ["Harbor-hosted Core must start after its Harbor pull ServiceAccount reconciles"]
    return []


def native_harbor_pull_errors(resources, repositories):
    errors = []
    for resource in resources:
        if resource.get("kind") not in WORKLOADS or identity(resource)[1] != NAMESPACE:
            continue
        pod = pod_spec(resource)
        if any(image_repository(image) in repositories for image in _images(pod)) \
                and pod.get("imagePullSecrets") != [{"name": HARBOR_PULL_SECRET}]:
            errors.append(f"{label(identity(resource))} must pull native Harbor images using harbor-pull")
    return errors


def receipt_errors(resources, config_path=DEFAULT_AUTOMATION, state_path=DEFAULT_STATE):
    """Require verified publication and native protected evidence before a consumer renders."""
    if not config_path.exists() or not state_path.exists():
        return []
    config = json.loads(config_path.read_text())
    state = json.loads(state_path.read_text())
    rendered = set(_images(resources))
    enrolled = {
        item["image_id"]: item for item in config.get("images", [])
        if (any(consumer.get("image_id") == item.get("image_id")
                and (consumer.get("automation_status") == "enrolled"
                     or (item.get("image_id", "").startswith("chainguard-")
                         and consumer.get("migration_status") == "migrated"))
                for consumer in config.get("consumers", []))
            or (item.get("image_id", "").startswith("chainguard-")
                and any(ref.split("@", 1)[0].rsplit(":", 1)[0]
                        == item["destination"].split("@", 1)[0].rsplit(":", 1)[0]
                        for ref in rendered)))
    }
    errors = []
    native_repositories = {
        image_repository(image["destination"])
        for image in enrolled.values()
        if image.get("source", "").startswith("cgr.dev/chainguard/")
        and image_repository(image["destination"]).startswith("harbor.stinkyboi.com/homelab/")
    }
    errors.extend(native_harbor_pull_errors(resources, native_repositories))
    if any(ref.startswith(("harbor.stinkyboi.com/homelab/chainguard/",
                           "harbor.stinkyboi.com/homelab/chainguard-"))
           and image_repository(ref) not in native_repositories
           for ref in rendered):
        errors.append("Undeclared native Chainguard Harbor reference")
    native_plans = None
    for image_id, image in enrolled.items():
        destination = image["destination"]
        repository = image_repository(destination)
        matching_references = {ref for ref in rendered if image_repository(ref) == repository}
        if not matching_references:
            continue
        receipt = state.get("receipts", {}).get(image_id)
        if image_id.startswith("chainguard-"):
            if not any(consumer.get("image_id") == image_id
                       and consumer.get("migration_status") == "migrated"
                       for consumer in config.get("consumers", [])):
                errors.append(f"Native Chainguard reference lacks migrated status: {image_id}")
                continue
            if native_plans is None:
                native_plans = {
                    plan["image_id"]: plan for plan in NATIVE_RECEIPT.build_plan(
                        config,
                        NATIVE_RECEIPT.read_json(DEFAULT_CHAINGUARD_REPLICATION),
                        NATIVE_RECEIPT.read_json(DEFAULT_CHAINGUARD_CATALOG),
                    )
                }
            plan = native_plans.get(image_id)
            verified = (plan is not None and NATIVE_RECEIPT_IMPORT.verify_imported_receipt(plan, receipt)[0]
                        and matching_references == {
                            f'{plan["destination_repository"]}@{plan["source_digest"]}'
                        })
            if not verified:
                errors.append(f"Native Chainguard consumer requires protected workflow evidence: {image_id}")
            continue
        verified = isinstance(receipt, dict) and receipt.get("destination_ref") == destination \
            and receipt.get("consumer_access") is True
        if not verified:
            errors.append(f"Enrolled Harbor image lacks verified receipt: {image_id}")
    return errors


def proxy_cache_adapter_errors(resources):
    config_maps = {identity(resource): resource.get("data", {}) for resource in resources
                   if resource.get("kind") == "ConfigMap"}
    core = config_maps.get(("ConfigMap", NAMESPACE, "harbor-core"), {})
    bootstrap = config_maps.get(("ConfigMap", NAMESPACE, "harbor-bootstrap"), {})
    source = bootstrap.get("bootstrap.py")
    if not source:
        return ["Harbor rendered bootstrap is missing"]
    definitions = [node.value for node in ast.parse(source).body
                   if isinstance(node, ast.Assign) and any(
                       isinstance(target, ast.Name) and target.id == "PROXY_CACHES"
                       for target in node.targets)]
    if len(definitions) != 1:
        return ["Harbor rendered bootstrap must declare PROXY_CACHES once"]
    permitted = set(core.get("PERMITTED_REGISTRY_TYPES_FOR_PROXY_CACHE", "").split(","))
    adapters = set(core.get("REPLICATION_ADAPTER_WHITELIST", "").split(","))
    return [
        f"Harbor proxy cache {name} uses an adapter missing from the rendered allowlists: {adapter}"
        for name, (_, adapter) in ast.literal_eval(definitions[0]).items()
        if adapter not in permitted or adapter not in adapters
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--automation-config", type=Path, default=DEFAULT_AUTOMATION)
    parser.add_argument("--automation-state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--maintenance-fence", action="store_true")
    options = parser.parse_args()
    source = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(source) > MAX_INPUT_BYTES:
        raise ValueError("combined render exceeds the 4 MiB input limit")
    resources = json.loads(source)
    errors = validate(resources)
    errors.extend(postgres_storage_errors(resources))
    errors.extend(batch_placement_errors(resources))
    errors.extend(harbor_pull_secret_errors(resources))
    errors.extend(bootstrap_auth_errors(resources))
    errors.extend(core_harbor_pull_errors(resources))
    errors.extend(proxy_pull_errors(resources))
    errors.extend(proxy_cache_adapter_errors(resources))
    errors.extend(receipt_errors(resources, options.automation_config, options.automation_state))
    if options.maintenance_fence:
        errors.extend(maintenance_fence_errors(resources))
    if errors:
        raise ValueError("; ".join(errors))
    print("Harbor rendered prerequisites: required Secrets, ConfigMaps, PVCs and sync ordering verified")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, AttributeError, KeyError, SyntaxError) as error:
        sys.exit(f"Harbor rendered prerequisites: {error}")
