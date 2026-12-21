#!/usr/bin/env python3
"""Verify Cilium route transitions and inspect node policy activation."""

import argparse
import ipaddress
import json
import re
import subprocess
from pathlib import Path

GIT_SHA_RE = re.compile("[0-9a-f]{40}")


def read_list(path, kind):
    data = json.loads(path.read_text())
    entries = data["items"]
    if not entries or any(entry.get("kind") != kind for entry in entries):
        raise ValueError(f"Expected a nonempty {kind} list from {path}")
    return entries


def check(pool, nodes, services, routes):
    node_names = {node["metadata"]["name"] for node in nodes}
    if node_names != set(routes):
        raise ValueError("Route snapshots must cover exactly the nodes in the Kubernetes inventory")
    prefixes = []
    for node in nodes:
        name = node["metadata"]["name"]
        pod_cidrs = node["spec"]["podCIDRs"]
        if not pod_cidrs:
            raise ValueError(f"{name} has no recorded Pod CIDRs")
        prefixes.extend((f"{name} Pod CIDR", prefix) for prefix in pod_cidrs)
        host = [ipaddress.ip_network(value, strict=False) for value in routes[name]]
        specific = [route for route in host if route.prefixlen and route.version == pool.version]
        if not specific:
            raise ValueError(f"{name} has no nondefault routes in the proposed address family")
        prefixes.extend((f"{name} host route", route) for route in specific)
    for service in services:
        prefixes.extend((f'{service["metadata"]["name"]} Service CIDR', prefix)
                        for prefix in service["spec"]["cidrs"])
    if not any(source.endswith("Service CIDR") for source, _ in prefixes):
        raise ValueError("The Service CIDR inventory is empty")
    return [(source, str(network)) for source, prefix in prefixes
            if pool.overlaps(network := ipaddress.ip_network(prefix))]


def pilot_routes(pool, nodes, cilium_nodes, snapshots):
    """Account for exactly one kernel-owned host address on the scoped pilot."""
    if len(cilium_nodes) != 1 or set(snapshots) != {"acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"}:
        raise ValueError("Expected the single acer pilot and four host inventories")
    by_name = {node["metadata"]["name"]: node["metadata"] for node in nodes}
    if len(nodes) != 4 or set(by_name) != set(snapshots):
        raise ValueError("Unexpected node inventory")
    cn = cilium_nodes[0]
    meta = cn["metadata"]
    owners = meta["ownerReferences"]
    if (cn["kind"] != "CiliumNode" or meta["name"] != "acer" or meta.get("deletionTimestamp")
            or len(owners) != 1 or owners[0]["kind"] != "Node" or owners[0]["name"] != "acer"
            or not by_name["acer"]["uid"] or owners[0]["uid"] != by_name["acer"]["uid"]):
        raise ValueError("Pilot CiliumNode must belong to the current acer Node")
    spec = cn["spec"]
    prefix, = spec["ipam"]["podCIDRs"]
    assigned = ipaddress.ip_network(prefix)
    address, = [a["ip"] for a in spec["addresses"] if a["type"] == "CiliumInternalIP"]
    host = ipaddress.ip_address(address)
    if (pool != ipaddress.ip_network("10.245.0.0/16") or assigned.prefixlen != 24
            or not assigned.subnet_of(pool) or host not in assigned
            or host in (assigned.network_address, assigned.broadcast_address)):
        raise ValueError("Unexpected acer pilot allocation")
    expected = dict(dst=f"{address}/32", src=address, family="inet4", gateway="", outLinkName="cilium_host",
                    table="local", type="local", scope="host", protocol="kernel")
    routes = {}
    matches = 0
    for name, entries in snapshots.items():
        routes[name] = []
        for entry in entries:
            meta, row = entry["metadata"], entry["spec"]
            if meta["type"] != "RouteStatuses.net.talos.dev" or meta["phase"] != "running":
                raise ValueError("Expected current Talos routes")
            if name == "acer" and expected.items() <= row.items():
                matches += 1
            elif row["dst"] == "":
                if row["type"] != "unicast" or row["table"] != "main" or not row["gateway"]:
                    raise ValueError("Unrecognized empty Talos route destination")
            else:
                routes[name].append(row["dst"])
    if matches != 1:
        raise ValueError("Expected one kernel local route for the pilot internal IP")
    return routes


def reviewed_sources(root):
    stack = root / "IaC/homelab/us-west-2/apps/platform-cilium"
    # A clean runner also needs the generated platform-dns dependency. Use the plan/apply stack root.
    subprocess.run(["terragrunt", "--log-disable", "--working-dir", str(root / "IaC"), "stack", "generate"],
                   capture_output=True, check=True, timeout=60)
    rendered = subprocess.check_output([
        "terragrunt", "--log-disable", "--working-dir", str(stack / "argocd"),
        "render", "--json", "--write=false", "--no-color",
    ], timeout=60)
    return json.loads(rendered)["inputs"]["manifest"]["spec"]["sources"]


def check_pilot_config(app, config, revision, declared, *, staged=False):
    sources = app["spec"]["sources"]
    chart, values = sources
    expected = [f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                for name in ("migration", "homelab", "agentbox")]
    status = app["status"]
    expected_sync = "Synced"
    if staged:
        # The comparison must describe the new registration. The last real
        # sync must still describe precisely the enforcing pilot it replaces.
        operation = status["operationState"]
        result = operation["syncResult"]
        policy = app["spec"]["syncPolicy"]
        compared = status["sync"]["comparedTo"]
        revision_pair = result["revisions"]
        if (compared["sources"] != sources or compared["destination"] != app["spec"]["destination"]
                or app["spec"]["destination"] != {"namespace": "kube-system", "server": "https://kubernetes.default.svc"}
                or policy["automated"]["prune"] is not False or policy["automated"]["selfHeal"] is not False
                or policy["retry"]["limit"] != 0 or status.get("conditions")
                or operation["operation"]["sync"].get("dryRun", False)
                or len(revision_pair) != 2 or revision_pair[0] != chart["targetRevision"]
                or not GIT_SHA_RE.fullmatch(revision_pair[1])
                or result["sources"] != [dict(chart, helm={"releaseName": "cilium", "valueFiles": expected}), values]):
            raise ValueError("Expected a manual registration over the last successful pilot sync")
        expected = [*expected[:2], "$values/clusters/homelab/platform/cilium/values-coexistence.yaml"]
        expected_sync = "OutOfSync"
    if (sources != declared or app.get("operation") or app["spec"]["syncPolicy"]["automated"]["enabled"] is not False
            or status["health"]["status"] != "Healthy" or status["sync"]["status"] != expected_sync
            or status["operationState"]["phase"] != "Succeeded"
            or chart["repoURL"] != "https://helm.cilium.io" or chart["chart"] != "cilium"
            or chart["helm"] != {"releaseName": "cilium", "valueFiles": expected}
            or values["repoURL"] != "https://github.com/Stuhlmuller/homelab.git"
            or values["ref"] != "values" or values["targetRevision"] != "main"
            or status["sync"]["revisions"] != [chart["targetRevision"], revision]):
        raise ValueError("Expected the reviewed manual pilot Application on current main")
    required = {"routing-mode": "native", "cni-chaining-mode": "generic-veth",
                "custom-cni-conf": "true", "enable-policy": "always",
                "cluster-pool-ipv4-cidr": "10.245.0.0/16", "cluster-pool-ipv4-mask-size": "24",
                "tunnel-port": "8473"}
    if not required.items() <= config["data"].items():
        raise ValueError("Unexpected live Cilium pilot configuration")



def check_steady_transition(app, config, revision, declared, *, stage="steady"):
    """Require exactly one reviewed overlay transition over the last successful sync."""
    sources = app["spec"]["sources"]
    chart, values = sources
    version = declared[0]["targetRevision"]
    def paths(last):
        return [f"$values/clusters/homelab/platform/cilium/values-{name}.yaml"
                for name in ("migration", "homelab", last)]
    steady = paths("steady")
    replacement = [*steady, "$values/clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml"]
    audit = [*replacement, "$values/clusters/homelab/platform/cilium/values-policy-audit.yaml"]
    previous, expected = {
        "steady": (paths("coexistence"), steady),
        "replacement": (steady, replacement),
        "audit": (replacement, audit),
        "nodes": (audit, audit),
    }[stage]
    status = app["status"]
    operation = status["operationState"]
    result = operation["syncResult"]
    policy = app["spec"]["syncPolicy"]
    destination = {"namespace": "kube-system", "server": "https://kubernetes.default.svc"}
    compared = status["sync"]["comparedTo"]
    if (app["metadata"]["name"] != "platform-cilium" or app["metadata"]["namespace"] != "argocd"
            or app["metadata"].get("deletionTimestamp")
            or app["metadata"].get("labels", {}) != {
                "app.kubernetes.io/managed-by": "terragrunt", "app.kubernetes.io/part-of": "homelab"}
            or app["metadata"].get("annotations", {}) or sources != declared
            or chart["repoURL"] != "https://helm.cilium.io"
            or chart["chart"] != "cilium" or chart["targetRevision"] != version
            or chart["helm"] != {"releaseName": "cilium", "valueFiles": expected}
            or values != {"repoURL": "https://github.com/Stuhlmuller/homelab.git",
                          "ref": "values", "targetRevision": "main"}
            or app["spec"]["destination"] != destination
            or policy != {"automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": False},
                          "retry": {"backoff": {"duration": "30s", "factor": 2, "maxDuration": "2m"}, "limit": 0},
                          "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"]}
            or app.get("operation")
            or status.get("conditions") or status["health"]["status"] != "Healthy"
            or status["sync"]["status"] != "OutOfSync"
            or status["sync"]["revisions"] != [version, revision]
            or compared["sources"] != sources or compared["destination"] != destination
            or operation["phase"] != "Succeeded"
            or operation["operation"]["sync"].get("dryRun", False)
            or len(result["revisions"]) != 2 or result["revisions"][0] != version
            or not GIT_SHA_RE.fullmatch(operation["syncResult"]["revisions"][1])
            or result["sources"] != [dict(chart, helm={"releaseName": "cilium", "valueFiles": previous}), values]):
        raise ValueError(f"Expected the reviewed manual transition to {stage}")
    metadata = config["metadata"]
    if (metadata["name"] != "cilium-config" or metadata["namespace"] != "kube-system"
            or metadata.get("labels", {}) or metadata.get("annotations", {}) != {
                "argocd.argoproj.io/tracking-id": "platform-cilium:/ConfigMap:kube-system/cilium-config"}):
        raise ValueError("Unexpected live Cilium ConfigMap metadata")
    if stage in {"replacement", "audit", "nodes"}:
        expected_config = {
            "routing-mode": "tunnel", "tunnel-protocol": "vxlan", "tunnel-port": "8473",
            "kube-proxy-replacement": "false", "custom-cni-conf": "false", "enable-policy": "never",
            "mtu": "1500", "bpf-lb-sock": "false", "cni-exclusive": "false",
            "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
        }
        if stage in {"audit", "nodes"}:
            # Require the prior service replacement. The nodes stage also
            # requires active audit and no earlier label filter.
            expected_config.update({
                "kube-proxy-replacement": "true", "bpf-lb-sock": "true",
                "bpf-lb-sock-hostns-only": "true", "devices": "enp2s0+",
                "enable-k8s-networkpolicy": "true", "bpf-events-policy-verdict-enabled": "true",
            })
        if stage == "nodes":
            # The same five files now declare node identity. The running
            # agents must still use the original audit configuration.
            expected_config.update({"enable-policy": "default", "policy-audit-mode": "true",
                                    "enable-node-selector-labels": "false"})
            if "node-labels" in config["data"]:
                raise ValueError("Unexpected node label filter before node identity")
        config_keys = set(expected_config) | {"cni-chaining-mode", "bpf-lb-sock-hostns-only", "policy-audit-mode"}
        actual_config = {key: value for key, value in config["data"].items() if key in config_keys}
        if actual_config != expected_config:
            raise ValueError(f"Unexpected Cilium configuration before {stage}")
        return
    prior = {"routing-mode": "tunnel", "tunnel-protocol": "vxlan",
             "kube-proxy-replacement": "false", "custom-cni-conf": "true",
             "enable-policy": "never"}
    if (not prior.items() <= config["data"].items()
            or {key for key in config["data"] if key in {
                "routing-mode", "tunnel-protocol", "kube-proxy-replacement", "custom-cni-conf", "enable-policy",
                "mtu", "cni-exclusive", "write-cni-conf-when-ready"}} != set(prior)):
        raise ValueError("Unexpected live Cilium ConfigMap metadata or coexistence baseline")


def steady_routes(pool, nodes, cilium_nodes, snapshots):
    """Validate each CiliumNode's local route and return non-Cilium route prefixes."""
    expected_names = {"acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"}
    by_name = {node["metadata"]["name"]: node for node in nodes}
    if (pool != ipaddress.ip_network("10.245.0.0/16") or set(by_name) != expected_names
            or len(nodes) != 4 or len(cilium_nodes) != 4 or set(snapshots) != expected_names):
        raise ValueError("Expected four-node Cilium route inventory")
    allocations = {}
    expected_hosts = {}
    for cilium_node in cilium_nodes:
        meta = cilium_node["metadata"]
        name = meta["name"]
        if name not in expected_names or name in allocations:
            raise ValueError("Unexpected or duplicate CiliumNode")
        owners = meta["ownerReferences"]
        if (meta.get("deletionTimestamp") or len(owners) != 1 or owners[0]["kind"] != "Node"
                or owners[0]["name"] != name or owners[0]["uid"] != by_name[name]["metadata"]["uid"]):
            raise ValueError("CiliumNode must belong to the current Kubernetes Node")
        pod_cidrs = cilium_node["spec"]["ipam"]["podCIDRs"]
        if len(pod_cidrs) != 1:
            raise ValueError("Expected one Cilium Pod CIDR per node")
        network = ipaddress.ip_network(pod_cidrs[0], strict=True)
        address, = [a["ip"] for a in cilium_node["spec"]["addresses"]
                    if a["type"] == "CiliumInternalIP"]
        host = ipaddress.ip_address(address)
        if (network.prefixlen != 24 or not network.subnet_of(pool) or host not in network
                or host in (network.network_address, network.broadcast_address)):
            raise ValueError("Unexpected Cilium node allocation")
        allocations[name] = network
        expected_hosts[name] = address
    if set(allocations) != expected_names or len(set(allocations.values())) != 4:
        raise ValueError("Cilium Pod CIDRs must be unique and cover all nodes")

    routes = {}
    for name, entries in snapshots.items():
        routes[name] = []
        host = expected_hosts[name]
        # Accept only the kernel routes actually owned by this node's Cilium
        # interface. An overlapping route through another link must still fail.
        expected = {
            (f"{host}/32", "local", "local", "host", host, ""),
            (f"{host}/32", "main", "unicast", "link", "", ""),
            *((str(cidr), "main", "unicast", "global", host, host) for cidr in allocations.values()),
        }
        loopback = dict(dst="", family="inet4", flags="", gateway="", outLinkIndex=1,
                        outLinkName="lo", priority=0, protocol="kernel", scope="host",
                        src="", table="RoutingTable(252)", type="local")
        seen_loopback = False
        for entry in entries:
            meta, row = entry["metadata"], entry["spec"]
            if meta["type"] != "RouteStatuses.net.talos.dev" or meta["phase"] != "running":
                raise ValueError("Expected current Talos routes")
            dst = row["dst"]
            if dst:
                network = ipaddress.ip_network(dst, strict=False)
                if network.version == pool.version and network.overlaps(pool):
                    signature = tuple(row.get(k) for k in ("dst", "table", "type", "scope", "src", "gateway"))
                    if (signature not in expected or row.get("family") != "inet4"
                            or row.get("outLinkName") != "cilium_host" or row.get("protocol") != "kernel"):
                        raise ValueError("Unexpected host route inside the Cilium pool")
                    expected.remove(signature)
                    continue
            elif row == loopback and not seen_loopback:
                seen_loopback = True
                continue
            elif row["type"] != "unicast" or row["table"] != "main" or not row["gateway"]:
                raise ValueError("Unrecognized empty Talos route destination")
            if dst:
                routes[name].append(dst)
        if expected or not seen_loopback:
            raise ValueError("Missing Cilium host or allocation routes or local loopback route")
    return routes


def check_steady_node_state(nodes, node_configs, daemonsets, operators, *, stage="steady"):
    """Verify network ownership and readiness before changing the registered stage."""
    replacement = stage in {"replacement", "audit", "nodes"}
    expected = {"acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"}
    if len(nodes) != 4 or {n["metadata"]["name"] for n in nodes} != expected:
        raise ValueError("Expected all four reviewed nodes")
    if stage == "nodes":
        role = "node-role.kubernetes.io/control-plane"
        roles = {n["metadata"]["name"]: n["metadata"]["labels"][role] for n in nodes
                 if role in n["metadata"].get("labels", {})}
        if roles != {"acer": ""}:
            raise ValueError("Expected only acer to have the control-plane label")
    for node in nodes:
        labels = node["metadata"].get("labels", {})
        conditions = {condition["type"]: condition["status"] for condition in node["status"]["conditions"]}
        if (node["spec"].get("unschedulable", False)
                or conditions.get("Ready") != "True"
                or any(conditions.get(condition) != "False" for condition in (
                    "MemoryPressure", "DiskPressure", "PIDPressure"))
                or (replacement and any(key in labels for key in (
                    "io.cilium.migration/cilium-default", "homelab.stuhlmuller.dev/cilium-coexistence")))
                or (not replacement and (
                    labels.get("io.cilium.migration/cilium-default") != "true"
                    or labels.get("homelab.stuhlmuller.dev/cilium-coexistence") != "enabled"))):
            state = "replacement-ready" if replacement else "admitted to primary Cilium coexistence"
            raise ValueError(f"Expected all nodes {state}")
    if replacement:
        if node_configs:
            raise ValueError("Expected no CiliumNodeConfigs after primary CNI steady state")
    else:
        if len(node_configs) != 1:
            raise ValueError("Expected the retained primary-CNI CiliumNodeConfig")
        node_config = node_configs[0]
        expected_defaults = {"mtu": "1500", "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
                             "custom-cni-conf": "false", "cni-chaining-mode": "none", "cni-exclusive": "false"}
        if (node_config["metadata"]["name"] != "homelab-primary-cni-cutover"
                or node_config["metadata"]["namespace"] != "kube-system"
                or node_config["metadata"].get("deletionTimestamp")
                or node_config["spec"]["nodeSelector"].get("matchLabels") != {"io.cilium.migration/cilium-default": "true"}
                or node_config["spec"]["defaults"] != expected_defaults):
            raise ValueError("Unexpected primary CNI NodeConfig or MTU")
    expected_ds = {
        ("kube-system", "cilium"): (
            {"k8s-app": "cilium"},
            {"kubernetes.io/os": "linux"} if replacement else
            {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled", "kubernetes.io/os": "linux"}, 2),
        ("kube-system", "cilium-envoy"): (
            {"k8s-app": "cilium-envoy"},
            {"kubernetes.io/os": "linux"} if replacement else
            {"homelab.stuhlmuller.dev/cilium-coexistence": "enabled", "kubernetes.io/os": "linux"}, 2),
        ("kube-system", "kube-proxy"): ({"k8s-app": "kube-proxy", "tier": "node"}, {}, 1),
        ("kube-system", "kube-multus-ds"): ({"name": "multus"}, {}, 1),
        ("istio-system", "istio-cni-node"): ({"k8s-app": "istio-cni-node"}, {"kubernetes.io/os": "linux"}, 1),
        ("istio-system", "ztunnel"): ({"app": "ztunnel"}, {"kubernetes.io/os": "linux"}, 1),
    }
    by_name = {(ds["metadata"]["namespace"], ds["metadata"]["name"]): ds for ds in daemonsets}
    if replacement:
        if ("kube-system", "kube-flannel") in by_name:
            raise ValueError("Flannel must be retired before kube-proxy replacement")
    else:
        expected_ds[("kube-system", "kube-flannel")] = ({"k8s-app": "flannel", "tier": "node"}, {}, 1)
    if stage in {"audit", "nodes"}:
        if ("kube-system", "kube-proxy") in by_name:
            raise ValueError("kube-proxy must remain retired during policy audit")
        del expected_ds[("kube-system", "kube-proxy")]
    for key, (selector, node_selector, max_unavailable) in expected_ds.items():
        ds = by_name.get(key)
        if not ds:
            raise ValueError(f"Missing network DaemonSet {key[0]}/{key[1]}")
        spec, status = ds["spec"], ds["status"]
        update = {"type": "RollingUpdate", "rollingUpdate": {"maxSurge": 0, "maxUnavailable": max_unavailable}}
        expected_update = {"type": "OnDelete"} if replacement and key in {
            ("kube-system", "cilium"), ("kube-system", "cilium-envoy")} else update
        if (spec.get("selector", {}).get("matchLabels") != selector
                or (spec["template"]["spec"].get("nodeSelector") or {}) != node_selector
                or spec.get("updateStrategy") != expected_update
                or status.get("observedGeneration") != ds["metadata"].get("generation")
                or any(status.get(field) != 4 for field in (
                    "desiredNumberScheduled", "currentNumberScheduled", "numberReady",
                    "updatedNumberScheduled", "numberAvailable"))
                or status.get("numberMisscheduled", 0)):
            raise ValueError(f"Network DaemonSet {key[0]}/{key[1]} differs from the ready live baseline")
    if len(operators) != 1:
        raise ValueError("Expected one Cilium operator Deployment")
    operator = operators[0]
    if (operator["metadata"]["name"] != "cilium-operator"
            or operator["metadata"]["namespace"] != "kube-system"
            or operator["spec"]["replicas"] != 2
            or operator["spec"]["selector"]["matchLabels"] != {"io.cilium/app": "operator", "name": "cilium-operator"}
            or operator["spec"]["template"]["spec"]["affinity"]["nodeAffinity"][
                "requiredDuringSchedulingIgnoredDuringExecution"]["nodeSelectorTerms"] != [{
                    "matchExpressions": [{"key": "kubernetes.io/hostname", "operator": "NotIn",
                                          "values": ["zimaboard-2"]}]}]
            or operator["metadata"]["generation"] != operator["status"]["observedGeneration"]
            or any(operator["status"].get(field) != 2 for field in (
                "replicas", "readyReplicas", "updatedReplicas", "availableReplicas"))):
        raise ValueError("Cilium operator Deployment differs from the ready live baseline")


def inspect_pilot(pool, protected_reader=None, *, staged=False):
    """Read-only diagnostic with an optional protected runner transport."""
    def get(*args):
        return json.loads(subprocess.check_output(
            ["kubectl", "--request-timeout=15s", "get", *args, "-o", "json"], timeout=20))

    root = Path(__file__).resolve().parents[1]
    hosts = json.loads((root / "scripts/config/platform-maintenance.json").read_text())["expectedStart"]["nodes"]
    transport = []
    if staged and not protected_reader:
        raise ValueError("Staged preflight requires the protected transport")
    if protected_reader:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, timeout=10).strip()
        check_pilot_config(get("application.argoproj.io", "platform-cilium", "-n", "argocd"),
                           get("configmap", "cilium-config", "-n", "kube-system"), revision, reviewed_sources(root),
                           staged=staged)
        if staged:
            endpoints = get("ciliumendpoints", "-A")
            if endpoints["items"] != [] or endpoints["metadata"].get("continue"):
                raise ValueError("Coexistence requires zero CiliumEndpoints")
            if get("daemonsets", "-n", "kube-system", "--field-selector", "metadata.name=cilium-envoy")["items"]:
                raise ValueError("Coexistence rollout has already started")
            operator = get("deployment", "cilium-operator", "-n", "kube-system")
            if (operator["spec"]["replicas"] != 1
                    or operator["metadata"]["generation"] != operator["status"]["observedGeneration"]
                    or any(operator["status"][key] != 1 for key in (
                        "replicas", "readyReplicas", "updatedReplicas", "availableReplicas"))):
                raise ValueError("Expected one available pilot operator")
        transport = ["--talosconfig", str(protected_reader), "--endpoints", hosts["acer"]["address"]]
    nodes = get("nodes")["items"]
    if (len(nodes) != len(hosts) or {n["metadata"]["name"] for n in nodes} != set(hosts)
            or any("io.cilium.migration/cilium-default" in n["metadata"]["labels"] for n in nodes)
            or any("homelab.stuhlmuller.dev/cilium-coexistence" in n["metadata"]["labels"] for n in nodes)
            or get("ciliumnodeconfigs", "-A")["items"]):
        raise ValueError("Unexpected inventory or migration already in progress")
    agent = get("daemonset", "cilium", "-n", "kube-system")
    status = agent["status"]
    if (agent["spec"]["template"]["spec"]["nodeSelector"] != {
            "kubernetes.io/hostname": "acer", "kubernetes.io/os": "linux"}
            or status["observedGeneration"] != agent["metadata"]["generation"]
            or status["numberMisscheduled"] or any(status[k] != 1 for k in (
                "desiredNumberScheduled", "currentNumberScheduled", "updatedNumberScheduled",
                "numberReady", "numberAvailable"))):
        raise ValueError("Expected the ready acer-only agent")
    snapshots = {}
    for node in nodes:
        name = node["metadata"]["name"]
        address = hosts[name]["address"]
        if [a["address"] for a in node["status"]["addresses"] if a["type"] == "InternalIP"] != [address]:
            raise ValueError("Node address differs from the reviewed inventory")
        stream = subprocess.check_output(["talosctl", *transport, "--nodes", address, "get", "routes", "-o", "json"],
                                         timeout=20)
        snapshots[name] = json.loads(subprocess.check_output(["jq", "-s", "."], input=stream, timeout=10))
    routes = pilot_routes(pool, nodes, get("ciliumnodes")["items"], snapshots)
    conflicts = check(pool, nodes, get("servicecidrs")["items"], routes)
    if conflicts:
        raise ValueError(f"Found {len(conflicts)} additional overlapping prefixes")
    print("Four route inventories checked. Only the scoped acer pilot address overlaps. No cutover authorization.")



def inspect_staged_steady(pool, protected_reader, *, stage="steady"):
    """Read-only preflight through the approved acer endpoint and all-node route checks."""
    root = Path(__file__).resolve().parents[1]
    hosts = json.loads((root / "scripts/config/platform-maintenance.json").read_text())["expectedStart"]["nodes"]
    def get(*args):
        return json.loads(subprocess.check_output(
            ["kubectl", "--request-timeout=15s", "get", *args, "-o", "json"], timeout=20))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, timeout=10).strip()
    check_steady_transition(get("application.argoproj.io", "platform-cilium", "-n", "argocd"),
                            get("configmap", "cilium-config", "-n", "kube-system"), revision,
                            reviewed_sources(root), stage=stage)
    nodes = get("nodes")["items"]
    node_configs = get("ciliumnodeconfigs", "-A")["items"]
    daemonsets = get("daemonsets", "-A")["items"]
    operators = [get("deployment", "cilium-operator", "-n", "kube-system")]
    check_steady_node_state(nodes, node_configs, daemonsets, operators, stage=stage)
    cilium_nodes = get("ciliumnodes")["items"]
    services = get("servicecidrs")["items"]
    transport = ["--talosconfig", str(protected_reader), "--endpoints", hosts["acer"]["address"]]
    snapshots = {}
    for node in nodes:
        name = node["metadata"]["name"]
        address = hosts[name]["address"]
        if [a["address"] for a in node["status"]["addresses"] if a["type"] == "InternalIP"] != [address]:
            raise ValueError("Node address differs from the reviewed inventory")
        # Preserve the original read-only route path: acer is the only approved
        # Talos endpoint; --nodes selects the target host for each inventory.
        stream = subprocess.check_output(["talosctl", *transport, "--nodes", address,
                                          "get", "routes", "-o", "json"], timeout=20)
        snapshots[name] = json.loads(subprocess.check_output(["jq", "-s", "."], input=stream, timeout=10))
    routes = steady_routes(pool, nodes, cilium_nodes, snapshots)
    conflicts = check(pool, nodes, services, routes)
    if conflicts:
        raise ValueError(f"Found {len(conflicts)} additional prefixes overlapping the Cilium pool")
    print(f"Four Kubernetes and Talos inventories checked for the {stage} Cilium stage and Service CIDR.")


def check_policy_rollout_baseline(app, config, revision, declared, *, phase="audit"):
    """Validate the exact Harbor source and shared setting for the local rollout phase."""
    version = declared[0]["targetRevision"]
    if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", version):
        raise ValueError("Expected a stable Cilium chart version")
    audit_sources = [{
        "repoURL": "harbor.stinkyboi.com/mirror/helm", "chart": "cilium",
        "targetRevision": version, "helm": {
            "releaseName": "cilium",
            "valueFiles": [f"$values/clusters/homelab/platform/cilium/values-{overlay}.yaml"
                           for overlay in ("migration", "homelab", "steady",
                                           "kube-proxy-replacement", "policy-audit")],
        },
    }, {"repoURL": "https://github.com/Stuhlmuller/homelab.git", "ref": "values", "targetRevision": "main"}]
    chart, values = audit_sources
    helm = chart["helm"]
    permanent_sources = [dict(chart, helm=dict(helm, valueFiles=[
        *helm["valueFiles"], "$values/clusters/homelab/platform/cilium/values-policy-enforcement.yaml",
    ])), values]
    sources, prior, sync_status, audit = {
        "audit": (audit_sources, audit_sources, "Synced", "true"),
        "staged": (permanent_sources, audit_sources, "OutOfSync", "true"),
        "active": (permanent_sources, permanent_sources, "Synced", "false"),
    }[phase]
    destination = {"namespace": "kube-system", "server": "https://kubernetes.default.svc"}
    metadata, spec, status = app["metadata"], app["spec"], app["status"]
    sync, operation = status["sync"], status["operationState"]
    result = operation["syncResult"]
    if (metadata["name"] != "platform-cilium" or metadata["namespace"] != "argocd"
            or metadata.get("deletionTimestamp") or app.get("operation")
            or spec["project"] != "homelab" or spec["destination"] != destination
            or declared != permanent_sources or spec["sources"] != sources
            or spec["syncPolicy"] != {
                "automated": {"allowEmpty": False, "enabled": False, "prune": False, "selfHeal": False},
                "retry": {"backoff": {"duration": "30s", "factor": 2, "maxDuration": "2m"}, "limit": 0},
                "syncOptions": ["CreateNamespace=false", "ServerSideApply=true"]}
            or status.get("conditions") or status["health"]["status"] != "Healthy"
            or sync["status"] != sync_status or sync["revisions"] != [version, revision]
            or sync["comparedTo"]["sources"] != sources or sync["comparedTo"]["destination"] != destination
            or operation["phase"] != "Succeeded" or operation["operation"]["sync"].get("dryRun", False)
            or result["sources"] != prior or len(result["revisions"]) != 2
            or result["revisions"][0] != version or not GIT_SHA_RE.fullmatch(result["revisions"][1])):
        raise ValueError(f"Expected the healthy manual platform-cilium Application at the requested {phase} comparison")

    data = config["data"]
    if not {
        "enable-policy": "default", "policy-audit-mode": audit,
        "enable-node-selector-labels": "true", "node-labels": "node:^node-role[.]kubernetes[.]io/control-plane$",
        "enable-k8s-networkpolicy": "true", "bpf-events-policy-verdict-enabled": "true",
        "routing-mode": "tunnel", "tunnel-protocol": "vxlan", "tunnel-port": "8473",
        "kube-proxy-replacement": "true", "bpf-lb-sock": "true", "bpf-lb-sock-hostns-only": "true",
        "mtu": "1500", "custom-cni-conf": "false", "cni-exclusive": "false",
        "write-cni-conf-when-ready": "/host/etc/cni/net.d/05-cilium.conflist",
    }.items() <= data.items() or data.get("keep-config", "false") != "false":
        raise ValueError("Unexpected shared Cilium policy configuration")


def check_policy_rollout_overrides(nodes, configs, hosts, override_nodes):
    names = [node["metadata"]["name"] for node in nodes]
    if len(names) != len(hosts) or set(names) != set(hosts) or not override_nodes <= hosts.keys():
        raise ValueError("Expected the reviewed node inventory and explicit override nodes")
    for node in nodes:
        name = node["metadata"]["name"]
        if (node["metadata"]["labels"].get("kubernetes.io/hostname") != name
                or [address["address"] for address in node["status"]["addresses"]
                    if address["type"] == "InternalIP"] != [hosts[name]["address"]]
                or not any(c["type"] == "Ready" and c["status"] == "True" for c in node["status"]["conditions"])):
            raise ValueError(f"Unexpected identity or readiness for {name}")

    expected = {f"homelab-policy-enforcement-{name}": name for name in override_nodes}
    observed = [entry["metadata"]["name"] for entry in configs]
    if len(observed) != len(expected) or set(observed) != expected.keys():
        raise ValueError("Unexpected live CiliumNodeConfig inventory")
    for entry in configs:
        metadata = entry["metadata"]
        node = expected[metadata["name"]]
        if (entry["apiVersion"] != "cilium.io/v2" or entry["kind"] != "CiliumNodeConfig"
                or metadata["namespace"] != "kube-system" or metadata.get("deletionTimestamp")
                or metadata.get("ownerReferences") or metadata.get("annotations", {}).get(
                    "argocd.argoproj.io/tracking-id")
                or entry["spec"] != {
                    "nodeSelector": {"matchLabels": {"kubernetes.io/hostname": node}},
                    "defaults": {"policy-audit-mode": "false"}}):
            raise ValueError(f"Unexpected CiliumNodeConfig scope or keys for {node}")


def check_policy_rollout_agent(config, endpoints, pod_ips, *, node, audit):
    mode = "Enabled" if audit else "Disabled"
    read_only = str(audit).lower()
    def values(key):
        return re.findall(rf"^{key}[ \t]*:[ \t]*(\S+)[ \t]*$", config, re.MULTILINE)

    if (values("EnablePolicy") != ["default"] or values("PolicyEnforcement") != ["default"]
            or sorted(values("PolicyAuditMode")) != sorted((read_only, mode))
            or values("KeepConfig") != ["false"]):
        raise ValueError(f"Unexpected effective policy, audit or restore settings on {node}")

    observed_ips = []
    for endpoint in endpoints:
        status = endpoint["status"]
        if not (status.get("external-identifiers") or {}).get("cni-attachment-id"):
            continue
        if (status["state"] != "ready"
                or status["realized"]["options"].get("PolicyAuditMode") != mode):
            raise ValueError(f"Endpoint {endpoint['id']} on {node} has stale audit mode or is not ready")
        realized = status["policy"]["realized"]
        if realized.get("policy-enabled") != ("audit-both" if audit else "both"):
            raise ValueError(f"Endpoint {endpoint['id']} on {node} needs both ingress and egress policy")
        observed_ips.extend(address["ipv4"] for address in status["networking"]["addressing"]
                            if address.get("ipv4"))
    if not pod_ips or sorted(observed_ips) != sorted(pod_ips):
        raise ValueError(f"Agent endpoint coverage differs from primary Pod IPs on {node}")


def policy_rollout_pods(items, hosts, daemonsets):
    by_node = {}
    for pod in items:
        metadata, status = pod["metadata"], pod["status"]
        node = pod["spec"]["nodeName"]
        daemon = metadata["labels"]["k8s-app"]
        if (node not in hosts or daemon not in daemonsets or (node, daemon) in by_node
                or metadata.get("deletionTimestamp") or not metadata.get("uid")
                or not any(ref["kind"] == "DaemonSet" and ref["name"] == daemon
                           and ref["uid"] == daemonsets[daemon]["metadata"]["uid"]
                           and ref.get("controller") is True for ref in metadata.get("ownerReferences", ()))
                or not any(c["type"] == "Ready" and c["status"] == "True" for c in status["conditions"])):
            raise ValueError("Expected one current Ready agent and Envoy Pod per reviewed node")
        by_node[node, daemon] = (metadata["name"], metadata["uid"])
    if len(by_node) != 2 * len(hosts):
        raise ValueError("Missing Cilium or Envoy Pod on a reviewed node")
    return by_node


def valid_policy_inventory(policies):
    """Bind operator validation to a stable set of live policy objects."""
    inventory = {}
    for policy in policies:
        meta = policy["metadata"]
        valid = [c.get("status") for c in policy.get("status", {}).get("conditions", [])
                 if c.get("type") == "Valid"]
        if valid != ["True"] or meta.get("deletionTimestamp"):
            raise ValueError(f"Expected Valid=True on {meta.get('namespace', 'cluster')}/{meta['name']}")
        if meta["uid"] in inventory:
            raise ValueError("Duplicate Cilium policy identity")
        inventory[meta["uid"]] = meta["generation"]
    if not inventory:
        raise ValueError("Empty Cilium policy inventory")
    return inventory


def inspect_policy_rollout(context, revision, enforcing, *, phase, override_nodes):
    root = Path(__file__).resolve().parents[1]
    hosts = json.loads((root / "scripts/config/platform-maintenance.json").read_text())["expectedStart"]["nodes"]
    if phase != "audit":
        enforcing = set(hosts)
        if phase == "staged":
            override_nodes = enforcing
    cluster = ["kubectl", "--context", context, "--request-timeout=15s"]

    def run(*args):
        return subprocess.check_output([*cluster, *args], text=True, timeout=20)

    def get(*args):
        return json.loads(run("get", *args, "-o", "json"))

    transport = run("config", "view", "--minify", "-o",
                    "jsonpath={.clusters[0].cluster.server}|{.clusters[0].cluster.proxy-url}|"
                    "{.clusters[0].cluster.insecure-skip-tls-verify}").split("|")
    if (transport[:2] != [f"https://{hosts['acer']['address']}:6443", ""]
            or transport[2:] not in ([""], ["false"])):
        raise ValueError("Expected the direct LAN Kubernetes API context")

    def state():
        return (get("application.argoproj.io", "platform-cilium", "-n", "argocd"),
                get("configmap", "cilium-config", "-n", "kube-system"),
                get("ciliumnodeconfigs", "-A")["items"])

    app, config, overrides = state()
    declared = reviewed_sources(root)
    check_policy_rollout_baseline(app, config, revision, declared, phase=phase)
    check_policy_rollout_overrides(get("nodes")["items"], overrides, hosts, override_nodes)

    def network_daemonsets():
        return {ds["metadata"]["name"]: ds for ds in
                get("daemonsets", "cilium", "cilium-envoy", "-n", "kube-system")["items"]}

    daemonsets = network_daemonsets()
    if (set(daemonsets) != {"cilium", "cilium-envoy"}
            or any(ds["spec"]["updateStrategy"] != {"type": "OnDelete"} for ds in daemonsets.values())):
        raise ValueError("Expected both reviewed Cilium DaemonSets to use OnDelete")
    spec = daemonsets["cilium"]["spec"]["template"]["spec"]
    init = [c["command"] for c in spec["initContainers"] if c["name"] == "config"]
    if (len(init) != 1 or init[0][:2] != ["cilium-dbg", "build-config"]
            or any(arg.startswith(("--source", "--allow-config-keys", "--deny-config-keys")) for arg in init[0][2:])):
        raise ValueError("Cilium agent does not build config from the reviewed default sources")

    def network_pods():
        return policy_rollout_pods(
            get("pods", "-n", "kube-system", "-l", "k8s-app in (cilium,cilium-envoy)")["items"], hosts, daemonsets)

    def workload_ips(node):
        pods = get("pods", "-A", "--field-selector", f"spec.nodeName={node}")["items"]
        return sorted({pod["metadata"]["uid"]: pod["status"]["podIP"] for pod in pods
                       if not pod["spec"].get("hostNetwork") and not pod["metadata"].get("deletionTimestamp")
                       and pod["status"].get("phase") not in {"Succeeded", "Failed"}
                       and pod["status"].get("podIP")}.items())

    def operator_validation():
        if phase == "active" and not override_nodes:
            return valid_policy_inventory(get("ciliumnetworkpolicies,ciliumclusterwidenetworkpolicies",
                                              "-A")["items"])
        return None

    policies = operator_validation()
    before = network_pods()
    for node in hosts:
        agent, _ = before[node, "cilium"]
        command = ("-n", "kube-system", "exec", agent, "-c", "cilium-agent", "--", "cilium-dbg")
        pods = workload_ips(node)
        check_policy_rollout_agent(run(*command, "config", "--all"),
                                   json.loads(run(*command, "endpoint", "list", "-o", "json")),
                                   [ip for _, ip in pods], node=node, audit=node not in enforcing)
        if workload_ips(node) != pods:
            raise ValueError(f"Workload Pod identities changed during {node} inspection")

    final_app, final_config, final_overrides = state()
    check_policy_rollout_baseline(final_app, final_config, revision, declared, phase=phase)
    check_policy_rollout_overrides(get("nodes")["items"], final_overrides, hosts, override_nodes)
    if (before != network_pods() or final_overrides != overrides or daemonsets != network_daemonsets()
            or final_app["metadata"]["uid"] != app["metadata"]["uid"]
            or final_config["metadata"]["resourceVersion"] != config["metadata"]["resourceVersion"]):
        raise ValueError("Cilium Pod identities, ConfigMap or node overrides changed during inspection")
    if policies != operator_validation():
        raise ValueError("Cilium policy identities or generations changed during inspection")
    print(f"Verified Cilium policy phase {phase} and realized agent and workload endpoint modes on four nodes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=ipaddress.ip_network)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect-acer-pilot", action="store_true")
    mode.add_argument("--inspect-policy-rollout", action="store_true")
    mode.add_argument("--inspect-staged-coexistence", action="store_true")
    for stage in ("steady", "replacement", "audit", "nodes"):
        mode.add_argument(f"--inspect-staged-{stage}", dest="stage", action="store_const", const=stage)
    parser.add_argument("--protected-reader", type=Path, help="verified temporary Talos reader for the pilot job")
    parser.add_argument("--context", help="explicit direct LAN context for policy rollout inspection")
    parser.add_argument("--expected-sha", help="reviewed main comparison revision for policy rollout inspection")
    parser.add_argument("--enforcing-node", action="append", default=[],
                        help="node expected to enforce; repeat after each qualified node")
    parser.add_argument("--permanent-phase", choices=("staged", "active"),
                        help="verify shared enforcement before or after manual sync")
    parser.add_argument("--override-node", action="append", default=[],
                        help="temporary override still present in the active phase; repeat for each")
    parser.add_argument("--nodes", type=Path)
    parser.add_argument("--service-cidrs", type=Path)
    parser.add_argument("--node-routes", action="append", metavar="NODE=FILE",
                        help="one file per node containing one Talos route prefix per line")
    args = parser.parse_args()
    if args.inspect_policy_rollout:
        if args.pool or args.protected_reader or args.nodes or args.service_cidrs or args.node_routes:
            parser.error("Policy rollout inspection is local and cannot use protected or route snapshot inputs")
        if not args.context or not GIT_SHA_RE.fullmatch(args.expected_sha or ""):
            parser.error("Policy rollout inspection requires a direct LAN context and full expected SHA")
        enforcing = set(args.enforcing_node)
        if len(enforcing) != len(args.enforcing_node):
            parser.error("Duplicate enforcing node")
        if args.permanent_phase and enforcing:
            parser.error("Permanent activation requires every node to enforce without --enforcing-node")
        if args.override_node and args.permanent_phase != "active":
            parser.error("--override-node requires --permanent-phase active")
        overrides = set(args.override_node)
        if len(overrides) != len(args.override_node):
            parser.error("Duplicate override node")
        try:
            inspect_policy_rollout(args.context, args.expected_sha, enforcing,
                                   phase=args.permanent_phase or "audit",
                                   override_nodes=overrides if args.permanent_phase else enforcing)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            raise SystemExit(f"Policy rollout inspection failed: {error}") from None
        return
    if (args.context or args.expected_sha or args.enforcing_node
            or args.permanent_phase or args.override_node):
        parser.error("Policy rollout inputs require --inspect-policy-rollout")
    if not args.pool:
        parser.error("Route preflight requires --pool")
    if args.stage:
        if args.nodes or args.service_cidrs or args.node_routes:
            parser.error("Live steady inspection cannot use snapshot inputs")
        if not args.protected_reader:
            parser.error("Steady inspection requires the protected transport")
        try:
            inspect_staged_steady(args.pool, args.protected_reader, stage=args.stage)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            raise SystemExit(f"{args.stage.capitalize()} Cilium inspection failed: {error}") from None
        return
    if args.inspect_acer_pilot or args.inspect_staged_coexistence:
        if args.nodes or args.service_cidrs or args.node_routes:
            parser.error("Live pilot inspection cannot use snapshot inputs")
        try:
            inspect_pilot(args.pool, args.protected_reader, staged=args.inspect_staged_coexistence)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            raise SystemExit(f"Pilot route inspection failed: {error}") from None
        return
    if args.protected_reader or not (args.nodes and args.service_cidrs and args.node_routes):
        parser.error("Initial preflight requires nodes, Service CIDRs and per-node route snapshots")
    try:
        routes = {}
        for item in args.node_routes:
            name, path = item.split("=", 1)
            if name in routes:
                raise ValueError(f"Duplicate route snapshot for {name}")
            routes[name] = Path(path).read_text().split()
        conflicts = check(args.pool, read_list(args.nodes, "Node"),
                          read_list(args.service_cidrs, "ServiceCIDR"), routes)
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Cilium route preflight failed: {error}") from None
    if conflicts:
        raise SystemExit("\n".join(f"{args.pool} overlaps {source}: {prefix}" for source, prefix in conflicts))
    print(f"No overlap with the Kubernetes CIDRs or {len(routes)} host route snapshots")


if __name__ == "__main__":
    main()
