#!/usr/bin/env python3
"""Check the fixed Talos mirror rollout without credentials or live mutations."""
import contextlib
import copy
import base64
from email.message import Message
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import subprocess
import sys
import unittest
import urllib.parse
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("rollout", ROOT / "scripts/talos-harbor-mirrors.py")
rollout = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rollout)
SHA = "a" * 40
PRIOR_SHA = "b" * 40
MANIFEST = '{"schemaVersion":2}'
DIGEST = hashlib.sha256(MANIFEST.encode()).hexdigest()
MIRRORS = {"docker.io": {"endpoints": ["https://harbor.stinkyboi.com/v2/mirror/docker.io"],
                         "overridePath": True, "skipFallback": True}}
PRIVATE_REGISTRY_HOST = {"ip": "10.96.0.50", "aliases": [rollout.REGISTRY_HOST]}
ORIGINAL = [{"version": "v1alpha1", "machine": {"type": "worker"},
             "cluster": {"secret": "PrivateSecret-do-not-log", "controlPlane": {"endpoint": "https://10.1.0.199:6443"}}},
            {"apiVersion": "v1alpha1", "kind": "UserVolumeConfig", "name": "keep-this-volume"}]
INDEPENDENT_IMAGE = f"123456789012.dkr.ecr.us-west-2.amazonaws.com/bootstrap@sha256:{DIGEST}"
TALOS_BOOT_IMAGES = {
    "pod sandbox": "registry.k8s.io/pause:3.10",
    "kubelet": "ghcr.io/siderolabs/kubelet:v1.34.1",
    "apiServer": "registry.k8s.io/kube-apiserver:v1.34.1",
    "controllerManager": "registry.k8s.io/kube-controller-manager:v1.34.1",
    "scheduler": "registry.k8s.io/kube-scheduler:v1.34.1",
    "etcd": "gcr.io/etcd-development/etcd:v3.6.5",
}


def bootstrap_workload(namespace, selector, image=INDEPENDENT_IMAGE, init_image=None):
    kind, name = selector.split("/")
    kind = {"deployment": "Deployment", "daemonset": "DaemonSet", "statefulset": "StatefulSet", "job": "Job"}[kind]
    pod = {"containers": [{"name": "main", "image": image}]}
    if init_image:
        pod["initContainers"] = [{"name": "init", "image": init_image}]
    return {"apiVersion": "batch/v1" if kind == "Job" else "apps/v1", "kind": kind,
            "metadata": {"name": name, "namespace": namespace}, "spec": {"template": {"spec": pod}}}


def bootstrap_list(items):
    return json.dumps({"apiVersion": "v1", "kind": "List", "items": items})


class OfflineCacheTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.directory = Path(directory)
        self.cache = self.directory / "imagecache"
        self.digest_map = self.directory / "digests.json"
        self.report = self.directory / "acer.json"
        self.worker = self.directory / "worker.json"
        self.worker2 = self.directory / "worker2.json"
        self.worker3 = self.directory / "worker3.json"
        self.reports = [self.report, self.worker, self.worker2, self.worker3]
        self.manifest_type = "application/vnd.oci.image.manifest.v1+json"
        self.index_type = "application/vnd.oci.image.index.v1+json"

    def write(self, path, value):
        raw = value if isinstance(value, bytes) else json.dumps(value, separators=(",", ":")).encode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return raw

    def descriptor(self, raw, media_type):
        return {"digest": "sha256:" + hashlib.sha256(raw).hexdigest(), "size": len(raw), "mediaType": media_type}

    def blob(self, raw, media_type):
        descriptor = self.descriptor(raw, media_type)
        self.write(self.cache / "blob" / descriptor["digest"].replace(":", "-"), raw)
        return descriptor

    def image(self, repository, tag=None, *, indexed=False, architecture="amd64", ambiguous=False):
        raw_layer = b"test layer payload"
        layer = self.blob(raw_layer, "application/vnd.oci.image.layer.v1.tar")
        config = json.dumps({"architecture": architecture, "os": "linux",
                             "rootfs": {"type": "layers", "diff_ids": [layer["digest"]]}}).encode()
        manifest = json.dumps({"schemaVersion": 2, "mediaType": self.manifest_type,
                               "config": self.blob(config, "application/vnd.oci.image.config.v1+json"),
                               "layers": [layer]}).encode()
        descriptor = self.descriptor(manifest, self.manifest_type)
        base = self.cache / "manifests" / repository
        digest_file = base / "digest" / descriptor["digest"].replace(":", "-")
        self.write(digest_file, manifest)
        if indexed:
            child = {**descriptor, "platform": {"os": "linux", "architecture": "amd64"}}
            arm = {"digest": f"sha256:{'f' * 64}", "size": 123, "mediaType": self.manifest_type,
                   "platform": {"os": "linux", "architecture": "arm64"}}
            index = {"schemaVersion": 2, "mediaType": self.index_type,
                     "manifests": [arm, child, child] if ambiguous else [arm, child]}
            manifest = json.dumps(index).encode()
            descriptor = self.descriptor(manifest, self.index_type)
            self.write(base / "digest" / descriptor["digest"].replace(":", "-"), manifest)
        if tag:
            self.write(base / "reference" / tag, manifest)
        return descriptor["digest"], digest_file, self.cache / "blob" / layer["digest"].replace(":", "-")

    def report_for_role(self, role, reference, node):
        owners = [f"{namespace}/{selector}" for namespace, selectors in rollout.BOOTSTRAP_WORKLOADS.items()
                  for selector in selectors]
        owners.extend(f"harbor/{selector}" for selector in rollout.BOOTSTRAP_HOOKS.values())
        images = [{"owner": owner, "slot": "containers/main", "reference": reference} for owner in owners]
        roots = ["kubelet", "pod sandbox"]
        if role == "controlplane":
            roots.extend(("apiServer", "controllerManager", "scheduler", "etcd"))
        images.extend({"owner": f"Talos {root}", "slot": "image", "reference": reference} for root in roots)
        return {"node": node, "machine_type": role,
                "control_plane_endpoint": rollout.expected_control_plane_endpoint(), "images": images}

    def fixture(self, *, architecture="amd64", ambiguous=False):
        digest, selected, layer = self.image("docker.io/library/bootstrap", "latest", indexed=True,
                                             architecture=architecture, ambiguous=ambiguous)
        installer, _, _ = self.image("factory.talos.dev/metal-installer/schematic", "v1.11.3")
        worker, _, _ = self.image("seed.example_5000_/recovery/worker")
        hook, _, _ = self.image("harbor.stinkyboi.com/bootstrap/core", "Recovery")
        installer_ref = "factory.talos.dev/metal-installer/schematic:v1.11.3"
        worker_ref = f"seed.example:5000/recovery/worker@{worker}"
        mapping = {"installer": installer_ref,
                   "images": {"bootstrap": digest, installer_ref: installer, worker_ref: worker,
                              f"harbor.stinkyboi.com/bootstrap/core:Recovery@{hook}": hook}}
        self.write(self.digest_map, mapping)
        self.write(self.report, self.report_for_role("controlplane", "bootstrap", "acer"))
        self.write(self.worker, self.report_for_role("worker", worker_ref, "zimaboard-0"))
        self.write(self.worker2, self.report_for_role("worker", worker_ref, "zimaboard-1"))
        self.write(self.worker3, self.report_for_role("worker", worker_ref, "zimaboard-2"))
        return mapping, selected, layer

    def verify(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            rollout.verify_bootstrap_cache(self.cache, self.reports, self.digest_map)
        return output.getvalue()

    def test_inventory_report_derives_and_checks_node_identity_from_config(self):
        config = {"version": "v1alpha1", "machine": {
            "type": "worker", "network": {"hostname": "zimaboard-1"}},
            "cluster": {"controlPlane": {"endpoint": rollout.expected_control_plane_endpoint()}}}
        with patch.object(rollout, "verify_talos_client"), \
                patch.object(rollout, "run"), patch.object(rollout, "documents", return_value=[config]), \
                patch.object(rollout, "bootstrap_images", return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            rollout.report_bootstrap_inventory(Path("/unused"))
        endpoint = rollout.expected_control_plane_endpoint()
        self.assertEqual(json.loads(output.getvalue()), {
            "node": "zimaboard-1", "machine_type": "worker", "control_plane_endpoint": endpoint, "images": []})
        with patch.object(rollout, "verify_talos_client"), patch.object(rollout, "run"), \
                patch.object(rollout, "documents", return_value=[config]), \
                self.assertRaisesRegex(RuntimeError, "node identity does not match"):
            config["machine"]["network"]["hostname"] = "unrecognized-node"
            rollout.report_bootstrap_inventory(Path("/unused"))
        config["machine"]["network"]["hostname"] = "acer"
        with patch.object(rollout, "verify_talos_client"), patch.object(rollout, "run"), \
                patch.object(rollout, "documents", return_value=[config]), \
                self.assertRaisesRegex(RuntimeError, "node identity does not match"):
            rollout.report_bootstrap_inventory(Path("/unused"))
        config["machine"]["network"]["hostname"] = "zimaboard-1"
        config["cluster"]["controlPlane"]["endpoint"] = "https://192.0.2.1:6443"
        with patch.object(rollout, "verify_talos_client"), patch.object(rollout, "run"), \
                patch.object(rollout, "documents", return_value=[config]), \
                self.assertRaisesRegex(RuntimeError, "unexpected control-plane endpoint"):
            rollout.report_bootstrap_inventory(Path("/unused"))

    def test_controlplane_without_hostname_uses_only_the_source_endpoint_fallback(self):
        endpoint = rollout.expected_control_plane_endpoint()
        config = {"version": "v1alpha1", "machine": {"type": "controlplane"},
                  "cluster": {"controlPlane": {"endpoint": endpoint}}}
        with patch.object(rollout, "verify_talos_client"), patch.object(rollout, "run"), \
                patch.object(rollout, "documents", return_value=[config]), \
                patch.object(rollout, "bootstrap_images", return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            rollout.report_bootstrap_inventory(Path("/unused"))
        self.assertEqual(json.loads(output.getvalue()), {
            "node": "acer", "machine_type": "controlplane", "control_plane_endpoint": endpoint, "images": []})

        cases = (
            ({"type": "worker"}, {"controlPlane": {"endpoint": endpoint}}, "node identity"),
            ({"type": "controlplane", "network": {"hostname": "zimaboard-0"}},
             {"controlPlane": {"endpoint": endpoint}}, "node identity"),
            ({"type": "controlplane"}, {"controlPlane": {"endpoint": "https://192.0.2.1:6443"}},
             "unexpected control-plane endpoint"),
            ({"type": "controlplane", "network": {"hostname": []}},
             {"controlPlane": {"endpoint": endpoint}}, "node identity"),
            ({"type": "controlplane", "network": "malformed"},
             {"controlPlane": {"endpoint": endpoint}}, "invalid network identity"),
        )
        for machine, cluster, error in cases:
            with self.subTest(machine=machine, cluster=cluster), \
                    patch.object(rollout, "verify_talos_client"), patch.object(rollout, "run"), \
                    patch.object(rollout, "documents", return_value=[{
                        "version": "v1alpha1", "machine": machine, "cluster": cluster}]), \
                    self.assertRaisesRegex(RuntimeError, error):
                rollout.report_bootstrap_inventory(Path("/unused"))

    def test_offline_cli_checks_multiple_inventories_installer_and_extra_aliases(self):
        self.fixture()
        argv = ["talos-harbor-mirrors.py", "--verify-bootstrap-cache", str(self.cache),
                *sum((["--inventory", str(report)] for report in self.reports), []),
                "--digest-map", str(self.digest_map)]
        with patch.object(sys, "argv", argv), patch.object(rollout, "run") as run, \
                patch.object(rollout.socket, "socket") as network, contextlib.redirect_stdout(io.StringIO()) as output:
            rollout.main()
        self.assertIn("Verified 4 exact bootstrap cache references for linux/amd64", output.getvalue())
        run.assert_not_called()
        network.assert_not_called()
        with patch.object(sys, "argv", [*argv, "--execute"]), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            rollout.main()

    def test_offline_cli_requires_prospective_alias_even_with_all_current_images(self):
        mapping, _, _ = self.fixture()
        digest = mapping["images"]["bootstrap"]
        reference = f"harbor.stinkyboi.com/mirror/docker.io/library/bootstrap:latest@{digest}"
        argv = ["talos-harbor-mirrors.py", "--verify-bootstrap-cache", str(self.cache),
                *sum((["--inventory", str(report)] for report in self.reports), []),
                "--digest-map", str(self.digest_map), "--require-reference", reference]
        with patch.object(sys, "argv", argv), patch.object(rollout, "run") as run, \
                patch.object(rollout.socket, "socket") as network:
            with self.assertRaisesRegex(rollout.CacheVerificationError, "missing for explicitly required reference"):
                rollout.main()

            mapping["images"][reference] = digest
            self.write(self.digest_map, mapping)
            with self.assertRaisesRegex(rollout.CacheVerificationError, "Required cache directory is missing"):
                rollout.main()

            manifests = self.cache / "manifests"
            upstream = manifests / "docker.io" / "library" / "bootstrap"
            mirrored = manifests / "harbor.stinkyboi.com" / "mirror" / "docker.io" / "library" / "bootstrap"
            mirrored.parent.mkdir(parents=True)
            shutil.copytree(upstream, mirrored)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                rollout.main()
            self.assertIn("Verified 5 exact bootstrap cache references", output.getvalue())
            run.assert_not_called()
            network.assert_not_called()

    def test_explicit_reference_validation_does_not_enable_node_operations(self):
        self.fixture()
        invalid = "example.invalid/../not-an-image"
        with self.assertRaisesRegex(rollout.CacheVerificationError, "Invalid explicitly required bootstrap reference"):
            rollout.verify_bootstrap_cache(self.cache, self.reports, self.digest_map, [invalid])
        with patch.object(sys, "argv", ["talos-harbor-mirrors.py", "--node", "10.1.0.199",
                                        "--execute", "--require-reference", "docker.io/library/bootstrap"]), \
                patch.object(rollout, "reconcile") as reconcile, contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            rollout.main()
        reconcile.assert_not_called()

    def test_explicit_docker_index_requires_its_own_cache_directory(self):
        mapping, _, _ = self.fixture()
        reference = "index.docker.io/library/bootstrap:latest"
        mapping["images"][reference] = mapping["images"].pop("bootstrap")
        self.write(self.digest_map, mapping)
        self.write(self.report, self.report_for_role("controlplane", reference, "acer"))
        with self.assertRaisesRegex(rollout.CacheVerificationError, "Required cache directory is missing"):
            self.verify()
        manifests = self.cache / "manifests"
        (manifests / "docker.io").rename(manifests / "index.docker.io")
        self.assertIn("Verified 4 exact bootstrap cache references", self.verify())
        self.assertEqual(rollout.cache_reference_path("index.docker.io/bootstrap"),
                         (("manifests", "index.docker.io", "library", "bootstrap"), "latest"))

    def test_cache_closes_nested_descriptors_on_verification_failure(self):
        _, selected, _ = self.fixture()
        opened = []
        original = os.open

        def observe(*args, **kwargs):
            fd = original(*args, **kwargs)
            opened.append(fd)
            return fd

        root = os.open(self.cache, os.O_RDONLY | os.O_DIRECTORY)
        try:
            path = selected.relative_to(self.cache).parts
            with patch.object(os, "open", side_effect=observe), \
                    self.assertRaisesRegex(rollout.CacheVerificationError, "differ from the required digest"):
                rollout.cache_file(root, path, "sha256:" + "0" * 64)
            self.assertEqual(len(opened), len(path))
            os.fstat(root)
            for fd in opened:
                with self.assertRaises(OSError):
                    os.fstat(fd)
        finally:
            os.close(root)

    def test_verifier_rejects_incomplete_inventory_and_digest_map(self):
        for case, error in (("missing image", "Reviewed digest missing for"),
                            ("installer", "Expected an installer"),
                            ("reused installer", "Expected an installer"),
                            ("empty slot", "Invalid workload slot"),
                            ("unknown root", "Unexpected Talos bootstrap"),
                            ("pinned", "conflicts with pinned reference"),
                            ("duplicate key", "duplicate keys"),
                            ("traversal", "Invalid reference"),
                            ("report", "missing required image slots")):
            with self.subTest(case=case):
                mapping, _, _ = self.fixture()
                if case == "missing image":
                    del mapping["images"]["bootstrap"]
                elif case == "reused installer":
                    mapping["installer"] = "bootstrap"
                elif case in ("empty slot", "unknown root"):
                    report = json.loads(self.worker.read_bytes())
                    if case == "empty slot":
                        report["images"][0]["slot"] = "containers/"
                    else:
                        report["images"].append({"owner": "Talos unknown", "slot": "image", "reference": "bootstrap"})
                    self.write(self.worker, report)
                elif case == "installer":
                    del mapping["images"][mapping["installer"]]
                elif case == "pinned":
                    worker = next(name for name in mapping["images"] if name.startswith("seed.example"))
                    mapping["images"][worker] = "sha256:" + "0" * 64
                elif case == "traversal":
                    mapping["images"]["example.invalid/../core"] = "sha256:" + "0" * 64
                elif case == "report":
                    self.write(self.worker, {"node": "zimaboard-0", "machine_type": "worker",
                                             "control_plane_endpoint": rollout.expected_control_plane_endpoint(),
                                             "images": []})
                self.write(self.digest_map, b'{"installer":"a","installer":"b"}' if case == "duplicate key" else mapping)
                with self.assertRaisesRegex(rollout.CacheVerificationError, error):
                    self.verify()

    def test_verifier_requires_exactly_one_identity_and_role_per_cluster_node(self):
        mapping, _, _ = self.fixture()
        for reports, error in (
            (self.reports[:3], "Exactly one Talos bootstrap inventory per node"),
            ([self.report, self.worker, self.worker2, self.worker2], "Invalid Talos bootstrap inventory report"),
        ):
            with self.subTest(reports=reports), self.assertRaisesRegex(rollout.CacheVerificationError, error):
                rollout.cache_requirements([rollout.cache_input(path) for path in reports], mapping)

        invalid = json.loads(self.worker3.read_bytes())
        for bad_node in ("acer", "unknown", [], None):
            invalid["node"] = bad_node
            self.write(self.worker3, invalid)
            with self.subTest(node=bad_node), self.assertRaisesRegex(
                    rollout.CacheVerificationError, "Invalid Talos bootstrap inventory report"):
                self.verify()

        invalid["node"] = "zimaboard-2"
        invalid["control_plane_endpoint"] = "https://192.0.2.1:6443"
        self.write(self.worker3, invalid)
        with self.assertRaisesRegex(rollout.CacheVerificationError, "Invalid Talos bootstrap inventory report"):
            self.verify()

    def test_verifier_rejects_missing_unhashed_or_unsafe_files(self):
        for case, error in (("tag case", "Required cache file is missing"),
                            ("tag mismatch", "bytes differ"),
                            ("manifest missing", "Required cache file is missing"),
                            ("config damaged", "size differs"),
                            ("layer damaged", "bytes differ"),
                            ("blob symlink", "requires regular files"),
                            ("directory symlink", "missing or unsafe"),
                            ("named pipe", "requires regular files")):
            with self.subTest(case=case):
                if self.cache.exists():
                    shutil.rmtree(self.cache)
                _, selected, layer = self.fixture()
                tag = self.cache / "manifests/docker.io/library/bootstrap/reference/latest"
                if case == "tag case":
                    tag.rename(tag.with_name("LATEST"))
                elif case == "tag mismatch":
                    tag.write_bytes(b"wrong descriptor")
                elif case == "manifest missing":
                    selected.unlink()
                elif case == "config damaged":
                    digest = json.loads(selected.read_bytes())["config"]["digest"].replace(":", "-")
                    self.write(layer.with_name(digest), b"")
                elif case == "layer damaged":
                    layer.write_bytes(b"0" * layer.stat().st_size)
                elif case == "blob symlink":
                    self.write(self.directory / "blob", layer.read_bytes())
                    layer.unlink()
                    layer.symlink_to(self.directory / "blob")
                elif case == "directory symlink":
                    moved = self.directory / "untrusted-blob-directory"
                    layer.parent.rename(moved)
                    layer.parent.symlink_to(moved, target_is_directory=True)
                else:
                    layer.unlink()
                    os.mkfifo(layer)
                with self.assertRaisesRegex(rollout.CacheVerificationError, error):
                    self.verify()

    def test_verifier_rejects_wrong_platform_and_ambiguous_index(self):
        self.fixture(architecture="arm64")
        with self.assertRaisesRegex(rollout.CacheVerificationError, "does not declare linux/amd64"):
            self.verify()
        self.fixture(ambiguous=True)
        with self.assertRaisesRegex(rollout.CacheVerificationError, "exactly one linux/amd64 image"):
            self.verify()


def resource_stream(current, *, persistent=True, version=1, mismatch=False):
    resources = []
    for identity in ("v1alpha1", "persistent") if persistent else ("v1alpha1",):
        value = copy.deepcopy(current)
        if identity == "persistent" and mismatch:
            value[1]["name"] = "pending-volume-change"
        resources.append(json.dumps({"metadata": {
            "id": identity, "namespace": "config", "phase": "running",
            "type": "MachineConfigs.config.talos.dev", "version": version,
        }, "spec": json.dumps(value)}))
    return "\n".join(resources)


def patch_operations(test, command):
    test.assertEqual(command[4], "--patch")
    value = command[5]
    if value == "[]":
        return []
    test.assertTrue(value.startswith("@"))
    path = Path(value[1:])
    test.assertEqual(path.stat().st_mode & 0o777, 0o600)
    test.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
    return json.loads(path.read_text())


class RolloutTest(unittest.TestCase):
    def test_maintenance_prepull_rejects_unreviewed_pins_and_mirrors(self):
        catalog = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]
        components = {"harbor-jobservice", "registry-photon", "harbor-registryctl"}
        images = {item["source"].split("/")[2].split(":")[0]: item["source"] for item in catalog
                  if "/goharbor/" in item["source"] and ":v2.15.2@" in item["source"]}
        registry = {"registry-photon", "harbor-registryctl"}
        node = "10.1.0.201"

        for failure in (None, "unreviewed image", "docker.io mirror", "default mirror", "missing cache"):
            with self.subTest(failure=failure):
                pulled = []
                aliases = set()

                def run(*command):
                    if command[0] == "kubectl":
                        def deployment(name, names):
                            containers = [{"image": images[n], "imagePullPolicy": "IfNotPresent"} for n in sorted(names)]
                            if failure == "unreviewed image":
                                containers[0]["image"] = containers[0]["image"].split("@")[0] + "@sha256:" + "0" * 64
                            return {"metadata": {"name": name},
                                    "spec": {"template": {"spec": {"containers": containers}}}}
                        return json.dumps({"items": [deployment("harbor-registry", registry),
                                                     deployment("harbor-jobservice", components - registry)]})
                    if "machineconfig" in command:
                        mirrors = {"docker.io": MIRRORS["docker.io"]} if failure == "docker.io mirror" else {}
                        if failure == "default mirror":
                            mirrors["*"] = MIRRORS["docker.io"]
                        config = {"version": "v1alpha1", "machine": {"registries": {"mirrors": mirrors}}}
                        return json.dumps({"spec": json.dumps(config)})
                    if command[-2:] == ("image", "list"):
                        return "NODE REF\n" + "\n".join(f"{node} {alias}" for alias in aliases)
                    self.assertEqual(command[-3:-1], ("image", "pull"))
                    source = command[-1]
                    pulled.append(source)
                    if failure != "missing cache":
                        repository, digest = source.split(":v2.15.2@")
                        aliases.add(repository + "@" + digest)
                    return ""

                with patch.object(rollout, "run", run), patch.object(rollout, "verify_main") as verify, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    if failure:
                        with self.assertRaises(RuntimeError):
                            rollout.prepull_maintenance_runtime(node, True, SHA, Path("/unused"))
                        self.assertEqual(len(pulled), 1 if failure == "missing cache" else 0)
                    else:
                        rollout.prepull_maintenance_runtime(node, False, None, Path("/unused"))
                        self.assertEqual(pulled, [])
                        self.assertEqual(output.getvalue().count("missing "), 3)
                        verify.assert_not_called()
                        rollout.prepull_maintenance_runtime(node, True, SHA, Path("/unused"))
                        self.assertEqual(pulled, sorted(images[name] for name in components))
                        self.assertEqual(output.getvalue().count("pulled and verified "), 3)
                    verify.assert_called_once_with(SHA)

    def test_bootstrap_image_routes_include_live_init_containers_and_rendered_hooks(self):
        for scenario, expected in (
            ("independent", None),
            ("direct", "harbor/deployment/harbor-core"),
            ("init", "kube-system/daemonset/kube-multus-ds"),
            ("hook", "harbor/job/harbor-postgres-backup-initial"),
            ("talos", "Talos pod sandbox"),
            ("wildcard", "traefik/deployment/traefik"),
            ("missing", "Incomplete Harbor bootstrap workload inventory in argocd"),
            ("missing cilium", "Incomplete Harbor bootstrap workload inventory in kube-system"),
            ("retired", "Retired Harbor bootstrap workloads are still present in kube-system"),
        ):
            with self.subTest(scenario=scenario):
                mirrors = copy.deepcopy(MIRRORS)
                config = copy.deepcopy(ORIGINAL[0])
                if scenario == "init":
                    config["machine"]["kubelet"] = {"image": INDEPENDENT_IMAGE}
                if scenario in ("init", "talos", "wildcard"):
                    registry = {"init": "ghcr.io", "talos": "registry.k8s.io", "wildcard": "*"}[scenario]
                    mirrors[registry] = {"endpoints": [f"https://{rollout.REGISTRY_HOST}/v2"]}

                def run(*command):
                    if command == ("talosctl", "images", "default"):
                        return "\n".join(TALOS_BOOT_IMAGES.values())
                    if command == ("kubectl", "get", "daemonsets.apps", "--namespace", "kube-system", "-o", "json"):
                        names = list(rollout.BOOTSTRAP_DAEMONSET_INVENTORIES["kube-system"])
                        items = [bootstrap_workload(
                            "kube-system", name,
                            init_image=("ghcr.io/k8snetworkplumbingwg/multus-cni:tag"
                                        if name == "daemonset/kube-multus-ds" and scenario == "init" else None))
                                 for name in names
                                 if not (scenario == "missing cilium" and name == "daemonset/cilium")]
                        if scenario == "retired":
                            items.append(bootstrap_workload("kube-system", "daemonset/kube-proxy"))
                        return bootstrap_list(items)
                    self.assertEqual(command[:3], ("kubectl", "get", "--namespace"))
                    self.assertEqual(command[-2:], ("-o", "json"))
                    namespace, names = command[3], command[4:-2]
                    expected_names = tuple(name for name in rollout.BOOTSTRAP_WORKLOADS[namespace]
                                            if name not in rollout.BOOTSTRAP_DAEMONSET_INVENTORIES.get(namespace, ()))
                    self.assertEqual(names, expected_names)
                    items = []
                    for name in names:
                        if scenario == "missing" and namespace == "argocd":
                            continue
                        image = (f"{rollout.REGISTRY_HOST}/homelab/core"
                                 if name == "deployment/harbor-core" and scenario == "direct" else INDEPENDENT_IMAGE)
                        init = ("ghcr.io/k8snetworkplumbingwg/multus-cni:tag"
                                if name == "daemonset/kube-multus-ds" and scenario == "init" else None)
                        items.append(bootstrap_workload(namespace, name, image, init))
                    return json.dumps(items[0]) if len(items) == 1 else bootstrap_list(items)

                def documents(path):
                    image = ("library/postgres:18" if scenario == "hook" and path.name == "backup-job.yaml"
                             else INDEPENDENT_IMAGE)
                    return [bootstrap_workload("harbor", rollout.BOOTSTRAP_HOOKS[path.name], image)]

                with patch.object(rollout, "run", run), patch.object(rollout, "documents", documents):
                    if expected:
                        with self.assertRaisesRegex(RuntimeError, expected):
                            rollout.require_independent_bootstrap(mirrors, config)
                    else:
                        rollout.require_independent_bootstrap(mirrors, config)

    def test_bootstrap_workload_inventory_tracks_steady_cilium(self):
        self.assertEqual(rollout.BOOTSTRAP_WORKLOADS["kube-system"], (
            "daemonset/cilium", "daemonset/cilium-envoy", "deployment/cilium-operator",
            "daemonset/kube-multus-ds", "deployment/coredns"))
        self.assertEqual(rollout.RETIRED_BOOTSTRAP_WORKLOADS,
                         ("daemonset/kube-flannel", "daemonset/kube-proxy"))
        self.assertEqual(rollout.BOOTSTRAP_DAEMONSET_INVENTORIES["kube-system"], (
            "daemonset/cilium", "daemonset/cilium-envoy", "daemonset/kube-multus-ds"))

    def test_bootstrap_daemonset_inventory_rejects_absent_malformed_retired_and_duplicate_lists(self):
        selectors = rollout.BOOTSTRAP_DAEMONSET_INVENTORIES["kube-system"]
        complete = bootstrap_list([bootstrap_workload("kube-system", name) for name in selectors])
        self.assertEqual(len(rollout.bootstrap_daemonset_images(json.loads(complete), "kube-system", selectors)), 3)
        for result, error in (
            ({"apiVersion": "v1", "kind": "List", "items": []}, "Incomplete Harbor bootstrap workload"),
            ({"apiVersion": "v1", "kind": "List", "items": json.loads(complete)["items"] +
             [bootstrap_workload("kube-system", "daemonset/cilium")]}, "Incomplete Harbor bootstrap workload"),
            ({"apiVersion": "v1", "kind": "List", "items": json.loads(complete)["items"] +
             [bootstrap_workload("kube-system", "daemonset/kube-flannel")]}, "Retired Harbor bootstrap workloads"),
            ({"apiVersion": "v1", "kind": "List", "items": "malformed"}, "Incomplete Harbor bootstrap workload"),
            ({"apiVersion": "apps/v1", "kind": "List", "items": json.loads(complete)["items"]},
             "Incomplete Harbor bootstrap workload"),
        ):
            with self.subTest(result=result):
                with self.assertRaisesRegex(RuntimeError, error):
                    rollout.bootstrap_daemonset_images(result, "kube-system", selectors)

    def test_bootstrap_inventory_rejects_missing_wrong_or_duplicate_workload_identities(self):
        selectors = ("daemonset/flannel", "deployment/coredns")
        for scenario in ("missing", "wrong name", "wrong kind", "wrong namespace", "wrong group", "duplicate"):
            with self.subTest(scenario=scenario):
                flannel, coredns = [bootstrap_workload("kube-system", name) for name in selectors]
                invalid = [flannel, coredns]
                if scenario == "missing":
                    invalid.pop()
                elif scenario == "wrong name":
                    coredns["metadata"]["name"] = "other"
                elif scenario == "wrong kind":
                    coredns["kind"] = "DaemonSet"
                elif scenario == "wrong namespace":
                    coredns["metadata"]["namespace"] = "default"
                elif scenario == "wrong group":
                    coredns["apiVersion"] = "v1"
                else:
                    invalid[1] = flannel
                with self.assertRaisesRegex(RuntimeError, "Incomplete Harbor bootstrap workload inventory in kube-system"):
                    list(rollout.bootstrap_pod_images(invalid, "kube-system", selectors))

    def test_bootstrap_inventory_rejects_invalid_pods_and_preserves_hook_init_slots(self):
        for pod in ({}, {"containers": []}, {"containers": None}, {"containers": ["not a container"]},
                    {"containers": [{"name": "main"}]}, {"containers": [{"name": "main", "image": 1}]},
                    {"containers": [{"name": "main", "image": "https://registry/image"}]},
                    {"containers": [{"name": "main", "image": INDEPENDENT_IMAGE}], "initContainers": None},
                    {"containers": [{"name": "main", "image": INDEPENDENT_IMAGE}],
                     "initContainers": [{"name": "main", "image": INDEPENDENT_IMAGE}]}):
            with self.subTest(pod=pod):
                workload = bootstrap_workload("harbor", "job/harbor-bootstrap")
                workload["spec"]["template"]["spec"] = pod
                with self.assertRaisesRegex(RuntimeError, "Invalid .*containers|Invalid .*initContainers"):
                    list(rollout.bootstrap_pod_images([workload], "harbor", ("job/harbor-bootstrap",)))
        hook = bootstrap_workload("harbor", "job/harbor-bootstrap", init_image=INDEPENDENT_IMAGE)
        self.assertEqual(list(rollout.bootstrap_pod_images([hook], "harbor", ("job/harbor-bootstrap",))), [
            ("harbor/job/harbor-bootstrap", "containers/main", INDEPENDENT_IMAGE),
            ("harbor/job/harbor-bootstrap", "initContainers/init", INDEPENDENT_IMAGE),
        ])
        with self.assertRaisesRegex(RuntimeError, "Incomplete Harbor bootstrap workload inventory in harbor"):
            list(rollout.bootstrap_pod_images([hook, hook], "harbor", ("job/harbor-bootstrap",)))

    def test_bootstrap_inventory_rejects_missing_or_ambiguous_talos_defaults(self):
        for defaults in ("", (TALOS_BOOT_IMAGES["pod sandbox"] + "\n") * 2):
            with self.subTest(defaults=defaults), patch.object(rollout, "run", return_value=defaults) as run:
                with self.assertRaisesRegex(RuntimeError, "Expected one Talos default image for pod sandbox"):
                    rollout.bootstrap_images(ORIGINAL[0])
                run.assert_called_once_with("talosctl", "images", "default")

    def test_bootstrap_inventory_entry_point_is_role_aware_and_uses_committed_hooks(self):
        configured_kubelet = "ghcr.io/siderolabs/kubelet:v1.34.11"
        configured_api = "registry.k8s.io/kube-apiserver:v1.34.11"
        path = Path("/unused/bootstrap-test-machine.yaml")
        read_documents = rollout.documents

        def run(*command):
            if command == ("talosctl", "version", "--client", "--short"):
                return "Talos v1.11.3\n"
            if command == ("talosctl", "validate", "--config", str(path), "--mode", "metal", "--strict"):
                return ""
            if command == ("talosctl", "images", "default"):
                return "\n".join(TALOS_BOOT_IMAGES.values())
            if command == ("kubectl", "get", "daemonsets.apps", "--namespace", "kube-system", "-o", "json"):
                return bootstrap_list([bootstrap_workload("kube-system", name)
                                       for name in rollout.BOOTSTRAP_DAEMONSET_INVENTORIES["kube-system"]])
            if command[0] == "yq":
                return subprocess.check_output(command, text=True)
            self.assertEqual(command[:3], ("kubectl", "get", "--namespace"))
            namespace = command[3]
            names = tuple(name for name in rollout.BOOTSTRAP_WORKLOADS[namespace]
                          if name not in rollout.BOOTSTRAP_DAEMONSET_INVENTORIES.get(namespace, ()))
            self.assertEqual(command[4:-2], names)
            return bootstrap_list([bootstrap_workload(namespace, name) for name in names])

        sentinel = ORIGINAL[0]["cluster"]["secret"]
        for role in ("worker", "controlplane"):
            with self.subTest(role=role):
                config = {"version": "v1alpha1", "machine": {"type": role, "kubelet": {"image": configured_kubelet}},
                          "cluster": {"secret": sentinel,
                                      "controlPlane": {"endpoint": rollout.expected_control_plane_endpoint()}}}
                if role == "controlplane":
                    config["cluster"]["apiServer"] = {"image": configured_api}

                def documents(filename):
                    return [config] if filename == path else read_documents(filename)

                node = "acer" if role == "controlplane" else "zimaboard-0"
                config["machine"]["network"] = {"hostname": node}
                with patch.object(rollout, "run", run), patch.object(rollout, "documents", documents), \
                        patch.object(sys, "argv", ["talos-harbor-mirrors.py", "--bootstrap-inventory", str(path)]), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    rollout.main()
                self.assertNotIn(sentinel, output.getvalue())
                report = json.loads(output.getvalue())
                self.assertEqual(report["node"], node)
                self.assertEqual(report["control_plane_endpoint"], rollout.expected_control_plane_endpoint())
                self.assertEqual(report["machine_type"], role)
                images = {row["owner"]: row["reference"] for row in report["images"]}
                expected = {"Talos kubelet": configured_kubelet, "Talos pod sandbox": TALOS_BOOT_IMAGES["pod sandbox"]}
                if role == "controlplane":
                    expected.update({f"Talos {name}": TALOS_BOOT_IMAGES[name]
                                     for name in ("controllerManager", "scheduler", "etcd")})
                    expected["Talos apiServer"] = configured_api
                self.assertEqual({owner: image for owner, image in images.items() if owner.startswith("Talos ")}, expected)
                self.assertTrue(images["harbor/job/harbor-bootstrap"].startswith(f"{rollout.REGISTRY_HOST}/"))
                self.assertTrue(images["harbor/job/harbor-postgres-backup-initial"].startswith(f"{rollout.REGISTRY_HOST}/"))

    def test_codeberg_mirror_has_matching_upstream_recovery(self):
        def mirrors(name):
            path = ROOT / "clusters/homelab/talos/patches" / name
            document = json.loads(subprocess.check_output(["yq", "-o=json", ".", str(path)], text=True))
            return document["machine"]["registries"]["mirrors"]

        self.assertEqual(mirrors("harbor-mirrors.yaml")["codeberg.org"], {
            "endpoints": ["https://harbor.stinkyboi.com/v2/mirror/codeberg.org"],
            "overridePath": True, "skipFallback": True,
        })
        self.assertEqual(mirrors("harbor-mirrors-rollback.yaml")["codeberg.org"], {
            "endpoints": ["https://codeberg.org/v2"],
            "overridePath": True, "skipFallback": False,
        })

    def test_private_registry_preflight_rejects_tls_redirects_and_dashboard_exposure(self):
        for failure in (None, "tls", "dashboard", "service"):
            with self.subTest(failure=failure):
                service = {"spec": {"type": "LoadBalancer" if failure == "service" else "ClusterIP",
                           "clusterIP": "10.96.0.50", "ports": [{"port": 443, "targetPort": 9443}],
                           "selector": {"app.kubernetes.io/name": "traefik"}}}

                def run(*command, binary=False):
                    if command[0] == "kubectl":
                        return json.dumps(service)
                    self.assertEqual(command[0], "curl")
                    self.assertNotIn("--insecure", command)
                    self.assertNotIn("--doh-url", command)
                    self.assertIn("harbor.stinkyboi.com:443:127.0.0.1:50443", command)
                    if command[-1].endswith("/v2/"):
                        return 'HTTP/2 302\n' if failure == "tls" else 'HTTP/2 401\nwww-authenticate: Bearer realm="https://harbor.stinkyboi.com/service/token",service="harbor-registry"\n'
                    if "/service/token?" in command[-1]:
                        return '{"token":"test"}'
                    return "200" if failure == "dashboard" else "404"

                with patch.object(rollout, "run", run), patch.object(rollout.subprocess, "Popen") as process, \
                        patch.object(rollout.socket, "socket") as listener, \
                        patch.object(rollout.socket, "create_connection"):
                    listener.return_value.__enter__.return_value.getsockname.return_value = ("127.0.0.1", 50443)
                    process.return_value.poll.return_value = None
                    if failure:
                        with self.assertRaises(RuntimeError):
                            rollout.verify_registry_route()
                    else:
                        rollout.verify_registry_route()
                    if failure == "service":
                        process.assert_not_called()
                    else:
                        process.return_value.terminate.assert_called_once()
                        process.return_value.wait.assert_called_once_with(timeout=5)

    def test_registry_hosts_preserve_unrelated_entries_and_refuse_conflicts(self):
        declaration = [{"ip": "10.96.0.50", "aliases": ["harbor.stinkyboi.com"]}]
        other = {"ip": "10.1.0.2", "aliases": ["nas.example.test"]}
        shared = {"ip": "10.96.0.50", "aliases": ["harbor.stinkyboi.com", "other.example.test"]}
        desired = [other, {"ip": "10.96.0.50", "aliases": ["other.example.test"]}, *declaration]
        self.assertEqual(rollout.registry_hosts([other, shared], declaration, False), desired)
        self.assertEqual(rollout.registry_hosts(desired, declaration, False), desired)
        self.assertEqual(rollout.registry_hosts(desired, declaration, True), desired[:-1])
        with self.assertRaisesRegex(RuntimeError, "Conflicting"):
            rollout.registry_hosts([{"ip": "10.1.0.10", "aliases": ["harbor.stinkyboi.com"]}], declaration, False)
        candidate = copy.deepcopy(ORIGINAL)
        candidate[0]["machine"]["network"] = {"extraHostEntries": declaration}
        rollout.hosts_only(ORIGINAL, candidate, declaration)
        candidate[0]["machine"]["registries"] = {"mirrors": MIRRORS}
        with self.assertRaisesRegex(RuntimeError, "outside"):
            rollout.hosts_only(ORIGINAL, candidate, declaration)

    def test_hosts_only_apply_and_rollback_never_change_mirror_configuration(self):
        for execute, rollback in ((False, False), (True, False), (True, True)):
            with self.subTest(execute=execute, rollback=rollback), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "clusters/homelab/talos/patches").mkdir(parents=True)
                (root / ".talos").mkdir()
                (root / ".talos/talosconfig").touch()
                declaration = [{"ip": "10.96.0.50", "aliases": ["harbor.stinkyboi.com"]}]
                (root / "clusters/homelab/talos/patches/harbor-registry-host.yaml").write_text(json.dumps(
                    {"machine": {"network": {"extraHostEntries": declaration}}}))
                current = copy.deepcopy(ORIGINAL)
                current[0]["machine"]["registries"] = {"mirrors": MIRRORS}
                other = {"ip": "10.1.0.2", "aliases": ["nas.example.test"]}
                current[0]["machine"]["network"] = {"extraHostEntries": [other] + (declaration if rollback else [])}
                calls = []

                def run(*command, binary=False):
                    nonlocal current
                    calls.append(command)
                    if command == ("talosctl", "version", "--client", "--short"):
                        return "Client:\nTalos v1.11.3\n"
                    if command[-4:] == ("get", "machineconfig", "-o", "json"):
                        return resource_stream(current)
                    if command[:3] == ("talosctl", "machineconfig", "patch"):
                        value = json.loads(Path(command[3]).read_text())
                        for operation in patch_operations(self, command):
                            self.assertEqual(operation["path"], "/machine/network/extraHostEntries")
                            value[0]["machine"]["network"]["extraHostEntries"] = operation["value"]
                        Path(command[-1]).write_text(json.dumps(value))
                    elif "apply-config" in command:
                        self.assertIn("no-reboot", command)
                        current = json.loads(Path(command[-1]).read_text())
                    elif "image" in command:
                        self.assertEqual(command[-1], "harbor.stinkyboi.com/mirror/registry.k8s.io/pause:3.10")
                    elif command[:2] not in (("talosctl", "validate"), ("kubectl", "wait")):
                        raise AssertionError(command)
                    return ""

                def documents(path):
                    value = json.loads(path.read_text())
                    return value if isinstance(value, list) else [value]

                with patch.object(rollout, "ROOT", root), patch.object(rollout, "run", run), \
                        patch.object(rollout, "documents", documents), patch.object(rollout, "verify_main"), \
                        patch.object(rollout, "verify_copies") as copies, \
                        patch.object(rollout, "verify_registry_route") as route, \
                        patch.object(rollout, "ready", return_value="stable"), \
                        patch.object(rollout, "talos_boot", return_value="stable"), \
                        contextlib.redirect_stdout(io.StringIO()):
                    rollout.reconcile("10.1.0.202", execute, SHA, rollback, registry_host_only=True)
                copies.assert_not_called()
                self.assertEqual(route.call_count, int(execute and not rollback))
                self.assertEqual(current[0]["machine"]["registries"], {"mirrors": MIRRORS})
                self.assertEqual(current[0]["machine"]["network"]["extraHostEntries"],
                                 [other] + (declaration if execute and not rollback else []))
                self.assertEqual(any("image" in command for command in calls), execute and not rollback)

    def test_active_harbor_mirrors_requires_exact_private_route(self):
        machine = {
            "registries": {
                "mirrors": copy.deepcopy(MIRRORS),
                "config": {rollout.REGISTRY_HOST: {"auth": {
                    "username": rollout.REGISTRY_USERNAME, "password": "fixture-reader"}}},
            },
            "network": {"extraHostEntries": [copy.deepcopy(rollout.PRIVATE_REGISTRY_HOST)]},
        }
        self.assertTrue(rollout.active_harbor_mirrors(machine, MIRRORS))
        self.assertFalse(rollout.active_harbor_mirrors(None, MIRRORS))
        for scenario in ("missing-mirrors", "fallback", "extra-mirror", "missing-reader",
                         "wrong-reader", "insecure-tls", "missing-host", "wrong-host"):
            with self.subTest(scenario=scenario):
                candidate = copy.deepcopy(machine)
                if scenario == "missing-mirrors":
                    candidate["registries"].pop("mirrors")
                elif scenario == "fallback":
                    candidate["registries"]["mirrors"]["docker.io"]["skipFallback"] = False
                elif scenario == "extra-mirror":
                    candidate["registries"]["mirrors"]["quay.io"] = copy.deepcopy(MIRRORS["docker.io"])
                elif scenario == "missing-reader":
                    candidate["registries"].pop("config")
                elif scenario == "wrong-reader":
                    candidate["registries"]["config"][rollout.REGISTRY_HOST]["auth"]["username"] = "other"
                elif scenario == "insecure-tls":
                    candidate["registries"]["config"][rollout.REGISTRY_HOST]["tls"] = {"insecureSkipVerify": True}
                elif scenario == "missing-host":
                    candidate["network"]["extraHostEntries"] = []
                else:
                    candidate["network"]["extraHostEntries"][0]["ip"] = "10.96.0.51"
                self.assertFalse(rollout.active_harbor_mirrors(candidate, MIRRORS))

    def test_audit_reads_active_config_without_rendering_or_applying(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "clusters/homelab/talos/patches").mkdir(parents=True)
            (root / ".talos").mkdir()
            (root / ".talos/talosconfig").touch()
            (root / "clusters/homelab/talos/patches/harbor-mirrors.yaml").write_text(json.dumps(
                {"machine": {"registries": {"mirrors": MIRRORS}}}))
            current = copy.deepcopy(ORIGINAL)
            current[0]["machine"]["registries"] = {
                "mirrors": copy.deepcopy(MIRRORS),
                "config": {rollout.REGISTRY_HOST: {"auth": {
                    "username": rollout.REGISTRY_USERNAME, "password": "fixture-reader"}}},
            }
            current[0]["machine"]["network"] = {
                "extraHostEntries": [copy.deepcopy(rollout.PRIVATE_REGISTRY_HOST)]}
            calls = []

            def run(*command, binary=False):
                calls.append(command)
                if command[:2] == ("git", "status"):
                    return ""
                if command[:2] in (("git", "rev-parse"), ("git", "ls-remote")):
                    return SHA + "\n"
                if command == ("talosctl", "version", "--client", "--short"):
                    return "Client:\nTalos v1.11.3\n"
                if command[:2] == ("kubectl", "get"):
                    return json.dumps({"metadata": {"name": "zimaboard-2"}, "status": {
                        "addresses": [{"type": "InternalIP", "address": "10.1.0.202"}],
                        "conditions": [{"type": "Ready", "status": "True"}],
                        "nodeInfo": {"bootID": "stable"}}})
                if command[-4:] == ("get", "machineconfig", "-o", "json"):
                    return resource_stream(current)
                if command[0] == "yq":
                    value = json.loads(Path(command[-1]).read_text())
                    return json.dumps(value if isinstance(value, list) else [value])
                raise AssertionError(command)

            output = io.StringIO()
            with patch.object(rollout, "ROOT", root), patch.object(rollout, "run", run), \
                    contextlib.redirect_stdout(output):
                rollout.reconcile("10.1.0.202", False, SHA, False, audit=True)
            self.assertEqual(output.getvalue(), "zimaboard-2: active Harbor mirror configuration matches declaration\n")
            self.assertNotIn("PrivateSecret", output.getvalue())
            self.assertFalse(any(command[0] in ("curl", "gh") for command in calls))
            self.assertFalse(any("apply-config" in command or "image" in command for command in calls))
            self.assertFalse(any(command[:3] == ("talosctl", "machineconfig", "patch") for command in calls))
            self.assertFalse(any(command[:2] == ("talosctl", "validate") for command in calls))

    def test_audit_rejects_dirty_source_before_cluster_access(self):
        calls = []

        def run(*command, binary=False):
            calls.append(command)
            if command[:2] == ("git", "status"):
                return " M unsafe\n"
            raise AssertionError(command)

        with patch.object(rollout, "run", run):
            with self.assertRaisesRegex(RuntimeError, "clean checkout"):
                rollout.reconcile("10.1.0.202", False, SHA, False, audit=True)
        self.assertEqual(calls, [("git", "status", "--porcelain=v1", "--untracked-files=all",
                                  "--ignore-submodules=none")])

    def test_audit_rejects_rollout_options_before_live_access(self):
        for kwargs in ({"execute": True}, {"rollback": True}, {"registry_host_only": True},
                       {"registry_auth_file": Path("/private/credential.json")}):
            with self.subTest(kwargs=kwargs):
                options = {"execute": False, "rollback": False, "registry_host_only": False,
                           "registry_auth_file": None}
                options.update(kwargs)
                with self.assertRaisesRegex(RuntimeError, "audit cannot combine"):
                    rollout.reconcile("10.1.0.202", options["execute"], None, options["rollback"],
                                      registry_host_only=options["registry_host_only"],
                                      registry_auth_file=options["registry_auth_file"], audit=True)

    def test_registry_auth_is_private_scoped_and_rollback_removes_only_owned_auth(self):
        password = "fixture"
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            root = base / "repo"
            private = base / "private"
            (root / "scripts/config").mkdir(parents=True)
            (root / "clusters/homelab/talos/patches").mkdir(parents=True)
            (root / ".talos").mkdir()
            (root / ".talos/talosconfig").touch()
            private.mkdir()
            private.chmod(0o700)
            credential = private / "mirror-auth.json"
            credential.write_text(json.dumps({"username": rollout.REGISTRY_USERNAME, "password": password}))
            credential.chmod(0o600)
            auth = {"username": rollout.REGISTRY_USERNAME, "password": password}
            self.assertEqual(rollout.read_registry_auth(credential), auth)
            credential.chmod(0o640)
            with self.assertRaises(RuntimeError):
                rollout.read_registry_auth(credential)
            credential.chmod(0o600)
            link = private / "link"
            os.symlink(credential, link)
            with self.assertRaises(RuntimeError):
                rollout.read_registry_auth(link)

            other_config = {"registry.example": {"auth": {"username": "other", "password": "keep"}},
                            rollout.REGISTRY_HOST: {"tls": {"insecureSkipVerify": False}}}
            configured = rollout.registry_auth_config({"config": other_config}, auth, False)
            self.assertEqual(configured, {
                "registry.example": {"auth": {"username": "other", "password": "keep"}},
                rollout.REGISTRY_HOST: {"tls": {"insecureSkipVerify": False}, "auth": auth},
            })
            self.assertEqual(rollout.registry_auth_config({"config": configured}, None, True), other_config)
            self.assertEqual(rollout.owned_registry_auth({"config": configured}), auth)
            self.assertIsNone(rollout.owned_registry_auth({"config": other_config}))
            self.assertIs(rollout.registry_auth_config({"config": {
                rollout.REGISTRY_HOST: {"auth": {"username": "unrelated", "password": "keep"}}}}, None, True),
                          rollout._UNCHANGED)
            with self.assertRaisesRegex(RuntimeError, "unrelated"):
                rollout.registry_auth_config({"config": {
                    rollout.REGISTRY_HOST: {"auth": {"username": "unrelated", "password": "keep"}}}}, auth, False)

            (root / "clusters/homelab/talos/patches/harbor-mirrors.yaml").write_text(json.dumps(
                {"machine": {"registries": {"mirrors": MIRRORS}}}))
            rollback_mirrors = {"docker.io": {"endpoints": ["https://registry-1.docker.io/v2"],
                                               "overridePath": True, "skipFallback": False}}
            (root / "clusters/homelab/talos/patches/harbor-mirrors-rollback.yaml").write_text(json.dumps(
                {"machine": {"registries": {"mirrors": rollback_mirrors}}}))
            current = copy.deepcopy(ORIGINAL)
            current[0]["machine"]["registries"] = {"mirrors": {"old.example": {}}, "config": copy.deepcopy(other_config)}
            calls, private_patches, operations_seen = [], [], []

            def run(*command, binary=False):
                nonlocal current
                calls.append(command)
                self.assertNotIn(password, " ".join(command))
                if command == ("talosctl", "version", "--client", "--short"):
                    return "Client:\nTalos v1.11.3\n"
                if command[-4:] == ("get", "machineconfig", "-o", "json"):
                    return resource_stream(current)
                if command == ("talosctl", "--talosconfig", str((root / ".talos/talosconfig").resolve()),
                               "--endpoints", "10.1.0.199", "--nodes", "10.1.0.202", "read",
                               "/proc/sys/kernel/random/boot_id"):
                    return "12345678-0000-0000-0000-000000000000"
                if command[0] == "yq":
                    value = json.loads(Path(command[-1]).read_text())
                    return json.dumps(value if isinstance(value, list) else [value])
                if command[:3] == ("talosctl", "machineconfig", "patch"):
                    value = json.loads(Path(command[3]).read_text())
                    operations = patch_operations(self, command)
                    if operations:
                        private_patches.append(Path(command[5][1:]))
                        operations_seen.append(copy.deepcopy(operations))
                    for operation in operations:
                        if operation["path"] == "/machine/registries/mirrors":
                            value[0]["machine"].setdefault("registries", {})["mirrors"] = operation["value"]
                        elif operation["path"] == "/machine/registries/config":
                            value[0]["machine"].setdefault("registries", {})["config"] = operation["value"]
                        else:
                            raise AssertionError(operation)
                    Path(command[-1]).write_text(json.dumps(value))
                    return ""
                if command[:2] == ("kubectl", "get"):
                    return json.dumps({"metadata": {"name": "zimaboard-2"}, "status": {
                        "addresses": [{"type": "InternalIP", "address": "10.1.0.202"}],
                        "conditions": [{"type": "Ready", "status": "True"}], "nodeInfo": {"bootID": "stable"}}})
                if command[:2] == ("talosctl", "validate"):
                    return ""
                raise AssertionError(command)

            output = io.StringIO()
            with patch.object(rollout, "ROOT", root), patch.object(rollout, "run", run), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                rollout.reconcile("10.1.0.202", False, SHA, False, registry_auth_file=credential)
                current[0]["machine"]["registries"]["config"] = copy.deepcopy(configured)
                rollout.reconcile("10.1.0.202", False, SHA, True)
                with self.assertRaisesRegex(RuntimeError, "cannot be combined"):
                    rollout.reconcile("10.1.0.202", False, SHA, False, registry_host_only=True,
                                      registry_auth_file=credential)
            self.assertNotIn(password, output.getvalue())
            self.assertEqual(len(private_patches), 2)
            self.assertTrue(all(not path.exists() for path in private_patches))
            self.assertEqual(operations_seen[0][-1], {
                "op": "add", "path": "/machine/registries/config", "value": configured,
            })
            self.assertEqual(operations_seen[1][-1], {
                "op": "add", "path": "/machine/registries/config", "value": other_config,
            })

    def test_authenticated_receipt_uses_a_private_header_file(self):
        password = "fixture"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "scripts/config").mkdir(parents=True)
            (root / "scripts/config/harbor-images.json").write_text(json.dumps(
                {"images": [{"source": f"docker.io/library/alpine:3.22@sha256:{DIGEST}"}]}))
            calls, headers = [], []

            def run(*command, binary=False):
                calls.append(command)
                self.assertNotIn(password, " ".join(command))
                self.assertNotIn("Authorization: Basic", " ".join(command))
                if command[0] == "gh":
                    return json.dumps([{"workflow_runs": [{"head_sha": SHA, "head_branch": "main",
                        "event": "schedule", "status": "completed", "conclusion": "success",
                        "display_title": f"Mirror all @ {SHA}"}]}])
                if command[:2] == ("git", "merge-base"):
                    return ""
                if command[:2] == ("git", "show"):
                    return b"same"
                if command[0] == "curl":
                    if "/service/token?" in command[-1]:
                        path = Path(command[command.index("--header") + 1].removeprefix("@"))
                        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
                        self.assertEqual(base64.b64decode(path.read_text().split()[-1]),
                                         f"{rollout.REGISTRY_USERNAME}:{password}".encode())
                        headers.append(path)
                        return json.dumps({"token": "test.anonymous-token"})
                    path = Path(command[command.index("--header") + 1].removeprefix("@"))
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                    self.assertIn("Authorization: Bearer test.anonymous-token", path.read_text())
                    headers.append(path)
                    self.assertTrue(binary)
                    return MANIFEST.encode()
                raise AssertionError(command)

            with patch.object(rollout, "ROOT", root), patch.object(rollout, "run", run):
                rollout.verify_copies(SHA, {"username": rollout.REGISTRY_USERNAME, "password": password})
            self.assertTrue(headers)
            self.assertTrue(all(not path.exists() for path in headers))

    def test_dry_run_execution_and_fail_closed_gates(self):
        for scenario in ("dry", "apply", "rollback", "unready", "wrong-client", "dirty", "workflow",
                         "digest", "scope", "multidoc", "race", "reboot", "readback", "rollback-reboot", "custom-config", "missing-config", "pull-failure", "token-injection",
                         "prior-success", "later-page-success", "bundle-changed", "batch-planner-changed", "non-ancestor", "missing-history", "missing-blob",
                         "wrong-branch", "wrong-event", "wrong-status", "wrong-conclusion", "short-sha",
                         "partial-job", "failed-job", "ambiguous-job", "malformed-attempt", "missing-job", "legacy-push",
                         "fleet-only", "bazarr-only", "traefik-only", "untitled", "wrong-title-sha",
                         "fresh-boot", "pending-config", "try-without-persistent", "config-read-error",
                         "duplicate-config", "missing-active", "missing-reader-auth", "existing-reader-auth",
                         "missing-private-route", "wrong-private-route", "bootstrap-route"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary).resolve()
                root = base / "repo"
                (root / "scripts/config").mkdir(parents=True)
                (root / "clusters/homelab/talos/patches").mkdir(parents=True)
                private = base / "private"
                private.mkdir()
                private.chmod(0o700)
                credential = private / "mirror-auth.json"
                credential.write_text(json.dumps({"username": rollout.REGISTRY_USERNAME,
                                                  "password": "fixture-reader"}))
                credential.chmod(0o600)
                registry_auth_file = credential if scenario in (
                    "apply", "reboot", "readback", "custom-config", "pull-failure",
                    "prior-success", "later-page-success", "fresh-boot",
                    "missing-private-route", "wrong-private-route") else None
                talosconfig = root / ("private-talosconfig" if scenario == "custom-config" else ".talos/talosconfig")
                if scenario != "missing-config":
                    talosconfig.parent.mkdir(exist_ok=True)
                    talosconfig.write_text("private test fixture")
                config_argument = talosconfig if scenario == "custom-config" else None
                (root / "scripts/config/harbor-images.json").write_text(json.dumps(
                    {"images": [{"source": f"docker.io/library/alpine:3.22@sha256:{DIGEST}"}]}))
                wanted = copy.deepcopy(MIRRORS)
                if scenario.startswith("rollback"):
                    wanted["docker.io"].update(endpoints=["https://registry-1.docker.io/v2"], skipFallback=False)
                for name in ("harbor-mirrors.yaml", "harbor-mirrors-rollback.yaml"):
                    (root / "clusters/homelab/talos/patches" / name).write_text(json.dumps({"machine": {"registries": {"mirrors": wanted}}}))
                current = copy.deepcopy(ORIGINAL)
                if scenario == "existing-reader-auth":
                    current[0]["machine"]["registries"] = {"config": {
                        rollout.REGISTRY_HOST: {"auth": {"username": rollout.REGISTRY_USERNAME,
                                                          "password": "test"}}}}
                if scenario == "wrong-private-route":
                    current[0]["machine"]["network"] = {"extraHostEntries": [
                        {"ip": "10.96.0.51", "aliases": [rollout.REGISTRY_HOST]}]}
                elif not scenario.startswith("rollback") and scenario not in ("dry", "missing-private-route"):
                    current[0]["machine"]["network"] = {"extraHostEntries": [PRIVATE_REGISTRY_HOST]}
                calls, captures = [], []
                applied = False

                def run(*command, binary=False):
                    nonlocal current, applied
                    calls.append(command)
                    if command[0] == "talosctl" and any(action in command for action in ("get", "read", "apply-config", "image")):
                        self.assertIn("--talosconfig", command)
                        self.assertEqual(command[command.index("--talosconfig") + 1], str(talosconfig.resolve()))
                    if command[:2] == ("git", "status"):
                        return " M unsafe\n" if scenario == "dirty" else ""
                    if command[:2] in (("git", "rev-parse"), ("git", "ls-remote")):
                        return SHA + "\n"
                    if command[:2] == ("git", "merge-base"):
                        self.assertEqual(command[2], "--is-ancestor")
                        self.assertEqual(command[-1], SHA)
                        if scenario in ("non-ancestor", "missing-history") or command[-2] == "c" * 40:
                            raise subprocess.CalledProcessError(1 if scenario == "non-ancestor" else 128, command)
                        return ""
                    if command[:2] == ("git", "show"):
                        self.assertTrue(binary)
                        revision, path = command[2].split(":", 1)
                        if revision == PRIOR_SHA and path == ".github/actions/setup-ci/mise.lock":
                            if scenario == "missing-blob":
                                raise subprocess.CalledProcessError(128, command)
                            if scenario == "bundle-changed":
                                return b"changed tool manifest"
                        if (scenario == "batch-planner-changed" and revision == PRIOR_SHA
                                and path == "scripts/ci/harbor-mirror-batches.jq"):
                            return b"changed batch selection"
                        return path.encode()
                    if command[0] == "gh":
                        self.assertEqual(command[:4], ("gh", "api", "--paginate", "--slurp"))
                        if "/attempts/" in command[-1]:
                            self.assertEqual(command[-1], f"repos/Stuhlmuller/homelab/actions/runs/{101 if scenario in ('prior-success', 'later-page-success', 'bundle-changed', 'batch-planner-changed', 'non-ancestor', 'missing-history', 'missing-blob') else 101}/attempts/1/jobs")
                            if scenario == "malformed-attempt":
                                return "not json"
                            job = {"name": rollout.FULL_PUBLICATION_JOB, "status": "completed",
                                   "conclusion": "failure" if scenario == "failed-job" else "success",
                                   "run_id": 101, "head_sha": PRIOR_SHA if scenario in (
                                       "prior-success", "later-page-success", "bundle-changed", "batch-planner-changed",
                                       "non-ancestor", "missing-history", "missing-blob") else SHA}
                            if scenario == "partial-job":
                                job["name"] = "Verify Changed Publication Batches Completed"
                            if scenario == "missing-job":
                                return json.dumps([{"jobs": []}])
                            jobs = [job, copy.deepcopy(job)] if scenario == "ambiguous-job" else [job]
                            return json.dumps([{"jobs": jobs}])
                        self.assertEqual(command[-1], "repos/Stuhlmuller/homelab/actions/workflows/harbor-mirror.yml/runs"
                                         "?branch=main&status=success&per_page=100")
                        item = {"id": 101, "run_attempt": 1,
                                "head_sha": PRIOR_SHA if scenario in ("prior-success", "later-page-success", "bundle-changed", "batch-planner-changed", "non-ancestor", "missing-history", "missing-blob") else SHA,
                                "head_branch": "feature" if scenario == "wrong-branch" else "main",
                                "event": "workflow_dispatch" if scenario == "wrong-event" else "push",
                                "status": "in_progress" if scenario == "wrong-status" else "completed",
                                "conclusion": "failure" if scenario == "wrong-conclusion" else "success"}
                        if scenario == "short-sha":
                            item["head_sha"] = SHA[:7]
                        item["display_title"] = f"Mirror all @ {item['head_sha']}" if scenario == "legacy-push" else f"Mirror push @ {item['head_sha']}"
                        if scenario in ("fleet-only", "bazarr-only", "traefik-only"):
                            item["display_title"] = f"Mirror {scenario.removesuffix('-only')} @ {item['head_sha']}"
                        elif scenario == "untitled":
                            item.pop("display_title")
                        elif scenario == "wrong-title-sha":
                            item["display_title"] = f"Mirror all @ {PRIOR_SHA}"
                        if scenario == "later-page-success":
                            return json.dumps([{"workflow_runs": [{**item, "head_sha": "c" * 40, "display_title": f"Mirror all @ {'c' * 40}"}] * 100},
                                               {"workflow_runs": [item]}])
                        return json.dumps([{"workflow_runs": [] if scenario == "workflow" else [item]}])
                    if command[0] == "curl":
                        self.assertEqual(command[1], "--disable")
                        self.assertIn("--fail", command)
                        self.assertEqual(command[command.index("--max-time") + 1], "30")
                        for override in ("--doh-url", "--resolve", "--connect-to"):
                            self.assertNotIn(override, command)
                        self.assertEqual(command[command.index("--noproxy") + 1], "*")
                        self.assertEqual(command[command.index("--proto") + 1], "=https")
                        self.assertEqual(urllib.parse.urlsplit(command[-1]).hostname, rollout.REGISTRY_HOST)
                        self.assertNotIn("--insecure", command)
                        self.assertNotIn("--location", command)
                        self.assertNotIn("test.anonymous-token", " ".join(command))
                        if "/service/token?" in command[-1]:
                            if scenario == "existing-reader-auth":
                                header = Path(command[command.index("--header") + 1].removeprefix("@"))
                                self.assertEqual(base64.b64decode(header.read_text().split()[-1]),
                                                 b"robot$mirror+pull:test")
                            self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(command[-1]).query),
                                             {"service": ["harbor-registry"], "scope": ["repository:mirror/docker.io/library/alpine:pull"]})
                            return json.dumps({"token": "unsafe\r\nInjected: header" if scenario == "token-injection" else "test.anonymous-token"})
                        headers = Path(command[command.index("--header") + 1].removeprefix("@"))
                        self.assertEqual(headers.stat().st_mode & 0o777, 0o600)
                        self.assertEqual(headers.parent.stat().st_mode & 0o777, 0o700)
                        self.assertIn("Authorization: Bearer test.anonymous-token\n", headers.read_text())
                        self.assertIn("application/vnd.oci.image.index.v1+json", headers.read_text())
                        self.assertIn("application/vnd.docker.distribution.manifest.list.v2+json", headers.read_text())
                        self.assertIn(command[-1], (f"https://harbor.stinkyboi.com/v2/mirror/docker.io/library/alpine/manifests/{DIGEST}",
                                                   "https://harbor.stinkyboi.com/v2/mirror/docker.io/library/alpine/manifests/3.22"))
                        self.assertTrue(binary)
                        return b"wrong digest" if scenario == "digest" else MANIFEST.encode()
                    if command[:2] == ("kubectl", "get"):
                        return json.dumps({"metadata": {"name": "zimaboard-2"}, "status": {
                            "addresses": [{"type": "InternalIP", "address": "10.1.0.202"}],
                            "conditions": [{"type": "Ready", "status": "False" if scenario == "unready" else "True"}],
                            "nodeInfo": {"bootID": "different" if applied and scenario == "reboot" else "stable"}}})
                    if command[:2] == ("kubectl", "wait"):
                        return ""
                    if command[0] == "yq":
                        value = json.loads(Path(command[-1]).read_text())
                        return json.dumps(value if isinstance(value, list) else [value])
                    if command == ("talosctl", "version", "--client", "--short"):
                        return "Client:\nTalos v1.13.0\n" if scenario == "wrong-client" else "Client:\nTalos v1.11.3\n"
                    if "read" in command:
                        return "87654321-0000-0000-0000-000000000000" if applied and scenario == "rollback-reboot" else "12345678-0000-0000-0000-000000000000"
                    if command[-4:] == ("get", "machineconfig", "-o", "json"):
                        captures.append(command)
                        if scenario == "race" and len(captures) == 2:
                            current[0]["machine"]["unrelated"] = True
                        if scenario == "config-read-error":
                            raise RuntimeError("Configuration read failed")
                        result = resource_stream(
                            current, persistent=applied or scenario not in ("fresh-boot", "try-without-persistent"),
                            version=2 if scenario == "try-without-persistent" or applied else 1,
                            mismatch=scenario == "pending-config")
                        if scenario == "duplicate-config":
                            result += "\n" + result
                        if scenario == "missing-active":
                            result = result.splitlines()[1]
                        return result
                    if command[:3] == ("talosctl", "machineconfig", "patch"):
                        path = Path(command[3])
                        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
                        value = json.loads(path.read_text())
                        operations = patch_operations(self, command)
                        if operations:
                            for operation in operations:
                                if operation["path"] == "/machine/registries":
                                    self.assertEqual(operation["value"], {})
                                    value[0]["machine"].setdefault("registries", {})
                                elif operation["path"] == "/machine/registries/mirrors":
                                    self.assertEqual(operation["value"], wanted)
                                    value[0]["machine"].setdefault("registries", {})["mirrors"] = operation["value"]
                                elif operation["path"] == "/machine/registries/config":
                                    value[0]["machine"].setdefault("registries", {})["config"] = operation["value"]
                                else:
                                    raise AssertionError(operation)
                            if scenario == "scope":
                                value[0]["cluster"]["secret"] = "changed"
                            if scenario == "multidoc":
                                value.pop()
                        Path(command[-1]).write_text(json.dumps(value))
                        return ""
                    if command[:2] == ("talosctl", "validate"):
                        self.assertEqual(command[-3:], ("--mode", "metal", "--strict"))
                        return ""
                    if "image" in command:
                        self.assertEqual(command[-5:], ("image", "pull", "--namespace", "system", "registry.k8s.io/pause:3.10"))
                        self.assertTrue(applied)
                        self.assertEqual(len(captures), 3, "Pull follows active/persistent configuration readback")
                        self.assertEqual(calls[-2][:2], ("kubectl", "get"), "Pull follows node health check")
                        if scenario == "pull-failure":
                            raise RuntimeError("Native image pull failed")
                        return ""
                    if "apply-config" in command:
                        self.assertIn("no-reboot", command)
                        applied = True
                        if scenario != "readback":
                            current = json.loads(Path(command[-1]).read_text())
                        return ""
                    raise AssertionError(f"Unexpected command: {command[0]}")

                output = io.StringIO()
                bootstrap_error = RuntimeError("Harbor bootstrap image routes depend on Harbor") if scenario == "bootstrap-route" else None
                with patch.object(rollout, "ROOT", root), patch.object(rollout, "run", run), \
                        patch.object(rollout, "require_independent_bootstrap", side_effect=bootstrap_error) as bootstrap_check, \
                        contextlib.redirect_stdout(output):
                    if scenario in ("dry", "apply", "rollback", "custom-config", "prior-success", "later-page-success", "fresh-boot", "existing-reader-auth"):
                        rollout.reconcile("10.1.0.202", scenario != "dry", SHA, scenario.startswith("rollback"), config_argument,
                                          registry_auth_file=registry_auth_file)
                    elif scenario in ("missing-private-route", "wrong-private-route", "bootstrap-route"):
                        message = "bootstrap image routes" if bootstrap_error else "exact private Harbor hostname mapping"
                        with self.assertRaisesRegex(RuntimeError, message):
                            rollout.reconcile("10.1.0.202", True, SHA, False, config_argument,
                                              registry_auth_file=registry_auth_file)
                    else:
                        with self.assertRaises(RuntimeError):
                            rollout.reconcile("10.1.0.202", True, SHA, scenario.startswith("rollback"), config_argument,
                                              registry_auth_file=registry_auth_file)
                self.assertNotIn("PrivateSecret", output.getvalue())
                if scenario in ("prior-success", "later-page-success"):
                    self.assertEqual({call[2].split(":", 1)[1] for call in calls if call[:2] == ("git", "show")},
                                     {"scripts/config/harbor-images.json", ".github/workflows/harbor-mirror.yml",
                                "scripts/ci/harbor-publish.sh", "scripts/ci/harbor-publication-source.sh",
                                "scripts/ci/harbor-mirror-scope.py",
                                      "scripts/ci/harbor-mirror-batches.jq",
                                      "scripts/ci/install-kubeconfig.sh", ".github/actions/setup-ci/action.yml",
                                      ".github/actions/setup-ci/install.sh", ".github/actions/setup-ci/mise.toml", ".github/actions/setup-ci/mise.lock"})
                if scenario in ("bundle-changed", "batch-planner-changed", "non-ancestor", "missing-history", "missing-blob", "wrong-branch",
                                "wrong-event", "wrong-status", "wrong-conclusion", "short-sha",
                                "fleet-only", "bazarr-only", "traefik-only", "untitled", "wrong-title-sha",
                                "partial-job", "failed-job", "ambiguous-job", "malformed-attempt", "missing-job",
                                "legacy-push"):
                    self.assertFalse(any(call[0] == "curl" for call in calls))
                if scenario in ("fleet-only", "bazarr-only", "traefik-only", "untitled", "wrong-title-sha", "legacy-push"):
                    self.assertFalse(any(call[:2] == ("git", "merge-base") for call in calls))
                if scenario == "missing-config":
                    self.assertEqual(calls, [])
                self.assertEqual(applied, scenario in ("apply", "rollback", "reboot", "readback", "rollback-reboot", "custom-config", "pull-failure", "prior-success", "later-page-success", "fresh-boot", "existing-reader-auth"))
                self.assertEqual(any("image" in call for call in calls), scenario in ("apply", "custom-config", "pull-failure", "prior-success", "later-page-success", "fresh-boot", "existing-reader-auth"))
                if scenario == "missing-reader-auth":
                    self.assertFalse(any(call[0] in ("gh", "curl") for call in calls))
                    self.assertFalse(any(call[:3] == ("talosctl", "machineconfig", "patch")
                                         and call[call.index("--patch") + 1].startswith("@")
                                         for call in calls))
                if scenario in ("missing-private-route", "wrong-private-route", "bootstrap-route"):
                    self.assertFalse(any(call[0] in ("gh", "curl") for call in calls))
                    self.assertFalse(any("apply-config" in call for call in calls))
                    bootstrap_check.assert_called_once()
                if scenario in ("dry", "rollback", "rollback-reboot"):
                    self.assertFalse(any(call[0] in ("gh", "curl") for call in calls))
                    bootstrap_check.assert_not_called()
                if scenario.startswith("rollback"):
                    self.assertFalse(any(call[0] == "kubectl" for call in calls))
                self.assertFalse(any("patch" in call and "machineconfig" not in call for call in calls))
                for call in calls:
                    if call[0] == "curl" and "--header" in call:
                        self.assertFalse(Path(call[call.index("--header") + 1].removeprefix("@")).exists(),
                                         "Private token header must be removed")
                    if call[:3] == ("talosctl", "machineconfig", "patch"):
                        self.assertFalse(Path(call[-1]).exists(), "Private temporary config must be removed")
                        if call[5].startswith("@"):
                            self.assertFalse(Path(call[5][1:]).exists(), "Private JSON patch must be removed")


class MirrorResponse(io.BytesIO):
    def __init__(self, body, media_type, status=200):
        super().__init__(body)
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = media_type


class CatalogReadbackTest(unittest.TestCase):
    repository = "mirror/registry.example/team/image"

    def setUp(self):
        self.connection = unittest.mock.Mock()
        self.routes = {}
        self.connection.request.side_effect = self.record_request
        self.connection.getresponse.side_effect = lambda: MirrorResponse(*self.routes[self.last_path])
        self.index_type, self.nested_type = rollout.INDEX_TYPES
        self.image_type, self.second_image_type = rollout.MANIFEST_TYPES
        query = urllib.parse.urlencode({"service": "harbor-registry", "scope": f"repository:{self.repository}:pull"})
        self.token_path = "/service/token?" + query
        self.bearer = "fixture-token"
        self.routes[self.token_path] = (json.dumps({"token": self.bearer}).encode(), "application/json")

        self.config, self.config_path = self.add_object(b"config", "application/octet-stream", "blobs")
        self.layer, self.layer_path = self.add_object(b"layer", "application/octet-stream", "blobs")
        self.second_layer, self.second_layer_path = self.add_object(b"arm64", "application/octet-stream", "blobs")
        child, self.child_path = self.add_manifest(self.image_type, config=self.config, layers=[self.layer])
        second, self.second_child_path = self.add_manifest(self.second_image_type, config=self.config,
                                                           layers=[self.second_layer])
        nested, _ = self.add_manifest(self.nested_type, manifests=[second])
        self.root, self.root_path = self.add_manifest(self.index_type, manifests=[child, nested])
        self.digest_alias = self.add_alias(self.root["digest"][7:])
        self.version_alias = self.add_alias("v1")

    def add_object(self, body, media_type, kind):
        digest = "sha256:" + hashlib.sha256(body).hexdigest()
        path = f"/v2/{self.repository}/{kind}/{digest}"
        self.routes[path] = (body, media_type)
        return {"digest": digest, "size": len(body), "mediaType": media_type,
                "urls": ["https://upstream.invalid/object"]}, path

    def add_manifest(self, media_type, **fields):
        body = json.dumps({"schemaVersion": 2, "mediaType": media_type, **fields}).encode()
        return self.add_object(body, media_type, "manifests")

    def add_alias(self, alias):
        path = f"/v2/{self.repository}/manifests/{alias}"
        self.routes[path] = self.routes[self.root_path]
        return path

    def record_request(self, method, path, headers):
        self.assertEqual(method, "GET")
        self.assertIn(path, self.routes)
        self.assertEqual(headers["Authorization"], "Basic fixture" if path == self.token_path else f"Bearer {self.bearer}")
        self.last_path = path

    def verify(self):
        rollout.verify_mirror_target(self.connection, "Basic fixture", self.repository, "v1", self.root["digest"])

    def test_traverses_nested_indexes_and_checks_every_object_and_alias(self):
        self.verify()
        observed = [call.args[1] for call in self.connection.request.call_args_list]
        self.assertCountEqual(observed, self.routes)

    def test_required_failures_and_redirects_are_rejected_without_fallback(self):
        for path in (self.child_path, self.second_child_path, self.config_path, self.layer_path,
                     self.second_layer_path, self.digest_alias, self.version_alias):
            for status in (302, 404):
                with self.subTest(path=path, status=status), patch.dict(self.routes, {path: (b"", "text/plain", status)}):
                    with self.assertRaisesRegex(rollout.CatalogVerificationError, "HTTP 200"):
                        self.verify()
        for path, replacement in ((self.version_alias, self.routes[self.child_path]),
                                  (self.second_layer_path, (b"wrong", "application/octet-stream"))):
            with self.subTest(path=path), patch.dict(self.routes, {path: replacement}):
                with self.assertRaisesRegex(rollout.CatalogVerificationError, "digest or size"):
                    self.verify()

    def test_exact_catalog_and_no_partial_output(self):
        targets = rollout.catalog_targets((ROOT / rollout.MIRROR_CATALOG).read_bytes())
        self.assertTrue(targets)
        self.assertTrue(all(repo.startswith("mirror/") for repo, _, _ in targets))
        one = {"source": f"example.org/first:v1@{self.root['digest']}"}
        two = {"source": f"example.org/second@{self.root['digest']}"}
        invalid = {"source": f"https://example.org/invalid:v1@{self.root['digest']}"}
        conflict = {"source": "example.org/first:v1@sha256:" + "f" * 64}
        for entries in ([], [one, one], [one, invalid], [one, conflict]):
            with self.subTest(entries=entries), self.assertRaises(rollout.CatalogVerificationError):
                rollout.catalog_targets(json.dumps({"images": entries}))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / rollout.MIRROR_CATALOG
            catalog.parent.mkdir(parents=True)
            catalog.write_text(json.dumps({"images": [one, two]}))
            output = io.StringIO()
            with (patch.object(rollout, "ROOT", root), patch.object(rollout, "verify_main") as verify_main,
                  patch.object(rollout, "read_registry_auth", return_value={"password": "fixture"}),
                  patch.object(rollout.http.client, "HTTPSConnection", return_value=self.connection) as tls,
                  patch.object(rollout, "verify_mirror_target") as verify_target, contextlib.redirect_stdout(output)):
                verify_target.side_effect = [None, OSError("private remote response")]
                with self.assertRaisesRegex(rollout.CatalogVerificationError, r"entry 2 of 2$"):
                    rollout.verify_catalog(SHA, Path("/unused"))
                self.assertEqual(output.getvalue(), "")
                verify_target.side_effect = None
                verify_main.reset_mock()
                rollout.verify_catalog(SHA, Path("/unused"))
                self.assertEqual(verify_main.call_args_list, [unittest.mock.call(SHA)] * 2)
                tls.assert_called_with(rollout.REGISTRY_HOST, timeout=60)
                summary = json.loads(output.getvalue())
                self.assertEqual(summary["main_sha"], SHA)
                self.assertEqual(summary["verified_images"], 2)
                self.assertEqual(summary["catalog_sha256"], hashlib.sha256(catalog.read_bytes()).hexdigest())

    def test_cli_selects_readback_without_node_operations(self):
        args = ["talos-harbor-mirrors.py", "--verify-catalog", "--expected-sha", SHA,
                "--registry-auth-file", "/private/readback.json"]
        with patch.object(rollout, "verify_catalog") as verify, patch.object(rollout, "reconcile") as reconcile:
            with patch.object(sys, "argv", args), patch.object(rollout.signal, "signal"), patch.object(rollout.os, "umask"):
                rollout.main()
            verify.assert_called_once_with(SHA, Path("/private/readback.json"))
            reconcile.assert_not_called()
        for option in ([], ["--execute"], ["--node", "10.1.0.199"], ["--prepull-registry-runtime"]):
            invalid = args[:-2] if not option else args + option
            with (self.subTest(option=option), patch.object(sys, "argv", invalid), patch.object(rollout.signal, "signal"),
                  patch.object(rollout.os, "umask"), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit)):
                rollout.main()


class RegistryPrepullTest(unittest.TestCase):
    def test_active_harbor_pre_pull_requires_nine_verified_targets(self):
        aliases = set()
        pulls = []

        def run(*command, binary=False):
            if command[-2:] == ("image", "list"):
                return "NODE IMAGE DIGEST SIZE CREATED\n" + "\n".join(
                    f"acer {alias} sha256:abc 1MB now" for alias in aliases)
            if command[-2] == "pull":
                pulls.append(command[-1])
                aliases.add(command[-1])
                return ""
            raise AssertionError(command)

        with patch.object(rollout, "run", run), patch.object(rollout, "verify_main") as verify:
            rollout.prepull_active_harbor_runtime("10.1.0.199", True, SHA, Path("/private/talosconfig"))
            verify.assert_called_once_with(SHA)
        self.assertEqual(len(pulls), 9)
        self.assertTrue(all(image.startswith("harbor.stinkyboi.com/mirror/") and
                            "@sha256:" in image for image in pulls))

    def test_pre_pull_rejects_changed_image_scope_before_talos_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = Path(temporary) / "scripts/config/harbor-runtime-images.json"
            catalog.parent.mkdir(parents=True)
            source = "docker.io/goharbor/registry-photon:v2.15.4@sha256:" + "a" * 64
            catalog.write_text(json.dumps({"images": [{"source": source}, {"source": source}]}))
            with patch.object(rollout, "ROOT", Path(temporary)), patch.object(rollout, "run") as run:
                with self.assertRaises(RuntimeError):
                    rollout.prepull_registry_runtime("10.1.0.199", False, None, Path("/private/talosconfig"))
                run.assert_not_called()

    def test_pre_pull_requires_reviewed_main_and_exact_cached_digests(self):
        sources = [item["source"] for item in json.loads(
            (ROOT / "scripts/config/harbor-runtime-images.json").read_text())["images"]
            if "/registry-photon:" in item["source"] or "/harbor-registryctl:" in item["source"]]
        aliases = [source.replace(":v2.15.4@", "@") for source in sources]
        for mode in ("dry", "execute", "missing-after-pull", "cached"):
            with self.subTest(mode=mode):
                calls = []
                cached = set(aliases if mode == "cached" else ())

                def run(*command, binary=False):
                    calls.append(command)
                    if command[-2:] == ("image", "list"):
                        return "NODE IMAGE DIGEST SIZE CREATED\n" + "\n".join(
                            f"acer {alias} {alias.rsplit('@', 1)[1]} 1MB now" for alias in cached)
                    if command[-2] == "pull":
                        if mode != "missing-after-pull":
                            cached.add(command[-1].replace(":v2.15.4@", "@"))
                        return ""
                    raise AssertionError(f"unexpected command: {command}")

                with patch.object(rollout, "run", run), patch.object(rollout, "verify_main") as verify:
                    if mode == "missing-after-pull":
                        with self.assertRaises(RuntimeError):
                            rollout.prepull_registry_runtime("10.1.0.199", True, SHA, Path("/private/talosconfig"))
                    else:
                        rollout.prepull_registry_runtime("10.1.0.199", mode != "dry", SHA, Path("/private/talosconfig"))
                    self.assertEqual(verify.call_count, int(mode != "dry"))
                    self.assertEqual(sum(command[-2] == "pull" for command in calls),
                                     0 if mode in ("dry", "cached") else (1 if mode == "missing-after-pull" else 2))


if __name__ == "__main__":
    unittest.main()
