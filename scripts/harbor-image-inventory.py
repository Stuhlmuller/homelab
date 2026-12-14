#!/usr/bin/env python3
"""List declared images plus supplied Helm renders and live Pod inventory.

Run in nix develop. Supply every pinned chart's `helm template` output, including
hooks, with repeated --render FILE. --pods accepts `kubectl get pods -A -o json`.
Use this before refreshing the catalog/chart snapshot; it never changes a cluster.
Operator defaults absent from both renders and existing Pods still need review.
"""

import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys


spec = importlib.util.spec_from_file_location(
    "coverage", Path(__file__).with_name("ci") / "harbor-images-check.py")
coverage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)

ADMISSION_KINDS = {
    "Pod", "Deployment", "ReplicaSet", "DaemonSet", "StatefulSet",
    "ControllerRevision", "Job", "CronJob", "ReplicationController",
}
HARBOR_REPOSITORY_REFERENCE = re.compile(
    r"(?:[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*/)+"
    r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
    r"(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?"
    r"(?:@sha256:[0-9a-f]{64})?",
    re.ASCII,
)


class AdmissionInventoryError(ValueError):
    """The supplied namespace inventory cannot prove Harbor-only images."""


def _required_mapping(value, context):
    if not isinstance(value, dict):
        raise AdmissionInventoryError(f"{context} is missing or invalid")
    return value


def _template_spec(item, kind):
    if kind == "Pod":
        return _required_mapping(item.get("spec"), "Pod spec")
    if kind == "ControllerRevision":
        data = _required_mapping(item.get("data"), "ControllerRevision data")
        revision_spec = _required_mapping(data.get("spec"), "ControllerRevision data.spec")
        template = _required_mapping(revision_spec.get("template"), "ControllerRevision Pod template")
        return _required_mapping(template.get("spec"), "ControllerRevision Pod template spec")
    spec_value = _required_mapping(item.get("spec"), f"{kind} spec")
    if kind == "CronJob":
        job_template = _required_mapping(spec_value.get("jobTemplate"), "CronJob jobTemplate")
        job_spec = _required_mapping(job_template.get("spec"), "CronJob jobTemplate.spec")
        template = _required_mapping(job_spec.get("template"), "CronJob jobTemplate.spec.template")
        return _required_mapping(template.get("spec"), "CronJob Pod template spec")
    template = _required_mapping(spec_value.get("template"), f"{kind} template")
    return _required_mapping(template.get("spec"), f"{kind} Pod template spec")


def admission_inventory(document, namespace):
    """Validate a namespace's current, retained and scheduled Pod templates."""
    if not isinstance(namespace, str) or not re.fullmatch(r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?", namespace):
        raise AdmissionInventoryError("target namespace is missing or invalid")
    if not isinstance(document, dict) or document.get("kind") != "List":
        raise AdmissionInventoryError("inventory must be a Kubernetes JSON List")
    list_metadata = document.get("metadata", {})
    if not isinstance(list_metadata, dict):
        raise AdmissionInventoryError("inventory List metadata is invalid")
    continue_token = list_metadata.get("continue")
    if continue_token not in (None, ""):
        raise AdmissionInventoryError("inventory List is truncated and has a continue token")
    items = document.get("items")
    if not isinstance(items, list) or not items:
        raise AdmissionInventoryError("namespace inventory is empty or invalid")

    findings = []
    image_count = 0
    seen_objects = set()
    for item in items:
        if not isinstance(item, dict):
            raise AdmissionInventoryError("inventory contains an invalid object")
        kind = item.get("kind")
        if not isinstance(kind, str) or kind not in ADMISSION_KINDS:
            raise AdmissionInventoryError("inventory contains an unrecognized resource kind")
        metadata = _required_mapping(item.get("metadata"), f"{kind} metadata")
        name = metadata.get("name")
        if not isinstance(name, str) or not name or metadata.get("namespace") != namespace:
            raise AdmissionInventoryError(f"{kind} has invalid identity or is outside the target namespace")
        if (kind, name) in seen_objects:
            raise AdmissionInventoryError(f"inventory contains duplicate {kind}/{name}")
        seen_objects.add((kind, name))
        pod_spec = _template_spec(item, kind)

        containers = pod_spec.get("containers")
        if not isinstance(containers, list) or not containers:
            raise AdmissionInventoryError(f"{kind}/{name} has missing or invalid containers")
        for container in containers:
            _validate_admission_container(container, "containers", kind, name, namespace, findings)
            image_count += 1
        for field in ("initContainers", "ephemeralContainers"):
            values = pod_spec.get(field, [])
            if not isinstance(values, list):
                raise AdmissionInventoryError(f"{kind}/{name} has invalid {field}")
            for container in values:
                _validate_admission_container(container, field, kind, name, namespace, findings)
                image_count += 1

    if image_count == 0:
        raise AdmissionInventoryError("namespace inventory contains no container images")
    return {
        "namespace": namespace,
        "objects_checked": len(items),
        "image_references_checked": image_count,
        "non_harbor_images": findings,
    }


def _validate_admission_container(container, field, kind, name, namespace, findings):
    if not isinstance(container, dict):
        raise AdmissionInventoryError(f"{kind}/{name} has an invalid {field} entry")
    container_name = container.get("name")
    image = container.get("image")
    if not isinstance(container_name, str) or not container_name or not isinstance(image, str) or not image.strip():
        raise AdmissionInventoryError(f"{kind}/{name} has a missing container name or image")
    if any(character.isspace() for character in image):
        raise AdmissionInventoryError(f"{kind}/{name} has an invalid image reference")
    registry, separator, reference = image.partition("/")
    if registry == "harbor.stinkyboi.com":
        if not separator or not HARBOR_REPOSITORY_REFERENCE.fullmatch(reference):
            raise AdmissionInventoryError(f"{kind}/{name} has a malformed Harbor image reference")
        return
    findings.append({
        "kind": kind,
        "name": name,
        "namespace": namespace,
        "container_type": field,
        "container": container_name,
        "image": image,
    })


def runtime_references(value):
    """Read controller image arguments, env values, and embedded Pod templates."""
    found = set()
    if isinstance(value, dict):
        if str(value.get("name", "")).endswith("IMAGE") and isinstance(value.get("value"), str):
            found.add(value["value"])
        for child in value.values():
            found.update(runtime_references(child))
    elif isinstance(value, list):
        for child in value:
            found.update(runtime_references(child))
    elif isinstance(value, str):
        found.update(re.findall(r"--[\w-]*(?:image|reloader)=([^\s]+)", value))
        # Only consume the value on the image line.  A multiline Helm block
        # may contain a later `tag:` line; allowing newlines here fabricated
        # docker.io/library/tag:latest entries.
        found.update(re.findall(r"(?m)^\s*image:[ \t]*[\"']?([^\s\"']+)", value))
    return {image for image in found if image != "auto"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="append", default=[], metavar="FILE")
    parser.add_argument("--pods", type=Path, help="JSON from kubectl get pods -A -o json")
    parser.add_argument("--admission-namespace", help="opt in to a namespace-scoped Harbor admission preflight")
    parser.add_argument("--admission-inventory", metavar="FILE|-",
                        help="JSON List from kubectl; use - to read standard input")
    args = parser.parse_args()
    admission_requested = args.admission_namespace is not None or args.admission_inventory is not None
    if admission_requested:
        if args.admission_namespace is None or args.admission_inventory is None:
            parser.error("--admission-namespace and --admission-inventory must be supplied together")
        if args.render or args.pods:
            parser.error("admission preflight cannot be combined with --render or --pods")
        try:
            raw_inventory = (sys.stdin.read() if args.admission_inventory == "-"
                             else Path(args.admission_inventory).read_text(encoding="utf-8"))
            inventory = json.loads(raw_inventory)
        except (OSError, UnicodeError, json.JSONDecodeError):
            parser.error("admission inventory file is unavailable or malformed JSON")
        try:
            report = admission_inventory(inventory, args.admission_namespace)
        except AdmissionInventoryError as error:
            parser.error(str(error))
        print(json.dumps(report, indent=2))
        if report["non_harbor_images"]:
            raise SystemExit(1)
        return

    paths = sorted((coverage.ROOT / "clusters").rglob("*.yaml"))
    paths += sorted((coverage.ROOT / "clusters/homelab/talos/patches").glob("*.yaml"))
    paths += [Path(path) for path in args.render]
    documents = coverage.yaml_documents(paths)
    if args.pods:
        documents.extend(pod["spec"] for pod in json.loads(args.pods.read_text())["items"])
    images, digests = coverage.declared_images(documents)
    images.update(runtime_references(documents))
    normalized = sorted({coverage.normalize(image) for image in images})
    unresolved = digests - {image.rsplit("@", 1)[-1] for image in normalized if "@" in image}
    if unresolved:
        print(f"{len(unresolved)} digest-only chart pins still need their chart renders", file=sys.stderr)
    print(json.dumps(normalized, indent=2))


if __name__ == "__main__":
    main()
