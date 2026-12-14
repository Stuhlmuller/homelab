#!/usr/bin/env python3
"""Inspect or recover a timed-out Harbor sync using git, yq, kubectl and argocd."""
import sys
if __name__ == "__main__" and not sys.flags.isolated:
    raise SystemExit("Run with python3 -I")

from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import socket
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("verify_gitops", ROOT / "scripts/verify-gitops.py")
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)
TALOS_SPEC = importlib.util.spec_from_file_location("talos_harbor_mirrors", ROOT / "scripts/talos-harbor-mirrors.py")
TALOS = importlib.util.module_from_spec(TALOS_SPEC)
TALOS_SPEC.loader.exec_module(TALOS)
Failure = VERIFY.Failure
require = VERIFY.require
REPOSITORY = "https://github.com/Stuhlmuller/homelab.git"
GITHUB_REPOSITORY = "Stuhlmuller/homelab"
CHART = "1.19.2"
SOURCES = [
    {"repoURL": "https://helm.goharbor.io", "chart": "harbor", "path": ".", "targetRevision": CHART,
     "helm": {"releaseName": "harbor", "valueFiles": ["$values/clusters/homelab/apps/harbor/values.yaml"]}},
    {"repoURL": REPOSITORY, "path": ".", "targetRevision": "main", "ref": "values",
     "directory": {"include": ".argocd-values-ref-placeholder.yaml"}},
    {"repoURL": REPOSITORY, "path": "clusters/homelab/apps/harbor", "targetRevision": "main"},
]
DEPLOYMENTS = ["harbor/harbor-core", "harbor/harbor-vulnerability-exporter"]
HOOKS = {"harbor-bootstrap", "harbor-postgres-backup-initial"}
ECR_CORE = "716182248480.dkr.ecr.us-west-2.amazonaws.com/homelab-harbor-core"
HARBOR_CORE = "harbor.stinkyboi.com/homelab/homelab-harbor-core"
CORE_CHANNEL = HARBOR_CORE + ":stable"
CORE_IMAGE_PARAMETERS = {"name": "core.image.repository", "tag": "core.image.tag"}
BOOTSTRAP_ACCOUNT = "harbor-core-bootstrap"
BOOTSTRAP_SECRET = "harbor-core-ecr-pull"
CORE_IMAGE_TAGS = {
    HARBOR_CORE: r"(?:stable|homelab-[0-9a-f]{40}@sha256:[0-9a-f]{64})",
    ECR_CORE: r"homelab-[0-9a-f]{40}-[1-9][0-9]*-[1-9][0-9]*@sha256:[0-9a-f]{64}",
}
TIMEOUT_MESSAGE = re.compile(
    r"Operation terminated, triggered by controller sync timeout(?: \(retried [1-9][0-9]* times\)\.)?\Z")


def run(*command, timeout=30, input_data=None):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, input=input_data,
                            check=True, timeout=timeout)
    require(len(result.stdout) <= 4 * 1024 * 1024, "response_too_large")
    return result.stdout


def read(namespace, kind, *arguments):
    return json.loads(run("kubectl", "--request-timeout=15s", "-n", namespace,
                          "get", kind, *arguments, "-o", "json", timeout=20))


def read_for_verification(namespace, kind, *arguments):
    item = read(namespace, kind, *arguments)
    if (namespace, kind, arguments) != ("argocd", "application", ("harbor",)):
        return item
    # Argo CD materializes this empty default on the values-reference source
    # in the Application spec and comparison, then omits it in the sync result.
    values_source = SOURCES[1]
    with_default = {**values_source, "directory": {**values_source["directory"], "jsonnet": {}}}
    status = item.get("status") or {}
    sync = status.get("sync") or {}
    operation = status.get("operationState") or {}
    for group in (item["spec"], sync.get("comparedTo") or {}, operation.get("syncResult") or {}):
        sources = group.get("sources", [])
        if len(sources) > 1 and sources[1] == with_default:
            del sources[1]["directory"]["jsonnet"]
    return item


def verify_main(expected):
    require(bool(VERIFY.SHA.fullmatch(expected)), "invalid_revision")
    require(not run("git", "status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"),
            "checkout_not_clean")
    require(run("git", "rev-parse", "HEAD").strip() == expected, "checkout_revision")
    require(run("git", "ls-remote", REPOSITORY, "refs/heads/main").strip()
            == expected + "\trefs/heads/main", "main_revision")


def core_image():
    image = json.loads(run("yq", "-o=json", ".core.image", "clusters/homelab/apps/harbor/values.yaml"))
    require(isinstance(image, dict) and image.keys() == {"repository", "tag"}
            and isinstance(image["repository"], str) and image["repository"] in CORE_IMAGE_TAGS
            and isinstance(image["tag"], str) and re.fullmatch(CORE_IMAGE_TAGS[image["repository"]], image["tag"]),
            "declared_core_image")
    return image["repository"] + ":" + image["tag"]


def kube_context():
    config = json.loads(run("kubectl", "config", "view", "--minify", "-o", "json"))
    contexts = config["contexts"]
    require(len(contexts) == 1 and contexts[0]["name"] == config["current-context"], "kube_context")
    context = contexts[0]["context"]
    require(all(isinstance(value, str) and value for value in
                (config["current-context"], context.get("cluster"), context.get("user"))), "kube_context")
    return {"name": config["current-context"], "cluster": context["cluster"], "user": context["user"]}


@contextmanager
def argocd_server(expected, expected_uid):
    require(kube_context() == expected, "kube_context_changed")
    # v3.3.6 dashboard prints port zero instead of its allocated port. Select an
    # ephemeral port explicitly; a competing bind fails closed during startup.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    endpoint = "127.0.0.1:" + str(port)
    with tempfile.TemporaryDirectory(prefix="harbor-full-sync-") as directory:
        # An absent config prevents a user's stored core-mode setting from
        # starting another headless server. No kubeconfig is copied or changed.
        config = str(Path(directory) / "absent-config")
        # Append mode keeps child writes independent of readiness polling seeks.
        with (Path(directory) / "server.log").open(mode="a+t") as output:
            process = subprocess.Popen(
                ["argocd", "admin", "dashboard", "--namespace", "argocd",
                 "--context", expected["name"], "--address", "127.0.0.1",
                 "--port", str(port), "--config", config], cwd=ROOT,
                stdout=output, stderr=output, start_new_session=True)
            try:
                deadline = time.monotonic() + 90
                while True:
                    require(process.poll() is None, "argocd_server_exited")
                    require(time.monotonic() < deadline, "argocd_server_timeout")
                    output.seek(0)
                    logs = output.read(1024 * 1024 + 1)
                    require(len(logs) <= 1024 * 1024, "argocd_server_output_limit")
                    if "Argo CD UI is available at http://" in logs:
                        require("Argo CD UI is available at http://" + endpoint + "\n" in logs,
                                "argocd_server_endpoint")
                        break
                    time.sleep(0.2)
                flags = ("--server", endpoint, "--plaintext", "--config", config)
                # Prove the transport reaches the intended Application before
                # repeating all live preconditions immediately before mutation.
                app = json.loads(run("argocd", "app", "get", "harbor", *flags, "-o", "json"))
                # Argo RPC JSON omits Kubernetes type metadata.
                metadata = app["metadata"]
                require(metadata.get("name") == "harbor" and metadata.get("namespace") == "argocd"
                        and not metadata.get("deletionTimestamp")
                        and app.get("kind", "Application") == "Application", "argocd_application_identity")
                require(metadata.get("uid") == expected_uid, "argocd_application_uid")
                yield flags
            finally:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5)


def stable_core_image(parameters):
    require(isinstance(parameters, list) and len(parameters) == 2 and all(
        isinstance(item, dict) and item.keys() == {"name", "value", "forceString"}
        and isinstance(item["name"], str) and isinstance(item["value"], str) and item["forceString"] is True
        for item in parameters), "core_image_override")
    values = {item["name"]: item["value"] for item in parameters}
    require(values.keys() == set(CORE_IMAGE_PARAMETERS.values())
            and values[CORE_IMAGE_PARAMETERS["name"]] == HARBOR_CORE
            and re.fullmatch(r"stable@sha256:[0-9a-f]{64}", values[CORE_IMAGE_PARAMETERS["tag"]]),
            "core_image_override")
    return HARBOR_CORE + ":" + values[CORE_IMAGE_PARAMETERS["tag"]]


def verify_application_spec(app, declared_image):
    VERIFY.identity(app, "Application", "argocd", "harbor")
    spec = app["spec"]
    sources = spec.get("sources")
    require(isinstance(sources, list) and len(sources) == len(SOURCES) and not spec.get("source")
            and spec.get("project") == "homelab"
            and spec["destination"] == {"server": "https://kubernetes.default.svc", "namespace": "harbor"},
            "application_contract")
    expected_sources = SOURCES
    image = declared_image
    if declared_image == CORE_CHANNEL:
        parameters = sources[0].get("helm", {}).get("parameters")
        image = stable_core_image(parameters)
        chart = SOURCES[0]
        expected_sources = [{**chart, "helm": {**chart["helm"], "parameters": parameters}}, *SOURCES[1:]]
    require(sources == expected_sources, "application_contract")
    return image


def verify_core_updater(image):
    item = read("argocd", "imageupdaters.argocd-image-updater.argoproj.io", "harbor")
    identity = VERIFY.identity(item, "ImageUpdater", "argocd", "harbor")
    spec = item["spec"]
    require(item.get("apiVersion") == "argocd-image-updater.argoproj.io/v1alpha1"
            and spec.keys() == {"writeBackConfig", "commonUpdateSettings", "applicationRefs"}
            and spec["writeBackConfig"] == {"method": "argocd"}, "core_updater_contract")
    defaults = spec["commonUpdateSettings"]
    require(defaults.keys() <= {"updateStrategy", "ignoreTags", "forceUpdate"}
            and defaults.get("updateStrategy") == "digest" and defaults.get("forceUpdate", False) is False
            and defaults.get("ignoreTags", []) in ([], ["*"]), "core_updater_contract")
    refs = spec["applicationRefs"]
    require(isinstance(refs, list) and len(refs) == 1, "core_updater_contract")
    ref = refs[0]
    require(ref.keys() == {"namePattern", "useAnnotations", "images"}
            and ref["namePattern"] == "harbor" and ref["useAnnotations"] is False
            and isinstance(ref["images"], list) and len(ref["images"]) == 1, "core_updater_contract")
    target = ref["images"][0]
    alias = target.get("alias")
    settings = target.get("commonUpdateSettings", {})
    require(target.keys() == {"alias", "imageName", "manifestTargets", "commonUpdateSettings", "imagesVerification"}
            and isinstance(alias, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", alias)
            and target["imageName"] == CORE_CHANNEL and target["manifestTargets"] == {"helm": CORE_IMAGE_PARAMETERS}
            and settings.keys() <= {"updateStrategy", "pullSecret", "forceUpdate"}
            and settings.get("updateStrategy") == "digest" and settings.get("forceUpdate", False) is False
            and settings.get("pullSecret") == "pullsecret:argocd/harbor-homelab-pull"
            and target["imagesVerification"] == {"enabled": True,
                                                "cosignKey": {"secretName": "harbor-image-verifier", "key": "cosign.pub"}},
            "core_updater_contract")
    generation = item["metadata"].get("generation")
    status = item.get("status", {})
    updates = status.get("recentUpdates", [])
    require(type(generation) is int and generation > 0 and status.get("observedGeneration") == generation
            and status.get("applicationsMatched") == 1 and isinstance(updates, list) and len(updates) == 1,
            "core_updater_evidence")
    update = updates[0]
    require(update.get("alias") == alias and update.get("image") == HARBOR_CORE
            and update.get("newVersion") == image.rsplit("@", 1)[1] and update.get("applicationsUpdated") == 1,
            "core_updater_evidence")
    return {"uid": identity["uid"], "generation": generation}


def contract(app, expected, declared_image):
    image = verify_application_spec(app, declared_image)
    spec, status = app["spec"], app["status"]
    sync = status["sync"]
    compared = sync["comparedTo"]
    require(compared.get("sources") == spec["sources"] and compared["destination"] == spec["destination"]
            and compared.get("ignoreDifferences", []) == spec.get("ignoreDifferences", []),
            "stale_comparison")
    require(app.get("operation") is None and sync["status"] == "Synced"
            and status["health"]["status"] == "Healthy"
            and sync["revisions"] == [CHART, expected, expected], "application_not_ready")
    require(not any(item["type"].endswith("Error") for item in status.get("conditions", [])),
            "application_error")
    VERIFY.tracked_deployments(app, [target.split("/") for target in DEPLOYMENTS])
    return image


def runtime(expected_image):
    proofs = [VERIFY.deployment(read, *target.split("/")) for target in DEPLOYMENTS]
    core = read("harbor", "deployment", "harbor-core")
    require(VERIFY.images(core["spec"]["template"]) == {"core": expected_image}, "core_image_mismatch")
    digest = expected_image.rsplit("@", 1)[1]
    require(all(pod["image_digests"] == {"core": digest} for pod in proofs[0]["pods"]),
            "core_digest_mismatch")
    return proofs


def bootstrap_reference(expected, publication_run):
    require(bool(re.fullmatch(r"[1-9][0-9]*", publication_run)), "invalid_bootstrap_publication_run")
    detail = json.loads(run("gh", "api", f"repos/{GITHUB_REPOSITORY}/actions/runs/{publication_run}"))
    source, attempt = detail["head_sha"], detail["run_attempt"]
    require(detail["id"] == int(publication_run) and detail["path"] == ".github/workflows/harbor-core-images.yml"
            and detail["head_branch"] == "main" and detail["event"] == "workflow_dispatch"
            and detail["status"] == "completed" and detail["conclusion"] == "success"
            and VERIFY.SHA.fullmatch(source) and type(attempt) is int and attempt > 0,
            "unverified_bootstrap_publication")
    run("git", "merge-base", "--is-ancestor", source, expected)
    with tempfile.TemporaryDirectory(prefix="harbor-bootstrap-publication-") as directory:
        run("gh", "run", "download", publication_run, "--repo", GITHUB_REPOSITORY,
            "--name", f"harbor-core-published-image-{source}", "--dir", directory)
        path = Path(directory) / "harbor-core-published-image.txt"
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 512, "invalid_bootstrap_receipt")
        reference = path.read_text().strip()
    prefix = f"{ECR_CORE}:homelab-{source}-{publication_run}-{attempt}@"
    require(reference.startswith(prefix) and re.fullmatch(r"sha256:[0-9a-f]{64}", reference.removeprefix(prefix)),
            "invalid_bootstrap_receipt")
    return reference


def bootstrap_pull_job(reference, worker):
    labels = {"app.kubernetes.io/name": "harbor-core-pull-check", "app.kubernetes.io/part-of": "homelab"}
    digest = reference.rsplit(":", 1)[-1]
    return {"apiVersion": "batch/v1", "kind": "Job",
            "metadata": {"name": f"harbor-core-pull-{worker}-{digest[:32]}", "namespace": "harbor", "labels": labels},
            "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 300, "ttlSecondsAfterFinished": 600,
                     "template": {"metadata": {"labels": labels}, "spec": {
                         "serviceAccountName": BOOTSTRAP_ACCOUNT, "automountServiceAccountToken": False,
                         "restartPolicy": "Never", "nodeSelector": {"kubernetes.io/hostname": worker},
                         "securityContext": {"runAsUser": 10000, "runAsNonRoot": True,
                                             "seccompProfile": {"type": "RuntimeDefault"}},
                         "containers": [{"name": "pull", "image": reference, "imagePullPolicy": "Always",
                                         "command": ["/bin/sh", "-ec", ":"],
                                         "resources": {"requests": {"cpu": "10m", "memory": "16Mi"},
                                                       "limits": {"cpu": "100m", "memory": "64Mi"}},
                                         "securityContext": {"allowPrivilegeEscalation": False,
                                                             "readOnlyRootFilesystem": True,
                                                             "capabilities": {"drop": ["ALL"]}}}],
                     }}}}


def bootstrap_registry_route(client, reference):
    directory = "/etc/cri/conf.d/hosts"
    config = tomllib.loads(run(*client, "read", "/etc/cri/conf.d/cri.toml"))
    registry = config["plugins"]["io.containerd.cri.v1.images"]["registry"]
    require(registry["config_path"] == directory and not registry.get("mirrors"), "bootstrap_resolver_unverified")

    def entries(path):
        lines = run(*client, "ls", path).splitlines()
        require(lines and lines[0].split() == ["NODE", "NAME"], "bootstrap_resolver_unverified")
        rows = [line.split(maxsplit=1) for line in lines[1:]]
        require(rows and rows[0] == [client[-1], "."] and all(len(row) == 2 and row[0] == client[-1] for row in rows),
                "bootstrap_resolver_unverified")
        return {row[1] for row in rows}

    host = reference.split("/", 1)[0]
    hosts = entries(directory)
    scope = host if host in hosts else "_default"
    endpoints = []
    if scope in hosts and "hosts.toml" in entries(f"{directory}/{scope}"):
        resolver = tomllib.loads(run(*client, "read", f"{directory}/{scope}/hosts.toml"))
        if resolver.get("server"):
            endpoints.append(resolver["server"])
        endpoints.extend(url for url, options in resolver.get("host", {}).items()
                         if not options.get("capabilities") or
                         {"pull", "resolve"}.intersection(capability.lower() for capability in options["capabilities"]))
    endpoints = [url if url.startswith("http") else f"https://{url}" for url in endpoints]
    require(not TALOS.image_routes_to_harbor(reference, {host: {"endpoints": endpoints}}),
            "bootstrap_registry_routes_to_harbor")
    return scope, tuple(endpoints)


def verify_bootstrap_pull(expected, publication_run, talosconfig, execute=False, *, worker=None):
    verify_main(expected)
    context = kube_context()
    reference = bootstrap_reference(expected, publication_run)
    digest = reference.rsplit("@", 1)[1]
    declared_image = core_image()
    image = verify_application_spec(read_for_verification("argocd", "application", "harbor"), declared_image)
    if declared_image == CORE_CHANNEL:
        verify_core_updater(image)
    core = read("harbor", "deployment", "harbor-core")
    template = core["spec"]["template"]
    require(VERIFY.images(template) == {"core": image}, "core_image_mismatch")
    if worker is None:
        worker = template["spec"].get("nodeSelector", {}).get("kubernetes.io/hostname")
    node_ips = {name: ip for ip, name in TALOS.NODES.items()}
    require(worker in node_ips, "bootstrap_worker_unverified")
    node = read("default", "node", worker)
    status = node["status"]
    ip = node_ips[worker]
    boot_id = status["nodeInfo"]["bootID"]
    require(node["metadata"]["name"] == worker and status["nodeInfo"]["architecture"] == "amd64"
            and "node-role.kubernetes.io/control-plane" not in node["metadata"].get("labels", {})
            and {item["address"] for item in status["addresses"] if item["type"] == "InternalIP"} == {ip}
            and any(item["type"] == "Ready" and item["status"] == "True" for item in status["conditions"])
            and not node.get("spec", {}).get("unschedulable"), "bootstrap_worker_unverified")
    client = ("talosctl", "--talosconfig", str(Path(talosconfig).expanduser().resolve(strict=True)),
              "--endpoints", "10.1.0.199", "--nodes", ip)
    require(boot_id and run(*client, "read", "/proc/sys/kernel/random/boot_id").strip() == boot_id,
            "bootstrap_worker_unverified")
    for name in ("harbor-core-ecr-reader", BOOTSTRAP_SECRET):
        secret = read("harbor", "externalsecret", name)
        require(any(item["type"] == "Ready" and item["status"] == "True"
                    for item in secret.get("status", {}).get("conditions", [])), "bootstrap_secret_not_ready")
    account = read("harbor", "serviceaccount", BOOTSTRAP_ACCOUNT)
    require(account["automountServiceAccountToken"] is False and account["imagePullSecrets"] == [{"name": BOOTSTRAP_SECRET}],
            "bootstrap_service_account_unverified")
    verify_main(expected)
    require(kube_context() == context, "kube_context_changed")
    route = bootstrap_registry_route(client, reference)
    inventory = run(*client, "image", "list", "--namespace", "cri")
    require(inventory.startswith("NODE") and digest not in inventory, "bootstrap_image_not_cold")
    kubectl = ("kubectl", "--context", context["name"], "-n", "harbor")
    command = (*kubectl, "--request-timeout=15s", "create", "-f", "-", "-o", "json")
    manifest = bootstrap_pull_job(reference, worker)
    job_json = json.dumps(manifest)
    receipt = {"ready": True, "executed": execute, "expected_sha": expected, "worker": worker,
               "image": reference, "publication_run": publication_run}
    if not execute:
        run(*command, "--dry-run=server", input_data=job_json)
        return receipt
    job = json.loads(run(*command, input_data=job_json))
    name = job["metadata"]["name"]
    require(name == manifest["metadata"]["name"], "bootstrap_job_identity")
    identity = VERIFY.identity(job, "Job", "harbor", name)
    run(*kubectl, "--request-timeout=315s", "wait", "--for=condition=Complete",
        f"job/{name}", "--timeout=310s", timeout=320)
    require(kube_context() == context, "kube_context_changed")
    pods = VERIFY.items(read("harbor", "pods", "-l", f"batch.kubernetes.io/controller-uid={identity['uid']}"), "Pod")
    require(len(pods) == 1 and VERIFY.owned(pods[0], "Job", identity["uid"]), "bootstrap_pod_identity")
    pod = pods[0]
    spec, status = pod["spec"], pod["status"]
    containers = status["containerStatuses"]
    require(spec["nodeName"] == worker and spec["serviceAccountName"] == BOOTSTRAP_ACCOUNT
            and spec["imagePullSecrets"] == [{"name": BOOTSTRAP_SECRET}]
            and spec["automountServiceAccountToken"] is False and not spec.get("initContainers")
            and spec["containers"][0]["imagePullPolicy"] == "Always"
            and VERIFY.images(pod) == {"pull": reference} and status["phase"] == "Succeeded"
            and len(containers) == 1 and containers[0]["name"] == "pull"
            and containers[0]["imageID"].rsplit("@", 1)[-1] == digest
            and containers[0]["state"]["terminated"]["exitCode"] == 0, "bootstrap_pull_unverified")
    require(run(*client, "read", "/proc/sys/kernel/random/boot_id").strip() == boot_id, "bootstrap_worker_changed")
    require(bootstrap_registry_route(client, reference) == route, "bootstrap_resolver_changed")
    require(kube_context() == context, "kube_context_changed")
    verify_main(expected)
    return {**receipt, "job_uid": identity["uid"], "cold_pull_verified": True}


def preflight(expected):
    verify_main(expected)
    context = kube_context()
    declared_image = core_image()
    app = read_for_verification("argocd", "application", "harbor")
    image = contract(app, expected, declared_image)
    operation = app["status"]["operationState"]
    require(operation["phase"] == "Failed" and operation.get("finishedAt") and operation.get("startedAt")
            and TIMEOUT_MESSAGE.fullmatch(operation.get("message", "")), "not_completed_sync_timeout")
    require(not operation.get("operation", {}).get("sync", {}).get("dryRun", False),
            "dry_run_operation")
    updater = None
    if declared_image == CORE_CHANNEL:
        result = operation.get("syncResult", {})
        require(result.get("sources") == app["spec"]["sources"], "stale_operation_sources")
        updater = verify_core_updater(image)
    runtime(image)
    require(kube_context() == context, "kube_context_changed")
    return {"uid": app["metadata"]["uid"], "context": context, "operation_started": operation["startedAt"],
            "operation_finished": operation["finishedAt"], "image": image,
            "declared_image": declared_image, "updater": updater}


def postflight(expected, before):
    receipt = VERIFY.verify("harbor", expected, DEPLOYMENTS, read_for_verification)
    app = read_for_verification("argocd", "application", "harbor")
    image = contract(app, expected, before["declared_image"])
    require(image == before["image"], "core_image_override_changed")
    if before["updater"] is not None:
        require(verify_core_updater(image) == before["updater"], "core_updater_changed")
    operation = app["status"]["operationState"]
    require(app["metadata"]["uid"] == before["uid"] and operation["phase"] == "Succeeded"
            and operation.get("finishedAt") and operation.get("startedAt")
            and operation["startedAt"] != before["operation_started"]
            and operation["syncResult"]["revisions"] == [CHART, expected, expected],
            "recovery_operation_unverified")
    hooks = [item for item in operation["syncResult"]["resources"]
             if item.get("kind") == "Job" and item.get("namespace") == "harbor"
             and item.get("name") in HOOKS]
    require(len(hooks) == len(HOOKS) and {item["name"] for item in hooks} == HOOKS
            and all(item.get("group") == "batch" and item.get("hookType") == "PostSync"
                    and item.get("syncPhase") == "PostSync" and item.get("hookPhase") == "Succeeded"
                    for item in hooks), "postsync_hooks_unverified")
    runtime(image)
    verify_main(expected)
    return receipt


def recover(expected, execute=False):
    before = preflight(expected)
    if not execute:
        return {"ready": True, "executed": False, "expected_sha": expected}
    with argocd_server(before["context"], before["uid"]) as flags:
        # Server startup can take time; repeat every precondition after readiness.
        require(preflight(expected) == before, "preflight_changed")
        # Automated Applications sync their declared targets. The verified
        # current-main and exact-result checks bracket that resolution.
        run("argocd", "app", "sync", "harbor", *flags, "--timeout", "900", timeout=930)
        run("argocd", "app", "wait", "harbor", *flags,
            "--sync", "--health", "--operation", "--timeout", "900", timeout=930)
    require(kube_context() == before["context"], "kube_context_changed")
    postflight(expected, before)
    return {"ready": True, "executed": True, "controller_verified": True,
            "postsync_hooks_verified": True, "functional_acceptance": False, "expected_sha": expected}


def interrupted(_signal, _frame):
    raise Failure("interrupted")


def main(argv=None):
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        parser = VERIFY.Parser(description=__doc__)
        parser.add_argument("--expected-sha", required=True)
        parser.add_argument("--execute", action="store_true")
        parser.add_argument("--bootstrap-pull-run", metavar="RUN_ID")
        parser.add_argument("--bootstrap-worker")
        parser.add_argument("--talosconfig", type=Path)
        args = parser.parse_args(argv)
        require(bool(args.bootstrap_pull_run) == bool(args.talosconfig)
                and (args.bootstrap_worker is None or args.bootstrap_pull_run), "bootstrap_pull_options")
        result = (verify_bootstrap_pull(args.expected_sha, args.bootstrap_pull_run, args.talosconfig, args.execute,
                                        worker=args.bootstrap_worker)
                  if args.bootstrap_pull_run else recover(args.expected_sha, args.execute))
        print(json.dumps(result, sort_keys=True))
        return 0
    except Failure as error:
        code = str(error)
    except KeyboardInterrupt:
        code = "interrupted"
    except (OSError, subprocess.SubprocessError):
        code = "command_unavailable_or_failed"
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        code = "invalid_evidence"
    finally:
        signal.signal(signal.SIGTERM, previous)
    print(json.dumps({"ready": False, "blocker": code, "functional_acceptance": False}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
