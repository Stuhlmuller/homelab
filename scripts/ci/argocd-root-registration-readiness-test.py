#!/usr/bin/env python3
"""Exercise startup and failure states for the Argo CD CRD fixture."""

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock


SOURCE = Path(__file__).with_name("argocd-root-registration-test.py")
SPEC = importlib.util.spec_from_file_location("argocd_root_registration", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
KUBE = ["kubectl", "--kubeconfig", "fixture"]


def snapshot(statuses):
    return json.dumps({"items": [
        {"metadata": {"name": name}, **status}
        for name, status in zip(MODULE.ROOT_CRDS, statuses, strict=True)
    ]})


class RootCRDReadinessTest(unittest.TestCase):
    def test_waits_for_both_crds_to_publish_established(self):
        established = {"status": {"conditions": [{"type": "Established", "status": "True"}]}}
        unpublished = snapshot([{}, {"status": {"conditions": None}}])
        partial = snapshot([established, {"status": None}])
        with (mock.patch.object(MODULE, "run", side_effect=[unpublished, partial, snapshot([established] * 2)]) as run,
              mock.patch.object(MODULE.time, "sleep") as sleep):
            MODULE.wait_for_root_crds(KUBE)
        self.assertEqual(run.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(run.call_args.args, (*KUBE, "get", "crd", *MODULE.ROOT_CRDS, "-o", "json"))

    def test_unpublished_conditions_fail_at_deadline(self):
        with (mock.patch.object(MODULE, "run", return_value=snapshot([{}, {}])) as run,
              mock.patch.object(MODULE.time, "monotonic", side_effect=[0, 0, 0.9, 1]),
              mock.patch.object(MODULE.time, "sleep") as sleep):
            with self.assertRaises(TimeoutError):
                MODULE.wait_for_root_crds(KUBE, timeout=1)
        self.assertEqual(run.call_args.kwargs["timeout"], 1)
        self.assertAlmostEqual(sleep.call_args.args[0], 0.1)

    def test_api_error_fails_without_polling_again(self):
        error = subprocess.CalledProcessError(1, "kubectl")
        with (mock.patch.object(MODULE, "run", side_effect=error) as run,
              mock.patch.object(MODULE.time, "sleep") as sleep):
            with self.assertRaises(subprocess.CalledProcessError):
                MODULE.wait_for_root_crds(KUBE)
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

    def test_missing_crd_is_not_a_publication_delay(self):
        incomplete = json.dumps({"items": [{"metadata": {"name": MODULE.ROOT_CRDS[0]}}]})
        with mock.patch.object(MODULE, "run", return_value=incomplete):
            with self.assertRaises(ValueError):
                MODULE.wait_for_root_crds(KUBE)


if __name__ == "__main__":
    unittest.main()
