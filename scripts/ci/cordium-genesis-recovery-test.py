#!/usr/bin/env python3
"""Offline regression for the stranded Cordium bootstrap identity recovery fence."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "cordium-genesis-recovery.py"
SPEC = importlib.util.spec_from_file_location("cordium_recovery", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
UIDS = tuple(f"00000000-0000-0000-0000-{n:012d}" for n in (1, 2, 3))


def fixtures():
    app = {"metadata": {"name": "cordium-bootstrap"},
           "spec": {"syncPolicy": {"automated": {"enabled": False}}},
           "status": {"operationState": {"phase": "Failed", "finishedAt": "fixed"},
                      "sync": {"status": "Synced"}}}
    resources = []
    for (kind, name, _), uid in zip(MODULE.TARGETS, UIDS, strict=True):
        resources.append({"kind": kind, "metadata": {"name": name, "uid": uid,
                          "labels": {"app.kubernetes.io/name": "cordium"},
                          "annotations": {"argocd.argoproj.io/hook": "PostSync"}}})
    return app, [], [], resources


class RecoveryFenceTest(unittest.TestCase):
    def test_exact_finished_failure_is_eligible(self):
        MODULE.validate_snapshot(*fixtures(), UIDS)

    def test_changed_identity_or_unreviewed_resource_is_denied(self):
        for index in range(3):
            for field, value in (("uid", "different"), ("name", "other")):
                with self.subTest(index=index, field=field):
                    app, pods, jobs, resources = copy.deepcopy(fixtures())
                    resources[index]["metadata"][field] = value
                    with self.assertRaises(ValueError):
                        MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)

    def test_active_operation_or_workload_is_denied(self):
        app, pods, jobs, resources = fixtures()
        app["spec"]["syncPolicy"]["automated"]["enabled"] = True
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)
        app, pods, jobs, resources = fixtures()
        app["operation"] = {"sync": {}}
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)
        app, pods, jobs, resources = fixtures()
        app["status"]["operationState"]["phase"] = "Running"
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)
        app, pods, jobs, resources = fixtures()
        pods.append({"spec": {"serviceAccountName": "cordium-genesis"},
                     "status": {"phase": "Running"}})
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)
        app, pods, jobs, resources = fixtures()
        jobs.append({"metadata": {"name": "cordium-genesis"}, "status": {"active": 1}})
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)
        app, pods, jobs, resources = fixtures()
        jobs.append({"metadata": {"name": "renamed-job"}, "status": {"active": 1},
                     "spec": {"template": {"spec": {"serviceAccountName": "cordium-genesis"}}}})
        with self.assertRaises(ValueError):
            MODULE.validate_snapshot(app, pods, jobs, resources, UIDS)

    def test_incomplete_inventory_is_denied(self):
        for listing in ({"items": []},
                        {"kind": "PodList", "metadata": {"continue": "next", "resourceVersion": "1"}, "items": []},
                        {"kind": "PodList", "metadata": {}, "items": []},
                        {"kind": "PodList", "metadata": {"resourceVersion": "0"}, "items": []},
                        {"kind": "JobList", "metadata": {"resourceVersion": "1"}, "items": []}):
            with self.assertRaises(ValueError):
                MODULE.complete(listing, "PodList")

    def test_delete_uses_exact_uid_precondition(self):
        with mock.patch.object(MODULE, "proxy_request", return_value=200) as request:
            MODULE.delete_with_uid("/private/kubernetes.sock", MODULE.TARGETS[0][2], UIDS[0])
        socket_path, method, path, body = request.call_args.args
        self.assertEqual((socket_path, method, path),
                         ("/private/kubernetes.sock", "DELETE", MODULE.TARGETS[0][2]))
        self.assertEqual(json.loads(body)["preconditions"], {"uid": UIDS[0]})

    def test_absence_verification_rejects_any_error_except_not_found(self):
        with mock.patch.object(MODULE, "proxy_request", return_value=404):
            MODULE.verify_absent("/private/kubernetes.sock", MODULE.TARGETS[0][2])
        with mock.patch.object(MODULE, "proxy_request", return_value=403):
            with self.assertRaises(ValueError):
                MODULE.verify_absent("/private/kubernetes.sock", MODULE.TARGETS[0][2])

    def test_proxy_uses_socket_inside_private_directory(self):
        bound = []

        def fake_popen(args, **_):
            path = args[2].split("=", 1)[1]
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(path)
            bound.append(server)
            process = mock.Mock()
            process.poll.return_value = None
            return process

        with mock.patch.object(MODULE.subprocess, "Popen", side_effect=fake_popen):
            _, path, directory = MODULE.proxy_start()
        try:
            self.assertTrue(path.startswith(directory + os.sep))
            self.assertEqual(stat.S_IMODE(os.stat(directory).st_mode), 0o700)
            self.assertTrue(stat.S_ISSOCK(os.stat(path).st_mode))
        finally:
            bound[0].close()
            shutil.rmtree(directory)

    def test_default_cli_is_read_only(self):
        app, pods, jobs, resources = fixtures()

        def listing(entries):
            return {"kind": "PodList" if entries is pods else "JobList",
                    "metadata": {"resourceVersion": "1"}, "items": entries}

        reads = [app, *resources]
        with (mock.patch.object(sys, "argv", ["recovery", "a" * 40, *UIDS]),
              mock.patch.object(MODULE, "source_guard"),
              mock.patch.object(MODULE, "kubectl_json", side_effect=reads),
              mock.patch.object(MODULE, "kubectl_raw_json", side_effect=[listing(pods), listing(jobs)]),
              mock.patch.object(MODULE, "proxy_start") as proxy,
              mock.patch.object(MODULE, "delete_with_uid") as delete):
            MODULE.main()
        proxy.assert_not_called()
        delete.assert_not_called()

    def test_execute_rechecks_paused_child_and_all_final_absences(self):
        app, pods, jobs, resources = fixtures()
        pod_list = {"kind": "PodList", "metadata": {"resourceVersion": "1"}, "items": pods}
        job_list = {"kind": "JobList", "metadata": {"resourceVersion": "1"}, "items": jobs}
        process = mock.Mock()
        with (mock.patch.object(sys, "argv", ["recovery", "a" * 40, *UIDS, "--execute"]),
              mock.patch.object(MODULE, "source_guard") as source,
              mock.patch.object(MODULE, "kubectl_json", side_effect=[app, *resources, app, app, app, app]),
              mock.patch.object(MODULE, "kubectl_raw_json", side_effect=[pod_list, job_list] * 4),
              mock.patch.object(MODULE, "proxy_start", return_value=(process, "/private/kubernetes.sock", "/private")),
              mock.patch.object(MODULE, "delete_with_uid") as delete,
              mock.patch.object(MODULE, "verify_absent") as absent,
              mock.patch.object(MODULE.shutil, "rmtree"),
              mock.patch("builtins.print")):
            MODULE.main()
        self.assertEqual(source.call_count, 4)
        self.assertEqual(delete.call_count, 3)
        self.assertEqual(absent.call_count, 6)
        process.terminate.assert_called_once()


class OcteliumDefaultFenceTest(unittest.TestCase):
    def listings(self):
        cluster_uid, job_uid, account_uid = UIDS
        job = {"metadata": {"name": "octelium-genesis", "uid": job_uid},
               "status": {"conditions": [{"type": "Complete", "status": "True"}]},
               "spec": {"template": {"spec": {"serviceAccountName": "octelium-genesis"}}}}
        pod = {"metadata": {"uid": "pod", "ownerReferences": [{
                    "name": "octelium-genesis", "kind": "Job", "uid": job_uid, "controller": True}]},
               "spec": {"serviceAccountName": "octelium-genesis"}, "status": {"phase": "Succeeded"}}
        account = {"metadata": {"name": "octelium-genesis", "uid": account_uid}}
        return cluster_uid, [{"kind": kind, "metadata": {"resourceVersion": "1"}, "items": [resource]}
                             for kind, resource in (("JobList", job), ("PodList", pod), ("ServiceAccountList", account))]

    def snapshot(self, listings, remaining=""):
        cluster_uid, resources = listings
        with (mock.patch.object(MODULE, "kubectl_json", return_value={"metadata": {"uid": cluster_uid}}),
              mock.patch.object(MODULE, "command", return_value=remaining),
              mock.patch.object(MODULE, "kubectl_raw_json", side_effect=resources)):
            return MODULE.octelium_default_targets(*UIDS)

    def test_exact_job_precedes_service_account(self):
        self.assertEqual(self.snapshot(self.listings()), [
            ("/apis/batch/v1/namespaces/default/jobs/octelium-genesis", UIDS[1], True),
            ("/api/v1/namespaces/default/serviceaccounts/octelium-genesis", UIDS[2], False),
        ])

    def test_refuses_live_cluster_and_unreviewed_artifacts(self):
        with self.assertRaises(ValueError):
            self.snapshot(self.listings(), remaining="clusterrole/octelium-genesis")
        changes = (
            lambda r: r[0]["items"][0]["status"].update(active=1),
            lambda r: r[0]["items"][0]["metadata"].update(uid="replaced"),
            lambda r: r[1]["items"][0]["status"].update(phase="Running"),
            lambda r: r[1]["items"][0]["spec"].update(volumes=[{"persistentVolumeClaim": {"claimName": "keep"}}]),
            lambda r: r[1]["items"][0]["metadata"].update(ownerReferences=[]),
            lambda r: r[2]["items"][0].update(secrets=[{"name": "legacy"}]),
        )
        for change in changes:
            with self.subTest(change=change):
                cluster_uid, resources = self.listings()
                change(resources)
                with self.assertRaises(ValueError):
                    self.snapshot((cluster_uid, resources))

    def test_foreground_job_deletion_uses_uid(self):
        with mock.patch.object(MODULE, "proxy_request", return_value=200) as request:
            MODULE.delete_with_uid("/private/kubernetes.sock", "/fixed-job", UIDS[1], foreground=True)
        self.assertEqual(json.loads(request.call_args.args[3]), {
            "apiVersion": "meta.k8s.io/v1", "kind": "DeleteOptions",
            "preconditions": {"uid": UIDS[1]}, "propagationPolicy": "Foreground",
        })

    def test_target_set_is_rechecked_between_deletions(self):
        targets = self.snapshot(self.listings())
        process = mock.Mock()
        with (mock.patch.object(MODULE, "source_guard") as source,
              mock.patch.object(MODULE, "octelium_default_targets", side_effect=[targets, targets, targets[1:], []]),
              mock.patch.object(MODULE, "proxy_start", return_value=(process, "/private/kubernetes.sock", "/private")),
              mock.patch.object(MODULE, "delete_with_uid") as delete,
              mock.patch.object(MODULE, "verify_absent"),
              mock.patch.object(MODULE.shutil, "rmtree"),
              mock.patch("builtins.print")):
            MODULE.retire_octelium_default(["a" * 40, *UIDS, "--execute"])
        self.assertEqual(source.call_count, 3)
        self.assertEqual(delete.call_args_list, [
            mock.call("/private/kubernetes.sock", path, uid, foreground=foreground)
            for path, uid, foreground in targets
        ])


def nfs_receipt():
    entries = []
    for index, (namespace, name) in enumerate(sorted(MODULE.RETAINED_PV_CLAIMS), start=10):
        claim_uid = f"00000000-0000-0000-0000-{index:012d}"
        pv_name = f"pvc-{claim_uid}"
        entries.append({
            "pv": pv_name,
            "pv_uid": f"00000000-0000-0000-0000-{index + 100:012d}",
            "claim": {"namespace": namespace, "name": name, "uid": claim_uid},
            "nfs": {"server": MODULE.NFS_SERVER, "path": f"/homelab/{namespace}-{name}-{pv_name}"},
            "reclaim": "Retain",
            "storage_class": MODULE.NFS_CLASS,
        })
    return entries


class OcteliumRetainedPVTest(unittest.TestCase):
    def fixtures(self):
        receipt = nfs_receipt()
        volumes = [{
            "metadata": {
                "name": entry["pv"], "uid": entry["pv_uid"], "resourceVersion": "12",
                "annotations": {"pv.kubernetes.io/provisioned-by": MODULE.NFS_PROVISIONER},
                "finalizers": ["kubernetes.io/pv-protection"],
            },
            "spec": {
                "nfs": entry["nfs"].copy(), "claimRef": entry["claim"].copy(),
                "persistentVolumeReclaimPolicy": "Retain", "storageClassName": MODULE.NFS_CLASS,
            },
            "status": {"phase": "Released"},
        } for entry in receipt]
        return receipt, volumes

    def snapshot(self, receipt, volumes, *, claims=(), namespaces="", owners="", cluster_uid=UIDS[0]):
        volume_list = {"kind": "PersistentVolumeList", "metadata": {"resourceVersion": "22"}, "items": volumes}
        claim_list = {"kind": "PersistentVolumeClaimList", "metadata": {"resourceVersion": "23"}, "items": list(claims)}
        with (mock.patch.object(MODULE, "kubectl_json", return_value={"metadata": {"uid": cluster_uid}}),
              mock.patch.object(MODULE, "command", side_effect=[namespaces, owners]),
              mock.patch.object(MODULE, "kubectl_raw_json", side_effect=[claim_list, volume_list])):
            return MODULE.retained_pv_targets(UIDS[0], MODULE.retained_pv_receipt(receipt))

    def test_only_expected_released_pvs_match(self):
        receipt, volumes = self.fixtures()
        cordium = copy.deepcopy(volumes[0])
        cordium["metadata"]["name"] = "other-pv"
        cordium["spec"].update(claimRef={"namespace": "cordium", "name": "workspace"},
                               nfs={"server": MODULE.NFS_SERVER, "path": "/homelab/cordium-workspace"})
        remaining = self.snapshot(receipt, [cordium, *volumes[1:]])
        self.assertEqual(remaining, sorted((entry["pv"], entry["pv_uid"], "12") for entry in receipt[1:]))

    def test_receipt_rejects_missing_duplicate_or_unrelated_volume(self):
        receipt = nfs_receipt()
        foreign = copy.deepcopy(receipt)
        foreign[0]["claim"]["namespace"] = "cordium"
        wrong_path = copy.deepcopy(receipt)
        wrong_path[0]["nfs"]["path"] = "/homelab"
        for entries in (receipt[:-1], [receipt[0], *receipt[:-1]], foreign, wrong_path):
            with self.assertRaises(ValueError):
                MODULE.retained_pv_receipt(entries)

    def test_cluster_owner_and_rebound_claim_stop_before_cleanup(self):
        receipt, volumes = self.fixtures()
        for kwargs in ({"cluster_uid": UIDS[1]}, {"namespaces": "namespace/octelium-storage"},
                       {"owners": "application.argoproj.io/octelium-storage"},
                       {"claims": [{"spec": {"volumeName": receipt[0]["pv"]}}]}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.snapshot(receipt, volumes, **kwargs)

    def test_replaced_bound_or_nonretaining_volume_is_denied(self):
        for group, key, value in (
            ("metadata", "uid", UIDS[2]), ("metadata", "resourceVersion", ""),
            ("metadata", "finalizers", ["external-provisioner.volume.kubernetes.io/finalizer"]),
            ("status", "phase", "Bound"), ("spec", "persistentVolumeReclaimPolicy", "Delete"),
            ("spec", "claimRef", {"uid": UIDS[2]}), ("spec", "nfs", {"path": "/homelab/other"}),
        ):
            receipt, volumes = self.fixtures()
            volumes[0][group][key] = value
            with self.subTest(group=group, key=key), self.assertRaises(ValueError):
                self.snapshot(receipt, volumes)

    def test_reprovisioned_pv_or_aliased_nfs_path_is_denied(self):
        receipt, volumes = self.fixtures()
        replacement = copy.deepcopy(volumes[0])
        replacement["metadata"]["name"] = "replacement"
        replacement["spec"]["nfs"]["path"] = "/homelab/other"
        with self.assertRaises(ValueError):
            self.snapshot(receipt, [*volumes[1:], replacement])
        alias = copy.deepcopy(volumes[0])
        alias["metadata"]["name"] = "alias"
        alias["spec"]["claimRef"] = {}
        with self.assertRaises(ValueError):
            self.snapshot(receipt, [*volumes, alias])

    def test_pv_dry_run_never_starts_the_delete_proxy(self):
        receipt, volumes = self.fixtures()
        with (mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(receipt))),
              mock.patch.object(MODULE, "source_guard"),
              mock.patch.object(MODULE, "retained_pv_targets", return_value=self.snapshot(receipt, volumes)),
              mock.patch.object(MODULE, "proxy_start") as proxy,
              mock.patch("builtins.print") as report):
            MODULE.retire_octelium_pvs(["a" * 40, UIDS[0], "/private/receipt.json"])
        proxy.assert_not_called()
        report.assert_called_once_with("Released Octelium PV records matched: 6.")

    def test_pv_delete_uses_uid_and_resource_version_and_requires_acceptance(self):
        for status in (200, 409):
            with mock.patch.object(MODULE, "proxy_request", return_value=status) as request:
                if status == 200:
                    MODULE.delete_with_uid("/private/kubernetes.sock", "/pv", UIDS[0], resource_version="12")
                else:
                    with self.assertRaises(ValueError):
                        MODULE.delete_with_uid("/private/kubernetes.sock", "/pv", UIDS[0], resource_version="12")
            self.assertEqual(json.loads(request.call_args.args[3])["preconditions"],
                             {"uid": UIDS[0], "resourceVersion": "12"})

    def test_pv_execution_rechecks_untouched_versions_after_each_deletion(self):
        receipt, volumes = self.fixtures()
        targets = self.snapshot(receipt, volumes[:2])
        name, uid, version = targets[0]
        changed = [(targets[1][0], targets[1][1], "13")]
        process = mock.Mock()
        with (mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(receipt))),
              mock.patch.object(MODULE, "source_guard"),
              mock.patch.object(MODULE, "retained_pv_targets", side_effect=[targets, targets, changed]),
              mock.patch.object(MODULE, "proxy_start", return_value=(process, "/private/kubernetes.sock", "/private")),
              mock.patch.object(MODULE, "delete_with_uid") as delete,
              mock.patch.object(MODULE, "verify_absent") as absent,
              mock.patch.object(MODULE.shutil, "rmtree")):
            with self.assertRaises(ValueError):
                MODULE.retire_octelium_pvs(["a" * 40, UIDS[0], "/private/receipt.json", "--execute"])
        path = f"{MODULE.PV_PATH}/{name}"
        delete.assert_called_once_with("/private/kubernetes.sock", path, uid, resource_version=version)
        absent.assert_called_once_with("/private/kubernetes.sock", path)
        process.terminate.assert_called_once()

    def test_pv_execution_retries_safely_after_partial_completion(self):
        receipt, volumes = self.fixtures()
        targets = self.snapshot(receipt, volumes[-1:])
        name, uid, version = targets[0]
        process = mock.Mock()
        with (mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(receipt))),
              mock.patch.object(MODULE, "source_guard"),
              mock.patch.object(MODULE, "retained_pv_targets", side_effect=[targets, targets, [], []]),
              mock.patch.object(MODULE, "proxy_start", return_value=(process, "/private/kubernetes.sock", "/private")),
              mock.patch.object(MODULE, "delete_with_uid") as delete,
              mock.patch.object(MODULE, "verify_absent") as absent,
              mock.patch.object(MODULE.shutil, "rmtree"),
              mock.patch("builtins.print") as report):
            args = ["a" * 40, UIDS[0], "/private/receipt.json"]
            MODULE.retire_octelium_pvs([*args, "--execute"])
            MODULE.retire_octelium_pvs(args)
        path = f"{MODULE.PV_PATH}/{name}"
        delete.assert_called_once_with("/private/kubernetes.sock", path, uid, resource_version=version)
        absent.assert_called_once_with("/private/kubernetes.sock", path)
        self.assertEqual(report.call_args_list, [
            mock.call("All six Octelium PV records are absent."),
            mock.call("Released Octelium PV records matched: 0."),
        ])


if __name__ == "__main__":
    unittest.main()
