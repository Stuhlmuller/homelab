"""Exercise the actual enrollment HCL and pinned controller chart contract."""
import argparse
import copy
import json
import re
import runpy
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "IaC/terragrunt-catalog/modules/argocd-application-kubernetes"


def fixture(kind="helm", multi=False):
    source = {"repoURL": "https://example.invalid/repo", "targetRevision": "main", "path": "clusters/homelab/apps/fixture", kind: {}}
    spec = {"sources": [source, {"repoURL": "https://example.invalid/repo", "targetRevision": "main", "ref": "values"}]} if multi else {"source": source}
    target = {"helm": {"name": "image.repository", "tag": "image.tag"}} if kind == "helm" else {"kustomize": {"name": "registry.example/app"}}
    return {"manifest": {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "metadata": {"name": "fixture", "namespace": "argocd"}, "spec": spec},
            "image_update": {"images": [{"alias": "app", "image_name": "registry.example/app:stable", "source_paths": ["clusters/homelab/apps/fixture/values.yaml"], **target}]}}


def helm_with_companion_fixture():
    values = fixture()
    source = values["manifest"]["spec"].pop("source")
    companion = {"repoURL": "https://github.com/Stuhlmuller/homelab", "targetRevision": "main", "path": source["path"]}
    source.update(repoURL="https://helm.example.invalid", path=".", chart="fixture", targetRevision="1.2.3")
    source["helm"]["valueFiles"] = ["$values/clusters/homelab/apps/fixture/values.yaml"]
    values["manifest"]["spec"]["sources"] = [source, {
        **companion, "path": ".", "ref": "values", "directory": {"include": ".argocd-values-ref-placeholder.yaml"},
    }, companion]
    return values


def evaluate(scratch, values, expected_computed=None):
    (scratch / "terraform.tfvars.json").write_text(json.dumps(values))
    result = subprocess.run(["tofu", "plan", "-input=false", "-no-color", "-out=fixture.tfplan"], cwd=scratch,
                            text=True, capture_output=True, timeout=30, check=False)
    if result.returncode or result.stderr.strip():
        return None, result.stderr + result.stdout
    shown = subprocess.run(["tofu", "show", "-json", "fixture.tfplan"], cwd=scratch,
                           text=True, capture_output=True, timeout=30, check=True)
    planned = json.loads(shown.stdout)["planned_values"]["outputs"]
    expected_application = copy.deepcopy(values["manifest"])
    sources = expected_application["spec"].get("sources", [])
    if len(sources) == 3 and "directory" in sources[1]:
        sources[1]["directory"]["jsonnet"] = {}
    assert planned["application"]["value"] == expected_application
    source = values["manifest"]["spec"].get("source")
    prefix = "spec.source" if source else "spec.sources[0]"
    source = source or values["manifest"]["spec"]["sources"][0]
    image_path = prefix + (".helm.parameters" if "helm" in source else ".kustomize.images")
    computed = planned["computed_fields"]["value"]
    assert image_path in computed
    assert all(path in {"metadata.annotations", "metadata.labels", "spec.destination.name", image_path}
               or re.fullmatch(r"spec\.sources\[\d+\]\.path", path) for path in computed), computed
    if expected_computed is not None:
        assert computed == expected_computed, computed
    return planned["manifest"]["value"], ""


def ghcr_reader_reference(namespace):
    return f"pullsecret:{namespace}/harbor-proxy-ghcr-pull"


def dockerhub_reader_reference(namespace):
    return f"pullsecret:{namespace}/harbor-proxy-dockerhub-pull"


def signed_channel_settings(namespace):
    return {
        "commonUpdateSettings": {
            "updateStrategy": "digest", "pullSecret": f"pullsecret:{namespace}/harbor-homelab-pull",
        },
        "imagesVerification": {
            "enabled": True, "cosignKey": {"secretName": "harbor-image-verifier", "key": "cosign.pub"},
        },
    }


def hcl_cases(harbor_values=None, compass_values=None, adguard_values=None, openwiki_values=None):
    source = (MODULE / "main.tf").read_text()
    blocks = re.findall(r"(?ms)^locals \{.*?^\}", source)
    assert blocks, "module must expose its actual native CR locals"
    with tempfile.TemporaryDirectory(prefix="image-updater-hcl-") as directory:
        scratch = Path(directory)
        precondition = re.search(r"(?ms)^    precondition \{.*?^    \}", source).group(0)
        output = 'output "manifest" {\n  value = local.image_updater_manifest\n' + precondition + '\n}\n' + 'output "computed_fields" { value = local.computed_field_defaults }\n'
        output += 'output "application" { value = local.application_manifest }\n'
        (scratch / "main.tf").write_text('variable "manifest"' + (MODULE / "variables.tf").read_text().split('variable "manifest"', 1)[1] + "\n" + "\n".join(blocks) + "\n" + output)
        outputs = []
        if harbor_values is not None:
            outputs.append(harbor_core_case(scratch, harbor_values))
        if compass_values is not None:
            outputs.append(compass_enrollment_case(scratch, compass_values))
        if adguard_values is not None:
            outputs.append(proxy_deployment_case(scratch, adguard_values, "adguard", "automation",
                                                  "adguard", "adguard/adguardhome"))
        if openwiki_values is not None:
            outputs.append(proxy_deployment_case(scratch, openwiki_values, "openwiki", "openwiki",
                                                  "nginx", "library/nginx"))
        for kind in ("helm", "kustomize"):
            for multi in (False, True):
                values = fixture(kind, multi)
                actual, error = evaluate(scratch, values)
                assert not error, error
                assert actual["spec"]["writeBackConfig"] == {"method": "argocd"}
                assert actual["spec"]["commonUpdateSettings"] == {"updateStrategy": "digest", "ignoreTags": []}
                ref = actual["spec"]["applicationRefs"][0]
                assert ref["namePattern"] == "fixture" and ref["useAnnotations"] is False
                assert ref["images"][0]["imageName"] == "registry.example/app:stable"
                assert ref["images"][0]["manifestTargets"] == {kind: values["image_update"]["images"][0][kind]}
                assert "commonUpdateSettings" not in ref["images"][0]
                outputs.append(actual)
                same, error = evaluate(scratch, values)
                assert not error and same == actual
                values["image_update"]["images"][0]["image_name"] = "registry.example/app:next"
                changed, error = evaluate(scratch, values)
                assert not error and changed["spec"]["applicationRefs"][0]["images"][0]["imageName"].endswith(":next")
                values["image_update"]["paused"] = True
                paused, error = evaluate(scratch, values)
                assert not error and paused["spec"]["commonUpdateSettings"]["ignoreTags"] == ["*"]
                outputs.append(paused)
        # A chart with a values ref must own the exact referenced values file.
        values = fixture("helm", True)
        chart = values["manifest"]["spec"]["sources"][0]
        chart["path"] = "."
        chart["helm"]["valueFiles"] = ["$values/clusters/homelab/apps/fixture/values.yaml"]
        actual, error = evaluate(scratch, values)
        assert not error, error
        outputs.append(actual)
        values["image_update"]["images"][0]["helm"] = {"spec": "container.image"}
        actual, error = evaluate(scratch, values)
        assert not error, error
        assert actual["spec"]["applicationRefs"][0]["images"][0]["manifestTargets"] == {"helm": {"spec": "container.image"}}
        outputs.append(actual)
        values = helm_with_companion_fixture()
        actual, error = evaluate(scratch, values, [
            "metadata.annotations", "metadata.labels", "spec.destination.name",
            "spec.sources[0].path", "spec.sources[1].path", "spec.sources[0].helm.parameters",
        ])
        assert not error, error
        assert actual["spec"]["writeBackConfig"] == {"method": "argocd"}
        outputs.append(actual)
        for project in ("proxy-ghcr", "proxy-quay", "proxy-dockerhub"):
            values = fixture("kustomize")
            image = values["image_update"]["images"][0]
            image["image_name"] = f"harbor.stinkyboi.com/{project}/org/image:latest"
            image["use_proxy_reader"] = True
            if project == "proxy-ghcr":
                image["pull_secret_name"] = "untrusted-reader-name"
            actual, error = evaluate(scratch, values)
            assert not error, error
            image_config = actual["spec"]["applicationRefs"][0]["images"][0]
            assert image_config["commonUpdateSettings"]["updateStrategy"] == "digest"
            access, separator, target = image_config["commonUpdateSettings"]["pullSecret"].partition(":")
            namespace = values["manifest"]["metadata"]["namespace"]
            secret_name = f"harbor-{project}-pull"
            assert access == "pullsecret" and separator and target == f"{namespace}/{secret_name}"
            assert "forceUpdate" not in image_config["commonUpdateSettings"]
            outputs.append(actual)
        values = fixture("helm")
        image = values["image_update"]["images"][0]
        image.update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/org/image:latest",
            use_proxy_reader=True,
            force_update=True,
            helm={"spec": "container.image"},
        )
        actual, error = evaluate(scratch, values)
        assert not error, error
        image_config = actual["spec"]["applicationRefs"][0]["images"][0]
        assert image_config["manifestTargets"] == {"helm": {"spec": "container.image"}}
        expected_pull_secret = ghcr_reader_reference(actual["metadata"]["namespace"])
        assert image_config["commonUpdateSettings"] == {
            "updateStrategy": "digest",
            "pullSecret": expected_pull_secret,
            "forceUpdate": True,
        }
        outputs.append(actual)
        image["force_update"] = False
        unchanged, error = evaluate(scratch, values)
        assert not error, error
        assert unchanged["spec"]["applicationRefs"][0]["images"][0]["commonUpdateSettings"] == {
            "updateStrategy": "digest",
            "pullSecret": expected_pull_secret,
        }
        outputs.append(unchanged)
        values = fixture()
        owned = values["image_update"]["images"][0]
        owned["image_name"] = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
        actual, error = evaluate(scratch, values)
        assert not error, error
        image = actual["spec"]["applicationRefs"][0]["images"][0]
        for field, expected in signed_channel_settings(actual["metadata"]["namespace"]).items():
            assert image[field] == expected
        outputs.append(actual)
        for unrelated in ("harbor.stinkyboi.com/homelab-extra", "harbor.stinkyboi.com.example/homelab"):
            owned["image_name"] = unrelated + "/fixture:stable"
            actual, error = evaluate(scratch, values)
            assert not error, error
            image = actual["spec"]["applicationRefs"][0]["images"][0]
            assert "commonUpdateSettings" not in image and "imagesVerification" not in image
        negatives = []
        def bad(label, mutate):
            values = fixture()
            mutate(values)
            negatives.append((label, values))
        for invalid in ("app:latest", "app:homelab-123", "../mirror/app:stable", "app/:stable"):
            bad("invalid owned channel", lambda x, invalid=invalid: x["image_update"]["images"][0].update(
                image_name="harbor.stinkyboi.com/homelab/" + invalid))
        bad("empty images", lambda x: x["image_update"].update(images=[]))
        bad("duplicate alias", lambda x: x["image_update"]["images"].append(copy.deepcopy(x["image_update"]["images"][0])))
        bad("digest", lambda x: x["image_update"]["images"][0].update(image_name="registry.example/app:stable@sha256:" + "a" * 64))
        bad("missing tag", lambda x: x["image_update"]["images"][0].update(image_name="registry.example/app"))
        bad("wildcard app", lambda x: x["manifest"]["metadata"].update(name="*"))
        bad("traversal", lambda x: x["image_update"]["images"][0].update(source_paths=["clusters/homelab/../secret.yaml"]))
        bad("glob", lambda x: x["image_update"]["images"][0].update(source_paths=["clusters/homelab/apps/*/values.yaml"]))
        bad("absolute path", lambda x: x["image_update"]["images"][0].update(source_paths=["/tmp/values.yaml"]))
        bad("outside sources", lambda x: x["image_update"]["images"][0].update(source_paths=["clusters/homelab/apps/other/values.yaml"]))
        bad("nonimage parameter", lambda x: x["manifest"]["spec"]["source"]["helm"].update(parameters=[{"name": "replicas", "value": "2"}]))
        bad("wrong renderer", lambda x: x["manifest"]["spec"]["source"].update(kustomize={}))
        bad("two source forms", lambda x: x["manifest"]["spec"].update(sources=[x["manifest"]["spec"]["source"]]))
        bad("plugin", lambda x: x["manifest"]["spec"]["source"].update(plugin={}))
        bad("second renderer", lambda x: x["manifest"]["spec"].update(source=None, sources=[{"helm": {}}, {"helm": {}, "ref": "values"}]))
        bad("partial override ownership", lambda x: x["manifest"]["spec"]["source"]["helm"].update(parameters=[{"name": "image.tag", "value": "stable"}, {"name": "otherImage.tag", "value": "old"}]))
        bad("duplicate parameter target", lambda x: x["image_update"]["images"].append({**copy.deepcopy(x["image_update"]["images"][0]), "alias": "second"}))
        bad("empty Helm overrides", lambda x: x["manifest"]["spec"]["source"]["helm"].update(parameters=[]))
        bad("seeded Helm overrides", lambda x: x["manifest"]["spec"]["source"]["helm"].update(parameters=[{"name": "image.tag", "value": "stable"}]))
        bad("force update without proxy reader", lambda x: x["image_update"]["images"][0].update(force_update=True))
        bad("force update with Helm name/tag", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/org/image:latest",
            use_proxy_reader=True,
            force_update=True))
        bad("force update type", lambda x: x["image_update"]["images"][0].update(force_update="true"))
        bad("active and handoff", lambda x: x.update(image_update_handoff={**x["image_update"], "paused": True}))
        bad("non-proxy Harbor reader", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/mirror/gethomepage/homepage:latest",
            use_proxy_reader=True))
        bad("adjacent Harbor project name", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcrish/gethomepage/homepage:latest",
            use_proxy_reader=True))
        bad("non-Harbor reader", lambda x: x["image_update"]["images"][0].update(
            image_name="registry.example/app:stable",
            use_proxy_reader=True))
        bad("spoofed Harbor host", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com.evil/proxy-ghcr/org/image:latest",
            use_proxy_reader=True))
        bad("repository traversal", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/org/../image:latest",
            use_proxy_reader=True))
        bad("dot path component", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-quay/org/./image:latest",
            use_proxy_reader=True))
        bad("empty repository component", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-dockerhub/org//image:latest",
            use_proxy_reader=True))
        bad("uppercase repository component", lambda x: x["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/Org/image:latest",
            use_proxy_reader=True))
        for seeded in ([], ["registry.example/app:stable"]):
            values = fixture("kustomize")
            values["manifest"]["spec"]["source"]["kustomize"]["images"] = seeded
            negatives.append(("configured Kustomize override", values))
        values = fixture("kustomize")
        values["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/org/image:latest",
            use_proxy_reader=True,
            force_update=True)
        negatives.append(("force update with Kustomize target", values))
        for label, mutate in (
            ("reordered companion", lambda src: src.insert(0, src.pop(2))),
            ("missing companion", lambda src: src.pop()),
            ("extra source", lambda src: src.append(copy.deepcopy(src[2]))),
            ("secondary chart", lambda src: src[2].update(chart="other")),
            ("secondary Helm", lambda src: src[2].update(helm={})),
            ("secondary Kustomize", lambda src: src[2].update(kustomize={})),
            ("secondary plugin", lambda src: src[2].update(plugin={})),
            ("duplicate reference", lambda src: src[2].update(ref="values")),
            ("companion repository mismatch", lambda src: src[2].update(repoURL="https://example.invalid/other")),
            ("companion revision mismatch", lambda src: src[2].update(targetRevision="other")),
            ("unrelated companion", lambda src: src[2].update(path="clusters/homelab/apps/other")),
            ("missing values directory", lambda src: src[1].pop("directory")),
            ("missing values path", lambda src: src[1].pop("path")),
            ("overbroad values directory", lambda src: src[1]["directory"].update(recurse=True)),
            ("non-placeholder glob", lambda src: src[1]["directory"].update(include="*.yaml")),
            ("unbound values reference", lambda src: src[1].update(ref="other")),
            ("duplicate value files", lambda src: src[0]["helm"]["valueFiles"].extend(src[0]["helm"]["valueFiles"][:])),
            ("preconfigured parameters", lambda src: src[0]["helm"].update(parameters=[])),
        ):
            values = helm_with_companion_fixture()
            mutate(values["manifest"]["spec"]["sources"])
            negatives.append((label, values))
        values = helm_with_companion_fixture()
        values["image_update"]["images"][0]["source_paths"] = ["clusters/homelab/apps/fixture/deployment.yaml"]
        negatives.append(("companion source path takeover", values))
        for label, values in negatives:
            actual, error = evaluate(scratch, values)
            assert error and actual is None, f"accepted invalid enrollment: {label}"
        # Feed the real module payloads through the same guard as protected apply.
        native = runpy.run_path(str(ROOT / "scripts/ci/argocd-registration-plan-check.py"))["native"]
        for payload in outputs:
            assert native(payload) == payload["metadata"]["name"]
            paused = copy.deepcopy(payload)
            paused["spec"]["commonUpdateSettings"]["ignoreTags"] = ["*"]
            assert native(paused, paused=True) == payload["metadata"]["name"]
        print(f"Image Updater: 5 native HCL source forms, transitions, and {len(negatives)} invalid enrollments passed")
        return outputs


def proxy_reader_secret_cases():
    path = ROOT / "clusters/homelab/apps/argocd-image-updater"
    rendered = subprocess.run(["kubectl", "kustomize", str(path)], text=True,
                              capture_output=True, check=True, timeout=30).stdout
    objects = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    secrets = [item for item in objects if item["kind"] == "ExternalSecret"]
    projects = ("proxy-dockerhub", "proxy-ghcr", "proxy-quay", "homelab")
    assert len(secrets) == len(projects) + 1
    controller_secrets = [item for item in secrets if item["metadata"]["namespace"] == "argocd"]
    assert len(controller_secrets) == len(projects)
    for project in projects:
        name = f"harbor-{project}-pull"
        resource = next(item for item in controller_secrets if item["metadata"]["name"] == name)
        assert resource["metadata"]["namespace"] == "argocd"
        assert resource["metadata"]["annotations"][
            "homelab.stuhlmuller.dev/generated-secret-revision"] == "v1"
        spec = resource["spec"]
        assert spec["refreshPolicy"] == "OnChange"
        assert spec["secretStoreRef"] == {"kind": "ClusterSecretStore", "name": "aws-ssm"}
        assert "dataFrom" not in spec
        assert spec["data"] == [{"secretKey": "password", "remoteRef": {
            "key": "/homelab/harbor/robot-pull-password" if project == "homelab" else f"/homelab/harbor/{project}-pull-password",
            "conversionStrategy": "Default", "decodingStrategy": "None", "metadataPolicy": "None",
        }}]
        target = spec["target"]
        assert target["name"] == name
        assert target["creationPolicy"] == "Owner"
        assert target["deletionPolicy"] == "Retain"
        assert target["template"] == {
            "engineVersion": "v2", "type": "kubernetes.io/dockerconfigjson",
            "data": {".dockerconfigjson": (
                '{"auths":{"harbor.stinkyboi.com/' + project + '":{"username":"robot$' + project
                + '+pull","password":{{ .password | toJson }},"auth":"{{ printf "robot$' + project
                + '+pull:%s" .password | b64enc }}"}}}')},
        }
    kubelet_secret = next(item for item in secrets if item["metadata"]["namespace"] == "automation")
    assert kubelet_secret["metadata"]["name"] == "harbor-proxy-dockerhub-pull"
    assert kubelet_secret["metadata"]["annotations"] == {
        "argocd.argoproj.io/sync-wave": "-5",
        "homelab.stuhlmuller.dev/generated-secret-revision": "v1",
    }
    assert kubelet_secret["spec"]["refreshPolicy"] == "OnChange"
    assert kubelet_secret["spec"]["secretStoreRef"] == {"kind": "ClusterSecretStore", "name": "aws-ssm"}
    assert kubelet_secret["spec"]["data"] == [{"secretKey": "password", "remoteRef": {
        "key": "/homelab/harbor/proxy-dockerhub-pull-password",
        "conversionStrategy": "Default", "decodingStrategy": "None", "metadataPolicy": "None",
    }}]
    assert kubelet_secret["spec"]["target"]["name"] == "harbor-proxy-dockerhub-pull"
    assert kubelet_secret["spec"]["target"]["creationPolicy"] == "Owner"
    assert kubelet_secret["spec"]["target"]["deletionPolicy"] == "Retain"
    assert kubelet_secret["spec"]["target"]["template"]["type"] == "kubernetes.io/dockerconfigjson"
    assert "proxy-dockerhub" in kubelet_secret["spec"]["target"]["template"]["data"][".dockerconfigjson"]
    # Pre-materialize the exact existing project reader independently of any
    # ProxyGroup/operator rollout. No workload or ServiceAccount is introduced.
    tailscale = json.loads(subprocess.run(
        ["yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/tailscale/harbor-pull-secret.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    expected = copy.deepcopy(kubelet_secret)
    expected["metadata"]["namespace"] = "tailscale"
    assert tailscale == expected
    rendered_tailscale = subprocess.run(
        ["kubectl", "kustomize", str(ROOT / "clusters/homelab/apps/tailscale")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout
    projected = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered_tailscale,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    assert [item for item in projected if item["kind"] == "ExternalSecret"
            and item["metadata"]["name"] == "harbor-proxy-dockerhub-pull"] == [tailscale]
    public_tunnel = json.loads(subprocess.run(
        ["yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/public-tunnel/harbor-pull-secret.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    expected = copy.deepcopy(kubelet_secret)
    expected["metadata"]["namespace"] = "public-tunnel"
    assert public_tunnel == expected
    rendered_public_tunnel = subprocess.run(
        ["kubectl", "kustomize", str(ROOT / "clusters/homelab/apps/public-tunnel")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout
    projected = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered_public_tunnel,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    assert [item for item in projected if item["kind"] == "ExternalSecret"
            and item["metadata"]["name"] == "harbor-proxy-dockerhub-pull"] == [public_tunnel]
    store = json.loads(subprocess.run(
        ["yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/external-secrets/cluster-secret-store.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    assert {"argocd", "automation", "monitoring", "tailscale"} <= set(store["spec"]["conditions"][0]["namespaces"])
    homepage = json.loads(subprocess.run(
        ["yq", "-o=json", ".", str(ROOT / "clusters/homelab/apps/homepage/harbor-pull-secret.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    assert homepage["metadata"]["namespace"] == "monitoring"
    assert homepage["spec"]["data"] == [{"secretKey": "password", "remoteRef": {
        "key": "/homelab/harbor/proxy-ghcr-pull-password",
        "conversionStrategy": "Default", "decodingStrategy": "None", "metadataPolicy": "None",
    }}]
    print("Harbor reader ExternalSecrets: scoped controller, automation, Tailscale, public-tunnel and Homepage projections passed")


def canary_cases():
    path = ROOT / "clusters/homelab/apps/argocd-image-updater"
    kustomization = json.loads(subprocess.run(
        ["yq", "-o=json", ".", str(path / "kustomization.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    replacement = kustomization["replacements"][0]
    assert replacement["source"] == {
        "kind": "ExternalSecret", "name": "harbor-proxy-dockerhub-pull",
        "namespace": "argocd", "fieldPath": "spec.target.name",
    }
    target = replacement["targets"][0]
    assert target["select"] == {"kind": "ImageUpdater", "name": "image-updater-canary"}
    assert target["fieldPaths"] == [
        "spec.applicationRefs.0.images.0.commonUpdateSettings.pullSecret",
    ]
    assert target["options"] == {"delimiter": "/", "index": 1}

    source_manifest = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", str(path / "canary-enrollment.yaml")],
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    source_updater = next(item for item in source_manifest if item["kind"] == "ImageUpdater")
    source_image = source_updater["spec"]["applicationRefs"][0]["images"][0]
    assert source_image["commonUpdateSettings"]["pullSecret"] == "pullsecret:argocd/x"

    rendered = subprocess.run(["kubectl", "kustomize", str(path)], text=True,
                              capture_output=True, check=True, timeout=30).stdout
    objects = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    appset = next(item for item in objects if item["kind"] == "ApplicationSet"
                  and item["metadata"]["name"] == "image-updater-canary")
    template = appset["spec"]["template"]["spec"]
    assert appset["spec"]["ignoreApplicationDifferences"] == [{
        "jsonPointers": ["/spec/source/helm/parameters"]}]
    assert template["syncPolicy"] == {"automated": {"prune": True, "selfHeal": True}}
    assert template["source"]["path"] == "clusters/homelab/apps/argocd-image-updater/canary"
    assert template["source"]["helm"] == {"releaseName": "image-updater-canary"}
    assert "kustomize" not in template["source"]

    updater = next(item for item in objects if item["kind"] == "ImageUpdater"
                   and item["metadata"]["name"] == "image-updater-canary")
    spec = updater["spec"]
    assert spec["writeBackConfig"] == {"method": "argocd"}
    assert len(spec["applicationRefs"]) == 1
    ref = spec["applicationRefs"][0]
    assert ref["namePattern"] == "image-updater-canary"
    assert len(ref["images"]) == 1
    image = ref["images"][0]
    assert image["alias"] == "curl"
    assert image["imageName"] == "harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:latest"
    dockerhub_reader = next(item for item in objects if item["kind"] == "ExternalSecret"
                            and item["metadata"]["name"] == "harbor-proxy-dockerhub-pull"
                            and item["metadata"]["namespace"] == "argocd")
    expected_pull_secret = f"pullsecret:argocd/{dockerhub_reader['spec']['target']['name']}"
    assert image["commonUpdateSettings"] == {
        "updateStrategy": "digest", "forceUpdate": True,
        "pullSecret": expected_pull_secret,
    }
    assert image["manifestTargets"] == {"helm": {"spec": "image.ref"}}

    chart = path / "canary"
    bootstrap = subprocess.run(["helm", "template", "image-updater-canary", str(chart),
                                "--namespace", "automation"], text=True,
                               capture_output=True, check=True, timeout=30).stdout
    bootstrap_objects = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=bootstrap,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    bootstrap_objects = [item for item in bootstrap_objects if item is not None]
    assert {item["kind"] for item in bootstrap_objects} == {
        "ServiceAccount", "NetworkPolicy", "PeerAuthentication", "AuthorizationPolicy",
    }
    assert not any(item["kind"] == "Deployment" for item in bootstrap_objects)
    candidate = ("harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:latest@sha256:"
                 + "a" * 64)
    ready = subprocess.run(["helm", "template", "image-updater-canary", str(chart),
                            "--namespace", "automation", "--set-string", "image.ref=" + candidate],
                           text=True, capture_output=True, check=True, timeout=30).stdout
    manifests = json.loads(subprocess.run(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=ready,
        text=True, capture_output=True, check=True, timeout=30,
    ).stdout)
    deployment = next(item for item in manifests if item["kind"] == "Deployment")
    assert deployment["spec"]["replicas"] == 1
    containers = deployment["spec"]["template"]["spec"]["containers"]
    assert len(containers) == 1 and containers[0]["image"] == candidate
    assert all("@sha256:" in container["image"] for container in containers)
    service_account = next(item for item in manifests if item["kind"] == "ServiceAccount")
    assert service_account["imagePullSecrets"] == [{"name": "harbor-proxy-dockerhub-pull"}]
    no_tag = ("harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl@sha256:" + "b" * 64)
    accepted = subprocess.run(["helm", "template", "image-updater-canary", str(chart),
                               "--namespace", "automation", "--set-string", "image.ref=" + no_tag],
                              text=True, capture_output=True, check=True, timeout=30).stdout
    assert no_tag in accepted
    for invalid in (
        "harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:latest",
        "harbor.stinkyboi.com/proxy-ghcr/curlimages/curl:latest@sha256:" + "c" * 64,
        "harbor.stinkyboi.com/proxy-dockerhub/curlimages/other:latest@sha256:" + "d" * 64,
        "harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:stable@sha256:" + "e" * 64,
        "harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:latest@sha256:bad",
    ):
        result = subprocess.run(["helm", "template", "image-updater-canary", str(chart),
                                 "--namespace", "automation", "--set-string", "image.ref=" + invalid],
                                text=True, capture_output=True, timeout=30, check=False)
        assert result.returncode != 0, invalid
    print("Curl canary: exact proxy digest, kubelet pull Secret, and fail-closed bootstrap passed")


def compass_cases():
    chart = ROOT / "clusters/homelab/apps/homepage"
    repo = "harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage"
    digest = "@sha256:" + "a" * 64
    command = ["helm", "template", "compass", str(chart), "--namespace", "monitoring"]

    def render(*args):
        output = subprocess.check_output([*command, *args], timeout=30)
        return json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[select(.kind != null)]", "-"], input=output, timeout=15))

    base = render()
    assert sorted((obj["kind"], obj["metadata"]["name"]) for obj in base) == [
        ("AuthorizationPolicy", "homepage-allow-required-clients"),
        ("CiliumNetworkPolicy", "homepage-isolation"),
        ("ClusterRole", "homepage-discovery"),
        ("ClusterRoleBinding", "homepage-discovery"),
        ("ConfigMap", "homepage-config"),
        ("ExternalSecret", "homepage-harbor-pull"),
        ("NetworkPolicy", "homepage-ingress"),
        ("PeerAuthentication", "homepage-strict-mtls"),
        ("Service", "compass"),
        ("ServiceAccount", "homepage"),
        ("VirtualService", "compass-octelium"),
    ]
    for ref in (repo + digest, repo + ":latest" + digest):
        resources = render("--set-string", "image.ref=" + ref)
        assert [obj for obj in resources if obj["kind"] != "Deployment"] == base
        deployment, = [obj for obj in resources if obj["kind"] == "Deployment"]
        pod = deployment["spec"]["template"]
        assert pod["spec"]["containers"][0]["image"] == repo + digest
        assert pod["metadata"]["labels"]["homelab.stuhlmuller.dev/descheduler"] == "portable"
        assert "descheduler.alpha.kubernetes.io/evict" not in pod["metadata"].get("annotations", {})
        assert not pod["spec"].get("nodeSelector") and not pod["spec"].get("nodeName")
        assert all(set(volume) <= {"name", "configMap", "projected"}
                   for volume in pod["spec"]["volumes"])
        assert pod["spec"]["imagePullSecrets"] == [{"name": "homepage-harbor-pull"}]
        assert re.fullmatch("[a-f0-9]{64}", pod["metadata"]["annotations"]["checksum/config"])
    for ref in (repo + ":latest", repo + digest[:-1], repo + ":dev" + digest,
                repo.replace("proxy-ghcr", "proxy-quay") + digest, repo + "-other" + digest):
        result = subprocess.run([*command, "--set-string", "image.ref=" + ref],
                                text=True, capture_output=True, timeout=30, check=False)
        assert result.returncode and "image.ref must be the digest-pinned Homepage" in result.stderr
    print("Compass: digest-only bootstrap, reader and rejected overrides passed")


def validate_schema(value, schema, path="root"):
    """Validate our small native CR payload against the chart's OpenAPI shape."""
    kind = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int}
    if kind in types:
        assert isinstance(value, types[kind]), (path, kind, value)
    if isinstance(value, dict):
        assert set(schema.get("required", [])) <= value.keys(), path
        properties = schema.get("properties", {})
        for key, child in value.items():
            if key in properties:
                validate_schema(child, properties[key], path + "." + key)
            else:
                assert path == "root.metadata" or schema.get("additionalProperties"), (path, "unknown field", key)
    elif isinstance(value, list):
        assert len(value) >= schema.get("minItems", 0), path
        for child in value:
            validate_schema(child, schema.get("items", {}), path + "[]")
    elif isinstance(value, str) and "pattern" in schema:
        assert re.search(schema["pattern"], value), (path, value)


def chart_cases(rendered, outputs):
    result = subprocess.run(["yq", "eval-all", "-o=json", "[.]", str(rendered)],
                            text=True, capture_output=True, check=True, timeout=30)
    documents = [d for d in json.loads(result.stdout) if d]
    crd = next(d for d in documents if d["kind"] == "CustomResourceDefinition" and d["metadata"]["name"] == "imageupdaters.argocd-image-updater.argoproj.io")
    schema = crd["spec"]["versions"][0]["schema"]["openAPIV3Schema"]
    for output in outputs:
        validate_schema(output, schema)
    config = next(d for d in documents if d["kind"] == "ConfigMap" and d["metadata"]["name"] == "argocd-image-updater-config")
    assert config["data"]["log.level"] == "info"
    assert not set(config["data"]) & {"applicationsAPI", "gitWriteBackMethod", "gitBranch", "updateStrategy", "logLevel", "interval"}
    deployment = next(d for d in documents if d["kind"] == "Deployment")
    service_account = deployment["spec"]["template"]["spec"]["serviceAccountName"]
    roles = [d for d in documents if d["kind"] == "Role" and d["metadata"].get("namespace") == "argocd"]
    role = next(role for role in roles if any(
        "secrets" in rule.get("resources", []) and {"get", "list", "watch"} <= set(rule.get("verbs", []))
        for rule in role.get("rules", [])))
    binding = next(d for d in documents if d["kind"] == "RoleBinding"
                   and d["metadata"].get("namespace") == "argocd"
                   and d["roleRef"].get("kind") == "Role"
                   and d["roleRef"].get("name") == role["metadata"]["name"])
    assert binding["subjects"] == [{"kind": "ServiceAccount", "name": service_account,
                                    "namespace": "argocd"}]
    catalog = json.loads((ROOT / "clusters/homelab/apps/uptime-kuma/monitors.json").read_text())
    monitor = next(m for m in catalog["monitors"] if m["key"] == "argocd-image-updater-workloads")
    assert monitor["workloads"] == [{
        "kind": "deployment",
        "namespace": deployment["metadata"]["namespace"],
        "name": deployment["metadata"]["name"],
    }]
    args = deployment["spec"]["template"]["spec"]["containers"][0]["args"]
    assert "--interval=2m" in args and not any("git-commit-method" in arg for arg in args)
    print("Pinned chart: native CR payload shapes and effective controller arguments/config passed")


def app_inputs(name):
    stack = ROOT / "IaC/homelab/us-west-2/apps" / name
    subprocess.run(["terragrunt", "--log-disable", "stack", "generate"], cwd=stack,
                   text=True, capture_output=True, timeout=60, check=True)
    result = subprocess.run(["terragrunt", "--log-disable", "render", "--json", "--write=false"], cwd=stack / "argocd",
                            capture_output=True, text=True, timeout=60, check=True)
    return json.loads(result.stdout)["inputs"]


def compass_enrollment_case(scratch, inputs):
    manifest = inputs["manifest"]
    source, = manifest["spec"]["sources"]
    assert source["path"] == "clusters/homelab/apps/homepage" and source["helm"] == {"releaseName": "compass"}
    assert manifest["spec"]["destination"]["namespace"] == "monitoring"
    enrollment = inputs["image_update"]
    image = {"alias": "homepage", "image_name": "harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage:latest",
             "source_paths": ["clusters/homelab/apps/homepage/values.yaml"], "use_proxy_reader": True,
             "force_update": True, "helm": {"spec": "image.ref"}}
    assert enrollment["images"] == [image]
    updater, error = evaluate(scratch, inputs, [
        "metadata.annotations", "metadata.labels", "spec.destination.name", "spec.sources[0].helm.parameters",
    ])
    assert not error, error
    assert updater["metadata"] == {"name": "compass", "namespace": "argocd"}
    assert updater["spec"] == {
        "writeBackConfig": {"method": "argocd"},
        "commonUpdateSettings": {"updateStrategy": "digest", "ignoreTags": ["*"] if enrollment["paused"] else []},
        "applicationRefs": [{"namePattern": "compass", "useAnnotations": False, "images": [{
            "alias": "homepage", "imageName": image["image_name"], "manifestTargets": {"helm": {"spec": "image.ref"}},
            "commonUpdateSettings": {"updateStrategy": "digest", "forceUpdate": True,
                                     "pullSecret": ghcr_reader_reference(updater["metadata"]["namespace"])},
        }]}],
    }
    print("Compass: actual Terragrunt render enables forced digest updates for image.ref only")
    return updater


def proxy_deployment_case(scratch, inputs, app, namespace, alias, repository):
    manifest = inputs["manifest"]
    source, = manifest["spec"]["sources"]
    assert source["path"] == f"clusters/homelab/apps/{app}"
    assert source["kustomize"] == {"namespace": manifest["spec"]["destination"]["namespace"]} == {"namespace": namespace}
    assert manifest["spec"]["syncPolicy"]["automated"]["enabled"] is True
    repo = f"harbor.stinkyboi.com/proxy-dockerhub/{repository}"
    # Render the overlay too. A source pin can be hidden by a healthy live override.
    rendered = subprocess.check_output(["kubectl", "kustomize", str(ROOT / source["path"])], timeout=30)
    resources = json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "[.]", "-"], input=rendered, timeout=15))
    deployment, = [item for item in resources if item["kind"] == "Deployment" and item["metadata"]["name"] == app]
    container, = deployment["spec"]["template"]["spec"]["containers"]
    assert container["image"] == repo + ":latest", f"{app}: Git must leave digest ownership to Image Updater"
    updater, error = evaluate(scratch, inputs, [
        "metadata.annotations", "metadata.labels", "spec.destination.name", "spec.sources[0].kustomize.images",
    ])
    assert not error, error
    assert updater["metadata"] == {"name": app, "namespace": "argocd"}
    assert updater["spec"] == {
        "writeBackConfig": {"method": "argocd"},
        "commonUpdateSettings": {"updateStrategy": "digest", "ignoreTags": []},
        "applicationRefs": [{"namePattern": app, "useAnnotations": False, "images": [{
            "alias": alias, "imageName": repo + ":latest", "manifestTargets": {"kustomize": {"name": repo}},
            "commonUpdateSettings": {"updateStrategy": "digest",
                                     "pullSecret": dockerhub_reader_reference(updater["metadata"]["namespace"])},
        }]}],
    }
    print(f"{app}: actual Terragrunt render enables auto-sync and maps only the runtime image")
    return updater


def harbor_core_case(scratch, inputs):
    source_path = "clusters/homelab/apps/harbor/values.yaml"
    source_values = json.loads(subprocess.check_output(["yq", "-o=json", ".core", str(ROOT / source_path)], text=True))
    enrollment = inputs["image_update"]
    assert enrollment["paused"] is False
    assert enrollment["images"] == [{
        "alias": "core", "image_name": "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable",
        "source_paths": [source_path], "helm": {"name": "core.image.repository", "tag": "core.image.tag"},
    }]
    assert source_values["image"]["repository"] + ":" + source_values["image"]["tag"] == enrollment["images"][0]["image_name"]
    assert source_values["serviceAccountName"] == "harbor-core"
    spec = inputs["manifest"]["spec"]
    assert spec["syncPolicy"]["automated"]["enabled"] is True
    assert spec["sources"][1] == {
        "repoURL": spec["sources"][2]["repoURL"], "targetRevision": "main", "ref": "values",
    }
    assert "parameters" not in spec["sources"][0]["helm"]
    updater, error = evaluate(scratch, inputs, [
        "metadata.annotations", "metadata.labels", "spec.destination.name",
        "spec.sources[0].path", "spec.sources[1].path", "spec.sources[0].helm.parameters",
    ])
    assert not error, error
    assert updater["metadata"] == {"name": "harbor", "namespace": "argocd"}
    assert updater["spec"]["writeBackConfig"] == {"method": "argocd"}
    assert updater["spec"]["commonUpdateSettings"] == {
        "updateStrategy": "digest", "ignoreTags": ["*"] if enrollment["paused"] else [],
    }
    assert updater["spec"]["applicationRefs"] == [{
        "namePattern": "harbor", "useAnnotations": False,
        "images": [{
            "alias": "core", "imageName": enrollment["images"][0]["image_name"],
            "manifestTargets": {"helm": enrollment["images"][0]["helm"]},
            **signed_channel_settings(updater["metadata"]["namespace"]),
        }],
    }]
    print("Harbor Core: actual Terragrunt render maps one signed alias to the first Helm source")
    return updater


def unit_cases():
    unit = ROOT / "IaC/terragrunt-catalog/units/live/argocd-app/terragrunt.hcl"
    defaults = {
        "repo_url": "https://example.invalid/repo", "target_revision": "main",
        "source_root": "clusters/homelab/apps",
        "manifest": {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
                     "metadata": {"namespace": "argocd", "labels": {}},
                     "spec": {"project": "homelab", "destination": {"server": "https://kubernetes.default.svc"},
                              "syncPolicy": {"automated": {}, "retry": {"backoff": {}}}}},
    }
    # Exercise the actual shared unit with its real includes. Nothing is applied.
    with tempfile.TemporaryDirectory(prefix=".image-updater-unit-", dir=ROOT / "IaC") as directory:
        scratch = Path(directory) / "fixture" / "argocd"
        scratch.mkdir(parents=True)
        shutil.copyfile(unit, scratch / "terragrunt.hcl")
        for form in ("default", "single", "multi"):
            values = {"defaults": defaults}
            if form != "default":
                values["spec"] = fixture(multi=form == "multi")["manifest"]["spec"]
            for enrolled in (False, True):
                if enrolled:
                    values["image_update"] = fixture()["image_update"]
                else:
                    values.pop("image_update", None)
                (scratch / "terragrunt.values.hcl").write_text("\n".join(f"{key} = {json.dumps(value)}" for key, value in values.items()) + "\n")
                result = subprocess.run(["terragrunt", "render", "--json", "--write=false", "--no-color"],
                                        cwd=scratch, capture_output=True, text=True, timeout=60, check=False)
                assert result.returncode == 0, result.stderr
                rendered = json.loads(result.stdout)
                actual = rendered["inputs"]["manifest"]["spec"]
                assert ("source" in actual) == (form == "single"), actual
                assert ("sources" in actual) == (form != "single"), actual
                if form == "default":
                    assert actual["sources"] == [{"repoURL": defaults["repo_url"], "targetRevision": "main", "path": "clusters/homelab/apps/fixture"}]
                assert Path(rendered["terraform"]["source"]).resolve() == MODULE
                assert ("image_update" in rendered["inputs"]) == enrolled
        # Handoff stays visible to policy, while ordinary registration owns the resource.
        handoff_values = fixture("helm")
        handoff_image = handoff_values["image_update"]["images"][0]
        handoff_image.update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/org/image:latest",
            use_proxy_reader=True,
            force_update=True,
            helm={"spec": "container.image"},
        )
        values = {"defaults": defaults, "spec": handoff_values["manifest"]["spec"],
                  "image_update_handoff": {**handoff_values["image_update"], "paused": True}}
        (scratch / "terragrunt.values.hcl").write_text("\n".join(f"{key} = {json.dumps(value)}" for key, value in values.items()) + "\n")
        result = subprocess.run(["terragrunt", "render", "--json", "--write=false", "--no-color"],
                                cwd=scratch, capture_output=True, text=True, timeout=60, check=True)
        rendered = json.loads(result.stdout)
        assert rendered["terraform"]["source"].endswith("/argocd-application-kubernetes")
        assert rendered["inputs"]["image_update_handoff"]["paused"] is True
        assert "image_update" not in rendered["inputs"]
        enrolled_values = fixture("helm")
        values = {"defaults": defaults, "spec": enrolled_values["manifest"]["spec"],
                  "image_update": enrolled_values["image_update"]}
        values["image_update"]["images"][0].update(
            image_name="harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage:latest",
            use_proxy_reader=True,
            force_update=True,
            helm={"spec": "container.image"})
        (scratch / "terragrunt.values.hcl").write_text("\n".join(f"{key} = {json.dumps(value)}" for key, value in values.items()) + "\n")
        result = subprocess.run(["terragrunt", "render", "--json", "--write=false", "--no-color"],
                                cwd=scratch, capture_output=True, text=True, timeout=60, check=True)
        rendered = json.loads(result.stdout)
        image = rendered["inputs"]["image_update"]["images"][0]
        assert image["use_proxy_reader"] is True
        assert image["force_update"] is True
    print("Shared unit: 8 actual renders preserve default/single/multi forms, paused handoff, and proxy reader metadata")


def handoff_cases():
    variables = (MODULE / "variables.tf").read_text()
    with tempfile.TemporaryDirectory(prefix="image-handoff-") as directory:
        def verify_layout(layout):
            kind, multi = layout
            scratch = Path(directory) / f"{kind}-{multi}"
            scratch.mkdir()
            (scratch / "main.tf").write_text(variables + '\noutput "manifest" { value = var.manifest }\n')
            base = fixture(kind, multi)
            handoff = copy.deepcopy(base["image_update"])
            if kind == "helm":
                handoff_image = handoff["images"][0]
                handoff_image.update(
                    image_name="harbor.stinkyboi.com/proxy-ghcr/org/image:latest",
                    use_proxy_reader=True,
                    force_update=True,
                    helm={"spec": "container.image"},
                )
            values = {"manifest": base["manifest"],
                      "image_update_handoff": {**handoff, "paused": True}}
            for case in ("valid", "unpaused", "configured-empty"):
                current = copy.deepcopy(values)
                if case == "unpaused":
                    current["image_update_handoff"]["paused"] = False
                elif case == "configured-empty":
                    source = current["manifest"]["spec"].get("source") or current["manifest"]["spec"]["sources"][0]
                    source[kind]["parameters" if kind == "helm" else "images"] = []
                (scratch / "terraform.tfvars.json").write_text(json.dumps(current))
                result = subprocess.run(["tofu", "plan", "-input=false", "-no-color"], cwd=scratch,
                                        text=True, capture_output=True, timeout=30, check=False)
                assert (result.returncode == 0) == (case == "valid"), (kind, multi, case, result.stderr)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(verify_layout, product(("helm", "kustomize"), (False, True))))
    print("Default module: 4 valid paused handoffs and 8 unpaused/configured-collection rejections passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rendered-chart", type=Path)
    parser.add_argument("--unit", action="store_true")
    args = parser.parse_args()
    outputs = (hcl_cases(app_inputs("harbor"), app_inputs("compass"), app_inputs("adguard"), app_inputs("openwiki"))
               if args.unit else hcl_cases())
    proxy_reader_secret_cases()
    canary_cases()
    compass_cases()
    if args.unit:
        unit_cases()
        handoff_cases()
    if args.rendered_chart:
        chart_cases(args.rendered_chart, outputs)


if __name__ == "__main__":
    main()
