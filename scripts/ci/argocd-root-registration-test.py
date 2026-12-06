#!/usr/bin/env python3
"""Exercise Argo CD root registration with a disposable API server."""

import json
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4


ROOT_CRDS = ("applications.argoproj.io", "appprojects.argoproj.io")


def run(*command, data=None, timeout=None):
    return subprocess.run(
        command, input=data, text=True, stdout=subprocess.PIPE, check=True, timeout=timeout,
    ).stdout


def wait_for_root_crds(kube, timeout=30):
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        items = json.loads(run(*kube, "get", "crd", *ROOT_CRDS, "-o", "json", timeout=remaining))["items"]
        if len(items) != len(ROOT_CRDS) or {item["metadata"]["name"] for item in items} != set(ROOT_CRDS):
            raise ValueError("Unexpected Argo CD CRD snapshot")
        # Creating a CRD can return before the API server publishes its conditions.
        if all(any(condition["type"] == "Established" and condition["status"] == "True"
                   for condition in ((item.get("status") or {}).get("conditions") or [])) for item in items):
            return
        time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    raise TimeoutError("Argo CD Application and AppProject CRDs did not become Established")


def main():
    unit = "IaC/homelab/us-west-2/bootstrap/argocd"
    rendered = json.loads(run(
        "terragrunt", "--log-disable", "--working-dir", unit, "render",
        "--json", "--write=false", "--no-color",
    ))
    controller = rendered["inputs"]
    registration = rendered["generate"]["root_registration"]["contents"]
    fields = {}
    for line in registration.splitlines():
        key, _, value = line.partition("=")
        if key.strip() in {"name", "repository", "chart", "version", "values"}:
            fields[key.strip()] = json.loads(value)
    controller_chart = run(
        "helm", "template", "argocd", controller["chart"], "--repo",
        controller["repository"], "--version", controller["chart_version"], "--include-crds",
    )
    crds = run("yq", "eval-all",
               'select(.kind == "CustomResourceDefinition" and '
               '(.metadata.name == "applications.argoproj.io" or .metadata.name == "appprojects.argoproj.io"))',
               "-", data=controller_chart)
    source = Path("clusters/homelab/argocd/self-management")
    manifests = "---\n".join(
        (source / name).read_text() for name in ("appproject.yaml", "workloads-appproject.yaml", "application.yaml")
    )
    roots = ["appproject/homelab", "appproject/homelab-workloads", "application/argocd-self-management"]
    cluster = f"argocd-roots-{uuid4().hex[:8]}"
    node = "kindest/node:v1.34.0@sha256:7416a61b42b1662ca6ca89f02028ac133a309a2a30ba309614e8ec94d976dc5a"
    with tempfile.TemporaryDirectory(prefix="argocd-roots-") as directory:
        kubeconfig = str(Path(directory) / "kubeconfig")
        kube = ["kubectl", "--kubeconfig", kubeconfig, "--request-timeout=20s", "-n", "argocd"]
        helm = ["helm", "--kubeconfig", kubeconfig, "--namespace", "argocd"]
        install = [*helm, "upgrade", "--install", fields["name"], fields["chart"], "--repo", fields["repository"],
                   "--version", fields["version"], "--take-ownership", "--wait", "--timeout", "60s", "-f", "-"]

        def identities():
            resources = json.loads(run(*kube, "get", *roots, "-o", "json"))["items"]
            assert len(resources) == len(roots)
            return {resource["metadata"]["name"]: resource["metadata"]["uid"] for resource in resources}

        try:
            run("kind", "create", "cluster", "--name", cluster, "--image", node,
                "--kubeconfig", kubeconfig, "--wait", "120s")
            run(*kube, "create", "namespace", "argocd")
            run(*kube, "create", "-f", "-", data=crds)
            wait_for_root_crds(kube)
            run(*install, data=fields["values"][0])
            fresh = identities()
            run(*helm, "uninstall", fields["name"])
            assert identities() == fresh, "Release deletion removed or recreated root resources"
            run(*kube, "delete", *roots)
            run(*kube, "apply", "-f", "-", data=manifests)
            preexisting = identities()
            run(*install, data=fields["values"][0])
            assert identities() == preexisting, "Helm failed to adopt existing roots in place"
        finally:
            run("kind", "delete", "cluster", "--name", cluster, "--kubeconfig", kubeconfig)
    print("Argo CD registration passed clean install, retention, and adoption checks.")


if __name__ == "__main__":
    main()
