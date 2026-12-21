#!/usr/bin/env python3
"""Check the first worker locally, or use the existing protected evacuation."""

import argparse
import ipaddress
import json
import os
import re
import runpy
import subprocess
from pathlib import Path

GIT_SHA_RE = re.compile(r"[0-9a-f]{40}")
REPOSITORY = "Stuhlmuller/homelab"
WORKER = "zimaboard-2"
NODES = {"acer", "zimaboard-0", "zimaboard-1", WORKER}
APP = "platform-cilium"
ROUTER_SELECTOR = "tailscale.com/parent-resource=homelab-exit-node,tailscale.com/parent-resource-type=connector"
CHECK_WORKER = "zimaboard-0"
ROOT = Path(__file__).resolve().parents[1]
CHECK_SOURCES = ("IaC", "flake.nix", "flake.lock", "clusters/homelab/platform/cilium", "scripts/config/platform-maintenance.json",
                 "scripts/cilium-evacuate-worker.py", "scripts/cilium-route-preflight.py", "scripts/cilium-cutover-check.py")


def run(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()


def kube(*args, timeout=30):
    return run("kubectl", f"--request-timeout={timeout}s", *args, timeout=timeout + 10)


def get(*args):
    return json.loads(kube("get", *args, "-o", "json"))


def check_main(sha):
    if run("gh", "api", f"repos/{REPOSITORY}/git/ref/heads/main", "--jq", ".object.sha") != sha:
        raise ValueError("main moved before worker evacuation")


def require_overlay(app, nodes, daemonsets, sha):
    status = app["status"]
    if status["sync"]["status"] != "Synced" or status["health"]["status"] != "Healthy":
        raise ValueError("Cilium coexistence Application must be Synced and Healthy")
    sync = app["spec"]["syncPolicy"]["automated"]
    if sync["enabled"] is not True:
        raise ValueError("Cilium coexistence overlay is not enabled")
    revisions = status["sync"].get("revisions", [])
    if revisions != ["1.20.5", sha]:
        raise ValueError("Cilium Application has not observed the reviewed chart and exact main revision")
    if any(resource["kind"] == "CiliumNodeConfig" for resource in status.get("resources", [])):
        raise ValueError("Node cutover configuration is already tracked")
    if {node["metadata"]["name"] for node in nodes} != NODES:
        raise ValueError("Unexpected Kubernetes node inventory")
    if any(node["metadata"]["name"] != WORKER and node["spec"].get("unschedulable")
           for node in nodes):
        raise ValueError("A different node is already cordoned")
    for daemonset in daemonsets:
        metadata, status = daemonset["metadata"], daemonset["status"]
        if status.get("observedGeneration") != metadata["generation"] or any(
            status.get(field) != len(NODES)
            for field in ("desiredNumberScheduled", "numberReady", "updatedNumberScheduled", "numberAvailable")
        ):
            raise ValueError(f"{metadata['name']} is not current and ready on every node")


def ready_elsewhere(namespace, labels):
    pods = get("pods", "-n", namespace, "-l", labels)["items"]
    return any(pod["spec"].get("nodeName") in NODES - {WORKER}
               and not pod["metadata"].get("deletionTimestamp")
               and any(condition["type"] == "Ready" and condition["status"] == "True"
                       for condition in pod.get("status", {}).get("conditions", []))
               for pod in pods)


def complete(*args):
    data = get(*args)
    page = data.get("metadata", {})
    if page.get("continue") or page.get("remainingItemCount") or not isinstance(data.get("items"), list):
        raise ValueError("Readiness requires complete Kubernetes list responses")
    return data["items"]


def pod_ready(pod):
    return (not pod["metadata"].get("deletionTimestamp")
            and pod.get("status", {}).get("phase") == "Running"
            and any(condition["type"] == "Ready" and condition["status"] == "True"
                    for condition in pod.get("status", {}).get("conditions", [])))


def selector_matches(labels, selector):
    if not selector or not selector.get("matchLabels", {}).items() <= labels.items():
        return False
    for row in selector.get("matchExpressions", []):
        key, operator, values = row["key"], row["operator"], row.get("values", [])
        if operator == "In":
            matched = key in labels and labels[key] in values
        elif operator == "NotIn":
            matched = key not in labels or labels[key] not in values
        elif operator == "Exists":
            matched = key in labels
        elif operator == "DoesNotExist":
            matched = key not in labels
        else:
            raise ValueError(f"Unsupported label selector operator {operator}")
        if not matched:
            return False
    return True


def require_manual_overlay(app, config, declared, sha):
    sources = app["spec"]["sources"]
    chart, values = sources
    status = app["status"]
    expected = [f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                for name in ("migration", "homelab", "coexistence")]
    if (sources != declared or app.get("operation")
            or app["spec"]["syncPolicy"]["automated"]["enabled"] is not False
            or status["health"]["status"] != "Healthy" or status["sync"]["status"] != "Synced"
            or status.get("operationState", {}).get("phase") != "Succeeded"
            or chart["repoURL"] != "https://helm.cilium.io" or chart["chart"] != "cilium"
            or chart["helm"] != {"releaseName": "cilium", "valueFiles": expected}
            or values != {"repoURL": f"https://github.com/{REPOSITORY}.git",
                          "targetRevision": "main", "ref": "values"}
            or status["sync"]["revisions"] != [chart["targetRevision"], sha]
            or any(resource["kind"] == "CiliumNodeConfig" for resource in status.get("resources", []))):
        raise ValueError("Expected the exact-main, idle manual coexistence Application without NodeConfig")
    required = {"enable-policy": "never", "custom-cni-conf": "true", "routing-mode": "tunnel",
                "tunnel-protocol": "vxlan", "tunnel-port": "8473", "kube-proxy-replacement": "false",
                "enable-hubble": "false", "unmanaged-pod-watcher-interval": "0"}
    data = config["data"]
    if (not required.items() <= data.items() or data.get("cni-chaining-mode", "none") != "none"
            or any(data.get(key, "false") != "false" for key in (
                "set-cilium-node-taints", "remove-cilium-node-taints", "set-cilium-node-status",
                "enable-policy-secrets-sync"))):
        raise ValueError("Live Cilium configuration is not the kube-proxy-preserving coexistence overlay")


def require_nodes_and_daemonsets(nodes, daemonsets, pods):
    hosts = json.loads((ROOT / "scripts/config/platform-maintenance.json").read_text())["expectedStart"]["nodes"]
    if len(nodes) != len(NODES) or {node["metadata"]["name"] for node in nodes} != NODES:
        raise ValueError("Unexpected Kubernetes node inventory")
    for node in nodes:
        meta, status = node["metadata"], node["status"]
        conditions = {row["type"]: row["status"] for row in status["conditions"]}
        if (meta.get("deletionTimestamp") or node["spec"].get("unschedulable")
                or conditions.get("Ready") != "True"
                or conditions.get("NetworkUnavailable", "False") != "False"
                or any(conditions.get(key) != "False" for key in ("MemoryPressure", "DiskPressure", "PIDPressure"))
                or "io.cilium.migration/cilium-default" in meta.get("labels", {})
                or [row["address"] for row in status["addresses"] if row["type"] == "InternalIP"]
                != [hosts[meta["name"]]["address"]]):
            raise ValueError(f"{meta['name']} must be the expected Ready, unpressured, uncordoned, unmigrated node")
    required = {("kube-system", name) for name in ("cilium", "cilium-envoy", "kube-flannel", "kube-multus-ds", "kube-proxy")}
    required |= {("istio-system", name) for name in ("istio-cni-node", "ztunnel")}
    found = set()
    for daemonset in daemonsets:
        meta, status = daemonset["metadata"], daemonset["status"]
        key = meta["namespace"], meta["name"]
        desired = status["desiredNumberScheduled"]
        if key in found:
            raise ValueError(f"Duplicate DaemonSet {'/'.join(key)} in inventory")
        found.add(key)
        if (meta.get("deletionTimestamp") or status.get("observedGeneration") != meta["generation"]
                or status.get("numberMisscheduled", 0) != 0
                or any(status.get(field) != desired for field in (
                    "currentNumberScheduled", "updatedNumberScheduled", "numberReady", "numberAvailable"))
                or (key in required and desired != len(NODES))):
            raise ValueError(f"DaemonSet {'/'.join(key)} is not current and ready at its desired coverage")
        if key in required:
            selector = daemonset["spec"]["selector"]
            if key[1] == "kube-proxy" and selector.get("matchLabels") != {"tier": "node", "k8s-app": "kube-proxy"}:
                raise ValueError("Unexpected live kube-proxy selector")
            covered = [pod["spec"].get("nodeName") for pod in pods if pod_ready(pod)
                       and pod["metadata"]["namespace"] == key[0]
                       and selector_matches(pod["metadata"].get("labels", {}), selector)
                       and any(ref.get("controller") is True and ref.get("kind") == "DaemonSet"
                               and ref.get("uid") == meta["uid"]
                               for ref in pod["metadata"].get("ownerReferences", []))]
            if len(covered) != len(NODES) or set(covered) != NODES:
                raise ValueError(f"DaemonSet {'/'.join(key)} lacks current Ready Pods on all four nodes")
    if not required <= found:
        raise ValueError("Required DaemonSets are missing: " + ", ".join("/".join(key) for key in sorted(required - found)))


def survival_findings(pods, services, slices):
    """Conservatively require existing survivors; never assume rescheduling succeeds."""
    findings = []
    active = [pod for pod in pods if pod.get("status", {}).get("phase") not in {"Succeeded", "Failed"}]
    by_uid = {pod["metadata"]["uid"]: pod for pod in active}
    target_uids = {uid for uid, pod in by_uid.items() if pod["spec"].get("nodeName") == CHECK_WORKER}
    survivors = [pod for pod in active if pod_ready(pod) and pod["spec"].get("nodeName") in NODES - {CHECK_WORKER}]
    required = (
        ("kube-system", {"k8s-app": "kube-dns"}),
        ("automation", {"app.kubernetes.io/name": "adguard"}),
        ("harbor", {"app": "harbor", "component": "core", "release": "harbor"}),
        ("tailscale", dict(part.split("=", 1) for part in ROUTER_SELECTOR.split(","))),
    )
    for namespace, labels in required:
        if not any(pod["metadata"]["namespace"] == namespace
                   and labels.items() <= pod["metadata"].get("labels", {}).items() for pod in survivors):
            findings.append(f"Required {namespace} Pods selected by {labels} lack a Ready survivor off {CHECK_WORKER}")

    def controller(pod):
        return next((ref for ref in pod["metadata"].get("ownerReferences", []) if ref.get("controller") is True), {})

    for pod in active:
        if pod["spec"].get("nodeName") != CHECK_WORKER:
            continue
        meta = pod["metadata"]
        owner = controller(pod)
        if owner.get("kind") == "DaemonSet" or "kubernetes.io/config.mirror" in meta.get("annotations", {}):
            continue
        if (owner.get("kind") not in {"ReplicaSet", "StatefulSet", "ReplicationController"}
                or not owner.get("uid") or not any(
                    other["metadata"]["namespace"] == meta["namespace"]
                    and controller(other).get("uid") == owner["uid"] for other in survivors)):
            findings.append(f"Pod {meta['namespace']}/{meta['name']} needs an accepted Ready replacement off {CHECK_WORKER}")

    for service in services:
        meta, spec = service["metadata"], service["spec"]
        selector = spec.get("selector")
        if not selector or spec.get("type") == "ExternalName":
            continue
        matching = {uid for uid, pod in by_uid.items() if pod["metadata"]["namespace"] == meta["namespace"]
                    and selector.items() <= pod["metadata"].get("labels", {}).items()}
        groups = [group for group in slices if group["metadata"]["namespace"] == meta["namespace"]
                  and not group["metadata"].get("deletionTimestamp")
                  and group["metadata"].get("labels", {}).get("kubernetes.io/service-name") == meta["name"]
                  and any(ref.get("kind") == "Service" and ref.get("uid") == meta["uid"]
                          for ref in group["metadata"].get("ownerReferences", []))]
        targeted_endpoint = any(endpoint.get("targetRef", {}).get("kind") == "Pod"
                                and endpoint.get("targetRef", {}).get("uid") in target_uids
                                for group in groups for endpoint in group.get("endpoints") or [])
        if not matching & target_uids and not targeted_endpoint:
            continue  # No current selector or Service-owned endpoint depends on this worker.
        families = spec["ipFamilies"]
        if (not families or len(set(families)) != len(families)
                or not set(families) <= {"IPv4", "IPv6"}):
            raise ValueError(f"Service {meta['namespace']}/{meta['name']} has an invalid address-family inventory")
        surviving_ports = set()
        surviving_families = set()
        for group in groups:
            family = group["addressType"]
            if family not in families:
                continue
            for endpoint in group.get("endpoints") or []:
                ref = endpoint.get("targetRef", {})
                pod = by_uid.get(ref.get("uid"), {})
                if (ref.get("kind") != "Pod" or ref.get("uid") not in matching
                        or ref.get("name") != pod["metadata"]["name"]
                        or ref.get("namespace") != meta["namespace"]
                        or pod not in survivors or endpoint.get("nodeName") != pod["spec"]["nodeName"]
                        or endpoint.get("conditions", {}).get("ready") is not True
                        or endpoint.get("conditions", {}).get("terminating", False)
                        or not any(address in {row["ip"] for row in pod.get("status", {}).get("podIPs", [])}
                                   and f"IPv{ipaddress.ip_address(address).version}" == family
                                   for address in endpoint.get("addresses", []))):
                    continue
                surviving_families.add(family)
                for port in spec.get("ports") or []:
                    protocol = port.get("protocol", "TCP")
                    target = port.get("targetPort", port["port"])
                    numbers = {target} if isinstance(target, int) else {
                        entry["containerPort"] for container in pod["spec"].get("containers", [])
                        for entry in container.get("ports", [])
                        if entry.get("name") == target and entry.get("protocol", "TCP") == protocol}
                    key = port.get("name", ""), protocol
                    if any((entry.get("name") or "", entry.get("protocol", "TCP")) == key
                           and entry.get("port") in numbers for entry in group.get("ports") or []):
                        surviving_ports.add((family, *key))
        for family in families:
            ports = spec.get("ports") or []
            if not ports and family not in surviving_families:
                findings.append(f"Service {meta['namespace']}/{meta['name']} {family} has no current Ready endpoint off {CHECK_WORKER}")
            for port in ports:
                if (family, port.get("name", ""), port.get("protocol", "TCP")) not in surviving_ports:
                    findings.append(f"Service {meta['namespace']}/{meta['name']} port {port['port']} ({family}) has no current Ready endpoint off {CHECK_WORKER}")
    return findings


def target_impact(pods, services, slices, node=CHECK_WORKER):
    """List workload and Service references currently tied to the maintenance node."""
    active = [pod for pod in pods if pod["spec"].get("nodeName") == node
              and pod.get("status", {}).get("phase") not in {"Succeeded", "Failed"}]
    by_uid = {pod["metadata"].get("uid"): pod for pod in active if pod["metadata"].get("uid")}
    affected_services = set()
    for service in services:
        meta, spec = service["metadata"], service["spec"]
        selector = spec.get("selector") or {}
        if selector and any(pod["metadata"].get("namespace") == meta["namespace"]
               and selector.items() <= pod["metadata"].get("labels", {}).items() for pod in active):
            affected_services.add((meta["namespace"], meta["name"]))
    for group in slices:
        meta = group.get("metadata", {})
        if any(endpoint.get("targetRef", {}).get("kind") == "Pod"
               and endpoint.get("targetRef", {}).get("uid") in by_uid
               for endpoint in group.get("endpoints") or []):
            name = meta.get("labels", {}).get("kubernetes.io/service-name")
            if name:
                affected_services.add((meta.get("namespace", "default"), name))
    pod_names = sorted(f"{pod['metadata']['namespace']}/{pod['metadata']['name']}" for pod in active)
    service_names = sorted(f"{namespace}/{name}" for namespace, name in affected_services)
    return pod_names, service_names


def downtime_findings(pods, pvcs, pvs, node=CHECK_WORKER):
    """Reject termination, active Job, or unretained/unbound target workload state."""
    findings = []
    active = [pod for pod in pods if pod["spec"].get("nodeName") == node
              and pod.get("status", {}).get("phase") not in {"Succeeded", "Failed"}]
    claims = set()
    for pod in active:
        meta = pod["metadata"]
        name = f"{meta['namespace']}/{meta['name']}"
        if meta.get("deletionTimestamp"):
            findings.append(f"Pod {name} is already terminating on {node}")
        if any(ref.get("controller") is True and ref.get("kind") == "Job"
               for ref in meta.get("ownerReferences", [])):
            findings.append(f"Active batch Job Pod {name} is running on {node}")
        for volume in pod.get("spec", {}).get("volumes", []):
            claim_name = volume.get("persistentVolumeClaim", {}).get("claimName")
            if claim_name:
                claims.add((meta["namespace"], claim_name))

    pv_by_name = {pv.get("metadata", {}).get("name"): pv for pv in pvs}
    pvc_by_key = {(pvc.get("metadata", {}).get("namespace"), pvc.get("metadata", {}).get("name")): pvc
                  for pvc in pvcs}
    for namespace, claim_name in sorted(claims):
        key = f"{namespace}/{claim_name}"
        pvc = pvc_by_key.get((namespace, claim_name))
        if not pvc:
            findings.append(f"Target Pod references missing PVC {key}")
            continue
        if pvc.get("status", {}).get("phase") != "Bound":
            findings.append(f"Target PVC {key} is not Bound")
        if pvc.get("metadata", {}).get("deletionTimestamp"):
            findings.append(f"Target PVC {key} is already terminating")
        volume_name = pvc.get("spec", {}).get("volumeName")
        pv = pv_by_name.get(volume_name)
        if not volume_name or not pv:
            findings.append(f"Target PVC {key} has no matching PersistentVolume")
            continue
        pv_meta, pv_spec = pv.get("metadata", {}), pv.get("spec", {})
        claim_ref = pv_spec.get("claimRef", {})
        if (pv.get("status", {}).get("phase") != "Bound"
                or pv_meta.get("deletionTimestamp")
                or not pvc.get("metadata", {}).get("uid")
                or claim_ref.get("namespace") != namespace
                or claim_ref.get("name") != claim_name
                or claim_ref.get("uid") != pvc.get("metadata", {}).get("uid")):
            findings.append(f"Target PVC {key} does not have a matching Bound PersistentVolume claim reference")
        if pv_spec.get("persistentVolumeReclaimPolicy") != "Retain":
            findings.append(f"Target PVC {key} PersistentVolume {pv_meta.get('name')} reclaim policy is not Retain")
    return findings, claims


def claim_consumers(pods, claims):
    """Report every Pod mounting a target PVC, including off-node consumers."""
    consumers = {claim: set() for claim in claims}
    for pod in pods:
        meta = pod["metadata"]
        if pod.get("status", {}).get("phase") in {"Succeeded", "Failed"}:
            continue
        location = f"{meta['namespace']}/{meta['name']}@{pod['spec'].get('nodeName') or 'unassigned'}"
        for volume in pod.get("spec", {}).get("volumes", []):
            claim_name = volume.get("persistentVolumeClaim", {}).get("claimName")
            claim = (meta["namespace"], claim_name)
            if claim in consumers:
                consumers[claim].add(location)
    return consumers


def check_first_worker(sha, allow_downtime=False):
    # This branch only reads Kubernetes state and asks the server to dry-run drain.
    if run("git", "-C", str(ROOT), "rev-parse", "HEAD") != sha:
        raise ValueError("Local readiness requires the exact main checkout")
    check_main(sha)
    run("git", "-C", str(ROOT), "diff", "--exit-code", sha, "--", *CHECK_SOURCES)
    declared = runpy.run_path(str(ROOT / "scripts/cilium-route-preflight.py"))["reviewed_sources"](ROOT)
    require_manual_overlay(get("application", APP, "-n", "argocd"),
                           get("configmap", "cilium-config", "-n", "kube-system"), declared, sha)
    if complete("ciliumnodeconfigs", "-A"):
        raise ValueError("CiliumNodeConfig already exists; first-worker readiness stops")
    nodes, pods, daemonsets = complete("nodes"), complete("pods", "-A"), complete("daemonsets", "-A")
    require_nodes_and_daemonsets(nodes, daemonsets, pods)
    hold = runpy.run_path(str(ROOT / "scripts/cilium-cutover-check.py"))["verify_agentbox_hold"]
    hold(pods, complete("ciliumendpoints", "-A"), complete(
        "resourcequota,statefulset,deployment,validatingadmissionpolicy,validatingadmissionpolicybinding", "-A"))
    services, slices = complete("services", "-A"), complete("endpointslices", "-A")
    if allow_downtime:
        findings, claims = downtime_findings(pods, complete("persistentvolumeclaims", "-A"),
                                             complete("persistentvolumes"))
        affected_pods, affected_services = target_impact(pods, services, slices)
        consumers = claim_consumers(pods, claims)
        claim_summary = "; ".join(
            f"{namespace}/{claim}: {', '.join(sorted(consumers[(namespace, claim)])) or 'no live Pod references'}"
            for namespace, claim in sorted(claims)) or "none"
        print(f"Downtime impact on {CHECK_WORKER}: Pods={', '.join(affected_pods) or 'none'}; "
              f"Services={', '.join(affected_services) or 'none'}; PVC consumers={claim_summary}. "
              "Confirm writer scope and recovery with the operator; "
              "this inventory does not prove exclusive writers or safe detach.")
    else:
        findings = survival_findings(pods, services, slices)
        try:
            kube("drain", CHECK_WORKER, "--ignore-daemonsets", "--delete-emptydir-data", "--timeout=60s",
                 "--dry-run=server", timeout=70)
        except subprocess.SubprocessError:
            findings.append(f"Server-side drain dry-run failed for {CHECK_WORKER}; inspect private command output")
    check_main(sha)
    if findings:
        raise ValueError("\n".join(findings))
    if allow_downtime:
        print(f"Read-only downtime readiness passed for {CHECK_WORKER}; no drain or evictions requested. "
              "No changes made. Direct LAN recovery, backup, data integrity and rollback still need live acceptance.")
    else:
        print(f"Read-only snapshot readiness passed for {CHECK_WORKER}; server drain dry-run passed. "
              "No changes made. Direct LAN recovery, capacity, backups, traffic and rollback still need live acceptance.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--check", action="store_true", help="read-only local readiness for zimaboard-0; never evacuates")
    parser.add_argument("--allow-downtime", action="store_true",
                        help="allow service impact in the read-only local check; never drains or evicts")
    args = parser.parse_args()
    sha = args.expected_sha
    if not GIT_SHA_RE.fullmatch(sha):
        parser.error("--expected-sha must be a full lowercase commit SHA")
    if args.allow_downtime and not args.check:
        parser.error("--allow-downtime is valid only with --check")
    if args.check:
        try:
            if args.allow_downtime:
                check_first_worker(sha, allow_downtime=True)
            else:
                check_first_worker(sha)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            raise SystemExit(f"First-worker readiness blocked: {error}") from None
        return
    if (not GIT_SHA_RE.fullmatch(sha)
            or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_SHA") != sha
            or run("git", "rev-parse", "HEAD") != sha):
        raise SystemExit("The exact-main protected workflow is required")

    check_main(sha)
    require_overlay(
        get("application", APP, "-n", "argocd"),
        get("nodes")["items"],
        [get("daemonset", name, "-n", "kube-system")
         for name in ("cilium", "cilium-envoy", "kube-flannel", "kube-multus-ds")],
        sha,
    )
    config = get("configmap", "cilium-config", "-n", "kube-system")["data"]
    if config.get("enable-policy") != "never" or config.get("custom-cni-conf") != "true":
        raise SystemExit("Cilium must still be in coexistence mode")
    if get("ciliumnodeconfigs", "-A")["items"]:
        raise SystemExit("Review existing CiliumNodeConfig objects before first-worker evacuation")
    if not ready_elsewhere("automation", "app.kubernetes.io/name=adguard"):
        raise SystemExit("Verify AdGuard on a surviving node before evacuation")
    options = ("drain", WORKER, "--ignore-daemonsets", "--delete-emptydir-data", "--timeout=300s")
    kube(*options, "--dry-run=server", timeout=60)
    check_main(sha)
    if not ready_elsewhere("harbor", "component=core"):
        raise SystemExit("Verify Harbor core Ready on a surviving node before evacuation")
    if not ready_elsewhere("tailscale", ROUTER_SELECTOR):
        raise SystemExit("Verify the homelab-exit-node proxy Ready on a surviving node before evacuation")
    kube(*options, timeout=310)
    if not ready_elsewhere("tailscale", ROUTER_SELECTOR):
        raise SystemExit("The homelab-exit-node proxy is not Ready on a surviving node after evacuation")
    kube("-n", "harbor", "rollout", "status", "deployment/harbor-core", "--timeout=300s", timeout=310)
    if not ready_elsewhere("harbor", "component=core"):
        raise SystemExit("Harbor core is not Ready on a surviving node")
    check_main(sha)
    print("First worker remains cordoned and drained. Verify registry pulls and tailnet DNS before cutover.")


if __name__ == "__main__":
    main()
