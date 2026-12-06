#!/usr/bin/env python3
"""Small offline checks for the reviewed chart publication contract."""

import gzip
import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch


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
stale_pin = {**manifest, "charts": [
    {**row, "oci_digest": "sha256:" + "0" * 64} if row is oci_pin else row
    for row in manifest["charts"]
]}
try:
    publisher.validate(stale_pin, sources)
except ValueError as error:
    assert "Helm chart is not in the Argo CD inventory" in str(error)
else:
    raise AssertionError("OCI pin absent from Argo CD inventory was accepted")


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

for row in (http_chart, git_chart):
    alias = {"chart": row["chart"], "targetRevision": row["version"], "repoURL": publisher.DESTINATION}
    package = {**manifest, "charts": [row]}
    assert publisher.validate(package, [alias]) == [row]
    assert publisher.validate(package, [chart_declaration(row), alias]) == [row]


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

def fixture_package(path, timestamp, payload):
    files = {"test/Chart.yaml": b"apiVersion: v2\nname: test\nversion: 1.2.3\n",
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

duplicate = {**manifest, "charts": manifest["charts"] + [manifest["charts"][0]]}
try:
    publisher.validate(duplicate, sources)
except ValueError:
    pass
else:
    raise AssertionError("duplicate chart package was accepted")

print("Harbor chart publication contract passed")
