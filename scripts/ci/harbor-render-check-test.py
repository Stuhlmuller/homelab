#!/usr/bin/env python3
"""Fixtures exercise Kubernetes dependencies and Argo ordering, without Helm pins."""

import copy
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


SPEC = importlib.util.spec_from_file_location("harbor_render_check", Path(__file__).with_name("harbor-render-check.py"))
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def resource(kind, name, wave=0, hook=None, namespace="harbor", spec=None):
    annotations = {"argocd.argoproj.io/sync-wave": str(wave)}
    if hook:
        annotations["argocd.argoproj.io/hook"] = hook
    return {"apiVersion": "fixture/v1", "kind": kind,
            "metadata": {"name": name, "namespace": namespace, "annotations": annotations},
            "spec": spec or {}}


def workload(kind="Deployment", wave=0, hook=None, pod=None, name="consumer"):
    pod = copy.deepcopy(pod or {"containers": [{"name": "app", "image": "fixture"}]})
    if kind == "Pod":
        spec = pod
    elif kind == "CronJob":
        spec = {"jobTemplate": {"spec": {"template": {"spec": pod}}}}
    else:
        spec = {"template": {"spec": pod}}
    return resource(kind, name, wave, hook, spec=spec)


def harbor_pull_secret():
    secret = resource("ExternalSecret", CHECK.HARBOR_PULL_SECRET, wave=-5, spec={
        "refreshPolicy": "OnChange",
        "secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
        "target": {
            "name": CHECK.HARBOR_PULL_SECRET,
            "creationPolicy": "Owner",
            "deletionPolicy": "Retain",
            "template": {
                "engineVersion": "v2",
                "type": "kubernetes.io/dockerconfigjson",
                "data": {".dockerconfigjson": CHECK.HARBOR_PULL_TEMPLATE},
            },
        },
        "data": [{"secretKey": "password", "remoteRef": {
            "key": CHECK.HARBOR_PULL_PARAMETER,
            "conversionStrategy": "Default",
            "decodingStrategy": "None",
            "metadataPolicy": "None",
        }}],
    })
    secret["metadata"]["annotations"]["homelab.stuhlmuller.dev/generated-secret-revision"] = "v1"
    return secret


def volume_pod(kind, name):
    source = {"Secret": ("secret", "secretName"),
              "ConfigMap": ("configMap", "name"),
              "PersistentVolumeClaim": ("persistentVolumeClaim", "claimName")}[kind]
    return {"containers": [{"name": "app", "image": "fixture"}],
            "volumes": [{"name": "input", source[0]: {source[1]: name}}]}


def exclusive_batch_cronjob(name):
    rule = {
        "topologyKey": "kubernetes.io/hostname",
        "namespaceSelector": {},
        "labelSelector": {"matchLabels": {CHECK.EXCLUSIVE_BATCH_LABEL: "exclusive"}},
    }
    cronjob = resource("CronJob", name, spec={"jobTemplate": {"spec": {"template": {
        "metadata": {"labels": {CHECK.EXCLUSIVE_BATCH_LABEL: "exclusive"}},
        "spec": {
            "nodeSelector": {CHECK.BATCH_MEMORY_LABEL: "6gi-plus"},
            "affinity": {"podAntiAffinity": {
                "requiredDuringSchedulingIgnoredDuringExecution": [rule],
            }},
            "containers": [{"name": "job", "image": "fixture"}],
        },
    }}}})
    cronjob["metadata"]["labels"] = {CHECK.EXCLUSIVE_BATCH_LABEL: "exclusive"}
    return cronjob


class HarborRenderPrerequisites(unittest.TestCase):
    def test_initial_backup_requires_the_same_placement_as_scheduled_jobs(self):
        resources = [exclusive_batch_cronjob(name) for name in sorted(CHECK.HARBOR_BATCH_CRONJOBS)]
        initial = exclusive_batch_cronjob("harbor-postgres-backup-initial")
        initial["kind"] = "Job"
        initial["spec"] = initial["spec"]["jobTemplate"]["spec"]
        self.assertTrue(any("exactly one Job harbor/harbor-postgres-backup-initial" in error
                            for error in CHECK.batch_placement_errors(resources)))
        self.assertEqual(CHECK.batch_placement_errors([*resources, initial]), [])
        for key in ("affinity", "nodeSelector"):
            with self.subTest(key=key):
                changed = copy.deepcopy(initial)
                del changed["spec"]["template"]["spec"][key]
                self.assertTrue(CHECK.batch_placement_errors([*resources, changed]))

    def test_recurring_backup_and_scan_fail_closed_without_batch_guards(self):
        for name in sorted(CHECK.HARBOR_BATCH_CRONJOBS):
            with self.subTest(job=name, guard="cronjob label"):
                cronjob = exclusive_batch_cronjob(name)
                del cronjob["metadata"]["labels"][CHECK.EXCLUSIVE_BATCH_LABEL]
                self.assertTrue(any("shared exclusive batch" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))
            with self.subTest(job=name, guard="node selector"):
                cronjob = exclusive_batch_cronjob(name)
                cronjob["spec"]["jobTemplate"]["spec"]["template"]["spec"]["nodeSelector"] = {}
                self.assertTrue(any("6gi-plus" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))
            with self.subTest(job=name, guard="pod label"):
                cronjob = exclusive_batch_cronjob(name)
                del cronjob["spec"]["jobTemplate"]["spec"]["template"]["metadata"]["labels"][
                    CHECK.EXCLUSIVE_BATCH_LABEL
                ]
                self.assertTrue(any("Pod template" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))
            with self.subTest(job=name, guard="anti-affinity"):
                cronjob = exclusive_batch_cronjob(name)
                cronjob["spec"]["jobTemplate"]["spec"]["template"]["spec"]["affinity"] = {}
                self.assertTrue(any("cross-namespace hostname anti-affinity" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))
            with self.subTest(job=name, guard="extra anti-affinity term"):
                cronjob = exclusive_batch_cronjob(name)
                terms = cronjob["spec"]["jobTemplate"]["spec"]["template"]["spec"]["affinity"][
                    "podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
                terms.append({"topologyKey": "topology.kubernetes.io/zone", "labelSelector": {"matchLabels": {}}})
                self.assertTrue(any("cross-namespace hostname anti-affinity" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))
            with self.subTest(job=name, guard="additional affinity"):
                cronjob = exclusive_batch_cronjob(name)
                cronjob["spec"]["jobTemplate"]["spec"]["template"]["spec"]["affinity"]["nodeAffinity"] = {}
                self.assertTrue(any("cross-namespace hostname anti-affinity" in error
                                    for error in CHECK.batch_placement_errors([cronjob])))

    def test_recurring_backup_and_scan_must_each_be_rendered_once(self):
        backup = exclusive_batch_cronjob("harbor-postgres-backup")
        scan = exclusive_batch_cronjob("harbor-scan-backfill")
        self.assertTrue(any("exactly one CronJob harbor/harbor-scan-backfill" in error
                            for error in CHECK.batch_placement_errors([backup])))
        self.assertTrue(any("exactly one CronJob harbor/harbor-postgres-backup" in error
                            for error in CHECK.batch_placement_errors([backup, backup, scan])))

    def test_postgres_requires_qnap_claim_and_guest_identity(self):
        pod = volume_pod("PersistentVolumeClaim", "harbor-postgres-qnap")
        pod["volumes"][0]["name"] = "data"
        pod["securityContext"] = {"runAsUser": 65534, "runAsGroup": 65534, "fsGroup": 65534}
        self.assertEqual(CHECK.postgres_storage_errors([
            workload("StatefulSet", name="harbor-postgres", pod=pod),
        ]), [])
        pod["volumes"][0]["persistentVolumeClaim"]["claimName"] = "harbor-postgres-local"
        self.assertIn("QNAP claim", CHECK.postgres_storage_errors([
            workload("StatefulSet", name="harbor-postgres", pod=pod),
        ])[0])
        pod["volumes"][0]["persistentVolumeClaim"]["claimName"] = "harbor-postgres-qnap"
        pod["securityContext"]["runAsUser"] = 999
        self.assertIn("guest UID and GID", CHECK.postgres_storage_errors([
            workload("StatefulSet", name="harbor-postgres", pod=pod),
        ])[0])

    def test_maintenance_sources_must_switch_together(self):
        source_check = Path(__file__).with_name("harbor-check.sh")
        base = '"$values/clusters/homelab/apps/harbor/values.yaml"'
        fence = '"$values/clusters/homelab/apps/harbor/maintenance-fence.values.yaml"'
        with tempfile.TemporaryDirectory() as directory:
            stack = Path(directory, "IaC/homelab/us-west-2/apps/harbor/stack.hcl")
            stack.parent.mkdir(parents=True)
            for helm_fenced, kustomize_fenced in ((False, False), (True, True), (True, False), (False, True)):
                with self.subTest(helm=helm_fenced, kustomize=kustomize_fenced):
                    values = ", ".join((base, fence)) if helm_fenced else base
                    component = '  components = ["maintenance-fence"]\n' if kustomize_fenced else ""
                    stack.write_text(f"  valueFiles = [{values}]\n{component}")
                    result = subprocess.run(["bash", str(source_check), "--source-only"], cwd=directory,
                                            text=True, capture_output=True, check=False)
                    self.assertEqual(result.returncode, int(helm_fenced != kustomize_fenced), result.stderr)

    def test_maintenance_fence_rejects_unfenced_or_missing_resources(self):
        fenced = [
            resource("Deployment", "harbor-core", spec={"replicas": 0}),
            resource("Deployment", "harbor-registry", spec={"replicas": 0}),
            resource("Deployment", "harbor-jobservice", spec={"replicas": 0}),
            resource("Deployment", "harbor-exporter", spec={"replicas": 0}),
            resource("StatefulSet", "harbor-postgres", spec={"replicas": 1}),
            resource("CronJob", "harbor-postgres-backup", spec={"suspend": True}),
            resource("CronJob", "harbor-scan-backfill", spec={"suspend": True}),
            resource("Job", "harbor-bootstrap", hook="Skip"),
            resource("Job", "harbor-postgres-backup-initial", hook="Skip"),
        ]
        self.assertEqual(CHECK.maintenance_fence_errors(fenced), [])
        for manifest in fenced:
            _, _, name = CHECK.identity(manifest)
            with self.subTest(name=name):
                rest = [item for item in fenced if item is not manifest]
                self.assertIn(name, CHECK.maintenance_fence_errors(rest)[0])
                self.assertIn(name, CHECK.maintenance_fence_errors([*fenced, manifest])[0])
                active = copy.deepcopy(manifest)
                if active["kind"] == "Job":
                    active["metadata"]["annotations"]["argocd.argoproj.io/hook"] = "PostSync"
                elif active["kind"] == "CronJob":
                    active["spec"]["suspend"] = False
                else:
                    active["spec"]["replicas"] = 1 - active["spec"]["replicas"]
                self.assertIn(name, CHECK.maintenance_fence_errors([*rest, active])[0])

    def test_proxy_cache_adapter_must_be_in_both_rendered_allowlists(self):
        core = resource("ConfigMap", "harbor-core")
        bootstrap = resource("ConfigMap", "harbor-bootstrap")
        cache_key = "PERMITTED_REGISTRY_TYPES_FOR_PROXY_CACHE"
        adapter_key = "REPLICATION_ADAPTER_WHITELIST"
        core["data"] = {cache_key: "docker-hub,docker-registry",
                        adapter_key: "docker-hub,docker-registry"}
        bootstrap["data"] = {
            "bootstrap.py": 'PROXY_CACHES = {"proxy-quay": ("https://quay.io", "docker-registry")}',
        }
        resources = [core, bootstrap]
        self.assertEqual(CHECK.proxy_cache_adapter_errors(resources), [])
        for key in (cache_key, adapter_key):
            with self.subTest(key=key):
                invalid = copy.deepcopy(resources)
                invalid[0]["data"][key] = "docker-hub"
                self.assertIn("proxy-quay", CHECK.proxy_cache_adapter_errors(invalid)[0])
        bootstrap["data"]["bootstrap.py"] = bootstrap["data"]["bootstrap.py"].replace(
            '"docker-registry"', '"quay"')
        self.assertIn("rendered allowlists: quay", CHECK.proxy_cache_adapter_errors(resources)[0])

    def test_isolated_proxy_readers_include_api_defaults(self):
        source = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/external-secrets/isolated-readers.yaml"
        readers = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", '[select(.kind == "ExternalSecret")]', str(source)], timeout=10))
        self.assertTrue(readers)
        agentbox = source.parents[1] / "agentbox-foundation/harbor-pull.yaml"
        provisioner, = json.loads(subprocess.check_output([
            "yq", "ea", "-o=json",
            '[select(.kind == "ExternalSecret" and .metadata.namespace == "agentbox-storage")]',
            str(agentbox),
        ], timeout=10))
        self.assertEqual(provisioner["metadata"]["name"], "harbor-proxy-dockerhub-pull")
        for reader in [*readers, provisioner]:
            with self.subTest(namespace=reader["metadata"]["namespace"]):
                spec = reader["spec"]
                target = spec["target"]
                self.assertEqual(target["deletionPolicy"], "Retain")
                self.assertEqual(target["template"]["engineVersion"], "v2")
                entry, = spec["data"]
                self.assertEqual(entry["remoteRef"], {
                    "key": reader["metadata"]["name"], "property": ".dockerconfigjson",
                    "conversionStrategy": "Default", "decodingStrategy": "None", "metadataPolicy": "None",
                })

    def test_proxy_reader_precedes_tokenless_workloads(self):
        root = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/harbor"
        sources = ("proxy-pull", "bootstrap-job", "backup-job", "backup-cronjob",
                   "scan-backfill-cronjob", "vulnerability-exporter")
        resources = json.loads(subprocess.check_output(
            ["yq", "ea", "-o=json", "[.]", *(str(root / (s + ".yaml")) for s in sources)], timeout=10))
        secret = resources[0]
        repo = "harbor.stinkyboi.com/proxy-dockerhub/goharbor/valkey-photon"
        image = repo + "@sha256:" + "b" * 64
        pod = {"serviceAccountName": "harbor-valkey", "automountServiceAccountToken": False,
               "containers": [{"image": image, "imagePullPolicy": "IfNotPresent"}]}

        resources.append(workload("StatefulSet", name="harbor-redis", pod=pod))
        pod = CHECK.pod_spec(resources[-1])

        portal_image = (
            "harbor.stinkyboi.com/proxy-dockerhub/goharbor/harbor-portal:v2.15.2"
            "@sha256:b811b67f7a7f6f1614e4bdf7478b207d13e8aa3f815ff6ad84f216a5098d213d"
        )
        resources.append(workload(name="harbor-portal", wave=0, pod={
            "serviceAccountName": "harbor-portal", "automountServiceAccountToken": False,
            "containers": [{"name": "portal", "image": portal_image,
                            "imagePullPolicy": "IfNotPresent"}],
        }))

        def errors():
            return CHECK.proxy_pull_errors(resources)

        self.assertEqual(errors(), [])
        portal = next(CHECK.pod_spec(resource) for resource in resources
                      if resource["kind"] == "Deployment" and resource["metadata"]["name"] == "harbor-portal")
        portal_account = next(resource for resource in resources
                              if resource["kind"] == "ServiceAccount"
                              and resource["metadata"]["name"] == "harbor-portal")
        for update in (
            {"image": portal_image.replace("proxy-dockerhub", "mirror")},
            {"imagePullPolicy": "Always"},
        ):
            original = dict(portal["containers"][0])
            portal["containers"][0].update(update)
            self.assertTrue(errors())
            portal["containers"][0] = original
        portal["serviceAccountName"] = "harbor"
        self.assertTrue(errors())
        portal["serviceAccountName"] = "harbor-portal"
        portal_account["automountServiceAccountToken"] = True
        self.assertTrue(errors())
        portal_account["automountServiceAccountToken"] = False
        self.assertEqual(errors(), [])
        for resource in (r for r in resources if r["kind"] in {"Job", "CronJob", "Deployment"}):
            spec = CHECK.pod_spec(resource)
            original = spec["containers"][0]["image"]
            spec["containers"][0]["image"] = original.replace("harbor.stinkyboi.com/proxy-dockerhub", "docker.io")
            self.assertTrue(errors())
            spec["containers"][0]["image"] = original
            spec["containers"][0]["imagePullPolicy"] = "Always"
            self.assertTrue(errors())
            spec["containers"][0]["imagePullPolicy"] = "IfNotPresent"
            account = spec["serviceAccountName"]
            spec["serviceAccountName"] = "harbor"
            self.assertTrue(errors())
            spec["serviceAccountName"] = account
        self.assertEqual(errors(), [])
        for invalid in (repo + ":latest", image.replace("proxy-dockerhub", "proxy-quay"),
                        image.replace("harbor.stinkyboi.com/proxy-dockerhub", "docker.io")):
            pod["containers"][0]["image"] = invalid
            self.assertTrue(errors())
        pod["containers"][0]["image"] = image
        pod["containers"][0]["imagePullPolicy"] = "Always"
        self.assertTrue(errors())
        pod["containers"][0]["imagePullPolicy"] = "IfNotPresent"
        pod["serviceAccountName"] = "default"
        self.assertTrue(errors())
        pod["serviceAccountName"] = "harbor-valkey"
        secret["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] = "1"
        self.assertTrue(errors())

    def test_required_volume_resources_must_exist(self):
        for kind in CHECK.PREREQUISITES:
            with self.subTest(kind=kind):
                errors = CHECK.validate([workload(pod=volume_pod(kind, "missing"))])
                self.assertTrue(any(f"{kind} harbor/missing" in error for error in errors))

    def test_prerequisite_in_another_namespace_does_not_satisfy_reference(self):
        resources = [workload(pod=volume_pod("Secret", "shared")),
                     resource("Secret", "shared", namespace="another")]
        self.assertTrue(CHECK.validate(resources))

    def test_later_wave_cannot_supply_required_volume(self):
        for kind in CHECK.PREREQUISITES:
            with self.subTest(kind=kind):
                resources = [workload(wave=-2, pod=volume_pod(kind, "input")),
                             resource(kind, "input", wave=-1)]
                self.assertTrue(any("before its producer" in error for error in CHECK.validate(resources)))

    def test_same_or_earlier_wave_is_valid(self):
        for wave in (-5, 0):
            resources = [workload(pod=volume_pod("ConfigMap", "input")),
                         resource("ConfigMap", "input", wave=wave)]
            self.assertEqual(CHECK.validate(resources), [])

    def test_postsync_workload_can_use_high_wave_normal_resource(self):
        resources = [workload(kind="Job", wave=-5, hook="PostSync", pod=volume_pod("ConfigMap", "input")),
                     resource("ConfigMap", "input", wave=100)]
        self.assertEqual(CHECK.validate(resources), [])

    def test_postsync_producer_cannot_satisfy_normal_workload(self):
        resources = [workload(wave=10, pod=volume_pod("Secret", "input")),
                     resource("Secret", "input", wave=-100, hook="PostSync")]
        self.assertTrue(any("before its producer" in error for error in CHECK.validate(resources)))

    def test_controller_generated_secrets_satisfy_consumers(self):
        pod = volume_pod("Secret", "runtime-secret")
        pod["volumes"].append({"name": "signing", "secret": {"secretName": "signing-secret"}})
        resources = [workload(pod=pod),
                     resource("ExternalSecret", "runtime", wave=-5,
                              spec={"target": {"name": "runtime-secret"}}),
                     resource("Certificate", "signing", wave=-4,
                              spec={"secretName": "signing-secret"})]
        self.assertEqual(CHECK.validate(resources), [])

    def test_external_secret_default_target_name_is_supported(self):
        resources = [workload(pod=volume_pod("Secret", "runtime")),
                     resource("ExternalSecret", "runtime", wave=-1)]
        self.assertEqual(CHECK.validate(resources), [])

    def test_noncreating_external_secret_cannot_bootstrap_secret(self):
        for policy in ("Merge", "None"):
            resources = [workload(pod=volume_pod("Secret", "runtime")),
                         resource("ExternalSecret", "runtime", wave=-1,
                                  spec={"target": {"creationPolicy": policy}})]
            self.assertTrue(CHECK.validate(resources))

    def test_controller_order_must_also_precede_consumer(self):
        resources = [workload(wave=-2, pod=volume_pod("Secret", "signing-secret")),
                     resource("Certificate", "signing", wave=-1,
                              spec={"secretName": "signing-secret"})]
        self.assertTrue(any("before its producer" in error for error in CHECK.validate(resources)))

    def test_environment_references_are_checked_in_init_and_regular_containers(self):
        for container_field in ("containers", "initContainers"):
            for ref_field, kind in (("secretKeyRef", "Secret"), ("configMapKeyRef", "ConfigMap")):
                with self.subTest(container_field=container_field, ref_field=ref_field):
                    pod = {"containers": [{"name": "app", "image": "fixture"}]}
                    pod[container_field] = [{"name": "uses-input", "image": "fixture", "env": [
                        {"name": "SETTING", "valueFrom": {ref_field: {"name": "input", "key": "value"}}}
                    ]}]
                    self.assertTrue(CHECK.validate([workload(pod=pod)]))
                    self.assertEqual(CHECK.validate([workload(pod=pod), resource(kind, "input")]), [])

    def test_envfrom_and_projected_sources_are_checked(self):
        pod = {"containers": [{"name": "app", "image": "fixture", "envFrom": [
            {"secretRef": {"name": "settings"}}, {"configMapRef": {"name": "defaults"}}
        ]}], "volumes": [{"name": "bundle", "projected": {"sources": [
            {"secret": {"name": "token"}}, {"configMap": {"name": "configuration"}}
        ]}}]}
        errors = CHECK.validate([workload(pod=pod)])
        self.assertEqual(len(errors), 4)

    def test_optional_refs_do_not_block_bootstrap(self):
        pod = {"containers": [{"name": "app", "image": "fixture", "envFrom": [
            {"secretRef": {"name": "optional", "optional": True}}
        ], "env": [{"name": "SETTING", "valueFrom": {
            "configMapKeyRef": {"name": "optional", "key": "value", "optional": True}
        }}]}], "volumes": [{"name": "optional", "secret": {
            "secretName": "optional", "optional": True
        }}, {"name": "projected", "projected": {"sources": [
            {"configMap": {"name": "optional", "optional": True}}
        ]}}]}
        self.assertEqual(CHECK.validate([workload(pod=pod)]), [])

    def test_cronjob_and_statefulset_templates_are_checked(self):
        for kind in ("CronJob", "StatefulSet", "Job", "DaemonSet", "Pod"):
            with self.subTest(kind=kind):
                self.assertTrue(CHECK.validate([workload(kind=kind, pod=volume_pod("Secret", "missing"))]))

    def test_skipped_resource_is_not_a_prerequisite(self):
        resources = [workload(pod=volume_pod("ConfigMap", "input")),
                     resource("ConfigMap", "input", hook="Skip")]
        self.assertTrue(CHECK.validate(resources))

    def test_empty_render_is_not_success(self):
        self.assertTrue(CHECK.validate([]))

    def test_enrolled_harbor_image_requires_verified_receipt(self):
        resources = [workload(pod={"containers": [{
            "name": "app", "image": "harbor.stinkyboi.com/homelab/pilot:latest"
        }]})]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            state = root / "state.json"
            config.write_text(json.dumps({
                "images": [{"image_id": "pilot", "destination":
                            "harbor.stinkyboi.com/homelab/pilot:latest"}],
                "consumers": [{"image_id": "pilot", "automation_status": "enrolled"}],
            }))
            state.write_text(json.dumps({"receipts": {}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))
            state.write_text(json.dumps({"receipts": {"pilot": {
                "destination_ref": "harbor.stinkyboi.com/homelab/pilot:latest",
                "consumer_access": True,
            }}}))
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [])

    def test_staged_native_harbor_pull_secret_is_scoped(self):
        secret = harbor_pull_secret()
        resources = [secret]
        self.assertEqual(CHECK.harbor_pull_secret_errors(resources), [])
        secret["metadata"]["annotations"].pop("homelab.stuhlmuller.dev/generated-secret-revision")
        errors = CHECK.harbor_pull_secret_errors(resources)
        self.assertTrue(any("revision refresh" in error for error in errors))
        secret = harbor_pull_secret()
        resources[0] = secret
        secret["spec"]["data"] = []
        errors = CHECK.harbor_pull_secret_errors(resources)
        self.assertTrue(any("read only" in error for error in errors))

    def test_staged_native_harbor_pull_secret_cannot_disappear(self):
        errors = CHECK.harbor_pull_secret_errors([])
        self.assertTrue(any("expected one ExternalSecret" in error for error in errors))

    def test_harbor_pull_secret_is_never_mounted_or_injected(self):
        pod = {"containers": [{"name": "app", "image": "fixture"}],
               "imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}]}
        resources = [workload(name="harbor-vulnerability-exporter", pod=pod), harbor_pull_secret()]
        cases = {
            "mount": (lambda value: value.setdefault("volumes", []).append({
                "name": "pull", "secret": {"secretName": CHECK.HARBOR_PULL_SECRET}}), "must not mount"),
            "environment": (lambda value: value["containers"][0].setdefault("envFrom", []).append({
                "secretRef": {"name": CHECK.HARBOR_PULL_SECRET}}), "must not expose"),
            "proxy mount": (lambda value: value.setdefault("volumes", []).append({
                "name": "pull", "secret": {"secretName": CHECK.DOCKERHUB_READER_NAME}}), "must not mount"),
            "proxy environment": (lambda value: value["containers"][0].setdefault("envFrom", []).append({
                "secretRef": {"name": CHECK.DOCKERHUB_READER_NAME}}), "must not expose"),
            "init environment": (lambda value: value.setdefault("initContainers", []).append({
                "name": "leak", "env": [{"name": "PULL", "valueFrom": {
                    "secretKeyRef": {"name": CHECK.HARBOR_PULL_SECRET, "key": ".dockerconfigjson"}}}]}), "must not expose"),
            "ephemeral environment": (lambda value: value.setdefault("ephemeralContainers", []).append({
                "name": "leak", "env": [{"name": "PULL", "valueFrom": {
                    "secretKeyRef": {"name": CHECK.HARBOR_PULL_SECRET, "key": ".dockerconfigjson"}}}]}), "must not expose"),
        }
        for name, (mutate, expected) in cases.items():
            with self.subTest(name=name):
                changed = copy.deepcopy(resources)
                mutate(changed[0]["spec"]["template"]["spec"])
                errors = CHECK.harbor_pull_secret_errors(changed)
                self.assertTrue(any(expected in error for error in errors))

    def test_ecr_core_requires_independent_credentials_before_startup(self):
        core = workload(name="harbor-core", pod={"containers": [{"name": "core", "image":
            f"{CHECK.ECR_REGISTRY}/homelab-harbor-core@sha256:{'a' * 64}"}]})
        self.assertEqual(CHECK.bootstrap_auth_errors([]), [])
        self.assertIn("requires the reader", CHECK.bootstrap_auth_errors([core])[0])
        reader = resource("ExternalSecret", CHECK.ECR_READER, wave=-5,
                          spec={"secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"}})
        generator = resource("ECRAuthorizationToken", CHECK.ECR_PULL, wave=-4)
        pull = resource("ExternalSecret", CHECK.ECR_PULL, wave=-3)
        account = resource("ServiceAccount", CHECK.ECR_ACCOUNT, wave=-2)
        self.assertIn("dedicated SSM reader", CHECK.bootstrap_auth_errors([core, reader, generator, pull, account])[0])
        account["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] = "1"
        self.assertIn("before the Core workload", CHECK.bootstrap_auth_errors([core, reader, generator, pull, account])[0])

    def test_ecr_reader_must_declare_server_defaults(self):
        source = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/harbor/core-bootstrap-pull.yaml"
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "-I=0", "[.]", str(source)]))
        self.assertEqual(CHECK.bootstrap_auth_errors(resources), [])
        reader = next(item["spec"] for item in resources if item["metadata"]["name"] == CHECK.ECR_READER)
        fields = [(reader["target"], "deletionPolicy")]
        fields.extend((item["remoteRef"], field) for item in reader["data"]
                      for field in ("conversionStrategy", "decodingStrategy", "metadataPolicy"))
        for mapping, field in fields:
            with self.subTest(field=field):
                candidate = dict(mapping)
                mapping.pop(field, None)
                try:
                    self.assertTrue(any("explicit ExternalSecret API defaults" in error
                                        for error in CHECK.bootstrap_auth_errors(resources)))
                finally:
                    mapping.update(candidate)

    def test_staged_core_harbor_service_account_is_tokenless_and_pull_only(self):
        source = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/harbor/core-pull.yaml"
        account = json.loads(subprocess.check_output(["yq", "-o=json", ".", str(source)]))
        self.assertEqual(CHECK.core_harbor_pull_errors([account]), [])
        self.assertTrue(CHECK.core_harbor_pull_errors([]))
        for changes in (
            {"automountServiceAccountToken": True},
            {"imagePullSecrets": [{"name": CHECK.ECR_PULL}]},
            {"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}, {"name": CHECK.ECR_PULL}]},
            {"secrets": [{"name": CHECK.HARBOR_PULL_SECRET}]},
        ):
            with self.subTest(changes=changes):
                self.assertIn("with only the harbor-pull", CHECK.core_harbor_pull_errors([{**account, **changes}])[0])

        account["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] = "-5"
        self.assertIn("at sync wave -2", CHECK.core_harbor_pull_errors([account])[0])

    def test_harbor_hosted_core_requires_its_service_account_before_startup(self):
        account = resource("ServiceAccount", CHECK.CORE_ACCOUNT, wave=-2)
        account.update(automountServiceAccountToken=False, imagePullSecrets=[{"name": CHECK.HARBOR_PULL_SECRET}])
        pod = {
            "serviceAccountName": CHECK.CORE_ACCOUNT,
            "automountServiceAccountToken": False,
            "containers": [{"name": "core", "image": f"{CHECK.CORE_REPOSITORY}:stable@sha256:{'a' * 64}"}],
        }
        core = workload(name="harbor-core", pod=pod)
        self.assertEqual(CHECK.core_harbor_pull_errors([account, core]), [])
        for changes in (
            {"serviceAccountName": CHECK.ECR_ACCOUNT},
            {"serviceAccountName": "harbor"},
            {"serviceAccountName": None},
            {"automountServiceAccountToken": True},
            {"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}]},
            {"imagePullSecrets": [{"name": CHECK.ECR_PULL}]},
        ):
            with self.subTest(changes=changes):
                candidate = workload(name="harbor-core", pod={**pod, **changes})
                errors = CHECK.core_harbor_pull_errors([account, candidate])
                self.assertIn("its dedicated tokenless ServiceAccount", errors[0])
        early_core = workload(name="harbor-core", wave=-2, pod=pod)
        self.assertIn("must start after", CHECK.core_harbor_pull_errors([account, early_core])[0])

        pod["serviceAccountName"] = CHECK.ECR_ACCOUNT
        pod["containers"][0]["image"] = f"{CHECK.ECR_REGISTRY}/homelab-harbor-core@sha256:{'b' * 64}"
        self.assertEqual(CHECK.core_harbor_pull_errors([account, workload(name="harbor-core", pod=pod)]), [])

    def test_enrolled_native_harbor_image_requires_harbor_pull(self):
        image = "harbor.stinkyboi.com/homelab/chainguard-python:latest"
        pod = {"containers": [{"name": "app", "image": image}]}
        resources = [workload(name="harbor-vulnerability-exporter", pod=pod)]
        rendered_pod = resources[0]["spec"]["template"]["spec"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            state = root / "state.json"
            config.write_text(json.dumps({
                "images": [{"image_id": "chainguard-python", "source": "cgr.dev/chainguard/python:latest",
                            "destination": image}],
                "consumers": [{"image_id": "chainguard-python", "automation_status": "enrolled"}],
            }))
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "destination_ref": image, "consumer_access": True,
            }}}))
            errors = CHECK.receipt_errors(resources, config, state)
            self.assertTrue(any("must pull native Harbor images" in error for error in errors))
            rendered_pod["imagePullSecrets"] = [{"name": "wrong"}]
            errors = CHECK.receipt_errors(resources, config, state)
            self.assertTrue(any("must pull native Harbor images" in error for error in errors))
            rendered_pod["imagePullSecrets"] = [{"name": CHECK.HARBOR_PULL_SECRET}]
            self.assertFalse(any("must pull native Harbor images" in error for error in
                                 CHECK.receipt_errors(resources, config, state)))

    def test_enrolled_native_chainguard_image_requires_protected_evidence(self):
        resources = [workload(pod={"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}], "containers": [{
            "name": "app", "image": "harbor.stinkyboi.com/homelab/chainguard/python:latest"
        }]})]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            state = root / "state.json"
            configured = json.loads(CHECK.DEFAULT_AUTOMATION.read_text())
            next(consumer for consumer in configured["consumers"]
                 if consumer["image_id"] == "chainguard-python")["automation_status"] = "enrolled"
            next(consumer for consumer in configured["consumers"]
                 if consumer["image_id"] == "chainguard-python")["migration_status"] = "migrated"
            config.write_text(json.dumps(configured))
            state.write_text(json.dumps({"receipts": {}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "destination_ref": "harbor.stinkyboi.com/homelab/chainguard/python:latest",
                "consumer_access": True,
            }}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))

            plan = next(plan for plan in CHECK.NATIVE_RECEIPT.build_plan(
                configured,
                CHECK.NATIVE_RECEIPT.read_json(CHECK.DEFAULT_CHAINGUARD_REPLICATION),
                CHECK.NATIVE_RECEIPT.read_json(CHECK.DEFAULT_CHAINGUARD_CATALOG),
            ) if plan["image_id"] == "chainguard-python")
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
            state.write_text(json.dumps({"receipts": {"chainguard-python": receipt}}))
            resources = [workload(pod={"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}], "containers": [{
                "name": "app",
                "image": f'{plan["destination_repository"]}@{plan["source_digest"]}',
            }]})]
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [
                "Native Chainguard consumer requires protected workflow evidence: chainguard-python"
            ])

            provenance = {
                "repository": "Stuhlmuller/homelab",
                "workflow_path": ".github/workflows/harbor-native-chainguard-receipt.yml",
                "workflow_id": 1,
                "run_id": 2,
                "artifact_id": 3,
                "artifact_sha256": "sha256:" + "c" * 64,
            }
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "receipt": receipt, "provenance": provenance,
            }}}))
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [])

            candidate = next(consumer for consumer in configured["consumers"]
                             if consumer["image_id"] == "chainguard-python")
            candidate["automation_status"] = "not-enrolled"
            candidate["migration_status"] = "candidate"
            config.write_text(json.dumps(configured))
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [
                "Native Chainguard reference lacks migrated status: chainguard-python"
            ])
            candidate["migration_status"] = "migrated"
            config.write_text(json.dumps(configured))

            resources[0]["spec"]["template"]["spec"]["containers"].append({
                "name": "unverified-copy",
                "image": plan["destination_ref"],
            })
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [
                "Native Chainguard consumer requires protected workflow evidence: chainguard-python"
            ])
            resources[0]["spec"]["template"]["spec"]["containers"].pop()

            provenance["run_id"] = "invalid"
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "receipt": receipt, "provenance": provenance,
            }}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))
            provenance["run_id"] = 2

            next(consumer for consumer in configured["consumers"]
                 if consumer["image_id"] == "chainguard-python")["automation_status"] = "not-enrolled"
            next(consumer for consumer in configured["consumers"]
                 if consumer["image_id"] == "chainguard-python")["migration_status"] = "migrated"
            config.write_text(json.dumps(configured))
            state.write_text(json.dumps({"receipts": {}}))
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [
                "Native Chainguard consumer requires protected workflow evidence: chainguard-python"
            ])
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "receipt": receipt, "provenance": provenance,
            }}}))
            self.assertEqual(CHECK.receipt_errors(resources, config, state), [])

            resources = [workload(pod={"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}], "containers": [{
                "name": "app", "image": plan["destination_ref"],
            }]})]
            self.assertTrue(CHECK.receipt_errors(resources, config, state))

            resources = [workload(pod={"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}], "containers": [{
                "name": "app", "image": f'{plan["destination_repository"]}@sha256:{"0" * 64}',
            }]})]
            self.assertTrue(CHECK.receipt_errors(resources, config, state))

            resources = [workload(pod={"imagePullSecrets": [{"name": CHECK.HARBOR_PULL_SECRET}], "containers": [{
                "name": "app",
                "image": f'{plan["destination_repository"]}@{plan["source_digest"]}',
            }]})]
            receipt["config_digest"] = "sha256:" + "0" * 64
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "receipt": receipt, "provenance": provenance,
            }}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))

            receipt["config_digest"] = plan["config_digest"]
            receipt["source_digest"] = "sha256:" + "0" * 64
            state.write_text(json.dumps({"receipts": {"chainguard-python": {
                "receipt": receipt, "provenance": provenance,
            }}}))
            self.assertTrue(CHECK.receipt_errors(resources, config, state))

if __name__ == "__main__":
    unittest.main()
