#!/usr/bin/env python3
"""Check the scheduled evidence required by the Deluge QNAP writer gate."""

from datetime import datetime, timezone
from pathlib import Path
import runpy
import unittest


CHECK = runpy.run_path(str(Path(__file__).with_name("deluge-cutover-check.py")))
SCHEDULED = "2026-12-03T11:50:00Z"
NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
IMAGE = "deluge@sha256:fixture"


class RehearsalEvidence(unittest.TestCase):
    def setUp(self):
        self.cron = {"metadata": {"uid": "deluge-cron-uid"}, "spec": {"suspend": False},
                     "status": {"lastScheduleTime": SCHEDULED}}
        self.backup = {"status": {"lastSuccessfulTime": "2026-12-03T11:30:15Z"}}
        self.pod = {
            "initContainers": [
                {"name": "isolate-network"}, {"name": "restore-archive"},
                {"name": "deluge", "image": IMAGE, "restartPolicy": "Always",
                 "command": ["/bin/sh", "-ec", "exec /bin/sh /rehearsal/run-qnap-deluge.sh"]},
            ],
            "automountServiceAccountToken": False,
            "volumes": [
                {"persistentVolumeClaim": {"claimName": "deluge-config", "readOnly": True}},
                {"persistentVolumeClaim": {"claimName": "deluge-restore-scratch"}},
                {"configMap": {"name": "deluge-restore-verification"}},
            ],
        }
        self.job = {
            "metadata": {
                "annotations": {"batch.kubernetes.io/cronjob-scheduled-timestamp": "2026-12-03T03:50:00-08:00"},
                "ownerReferences": [{"kind": "CronJob", "controller": True, "uid": "deluge-cron-uid"}],
            },
            "status": {"conditions": [{"type": "Complete", "status": "True"}],
                       "completionTime": "2026-12-03T11:51:00Z"},
            "spec": {"template": {"spec": self.pod}},
        }

    def passed(self):
        return CHECK["restore_passed"](self.cron, [self.job], self.backup, IMAGE, NOW)

    def test_accepts_latest_isolated_rehearsal_after_backup(self):
        self.assertTrue(self.passed())

    def test_rejects_wrong_owner_or_unfinished_job(self):
        self.job["metadata"]["ownerReferences"][0]["uid"] = "unrelated"
        self.assertFalse(self.passed())
        self.job["metadata"]["ownerReferences"][0]["uid"] = "deluge-cron-uid"
        self.job["status"]["conditions"] = []
        self.assertFalse(self.passed())

    def test_rejects_stale_evidence_and_earlier_rehearsal(self):
        for date in ("2026-12-02T11:30:15Z", "2026-12-03T11:55:00Z"):
            with self.subTest(date=date):
                self.backup["status"]["lastSuccessfulTime"] = date
                self.assertFalse(self.passed())

    def test_rejects_a_different_image_or_mount(self):
        self.pod["initContainers"][2]["image"] = "other-deluge"
        self.assertFalse(self.passed())
        self.pod["initContainers"][2]["image"] = IMAGE
        self.pod["volumes"][1]["persistentVolumeClaim"]["claimName"] = "deluge-config-qnap"
        self.assertFalse(self.passed())


if __name__ == "__main__":
    unittest.main()
