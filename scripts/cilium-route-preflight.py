#!/usr/bin/env python3
"""Reject overlaps between the proposed Cilium pool and existing routes."""

import argparse
import ipaddress
import json
import re
import subprocess
from pathlib import Path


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
                or not re.fullmatch("[0-9a-f]{40}", revision_pair[1])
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", required=True, type=ipaddress.ip_network)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect-acer-pilot", action="store_true")
    mode.add_argument("--inspect-staged-coexistence", action="store_true")
    parser.add_argument("--protected-reader", type=Path, help="verified temporary Talos reader for the pilot job")
    parser.add_argument("--nodes", type=Path)
    parser.add_argument("--service-cidrs", type=Path)
    parser.add_argument("--node-routes", action="append", metavar="NODE=FILE",
                        help="one file per node containing one Talos route prefix per line")
    args = parser.parse_args()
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
