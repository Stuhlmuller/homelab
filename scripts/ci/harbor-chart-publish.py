#!/usr/bin/env python3
"""Publish reviewed Helm packages to Harbor without changing chart contents."""

import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path



ROOT = Path(__file__).resolve().parents[2]
DESTINATION = "harbor.stinkyboi.com/mirror/helm"
MANIFEST = ROOT / "scripts/config/harbor-helm-charts.json"
SOURCES = ROOT / "scripts/config/harbor-image-charts.json"
TAILNET_DNS_CHART = ("k8s-gateway", "4.0.0")
TAILNET_DNS_PROVENANCE = (
    "codeberg.org/k8s-gateway/charts",
    "sha256:b02209df03b08706179875b6e1887cb6064a589b591a0ce1e809a354811e37a7",
    "dbffe7bbd71919d4a204be6821fa9266483824335dc593b319a4b9a156f9ebca",
)
MAX_OCI_TAG_LENGTH = 128
PRERELEASE_IDENTIFIER = r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][A-Za-z0-9-]*)"
CHART_VERSION = re.compile(
    r"v?([0-9]+)\.([0-9]+)\.([0-9]+)"
    rf"(?:-{PRERELEASE_IDENTIFIER}(?:\.{PRERELEASE_IDENTIFIER})*)?"
    r"(?:\+[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?"
)


def validate(manifest, sources):
    if set(manifest) != {"destination", "charts"} or manifest["destination"] != DESTINATION:
        raise ValueError("Harbor chart destination changed")
    charts = manifest["charts"]
    if not isinstance(charts, list) or not charts or len(charts) > 100:
        raise ValueError("Harbor chart inventory size is invalid")
    declared = {(row["chart"], row["targetRevision"], row["repoURL"]) for row in sources}
    seen = set()
    covered = set()
    for row in charts:
        if set(row) not in ({"chart", "version", "repository", "sha256"},
                            {"chart", "version", "repository", "sha256", "oci_digest"},
                            {"chart", "version", "repository", "revision", "path", "sha256"}):
            raise ValueError("Harbor chart entry has unexpected fields")
        chart, version = row["chart"], row["version"]
        version_match = CHART_VERSION.fullmatch(version) if len(version) <= MAX_OCI_TAG_LENGTH else None
        # Helm parses the three numeric version components as unsigned 64-bit integers.
        if (not re.fullmatch(r"[a-z0-9][a-z0-9-]*", chart) or not version_match
                or any(int(component) >= 2**64 for component in version_match.groups())):
            raise ValueError("Harbor chart name or version is invalid")
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) or (chart, version) in seen:
            raise ValueError("Harbor chart hash or uniqueness is invalid")
        seen.add((chart, version))
        tailnet_dns = (chart, version) == TAILNET_DNS_CHART
        if tailnet_dns and (
            row["repository"], row.get("oci_digest"), row["sha256"]
        ) != TAILNET_DNS_PROVENANCE:
            raise ValueError("Tailnet DNS chart provenance changed")
        source_revision = row.get("oci_digest", version)
        if "oci_digest" in row and (
            row["repository"].startswith("https://")
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", source_revision)
        ):
            raise ValueError("Harbor chart OCI pin is invalid")
        if "revision" in row:
            if (row["repository"], row["path"]) not in {
                ("https://github.com/rancher/local-path-provisioner.git", "deploy/chart/local-path-provisioner"),
                ("https://github.com/openclaw/openclaw-enterprise.git", "deploy/helm/openclaw-enterprise"),
            } or not re.fullmatch(r"[0-9a-f]{40}", row["revision"]):
                raise ValueError("Git chart source is invalid")
            upstream = ("git:" + row["path"], row["revision"], row["repository"])
        elif not (row["repository"].startswith("https://") or re.fullmatch(r"[a-z0-9.-]+(?:/[a-z0-9.-]+)+", row["repository"])):
            raise ValueError("Helm chart source is invalid")
        else:
            upstream = (chart, source_revision, row["repository"])
        sources_for_package = {upstream}
        # Tailnet DNS can use the verified immutable Harbor tag while the
        # publisher continues to fetch the exact upstream OCI manifest.
        if "oci_digest" not in row or tailnet_dns:
            sources_for_package.add((chart, version, DESTINATION))
        if sources_for_package.isdisjoint(declared):
            source_type = "Git" if "revision" in row else "Helm"
            raise ValueError(f"{source_type} chart is not in the Argo CD inventory")
        covered.update(sources_for_package)
    missing = declared - covered
    if missing:
        chart, revision, repository = min(missing)
        raise ValueError(f"Argo CD chart lacks a Harbor package: {chart} {revision} at {repository}")
    return charts


def package_identity(package):
    with tarfile.open(package) as archive:
        names = [name for name in archive.getnames() if name.count("/") == 1 and name.endswith("/Chart.yaml")]
        if len(names) != 1:
            raise ValueError("Helm package has no unique Chart.yaml")
        metadata = archive.extractfile(names[0]).read().decode()
    fields = {}
    for key in ("name", "version"):
        values = re.findall(rf"^{key}: ['\"]?([^'\"\r\n]+)['\"]?$", metadata, re.M)
        if len(values) != 1:
            raise ValueError(f"Helm package has no unique {key}")
        fields[key] = values[0]
    return fields["name"], fields["version"]


def normalize_git_package(package):
    """Normalize archive times added by Helm while preserving chart file contents."""
    normalized = package.with_suffix(".normalized")
    with tarfile.open(package) as source, normalized.open("wb") as output:
        with gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for member in source:
                    if not member.isfile():
                        raise ValueError("Git Helm package contains a non-file entry")
                    member.mtime = 0
                    member.pax_headers.pop("mtime", None)
                    with source.extractfile(member) as contents:
                        archive.addfile(member, contents)
    normalized.replace(package)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, text=True, **kwargs)


def missing_harbor_artifact(stderr, chart):
    return (bool(re.search(r"manifest unknown|name unknown", stderr, re.I)) or
            f"unknown: repository mirror/helm/{chart} not found" in stderr)


def upstream_package(row, directory, anonymous_config):
    source = directory / "source"
    source.mkdir()
    if "revision" in row:
        checkout = directory / "checkout"
        run("git", "init", "-q", str(checkout))
        run("git", "-C", str(checkout), "fetch", "--depth=1", row["repository"], row["revision"])
        run("git", "-C", str(checkout), "checkout", "-q", "FETCH_HEAD")
        chart_path = checkout / row["path"]
        run("helm", "package", str(chart_path), "--destination", str(source))
    elif row["repository"].startswith("https://"):
        run("helm", "pull", row["chart"], "--repo", row["repository"],
            "--version", row["version"], "--destination", str(source),
            "--repository-config", str(directory / "repositories.yaml"),
            "--repository-cache", str(directory / "cache"))
    else:
        reference = f"oci://{row['repository']}/{row['chart']}"
        selector = [reference + "@" + row["oci_digest"]] if "oci_digest" in row else [
            reference, "--version", row["version"]]
        run("helm", "pull", *selector, "--destination", str(source),
            "--registry-config", str(anonymous_config))
    packages = list(source.glob("*.tgz"))
    if len(packages) != 1:
        raise ValueError("Upstream produced an unexpected package count")
    package = packages[0]
    if package_identity(package) != (row["chart"], row["version"]):
        raise ValueError("Upstream chart identity changed")
    if "revision" in row:
        normalize_git_package(package)
    if hashlib.sha256(package.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"Upstream chart bytes changed: {row['chart']} {row['version']}")
    return package


def verify_source():
    subprocess.run(["bash", "scripts/ci/harbor-publication-source.sh", "charts"],
                   check=True, cwd=ROOT)


def publish(row, package, directory, reader_auth, reader_helm, publisher_helm):
    # Match Helm's OCI tag encoding for build metadata in the raw Skopeo reference.
    tag = row["version"].replace("+", "_")
    reference = f"{DESTINATION}/{row['chart']}:{tag}"
    probe = subprocess.run(["skopeo", "inspect", "--raw", "--authfile", str(reader_auth),
                            f"docker://{reference}"], capture_output=True, text=True)
    if probe.returncode:
        if not missing_harbor_artifact(probe.stderr, row["chart"]):
            raise RuntimeError(f"Harbor lookup failed for {row['chart']} {row['version']}")
        verify_source()
        run("helm", "push", str(package), f"oci://{DESTINATION}",
            "--registry-config", str(publisher_helm))
    receipt = directory / "receipt"
    receipt.mkdir()
    run("helm", "pull", f"oci://{DESTINATION}/{row['chart']}",
        "--version", row["version"], "--destination", str(receipt),
        "--registry-config", str(reader_helm))
    packages = list(receipt.glob("*.tgz"))
    if len(packages) != 1 or hashlib.sha256(packages[0].read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"Harbor pull bytes differ: {row['chart']} {row['version']}")
    verify_source()
    print(f"verified {row['chart']} {row['version']}", flush=True)


def main():
    if len(sys.argv) not in (2, 5) or sys.argv[1] not in ("--check", "--publish"):
        raise SystemExit("usage: harbor-chart-publish.py --check | --publish READER_AUTH READER_HELM PUBLISHER_HELM")
    if sys.argv[1] == "--publish" and len(sys.argv) != 5:
        raise SystemExit("--publish needs three credential file paths")
    charts = validate(json.loads(MANIFEST.read_text()), json.loads(SOURCES.read_text()))
    if sys.argv[1] == "--check":
        print(f"{len(charts)} reviewed Harbor Helm packages cover the Argo CD chart inventory")
        return
    with tempfile.TemporaryDirectory(prefix="harbor-charts-") as temporary:
        directory = Path(temporary)
        anonymous_config = directory / "anonymous-registry.json"
        anonymous_config.write_text('{"auths":{}}')
        docker_config = directory / "docker-config"
        docker_config.mkdir()
        (docker_config / "config.json").write_text('{"auths":{}}')
        os.environ["DOCKER_CONFIG"] = str(docker_config)
        for name in ("HELM_CACHE_HOME", "HELM_CONFIG_HOME", "HELM_DATA_HOME"):
            location = directory / name.lower()
            location.mkdir()
            os.environ[name] = str(location)
        for row in charts:
            chart_directory = directory / row["chart"] / row["version"]
            chart_directory.mkdir(parents=True)
            package = upstream_package(row, chart_directory, anonymous_config)
            publish(row, package, chart_directory, *map(Path, sys.argv[2:]))


if __name__ == "__main__":
    main()
