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
import subprocess
from collections import Counter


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


def enrollment_report(documents, application, entries):
    """Compare one supplied Application render with validated shared-unit inputs.

    A repository match is only a candidate: a rendered slot does not carry the
    source Helm/Kustomize field that an updater writes. Never infer Renovate
    ownership or recovery readiness from the absence of native enrollment.
    """
    matching = [entry for entry in entries
                if entry.get("manifest", {}).get("metadata", {}).get("name") == application]
    if len(matching) != 1:
        raise AdmissionInventoryError("application must identify exactly one resolved shared-unit Application")
    entry = matching[0]
    enrollment = entry.get("image_update") or entry.get("image_update_handoff") or {}
    handoff = "image_update_handoff" in entry
    mappings = enrollment.get("images", [])
    rows = []
    objects = 0
    pending = list(documents)
    seen = set()
    while pending:
        resource = pending.pop(0)
        if resource is None:
            continue
        if not isinstance(resource, dict):
            raise AdmissionInventoryError("render contains an invalid resource")
        if resource.get("kind") == "List":
            if (not isinstance(resource.get("items"), list) or resource.get("metadata", {}).get("continue")
                    or resource.get("metadata", {}).get("remainingItemCount")):
                raise AdmissionInventoryError("render contains an invalid or truncated List")
            pending[0:0] = resource["items"]
            continue
        kind = resource.get("kind")
        if kind not in ADMISSION_KINDS:
            continue
        metadata = _required_mapping(resource.get("metadata"), "rendered workload metadata")
        name = metadata.get("name")
        namespace = metadata.get("namespace") or entry.get("manifest", {}).get("spec", {}).get(
            "destination", {}).get("namespace", "")
        # Only public object identifiers and image references leave this helper.
        # Never serialize annotations, Secret data, volume paths or env values.
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name):
            raise AdmissionInventoryError("rendered workload requires a literal object name")
        if not isinstance(namespace, str) or (namespace and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", namespace)):
            raise AdmissionInventoryError("rendered workload namespace is invalid")
        key = (kind, namespace, name)
        if key in seen:
            raise AdmissionInventoryError("render contains duplicate workload identities")
        seen.add(key)
        pod = _template_spec(resource, kind)
        storage = set()
        volumes = pod.get("volumes", [])
        if not isinstance(volumes, list) or any(not isinstance(volume, dict) for volume in volumes):
            raise AdmissionInventoryError("rendered workload volumes are invalid")
        for volume in volumes:
            if "persistentVolumeClaim" in volume:
                storage.add("persistentVolumeClaim")
            elif "emptyDir" in volume:
                storage.add("emptyDir")
            elif "hostPath" in volume:
                storage.add("hostPath")
            elif "nfs" in volume:
                storage.add("nfs")
            elif set(volume) - {"name", "emptyDir", "configMap", "secret", "projected", "downwardAPI"}:
                storage.add("other-volume-source")
        if kind == "StatefulSet" and resource.get("spec", {}).get("volumeClaimTemplates"):
            storage.add("volumeClaimTemplate")
        objects += 1
        for field in ("containers", "initContainers", "ephemeralContainers"):
            containers = pod.get(field, [])
            if not isinstance(containers, list) or (field == "containers" and not containers):
                raise AdmissionInventoryError("rendered workload containers are invalid")
            for container in containers:
                if not isinstance(container, dict):
                    raise AdmissionInventoryError("rendered container is invalid")
                image, container_name = container.get("image"), container.get("name")
                normalized = coverage.normalize(image) if isinstance(image, str) else ""
                # Digest normalization drops the tag. Check the original as
                # well so invalid tag text cannot leak into the report.
                if not isinstance(image, str) or not re.fullmatch(r"[A-Za-z0-9._/@:-]+", image):
                    raise AdmissionInventoryError("invalid rendered image")
                tag = image.split("@", 1)[0].rsplit("/", 1)[-1]
                if ":" in tag and not re.fullmatch(r"[^:]+:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", tag):
                    raise AdmissionInventoryError("invalid rendered image tag")
                registry, _, reference = normalized.partition("/")
                if (not re.fullmatch(r"[a-z0-9][a-z0-9.-]*(?::[0-9]+)?", registry)
                        or not HARBOR_REPOSITORY_REFERENCE.fullmatch("registry/" + reference)
                        or not isinstance(container_name, str)
                        or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", container_name)):
                    raise AdmissionInventoryError("rendered container requires a literal name and OCI image")
                repository = normalized.split("@", 1)[0]
                if ":" in repository.rsplit("/", 1)[-1]:
                    repository = repository.rsplit(":", 1)[0]
                candidates = [mapping["alias"] for mapping in mappings
                              if mapping["image_name"].rsplit(":", 1)[0] == repository]
                rows.append({
                    "kind": kind, "namespace": namespace, "name": name,
                    "container_type": field, "container": container_name, "image": image,
                    "harbor_reference": registry == "harbor.stinkyboi.com",
                    "runtime_mapping_candidates": sorted(candidates),
                    "ownership": "candidate-only" if len(candidates) == 1 else
                                 "ambiguous-candidates" if candidates else "not-established",
                    "storage_sources": sorted(storage),
                    "backup_restore_gate": "not-established-by-render-or-ownership",
                })
    if not rows:
        raise AdmissionInventoryError("render contains no workload image slots")
    return {
        "application": application, "objects_checked": objects,
        "scope": "supplied-render-only",
        "runtime_enrollment": "paused-handoff" if handoff else
                              "paused" if enrollment.get("paused") else
                              "declared" if enrollment else "absent",
        "limits": ["Render provenance and completeness are operator supplied.",
                   "Repository matches do not prove ownership of a rendered slot.",
                   "Other update owners, dynamic images and live state are not assessed.",
                   "Storage declarations do not prove statelessness, backups or restore integrity.",
                   "Stable-channel semantics and major-update safety are not assessed."],
        "images": sorted(rows, key=lambda row: tuple(row[key] for key in
                         ("namespace", "kind", "name", "container_type", "container"))),
    }


def ownership_report(rows, native, renovate, suspended=False):
    """Partition maintained source references; never treat publication as ownership."""
    eligible = {(row["source"], row["slot"], row["image"]): row
                for row in renovate["dependencies"]}
    unproven = {(row["source"], row["slot"], row["image"]): row
                for row in renovate.get("unproven", [])}
    overrides = {}
    for override in renovate.get("overrides", []):
        overrides.setdefault((override["source"], override["slot"], override["image"]), []).append(override)
    claims = {}
    for entry in native:
        enrollment = entry.get("image_update") or entry.get("image_update_handoff")
        if not enrollment:
            continue
        app = entry["manifest"]
        sync = app.get("spec", {}).get("syncPolicy", {}).get("automated", {}).get("enabled")
        for image in enrollment["images"]:
            helm = image.get("helm") or {}
            field = helm.get("name") or helm.get("spec")
            target_slot = "/0" + "".join("/" + part for part in field.split(".")[:-1]) if field else None
            for source in image["source_paths"]:
                key = (source, image["image_name"].rsplit(":", 1)[0])
                claims.setdefault(key, []).append({"owner": "argocd-image-updater",
                    "application": app["metadata"]["name"],
                    "held": enrollment.get("paused", False) or "image_update_handoff" in entry or sync is False,
                    "automatic_sync": sync is True, "target_slot": target_slot,
                    "kustomize_target": isinstance(image.get("kustomize"), dict)})
    result = []
    for row in rows:
        repository = row["image"].split("@", 1)[0]
        if ":" in repository.rsplit("/", 1)[-1]:
            repository = repository.rsplit(":", 1)[0]
        key = row["source"], repository
        owners = [claim for claim in claims.get(key, []) if (
            row["slot"] == claim["target_slot"] if claim["target_slot"] is not None else
            claim["kustomize_target"] and re.fullmatch(
                r"/\d+/(?:[^/]+/)*(?:containers|initContainers|ephemeralContainers)/\d+", row["slot"]))]
        dependency = eligible.get((row["source"], row["slot"], row["image"]))
        if dependency:
            owners.append({"owner": "renovate", "mode": renovate.get("mode"),
                           "held": suspended, "managers": dependency["managers"],
                           "automerge": dependency.get("automerge")})
        override_proofs = overrides.get((row["source"], row["slot"], row["image"]), [])
        ineffective = []
        if override_proofs:
            # A native runtime Kustomize override may supersede the source
            # transform. Only the proven bootstrap source writer is ineffective.
            ineffective = [owner for owner in owners if owner["owner"] == "renovate"]
            owners = [owner for owner in owners if owner["owner"] != "renovate"]
            for proof in override_proofs:
                canonical = eligible.get((proof["owner_source"], proof["owner_slot"], proof["owner_image"]))
                if canonical:
                    owners.append({"owner": "renovate", "mode": renovate.get("mode"),
                                   "held": suspended, "managers": canonical["managers"],
                                   "automerge": canonical.get("automerge"),
                                   "source": canonical["source"], "slot": canonical["slot"],
                                   "proof": proof["proof"]})
        candidate = unproven.get((row["source"], row["slot"], row["image"]))
        status = "unestablished" if candidate else "unowned"
        if len(owners) > 1:
            status = "ambiguous"
        elif row["held"] or any(owner["held"] for owner in owners):
            status = "held"
        elif owners:
            owner = owners[0]
            if owner["owner"] == "renovate":
                status = "unestablished"
                if owner["mode"] == "dry-run":
                    status = "dry-run"
                elif owner["mode"] == "write-enabled":
                    if owner["automerge"] is True:
                        status = "declared-automatic"
                    elif owner["automerge"] is False:
                        status = "review-only"
            else:
                status = "declared-automatic" if owner["automatic_sync"] else "unestablished"
        result.append({**row, "repository": repository, "owners": owners, "status": status,
            "override_proofs": override_proofs, "ineffective_writers": ineffective,
            "renovate_slot_candidate": candidate,
            "owner_gap": len(owners) != 1,
            "automatic_update_gap": status != "declared-automatic",
            "release_adoption": "not-established"})
    return {"scope": "maintained-source-only", "renovate_version": renovate["version"],
        "limits": ["Includes maintained files even when not registered or rendered by an active Application.",
                   "Declared ownership is not deployed health, successful lookup or latest-stable adoption proof.",
                   "Publication receipts and matching repositories do not establish an automatic release owner.",
                   "Renovate requires exact native slot extraction and resolved automerge=true for declared automatic writing.",
                   "Init containers, jobs and source image slots are retained; custom runtime bundles need separate release proof.",
                   "Chart defaults absent from maintained files require supplied renders; live and hosted writers are not assessed."],
        "summary": dict(sorted(Counter(row["status"] for row in result).items())),
        "images": sorted(result, key=lambda row: (row["source"], row["slot"], row["image"]))}


def source_ownership_rows(paths):
    expression = '[{"source": filename, "document": documentIndex, "documents": [., (.. | select(tag == "!!map" and has("helm")) | .helm.values | select(tag == "!!str") | from_yaml)]}]'
    documents = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", expression, *map(str, sorted(set(paths)))], text=True))
    rows = []
    for entry in documents:
        source = str(Path(entry["source"]).relative_to(coverage.ROOT))
        def walk(value, slot, held=False):
            images = set()
            if isinstance(value, dict):
                held = held or value.get("replicas") == 0 or value.get("suspend") is True
                own = {key: child for key, child in value.items()
                       if key in {"image", "registry", "repository", "tag", "digest", "sha", "newName", "newTag", "name"}
                       and not isinstance(child, (dict, list))}
                if isinstance(own.get("image"), str) and any(character.isspace() for character in own["image"]):
                    own.pop("image")  # Preserve literal-field scope; Helm expressions require renders.
                if (kustomize and re.fullmatch(r"/\d+/images/\d+", slot)
                        and "newName" not in own and (own.get("newTag") or own.get("digest"))):
                    own["newName"] = own.get("name")
                if own.get("sha") and not own.get("digest"):
                    own["digest"] = "sha256:" + str(own["sha"]).removeprefix("sha256:")
                # Read complete declared fields; the general catalog scanner also
                # finds native-image substrings, which cannot prove a registry.
                images.update(coverage.RUNTIME_POLICY.references(own))
                if str(value.get("name", "")).endswith("IMAGE") and isinstance(value.get("value"), str):
                    images.update(runtime_references({"name": value["name"], "value": value["value"]}))
                for key, child in value.items():
                    if isinstance(child, (dict, list)):
                        walk(child, slot + "/" + str(key), held)
                    elif isinstance(child, str) and key in {"args", "value"}:
                        images.update(runtime_references(child))
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    walk(child, slot + "/" + str(index), held)
            elif isinstance(value, str):
                images.update(runtime_references(value))
            for image in sorted(images):
                registry, separator, reference = image.partition("/")
                if registry == "harbor.stinkyboi.com":
                    if not separator or not HARBOR_REPOSITORY_REFERENCE.fullmatch(reference):
                        raise AdmissionInventoryError(f"maintained source has an invalid Harbor reference: {source} {slot}")
                    rows.append({"source": source, "slot": slot, "image": image, "held": held})
        for index, document in enumerate(entry["documents"]):
            kustomize = isinstance(document, dict) and document.get("kind") in {"Kustomization", "Component"}
            if isinstance(document, dict) and not document.get("kind"):
                kustomize = Path(source).name.lower() in {"kustomization.yaml", "kustomization.yml"}
            slot = "/" + str(entry["document"])
            if index:
                slot += "/embedded-values/" + str(index - 1)
            walk(document, slot)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="append", default=[], metavar="FILE")
    parser.add_argument("--pods", type=Path, help="JSON from kubectl get pods -A -o json")
    parser.add_argument("--enrollment-report", metavar="APPLICATION",
                        help="report gaps for one shared-unit Application using only supplied --render files")
    parser.add_argument("--admission-namespace", help="opt in to a namespace-scoped Harbor admission preflight")
    parser.add_argument("--admission-inventory", metavar="FILE|-",
                        help="JSON List from kubectl; use - to read standard input")
    parser.add_argument("--ownership-report", metavar="RENOVATE_PACKAGE",
                        help="classify maintained Harbor source slots using validated native inputs and installed Renovate")
    args = parser.parse_args()
    if args.ownership_report:
        if args.render or args.pods or args.enrollment_report or args.admission_namespace or args.admission_inventory:
            parser.error("ownership report accepts only maintained source and a Renovate package directory")
        entries, _ = coverage.RUNTIME_POLICY.load_configuration()
        rows = source_ownership_rows(coverage.manifest_paths())
        native = subprocess.check_output(["node", str(Path(__file__).with_name("ci") / "renovate-image-ownership.mjs"),
                                          args.ownership_report], input=json.dumps(rows), text=True)
        cronjob = coverage.yaml_documents([coverage.ROOT / "clusters/homelab/apps/renovate/cronjob.yaml"])[0]
        print(json.dumps(ownership_report(rows, entries, json.loads(native), cronjob["spec"].get("suspend", False)), indent=2))
        return
    if args.enrollment_report is not None:
        if not args.render or args.pods or args.admission_namespace or args.admission_inventory:
            parser.error("enrollment report requires --render and cannot use Pod or admission inventory")
        policy_spec = importlib.util.spec_from_file_location(
            "ownership", Path(__file__).with_name("ci") / "argocd-image-updater-policy.py")
        policy = importlib.util.module_from_spec(policy_spec)
        policy_spec.loader.exec_module(policy)
        entries, _ = policy.load_configuration()
        try:
            report = enrollment_report(coverage.yaml_documents([Path(path) for path in args.render]),
                                       args.enrollment_report, entries)
        except AdmissionInventoryError as error:
            parser.error(str(error))
        print(json.dumps(report, indent=2))
        return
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
