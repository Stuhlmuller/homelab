#!/usr/bin/env python3
"""Small offline checks for the reviewed chart publication contract."""

import gzip
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import call, patch


script = Path(__file__).with_name("harbor-chart-publish.py")
spec = importlib.util.spec_from_file_location("harbor_chart_publish", script)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
manifest = json.loads(publisher.MANIFEST.read_text())
sources = json.loads(publisher.SOURCES.read_text())
assert publisher.validate(manifest, sources) == manifest["charts"]
missing = {**manifest, "charts": manifest["charts"][1:]}
try:
    publisher.validate(missing, sources)
except ValueError as error:
    assert "Argo CD chart lacks a Harbor package" in str(error)
else:
    raise AssertionError("missing chart package was accepted")

oci_pin = next(row for row in manifest["charts"] if "oci_digest" in row)
for changes in (
    {"oci_digest": "sha256:" + "0" * 64},
    {"oci_digest": None},
    {"repository": "other.example/charts"},
    {"sha256": "0" * 64},
):
    changed = {**oci_pin, **changes}
    if changed["oci_digest"] is None:
        del changed["oci_digest"]
    invalid_pin = {**manifest, "charts": [changed if row is oci_pin else row for row in manifest["charts"]]}
    try:
        publisher.validate(invalid_pin, sources)
    except ValueError as error:
        assert str(error) == "Tailnet DNS chart provenance changed"
    else:
        raise AssertionError("changed Tailnet DNS chart provenance was accepted")


def chart_declaration(row):
    if "revision" in row:
        return {"chart": "git:" + row["path"], "targetRevision": row["revision"], "repoURL": row["repository"]}
    return {"chart": row["chart"], "targetRevision": row.get("oci_digest", row["version"]),
            "repoURL": row["repository"]}


git_chart = next(row for row in manifest["charts"] if "revision" in row)
http_chart = next(row for row in manifest["charts"] if set(row) == {"chart", "version", "repository", "sha256"}
                  and row["repository"].startswith("https://"))
other_repository = "https://other.example/charts"
for row in (http_chart, git_chart, oci_pin):
    current = chart_declaration(row)
    competing = {**current, "repoURL": other_repository}
    package = {**manifest, "charts": [row]}
    assert publisher.validate(package, [current]) == [row]
    try:
        publisher.validate(package, [current, competing])
    except ValueError as error:
        assert "Argo CD chart lacks a Harbor package" in str(error) and other_repository in str(error)
    else:
        raise AssertionError("another upstream repository received coverage from the same package")

for row in (http_chart, git_chart, oci_pin):
    alias = {"chart": row["chart"], "targetRevision": row["version"], "repoURL": publisher.DESTINATION}
    package = {**manifest, "charts": [row]}
    assert publisher.validate(package, [alias]) == [row]
    assert publisher.validate(package, [chart_declaration(row), alias]) == [row]

other_oci_pin = {**oci_pin, "chart": "other-pinned-chart"}
wrong_mirror = {"chart": other_oci_pin["chart"], "targetRevision": other_oci_pin["version"],
                "repoURL": publisher.DESTINATION}
try:
    publisher.validate({**manifest, "charts": [other_oci_pin]}, [wrong_mirror])
except ValueError as error:
    assert "Helm chart is not in the Argo CD inventory" in str(error)
else:
    raise AssertionError("an unreviewed digest-pinned OCI chart received a Harbor alias")


def pull_tailnet_dns_by_digest(*args):
    assert args[:3] == (
        "helm", "pull",
        f"oci://{oci_pin['repository']}/{oci_pin['chart']}@{oci_pin['oci_digest']}",
    )
    assert "--version" not in args
    fixture = Path(__file__).parent / "fixtures/k8s-gateway-4.0.0.tgz"
    (Path(args[args.index("--destination") + 1]) / fixture.name).write_bytes(fixture.read_bytes())


with tempfile.TemporaryDirectory() as temporary, patch.object(publisher, "run", pull_tailnet_dns_by_digest):
    directory = Path(temporary)
    package = publisher.upstream_package(oci_pin, directory, directory / "anonymous.json")
    assert hashlib.sha256(package.read_bytes()).hexdigest() == oci_pin["sha256"]


def changed_public_chart(*args):
    target = Path(args[args.index("--destination") + 1])
    assert Path(args[args.index("--repository-config") + 1]) == target.parent / "repositories.yaml"
    assert Path(args[args.index("--repository-cache") + 1]) == target.parent / "cache"
    (target / "changed.tgz").write_bytes(b"changed package bytes")


with tempfile.TemporaryDirectory() as temporary, patch.object(publisher, "run", changed_public_chart), patch.object(
        publisher, "package_identity", return_value=(http_chart["chart"], http_chart["version"])):
    try:
        publisher.upstream_package(http_chart, Path(temporary), Path(temporary) / "anonymous.json")
    except ValueError as error:
        assert "Upstream chart bytes changed" in str(error)
    else:
        raise AssertionError("changed chart bytes were accepted")


def fixture_upstream(row, directory, _):
    assert directory.is_dir()
    return directory / f"{row['chart']}-{row['version']}.tgz"


with tempfile.TemporaryDirectory() as temporary:
    fixture = Path(temporary)
    first_version = {**http_chart, "chart": "test-chart", "version": "1.2.3"}
    versions = [first_version, {**first_version, "version": "1.2.4"}]
    chart_manifest = fixture / "charts.json"
    chart_manifest.write_text(json.dumps({**manifest, "charts": versions}))
    chart_sources = fixture / "sources.json"
    chart_sources.write_text(json.dumps([chart_declaration(row) for row in versions]))
    command = [str(script), "--publish", "reader", "reader-helm", "publisher-helm"]
    with (patch.object(publisher, "MANIFEST", chart_manifest),
          patch.object(publisher, "SOURCES", chart_sources),
          patch.object(sys, "argv", command),
          patch.dict("os.environ"),
          patch.object(publisher, "upstream_package", side_effect=fixture_upstream) as upstream,
          patch.object(publisher, "publish") as publish):
        publisher.main()
    assert [call.args[0] for call in publish.call_args_list] == versions
    staging = [call.args[2] for call in publish.call_args_list]
    assert len(set(staging)) == len(versions)
    assert staging == [call.args[1] for call in upstream.call_args_list]

assert publisher.missing_harbor_artifact(
    "unknown: repository mirror/helm/example not found", "example")
assert not publisher.missing_harbor_artifact(
    "unknown: repository mirror/helm/other not found", "example")
assert not publisher.missing_harbor_artifact("unauthorized: authentication required", "example")


def fixture_package(path, timestamp, payload, version="1.2.3"):
    files = {"test/Chart.yaml": f"apiVersion: v2\nname: test\nversion: {version}\n".encode(),
             "test/templates/deployment.yaml": payload}
    with path.open("wb") as output:
        with gzip.GzipFile(fileobj=output, mode="wb", filename=path.name, mtime=timestamp) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, contents in files.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(contents)
                    info.mtime = timestamp
                    archive.addfile(info, io.BytesIO(contents))
    return files


with tempfile.TemporaryDirectory() as temporary:
    first, second, changed = (Path(temporary) / f"{name}.tgz" for name in ("first", "second", "changed"))
    template = b"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {{ .Release.Name }}\n"
    expected = fixture_package(first, 100, template)
    fixture_package(second, 200, template)
    fixture_package(changed, 200, template.replace(b".Release.Name", b".Chart.Name"))
    assert first.read_bytes() != second.read_bytes()
    rendered = subprocess.check_output(["helm", "template", "chart-test", str(first)])
    assert publisher.package_identity(first) == ("test", "1.2.3")
    for package in (first, second, changed):
        publisher.normalize_git_package(package)
    assert first.read_bytes() == second.read_bytes()
    assert rendered == subprocess.check_output(["helm", "template", "chart-test", str(second)])
    assert first.read_bytes() != changed.read_bytes()
    assert publisher.package_identity(first) == ("test", "1.2.3")
    with tarfile.open(first) as archive:
        assert [member.name for member in archive] == list(expected)
        assert all(member.mtime == 0 for member in archive.getmembers())
        assert {member.name: archive.extractfile(member).read() for member in archive.getmembers()} == expected


for version, tag, lookup_error in (
    ("1.2.3", "1.2.3", ""),
    ("v1.20.3", "v1.20.3", ""),
    ("v1.9.2", "v1.9.2", ""),
    ("01.2.3", "01.2.3", ""),
    ("1.2.3-rc.1", "1.2.3-rc.1", ""),
    ("1.2.3+build.4", "1.2.3_build.4", "manifest unknown"),
    ("1.2.3-rc.1+build.4", "1.2.3-rc.1_build.4", "unknown: repository mirror/helm/test not found"),
    ("1.2.3-rc.1+build.4", "1.2.3-rc.1_build.4", ""),
    ("v1.2.3-rc.01a+01", "v1.2.3-rc.01a_01", ""),
    ("1.2.3+" + "a" * 122, "1.2.3_" + "a" * 122, ""),
):
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        package = directory / f"test-{version}.tgz"
        fixture_package(package, 0, b"", version)
        contents = package.read_bytes()
        row = {**http_chart, "chart": "test", "version": version,
               "sha256": hashlib.sha256(contents).hexdigest()}
        assert publisher.validate({**manifest, "charts": [row]}, [chart_declaration(row)]) == [row]

        def helm(*args):
            if args[1] == "pull":
                (directory / "receipt" / package.name).write_bytes(contents)

        probe = subprocess.CompletedProcess([], 1 if lookup_error else 0, stderr=lookup_error)
        with (patch.object(publisher.subprocess, "run", return_value=probe) as inspect,
              patch.object(publisher, "run", side_effect=helm) as helm_run,
              patch.object(publisher, "verify_source") as freshness):
            publisher.publish(row, package, directory, "reader-auth", "reader-helm", "publisher-helm")

        destination = publisher.DESTINATION
        inspect.assert_called_once_with(
            ["skopeo", "inspect", "--raw", "--authfile", "reader-auth", f"docker://{destination}/test:{tag}"],
            capture_output=True, text=True,
        )
        expected_calls = []
        if lookup_error:
            expected_calls.append(call("helm", "push", str(package), f"oci://{destination}",
                                       "--registry-config", "publisher-helm"))
        expected_calls.append(call("helm", "pull", f"oci://{destination}/test", "--version", version,
                                   "--destination", str(directory / "receipt"), "--registry-config", "reader-helm"))
        assert helm_run.call_args_list == expected_calls
        assert freshness.call_count == (2 if lookup_error else 1)
        assert publisher.package_identity(package) == ("test", version)
        assert package.read_bytes() == contents


with tempfile.TemporaryDirectory() as temporary:
    directory = Path(temporary)
    version = "1.2.3-rc.1+build.4"
    row = {**http_chart, "chart": "test", "version": version}
    package = directory / f"test-{version}.tgz"
    for lookup_error in ("invalid reference format", "unauthorized: authentication required", "404 page not found"):
        probe = subprocess.CompletedProcess([], 1, stderr=lookup_error)
        with (patch.object(publisher.subprocess, "run", return_value=probe),
              patch.object(publisher, "run") as helm_run):
            try:
                publisher.publish(row, package, directory, "reader-auth", "reader-helm", "publisher-helm")
            except RuntimeError as error:
                assert str(error) == f"Harbor lookup failed for test {version}"
            else:
                raise AssertionError(f"continued publication after unexpected lookup failure: {lookup_error}")
            helm_run.assert_not_called()


for version in ("1.2", "1.2.3-rc.01", "1.2.3-rc..1", "1.2.3+build.", "1.2.3+build.4+again",
                "1.2.3_build.4", "1.2.3+" + "a" * 123, "18446744073709551616.2.3"):
    row = {**http_chart, "chart": "test", "version": version}
    try:
        publisher.validate({**manifest, "charts": [row]}, [chart_declaration(row)])
    except ValueError as error:
        assert str(error) == "Harbor chart name or version is invalid"
    else:
        raise AssertionError(f"invalid chart version accepted: {version}")


duplicate = {**manifest, "charts": manifest["charts"] + [manifest["charts"][0]]}
try:
    publisher.validate(duplicate, sources)
except ValueError:
    pass
else:
    raise AssertionError("duplicate chart package was accepted")

print("Harbor chart publication contract passed")
