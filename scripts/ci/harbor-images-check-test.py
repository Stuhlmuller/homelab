#!/usr/bin/env python3
"""One offline regression check for image aliases, nested values and stale charts."""

import contextlib
import importlib.util
import io
import json
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("check", Path(__file__).with_name("harbor-images-check.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
# Private AgentBox builds are bound to one receipt and one operator manifest.
with tempfile.TemporaryDirectory() as directory:
    real_root = check.ROOT
    check.ROOT = Path(directory)
    pin = check.ROOT / "scripts/config/agentbox-acer.json"
    pin.parent.mkdir(parents=True)
    runtime = "harbor.stinkyboi.com/agentbox/agentbox-runtime:homelab-" + "b" * 40 + "@sha256:" + "a" * 64
    pin.write_text(json.dumps({"runtimeImage": runtime,
                               "publication": "https://github.com/Stuhlmuller/homelab/actions/runs/1234"}))
    pilot = check.ROOT / check.AGENTBOX_BOX
    pilot.parent.mkdir(parents=True)
    pilot.write_text("image: " + runtime)
    assert not check.runtime_unmirrored([pilot], set(), set(), set(), {})
    other = pilot.with_name("other.yaml")
    other.write_text(pilot.read_text())
    assert check.runtime_unmirrored([other], set(), set(), set(), {})
    for invalid in (runtime.replace("a" * 64, "c" * 64), runtime.split("@")[0], runtime.replace("homelab-", "dev-")):
        pilot.write_text("image: " + invalid)
        assert check.runtime_unmirrored([pilot], set(), set(), set(), {})
    check.ROOT = real_root

real_yaml_documents = check.yaml_documents
sha = "a" * 64
images, _ = check.declared_images({"image": {"registry": "harbor.stinkyboi.com",
                                               "repository": "mirror/docker.io/library/busybox",
                                               "tag": "1.38", "sha": sha}})
assert images == {"harbor.stinkyboi.com/mirror/docker.io/library/busybox:1.38@sha256:" + sha}
# A selected BusyBox digest grants only the exact reserved workload selector.
canary_path = "clusters/homelab/apps/image-updater-busybox-canary/deployment.yaml"
canary_source = "docker.io/library/busybox@sha256:" + sha
canary_selector = "docker.io/library/busybox:issue-1846-canary"
with tempfile.TemporaryDirectory() as directory:
    original_root = check.ROOT
    check.ROOT = Path(directory)
    inventory = check.ROOT / "scripts/config/harbor-image-updater-canary.json"
    inventory.parent.mkdir(parents=True)
    inventory.write_text(json.dumps({"images": [{"source": canary_source}]}))
    assert check.runtime_tags(canary_path, set(), {canary_source}) == {canary_selector}
    assert check.runtime_tags("clusters/homelab/apps/other/deployment.yaml", set(), {canary_source}) == set()
    assert check.runtime_tags(canary_path, set(), set()) == set()
    check.ROOT = original_root

# Shared stack defaults and sparse sources must not hide chart upgrades from
# the image inventory gate. A chart needs no Helm overrides to deploy.
with tempfile.TemporaryDirectory() as directory:
    original_root = check.ROOT
    check.ROOT = Path(directory)
    stack = check.ROOT / "IaC/homelab/us-west-2/apps/example/stack.hcl"
    stack.parent.mkdir(parents=True)
    bootstrap = check.ROOT / "IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl"
    bootstrap.parent.mkdir(parents=True)
    bootstrap.write_text('repository = "https://bootstrap.example.invalid"\n'
                         'chart = "argo-cd"\nchart_version = "1.0.0"\n')
    source = '{ repoURL = "https://charts.example.invalid", chart = "example", targetRevision = "2.0.0" }'
    stack.write_text('locals { defaults = { project = "homelab" } }\n'
                     'unit "app" { values = { defaults = local.defaults, spec = { sources = [' + source + '] } } }')
    expected = {"source": "IaC/homelab/us-west-2/apps/example/stack.hcl", "repoURL": "https://charts.example.invalid",
                "chart": "example", "targetRevision": "2.0.0"}
    assert expected in check.chart_sources()
    stack.write_text(stack.read_text().replace('"2.0.0"', '"2.1.0"'))
    assert expected not in check.chart_sources()
    assert {**expected, "targetRevision": "2.1.0"} in check.chart_sources()
    stack.write_text(stack.read_text().replace('"2.1.0"', 'local.hidden_version'))
    try:
        check.chart_sources()
    except SystemExit as error:
        assert "literal repoURL, chart and targetRevision" in str(error)
    else:
        raise AssertionError("A chart omitted from inventory extraction passed")
    stack.write_text(stack.read_text().replace("local.hidden_version", '"2.1.0"'))
    enterprise = check.ROOT / "IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl"
    enterprise.parent.mkdir()
    enterprise.write_text('sources = [{ repoURL = "https://github.com/openclaw/openclaw-enterprise.git" '
                          'path = "deploy/helm/openclaw-enterprise" targetRevision = "' + 'a' * 40 + '" '
                          'helm = { releaseName = "oce" } }]')
    assert {"source": "IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl",
            "repoURL": "https://github.com/openclaw/openclaw-enterprise.git",
            "chart": "git:deploy/helm/openclaw-enterprise", "targetRevision": 'a' * 40} in check.chart_sources()
    enterprise.write_text('sources = [{ repoURL = "harbor.stinkyboi.com/mirror/helm" '
                          'chart = "openclaw-enterprise" targetRevision = "0.1.0" '
                          'helm = { releaseName = "oce" } }]')
    assert {"source": "IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl",
            "repoURL": "harbor.stinkyboi.com/mirror/helm",
            "chart": "openclaw-enterprise", "targetRevision": "0.1.0"} in check.chart_sources()
    check.ROOT = original_root

# App inputs retain their own provenance, even when apps share a chart/version.
with tempfile.TemporaryDirectory() as directory:
    original_root = check.ROOT
    check.ROOT = Path(directory)
    stack = check.ROOT / "IaC/homelab/us-west-2/apps/example/stack.hcl"
    stack.parent.mkdir(parents=True)
    stack.write_text('unit "app" { values = read_terragrunt_config("app/stack.hcl").inputs }')
    bootstrap = check.ROOT / "IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl"
    bootstrap.parent.mkdir(parents=True)
    bootstrap.write_text('repository = "https://bootstrap.example.invalid"\n'
                         'chart = "argo-cd"\nchart_version = "1.0.0"\n')
    source = '{ repoURL = "https://charts.example.invalid", chart = "example", targetRevision = "2.0.0" }'
    for app in ("beta", "alpha"):
        path = check.ROOT / f"IaC/homelab/us-west-2/apps/{app}/stack.hcl"
        path.parent.mkdir(parents=True)
        path.write_text('inputs = { defaults = local.defaults, spec = { sources = [' + source + '] } }')
    expected = [{"source": f"IaC/homelab/us-west-2/apps/{app}/stack.hcl", "repoURL": "https://charts.example.invalid",
                 "chart": "example", "targetRevision": "2.0.0"} for app in ("alpha", "beta")]
    for ignored in ("IaC/homelab/us-west-2/apps/alpha/argocd/stack.hcl",
                    "IaC/homelab/us-west-2/apps/alpha/.terragrunt-cache/generated/stack.hcl"):
        path = check.ROOT / ignored
        path.parent.mkdir(parents=True)
        path.write_text('inputs = { spec = { sources = [' + source + '] } }')
    assert [item for item in check.chart_sources() if item["chart"] == "example"] == expected
    alpha = check.ROOT / "IaC/homelab/us-west-2/apps/alpha/stack.hcl"
    alpha.write_text(alpha.read_text().replace('"2.0.0"', '"2.1.0"'))
    assert expected[0] not in check.chart_sources()
    assert {**expected[0], "targetRevision": "2.1.0"} in check.chart_sources()
    assert expected[1] in check.chart_sources()
    valid = alpha.read_text()
    for field, value in (("repoURL", "https://charts.example.invalid"), ("chart", "example"),
                         ("targetRevision", "2.1.0")):
        alpha.write_text(valid.replace(f'"{value}"', f"local.hidden_{field}"))
        try:
            check.chart_sources()
        except SystemExit as error:
            assert "IaC/homelab/us-west-2/apps/alpha/stack.hcl" in str(error)
            assert "literal repoURL, chart and targetRevision" in str(error)
        else:
            raise AssertionError(f"A nonliteral split-stack {field} passed")
    check.ROOT = original_root

digest = "sha256:" + "a" * 64
assert check.proxy_digest("harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38@" + digest) == digest
assert check.proxy_digest("harbor.stinkyboi.com/proxy-ghcr/org/racing/image@" + digest) == digest
assert check.proxy_digest("harbor.stinkyboi.com/proxy-quay/prometheus/prometheus@" + digest) == digest
for invalid_proxy_reference in (
    "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38",
    "harbor.stinkyboi.com/proxy-dockerhub/busybox@" + digest,
    "harbor.stinkyboi.com/proxy-unknown/org/image@" + digest,
    "harbor.stinkyboi.com/mirror/docker.io/library/busybox@" + digest,
    "harbor.stinkyboi.com/proxy-ghcr/../org/image@" + digest,
    "harbor.stinkyboi.com/proxy-ghcr/org/image@" + digest[:-1],
):
    assert check.proxy_digest(invalid_proxy_reference) is None, invalid_proxy_reference
pilot = f"harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage:v2.8.0@{digest}"
reviewed = {f"ghcr.io/gethomepage/homepage@{digest}"}
assert check.approved_proxy_reference(check.PROXY_PILOT, pilot, reviewed)
assert not check.approved_proxy_reference(check.PROXY_PILOT, pilot.replace("proxy-ghcr", "proxy-quay"), reviewed)
assert not check.approved_proxy_reference(check.PROXY_PILOT, pilot[:-1] + "b", reviewed)
assert not check.approved_proxy_reference("clusters/homelab/apps/harbor/values.yaml", pilot, reviewed)
fleet = "clusters/homelab/apps/other/deployment.yaml"
assert not check.approved_proxy_reference(fleet, pilot, reviewed)
assert check.approved_proxy_reference(fleet, pilot, reviewed, {fleet})
assert not check.approved_proxy_reference(fleet, pilot[:-1] + "b", reviewed, {fleet})
with tempfile.TemporaryDirectory() as directory:
    original_root = check.ROOT
    try:
        check.ROOT = Path(directory)
        route = check.ROOT / fleet
        route.parent.mkdir(parents=True)
        route.touch()
        enrollment = check.ROOT / check.FLEET_ROUTES
        enrollment.parent.mkdir(parents=True)
        enrollment.write_text(json.dumps([fleet]))
        try:
            check.enrolled_fleet_paths()
        except SystemExit as error:
            assert "protected pilot evidence" in str(error)
        else:
            raise AssertionError("Fleet enrollment passed without a promotion")
        (check.ROOT / check.PILOT_EVIDENCE).touch()
        assert check.enrolled_fleet_paths() == {fleet}
    finally:
        check.ROOT = original_root
assert check.normalize("busybox") == "docker.io/library/busybox:latest"
assert check.normalize("index.docker.io/busybox:1.38@" + digest) == "docker.io/library/busybox@" + digest
assert check.normalize("localhost:5000/example:v1") == "localhost:5000/example:v1"
assert check.normalize("tailscale/tailscale:v1") == "docker.io/tailscale/tailscale:v1"
inventory_spec = importlib.util.spec_from_file_location("inventory", Path(__file__).parents[1] / "harbor-image-inventory.py")
inventory = importlib.util.module_from_spec(inventory_spec)
inventory_spec.loader.exec_module(inventory)
assert inventory.runtime_references([{"helm": {"values": "image:\n  repository: docker.io/example\n  tag: latest"}}]) == set()
assert inventory.runtime_references([{"helm": {"values": "image: docker.io/example:latest\ntag: ignored"}}]) == {"docker.io/example:latest"}
documents = [{"initContainers": [{"image": "busybox:1.38@" + digest}],
              "operator": {"image": {"registry": "quay.io", "repository": "example/operator",
                                     "tag": "v1", "digest": digest}},
              "acmesolver": {"image": {"digest": digest}},
              "helm": {"values": "helperImage:\n  tag: v1@" + digest},
              "gateway": {"image": "auto"}}]
images, digests = check.declared_images(documents)
assert images == {"busybox:1.38@" + digest, "quay.io/example/operator:v1@" + digest}
assert digests == {digest}
# Before its consumer lands, the Mastodon scope still requires all four tags.
with tempfile.TemporaryDirectory() as directory:
    root, catalog_path = check.ROOT, check.CATALOG
    check.ROOT = Path(directory)
    check.CATALOG = check.ROOT / "mastodon-full.json"
    sources = [prefix + digest for prefix in (
        "ghcr.io/mastodon/mastodon:v4.7.3@",
        "ghcr.io/mastodon/mastodon-streaming:v4.7.3@",
        "docker.io/library/postgres:18-bookworm@",
        "docker.io/library/redis:7.4.11-alpine@",
    )]
    check.CATALOG.write_text(json.dumps({"images": [{"source": source} for source in sources]}))
    assert check.declared_mastodon_images() == set(sources)
    check.CATALOG.write_text(json.dumps({"images": [{"source": source} for source in sources[:-1]]}))
    try:
        check.declared_mastodon_images()
        raise AssertionError("Incomplete Mastodon prerequisite passed")
    except RuntimeError:
        pass
    check.ROOT, check.CATALOG = root, catalog_path

with tempfile.TemporaryDirectory() as directory:
    check.ROOT = Path(directory)
    check.CATALOG = check.ROOT / "images.json"
    check.FLEET_CATALOG = check.ROOT / "fleet-images.json"
    check.BAZARR_CATALOG = check.ROOT / "bazarr-images.json"
    check.MASTODON_CATALOG = check.ROOT / "mastodon-images.json"
    check.CHAINGUARD_CATALOG = check.ROOT / "chainguard-images.json"
    check.DNS_CATALOG = check.ROOT / "dns-images.json"
    check.LITELLM_CATALOG = check.ROOT / "litellm-images.json"
    check.PROMETHEUS_CATALOG = check.ROOT / "prometheus-images.json"
    check.HARBOR_RUNTIME_CATALOG = check.ROOT / "harbor-runtime-images.json"
    runtime_images = json.loads((original_root / "scripts/config/harbor-runtime-images.json").read_text())["images"]
    check.HARBOR_RUNTIME_CATALOG.write_text(json.dumps({"images": runtime_images}))
    check.CHAINGUARD_CATALOG.write_text(json.dumps({"images": []}))
    check.CHARTS = check.ROOT / "charts.json"
    base_catalog = {"images": [
        {"source": "docker.io/library/busybox:1.38@" + digest},
        {"source": "quay.io/example/operator@" + digest}]}
    dns_source = "codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"
    litellm_source = "ghcr.io/berriai/litellm-database@sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8"
    prometheus_source = "quay.io/prometheus/prometheus:v3.11.3-distroless@sha256:cff72a3f49918f41c4b5c8a6174dd8433036bebf7878120da538b3720ba3fa0d"
    catalog = {"images": [*base_catalog["images"], *runtime_images, {"source": dns_source},
                          {"source": litellm_source}, {"source": prometheus_source}]}
    bootstrap = check.ROOT / check.ARGOCD_BOOTSTRAP
    bootstrap.parent.mkdir(parents=True)
    bootstrap.write_text('global = {\n  # Preserve the chart pin.\n  image = { tag = "v3.4.14" }\n}')
    argocd_source = {"source": "quay.io/argoproj/argocd:v3.4.14@" + digest}
    check.CATALOG.write_text(json.dumps(catalog))
    check.FLEET_CATALOG.write_text(json.dumps(base_catalog))
    check.BAZARR_CATALOG.write_text(json.dumps(base_catalog))
    check.MASTODON_CATALOG.write_text(json.dumps(base_catalog))
    check.DNS_CATALOG.write_text(json.dumps({"images": [{"source": dns_source}]}))
    check.LITELLM_CATALOG.write_text(json.dumps({"images": [{"source": litellm_source}]}))
    check.PROMETHEUS_CATALOG.write_text(json.dumps({"images": [{"source": prometheus_source}]}))
    check.declared_mastodon_images = lambda: images
    check.rendered_fleet_images = lambda: images
    check.declared_bazarr_images = lambda: images
    check.CHARTS.write_text("[]")
    mirrors = {registry: {"endpoints": [f"https://harbor.stinkyboi.com/v2/mirror/{registry}"],
                          "overridePath": True, "skipFallback": True}
               for registry in ("docker.io", "quay.io", "codeberg.org", "ghcr.io")}
    mirror_patch = {"machine": {"registries": {"mirrors": mirrors}}}
    check.yaml_documents = lambda paths: (
        [mirror_patch] if paths and paths[0].name == "harbor-mirrors.yaml" else documents)
    check.chart_sources = list
    try:
        check.check()
    except SystemExit as error:
        assert "missing digest-pinned Harbor source for quay.io/argoproj/argocd:v3.4.14" in str(error)
    else:
        raise AssertionError("Unmirrored Argo CD bootstrap tag passed")
    catalog["images"].append(argocd_source)
    check.CATALOG.write_text(json.dumps(catalog))
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    ecr_values = check.ROOT / check.HARBOR_VALUES
    ecr_values.parent.mkdir(parents=True)
    ecr_image = {"repository": "716182248480.dkr.ecr.us-west-2.amazonaws.com/homelab-harbor-core",
                 "tag": "homelab-" + "a" * 40 + "-1234-1@sha256:" + "e" * 64}
    ecr_document = {"core": {"image": ecr_image}}
    ecr_values.write_text(json.dumps(ecr_document))
    documents.append(ecr_document)
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    reference = f"{ecr_image['repository']}:{ecr_image['tag']}"
    ecr_values.write_text(json.dumps({**ecr_document, "helper": {"image": reference}}))
    assert check.runtime_unmirrored([ecr_values], set(), set(), set(), set()) == [check.normalize(reference)]
    ecr_values.write_text(json.dumps(ecr_document))
    other_values = ecr_values.parent / "other-values.yaml"
    other_values.write_text(json.dumps(ecr_document))
    assert check.runtime_unmirrored([ecr_values, other_values], set(), set(), set(), set()) == [check.normalize(reference)]
    ecr_values.write_text(json.dumps({"core": {"image": {**ecr_image, "tag": "latest"}}}))
    assert check.runtime_unmirrored([ecr_values], set(), set(), set(), set()) == [ecr_image["repository"] + ":latest"]
    check.CATALOG.write_text(json.dumps({"images": [*catalog["images"], {"source": reference}]}))
    try:
        check.check()
    except SystemExit as error:
        assert "cannot enter the public mirror catalog" in str(error)
    else:
        raise AssertionError("Private Harbor Core image passed public mirror catalog validation")
    check.CATALOG.write_text(json.dumps(catalog))
    documents.pop()
    ecr_values.unlink()
    other_values.unlink()
    check.DNS_CATALOG.write_text(json.dumps({"images": [{"source": dns_source.replace("0b556", "0b557")}]}))
    try:
        check.check()
    except SystemExit as error:
        assert "DNS mirror scope missing required image" in str(error)
        assert "DNS mirror scope source absent from full catalog" in str(error)
    else:
        raise AssertionError("Unreviewed DNS publication scope passed")
    check.DNS_CATALOG.write_text(json.dumps({"images": [{"source": dns_source}]}))
    check.LITELLM_CATALOG.write_text(json.dumps({"images": [{"source": litellm_source.replace("2791e", "2791f")}]}))
    try:
        check.check()
    except SystemExit as error:
        assert "LiteLLM mirror scope missing required image" in str(error)
        assert "LiteLLM mirror scope source absent from full catalog" in str(error)
    else:
        raise AssertionError("Unreviewed LiteLLM publication scope passed")
    check.LITELLM_CATALOG.write_text(json.dumps({"images": [{"source": litellm_source}]}))
    check.PROMETHEUS_CATALOG.write_text(json.dumps({"images": [{"source": prometheus_source.replace("cff72", "cff73") }]}))
    try:
        check.check()
    except SystemExit as error:
        assert "Prometheus mirror scope missing required image" in str(error)
        assert "Prometheus mirror scope source absent from full catalog" in str(error)
    else:
        raise AssertionError("Unreviewed Prometheus publication scope passed")
    check.PROMETHEUS_CATALOG.write_text(json.dumps({"images": [{"source": prometheus_source}]}))
    original_image = documents[0]["initContainers"][0]["image"]
    documents[0]["initContainers"][0]["image"] = "busybox:1.38"
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/mirror/docker.io/library/busybox:1.38@" + digest)
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/mirror/docker.io/library/busybox@" + digest)
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/mirror/docker.io/busybox:1.38@" + digest)
    try:
        check.check()
    except SystemExit as error:
        assert "Unmirrored declared image: harbor.stinkyboi.com/mirror/" in str(error)
    else:
        raise AssertionError("Unpublished Docker Hub shorthand mirror path passed")
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/mirror/docker.io/library/busybox:1.38")
    try:
        check.check()
    except SystemExit as error:
        assert "Unmirrored declared image: harbor.stinkyboi.com/mirror/" in str(error)
    else:
        raise AssertionError("Digestless Harbor mirror tag passed")
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/mirror/docker.io/library/unreviewed:1@" + digest)
    try:
        check.check()
    except SystemExit as error:
        assert "Unmirrored declared image: harbor.stinkyboi.com/mirror/" in str(error)
    else:
        raise AssertionError("Internal image with unreviewed source repository passed")
    documents[0]["initContainers"][0]["image"] = (
        "harbor.stinkyboi.com/homelab/private-tool:latest")
    with contextlib.redirect_stdout(io.StringIO()):
        check.check()
    documents[0]["initContainers"][0]["image"] = original_image
    check.MASTODON_CATALOG.write_text(json.dumps({"images": catalog["images"][:1]}))
    try:
        check.check()
        raise AssertionError("Mastodon scope missing a required image passed")
    except SystemExit as error:
        assert "Mastodon mirror scope missing required image: " in str(error)
    check.MASTODON_CATALOG.write_text(json.dumps({"images": [*catalog["images"],
        {"source": "docker.io/library/busybox@sha256:" + "b" * 64}]}))
    try:
        check.check()
        raise AssertionError("Mastodon scope included an unused/unreviewed image")
    except SystemExit as error:
        assert "Mastodon mirror scope has unused image: " in str(error)
        assert "Mastodon mirror scope source absent from full catalog: " in str(error)
    check.MASTODON_CATALOG.write_text(json.dumps(catalog))
    mirror_patch["machine"]["registries"]["config"] = {}
    try:
        check.check()
    except SystemExit as error:
        assert "Talos Harbor mirror patch must not contain registry authentication" in str(error)
    else:
        raise AssertionError("committed Talos registry config passed")
    mirror_patch["machine"]["registries"].pop("config")
    check.FLEET_CATALOG.write_text(json.dumps({"images": catalog["images"][:1]}))
    try:
        check.check()
    except SystemExit as error:
        assert "Fleet mirror scope missing required image: quay.io/example/operator@" in str(error)
    else:
        raise AssertionError("Fleet scope missing a rendered image passed")
    extra = {"source": "docker.io/library/busybox@sha256:" + "b" * 64}
    expanded = {"images": [*catalog["images"], extra]}
    check.CATALOG.write_text(json.dumps(expanded))
    check.FLEET_CATALOG.write_text(json.dumps(expanded))
    try:
        check.check()
    except SystemExit as error:
        assert "Fleet mirror scope has unused image: " + extra["source"] in str(error)
    else:
        raise AssertionError("Fleet scope extra catalog digest passed")
    check.CATALOG.write_text(json.dumps(catalog))
    try:
        check.check()
    except SystemExit as error:
        assert "Fleet mirror scope source absent from full catalog: " + extra["source"] in str(error)
    else:
        raise AssertionError("Fleet scope source absent from the full catalog passed")
    check.FLEET_CATALOG.write_text(json.dumps(catalog))
    check.BAZARR_CATALOG.write_text(json.dumps({"images": catalog["images"][:1]}))
    try:
        check.check()
    except SystemExit as error:
        assert "Bazarr mirror scope missing required image: quay.io/example/operator@" in str(error)
    else:
        raise AssertionError("Bazarr scope missing a rendered image passed")
    extra = {"source": "docker.io/library/busybox@sha256:" + "b" * 64}
    expanded = {"images": [*catalog["images"], extra]}
    check.CATALOG.write_text(json.dumps(expanded))
    check.BAZARR_CATALOG.write_text(json.dumps(expanded))
    try:
        check.check()
    except SystemExit as error:
        assert "Bazarr mirror scope has unused image: " + extra["source"] in str(error)
    else:
        raise AssertionError("Bazarr scope extra catalog digest passed")
    check.CATALOG.write_text(json.dumps(catalog))
    try:
        check.check()
    except SystemExit as error:
        assert "Bazarr mirror scope source absent from full catalog: " + extra["source"] in str(error)
    else:
        raise AssertionError("Bazarr scope source absent from the full catalog passed")
    check.BAZARR_CATALOG.write_text(json.dumps(catalog))
    unreviewed = {"source": "cgr.dev/chainguard/python:latest@sha256:" + "c" * 64}
    check.CHAINGUARD_CATALOG.write_text(json.dumps({"images": [unreviewed]}))
    try:
        check.check()
    except SystemExit as error:
        assert "Chainguard mirror scope source absent from full catalog" in str(error)
    else:
        raise AssertionError("Unreviewed Chainguard publication scope passed")
    check.CHAINGUARD_CATALOG.write_text(json.dumps({"images": []}))
    documents[0]["initContainers"][0]["image"] = "busybox:missing"
    try:
        check.check()
    except SystemExit as error:
        assert "Unmirrored declared image: docker.io/library/busybox:missing" in str(error)
    else:
        raise AssertionError("missing image passed")
    documents.clear()
    check.CATALOG.write_text(json.dumps({"images": [
        {"source": "docker.io/library/busybox@" + digest},
        {"source": "quay.io/example/operator@" + digest},
        {"source": "mcr.microsoft.com/example/tool@" + digest}]}))
    try:
        check.check()
    except SystemExit as error:
        assert "Talos mirror endpoints must cover exactly" in str(error)
    else:
        raise AssertionError("unmirrored registry passed")
    mirrors["mcr.microsoft.com"] = {
        "endpoints": ["https://harbor.stinkyboi.com/v2/mirror/mcr.microsoft.com"],
        "overridePath": True, "skipFallback": True,
    }
    check.chart_sources = lambda: [{"chart": "new-version"}]
    try:
        check.check()
    except SystemExit as error:
        assert "Chart sources changed" in str(error)
    else:
        raise AssertionError("unreviewed chart version passed")

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    original_automation = check.AUTOMATION
    original_state = check.AUTOMATION_STATE
    original_renovate = check.RENOVATE
    check.AUTOMATION = root / "image-automation.json"
    check.AUTOMATION_STATE = root / "image-automation-state.json"
    check.RENOVATE = root / "renovate.json"
    config = {"images": [{"image_id": "pilot", "destination": "harbor.stinkyboi.com/homelab/pilot:latest"}],
              "consumers": [{"image_id": "pilot", "automation_status": "enrolled"}]}
    check.AUTOMATION.write_text(json.dumps(config))
    check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {}}))
    assert check.receipt_errors()
    check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {"pilot": {
        "destination_ref": "harbor.stinkyboi.com/homelab/pilot:latest", "consumer_access": True}}}))
    assert check.receipt_errors() == []
    check.RENOVATE.write_text(json.dumps({"packageRules": [{
        "matchPackageNames": ["harbor.stinkyboi.com/homelab/pilot"],
        "enabled": False}]}))
    assert check.ownership_errors() == []
    check.RENOVATE.write_text(json.dumps({"packageRules": []}))
    assert check.ownership_errors()
    check.AUTOMATION = original_automation
    check.AUTOMATION_STATE = original_state
    check.RENOVATE = original_renovate

# A config-bound direct-digest native receipt remains untrusted until protected
# workflow evidence has an explicit importer.
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    original_root = check.ROOT
    original_automation = check.AUTOMATION
    original_state = check.AUTOMATION_STATE
    original_yaml_documents = check.yaml_documents
    try:
        check.ROOT = root
        check.AUTOMATION = root / "image-automation.json"
        check.AUTOMATION_STATE = root / "image-automation-state.json"
        target = root / "clusters/homelab/apps/curl-workload/values.yaml"
        target.parent.mkdir(parents=True)
        target.write_text("image: fixture\n")
        other = root / "clusters/homelab/apps/other/values.yaml"
        other.parent.mkdir(parents=True)
        unrelated_native = f'harbor.stinkyboi.com/homelab/chainguard/python@sha256:{"a" * 64}'
        other.write_text(f'image: {unrelated_native}\n')
        check.yaml_documents = real_yaml_documents
        assert check.native_references_by_path([target, other]) == {
            "/clusters/homelab/apps/other/values.yaml": {unrelated_native}
        }
        other.write_text(f'image:\n  registry: harbor.stinkyboi.com\n'
                         f'  repository: homelab/chainguard/python\n  digest: sha256:{"a" * 64}\n')
        assert check.native_references_by_path([other]) == {
            "/clusters/homelab/apps/other/values.yaml": {unrelated_native}
        }
        other.write_text(f'images:\n- name: cgr.dev/chainguard/python\n'
                         f'  newName: harbor.stinkyboi.com/homelab/chainguard/python\n'
                         f'  digest: sha256:{"a" * 64}\n')
        assert check.native_references_by_path([other]) == {
            "/clusters/homelab/apps/other/values.yaml": {unrelated_native}
        }
        for name, content in (("deployment.yml", f"image: {unrelated_native}\n"),
                              ("deployment.json", json.dumps({"image": unrelated_native}))):
            resource = other.with_name(name)
            resource.write_text(content)
            assert resource in check.manifest_paths()
            assert check.native_references_by_path([resource]) == {
                f"/clusters/homelab/apps/other/{name}": {unrelated_native}
            }
        for name, content in (("kustomization.yaml", "patches:\n- patch: |-\n    - op: replace\n"
                               f"      path: /spec/template/spec/containers/0/image\n      value: {unrelated_native}\n"),
                              ("image-patch.json", json.dumps([{
                                  "op": "replace", "path": "/spec/template/spec/containers/0/image",
                                  "value": unrelated_native
                              }]))):
            resource = other.with_name(name)
            resource.write_text(content)
            assert check.native_references_by_path([resource]) == {
                f"/clusters/homelab/apps/other/{name}": {unrelated_native}
            }
            unpinned = unrelated_native.split("@", 1)[0] + ":latest"
            resource.write_text(content.replace(unrelated_native, unpinned))
            assert check.native_references_by_path([resource]) == {
                f"/clusters/homelab/apps/other/{name}": {unpinned}
            }
        replacement = other.with_name("kustomization.yaml")
        replacement.write_text(
            "configMapGenerator:\n- name: runtime\n  literals:\n"
            f"  - RUNTIME_IMAGE={unrelated_native}\n"
            "replacements:\n- source:\n    kind: ConfigMap\n"
            "    name: runtime\n    fieldPath: data.RUNTIME_IMAGE\n"
            "  targets:\n  - select:\n      kind: Deployment\n"
            "    fieldPaths:\n    - spec.template.spec.containers.0.image\n"
        )
        assert check.native_references_by_path([replacement]) == {
            "/clusters/homelab/apps/other/kustomization.yaml": {unrelated_native}
        }
        check.yaml_documents = original_yaml_documents
        config = json.loads(original_automation.read_text())
        consumer = {
            "consumer_id": "curl-fixture",
            "application_id": "curl-workload",
            "image_id": "chainguard-curl",
            "target": "/" + target.relative_to(root).as_posix(),
            "automation_status": "enrolled",
            "migration_status": "migrated",
            "owner": "argocd",
        }
        config["consumers"].append(consumer)
        check.AUTOMATION.write_text(json.dumps(config))
        plan = next(item for item in check.native_receipt_plans(config).values()
                    if item["image_id"] == "chainguard-curl")
        receipt = {
            "schema_version": 2,
            "kind": "native-chainguard-v2",
            "repository_sha": "a" * 40,
            "config_digest": plan["config_digest"],
            "image_id": plan["image_id"],
            "source_ref": plan["source_ref"],
            "source_digest": plan["source_digest"],
            "destination_ref": plan["destination_ref"],
            "destination_digest": plan["source_digest"],
            "platforms": {"linux/amd64": "sha256:" + "a" * 64,
                          "linux/arm64": "sha256:" + "b" * 64},
            "sbom_coverage": {platform: {"manifest_digest": "sha256:" + "d" * 64,
                              "document_digest": "sha256:" + "e" * 64, "package_count": 1}
                              for platform in ("linux/amd64", "linux/arm64")},
            "scan_status": {"linux/amd64": "Success", "linux/arm64": "Success"},
            "consumer_access": True,
        }
        def container_fragment(image):
            return [{"cr": {"spec": {"deployment": {
                "additional_pod_init_containers_yaml": f"- name: wait\n  image: {image}\n"
            }}}}]

        declared = container_fragment(plan["destination_ref"])
        check.yaml_documents = lambda paths: declared
        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {
            "chainguard-curl": {"destination_ref": plan["destination_ref"], "consumer_access": True}
        }}))
        assert check.receipt_errors()

        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {"chainguard-curl": receipt}}))
        assert check.receipt_errors()
        declared[:] = container_fragment(f'{plan["destination_repository"]}@sha256:{"0" * 64}')
        assert check.receipt_errors()
        declared[:] = container_fragment(f'{plan["destination_repository"]}@{receipt["destination_digest"]}')
        assert check.receipt_errors() == [
            "Native Chainguard consumer requires protected workflow evidence: chainguard-curl"
        ]

        provenance = {
            "repository": "Stuhlmuller/homelab",
            "workflow_path": ".github/workflows/harbor-native-chainguard-receipt.yml",
            "workflow_id": 1,
            "run_id": 2,
            "artifact_id": 3,
            "artifact_sha256": "sha256:" + "c" * 64,
        }
        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {"chainguard-curl": {
            "receipt": receipt, "provenance": provenance,
        }}}))
        assert check.receipt_errors() == []
        exact_native = f'{plan["destination_repository"]}@{receipt["destination_digest"]}'
        target_path = consumer["target"]
        assert check.receipt_errors({target_path: {exact_native}}) == []
        assert check.receipt_errors({"/clusters/homelab/apps/other/values.yaml": {exact_native}}) == [
            f"Declared native Chainguard reference lacks migrated consumer: /clusters/homelab/apps/other/values.yaml: {exact_native}"
        ]
        rogue_native = f'{plan["destination_repository"]}@sha256:{"0" * 64}'
        assert check.receipt_errors({target_path: {rogue_native}}) == [
            f"Declared native Chainguard reference lacks migrated consumer: {target_path}: {rogue_native}",
            f"Declared native Chainguard reference lacks verified receipt: {target_path}: {rogue_native}",
        ]
        unpinned_native = plan["destination_repository"] + ":latest"
        assert check.receipt_errors({target_path: {unpinned_native}})
        assert rogue_native in check.embedded_yaml_images(container_fragment(rogue_native))

        consumer["automation_status"] = "not-enrolled"
        consumer["migration_status"] = "candidate"
        check.AUTOMATION.write_text(json.dumps(config))
        assert check.receipt_errors() == [
            "Native Chainguard reference lacks migrated status: curl-fixture"
        ]
        consumer["migration_status"] = "migrated"
        check.AUTOMATION.write_text(json.dumps(config))

        declared.extend(container_fragment(plan["destination_ref"]))
        assert check.receipt_errors()
        declared[:] = container_fragment(f'{plan["destination_repository"]}@{receipt["destination_digest"]}')

        provenance["artifact_id"] = "invalid"
        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {"chainguard-curl": {
            "receipt": receipt, "provenance": provenance,
        }}}))
        assert check.receipt_errors()
        provenance["artifact_id"] = 3

        consumer["automation_status"] = "not-enrolled"
        consumer["migration_status"] = "migrated"
        check.AUTOMATION.write_text(json.dumps(config))
        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {}}))
        assert check.receipt_errors() == [
            "Native Chainguard consumer requires protected workflow evidence: chainguard-curl"
        ]
        check.AUTOMATION_STATE.write_text(json.dumps({"receipts": {"chainguard-curl": {
            "receipt": receipt, "provenance": provenance,
        }}}))
        assert check.receipt_errors() == []

        target.unlink()
        assert check.receipt_errors()
    finally:
        check.ROOT = original_root
        check.AUTOMATION = original_automation
        check.AUTOMATION_STATE = original_state
        check.yaml_documents = original_yaml_documents
print("Harbor image coverage regression check passed")
