"""Render one disposable, cross-node test of the dedicated QNAP export."""

import argparse
import json
import re
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "clusters/homelab/platform/storage/qnap-pvc-canary.yaml"
NODES = ("zimaboard-0", "zimaboard-1", "zimaboard-2", "acer")


def render(run, writer, reader):
    if not re.fullmatch("[0-9a-f]{16}", run):
        raise ValueError("Use a fresh 16-digit lowercase hex run ID")
    if writer == reader or not {writer, reader} <= set(NODES):
        raise ValueError("Select two distinct Talos nodes")
    name = "qnap-sync-test-" + run
    path = "/homelab-sync/" + name
    meta = {"name": name, "namespace": "storage"}
    modes = ["ReadWriteMany"]
    size = {"storage": "1Mi"}
    volume = {
        "apiVersion": "v1", "kind": "PersistentVolume", "metadata": {"name": name},
        "spec": {
            "capacity": size, "accessModes": modes, "persistentVolumeReclaimPolicy": "Retain",
            "claimRef": meta, "storageClassName": "",
            "mountOptions": ["nfsvers=4.1", "hard", "local_lock=none"],
            "nfs": {"server": "10.1.0.2", "path": path},
        },
    }
    claim = {
        "apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": meta,
        "spec": {"accessModes": modes, "storageClassName": "", "volumeName": name,
                 "resources": {"requests": size}},
    }
    docs = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", str(SOURCE)], timeout=10))
    items = [volume, claim]
    for role, node in (("writer", writer), ("reader", reader)):
        job, = [x for x in docs if x["metadata"]["name"] == "qnap-pvc-canary-" + role]
        template = job["spec"]["jobTemplate"]["spec"]["template"]
        spec = template["spec"]
        spec["nodeSelector"] = {"kubernetes.io/hostname": node}
        spec["activeDeadlineSeconds"] = 600
        spec["enableServiceLinks"] = False
        probe, = [v["persistentVolumeClaim"] for v in spec["volumes"] if "persistentVolumeClaim" in v]
        probe["claimName"] = name
        container, = spec["containers"]
        # Mount only. The operator checks the effective kernel export for
        # both clients before starting the existing probe via kubectl exec.
        container["command"] = ["sleep", "540"]
        template["metadata"].update(namespace="storage", name=name + "-" + role)
        items.append({"apiVersion": "v1", "kind": "Pod", **template})
    return {"apiVersion": "v1", "kind": "List", "items": items}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("writer", choices=NODES)
    parser.add_argument("reader", choices=NODES)
    args = parser.parse_args()
    print(json.dumps(render(args.run, args.writer, args.reader)))
