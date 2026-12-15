#!/usr/bin/env python3
"""Verify the active CI mesh identity and its Kubernetes authorization boundary."""
import argparse
import json
import subprocess
import sys

SERVER = "https://homelab-tailscale-operator.tail67beb.ts.net"
# Fixed hostname follows ProxyGroup/kubeAPIServer.hostname in the pinned
# Tailscale API (53a0d659); dual verification requires status.url to match.
DEDICATED_SERVER = "https://homelab-ci-api.tail67beb.ts.net"
DENIAL = "The homelab CI plan identity may only perform dry-run writes."


class Failure(Exception):
    pass


def command(args, server=None):
    kubectl = ["kubectl", "--request-timeout=15s"]
    if server is not None:
        kubectl.append("--server=" + server)
    try:
        return subprocess.run([*kubectl, *args],
                              capture_output=True, text=True, check=False, timeout=25)
    except (OSError, subprocess.SubprocessError):
        raise Failure("Kubernetes identity check failed; private output withheld") from None


def checked(args, server=None):
    result = command(args, server)
    if result.returncode:
        raise Failure("Kubernetes identity check failed; private output withheld")
    return result.stdout


def verify_endpoint(identity, server=None):
    def checked_endpoint(args):
        return checked(args, server)

    who = json.loads(checked_endpoint(["auth", "whoami", "-o", "json"]))
    groups = who["status"]["userInfo"]["groups"]
    if (not isinstance(groups, list) or "system:masters" in groups
            or [group for group in groups if group.startswith("tag:")] != [f"tag:homelab-ci-{identity}"]):
        raise Failure("The API proxy did not impersonate the expected scoped CI identity")
    checked_endpoint(["-n", "argocd", "get", "application", "tailscale", "-o", "name"])
    # Empty JSON Patch deliberately carries no mutation, even if the denial guard
    # is missing. A dry-run-only result is insufficient proof of write isolation.
    patch = ["-n", "argocd", "patch", "application", "tailscale", "--type=json", "--patch=[]", "-o", "name"]
    checked_endpoint([*patch, "--dry-run=server"])
    if identity == "plan":
        result = command(patch, server)
        if (result.returncode == 0 or DENIAL not in result.stderr
                or "homelab-ci-plan-dry-run" not in result.stderr):
            raise Failure("Expected plan write admission denial was not established; no-op patch carried no changes")
    elif checked_endpoint(["auth", "can-i", "*", "*", "--all-namespaces"]).strip() != "yes":
        raise Failure("Protected apply identity lacks its declared cluster administration permission")


def verify(identity):
    config = json.loads(checked(["config", "view", "--minify", "-o", "json"]))
    if (len(config["clusters"]) != 1 or config["clusters"][0]["cluster"] != {"server": SERVER}
            or len(config["users"]) != 1 or config["users"][0].get("user") != {"username": "tailscale"}):
        raise Failure("CI kubeconfig must use the fixed verified mesh endpoint without bearer credentials")
    verify_endpoint(identity)
    group = json.loads(checked(["get", "proxygroup.tailscale.com", "homelab-ci-api", "-o", "json"]))
    if group.get("status", {}).get("url") != DEDICATED_SERVER:
        raise Failure("Dedicated API ProxyGroup status URL does not match the fixed expected endpoint")
    spec = group.get("spec", {})
    if (spec.get("type") != "kube-apiserver" or spec.get("tags") != ["tag:homelab-ci-api"]
            or spec.get("proxyClass") != "homelab-ci-api"
            or spec.get("kubeAPIServer", {}).get("mode") != "auth"
            or spec["kubeAPIServer"].get("hostname") != "homelab-ci-api"):
        raise Failure("Dedicated API ProxyGroup does not match the approved authentication boundary")
    generation = group["metadata"]["generation"]
    for kind in ("ProxyGroupReady", "KubeAPIServerProxyConfigured", "KubeAPIServerProxyValid",
                 "ProxyGroupAvailable"):
        condition, = (c for c in group["status"]["conditions"] if c["type"] == kind)
        # The pinned operator leaves observedGeneration unset on availability.
        observed = condition.get("observedGeneration")
        if (condition["status"] != "True" or
                (observed != generation and not (kind == "ProxyGroupAvailable" and observed in (None, 0)))):
            raise Failure("Dedicated API ProxyGroup readiness is missing or stale")
    verify_endpoint(identity, DEDICATED_SERVER)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("identity", choices=("plan", "apply"))
    args = parser.parse_args(argv)
    try:
        verify(args.identity)
    except Failure as error:
        print(str(error), file=sys.stderr)
        return 1
    except Exception:  # noqa: BLE001 - kubeconfig and API content must not reach public logs.
        print("Kubernetes identity response was invalid; private output withheld", file=sys.stderr)
        return 1
    print("Both authenticated API endpoints verified for the scoped identity; private output withheld.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
