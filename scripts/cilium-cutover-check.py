#!/usr/bin/env python3
"""Check Cilium cutover prerequisites in private Kubernetes JSON snapshots."""

import argparse
import ipaddress
import json
import subprocess
from pathlib import Path

PILOT_NAMESPACES = {"agentbox-pilot-a", "agentbox-pilot-b"}
PILOT_STS = ("agentbox-pilot-a", "abx-acer-653a2b45")
INFERENCE = ("ai", "agentbox-inference")
ATTACHMENT = "agentbox-primary"
ATTACHMENT_KEYS = ("v1.multus-cni.io/default-network", "k8s.v1.cni.cncf.io/networks")
NETWORK_STATUS = "k8s.v1.cni.cncf.io/network-status"
POLICY = "agentbox-network-owner"
HOLD = {"expression": "false", "message": "AgentBox overlay maintenance hold"}


def items(path, *kinds, allow_empty=False):
    data = json.loads(path.read_text())
    objects = data["items"]
    page = data.get("metadata", {})
    if (not isinstance(objects, list) or (not objects and not allow_empty)
            or page.get("continue") or page.get("remainingItemCount")
            or any(obj.get("kind") not in kinds for obj in objects)):
        raise ValueError(f"{path} must be a complete Kubernetes list of {', '.join(kinds)} objects")
    return objects


def uses_pilot_attachment(value):
    if ATTACHMENT in value:
        return True
    if value.lstrip().startswith(("[", "{")):
        networks = json.loads(value)
        if isinstance(networks, dict):
            networks = [networks]
        return any(ATTACHMENT in entry.get("name", "") for entry in networks)
    return False


def active_pilot_network(namespace, pod):
    metadata = pod.get("metadata", {})
    annotations = metadata.get("annotations", {})
    service_account = pod["spec"].get("serviceAccountName")
    return (namespace in PILOT_NAMESPACES
            or service_account in {"agentbox-runtime", "agentbox-inference"}
            or pod["spec"].get("runtimeClassName") == "agentbox-runc"
            or metadata.get("labels", {}).get("app.kubernetes.io/name") == INFERENCE[1]
            or any(uses_pilot_attachment(annotations.get(key, "")) for key in (*ATTACHMENT_KEYS, NETWORK_STATUS)))


def verify_hold_policy(policy, binding):
    if not policy or not binding:
        raise ValueError("AgentBox network owner admission policy and binding are required")
    source = Path(__file__).resolve().parents[1] / "clusters/homelab/platform/cilium/agentbox-network-owner.yaml"
    baseline, enforced = json.loads(subprocess.check_output(
        ["yq", "eval-all", "-o=json", "[.]", str(source)], timeout=10))
    # Include API defaults, then allow only the reviewed temporary validation.
    expected = baseline["spec"]
    match = expected["matchConstraints"]
    match.setdefault("matchPolicy", "Equivalent")
    match.setdefault("namespaceSelector", {})
    match.setdefault("objectSelector", {})
    match["resourceRules"][0].setdefault("scope", "*")
    expected["validations"].append(HOLD)
    if (policy["metadata"].get("deletionTimestamp") or binding["metadata"].get("deletionTimestamp")
            or policy["spec"] != expected or binding["spec"] != enforced["spec"]
            or binding["spec"] != {"policyName": POLICY, "validationActions": ["Deny"]}):
        raise ValueError("AgentBox network owner lacks its enforced, scoped admission hold")


def verify_agentbox_hold(pods, endpoints, hold_state):
    if endpoints:
        raise ValueError("CiliumEndpoints remain before the coexistence overlay")
    for pod in pods:
        meta = pod["metadata"]
        if active_pilot_network(meta["namespace"], pod):
            raise ValueError(f"Pilot Pod remains in {meta['namespace']}/{meta['name']}")

    state = {}
    for obj in hold_state:
        meta = obj["metadata"]
        key = (obj["kind"], meta.get("namespace"), meta["name"])
        if key in state:
            raise ValueError(f"Duplicate hold inventory item {key}")
        state[key] = obj

    for namespace in sorted(PILOT_NAMESPACES):
        quota = state.get(("ResourceQuota", namespace, "cilium-maintenance"), {})
        meta, spec, status = (quota.get(field, {}) for field in ("metadata", "spec", "status"))
        if (not meta.get("uid") or meta.get("deletionTimestamp")
                or spec != {"hard": {"pods": "0"}}
                or status.get("hard") != {"pods": "0"} or status.get("used") != {"pods": "0"}):
            raise ValueError(f"{namespace}/cilium-maintenance must enforce pods=0 with zero usage")

    if ("StatefulSet", *PILOT_STS) not in state:
        raise ValueError("Cannot verify the accepted AgentBox StatefulSet at zero replicas")
    for (kind, namespace, name), obj in state.items():
        if kind not in {"Deployment", "StatefulSet"}:
            continue
        if (namespace, name) in {PILOT_STS, INFERENCE} or active_pilot_network(namespace, obj["spec"]["template"]):
            generation = obj["metadata"]["generation"]
            status = obj["status"]
            if (obj["metadata"].get("deletionTimestamp") or obj["spec"]["replicas"] != 0
                    or status["observedGeneration"] != generation
                    or any(status.get(field, 0) != 0 for field in (
                        "replicas", "currentReplicas", "updatedReplicas", "readyReplicas",
                        "availableReplicas", "terminatingReplicas",
                    ))):
                raise ValueError(f"{kind} {namespace}/{name} must be reconciled at zero replicas")

    verify_hold_policy(
        state.get(("ValidatingAdmissionPolicy", None, POLICY), {}),
        state.get(("ValidatingAdmissionPolicyBinding", None, POLICY), {}),
    )


def verify(pods, endpoints, cidr):
    by_name = {}
    for endpoint in endpoints:
        meta = endpoint["metadata"]
        key = meta["namespace"], meta["name"]
        if key in by_name:
            raise ValueError(f"Duplicate CiliumEndpoint {key}")
        by_name[key] = endpoint

    checked = 0
    failures = []
    for pod in pods:
        spec, status, meta = pod["spec"], pod.get("status", {}), pod["metadata"]
        if spec.get("hostNetwork") or status.get("phase") in {"Succeeded", "Failed"}:
            continue
        checked += 1
        key = meta["namespace"], meta["name"]
        endpoint = by_name.get(key, {})
        ownership = endpoint.get("metadata", {}).get("ownerReferences", [])
        primary = status.get("podIP")
        if not primary or ipaddress.ip_address(primary) not in cidr:
            failures.append(f"{'/'.join(key)}: primary IP outside the Cilium pool or missing")
        elif not any(ref.get("kind") == "Pod" and ref.get("uid") == meta["uid"] for ref in ownership):
            failures.append(f"{'/'.join(key)}: missing CiliumEndpoint for current Pod UID")
        else:
            state = endpoint.get("status", {})
            addressing = state.get("networking", {}).get("addressing", [])
            endpoint_ips = {pair.get(f"ipv{cidr.version}") for pair in addressing}
            if state.get("state") != "ready" or primary not in endpoint_ips:
                failures.append(f"{'/'.join(key)}: CiliumEndpoint is unready or has a different IP")

    if not checked:
        raise ValueError("No active non-host-network Pods to verify")
    return checked, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pods", required=True, type=Path)
    parser.add_argument("--endpoints", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cidr", type=ipaddress.ip_network, help="verify primary Cilium coverage")
    mode.add_argument("--agentbox-hold", type=Path, metavar="HOLD-STATE.json",
                      help="verify the pre-overlay quotas, replicas and admission hold")
    args = parser.parse_args()
    try:
        if args.agentbox_hold:
            verify_agentbox_hold(
                items(args.pods, "Pod", allow_empty=True),
                items(args.endpoints, "CiliumEndpoint", allow_empty=True),
                items(args.agentbox_hold, "ResourceQuota", "StatefulSet", "Deployment",
                      "ValidatingAdmissionPolicy", "ValidatingAdmissionPolicyBinding"),
            )
            print("Verified AgentBox pre-overlay resource hold and zero CiliumEndpoints")
            return
        count, failures = verify(items(args.pods, "Pod"), items(args.endpoints, "CiliumEndpoint"), args.cidr)
    except (OSError, KeyError, ValueError, AttributeError, TypeError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Cilium cutover check failed: {error}") from None
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Verified primary Cilium endpoint ownership and IPs for {count} active Pods")


if __name__ == "__main__":
    main()
