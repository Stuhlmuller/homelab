#!/usr/bin/env python3
"""Check the rendered Deluge admission boundary and its held workload inputs."""

import json
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]


def yq(rendered):
    return json.loads(subprocess.check_output(
        ["yq", "ea", "-o=json", "-I=0", "[.]", "-"], input=rendered, text=True, timeout=15
    ))


def render(path):
    output = subprocess.check_output(
        ["kubectl", "kustomize", str(ROOT / path)], text=True, timeout=15
    )
    return {(item["kind"], item["metadata"]["name"]): item for item in yq(output)}


class DelugeAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = render("clusters/homelab/platform/storage")
        cls.resources = render("clusters/homelab/apps/deluge")
        cls.values, = yq((ROOT / "clusters/homelab/apps/deluge/values.yaml").read_text().strip())

    def policy(self, suffix):
        return self.storage["ValidatingAdmissionPolicy", f"deluge-config-{suffix}"]["spec"]

    def binding(self, suffix):
        return self.storage["ValidatingAdmissionPolicyBinding", f"deluge-config-{suffix}"]["spec"]

    def test_policies_deny_and_audit(self):
        for suffix in ("pods", "replicasets", "deployments", "scale", "jobs", "volume-aliases"):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.policy(suffix)["failurePolicy"], "Fail")
                self.assertEqual(self.binding(suffix)["policyName"], f"deluge-config-{suffix}")
                self.assertEqual(self.binding(suffix)["validationActions"], ["Deny", "Audit"])

    def test_release_record_is_independent_and_only_mounted_by_deluge(self):
        policy = self.policy("pods")
        self.assertNotIn("paramRef", self.binding("pods"))
        self.assertNotIn("paramKind", policy)
        self.assertNotIn(("ConfigMap", "deluge-config-transfer"), self.resources)
        self.assertNotIn(("ConfigMap", "deluge-config-transfer"), self.storage)
        validation = next(rule["expression"] for rule in policy["validations"]
                          if "v.configMap.name == 'deluge-config-transfer'" in rule["expression"])
        self.assertIn("!v.configMap.optional", validation)
        self.assertIn("v.configMap.items[0].key == 'expected'", validation)
        self.assertIn("m.mountPath == '/run/deluge-transfer/expected'", validation)
        volume = self.values["persistence"]["config-transfer"]
        self.assertEqual(volume["name"], "deluge-config-transfer")
        self.assertEqual(volume["items"], [{"key": "expected", "path": "expected"}])
        self.assertNotIn("optional", volume)

    def test_scope_preserves_other_workloads(self):
        for suffix in ("replicasets", "deployments", "jobs"):
            with self.subTest(suffix=suffix):
                policy = self.policy(suffix)
                self.assertEqual(policy["matchConstraints"]["namespaceSelector"], {
                    "matchLabels": {"kubernetes.io/metadata.name": "media"},
                })
                self.assertIn("v.persistentVolumeClaim.claimName == 'deluge-config-nfs41'",
                              policy["matchConditions"][0]["expression"])
        pod = self.policy("pods")
        self.assertIn("request.namespace == 'media'", pod["matchConditions"][0]["expression"])
        self.assertIn("pods/ephemeralcontainers", pod["matchConstraints"]["resourceRules"][0]["resources"])
        self.assertTrue(any("request.subResource == ''" in rule["expression"]
                            for rule in pod["validations"]))
        scale = self.policy("scale")
        self.assertEqual(scale["matchConstraints"]["resourceRules"][0]["resources"],
                         ["deployments/scale", "replicasets/scale"])
        self.assertIn("request.name == 'deluge'", scale["matchConditions"][0]["expression"])

    def test_controller_provenance_and_alias_checks(self):
        for suffix, account, parent in (
            ("jobs", "cronjob-controller", "CronJob"),
            ("replicasets", "deployment-controller", "Deployment"),
            ("pods", "replicaset-controller", "ReplicaSet"),
            ("pods", "job-controller", "Job"),
        ):
            with self.subTest(suffix=suffix, account=account):
                expression = "\n".join(rule["expression"] for rule in self.policy(suffix)["validations"])
                self.assertIn(f"system:serviceaccount:kube-system:{account}", expression)
                self.assertIn(f"o.kind == '{parent}'", expression)
        pv = self.policy("volume-aliases")
        self.assertEqual(pv["matchConstraints"]["resourceRules"][0]["resources"], ["persistentvolumes"])
        self.assertIn("oldObject.spec.nfs.path", pv["matchConditions"][0]["expression"])
        self.assertIn("object.metadata.name == 'pvc-' + object.spec.claimRef.uid",
                      pv["validations"][0]["expression"])
        self.assertIn("object.spec.nfs.path == '/homelab/media-deluge-config-nfs41-' + object.metadata.name",
                      pv["validations"][0]["expression"])

    def test_writer_and_backup_remain_held_and_match_the_admission_contract(self):
        writer = self.values["controllers"]["deluge"]
        self.assertEqual((writer["replicas"], writer["strategy"]), (0, "Recreate"))
        self.assertEqual(writer["pod"]["nodeSelector"], {"kubernetes.io/hostname": "zimaboard-0"})
        self.assertEqual(writer["initContainers"]["config-verified"]["command"],
                         ["/bin/sh", "/validation/verify-qnap-config.sh", "--writer"])
        self.assertEqual(self.values["persistence"]["config"]["existingClaim"], "deluge-config-nfs41")
        self.assertEqual(self.values["persistence"]["downloads"]["existingClaim"], "media-downloads")

        backup = self.resources["CronJob", "deluge-config-backup"]["spec"]
        self.assertTrue(backup["suspend"])
        self.assertEqual(backup["concurrencyPolicy"], "Forbid")
        pod = backup["jobTemplate"]["spec"]["template"]["spec"]
        self.assertEqual(pod["serviceAccountName"], "deluge-config-backup")
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertEqual(pod["initContainers"][0]["command"], ["/bin/sh", "/validation/verify-qnap-config.sh"])
        claims = {volume["name"]: volume["persistentVolumeClaim"] for volume in pod["volumes"]
                  if "persistentVolumeClaim" in volume}
        self.assertEqual(claims, {
            "active-config": {"claimName": "deluge-config-nfs41", "readOnly": True},
            "backup-config": {"claimName": "deluge-config"},
        })
        self.assertIn({
            "name": "active-config", "mountPath": "/config", "subPath": "active", "readOnly": True,
        }, pod["containers"][0]["volumeMounts"])


if __name__ == "__main__":
    unittest.main()
