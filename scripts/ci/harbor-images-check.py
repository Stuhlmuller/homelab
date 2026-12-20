#!/usr/bin/env python3
"""Check declared image coverage and chart inventory freshness (offline).

Chart defaults and operator-generated images require the separate rendered/live
inventory. A chart version change deliberately requires refreshing that inventory.
"""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARGOCD_BOOTSTRAP = "IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl"
HARBOR_VALUES = "clusters/homelab/apps/harbor/values.yaml"
CORE_ECR_REPOSITORY = "716182248480.dkr.ecr.us-west-2.amazonaws.com/homelab-harbor-core"
CORE_ECR_IMAGE = re.compile(re.escape(CORE_ECR_REPOSITORY) +
                            r":homelab-[0-9a-f]{40}-[1-9][0-9]*-[1-9][0-9]*@sha256:[0-9a-f]{64}")
CATALOG = ROOT / "scripts/config/harbor-images.json"
FLEET_CATALOG = ROOT / "scripts/config/harbor-fleet-images.json"
MASTODON_CATALOG = ROOT / "scripts/config/harbor-mastodon-images.json"
BAZARR_CATALOG = ROOT / "scripts/config/harbor-bazarr-images.json"
CHAINGUARD_CATALOG = ROOT / "scripts/config/harbor-chainguard-images.json"
DNS_CATALOG = ROOT / "scripts/config/harbor-dns-images.json"
LITELLM_CATALOG = ROOT / "scripts/config/harbor-litellm-images.json"
PROMETHEUS_CATALOG = ROOT / "scripts/config/harbor-prometheus-images.json"
HARBOR_RUNTIME_CATALOG = ROOT / "scripts/config/harbor-runtime-images.json"
CHARTS = ROOT / "scripts/config/harbor-image-charts.json"
AUTOMATION = ROOT / "clusters/homelab/apps/harbor/image-automation.json"
AUTOMATION_STATE = ROOT / "scripts/config/image-automation-state.json"
RENOVATE = ROOT / "renovate.json"
DEFAULT_CHAINGUARD_REPLICATION = ROOT / "clusters/homelab/apps/harbor/chainguard-replication.json"
DEFAULT_CHAINGUARD_CATALOG = ROOT / "scripts/config/harbor-chainguard-images.json"
EMBEDDED_IMAGE = re.compile(
    r'''(?m)^[ \t]*image:[ \t]*(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^ \t#\r\n]+))[ \t]*(?:#.*)?$'''
)
NATIVE_IMAGE = re.compile(
    r"harbor\.stinkyboi\.com/homelab/chainguard(?:/|-)[A-Za-z0-9_./-]+"
    r"(?:@[A-Za-z0-9_:+.-]+|:[A-Za-z0-9_.-]+)?"
)
NATIVE_RECEIPT_SPEC = importlib.util.spec_from_file_location(
    "harbor_native_chainguard_receipt", Path(__file__).with_name("harbor-native-chainguard-receipt.py")
)
NATIVE_RECEIPT = importlib.util.module_from_spec(NATIVE_RECEIPT_SPEC)
NATIVE_RECEIPT_SPEC.loader.exec_module(NATIVE_RECEIPT)
NATIVE_RECEIPT_IMPORT_SPEC = importlib.util.spec_from_file_location(
    "harbor_native_chainguard_receipt_import",
    Path(__file__).with_name("harbor-native-chainguard-receipt-import.py"),
)
NATIVE_RECEIPT_IMPORT = importlib.util.module_from_spec(NATIVE_RECEIPT_IMPORT_SPEC)
NATIVE_RECEIPT_IMPORT_SPEC.loader.exec_module(NATIVE_RECEIPT_IMPORT)
RUNTIME_POLICY_SPEC = importlib.util.spec_from_file_location(
    "argocd_image_updater_policy", Path(__file__).with_name("argocd-image-updater-policy.py")
)
RUNTIME_POLICY = importlib.util.module_from_spec(RUNTIME_POLICY_SPEC)
RUNTIME_POLICY_SPEC.loader.exec_module(RUNTIME_POLICY)
BOOTSTRAP_SPEC = importlib.util.spec_from_file_location(
    "harbor_bootstrap", ROOT / "clusters/homelab/apps/harbor/bootstrap.py"
)
BOOTSTRAP = importlib.util.module_from_spec(BOOTSTRAP_SPEC)
BOOTSTRAP_SPEC.loader.exec_module(BOOTSTRAP)
REPOSITORY_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
PROXY_REPOSITORY = (
    rf"harbor\.stinkyboi\.com/(?P<project>[^/]+)/"
    rf"{REPOSITORY_COMPONENT}(?:/{REPOSITORY_COMPONENT})+"
)
PROXY_TAG = r"[\w][\w.-]{0,127}"
PROXY_IMAGE = re.compile(PROXY_REPOSITORY + rf"(?::{PROXY_TAG})?@(?P<digest>sha256:[0-9a-f]{{64}})", re.ASCII)
PROXY_CHANNEL = re.compile(PROXY_REPOSITORY + ":" + PROXY_TAG, re.ASCII)


def normalize(image):
    """Docker aliases compare equally; digest pins take precedence over tags."""
    image, separator, digest = image.partition("@")
    last = image.rsplit("/", 1)[-1]
    tag = last.split(":", 1)[1] if ":" in last else "latest"
    repository = image.rsplit(":", 1)[0] if ":" in last else image
    first = repository.split("/", 1)[0]
    if "/" not in repository or ("." not in first and ":" not in first and first != "localhost"):
        repository = "docker.io/" + repository
    repository = re.sub(r"^(index\.docker\.io|registry-1\.docker\.io)/", "docker.io/", repository)
    if repository.startswith("docker.io/") and repository.count("/") == 1:
        repository = repository.replace("docker.io/", "docker.io/library/", 1)
    return repository + ("@" + digest if separator else ":" + tag)


def catalog_reference(image):
    """Compare replicated and cached images against the same upstream reference."""
    if proxy_digest(image):
        _, project, path = image.split("/", 2)
        registry = {"proxy-dockerhub": "docker.io", "proxy-ghcr": "ghcr.io", "proxy-quay": "quay.io"}
        return normalize(f"{registry[project]}/{path}")
    return normalize(image.removeprefix("harbor.stinkyboi.com/mirror/"))


def mirror_reference(image):
    """Keep the literal Harbor repository and digest; tags do not change either."""
    repository, _, digest = image.partition("@")
    if ":" in repository.rsplit("/", 1)[-1]:
        repository = repository.rsplit(":", 1)[0]
    return repository + "@" + digest


def proxy_digest(image):
    """Recognize digest-pinned images served by one of the declared caches."""
    match = PROXY_IMAGE.fullmatch(image)
    if match and match["project"] in BOOTSTRAP.PROXY_CACHES:
        return match["digest"]
    return None


def declared_images(value):
    """Walk manifests and chart image maps, including embedded Helm values."""
    images, digests = set(), set()
    if isinstance(value, dict):
        image = value.get("image")
        if isinstance(image, str) and image and image != "auto" and not any(c.isspace() for c in image):
            images.add(image)
        if isinstance(value.get("name"), str) and isinstance(value.get("newName"), str):
            transformed = value["newName"]
            if value.get("digest"):
                transformed += "@" + str(value["digest"])
            elif value.get("newTag"):
                transformed += ":" + str(value["newTag"])
            images.add(transformed)
        repository = value.get("repository")
        if isinstance(repository, str) and (value.get("tag") or value.get("digest")):
            image = repository
            if value.get("registry"):
                image = str(value["registry"]) + "/" + image
            if value.get("tag"):
                image += ":" + str(value["tag"])
            if value.get("digest"):
                image = image.split("@", 1)[0] + "@" + str(value["digest"])
            elif value.get("sha"):
                image = image.split("@", 1)[0] + "@sha256:" + str(value["sha"]).removeprefix("sha256:")
            images.add(image)
        for key, child in value.items():
            if key in {"name", "newName", "repository", "destination"} and isinstance(child, str):
                continue
            found, pinned = declared_images(child)
            images.update(found)
            digests.update(pinned)
    elif isinstance(value, list):
        for child in value:
            found, pinned = declared_images(child)
            images.update(found)
            digests.update(pinned)
    elif isinstance(value, str):
        images.update(NATIVE_IMAGE.findall(value))
        # Also covers digest-only chart defaults and embedded Helm values blocks.
        digests.update(re.findall(r"sha256:[0-9a-f]{64}(?![0-9a-f])", value))
    return images, digests


def yaml_documents(paths):
    return json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0",
         '[., (.. | select(tag == "!!map" and has("helm")) | .helm.values | select(tag == "!!str") | from_yaml)]',
         *map(str, paths)], text=True))


def runtime_tags(path, known_tags, known):
    """Scope the publisher's BusyBox alias to the sole canary workload."""
    if path != "clusters/homelab/apps/image-updater-busybox-canary/deployment.yaml":
        return known_tags
    inventory = ROOT / "scripts/config/harbor-image-updater-canary.json"
    if not inventory.is_file():
        return known_tags
    sources = json.loads(inventory.read_text()).get("images")
    if isinstance(sources, list) and len(sources) == 1 and isinstance(sources[0], dict):
        source = sources[0].get("source")
        if (isinstance(source, str) and re.fullmatch(r"docker\.io/library/busybox@sha256:[0-9a-f]{64}", source)
                and source in known):
            return known_tags | {"docker.io/library/busybox:issue-1846-canary"}
    return known_tags


AGENTBOX_BOX = "clusters/homelab/apps/agentbox-foundation/acer/box.yaml"


def agentbox_runtime():
    """Use the protected private build receipt only for the reviewed pilot."""
    pin = ROOT / "scripts/config/agentbox-acer.json"
    if not pin.exists():
        return None
    record = json.loads(pin.read_text())
    image = record["runtimeImage"]
    if not (re.fullmatch(r"harbor\.stinkyboi\.com/agentbox/agentbox-runtime:homelab-[0-9a-f]{40}@sha256:[0-9a-f]{64}",
                         image) and re.fullmatch(r"https://github\.com/Stuhlmuller/homelab/actions/runs/[0-9]+",
                                                 record["publication"])):
        raise SystemExit("Invalid AgentBox runtime publication")
    return image


def mirror_rewrites(document):
    """Split repository-only mirror renames from explicitly versioned images."""
    if (not isinstance(document, dict) or document.get("kind") != "Kustomization"
            or not isinstance(document.get("images"), list)):
        return set(), []
    pending = set()
    explicit = []
    for rewrite in document["images"]:
        if (isinstance(rewrite, dict) and rewrite.keys() == {"name", "newName"}
                and isinstance(rewrite["name"], str)
                and "@" not in rewrite["name"] and ":" not in rewrite["name"].rsplit("/", 1)[-1]):
            source = normalize(rewrite["name"]).removesuffix(":latest")
            targets = {"harbor.stinkyboi.com/mirror/" + source}
            registry, _, repository = source.partition("/")
            if registry == "docker.io" and repository:
                targets.add("harbor.stinkyboi.com/proxy-dockerhub/" + repository)
            if rewrite["newName"] in targets:
                pending.add(rewrite["newName"])
                continue
        explicit.append(rewrite)
    return pending, explicit


def source_images(path, document):
    """Resolve repository-only Kustomize rewrites against their inherited pins."""
    pending, explicit = mirror_rewrites(document)
    if not pending or Path(path).name not in {"kustomization.yaml", "kustomization.yml", "Kustomization"}:
        return declared_images(document)[0]
    rendered = subprocess.check_output(["kubectl", "kustomize", str((ROOT / path).parent)], text=True)
    resources = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered, text=True))
    images = declared_images({**document, "images": explicit})[0]
    resolved = declared_images(resources)[0]
    for target in pending:
        matches = {image for image in resolved if image == target or image.startswith((target + ":", target + "@"))}
        # An ineffective rewrite must still fail the catalog check.
        images.update(matches or {target})
    return images


def runtime_unmirrored(paths, known_mirrors, known, known_tags, allowed):
    """Retain source identity so one enrollment cannot exempt another file."""
    entries = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0",
         '[{"path": filename, "document": .}, (.. | select(tag == "!!map" and has("helm")) | .helm.values | select(tag == "!!str") | {"path": filename, "document": from_yaml})]',
         *map(str, paths)], text=True))
    missing = set()
    for entry in entries:
        path = str(Path(entry["path"]).relative_to(ROOT))
        document = entry["document"]
        if path == HARBOR_VALUES and isinstance(document, dict):
            core = document.get("core")
            image = core.get("image") if isinstance(core, dict) else None
            if isinstance(image, dict) and image.keys() == {"repository", "tag"} and CORE_ECR_IMAGE.fullmatch(
                    f"{image['repository']}:{image['tag']}"):
                document = {**document, "core": {key: value for key, value in core.items() if key != "image"}}
        for image in source_images(path, document):
            if path == AGENTBOX_BOX and image == agentbox_runtime():
                continue
            if image.startswith("harbor.stinkyboi.com/homelab/"):
                continue  # Native receipt validation remains unchanged below.
            channel = PROXY_CHANNEL.fullmatch(image)
            if channel and channel["project"] in BOOTSTRAP.PROXY_CACHES and (path, image) in allowed:
                continue
            if proxy_digest(image):
                continue
            if image.startswith("harbor.stinkyboi.com/mirror/"):
                if mirror_reference(image) in known_mirrors or RUNTIME_POLICY.permits(
                    allowed, path, image, runtime_tags(path, known_tags, known)
                ):
                    continue
            elif catalog_reference(image) in known | known_tags:
                continue
            missing.add(normalize(image))
    return sorted(missing)


def manifest_paths():
    return sorted(path for directory in (ROOT / "clusters", ROOT / "clusters/homelab/talos/patches")
                  for path in directory.rglob("*") if path.suffix in {".yaml", ".yml", ".json"})


def rendered_fleet_images():
    app = ROOT / "clusters/homelab/apps/fleet"
    manifests = subprocess.check_output(["kubectl", "kustomize", str(app)], text=True)
    documents = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=manifests, text=True))
    # The operator still pulls the bootstrap image outside routine Argo syncs.
    return declared_images(documents + yaml_documents([app / "bootstrap-job.yaml"]))[0]


def declared_bazarr_images():
    # app-template has no built-in container image. Its complete image set is
    # declared in values; the pinned Helm render is also checked before rollout.
    app = ROOT / "clusters/homelab/apps/bazarr"
    manifests = subprocess.check_output(["kubectl", "kustomize", str(app)], text=True)
    documents = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=manifests, text=True))
    return declared_images(documents + yaml_documents([app / "values.yaml"]))[0]


def declared_mastodon_images():
    app = ROOT / "clusters/homelab/apps/mastodon"
    if app.exists():
        manifests = subprocess.check_output(["kubectl", "kustomize", str(app)], text=True)
        documents = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=manifests, text=True))
        return declared_images(documents)[0]
    # Publication precedes its consuming workload; compare the fixed four tags
    # to the full reviewed catalog until the runtime overlay lands.
    prefixes = (
        "ghcr.io/mastodon/mastodon:v4.7.3@",
        "ghcr.io/mastodon/mastodon-streaming:v4.7.3@",
        "docker.io/library/postgres:18-bookworm@",
        "docker.io/library/redis:7.4.11-alpine@",
    )
    sources = {item["source"] for item in json.loads(CATALOG.read_text())["images"]
               if item["source"].startswith(prefixes)}
    if len(sources) != 4:
        raise RuntimeError("Mastodon publication prerequisite lacks its four reviewed runtime images")
    return sources


def chart_sources():
    charts = []
    stacks = sorted((ROOT / "IaC/homelab/us-west-2/apps").glob("*/stack.hcl"))
    for stack in stacks:
        for match in re.finditer(r"\{([^{}]*\bchart\s*=[^{}]*)", stack.read_text()):
            fields = dict(re.findall(r'(repoURL|chart|targetRevision)\s*=\s*"([^\"]+)"', match[1]))
            if set(fields) != {"repoURL", "chart", "targetRevision"}:
                raise SystemExit(f"{stack.relative_to(ROOT)}: Stack chart sources must keep literal "
                                 "repoURL, chart and targetRevision before nested options for image inventory extraction")
            charts.append({"source": str(stack.relative_to(ROOT)), **fields})
        for repository, chart, revision in re.findall(
            r'repoURL\s*=\s*"oci://([^"\s]+)/([^/"\s]+)"\s*'
            r'path\s*=\s*"\."\s*targetRevision\s*=\s*"([^"]+)"\s*helm\s*=',
            stack.read_text(),
        ):
            charts.append({"source": str(stack.relative_to(ROOT)), "repoURL": repository,
                           "chart": chart, "targetRevision": revision})
    # The Langfuse parent only overrides the service-account helper. Account
    # for its reviewed Harbor dependency exactly as for a direct chart source.
    langfuse = ROOT / "IaC/homelab/us-west-2/apps/langfuse/stack.hcl"
    if langfuse.exists():
        wrapper = "clusters/homelab/apps/langfuse/identity-chart"
        if not re.search(r'path\s*=\s*"' + re.escape(wrapper) + r'"', langfuse.read_text()):
            raise SystemExit("Langfuse registration must render the identity chart")
        dependencies = yaml_documents([ROOT / wrapper / "Chart.yaml"])[0].get("dependencies")
        if (not isinstance(dependencies, list) or len(dependencies) != 1
                or set(dependencies[0]) != {"name", "repository", "version"}
                or dependencies[0]["name"] != "langfuse"
                or dependencies[0]["repository"] != "oci://harbor.stinkyboi.com/mirror/helm"):
            raise SystemExit("Expected a single Langfuse Harbor dependency")
        dep = dependencies[0]
        charts.append({"source": str(langfuse.relative_to(ROOT)), "repoURL": dep["repository"].removeprefix("oci://"),
                       "chart": dep["name"], "targetRevision": dep["version"]})
    enterprise = ROOT / "IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl"
    if enterprise.exists() and not re.search(r'\bchart\s*=', enterprise.read_text()):
        match = re.search(r'\{\s*repoURL\s*=\s*"([^"]+)"\s*path\s*=\s*"([^"]+)"\s*'
                          r'targetRevision\s*=\s*"([^"]+)"\s*helm\s*=', enterprise.read_text())
        if not match:
            raise SystemExit(f"{enterprise.relative_to(ROOT)}: Git Helm chart source must keep literal fields")
        repository, path, revision = match.groups()
        charts.append({"source": str(enterprise.relative_to(ROOT)), "repoURL": repository,
                       "chart": "git:" + path, "targetRevision": revision})
    bootstrap = ROOT / ARGOCD_BOOTSTRAP
    # The generated registration and nested image overrides also set repository.
    header = re.search(r"(?m)^inputs\s*=\s*\{([^{}]*)", bootstrap.read_text())
    fields = dict(re.findall(r'^\s*(repository|chart|chart_version)\s*=\s*"([^"]+)"',
                             header[1] if header else "", re.MULTILINE))
    if set(fields) != {"repository", "chart", "chart_version"}:
        raise SystemExit(f"{ARGOCD_BOOTSTRAP}: keep literal chart inputs before nested values")
    charts.append({"source": str(bootstrap.relative_to(ROOT)), "repoURL": fields["repository"],
                   "chart": fields["chart"], "targetRevision": fields["chart_version"]})
    for path in sorted((ROOT / "clusters").rglob("*-application.yaml")):
        for document in yaml_documents([path]):
            if not document or document.get("kind") != "Application":
                continue
            spec = document["spec"]
            for source in spec.get("sources", [spec.get("source", {})]):
                if "chart" not in source and "helm" not in source:
                    continue
                charts.append({"source": str(path.relative_to(ROOT)), "repoURL": source["repoURL"],
                               "chart": source.get("chart", "git:" + source.get("path", "")),
                               "targetRevision": source["targetRevision"]})
    return [json.loads(item) for item in sorted({json.dumps(item, sort_keys=True) for item in charts})]


def consumer_target_images(consumer):
    """Return image references declared by one enrolled consumer's source."""
    target = consumer.get("target")
    if not isinstance(target, str) or not target.startswith("/") or target.startswith("//"):
        raise ValueError("consumer target is unsafe")
    relative = Path(target[1:])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("consumer target escapes the repository")
    path = ROOT / relative
    if not path.is_file() or not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("consumer target does not exist")
    documents = yaml_documents([path])
    images = declared_images(documents)[0]
    images.update(embedded_yaml_images(documents))
    return images


def embedded_yaml_images(value):
    """Find container image fields in controller values stored as YAML strings."""
    images = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(key, str) and key.endswith("_yaml") and isinstance(child, str):
                for match in EMBEDDED_IMAGE.finditer(child):
                    images.add(next(group for group in match.groups() if group is not None))
            else:
                images.update(embedded_yaml_images(child))
    elif isinstance(value, list):
        for child in value:
            images.update(embedded_yaml_images(child))
    return images


def native_references_by_path(paths):
    prefixes = ("harbor.stinkyboi.com/homelab/chainguard/",
                "harbor.stinkyboi.com/homelab/chainguard-")
    declared = {}
    for path in paths:
        content = path.read_text()
        if "harbor.stinkyboi.com" not in content or "chainguard" not in content:
            continue
        source = yaml_documents([path])
        references = {image for image in declared_images(source)[0] | embedded_yaml_images(source)
                      if image.startswith(prefixes)}
        if references:
            declared["/" + str(path.relative_to(ROOT))] = references
    return declared


def native_receipt_plans(config):
    """Build the fixed native import contract once for all enrolled consumers."""
    return {
        plan["image_id"]: plan for plan in NATIVE_RECEIPT.build_plan(
            config,
            NATIVE_RECEIPT.read_json(DEFAULT_CHAINGUARD_REPLICATION),
            NATIVE_RECEIPT.read_json(DEFAULT_CHAINGUARD_CATALOG),
        )
    }


def receipt_errors(declared_native=None):
    """Enrolled consumers require verified publication; native candidates need protected evidence."""
    if not AUTOMATION.exists() or not AUTOMATION_STATE.exists():
        return []
    config = json.loads(AUTOMATION.read_text())
    state = json.loads(AUTOMATION_STATE.read_text())
    images = {item["image_id"]: item for item in config.get("images", [])}
    receipts = state.get("receipts", {})
    errors = []
    native_plans = None
    native_plan_error = False
    for consumer in config.get("consumers", []):
        image_id = consumer.get("image_id")
        native = isinstance(image_id, str) and image_id.startswith("chainguard-")
        target_images = set()
        if native:
            target = ROOT / str(consumer.get("target", "")).lstrip("/")
            if (not target.is_file() and consumer.get("automation_status") != "enrolled"
                    and consumer.get("migration_status") != "migrated"):
                continue
            try:
                target_images = consumer_target_images(consumer)
            except (OSError, ValueError, subprocess.SubprocessError):
                errors.append(f"Native Chainguard consumer has no readable target: {consumer.get('consumer_id')}")
                continue
        target_native_images = {
            reference for reference in target_images
            if reference.startswith(("harbor.stinkyboi.com/homelab/chainguard/",
                                     "harbor.stinkyboi.com/homelab/chainguard-"))
        }
        if (consumer.get("automation_status") != "enrolled"
                and not (native and consumer.get("migration_status") == "migrated")
                and not target_native_images):
            continue
        if target_native_images and consumer.get("migration_status") != "migrated":
            errors.append(f"Native Chainguard reference lacks migrated status: {consumer.get('consumer_id')}")
            continue
        image = images.get(image_id)
        receipt = receipts.get(image_id)
        if not image:
            errors.append(f"Enrolled image lacks publication receipt: {image_id}")
            continue
        if native and not isinstance(receipt, dict):
            errors.append(f"Native Chainguard consumer requires protected workflow evidence: {image_id}")
            continue
        if not isinstance(receipt, dict):
            errors.append(f"Enrolled image lacks publication receipt: {image_id}")
            continue
        if not native:
            if receipt.get("destination_ref") != image["destination"] or receipt.get("consumer_access") is not True:
                errors.append(f"Enrolled image receipt lacks intended Harbor access: {image_id}")
            continue
        if native_plans is None:
            try:
                native_plans = native_receipt_plans(config)
            except (OSError, ValueError):
                native_plans = {}
                native_plan_error = True
        plan = native_plans.get(image_id)
        if native_plan_error or plan is None or not NATIVE_RECEIPT_IMPORT.verify_imported_receipt(plan, receipt)[0]:
            errors.append(f"Native Chainguard consumer requires protected workflow evidence: {image_id}")
            continue
        expected = f'{plan["destination_repository"]}@{plan["source_digest"]}'
        if target_native_images != {expected}:
            errors.append(
                f"Enrolled native Chainguard consumer lacks exact verified digest: {consumer.get('consumer_id')}"
            )
            continue
    if declared_native:
        if native_plans is None:
            try:
                native_plans = native_receipt_plans(config)
            except (OSError, ValueError):
                native_plans = {}
        expected = {f'{plan["destination_repository"]}@{plan["source_digest"]}': image_id
                    for image_id, plan in native_plans.items()}
        for path, references in sorted(declared_native.items()):
            for reference in sorted(references):
                image_id = expected.get(reference)
                entry = receipts.get(image_id) if image_id else None
                migrated = any(consumer.get("target") == path and consumer.get("image_id") == image_id
                               and consumer.get("migration_status") == "migrated"
                               for consumer in config.get("consumers", []))
                if not migrated:
                    errors.append(f"Declared native Chainguard reference lacks migrated consumer: {path}: {reference}")
                if (image_id is None or not isinstance(entry, dict)
                        or not NATIVE_RECEIPT_IMPORT.verify_imported_receipt(native_plans[image_id], entry)[0]):
                    errors.append(f"Declared native Chainguard reference lacks verified receipt: {path}: {reference}")
    return errors


def ownership_errors():
    """Image Updater targets must not also be eligible for Renovate updates."""
    if not AUTOMATION.exists() or not RENOVATE.exists():
        return []
    config = json.loads(AUTOMATION.read_text())
    renovate = json.loads(RENOVATE.read_text())
    destinations = {
        image["destination"].split("@", 1)[0].rsplit(":", 1)[0]
        for image in config.get("images", [])
        if any(consumer.get("image_id") == image.get("image_id")
               and consumer.get("automation_status") == "enrolled"
               for consumer in config.get("consumers", []))
    }
    disabled = {
        package
        for rule in renovate.get("packageRules", [])
        if rule.get("enabled") is False
        for package in rule.get("matchPackageNames", [])
    }
    return [f"Enrolled Harbor target remains Renovate-owned: {destination}"
            for destination in sorted(destinations - disabled)]


def argocd_bootstrap_image_error(catalog):
    bootstrap = (ROOT / ARGOCD_BOOTSTRAP).read_text()
    tags = re.findall(
        r'global\s*=\s*\{\s*(?:#[^\n]*\n\s*)*image\s*=\s*\{\s*tag\s*=\s*"([^"]+)"',
        bootstrap,
    )
    if len(tags) != 1:
        return f"{ARGOCD_BOOTSTRAP}: expected one literal global.image.tag"
    image = f"quay.io/argoproj/argocd:{tags[0]}"
    if not any(re.fullmatch(re.escape(image) + r"@sha256:[0-9a-f]{64}", item["source"])
               for item in catalog):
        return f"{ARGOCD_BOOTSTRAP}: missing digest-pinned Harbor source for {image}"
    return None


def check():
    catalog = json.loads(CATALOG.read_text())["images"]
    if any(item["source"].split("@", 1)[0].rsplit(":", 1)[0] == CORE_ECR_REPOSITORY for item in catalog):
        raise SystemExit("The private Harbor Core ECR repository cannot enter the public mirror catalog")
    known = {normalize(item["source"]) for item in catalog}
    known_mirrors = {mirror_reference("harbor.stinkyboi.com/mirror/" + item["source"])
                     for item in catalog}
    known_digests = {item.rsplit("@", 1)[-1] for item in known if "@" in item}
    # An unpinned declaration needs its reviewed tag as well as a copied digest.
    known_tags = {normalize(item["source"].split("@", 1)[0]) for item in catalog
                  if ":" in item["source"].split("@", 1)[0].rsplit("/", 1)[-1]}
    paths = manifest_paths()
    documents = yaml_documents(paths)
    images, digests = declared_images(documents)
    core_ecr_digests = {image.rsplit("@", 1)[-1] for image in images if CORE_ECR_IMAGE.fullmatch(image)}
    declared_native = native_references_by_path(paths)
    # Direct Harbor mirror references must retain the reviewed digest. Upstream
    # provenance refs may use a reviewed tag because Talos resolves them through
    # the strict Harbor mirror path. Proxy cache pulls need no prior publication.
    missing = sorted(normalize(image) for image in images
                     if not image.startswith("harbor.stinkyboi.com/homelab/")
                     and not proxy_digest(image)
                     and (mirror_reference(image) not in known_mirrors
                          if image.startswith("harbor.stinkyboi.com/mirror/")
                          else catalog_reference(image) not in known | known_tags))
    try:
        runtime_owned = RUNTIME_POLICY.load(ROOT)
    except (ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Invalid Image Updater ownership: {error}") from error
    pilot = agentbox_runtime()
    if pilot and pilot in images:
        known_digests.add(pilot.rsplit("@", 1)[1])
    # Kustomize may inherit a mirror digest from the base, even with no runtime enrollments.
    if runtime_owned or core_ecr_digests or pilot or any(mirror_rewrites(doc)[0] for doc in documents):
        missing = runtime_unmirrored(paths, known_mirrors, known, known_tags, runtime_owned)
    cache_digests = {digest for image in images if (digest := proxy_digest(image))}
    missing_digests = sorted(digests - known_digests - cache_digests - core_ecr_digests - {
        image.rsplit("@", 1)[-1] for image in images if image.startswith("harbor.stinkyboi.com/homelab/")})
    errors = [*("Unmirrored declared image: " + image for image in missing),
              *("Unmirrored declared digest: " + digest for digest in missing_digests)]
    if bootstrap_error := argocd_bootstrap_image_error(catalog):
        errors.append(bootstrap_error)
    errors.extend(receipt_errors(declared_native))
    errors.extend(ownership_errors())
    scope_counts = {}
    harbor_runtime = {item["source"] for item in catalog
                      if item["source"].startswith("docker.io/goharbor/")
                      and ":v2.15.4@" in item["source"]}
    if len(harbor_runtime) != 9:
        errors.append("Harbor 2.15.4 runtime publication requires nine component digests")
    for name, path, required_images in (
        ("Fleet", FLEET_CATALOG, rendered_fleet_images()),
        ("Bazarr", BAZARR_CATALOG, declared_bazarr_images()),
        ("Mastodon", MASTODON_CATALOG, declared_mastodon_images()),
        ("Chainguard", CHAINGUARD_CATALOG,
         {item["source"] for item in catalog if item["source"].startswith("cgr.dev/chainguard/")}),
        ("Harbor", HARBOR_RUNTIME_CATALOG, harbor_runtime),
        ("DNS", DNS_CATALOG,
         {"codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"}),
        ("LiteLLM", LITELLM_CATALOG,
         {"ghcr.io/berriai/litellm-database@sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8"}),
        ("Prometheus", PROMETHEUS_CATALOG,
         {"quay.io/prometheus/prometheus:v3.11.3-distroless@sha256:cff72a3f49918f41c4b5c8a6174dd8433036bebf7878120da538b3720ba3fa0d"}),
    ):
        sources = {item["source"] for item in json.loads(path.read_text())["images"]}
        known_scope = {normalize(image) for image in sources}
        required = {catalog_reference(image) for image in required_images}
        errors.extend(f"{name} mirror scope missing required image: " + image
                      for image in sorted(required - known_scope))
        errors.extend(f"{name} mirror scope has unused image: " + image
                      for image in sorted(known_scope - required))
        errors.extend(f"{name} mirror scope source absent from full catalog: " + image
                      for image in sorted(sources - {item["source"] for item in catalog}))
        scope_counts[name] = len(required)
    registries = {image.split("/", 1)[0] for image in known}
    expected_mirrors = {registry: {
        "endpoints": [f"https://harbor.stinkyboi.com/v2/mirror/{registry}"],
        "overridePath": True, "skipFallback": True,
    } for registry in registries}
    patch = yaml_documents([ROOT / "clusters/homelab/talos/patches/harbor-mirrors.yaml"])[0]
    registry_config = patch["machine"]["registries"]
    if "config" in registry_config:
        errors.append("Talos Harbor mirror patch must not contain registry authentication")
    if registry_config["mirrors"] != expected_mirrors:
        errors.append("Talos mirror endpoints must cover exactly the catalog registries with overridePath and skipFallback enabled")
    if chart_sources() != json.loads(CHARTS.read_text()):
        errors.append("Chart sources changed: render the new versions, mirror their images, then refresh harbor-image-charts.json")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Harbor catalog and proxy checks cover {len(images)} declared image references; chart inventory matches; "
          f"fixed app scopes match required images: {scope_counts}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--chart-sources"]:
        print(json.dumps(chart_sources(), indent=2))
    else:
        check()
