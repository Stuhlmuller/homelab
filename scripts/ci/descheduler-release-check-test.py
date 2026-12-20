#!/usr/bin/env python3
"""Offline counterexamples for the read-only one-eviction activation check."""
import copy
import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import os
import runpy
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("release", Path(__file__).with_name("descheduler-release-check.py"))
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)
DATAPLANE = runpy.run_path(str(Path(__file__).with_name("octelium-dataplane-plan-check.py")))
NOW = datetime.now(timezone.utc)
STAMP = NOW.isoformat()
MIB = 1024 ** 2


def pod(name, node="acer", owner="replicas", kind="ReplicaSet"):
    return {"metadata": {"name": name, "namespace": "fixture", "uid": name,
                         "ownerReferences": [{"kind": kind, "uid": owner, "controller": True}]},
            "spec": {"nodeName": node, "containers": [{"name": "app", "resources": {
                "requests": {"memory": "128Mi"}, "limits": {"memory": "256Mi"}}}]},
            "status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}]}}


def fixture():
    nodes, leases, summaries = [], [], {}
    pods = [pod("one"), pod("two")]
    for item in pods:
        item["metadata"]["labels"] = {release.POLICY["PORTABLE_LABEL"]: "portable"}
    for name in sorted(release.NODES):
        nodes.append({"metadata": {"name": name, "uid": name, "labels": {"kubernetes.io/hostname": name}},
                      "spec": {}, "status": {"nodeInfo": {"bootID": name}, "allocatable": {"memory": "2Gi"},
                      "capacity": {"memory": "2Gi"},
                      "conditions": [{"type": kind, "status": status, "lastHeartbeatTime": STAMP} for kind, status in (
                          ("Ready", "True"), ("MemoryPressure", "False"),
                          ("DiskPressure", "False"), ("PIDPressure", "False"))]}})
        leases.append({"metadata": {"name": name, "uid": "lease-" + name,
                                    "ownerReferences": [{"kind": "Node", "uid": name}]},
                       "spec": {"holderIdentity": name, "renewTime": STAMP}})
        summaries[name] = {"node": {"nodeName": name, "memory": {"time": STAMP, "availableBytes": 1024 * MIB}},
                           "pods": [{"podRef": {key: p["metadata"][key] for key in ("name", "namespace", "uid")},
                                     "memory": {"time": STAMP, "workingSetBytes": 128 * MIB}}
                                    for p in pods if p["spec"]["nodeName"] == name]}
    return nodes, leases, pods, [], [], summaries


def job_template():
    template = pod("template")
    template["spec"].pop("nodeName")
    return template


def cron_fixture():
    data = fixture()
    template = job_template()
    data[3].append({"metadata": {"name": "backup", "namespace": "fixture", "uid": "cron"},
                    "spec": {"concurrencyPolicy": "Forbid", "jobTemplate": {"spec": {"template": template}}}})
    return data


def exclusive_fixture():
    data = cron_fixture()
    first = data[3][0]
    template = first["spec"]["jobTemplate"]["spec"]["template"]
    template["metadata"]["labels"] = {release.BATCH_LABEL: "exclusive"}
    template["spec"]["affinity"] = copy.deepcopy(release.BATCH_AFFINITY)
    second = copy.deepcopy(first)
    second["metadata"].update(namespace="other", uid="other")
    data[3].append(second)
    return data


class Activation(unittest.TestCase):
    def test_activation_requires_safe_values_and_explicit_override(self):
        values = {"kind": "CronJob", "suspend": True, "schedule": "*/30 * * * *", "startingDeadlineSeconds": 120}
        release.validate_values(values)
        for unsafe in ({"kind": "Deployment"}, {"suspend": False}, {"suspend": "true"},
                       {"schedule": "*/2 * * * *"}, {"startingDeadlineSeconds": 0}):
            with self.subTest(values=unsafe), self.assertRaises(ValueError):
                release.validate_values({**values, **unsafe})

        catalog = json.loads(release.CHARTS["MANIFEST"].read_bytes())
        fixture, = [row for row in catalog["charts"] if row["chart"] == "descheduler"]
        manifest = {"metadata": {"name": "descheduler"}, "spec": {
            "destination": {"namespace": "kube-system"},
            "sources": [
                {"chart": "descheduler", "repoURL": catalog["destination"], "targetRevision": fixture["version"],
                 "helm": {"valueFiles": ["$values/clusters/homelab/apps/descheduler/values.yaml"],
                          "parameters": [{"name": "suspend", "value": "false"},
                                         {"name": "kind", "value": "CronJob"}]}},
                {"repoURL": "homelab", "ref": "values", "targetRevision": "main"},
                {"repoURL": "homelab", "path": "clusters/homelab/apps/descheduler", "targetRevision": "main"},
            ],
        }}
        package, _, overrides = release.chart_inputs(manifest)
        self.assertEqual(package, fixture)
        for change in ({"repoURL": fixture["repository"]}, {"chart": "grafana"},
                       {"targetRevision": "unreviewed"}):
            invalid = copy.deepcopy(manifest)
            invalid["spec"]["sources"][0].update(change)
            with self.assertRaises(ValueError):
                release.chart_inputs(invalid)
        with patch.dict(release.CHARTS, {"upstream_package": lambda *args: Path("verified.tgz")}):
            self.assertEqual(release.template_command(package, Path(".")),
                             ["helm", "template", "descheduler", "verified.tgz", "--namespace", "kube-system"])
        self.assertEqual(overrides["suspend"], "false")
        for index, change in (
            (1, {"targetRevision": "feature"}),
            (2, {"repoURL": "other"}), (2, {"path": "."}), (2, {"targetRevision": "feature"}),
            (2, {"directory": {"include": "other.yaml"}}),
            (0, {"parameters": [{"name": "kind", "value": "Deployment"}, {"name": "suspend", "value": "false"}]}),
            (0, {"parameters": [{"name": "kind", "value": "CronJob"}, {"name": "suspend", "value": "enabled"}]}),
            (0, {"parameters": [{"name": "kind", "value": "CronJob"}, {"name": "schedule", "value": "true"}]}),
        ):
            invalid = copy.deepcopy(manifest)
            source = invalid["spec"]["sources"][index]
            source.get("helm", source).update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                release.chart_inputs(invalid)

    def test_dataplane_saved_plan_requires_headroom_for_new_workers(self):
        gate = DATAPLANE
        label = gate["LABEL"]
        nodes, _, pods, _, _, summaries = fixture()
        worker = next(node for node in nodes if node["metadata"]["name"] == "zimaboard-2")
        template = pods[0]
        template["spec"].pop("nodeName")
        template["spec"]["hostNetwork"] = True
        template["spec"]["initContainers"] = [{"name": "node-init"}]
        summary = summaries["zimaboard-2"]
        change = {"type": "kubernetes_labels", "index": "zimaboard-2",
                  "change": {"before": {"labels": {}}, "after": {"labels": {label: ""}}}}
        plan = {"resource_changes": [change]}
        self.assertEqual(gate["additions"](plan), ["zimaboard-2"])
        gate["verify"](worker, [], summary, template, NOW)
        summary["node"]["memory"]["availableBytes"] = 1
        with self.assertRaisesRegex(ValueError, "insufficient_gateway_memory"):
            gate["verify"](worker, [], summary, template, NOW)
        change["change"]["after"]["labels"] = {}
        self.assertEqual(gate["additions"](plan), [])

    def test_dataplane_first_install_uses_pinned_gateway_budget(self):
        gate = DATAPLANE
        template = gate["gateway_template"](None)
        live = {"spec": {"template": {"spec": {"containers": []}}}}
        self.assertIs(gate["gateway_template"](live), live["spec"]["template"])
        nodes, _, _, _, _, summaries = fixture()
        worker = next(node for node in nodes if node["metadata"]["name"] == "zimaboard-2")
        summary = summaries["zimaboard-2"]
        summary["node"]["memory"]["availableBytes"] = 1200 * MIB
        gate["verify"](worker, [], summary, template, NOW)
        summary["node"]["memory"]["availableBytes"] -= 1
        with self.assertRaisesRegex(ValueError, "insufficient_gateway_memory"):
            gate["verify"](worker, [], summary, template, NOW)

    def test_activation_checks_capacity_without_octelium_labels(self):
        values = subprocess.CompletedProcess([], 0, stdout='{"deschedulerPolicy": {}}')
        cron = {"spec": {"suspend": True}}
        with (
            patch("sys.argv", ["check", "--activation-preflight"]),
            patch.object(release.subprocess, "run", return_value=values),
            patch.dict(release.POLICY, {"check": lambda _: None}),
            patch.object(release, "application"),
            patch.object(release, "chart_inputs", return_value=([], "values.yaml", {"suspend": "false"})),
            patch.object(release, "template_command", return_value=[]),
            patch.object(release, "validate_values"),
            patch.object(release, "read_json", return_value=cron) as read,
            patch.object(release, "render", return_value=[cron]),
            patch.object(release, "check_cron", return_value=cron),
            patch.dict(release.POLICY, {"check_rendered": lambda _: None}),
            patch.object(release, "collect_live_capacity_evidence", side_effect=lambda _: self.check(fixture())) as capacity,
        ):
            self.assertEqual(release.main(), 0)
        read.assert_called_once_with("-n", "kube-system", "get", "cronjob", "descheduler", "--ignore-not-found", "-o", "json")
        capacity.assert_called_once_with(cron)

    def test_stale_capacity_snapshot_rejected(self):
        with self.assertRaises(ValueError):
            release.fresh((NOW - timedelta(seconds=361)).isoformat(), NOW, 360)

    def check(self, data):
        release.check(*data, NOW)

    def test_supported_one_eviction_and_recurring_budget(self):
        self.check(fixture())
        self.check(cron_fixture())

    def test_renovate_projection_preserves_other_hosts_and_full_reservation(self):
        nodes, leases, pods, crons, jobs, summaries = fixture()
        label = "homelab.stuhlmuller.dev/renovate-capacity"
        nodes[0]["metadata"]["labels"][label] = "verified"
        metadata = {"namespace": "automation", "name": "renovate", "uid": "primary"}
        crons.append({"metadata": metadata, "spec": {"suspend": True}})
        release.renovate_placement(nodes, crons, nodes[1]["metadata"]["name"])
        self.assertEqual(crons[0]["metadata"], metadata)
        self.assertFalse(crons[0]["spec"]["suspend"])
        template = crons[0]["spec"]["jobTemplate"]["spec"]["template"]
        for node in nodes:
            self.assertEqual(release.eligible(template["spec"], node), node in nodes[:2])
        with self.assertRaisesRegex(ValueError, "headroom"):
            self.check((nodes, leases, pods, crons, jobs, summaries))

    def test_recurring_batch_render_has_cross_namespace_exclusion(self):
        large = {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"}
        zimaboard = {"kubernetes.io/hostname": "zimaboard-0"}
        cases = {
            "radarr": [("CronJob", "radarr-config-backup", large)],
            "immich": [("CronJob", "immich-postgres-backup", large)],
            "sure": [("CronJob", "sure-postgres-backup", large)],
            "sonarr": [("CronJob", "sonarr-config-backup", large)],
            "renovate": [("CronJob", "renovate", {"homelab.stuhlmuller.dev/renovate-capacity": "verified"})],
            "bazarr": [
                ("CronJob", "bazarr-config-backup", zimaboard),
                ("Job", "bazarr-initial-backup", zimaboard),
            ],
        }
        for app, jobs in cases.items():
            with self.subTest(app=app):
                output = subprocess.check_output(["kubectl", "kustomize", f"clusters/homelab/apps/{app}"],
                                                 cwd=release.ROOT, text=True, timeout=30)
                resources = json.loads(subprocess.check_output(
                    ["yq", "ea", "-o=json", '[select(.kind == "CronJob" or .kind == "Job")]', "-"],
                    input=output, text=True, timeout=10,
                ))
                for kind, name, placement in jobs:
                    self.check_batch_placement(resources, kind, name, placement)

    def check_batch_placement(self, resources, kind, name, placement):
        with self.subTest(kind=kind, name=name):
            resource, = [item for item in resources if item["kind"] == kind and item["metadata"]["name"] == name]
            template = (resource["spec"]["jobTemplate"]["spec"]["template"]
                        if kind == "CronJob" else resource["spec"]["template"])
            if kind == "CronJob":
                self.assertEqual(resource["spec"]["concurrencyPolicy"], "Forbid")
            self.assertTrue(release.exclusive_batch(template))
            self.assertNotIn("nodeName", template["spec"])
            self.assertEqual(template["spec"]["nodeSelector"], placement)
            self.assertEqual(template["spec"]["affinity"], release.BATCH_AFFINITY)
            release.demand(template, recurring=True)

    def test_only_exact_exclusion_can_share_physical_headroom(self):
        data = exclusive_fixture()
        second = data[3][1]["spec"]["jobTemplate"]["spec"]["template"]
        second["spec"]["containers"][0]["resources"]["limits"]["memory"] = "384Mi"
        memory = data[5]["zimaboard-0"]["node"]["memory"]
        memory["availableBytes"] = (256 + 384) * MIB
        self.check(data)
        memory["availableBytes"] -= 1
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)
        memory["availableBytes"] += 1
        second["metadata"].pop("labels")
        second["spec"].pop("affinity")
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)

    def test_reserve_largest_exclusive_request_even_when_it_has_a_smaller_limit(self):
        data = exclusive_fixture()
        first, second = [cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]
                         for cron in data[3]]
        first["resources"]["requests"]["memory"] = "256Mi"
        second["resources"]["limits"]["memory"] = "384Mi"
        worker = next(node for node in data[0] if node["metadata"]["name"] == "zimaboard-0")
        worker["status"]["allocatable"]["memory"] = "383Mi"
        with self.assertRaisesRegex(ValueError, "request_headroom"):
            self.check(data)
        worker["status"]["allocatable"]["memory"] = "384Mi"
        self.check(data)

    def test_reject_ambiguous_or_soft_batch_exclusion(self):
        for change in (
            lambda spec, term: term.pop("namespaceSelector"),
            lambda spec, term: term.update(namespaceSelector={"matchLabels": {"app": "one"}}),
            lambda spec, term: term.update(topologyKey="topology.kubernetes.io/zone"),
            lambda spec, term: term.update(labelSelector={}),
            lambda spec, term: spec.update(affinity={}),
            lambda spec, term: spec.update(schedulerName="other"),
            lambda spec, term: spec.update(nodeName="acer"),
        ):
            data = exclusive_fixture()
            spec = data[3][0]["spec"]["jobTemplate"]["spec"]["template"]["spec"]
            term = spec["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][0]
            change(spec, term)
            with self.assertRaises(ValueError):
                self.check(data)
        data = exclusive_fixture()
        data[0][0]["metadata"]["labels"].clear()
        with self.assertRaisesRegex(ValueError, "invalid_batch_topology"):
            self.check(data)

    def test_ordinary_active_job_during_enrollment_still_counts_separately(self):
        data = exclusive_fixture()
        old = {"template": job_template()}
        data[4].append({"metadata": {"uid": "running", "namespace": "fixture", "ownerReferences": [
            {"kind": "CronJob", "uid": "cron", "controller": True}]}, "spec": old})
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 512 * MIB
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)

    def test_two_exclusive_jobs_running_on_one_host_stop_activation(self):
        data = exclusive_fixture()
        for cron in data[3]:
            meta = cron["metadata"]
            spec = cron["spec"]["jobTemplate"]["spec"]
            uid = "job-" + meta["uid"]
            data[4].append({"metadata": {"uid": uid, "namespace": meta["namespace"], "ownerReferences": [
                {"kind": "CronJob", "uid": meta["uid"], "controller": True}]}, "spec": spec})
            active = pod(uid, "zimaboard-0", uid, "Job")
            active["metadata"].update(namespace=meta["namespace"], labels={release.BATCH_LABEL: "exclusive"})
            active["spec"]["affinity"] = release.BATCH_AFFINITY
            data[2].append(active)
            data[5]["zimaboard-0"]["pods"].append({
                "podRef": {key: active["metadata"][key] for key in ("name", "namespace", "uid")},
                "memory": {"time": STAMP, "workingSetBytes": MIB}})
        with self.assertRaisesRegex(ValueError, "overlapping_exclusive_jobs"):
            self.check(data)

    def test_node_health_inventory_and_lease_fail_closed(self):
        changes = [
            lambda d: d[0].pop(),
            lambda d: d[0][0]["status"]["conditions"].pop(0),
            lambda d: d[0][0]["status"]["conditions"][0].update(status="Unknown"),
            lambda d: d[0][0]["status"]["conditions"][1].update(status="True"),
            lambda d: d[0][0]["spec"].update(unschedulable=True),
            lambda d: d[1].append(d[1][0]),
            lambda d: d[1].pop(),
            lambda d: d[1][0]["metadata"]["ownerReferences"][0].update(uid="old-node"),
            lambda d: d[1][0]["spec"].update(renewTime=(NOW - timedelta(seconds=91)).isoformat()),
            lambda d: d[1][0]["spec"].update(renewTime=(NOW + timedelta(seconds=1)).isoformat()),
            lambda d: d[0][0]["status"]["conditions"][0].update(lastHeartbeatTime=(NOW - timedelta(seconds=361)).isoformat()),
        ]
        for change in changes:
            with self.subTest(change=change):
                data = fixture()
                change(data)
                with self.assertRaises(ValueError):
                    self.check(data)

    def test_measurements_require_exact_unique_pod_reference(self):
        for drift in ({"name": "other"}, {"namespace": "other"}, {"uid": "other"}, {"extra": "field"}, {}):
            data = fixture()
            rows = data[5]["acer"]["pods"]
            if drift:
                rows[0]["podRef"].update(drift)
            else:
                rows.append(rows[0])
            with self.subTest(drift=drift), self.assertRaisesRegex(ValueError, "missing_pod_measurement"):
                self.check(data)

    def test_unsettled_placements_and_unknown_demand_fail(self):
        changes = [
            lambda p: p["status"].update(phase="Pending"),
            lambda p: p["metadata"].update(deletionTimestamp=STAMP),
            lambda p: p["spec"].update(nodeName="unknown"),
            lambda p: p["status"]["conditions"][0].update(status="False"),
            lambda p: p["spec"]["containers"][0]["resources"].pop("limits"),
            lambda p: p["spec"]["containers"][0]["resources"]["limits"].update(memory="0"),
            lambda p: p["spec"].update(affinity={"podAffinity": {}}),
            lambda p: p["spec"].update(schedulerName="other"),
            lambda p: p["spec"]["containers"][0].update(ports=[{"hostPort": 80}]),
            lambda p: p["metadata"].update(annotations={"descheduler.alpha.kubernetes.io/evict": "true"}),
        ]
        for change in changes:
            with self.subTest(change=change):
                data = fixture()
                change(data[2][0])
                with self.assertRaises(ValueError):
                    self.check(data)

    def test_zero_request_still_reserves_explicit_limit_and_init_demand(self):
        data = fixture()
        data[2][0]["spec"]["containers"][0]["resources"]["requests"]["memory"] = "0"
        data[2][0]["spec"]["initContainers"] = [{"name": "init", "resources": {"limits": {"memory": "512Mi"}}}]
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 767 * MIB
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 768 * MIB
        self.check(data)

    def test_only_qualified_pods_can_move(self):
        def movable():
            item = pod("one", owner="single")
            item["metadata"]["labels"] = {release.POLICY["PORTABLE_LABEL"]: "portable"}
            return item

        p = movable()
        self.assertTrue(release.candidate(p, set()))
        for change in (
            lambda p: p["metadata"].update(ownerReferences=[]),
            lambda p: p["metadata"]["ownerReferences"][0].update(kind="DaemonSet"),
            lambda p: p["metadata"]["ownerReferences"][0].update(kind="StatefulSet"),
            lambda p: p["metadata"].update(namespace="kube-system"),
            lambda p: p["spec"].update(priority=2000000000),
            lambda p: p["spec"].update(nodeSelector={"device": "gpu"}),
            lambda p: p["spec"].update(volumes=[{"emptyDir": {}}]),
            lambda p: p["spec"].update(volumes=[{"hostPath": {"path": "/data"}}]),
        ):
            unsafe = movable()
            change(unsafe)
            with self.assertRaisesRegex(ValueError, "portable"):
                release.candidate(unsafe, set())
            unsafe["metadata"].pop("labels")
            self.assertFalse(release.candidate(unsafe, set()))
        p["metadata"].pop("labels")
        self.assertFalse(release.candidate(p, set()))
        p["metadata"]["annotations"] = {"descheduler.alpha.kubernetes.io/evict": "true"}
        with self.assertRaisesRegex(ValueError, "forced_eviction"):
            release.candidate(p, set())

    def test_portable_claim_requires_current_qnap_binding(self):
        p = fixture()[2][0]
        p["spec"]["volumes"] = [{"persistentVolumeClaim": {"claimName": "data"}}]
        claim = {"metadata": {"namespace": "fixture", "name": "data", "uid": "current"},
                 "spec": {"volumeName": "pv", "accessModes": ["ReadWriteMany"]}, "status": {"phase": "Bound"}}
        pv = {"metadata": {"name": "pv"}, "status": {"phase": "Bound"},
              "spec": {"nfs": {"server": "10.1.0.2"}, "claimRef": dict(claim["metadata"])}}
        self.assertTrue(release.candidate(p, release.portable_claims([pv], [claim])))
        for change in (
            lambda v, c: v["spec"].update(nfs={"server": "other"}),
            lambda v, c: v["spec"].update(nodeAffinity={"required": {}}),
            lambda v, c: v["spec"]["claimRef"].update(uid="old"),
            lambda v, c: c["spec"].update(accessModes=["ReadWriteOnce"]),
            lambda v, c: c["metadata"].update(deletionTimestamp=STAMP),
            lambda v, c: v["status"].update(phase="Released"),
        ):
            volume, pvc = copy.deepcopy((pv, claim))
            change(volume, pvc)
            with self.assertRaisesRegex(ValueError, "unverified_portable_claim"):
                release.candidate(p, release.portable_claims([volume], [pvc]))

    def test_request_and_physical_headroom_are_independent(self):
        for field in ("request", "physical"):
            data = fixture()
            if field == "request":
                data[0][1]["status"]["allocatable"]["memory"] = "127Mi"
            else:
                data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 255 * MIB
            with self.assertRaisesRegex(ValueError, "insufficient_" + field):
                self.check(data)

    def test_summary_identity_freshness_and_measurement_bounds(self):
        for change in (
            lambda s: s["node"].update(nodeName="old-node"),
            lambda s: s["node"]["memory"].update(time=(NOW - timedelta(seconds=121)).isoformat()),
            lambda s: s["node"]["memory"].update(availableBytes=True),
            lambda s: s["pods"][0]["podRef"].update(uid="old-pod"),
            lambda s: s["pods"][0]["memory"].update(workingSetBytes=257 * MIB),
        ):
            data = fixture()
            change(data[5]["acer"])
            with self.assertRaises(ValueError):
                self.check(data)

    def test_activating_descheduler_reserves_its_rendered_job(self):
        data = cron_fixture()
        live = data[3][0]
        live["metadata"].update(namespace="kube-system", name="descheduler")
        live["spec"]["suspend"] = True
        desired = copy.deepcopy(live)
        desired["kind"] = "CronJob"
        desired["spec"].pop("suspend")
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 511 * MIB
        self.check(data)
        data[3][:] = release.prospective_crons(data[3], desired)
        self.assertEqual(data[3][0]["metadata"]["uid"], "cron")
        with self.assertRaisesRegex(ValueError, "insufficient_physical_headroom"):
            self.check(data)
        data[3][:] = release.prospective_crons([], desired)
        with self.assertRaisesRegex(ValueError, "insufficient_physical_headroom"):
            self.check(data)
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 512 * MIB
        self.check(data)

    def test_runner_placement_keeps_small_node_in_destination_budget(self):
        data = cron_fixture()
        cron = data[3][0]
        cron["kind"] = "CronJob"
        cron["metadata"].update(namespace="kube-system", name="descheduler")
        cron["spec"].update(schedule="*/30 * * * *", startingDeadlineSeconds=120)
        runner = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        for selector in ({}, {"kubernetes.io/hostname": "acer"}):
            runner["nodeSelector"] = selector
            with self.assertRaisesRegex(ValueError, "unexpected_descheduler_placement"):
                release.check_cron([cron], False)
        runner["nodeSelector"] = {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"}
        template = cron["spec"]["jobTemplate"]["spec"]["template"]
        with self.assertRaisesRegex(ValueError, "unexpected_descheduler_batch_slot"):
            release.check_cron([cron], False)
        template["metadata"]["labels"] = {release.BATCH_LABEL: "exclusive"}
        with self.assertRaisesRegex(ValueError, "unexpected_descheduler_batch_slot"):
            release.check_cron([cron], False)
        runner["affinity"] = copy.deepcopy(release.BATCH_AFFINITY)
        term = runner["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][0]
        del term["namespaceSelector"]
        with self.assertRaisesRegex(ValueError, "unexpected_descheduler_batch_slot"):
            release.check_cron([cron], False)
        term["namespaceSelector"] = {}
        runner["priorityClassName"] = "system-cluster-critical"
        with self.assertRaisesRegex(ValueError, "unexpected_descheduler_priority"):
            release.check_cron([cron], False)
        del runner["priorityClassName"]
        with self.assertRaisesRegex(ValueError, "unexpected_descheduler_identity"):
            release.check_cron([cron], False)
        template["metadata"]["labels"].update({"app.kubernetes.io/name": "descheduler",
                                                 "app.kubernetes.io/instance": "descheduler"})
        for changes in ({"serviceAccountName": "default"}, {"serviceAccountName": "descheduler", "hostNetwork": True}):
            with patch.dict(runner, changes), self.assertRaisesRegex(ValueError, "unexpected_descheduler_identity"):
                release.check_cron([cron], False)
        runner["serviceAccountName"] = "descheduler"
        release.check_cron([cron], False)
        with self.assertRaisesRegex(ValueError, "no_eligible_descheduler_host"):
            self.check(data)
        for node in data[0]:
            if node["metadata"]["name"] != "zimaboard-2":
                node["metadata"]["labels"].update(runner["nodeSelector"])
        # Only the incoming 256 MiB portable Pod needs room on the small node.
        small = data[5]["zimaboard-2"]["node"]["memory"]
        small["availableBytes"] = 256 * MIB
        self.check(data)
        small["availableBytes"] -= 1
        with self.assertRaisesRegex(ValueError, "insufficient_physical_headroom"):
            self.check(data)

    def test_cron_limits_overlap_and_unclassified_jobs(self):
        for change in (
            lambda d: d[3][0]["spec"].update(concurrencyPolicy="Allow"),
            lambda d: d[3][0]["spec"].update(suspend="false"),
            lambda d: d[3][0]["spec"]["jobTemplate"]["spec"].update(parallelism=2),
            lambda d: d[3][0]["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["resources"].pop("limits"),
            lambda d: d[4].append({"metadata": {"uid": "unowned", "namespace": "fixture"}, "spec": {}}),
        ):
            data = cron_fixture()
            change(data)
            with self.assertRaises(ValueError):
                self.check(data)

    def test_suspended_moved_cron_still_reserves_old_active_job(self):
        data = cron_fixture()
        cron = data[3][0]
        job = {"metadata": {"uid": "job", "namespace": "fixture", "ownerReferences": [
            {"kind": "CronJob", "uid": "cron", "controller": True}]},
            "spec": copy.deepcopy(cron["spec"]["jobTemplate"]["spec"])}
        data[4].append(job)
        cron["spec"]["suspend"] = True
        cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["nodeSelector"] = {"kubernetes.io/hostname": "elsewhere"}
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 511 * MIB
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 512 * MIB
        self.check(data)

    def test_active_job_usage_is_credited_once(self):
        data = cron_fixture()
        cron = data[3][0]
        job = {"metadata": {"uid": "job", "namespace": "fixture", "ownerReferences": [
            {"kind": "CronJob", "uid": "cron", "controller": True}]},
            "spec": copy.deepcopy(cron["spec"]["jobTemplate"]["spec"])}
        data[4].append(job)
        p = pod("job-pod", "zimaboard-0", "job", "Job")
        data[2].append(p)
        data[5]["zimaboard-0"]["pods"].append({"podRef": {key: p["metadata"][key] for key in ("name", "namespace", "uid")},
                                               "memory": {"time": STAMP, "workingSetBytes": 128 * MIB}})
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 384 * MIB
        self.check(data)
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] -= 1
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)
        # Admission can increase the running Job Pod beyond its template contract.
        p["spec"]["containers"][0]["resources"]["limits"]["memory"] = "512Mi"
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 384 * MIB
        with self.assertRaisesRegex(ValueError, "physical"):
            self.check(data)
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 640 * MIB
        self.check(data)

    def test_resident_job_demand_survives_ineligible_template(self):
        for reason in ("new-taint", "admission-selector"):
            with self.subTest(reason=reason):
                data = cron_fixture()
                cron = data[3][0]
                job = {"metadata": {"uid": "job", "namespace": "fixture", "ownerReferences": [
                    {"kind": "CronJob", "uid": "cron", "controller": True}]},
                    "spec": copy.deepcopy(cron["spec"]["jobTemplate"]["spec"])}
                data[4].append(job)
                resident = pod("resident-job", "zimaboard-0", "job", "Job")
                resident["spec"]["containers"][0]["resources"]["limits"]["memory"] = "512Mi"
                data[2].append(resident)
                data[5]["zimaboard-0"]["pods"].append({
                    "podRef": {key: resident["metadata"][key] for key in ("name", "namespace", "uid")},
                    "memory": {"time": STAMP, "workingSetBytes": 128 * MIB}})
                if reason == "new-taint":
                    node = next(n for n in data[0] if n["metadata"]["name"] == "zimaboard-0")
                    node["spec"]["taints"] = [{"key": "reserved", "value": "yes", "effect": "NoSchedule"}]
                    for movable in data[2][:2]:
                        movable["spec"]["tolerations"] = [{"key": "reserved", "value": "yes"}]
                else:
                    for template in (cron["spec"]["jobTemplate"]["spec"], job["spec"]):
                        template["template"]["spec"]["nodeSelector"] = {"kubernetes.io/hostname": "acer"}
                    resident["spec"]["nodeSelector"] = {"kubernetes.io/hostname": "zimaboard-0"}
                memory = data[5]["zimaboard-0"]["node"]["memory"]
                for available in (256, 639):
                    memory["availableBytes"] = available * MIB
                    with self.assertRaisesRegex(ValueError, "physical"):
                        self.check(data)
                memory["availableBytes"] = 640 * MIB
                self.check(data)

    def test_taints_limit_destinations_and_require_exact_tolerations(self):
        data = cron_fixture()
        node = next(n for n in data[0] if n["metadata"]["name"] == "zimaboard-0")
        node["spec"]["taints"] = [{"key": "reserved", "value": "control", "effect": "NoSchedule"}]
        data[5]["zimaboard-0"]["node"]["memory"]["availableBytes"] = 0
        self.check(data)  # Neither the movable Pod nor CronJob tolerates this node.
        for effect in ("NoSchedule", "NoExecute"):
            node["spec"]["taints"][0]["effect"] = effect
            for toleration, expected in (({"key": "reserved", "value": "wrong"}, False),
                                         ({"key": "reserved", "value": "control"}, True),
                                         ({"key": "reserved", "operator": "Exists", "effect": effect}, True),
                                         ({"operator": "Exists"}, True),
                                         ({"operator": "Exists", "effect": "PreferNoSchedule"}, False)):
                self.assertEqual(release.eligible({"tolerations": [toleration]}, node), expected)
        node["spec"]["taints"][0]["effect"] = "PreferNoSchedule"
        self.assertTrue(release.eligible({}, node))
        with self.assertRaises(ValueError):
            release.eligible({"tolerations": [{"operator": "unknown"}]}, node)

    def test_job_node_name_cannot_bypass_taint_filter(self):
        data = cron_fixture()
        for node in data[0]:
            node["spec"]["taints"] = [{"key": "reserved", "value": "yes", "effect": "NoSchedule"}]
        for movable in data[2]:
            movable["spec"]["tolerations"] = [{"key": "reserved", "value": "yes"}]
        data[3][0]["spec"]["jobTemplate"]["spec"]["template"]["spec"]["nodeName"] = "zimaboard-0"
        with self.assertRaisesRegex(ValueError, "unsupported_job_placement"):
            self.check(data)

    def test_in_place_status_request_and_limit_mismatch_fail(self):
        for resources in ({"requests": {"memory": "256Mi"}}, {"limits": {"memory": "512Mi"}}):
            data = fixture()
            data[2][0]["status"]["containerStatuses"] = [{"name": "app", "resources": resources}]
            with self.assertRaises(ValueError):
                self.check(data)
        data = fixture()
        data[2][0]["status"]["containerStatuses"] = [{"name": "app", "allocatedResources": {"memory": "256Mi"}}]
        with self.assertRaises(ValueError):
            self.check(data)

    def test_collection_completeness(self):
        good = {"kind": "PodList", "metadata": {"resourceVersion": "1"}, "items": [pod("one")]}
        release.items(good, "Pod")
        for change in (lambda d: d.update(kind="List"), lambda d: d["metadata"].clear(),
                       lambda d: d["metadata"].update(continue_="ignored", **{"continue": "next"}),
                       lambda d: d["items"].append(copy.deepcopy(d["items"][0]))):
            data = copy.deepcopy(good)
            change(data)
            with self.assertRaises(ValueError):
                release.items(data, "Pod")

    def test_failures_withhold_private_command_output(self):
        changed = subprocess.CompletedProcess([], 0, "clusters/homelab/apps/descheduler/values.yaml\0")
        with patch("sys.argv", ["check", "--base-ref", "origin/main"]), \
             patch.object(release.subprocess, "run", side_effect=[changed, subprocess.CalledProcessError(
                 1, "yq", output="PRIVATE_FIXTURE", stderr="PRIVATE_FIXTURE")]), \
             contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertEqual(release.main(), 1)
        self.assertNotIn("PRIVATE_FIXTURE", output.getvalue())

    def test_workflow_scope_runtime_helpers_and_docs(self):
        workflow = (Path(__file__).parents[2] / ".github/workflows/terragrunt-plan.yml").read_text()
        body = workflow.split("          requires_live_plan=false", 1)[1].split('          echo "requires-live-plan=', 1)[0]
        body = 'requires_live_plan=false' + body + '\nprintf "%s %s" "$requires_live_plan" "$requires_runtime_check"'
        for path in ("clusters/homelab/apps/descheduler/values.yaml", "IaC/homelab/us-west-2/apps/descheduler/stack.hcl",
                     "scripts/ci/descheduler-release-check.py", "scripts/ci/descheduler-policy-check.py",
                     ".github/workflows/terragrunt-plan.yml", "clusters/homelab/apps/descheduler/README.md"):
            result = subprocess.run(["bash", "-e", "-c", body],
                                    env={**os.environ, "changed_paths": "/dev/stdin"},
                                    input=path + "\0", capture_output=True, text=True, check=True)
            expected = not path.endswith(".md")
            self.assertEqual(release.runtime_changed([path]), expected)
            self.assertEqual(result.stdout.strip(), "true true" if expected else "false false")
        self.assertIn('python3 -I scripts/ci/descheduler-release-check.py --base-ref "origin/$BASE_REF"', workflow)


if __name__ == "__main__":
    unittest.main()
