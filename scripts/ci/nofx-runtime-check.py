#!/usr/bin/env python3
"""Check NOFX's persisted write paths and private image credential contract.

Accept a JSON array of rendered resources on stdin or at the supplied path.
Upstream docker/Dockerfile.backend starts ./nofx in /app; backtest/storage.go
writes ./backtests and logger/logger.go writes ./data independently of DB_PATH.
Recheck these paths when upgrading the backend image.
"""

import copy
import json
import posixpath
import sys
from pathlib import Path


REGISTRY_AUTH_NAME = "nofx-registry-auth"
HARBOR_AUTH_NAME = "harbor-pull"
REGISTRY_AUTH_NAMES = {REGISTRY_AUTH_NAME, HARBOR_AUTH_NAME}
LITELLM_SECRET_NAME = "nofx-litellm"
LITELLM_CONFIG_PREFIX = "nofx-litellm-routing-"
LITELLM_ROUTING_CONFIG = {
    "base_url": "http://litellm.ai.svc.cluster.local:4000",
    "token_file": "/var/run/secrets/nofx/litellm/token",
}
ROOT = Path(__file__).resolve().parents[2]
REGISTRY_TEMPLATE = (
    '{"auths":{"ghcr.io":{"auth":"'
    '{{ printf "rstuhlmuller:%s" .token | b64enc }}'
    '"}}}'
)
HARBOR_TEMPLATE = (
    '{"auths":{"harbor.stinkyboi.com":{"username":"robot$homelab+pull",'
    '"password":{{ .password | toJson }},"auth":"'
    '{{ printf "robot$homelab+pull:%s" .password | b64enc }}'
    '"}}}'
)
FRONTEND_PROBE = {
    "exec": {"command": ["wget", "--no-verbose", "--tries=1", "--spider", "http://127.0.0.1/health"]},
    "periodSeconds": 10,
    "timeoutSeconds": 5,
    "failureThreshold": 6,
}
FRONTEND_EGRESS = [
    {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}},
             "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}}}],
     "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]},
    {"to": [{"podSelector": {"matchLabels": {
        "app.kubernetes.io/name": "nofx", "app.kubernetes.io/component": "backend"}}}],
     "ports": [{"protocol": "TCP", "port": 8080}, {"protocol": "TCP", "port": 15008}]},
]
BACKEND_HBONE_INGRESS = {"ports": [{"protocol": "TCP", "port": 15008}]}
FRONTEND_SELECTOR = {
    "matchLabels": {
        "app.kubernetes.io/name": "nofx",
        "app.kubernetes.io/component": "frontend",
    }
}
BACKEND_SELECTOR = {
    "matchLabels": {
        "app.kubernetes.io/name": "nofx",
        "app.kubernetes.io/component": "backend",
    }
}
EXPECTED_AUTHORIZATIONS = {
    "nofx-frontend-allow-required-clients": {
        "selector": FRONTEND_SELECTOR,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": [
                "cluster.local/ns/istio-system/sa/istio-ingressgateway",
                "cluster.local/ns/traefik/sa/traefik",
            ]}}],
            "to": [{"operation": {"ports": ["80"]}}],
        }],
    },
    "nofx-backend-allow-frontend": {
        "selector": BACKEND_SELECTOR,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": ["cluster.local/ns/nofx/sa/nofx-frontend"]}}],
            "to": [{"operation": {"ports": ["8080"]}}],
        }],
    },
    "uptime-kuma-8080": {
        "selector": BACKEND_SELECTOR,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": ["cluster.local/ns/monitoring/sa/uptime-kuma"]}}],
            "to": [{"operation": {"ports": ["8080"]}}],
        }],
    },
    "uptime-kuma-80": {
        "selector": FRONTEND_SELECTOR,
        "action": "ALLOW",
        "rules": [{
            "from": [{"source": {"principals": ["cluster.local/ns/monitoring/sa/uptime-kuma"]}}],
            "to": [{"operation": {"ports": ["80"]}}],
        }],
    },
}
EXPECTED_PEER_AUTHENTICATION = {
    "selector": {"matchLabels": {"app.kubernetes.io/name": "nofx"}},
    "mtls": {"mode": "STRICT"},
}


def deployment(resources, component="backend"):
    deployments = [item for item in resources if item.get("kind") == "Deployment"
                   and item.get("metadata", {}).get("name") == f"nofx-{component}"
                   and item["metadata"].get("namespace") == "nofx"]
    if len(deployments) != 1:
        raise ValueError(f"expected one nofx/nofx-{component} Deployment")
    pod = deployments[0]["spec"]["template"]["spec"]
    containers = [item for item in pod["containers"] if item["name"] == component]
    if len(containers) != 1:
        raise ValueError(f"expected one {component} container")
    return pod, containers[0]


def registry_errors(resources):
    errors = []
    secrets = [item for item in resources if item.get("kind") == "ExternalSecret"
               and item.get("metadata", {}).get("name") == REGISTRY_AUTH_NAME
               and item["metadata"].get("namespace") == "nofx"]
    if len(secrets) != 1:
        errors.append("expected one nofx/nofx-registry-auth ExternalSecret")
    else:
        spec = secrets[0]["spec"]
        if spec.get("secretStoreRef") != {"kind": "ClusterSecretStore", "name": "aws-ssm"}:
            errors.append("registry auth must use the aws-ssm ClusterSecretStore")
        if spec.get("refreshPolicy") != "Periodic" or spec.get("refreshInterval") != "5m":
            errors.append("registry auth must refresh rotated credentials every five minutes")
        if spec.get("data") != [{"secretKey": "token", "remoteRef": {
                "key": "/homelab/nofx/ghcr-read-token", "conversionStrategy": "Default",
                "decodingStrategy": "None", "metadataPolicy": "None"}}] or spec.get("dataFrom"):
            errors.append("registry auth must read only the dedicated GHCR token parameter")
        target = spec.get("target", {})
        if (target.get("name") != REGISTRY_AUTH_NAME or target.get("creationPolicy") != "Owner"
                or target.get("deletionPolicy") != "Retain"):
            errors.append("registry auth must own and retain its dedicated target Secret")
        template = target.get("template", {})
        if (template.get("engineVersion") != "v2" or template.get("mergePolicy") != "Replace"
                or template.get("type") != "kubernetes.io/dockerconfigjson"
                or template.get("data") != {".dockerconfigjson": REGISTRY_TEMPLATE}
                or template.get("templateFrom")):
            errors.append("registry auth must render only the fixed GHCR base64 credential template")
    harbor_secrets = [item for item in resources if item.get("kind") == "ExternalSecret"
                     and item.get("metadata", {}).get("name") == HARBOR_AUTH_NAME
                     and item["metadata"].get("namespace") == "nofx"]
    if len(harbor_secrets) != 1:
        errors.append("expected one nofx/harbor-pull ExternalSecret")
    else:
        harbor = harbor_secrets[0]
        spec = harbor["spec"]
        if spec.get("secretStoreRef") != {"kind": "ClusterSecretStore", "name": "aws-ssm"}:
            errors.append("Harbor pull auth must use the aws-ssm ClusterSecretStore")
        revision = harbor["metadata"].get("annotations", {}).get(
            "homelab.stuhlmuller.dev/generated-secret-revision")
        if spec.get("refreshPolicy") != "OnChange" or not revision:
            errors.append("Harbor pull auth must retain its generated-secret revision refresh contract")
        if spec.get("data") != [{"secretKey": "password", "remoteRef": {
                "key": "/homelab/nofx/harbor-pull-password", "conversionStrategy": "Default",
                "decodingStrategy": "None", "metadataPolicy": "None"}}] or spec.get("dataFrom"):
            errors.append("Harbor pull auth must read only the dedicated NOFX pull password")
        target = spec.get("target", {})
        if (target.get("name") != HARBOR_AUTH_NAME or target.get("creationPolicy") != "Owner"
                or target.get("deletionPolicy") != "Retain"):
            errors.append("Harbor pull auth must own and retain its dedicated target Secret")
        template = target.get("template", {})
        if (template.get("engineVersion") != "v2" or template.get("mergePolicy", "Replace") != "Replace"
                or template.get("type") != "kubernetes.io/dockerconfigjson"
                or template.get("data") != {".dockerconfigjson": HARBOR_TEMPLATE}
                or template.get("templateFrom")):
            errors.append("Harbor pull auth must render only the fixed read-only robot credential template")
    if any(item.get("kind") == "Secret" and item.get("metadata", {}).get("name") in REGISTRY_AUTH_NAMES
           and item["metadata"].get("namespace") == "nofx" for item in resources):
        errors.append("registry auth must not be committed as a Secret")
    for component in ("backend", "frontend"):
        pod, container = deployment(resources, component)
        image_repository = container.get("image", "").split(":", 1)[0].split("@", 1)[0]
        private_repositories = {
            f"ghcr.io/stuhlmuller/homelab-nofx-{component}": REGISTRY_AUTH_NAME,
            f"harbor.stinkyboi.com/homelab/homelab-nofx-{component}": HARBOR_AUTH_NAME,
        }
        pull_secret = private_repositories.get(image_repository)
        if image_repository.startswith("harbor.stinkyboi.com/") and pull_secret != HARBOR_AUTH_NAME:
            errors.append(f"{component} must use its exact maintained Harbor repository")
        if pull_secret and pod.get("imagePullSecrets") != [{"name": pull_secret}]:
            errors.append(f"{component} must pull private images using {pull_secret}")
        if not pull_secret and pod.get("imagePullSecrets"):
            errors.append(f"{component} must defer registry credentials until the private image rollout")
        for volume in pod.get("volumes", []):
            refs = [volume.get("secret", {}).get("secretName")]
            refs += [source.get("secret", {}).get("name")
                     for source in volume.get("projected", {}).get("sources", [])]
            if REGISTRY_AUTH_NAMES.intersection(refs):
                errors.append(f"{component} must not mount the registry credential")
        containers = pod.get("containers", []) + pod.get("initContainers", [])
        containers += pod.get("ephemeralContainers", [])
        for container in containers:
            refs = [entry.get("secretRef", {}).get("name")
                    for entry in container.get("envFrom", [])]
            refs += [entry.get("valueFrom", {}).get("secretKeyRef", {}).get("name")
                     for entry in container.get("env", [])]
            if REGISTRY_AUTH_NAMES.intersection(refs):
                errors.append(f"{component} must not expose the registry credential as environment")
    return errors


def storage_error(path, pod, container, retained_relative=None):
    """The most specific mount owns a path, including nested read-only mounts."""
    path = posixpath.normpath(path)
    mounts = [mount for mount in container.get("volumeMounts", [])
              if path == mount["mountPath"]
              or path.startswith(mount["mountPath"].rstrip("/") + "/")]
    if not mounts:
        return f"{path} resolves to the read-only image filesystem"
    mount = max(mounts, key=lambda item: len(item["mountPath"]))
    volume = next(item for item in pod["volumes"] if item["name"] == mount["name"])
    claim = volume.get("persistentVolumeClaim", {})
    if mount.get("readOnly", False) or claim.get("readOnly", False):
        return f"{path} resolves to a read-only volume"
    if claim.get("claimName") != "nofx-data":
        return f"{path} must remain on the nofx-data PVC"
    if mount.get("subPath") or mount.get("subPathExpr"):
        return f"{path} must retain the existing PVC root, without subPath remapping"
    if retained_relative and posixpath.relpath(path, mount["mountPath"]) != retained_relative:
        return f"{path} must retain {retained_relative} at the existing PVC root"
    return None


def litellm_routing_errors(resources, pod, container, active):
    errors = []
    service_accounts = [item for item in resources if item.get("kind") == "ServiceAccount"
                        and item.get("metadata", {}).get("name") == "nofx"
                        and item["metadata"].get("namespace") == "nofx"]
    if len(service_accounts) != 1 or service_accounts[0].get("automountServiceAccountToken") is not False:
        errors.append("backend must use the dedicated non-token-mounting nofx ServiceAccount")
    if active and pod.get("serviceAccountName") != "nofx":
        errors.append("backend must use the nofx ServiceAccount")
    if not active and "serviceAccountName" in pod:
        errors.append("staged backend must not change its ServiceAccount")
    frontend_pod, _ = deployment(resources, "frontend")
    if frontend_pod.get("serviceAccountName") != "nofx-frontend":
        errors.append("frontend must use its dedicated nofx-frontend ServiceAccount")

    configmaps = [item for item in resources if item.get("kind") == "ConfigMap"
                  and item.get("metadata", {}).get("name", "").startswith(LITELLM_CONFIG_PREFIX)
                  and item["metadata"].get("namespace") == "nofx"]
    if len(configmaps) != 1:
        errors.append("expected one generated NOFX LiteLLM routing ConfigMap")
        configmap_name = None
    else:
        configmap_name = configmaps[0]["metadata"]["name"]
        try:
            config = json.loads(configmaps[0].get("data", {}).get("litellm-routing.json", ""))
        except json.JSONDecodeError:
            config = None
        if config != LITELLM_ROUTING_CONFIG or set(configmaps[0].get("data", {})) != {"litellm-routing.json"}:
            errors.append("LiteLLM routing ConfigMap must contain only the fixed file-backed route")

    routing_volumes = [volume for volume in pod.get("volumes", [])
                       if volume.get("name") == "litellm-routing"]
    routing_mounts = [mount for mount in container.get("volumeMounts", [])
                      if mount.get("name") == "litellm-routing"]
    if active:
        if (len(routing_volumes) != 1 or configmap_name is None
                or routing_volumes[0].get("configMap") != {"name": configmap_name}):
            errors.append("backend must mount the generated LiteLLM routing ConfigMap")
        if routing_mounts != [{"name": "litellm-routing", "mountPath": "/etc/nofx", "readOnly": True}]:
            errors.append("backend must read the routing file from a read-only /etc/nofx mount")
    elif routing_volumes or routing_mounts:
        errors.append("staged backend must not mount LiteLLM routing configuration")

    secrets = [item for item in resources if item.get("kind") == "ExternalSecret"
               and item.get("metadata", {}).get("name") == LITELLM_SECRET_NAME
               and item["metadata"].get("namespace") == "nofx"]
    expected_data = [{"secretKey": "token", "remoteRef": {
        "key": "/homelab/nofx/litellm-token", "conversionStrategy": "Default",
        "decodingStrategy": "None", "metadataPolicy": "None"}}]
    if len(secrets) != 1:
        errors.append("expected one nofx/nofx-litellm ExternalSecret")
    else:
        secret = secrets[0]
        if secret.get("spec", {}).get("secretStoreRef") != {"kind": "ClusterSecretStore", "name": "aws-ssm"}:
            errors.append("LiteLLM token must use the aws-ssm ClusterSecretStore")
        if secret.get("spec", {}).get("refreshPolicy") != "OnChange" or secret.get("metadata", {}).get("annotations", {}).get("homelab.stuhlmuller.dev/generated-secret-revision") != "v1":
            errors.append("LiteLLM token must retain its generated-secret revision refresh contract")
        if secret.get("spec", {}).get("target") != {"name": LITELLM_SECRET_NAME, "creationPolicy": "Owner", "deletionPolicy": "Retain"} or secret.get("spec", {}).get("data") != expected_data or secret.get("spec", {}).get("dataFrom"):
            errors.append("LiteLLM token must render only the dedicated token Secret")
    token_volumes = [volume for volume in pod.get("volumes", [])
                     if volume.get("name") == "litellm-token"]
    token_mounts = [mount for mount in container.get("volumeMounts", [])
                    if mount.get("name") == "litellm-token"]
    if active:
        if token_volumes != [{"name": "litellm-token", "secret": {"secretName": LITELLM_SECRET_NAME, "defaultMode": 288}}]:
            errors.append("backend must mount the LiteLLM token Secret with restrictive file mode")
        if token_mounts != [{"name": "litellm-token", "mountPath": "/var/run/secrets/nofx/litellm", "readOnly": True}]:
            errors.append("backend must mount the LiteLLM token directory read-only")
    elif token_volumes or token_mounts:
        errors.append("staged backend must not mount the LiteLLM token")
    for pod_spec, app_container in ((pod, container), (frontend_pod, deployment(resources, "frontend")[1])):
        names = [entry.get("secretRef", {}).get("name") for entry in app_container.get("envFrom", [])]
        names += [entry.get("valueFrom", {}).get("secretKeyRef", {}).get("name")
                  for entry in app_container.get("env", [])]
        if LITELLM_SECRET_NAME in names:
            errors.append("LiteLLM token must not be exposed as an environment variable")
        if pod_spec is frontend_pod and any(volume.get("secret", {}).get("secretName") == LITELLM_SECRET_NAME
                                            for volume in pod_spec.get("volumes", [])):
            errors.append("frontend must not mount the LiteLLM token")
    return errors


def frontend_egress_errors(resources):
    """The stateless frontend reaches DNS and its backend, never a registry."""
    errors = []
    pod, container = deployment(resources, "frontend")
    if pod.get("automountServiceAccountToken") is not False:
        errors.append("frontend must not mount a service-account token")
    if container.get("readinessProbe") != FRONTEND_PROBE:
        errors.append("frontend must use the fixed local exec readiness probe")
    liveness = dict(FRONTEND_PROBE, periodSeconds=30, failureThreshold=3)
    if container.get("livenessProbe") != liveness:
        errors.append("frontend must use the fixed local exec liveness probe")
    policies = [item for item in resources if item.get("kind") == "NetworkPolicy"
                and item.get("metadata", {}).get("name") == "nofx-frontend"
                and item.get("metadata", {}).get("namespace") == "nofx"]
    if len(policies) != 1:
        return errors + ["expected one nofx/nofx-frontend NetworkPolicy"]
    spec = policies[0].get("spec", {})
    if spec.get("policyTypes") != ["Ingress", "Egress"]:
        errors.append("frontend policy must isolate ingress and egress")
    if spec.get("egress") != FRONTEND_EGRESS:
        errors.append("frontend egress must allow only CoreDNS and the NOFX backend")
    backends = [item for item in resources if item.get("kind") == "NetworkPolicy"
                and item.get("metadata", {}).get("name") == "nofx-backend"
                and item.get("metadata", {}).get("namespace") == "nofx"]
    if len(backends) != 1:
        return errors + ["expected one nofx/nofx-backend NetworkPolicy"]
    if BACKEND_HBONE_INGRESS not in backends[0].get("spec", {}).get("ingress", []):
        errors.append("backend policy must admit ambient HBONE on TCP 15008")
    return errors


def frontend_identity_errors(resources):
    """Keep frontend/backend principals, port grants, and mesh strictness exact."""
    errors = []
    frontend_accounts = [item for item in resources if item.get("kind") == "ServiceAccount"
                         and item.get("metadata", {}).get("name") == "nofx-frontend"
                         and item["metadata"].get("namespace") == "nofx"]
    if (len(frontend_accounts) != 1
            or frontend_accounts[0].get("automountServiceAccountToken") is not False):
        errors.append("frontend requires one tokenless nofx-frontend ServiceAccount")

    actual_names = {item.get("metadata", {}).get("name") for item in resources
                    if item.get("kind") == "AuthorizationPolicy"
                    and item.get("metadata", {}).get("namespace") == "nofx"}
    if actual_names != set(EXPECTED_AUTHORIZATIONS):
        errors.append("NOFX AuthorizationPolicies must remain the four explicit client grants")
    for name, expected in EXPECTED_AUTHORIZATIONS.items():
        policies = [item for item in resources if item.get("kind") == "AuthorizationPolicy"
                    and item.get("metadata", {}).get("name") == name
                    and item["metadata"].get("namespace") == "nofx"]
        if len(policies) != 1 or policies[0].get("spec") != expected:
            errors.append(f"{name} must retain its exact identity and destination port grant")

    peers = [item for item in resources if item.get("kind") == "PeerAuthentication"
             and item.get("metadata", {}).get("name") == "nofx-strict-mtls"
             and item["metadata"].get("namespace") == "nofx"]
    all_peer_auths = [item for item in resources if item.get("kind") == "PeerAuthentication"
                      and item.get("metadata", {}).get("namespace") == "nofx"]
    if (len(peers) != 1 or len(all_peer_auths) != 1
            or peers[0].get("spec") != EXPECTED_PEER_AUTHENTICATION):
        errors.append("NOFX workloads require one app-selected STRICT PeerAuthentication")
    return errors


def validate(resources, active=False):
    pod, container = deployment(resources)
    errors = registry_errors(resources)
    errors += litellm_routing_errors(resources, pod, container, active)
    errors += frontend_egress_errors(resources)
    errors += frontend_identity_errors(resources)
    if container.get("securityContext", {}).get("readOnlyRootFilesystem") is not True:
        errors.append("backend must keep readOnlyRootFilesystem: true")
    if container.get("command") != ["/app/nofx"]:
        errors.append("backend must launch the image binary with absolute command /app/nofx")
    workdir = container.get("workingDir", "/app")
    if not posixpath.isabs(workdir):
        errors.append("backend workingDir must be absolute")
    else:
        for relative in ("backtests", "data"):
            error = storage_error(posixpath.join(workdir, relative), pod, container)
            if error:
                errors.append(error)
    database = [item.get("value") for item in container.get("env", [])
                if item["name"] == "DB_PATH"]
    if database != ["/app/data/data.db"]:
        errors.append("DB_PATH must preserve the existing absolute /app/data/data.db")
    else:
        error = storage_error(database[0], pod, container, retained_relative="data.db")
        if error:
            errors.append(error)
    claims = [item for item in resources if item.get("kind") == "PersistentVolumeClaim"
              and item.get("metadata", {}).get("name") == "nofx-data"
              and item["metadata"].get("namespace") == "nofx"]
    if len(claims) != 1:
        errors.append("rendered resources must retain the nofx/nofx-data PVC")
    return errors


def negative_checks(resources):
    """Mutate the real rendered contract, especially mount shadowing and identity."""
    cases = ("image-workdir", "sibling-path", "relative-command", "relative-database",
             "writable-root", "readonly-claim", "remapped-database", "shadowed-backtests",
             "backend-pull-secret", "frontend-pull-secret", "registry-parameter",
             "registry-json-injection", "registry-raw-key", "registry-refresh",
             "registry-env", "registry-mount", "registry-committed-secret",
             "harbor-backend-pull-secret", "harbor-frontend-pull-secret",
             "harbor-wrong-pull-secret", "harbor-wrong-repository", "harbor-parameter",
             "harbor-json-injection", "harbor-raw-key", "harbor-missing-secret",
             "harbor-refresh", "harbor-env", "harbor-init-env", "harbor-ephemeral-env",
             "harbor-mount", "harbor-projected-mount", "harbor-committed-secret",
             "litellm-service-account", "litellm-config", "litellm-token-mount", "litellm-token-env",
             "frontend-default-identity", "frontend-token-mount", "frontend-service-token",
             "frontend-http-probe", "frontend-ingress-unbounded", "backend-frontend-unbounded",
             "uptime-kuma-frontend-grant", "uptime-kuma-backend-grant",
             "peer-auth-permissive", "peer-auth-unselected", "frontend-egress-wildcard",
             "frontend-egress-no-hbone", "backend-ingress-no-hbone")
    for case in cases:
        changed = copy.deepcopy(resources)
        pod, container = deployment(changed)
        registry = next(item for item in changed if item.get("kind") == "ExternalSecret"
                        and item.get("metadata", {}).get("name") == REGISTRY_AUTH_NAME)
        harbor = next(item for item in changed if item.get("kind") == "ExternalSecret"
                      and item.get("metadata", {}).get("name") == HARBOR_AUTH_NAME)
        if case == "image-workdir":
            container.pop("workingDir", None)
        elif case == "sibling-path":
            container["workingDir"] = "/app/data-sibling"
        elif case == "relative-command":
            container["command"] = ["./nofx"]
        elif case == "relative-database":
            for item in container["env"]:
                if item["name"] == "DB_PATH":
                    item["value"] = "data/data.db"
        elif case == "writable-root":
            container["securityContext"]["readOnlyRootFilesystem"] = False
        elif case == "readonly-claim":
            for volume in pod["volumes"]:
                if volume.get("persistentVolumeClaim", {}).get("claimName") == "nofx-data":
                    volume["persistentVolumeClaim"]["readOnly"] = True
        elif case == "remapped-database":
            for mount in container["volumeMounts"]:
                if mount["mountPath"] == "/app/data":
                    mount["mountPath"] = "/app"
        elif case == "shadowed-backtests":
            pod["volumes"].append({"name": "shadow", "emptyDir": {}})
            container["volumeMounts"].append({
                "name": "shadow", "mountPath": container["workingDir"] + "/backtests"})
        elif case in ("backend-pull-secret", "frontend-pull-secret"):
            component = case.split("-")[0]
            pull_pod, pull_container = deployment(changed, component)
            pull_container["image"] = f"ghcr.io/stuhlmuller/homelab-nofx-{component}:guard-case"
            pull_pod.pop("imagePullSecrets", None)
        elif case == "registry-parameter":
            registry["spec"]["data"][0]["remoteRef"]["key"] = "/homelab/nofx/jwt-secret"
        elif case == "registry-json-injection":
            registry["spec"]["target"]["template"]["data"][".dockerconfigjson"] = (
                REGISTRY_TEMPLATE.replace('printf "rstuhlmuller:%s" .token | b64enc', '.token'))
        elif case == "registry-raw-key":
            registry["spec"]["target"]["template"]["mergePolicy"] = "Merge"
        elif case == "registry-refresh":
            registry["spec"]["refreshPolicy"] = "OnChange"
        elif case == "registry-env":
            container["envFrom"].append({"secretRef": {"name": REGISTRY_AUTH_NAME}})
        elif case == "registry-mount":
            pod["volumes"].append({"name": "registry", "projected": {
                "sources": [{"secret": {"name": REGISTRY_AUTH_NAME}}]}})
        elif case in ("registry-committed-secret", "harbor-committed-secret"):
            name = HARBOR_AUTH_NAME if case.startswith("harbor-") else REGISTRY_AUTH_NAME
            changed.append({"kind": "Secret", "metadata": {"name": name, "namespace": "nofx"}})
        elif case in ("harbor-backend-pull-secret", "harbor-frontend-pull-secret", "harbor-wrong-pull-secret"):
            component = "frontend" if case == "harbor-frontend-pull-secret" else "backend"
            pull_pod, pull_container = deployment(changed, component)
            pull_container["image"] = f"harbor.stinkyboi.com/homelab/homelab-nofx-{component}:guard-case"
            if case == "harbor-wrong-pull-secret":
                pull_pod["imagePullSecrets"] = [{"name": REGISTRY_AUTH_NAME}]
            else:
                pull_pod.pop("imagePullSecrets", None)
        elif case == "harbor-wrong-repository":
            container["image"] = "harbor.stinkyboi.com/unreviewed/homelab-nofx-backend:guard-case"
            pod.pop("imagePullSecrets", None)
        elif case == "harbor-parameter":
            harbor["spec"]["data"][0]["remoteRef"]["key"] = "/homelab/harbor/ci-push-password"
        elif case == "harbor-json-injection":
            harbor["spec"]["target"]["template"]["data"][".dockerconfigjson"] = (
                HARBOR_TEMPLATE.replace('.password | toJson', '.password'))
        elif case == "harbor-raw-key":
            harbor["spec"]["target"]["template"]["mergePolicy"] = "Merge"
        elif case == "harbor-missing-secret":
            changed.remove(harbor)
        elif case == "harbor-refresh":
            harbor["metadata"]["annotations"].pop("homelab.stuhlmuller.dev/generated-secret-revision", None)
        elif case == "harbor-env":
            container["envFrom"].append({"secretRef": {"name": HARBOR_AUTH_NAME}})
        elif case in ("harbor-init-env", "harbor-ephemeral-env"):
            field = "initContainers" if case == "harbor-init-env" else "ephemeralContainers"
            pod.setdefault(field, []).append({"name": "registry-leak", "env": [{
                "name": "REGISTRY_PASSWORD", "valueFrom": {
                    "secretKeyRef": {"name": HARBOR_AUTH_NAME, "key": ".dockerconfigjson"}}}]})
        elif case == "harbor-mount":
            pod["volumes"].append({"name": "registry", "secret": {"secretName": HARBOR_AUTH_NAME}})
        elif case == "harbor-projected-mount":
            pod["volumes"].append({"name": "registry", "projected": {
                "sources": [{"secret": {"name": HARBOR_AUTH_NAME}}]}})
        elif case == "litellm-service-account":
            pod.pop("serviceAccountName", None)
        elif case == "litellm-config":
            configmap = next(item for item in changed if item.get("kind") == "ConfigMap"
                             and item.get("metadata", {}).get("name", "").startswith(LITELLM_CONFIG_PREFIX))
            configmap["data"]["litellm-routing.json"] = '{"base_url":"https://direct.invalid"}'
        elif case == "litellm-token-mount":
            next(item for item in container["volumeMounts"] if item["name"] == "litellm-token")["readOnly"] = False
        elif case == "litellm-token-env":
            container["envFrom"].append({"secretRef": {"name": LITELLM_SECRET_NAME}})
        elif case == "frontend-default-identity":
            frontend_pod, _ = deployment(changed, "frontend")
            frontend_pod["serviceAccountName"] = "default"
        elif case == "frontend-token-mount":
            frontend_account = next(item for item in changed if item.get("kind") == "ServiceAccount"
                                    and item.get("metadata", {}).get("name") == "nofx-frontend")
            frontend_account["automountServiceAccountToken"] = True
        elif case == "frontend-service-token":
            frontend_pod, _ = deployment(changed, "frontend")
            frontend_pod.pop("automountServiceAccountToken", None)
        elif case == "frontend-http-probe":
            _, frontend = deployment(changed, "frontend")
            frontend["readinessProbe"] = {"httpGet": {"path": "/health", "port": "http"}}
        elif case == "frontend-ingress-unbounded":
            policy = next(item for item in changed if item.get("kind") == "AuthorizationPolicy"
                          and item.get("metadata", {}).get("name") == "nofx-frontend-allow-required-clients")
            policy["spec"]["rules"][0].pop("to")
        elif case == "backend-frontend-unbounded":
            policy = next(item for item in changed if item.get("kind") == "AuthorizationPolicy"
                          and item.get("metadata", {}).get("name") == "nofx-backend-allow-frontend")
            policy["spec"]["rules"][0].pop("to")
        elif case == "uptime-kuma-frontend-grant":
            policy = next(item for item in changed if item.get("kind") == "AuthorizationPolicy"
                          and item.get("metadata", {}).get("name") == "uptime-kuma-80")
            policy["spec"]["rules"][0]["to"][0]["operation"]["ports"] = ["8080"]
        elif case == "uptime-kuma-backend-grant":
            policy = next(item for item in changed if item.get("kind") == "AuthorizationPolicy"
                          and item.get("metadata", {}).get("name") == "uptime-kuma-8080")
            policy["spec"]["rules"][0]["from"][0]["source"]["principals"] = ["cluster.local/ns/monitoring/sa/default"]
        elif case == "peer-auth-permissive":
            policy = next(item for item in changed if item.get("kind") == "PeerAuthentication"
                          and item.get("metadata", {}).get("name") == "nofx-strict-mtls")
            policy["spec"]["mtls"]["mode"] = "PERMISSIVE"
        elif case == "peer-auth-unselected":
            policy = next(item for item in changed if item.get("kind") == "PeerAuthentication"
                          and item.get("metadata", {}).get("name") == "nofx-strict-mtls")
            policy["spec"].pop("selector")
        elif case in ("frontend-egress-wildcard", "frontend-egress-no-hbone"):
            policy = next(item for item in changed if item.get("kind") == "NetworkPolicy"
                          and item.get("metadata", {}).get("name") == "nofx-frontend")
            if case == "frontend-egress-wildcard":
                policy["spec"]["egress"] = [{}]
            else:
                policy["spec"]["egress"][1]["ports"].pop()
        elif case == "backend-ingress-no-hbone":
            policy = next(item for item in changed if item.get("kind") == "NetworkPolicy"
                          and item.get("metadata", {}).get("name") == "nofx-backend")
            policy["spec"]["ingress"].remove(BACKEND_HBONE_INGRESS)
        if not validate(changed, active=True):
            raise ValueError(f"runtime regression was accepted: {case}")
    return len(cases)


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else "-"
    resources = json.loads(sys.stdin.read() if source == "-" else Path(source).read_text())
    errors = validate(resources, active=True)
    if errors:
        raise ValueError("; ".join(errors))
    count = negative_checks(resources)
    print(f"NOFX runtime: persisted paths, database identity, read-only root, private image auth, active LiteLLM route, frontend egress; "
          f"{count} regressions rejected")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration) as error:
        sys.exit(f"NOFX runtime: {error}")
