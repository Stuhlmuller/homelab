#!/usr/bin/env python3
"""Validate Descheduler configuration and gate activation on live capacity."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "IaC/homelab/us-west-2/apps/descheduler"
APP_VALUES = Path("clusters/homelab/apps/descheduler")
CAPACITY = runpy.run_path(str(ROOT / "scripts/network-policy-candidate-report.py"))
CHARTS = runpy.run_path(str(Path(__file__).with_name("harbor-chart-publish.py")))
POLICY = runpy.run_path(str(Path(__file__).with_name("descheduler-policy-check.py")))
NODES = {"acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"}
JOB_SELECTOR = {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"}


def require(value, category):
    if not value:
        raise ValueError(category)


def runtime_changed(paths):
    return any(not path.endswith(".md") and (
        path.startswith("clusters/homelab/apps/descheduler/") or
        path.startswith("IaC/") and "/descheduler/" in path or path in {
            "scripts/ci/descheduler-release-check.py", "scripts/ci/descheduler-release-check-test.py",
            "scripts/ci/descheduler-policy-check.py", "scripts/ci/descheduler-cadence-check.sh",
            "scripts/network-policy-candidate-report.py", ".github/workflows/terragrunt-plan.yml",
        }) for path in paths)


def application():
    subprocess.run(["terragrunt", "--log-disable", "--working-dir", str(ROOT / "IaC"),
                    "stack", "generate"], check=True, timeout=60)
    config = subprocess.run([
        "terragrunt", "--log-disable", "--working-dir", str(STACK / "argocd"),
        "render", "--json", "--write=false", "--no-color",
    ], capture_output=True, text=True, timeout=60, check=True)
    rendered = json.loads(config.stdout)
    manifest = rendered["inputs"]["manifest"]
    _, values_ref, _ = manifest["spec"]["sources"]
    require(values_ref["repoURL"] == rendered["locals"]["defaults"]["repo_url"],
            "values_must_track_homelab")
    return manifest


def chart_inputs(manifest):
    spec = manifest["spec"]
    chart, values_ref, companion = spec["sources"]
    require(companion == {"repoURL": values_ref["repoURL"], "targetRevision": "main", "path": str(APP_VALUES)},
            "unexpected_descheduler_policy_source")
    require(not spec.get("source") and spec["destination"]["namespace"] == "kube-system",
            "unexpected_application_destination_or_sources")
    helm = chart["helm"]
    require(set(helm) <= {"releaseName", "valueFiles", "parameters"}, "unsupported_helm_options")
    reference, = helm["valueFiles"]
    prefix = f"${values_ref['ref']}/"
    require(reference.startswith(prefix) and values_ref["targetRevision"] == "main",
            "values_must_track_main")
    path = (ROOT / reference.removeprefix(prefix)).resolve()
    require(path.is_relative_to(ROOT / APP_VALUES), "values_outside_descheduler")
    parameters = helm["parameters"]
    require(len(parameters) == 2 and all(set(parameter) == {"name", "value"} for parameter in parameters),
            "invalid_cron_override")
    overrides = {parameter["name"]: parameter["value"] for parameter in parameters}
    require(overrides.get("kind") == "CronJob" and overrides.get("suspend") in {"true", "false"},
            "invalid_cron_override")
    require(chart["repoURL"] == CHARTS["DESTINATION"] and chart["chart"] == "descheduler"
            and helm.get("releaseName", manifest["metadata"]["name"]) == "descheduler",
            "unexpected_descheduler_chart")
    packages = CHARTS["validate"](json.loads(CHARTS["MANIFEST"].read_bytes()),
                                  json.loads(CHARTS["SOURCES"].read_bytes()))
    package, = [row for row in packages if row["chart"] == chart["chart"]
                and row["version"] == chart["targetRevision"]]
    return package, path, overrides


def template_command(package, directory):
    # CI uses the publisher's verified public fixture. Only Argo pulls from the private mirror.
    path = CHARTS["upstream_package"](package, directory, directory / "anonymous.json")
    return ["helm", "template", "descheduler", str(path), "--namespace", "kube-system"]


def validate_values(values):
    # Keep the values source fail-safe. Activation requires a protected registration apply.
    require(values.get("kind") == "CronJob" and values.get("suspend") is True,
            "unsafe_values_default")
    require(values.get("schedule") == "*/30 * * * *" and values.get("startingDeadlineSeconds") == 120,
            "unsafe_cron_schedule")


def fresh(value, now, seconds):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(stamp.tzinfo is not None and 0 <= (now - stamp).total_seconds() <= seconds, "stale_evidence")
    return stamp


def items(document, kind):
    require(document.get("kind") == kind + "List" and isinstance(document.get("items"), list)
            and isinstance(document.get("metadata", {}).get("resourceVersion"), str)
            and bool(document["metadata"]["resourceVersion"])
            and not document["metadata"].get("continue"), "incomplete_inventory")
    rows = document["items"]
    identities = [row["metadata"]["uid"] for row in rows]
    require(all(isinstance(uid, str) and uid for uid in identities)
            and len(set(identities)) == len(identities), "invalid_inventory_identity")
    return rows


def active(obj):
    return not any(item.get("type") in {"Complete", "Failed"} and item.get("status") == "True"
                   for item in obj.get("status", {}).get("conditions", []))


def owned(obj, owner, kind):
    return obj["metadata"].get("namespace") == owner["metadata"].get("namespace") and any(
        ref.get("controller") is True and ref.get("kind") == kind
        and ref.get("uid") == owner["metadata"]["uid"] for ref in obj["metadata"].get("ownerReferences", []))


def eligible(spec, node):
    if not all(node["metadata"]["labels"].get(key) == value
               for key, value in spec.get("nodeSelector", {}).items()):
        return False
    tolerations = spec.get("tolerations", [])
    for item in tolerations:
        require(item.get("operator", "Equal") in {"Equal", "Exists"}
                and item.get("effect", "") in {"", "NoSchedule", "NoExecute", "PreferNoSchedule"}
                and all(isinstance(item.get(key, ""), str) for key in ("key", "value")), "invalid_toleration")
    for taint in node.get("spec", {}).get("taints", []):
        require(taint["effect"] in {"NoSchedule", "NoExecute", "PreferNoSchedule"}, "invalid_taint")
        if taint["effect"] == "PreferNoSchedule":
            continue
        if not any(item.get("effect", "") in {"", taint["effect"]}
                   and (item.get("operator", "Equal") == "Exists"
                        and item.get("key", "") in {"", taint["key"]}
                        or item.get("operator", "Equal") == "Equal"
                        and item.get("key", "") == taint["key"]
                        and item.get("value", "") == taint.get("value", "")) for item in tolerations):
            return False
    return True


BATCH_LABEL = "homelab.stuhlmuller.dev/batch"
BATCH_AFFINITY = {"podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [{
    "topologyKey": "kubernetes.io/hostname",
    "namespaceSelector": {},
    "labelSelector": {"matchLabels": {BATCH_LABEL: "exclusive"}},
}]}}


def exclusive_batch(pod):
    return pod.get("metadata", {}).get("labels", {}).get(BATCH_LABEL) == "exclusive"


def demand(pod, *, recurring=False):
    spec = pod["spec"]
    if recurring and exclusive_batch(pod):
        require(spec.get("affinity") == BATCH_AFFINITY, "invalid_batch_anti_affinity")
    else:
        require(not spec.get("affinity"), "unsupported_placement_or_resources")
    require(spec.get("schedulerName", "default-scheduler") == "default-scheduler"
            and not any(spec.get(key) for key in ("topologySpreadConstraints", "schedulingGates",
                                                  "resources", "ephemeralContainers", "hostNetwork")),
            "unsupported_placement_or_resources")
    request = CAPACITY["pod_memory_request"](pod)
    limit = CAPACITY["memory_bytes"](spec.get("overhead", {}).get("memory", "0"))
    statuses = pod.get("status", {})
    observed = [*statuses.get("containerStatuses", []), *statuses.get("initContainerStatuses", [])]
    # Sum every init phase too: over-reserving is safer than a second resource scheduler.
    for container in [*spec["containers"], *spec.get("initContainers", [])]:
        require(not any(port.get("hostPort") for port in container.get("ports", [])), "unsupported_host_port")
        resources = container.get("resources", {})
        bound = CAPACITY["memory_bytes"](resources.get("limits", {}).get("memory", "0"))
        require(bound > 0 and bound >= CAPACITY["resource_memory"](container), "unbounded_memory_demand")
        for status in observed:
            current = status.get("resources", {}).get("limits", {}).get("memory")
            if status["name"] == container["name"] and current is not None:
                require(CAPACITY["memory_bytes"](current) == bound, "in_place_limit_changed")
        limit += bound
    require(limit >= request, "unbounded_memory_demand")
    return request, limit


def portable_claims(volumes, claims):
    """Match both sides of a live binding, including the UID after claim recreation."""
    by_name = {pv["metadata"]["name"]: pv for pv in volumes}
    result = set()
    for claim in claims:
        meta = claim["metadata"]
        pv = by_name.get(claim["spec"].get("volumeName"))
        if not pv or any(obj["metadata"].get("deletionTimestamp") or obj["status"]["phase"] != "Bound"
                         for obj in (pv, claim)):
            continue
        spec = pv["spec"]
        if (spec.get("nfs", {}).get("server") == "10.1.0.2" and not spec.get("nodeAffinity")
                and "ReadWriteMany" in claim["spec"].get("accessModes", [])
                and all(spec.get("claimRef", {}).get(key) == meta[key] for key in ("namespace", "name", "uid"))):
            result.add((meta["namespace"], meta["name"]))
    return result


def candidate(pod, portable):
    meta, spec = pod["metadata"], pod["spec"]
    annotations = meta.get("annotations", {})
    if "descheduler.alpha.kubernetes.io/evict" in annotations:
        raise ValueError("forced_eviction_bypasses_guards")
    if meta.get("labels", {}).get(POLICY["PORTABLE_LABEL"]) != "portable":
        return False
    owners = meta.get("ownerReferences", [])
    require(len(owners) == 1 and owners[0].get("controller") is True and owners[0]["kind"] == "ReplicaSet"
            and "kubernetes.io/config.mirror" not in annotations and spec.get("priority", 0) < 2000000000
            and meta["namespace"] != "kube-system" and not spec.get("nodeSelector"),
            "unsafe_portable_workload")
    for volume in spec.get("volumes", []):
        if "persistentVolumeClaim" in volume:
            require((meta["namespace"], volume["persistentVolumeClaim"]["claimName"]) in portable,
                    "unverified_portable_claim")
        else:
            require(set(volume) - {"name"} <= {"configMap", "secret", "projected", "downwardAPI"},
                    "unsupported_portable_volume")
    return True


def check_nodes(nodes, leases, now):
    require({node["metadata"]["name"] for node in nodes} == NODES and len(nodes) == len(NODES),
            "unexpected_nodes")
    leases_by_name = {}
    for lease in leases:
        leases_by_name.setdefault(lease["metadata"]["name"], []).append(lease)
    for node in nodes:
        name = node["metadata"]["name"]
        require(not node.get("spec", {}).get("unschedulable"), "unschedulable_node")
        conditions = node["status"]["conditions"]
        for kind, expected in (("Ready", "True"), ("MemoryPressure", "False"),
                               ("DiskPressure", "False"), ("PIDPressure", "False")):
            require([row.get("status") for row in conditions if row.get("type") == kind] == [expected],
                    "unhealthy_node")
        fresh(next(row["lastHeartbeatTime"] for row in conditions if row["type"] == "Ready"), now, 360)
        matches = leases_by_name.get(name, [])
        require(len(matches) == 1, "invalid_node_lease")
        lease = matches[0]
        require(lease["spec"]["holderIdentity"] == name
                and any(ref.get("kind") == "Node" and ref.get("uid") == node["metadata"]["uid"]
                        for ref in lease["metadata"].get("ownerReferences", [])), "invalid_node_lease")
        fresh(lease["spec"]["renewTime"], now, 90)


def check(nodes, leases, pods, crons, jobs, summaries, now, portable=frozenset()):
    check_nodes(nodes, leases, now)
    live = [pod for pod in pods if pod["status"]["phase"] not in {"Succeeded", "Failed"}]
    require(all(pod["status"]["phase"] == "Running" and pod["spec"].get("nodeName") in NODES
                and not pod["metadata"].get("deletionTimestamp")
                and any(row.get("type") == "Ready" and row.get("status") == "True"
                        for row in pod["status"].get("conditions", [])) for pod in live), "unsettled_placement")
    pods_by_node = {name: [] for name in NODES}
    candidates = []
    for pod in live:
        if candidate(pod, portable):
            candidates.append((pod, demand(pod)))
        pods_by_node[pod["spec"]["nodeName"]].append(pod)
    active_jobs = [job for job in jobs if active(job)]
    requests = {id(pod): size[0] for pod, size in candidates}
    cron_jobs = []
    template_demands = {}
    classified = set()
    for cron in crons:
        meta = cron["metadata"]
        if (meta["namespace"], meta["name"]) == ("kube-system", "descheduler") and not cron["spec"].get("suspend"):
            runner = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
            require(any(eligible(runner, node) for node in nodes), "no_eligible_descheduler_host")
        current = [job for job in active_jobs if owned(job, cron, "CronJob")]
        suspended = cron["spec"].get("suspend", False)
        require(type(suspended) is bool, "invalid_cron_suspend")
        templates = [job["spec"] for job in current]
        if not suspended:
            templates.append(cron["spec"]["jobTemplate"]["spec"])
        require(all(not template["template"]["spec"].get("nodeName") for template in templates),
                "unsupported_job_placement")
        cron_jobs.append((cron, current, templates))
        classified.update(job["metadata"]["uid"] for job in current)
    for node in nodes:
        name = node["metadata"]["name"]
        summary = summaries[name]
        require(summary["node"]["nodeName"] == name, "wrong_summary_node")
        memory = summary["node"]["memory"]
        node_time = fresh(memory["time"], now, 120)
        require(type(memory.get("availableBytes")) is int and 0 <= memory["availableBytes"] <= CAPACITY["memory_bytes"](node["status"]["capacity"]["memory"]),
                "invalid_available_memory")
        bound = pods_by_node[name]

        measurements = {}
        for row in summary["pods"]:
            ref = row.get("podRef")
            if isinstance(ref, dict) and isinstance(ref.get("uid"), str):
                measurements.setdefault(ref["uid"], []).append(row)

        def measured(pod):
            meta = pod["metadata"]
            ref = {key: meta[key] for key in ("name", "namespace", "uid")}
            matches = [row for row in measurements.get(meta["uid"], []) if row["podRef"] == ref]
            require(len(matches) == 1, "missing_pod_measurement")
            value = matches[0]["memory"]
            stamp = fresh(value["time"], now, 120)
            require(abs((node_time - stamp).total_seconds()) <= 30
                    and type(value.get("workingSetBytes")) is int and value["workingSetBytes"] >= 0,
                    "invalid_pod_measurement")
            return value["workingSetBytes"]

        moving_request = moving_limit = 0
        for pod, (request, limit) in candidates:
            if pod["spec"]["nodeName"] == name:
                require(measured(pod) <= limit, "candidate_exceeds_bound")
            elif eligible(pod["spec"], node):
                moving_request = max(moving_request, request)
                moving_limit = max(moving_limit, limit)
        reserved_request = reserved_limit = 0
        exclusive_request = exclusive_limit = 0
        require(sum(exclusive_batch(pod) for pod in bound) <= 1, "overlapping_exclusive_jobs")
        for cron, current, all_templates in cron_jobs:
            templates = [template for template in all_templates if eligible(template["template"]["spec"], node)]
            present = [pod for pod in bound if any(owned(pod, job, "Job") for job in current)] if current else []
            if not templates and not present:
                continue
            require(cron["spec"].get("concurrencyPolicy") == "Forbid" and len(current) <= 1,
                    "unbounded_recurring_overlap")
            demands = []
            for template in templates:
                # The template objects remain live and unchanged for this inventory.
                key = id(template)
                if key not in template_demands:
                    require(type(template.get("parallelism", 1)) is int and template.get("parallelism", 1) == 1
                            and type(template.get("completions", 1)) is int and template.get("completions", 1) == 1
                            and template.get("completionMode", "NonIndexed") == "NonIndexed", "unsupported_job_placement")
                    template_demands[key] = demand(template["template"], recurring=True)
                demands.append(template_demands[key])
            require(len(present) <= 1, "overlapping_job_pods")
            resident_request = used = 0
            if present:
                resident = demand(present[0], recurring=True)
                demands.append(resident)
                resident_request = resident[0]
                requests[id(present[0])] = resident_request
                used = measured(present[0])
            maximum = max(limit for _, limit in demands)
            require(used <= maximum, "job_exceeds_bound")
            request = max(size for size, _ in demands)
            # Count a transitioning CronJob separately until every version
            # (including the admitted Pod) has the same mutual exclusion.
            versions = [item["template"] for item in templates] + present
            if all(exclusive_batch(version) for version in versions):
                require(node["metadata"]["labels"].get("kubernetes.io/hostname") == name,
                        "invalid_batch_topology")
                # No credit for a running member. Keep a full slot available.
                exclusive_request = max(exclusive_request, request)
                exclusive_limit = max(exclusive_limit, maximum)
            else:
                reserved_request += max(0, request - resident_request)
                reserved_limit += maximum - used
        reserved_request += exclusive_request
        reserved_limit += exclusive_limit
        wanted_request = moving_request + reserved_request
        wanted_limit = moving_limit + reserved_limit
        available = CAPACITY["memory_bytes"](node["status"]["allocatable"]["memory"])
        allocated = sum(requests[id(pod)] if id(pod) in requests else CAPACITY["pod_memory_request"](pod)
                        for pod in bound)
        require(available >= allocated + wanted_request,
                "insufficient_request_headroom")
        require(memory["availableBytes"] >= wanted_limit, "insufficient_physical_headroom")
    require(all(job["metadata"]["uid"] in classified for job in active_jobs), "unclassified_job")


def read_json(*args):
    result = subprocess.run(["kubectl", "--request-timeout=15s", *args], capture_output=True,
                            text=True, timeout=25, check=True)
    require(len(result.stdout) <= 16 * 1024 * 1024, "response_too_large")
    return json.loads(result.stdout or "null")


def prospective_crons(crons, desired):
    def is_descheduler(cron):
        meta = cron["metadata"]
        return (meta["namespace"], meta["name"]) == ("kube-system", "descheduler")

    incumbents = [cron for cron in crons if is_descheduler(cron)]
    require(len(incumbents) <= 1 and is_descheduler(desired), "invalid_descheduler_cron")
    require(desired["kind"] == "CronJob" and desired["spec"].get("suspend", False) is False,
            "render_did_not_activate_descheduler")
    metadata = incumbents[0]["metadata"] if incumbents else {
        **desired["metadata"], "uid": "prospective-descheduler"
    }
    return [cron for cron in crons if not is_descheduler(cron)] + [
        {"metadata": metadata, "spec": desired["spec"]}
    ]


def render(command, values, overrides, legacy_values=None):
    args = [*command, "--values", str(values)]
    for name, value in overrides.items():
        args.extend(("--set", f"{name}={value}"))
    chart = subprocess.run(args, input=legacy_values, capture_output=True, text=True, timeout=45, check=True)
    rendered = subprocess.run(["yq", "eval-all", "-o=json", "-I=0", "[.]", "-"], input=chart.stdout,
                              capture_output=True, text=True, timeout=15, check=True)
    return json.loads(rendered.stdout)


def check_cron(objects, suspended, *, check_schedule=True):
    workloads = [item for item in objects if item and
                 item["kind"] in {"CronJob", "Job", "Deployment", "DaemonSet", "StatefulSet"}]
    cron, = workloads
    spec = cron["spec"]
    require(cron["kind"] == "CronJob" and cron["metadata"]["name"] == "descheduler"
            and spec["concurrencyPolicy"] == "Forbid" and spec.get("suspend", False) is suspended,
            "unexpected_rendered_cronjob")
    if check_schedule:
        require(spec["schedule"] == "*/30 * * * *" and spec["startingDeadlineSeconds"] == 120,
                "unexpected_rendered_schedule")
        template = spec["jobTemplate"]["spec"]["template"]
        runner = template["spec"]
        require(runner.get("nodeSelector") == JOB_SELECTOR, "unexpected_descheduler_placement")
        require(exclusive_batch(template) and runner.get("affinity") == BATCH_AFFINITY,
                "unexpected_descheduler_batch_slot")
        require(not runner.get("priorityClassName"), "unexpected_descheduler_priority")
        labels = template["metadata"]["labels"]
        require(runner.get("serviceAccountName") == "descheduler" and not runner.get("hostNetwork")
                and all(labels.get(f"app.kubernetes.io/{key}") == "descheduler" for key in ("name", "instance")),
                "unexpected_descheduler_identity")
    return cron


def check_cadence(command, values_path, overrides, legacy_values):
    fallback = {**overrides, "suspend": "true"}
    check_cron(render(command, values_path, fallback), True)
    rendered = render(command, values_path, overrides)
    check_cron(rendered, overrides["suspend"] == "true")
    POLICY["check_rendered"](rendered)
    check_cron(render(command, "-", fallback, legacy_values), True, check_schedule=False)
    print("Descheduler chart and suspended fallback render the expected CronJobs.")


def renovate_placement(nodes, crons, name):
    # Work only on the private inventory snapshot. Keep every existing eligible host.
    key = "homelab.stuhlmuller.dev/renovate-capacity"
    host, = [node for node in nodes if node["metadata"]["name"] == name]
    labels = host["metadata"]["labels"]
    require(key not in labels or labels[key] == "verified", "unexpected_qualification")
    rendered = subprocess.check_output(
        ["kubectl", "kustomize", "clusters/homelab/apps/renovate"], cwd=ROOT, text=True, timeout=30)
    desired, = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", '[select(.kind == "CronJob" and .metadata.name == "renovate")]', "-"],
        input=rendered, text=True, timeout=10))
    require(desired["metadata"]["namespace"] == "automation" and desired["spec"]["suspend"] is False,
            "unexpected_renovate_schedule")
    live, = [cron for cron in crons if cron["metadata"]["namespace"] == "automation"
             and cron["metadata"]["name"] == "renovate"]
    template = desired["spec"]["jobTemplate"]["spec"]["template"]
    require(template["spec"]["nodeSelector"] == {key: "verified"} and exclusive_batch(template),
            "unexpected_renovate_placement")
    labels[key] = "verified"
    require(eligible(template["spec"], host), "ineligible_renovate_node")
    live["spec"] = desired["spec"]


def collect_live_capacity_evidence(desired_cron=None, *, renovate_node=None):
    started = time.monotonic()
    nodes = items(read_json("get", "--raw", "/api/v1/nodes?limit=0"), "Node")
    leases = items(read_json("get", "--raw", "/apis/coordination.k8s.io/v1/namespaces/kube-node-lease/leases?limit=0"), "Lease")
    check_nodes(nodes, leases, datetime.now(timezone.utc))
    pods = items(read_json("get", "--raw", "/api/v1/pods?limit=0"), "Pod")
    crons = items(read_json("get", "--raw", "/apis/batch/v1/cronjobs?limit=0"), "CronJob")
    if desired_cron is not None:
        crons = prospective_crons(crons, desired_cron)
    jobs = items(read_json("get", "--raw", "/apis/batch/v1/jobs?limit=0"), "Job")
    summaries = {name: read_json("get", "--raw", f"/api/v1/nodes/{name}/proxy/stats/summary") for name in sorted(NODES)}
    volumes = items(read_json("get", "--raw", "/api/v1/persistentvolumes?limit=0"), "PersistentVolume")
    claims = items(read_json("get", "--raw", "/api/v1/persistentvolumeclaims?limit=0"), "PersistentVolumeClaim")
    after = items(read_json("get", "--raw", "/api/v1/nodes?limit=0"), "Node")
    def identities(rows):
        return sorted((row["metadata"]["name"], row["metadata"]["uid"],
                       row["status"]["nodeInfo"]["bootID"]) for row in rows)
    require(identities(nodes) == identities(after) and time.monotonic() - started <= 60, "inventory_changed")
    if renovate_node:
        renovate_placement(after, crons, renovate_node)
    check(after, leases, pods, crons, jobs, summaries, datetime.now(timezone.utc), portable_claims(volumes, claims))
    if renovate_node:
        print(f"Projected Renovate reservation passed for {renovate_node} with existing hosts and one eviction.")
    else:
        print("Descheduler one-eviction activation evidence passed; N-1 capacity remains unproven.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--base-ref")
    modes.add_argument("--activation-preflight", action="store_true")
    modes.add_argument("--cadence", action="store_true")
    modes.add_argument("--renovate-placement", choices=sorted(NODES))
    args = parser.parse_args()
    try:
        if args.renovate_placement:
            collect_live_capacity_evidence(renovate_node=args.renovate_placement)
            return 0
        if args.base_ref is not None:
            paths = subprocess.run(["git", "diff", "--name-only", "-z", f"{args.base_ref}...HEAD"],
                                   capture_output=True, text=True, timeout=15, check=True).stdout.split("\0")
            if not runtime_changed(paths):
                print("Descheduler runtime unchanged; activation check not applicable.")
                return 0
        package, values_path, overrides = chart_inputs(application())
        values = json.loads(subprocess.run(["yq", "-o=json", ".", str(values_path)],
                            capture_output=True, text=True, timeout=15, check=True).stdout)
        validate_values(values)
        if args.cadence:
            with tempfile.TemporaryDirectory() as directory:
                command = template_command(package, Path(directory))
                check_cadence(command, values_path, overrides, sys.stdin.read())
            return 0
        POLICY["check"]({"apiVersion": "descheduler/v1alpha2", "kind": "DeschedulerPolicy",
                         **values["deschedulerPolicy"]})
        if args.activation_preflight and overrides["suspend"] == "false":
            cron = read_json("-n", "kube-system", "get", "cronjob", "descheduler", "--ignore-not-found", "-o", "json")
            if cron and cron["spec"].get("suspend", False) is False:
                print("Descheduler is already active.")
                return 0
            with tempfile.TemporaryDirectory() as directory:
                rendered = render(template_command(package, Path(directory)), values_path, overrides)
            POLICY["check_rendered"](rendered)
            collect_live_capacity_evidence(check_cron(rendered, False))
        else:
            print("Descheduler configuration validated.")
        return 0
    except (AssertionError, OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            AttributeError, IndexError, ArithmeticError) as error:
        if args.cadence:
            detail = error.stderr if isinstance(error, subprocess.CalledProcessError) else str(error)
            print(f"::error::Descheduler cadence check failed: {detail}", file=sys.stderr)
        else:
            print("::error::Descheduler readiness or bounded capacity is unverified; private diagnostics withheld.",
                  file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
