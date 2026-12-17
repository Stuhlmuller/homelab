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


def check_portable_claim_is_unmounted():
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
    assert pod["nodeSelector"]["kubernetes.io/hostname"] == "acer"
    assert any(container["name"] == "prepare-local-cache" for container in pod["initContainers"])
    cache, = [volume for volume in pod["volumes"] if volume["name"] == "cache"]
    assert cache["persistentVolumeClaim"] == {"claimName": "renovate-cache-local"}

    def mounts_portable_claim(value):
        if isinstance(value, dict):
            claim = value.get("persistentVolumeClaim", {})
            return claim.get("claimName") == "renovate-cache-nfs41" or any(
                mounts_portable_claim(item) for item in value.values())
        return isinstance(value, list) and any(mounts_portable_claim(item) for item in value)

    storage = render(platform)
    assert not mounts_portable_claim(resources + storage)
    classes = {item["metadata"]["name"]: item for item in storage if item["kind"] == "StorageClass"}
    nfs41 = classes["qnap-nfs41-retain"]
    assert nfs41["provisioner"] == "k8s-sigs.io/qnap-nfs"
    assert nfs41["reclaimPolicy"] == "Retain" and nfs41["volumeBindingMode"] == "Immediate"
    assert nfs41["mountOptions"] == ["nfsvers=4.1", "hard", "local_lock=none"]
    assert not any(item["kind"] == "PersistentVolume" and item["spec"].get("claimRef", {}).get("name")
                   in {"renovate-cache-dedicated", "renovate-cache-nfs41"} for item in storage)


check_portable_claim_is_unmounted()
print("Portable NFSv4.1 claim staging passed")
