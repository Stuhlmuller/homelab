#!/usr/bin/env python3
"""Check cache staging and the dedicated NFS capacity-drill boundary."""

from pathlib import Path
import json
import re
import subprocess

root = Path(__file__).resolve().parents[2]
app = root / "clusters/homelab/apps/renovate"
platform = root / "clusters/homelab/platform/storage"
pv = (platform / "renovate-cache-pv.yaml").read_text()
pvc = (app / "dedicated-cache-pvc.yaml").read_text()
assert pv.count("kind: PersistentVolume\n") == 1
assert "kind: PersistentVolumeClaim" not in pv
assert pvc.count("kind: PersistentVolumeClaim\n") == 1
assert "kind: PersistentVolume\n" not in pvc
assert "name: renovate-cache-dedicated" in pv and "name: renovate-cache-dedicated" in pvc
assert "path: /renovate-cache" in pv and "server: 10.1.0.2" in pv
assert "volumeName: renovate-cache-dedicated" in pvc
assert "renovate-cache-pv.yaml" not in (platform / "kustomization.yaml").read_text()
assert "dedicated-cache-pvc.yaml" not in (app / "kustomization.yaml").read_text()
base = (app / "cache-capacity-drill-base.yaml").read_text()
fill = (app / "cache-capacity-drill-fill.yaml").read_text()
restore = (app / "cache-capacity-drill-restore.yaml").read_text()
source_line = next(line.strip() for line in base.splitlines()
                   if line.strip().startswith("source=$(awk "))
program = source_line.split("awk '", 1)[1].split("' /proc/self/mountinfo", 1)[0]


def parsed(mountinfo, awk_program=program):
    result = subprocess.run(["awk", awk_program], input=mountinfo, text=True,
                            capture_output=True, check=True)
    return result.stdout.strip()


prefix = "125 96 0:45 / /cache rw,relatime - "
assert parsed(prefix + "nfs 10.1.0.2:/renovate-cache rw,vers=3\n") == (
    "nfs 10.1.0.2:/renovate-cache")
for wrong in (
    prefix + "nfs 10.1.0.2:/homelab rw,vers=3\n",
    prefix + "nfs4 10.1.0.2:/renovate-cache rw,vers=4\n",
    "125 96 0:45 / /other rw,relatime - nfs 10.1.0.2:/renovate-cache rw,vers=3\n",
    2 * (prefix + "nfs 10.1.0.2:/renovate-cache rw,vers=3\n"),
):
    assert parsed(wrong) != "nfs 10.1.0.2:/renovate-cache"

probe = (app / "dedicated-cache-claim-probe.yaml").read_text()
probe_program = re.search(r"source=\$\(\n\s*awk '(.*?)' /proc/self/mountinfo",
                          probe, re.DOTALL).group(1)
assert parsed(prefix + "nfs 10.1.0.2:/renovate-cache ro,vers=3\n", probe_program) == (
    "nfs 10.1.0.2:/renovate-cache")
for wrong in (
    prefix + "nfs 10.1.0.2:/homelab ro,vers=3\n",
    prefix + "nfs4 10.1.0.2:/renovate-cache ro,vers=4\n",
    2 * (prefix + "nfs 10.1.0.2:/renovate-cache ro,vers=3\n"),
):
    assert parsed(wrong, probe_program) != "nfs 10.1.0.2:/renovate-cache"
assert probe.count("kind: Job") == 1 and probe.count("kind: NetworkPolicy") == 1
assert "  suspend: true" in probe and "automountServiceAccountToken: false" in probe
assert probe.count("readOnly: true") == 2 and "*,ro,*" in probe
assert "16777216" in probe and "25165824" in probe
assert "dedicated-cache-claim-probe.yaml" not in (app / "kustomization.yaml").read_text()

assert re.search(r'\[ "\$source" = \'nfs 10\.1\.0\.2:/renovate-cache\' \]', base)
assert "16777216" in base and "25165824" in base
assert base.count("kind: ConfigMap") == 1
assert base.count("kind: NetworkPolicy") == 1
assert "kind: Job" not in base
for name, manifest in (("fill", fill), ("restore", restore)):
    assert manifest.count("kind: Job") == 1
    assert f"name: renovate-cache-capacity-{name}" in manifest
    assert "  suspend: true" in manifest
    assert "claimName: renovate-cache-dedicated" in manifest
    assert "configMap: {name: renovate-cache-capacity-drill}" in manifest
    assert f"/drill/drill.sh, {name}]" in manifest
kustomization = (app / "kustomization.yaml").read_text()
for name in ("base", "fill", "restore"):
    assert f"cache-capacity-drill-{name}.yaml" not in kustomization
print("Dedicated NFS mount identity guard passed")


def render(directory):
    manifests = subprocess.check_output(["kubectl", "kustomize", str(directory)])
    return json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=manifests))


def check_portable_claim_exclusive_use():
    resources = render(app)
    claims = {item["metadata"]["name"]: item for item in resources
              if item["kind"] == "PersistentVolumeClaim"}
    assert set(claims) == {"renovate-cache", "renovate-cache-local", "renovate-cache-nfs41"}
    assert claims["renovate-cache"]["spec"]["storageClassName"] == "nfs-default"
    assert claims["renovate-cache-local"]["spec"]["volumeName"] == "renovate-cache-local"

    staged = claims["renovate-cache-nfs41"]
    assert staged["metadata"]["namespace"] == "automation"
    assert staged["metadata"]["annotations"]["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false"
    assert staged["spec"] == {
        "accessModes": ["ReadWriteOnce"],
        "resources": {"requests": {"storage": "20Gi"}},
        "storageClassName": "qnap-nfs41-retain",
    }

    cron, = [item for item in resources if item["kind"] == "CronJob"
             and item["metadata"]["name"] == "renovate"]
    assert cron["spec"]["concurrencyPolicy"] == "Forbid"
    pod = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    assert not any(k in pod for k in ("initContainers", "nodeName"))
    assert pod["nodeSelector"] == {"homelab.stuhlmuller.dev/renovate-capacity": "verified"}
    assert set(pod["affinity"]) == {"podAntiAffinity"}
    assert pod["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    assert cron["spec"]["jobTemplate"]["spec"]["podReplacementPolicy"] == "Failed"
    cache, = [volume for volume in pod["volumes"] if volume["name"] == "cache"]
    assert cache["persistentVolumeClaim"] == {"claimName": "renovate-cache-nfs41"}

    def mounts_portable_claim(value):
        if isinstance(value, dict):
            claim = value.get("persistentVolumeClaim", {})
            return claim.get("claimName") == "renovate-cache-nfs41" or any(
                mounts_portable_claim(item) for item in value.values())
        return isinstance(value, list) and any(mounts_portable_claim(item) for item in value)

    labels = cron["spec"]["jobTemplate"]["spec"]["template"]["metadata"]["labels"]
    assert labels["app.kubernetes.io/name"] == pod["serviceAccountName"] == "renovate"
    assert labels["app.kubernetes.io/component"] == "primary"
    assert labels["app.kubernetes.io/part-of"] == "homelab-automation"
    assert pod["automountServiceAccountToken"] is False
    assert pod["securityContext"]["runAsUser"] == 12021
    runner, = pod["containers"]
    assert runner["name"] == "renovate"
    mount, = [m for m in runner["volumeMounts"] if m["name"] == "cache"]
    assert mount == {"name": "cache", "mountPath": "/cache/renovate"}

    storage = render(platform)
    check_cache_admission(storage)
    assert [item for item in resources + storage if mounts_portable_claim(item)] == [cron]
    assert sum(mounts_portable_claim(v) for v in pod["volumes"]) == 1
    assert runner["command"] == ["/usr/bin/flock", "--exclusive", "--nonblock", "--no-fork",
                                  "/cache/renovate/.runner.lock"]
    assert runner["args"] == ["/usr/local/sbin/renovate-entrypoint.sh", "renovate"]
    classes = {item["metadata"]["name"]: item for item in storage if item["kind"] == "StorageClass"}
    nfs41 = classes["qnap-nfs41-retain"]
    assert nfs41["provisioner"] == "k8s-sigs.io/qnap-nfs"
    assert nfs41["reclaimPolicy"] == "Retain" and nfs41["volumeBindingMode"] == "Immediate"
    assert nfs41["mountOptions"] == ["nfsvers=4.1", "hard", "local_lock=none"]
    assert not any(item["kind"] == "PersistentVolume" and item["spec"].get("claimRef", {}).get("name")
                   in {"renovate-cache-dedicated", "renovate-cache-nfs41"} for item in storage)


def check_cache_admission(storage):
    kind = "ValidatingAdmissionPolicy"
    scope = {"matchLabels": {"kubernetes.io/metadata.name": "automation"}}
    for resource, controller, parent, path in (
        ("jobs", "cronjob", "CronJob", "object.spec.template.spec.volumes"),
        ("pods", "job", "Job", "object.spec.volumes"),
    ):
        name = f"renovate-cache-{resource}"
        policy, binding = [
            next(obj for obj in storage if obj["kind"] == k and obj["metadata"]["name"] == name)
            for k in (kind, kind + "Binding")
        ]
        assert binding["spec"] == {"policyName": name, "validationActions": ["Deny", "Audit"]}
        assert policy["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] == "-1"
        spec = policy["spec"]
        assert spec["failurePolicy"] == "Fail"
        rules = [{"apiGroups": ["batch" if resource == "jobs" else ""], "apiVersions": ["v1"],
                  "operations": ["CREATE"], "resources": [resource]}]
        if resource == "pods":
            rules.append({"apiGroups": [""], "apiVersions": ["v1"], "operations": ["UPDATE"],
                          "resources": ["pods/ephemeralcontainers"]})
        assert spec["matchConstraints"] == {"namespaceSelector": scope, "resourceRules": rules}
        condition, = spec["matchConditions"]
        assert " ".join(condition["expression"].split()) == (
            f"has({path}) && {path}.exists(v, has(v.persistentVolumeClaim) && "
            "v.persistentVolumeClaim.claimName == 'renovate-cache-nfs41')")
        origin, *checks = [v["expression"] for v in spec["validations"]]
        assert f"request.userInfo.username == 'system:serviceaccount:kube-system:{controller}-controller'" in origin
        assert f"o.kind == '{parent}'" in origin and "o.controller" in origin
        assert "matches('^renovate-[0-9]+$')" in origin
        if resource == "jobs":
            assert "o.name == 'renovate'" in origin
            assert "object.spec.parallelism == 1 && object.spec.completions == 1" in checks[0]
        else:
            assert "request.operation == 'CREATE'" in origin
            assert "object.metadata.labels['batch.kubernetes.io/controller-uid'] == o.uid" in origin
            assert "object.metadata.labels['batch.kubernetes.io/job-name'] == o.name" in origin
            identity, mount = checks
            for check in ("serviceAccountName == 'renovate'", "!object.spec.automountServiceAccountToken",
                          "runAsUser == 12021", "size(object.spec.containers) == 1",
                          "size(object.spec.initContainers) == 0", "size(object.spec.ephemeralContainers) == 0"):
                assert check in identity
            assert "v.name == 'cache'" in mount and "m.mountPath == '/cache/renovate'" in mount
            assert "!has(m.subPath) && !has(m.subPathExpr)" in mount


check_portable_claim_exclusive_use()
print("Exclusive NFSv4.1 cache runner passed")
