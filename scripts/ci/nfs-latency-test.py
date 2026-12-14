#!/usr/bin/env python3
"""Deterministic tests for redacted Talos NFS counter comparison."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("nfs_latency", ROOT / "scripts/nfs-latency.py")
TRIAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TRIAGE)


def mountinfo():
    return "\n".join([
        "21 1 0:51 / /synthetic/a rw - nfs 10.1.0.2:/share rw,vers=3",
        "22 1 0:51 /child /synthetic/a-bind rw - nfs 10.1.0.2:/share rw,vers=3",
        "23 1 0:52 / /synthetic/b rw - nfs4 10.1.0.2:/ rw,vers=4.1",
    ])


def mountstats(before=False, alias=True, versions=True):
    v3_read = (10, 10, 0, 1000, 1000, 20, 30, 60, 0)
    v3_write = (5, 5, 0, 500, 1000, 10, 25, 45, 0)
    v3_commit = (2, 2, 0, 100, 100, 5, 10, 15, 0)
    v41_getattr = (4, 4, 0, 100, 100, 3, 10, 20, 0)
    v41_write = (2, 2, 0, 200, 400, 5, 15, 30, 0)
    if not before:
        v3_read = tuple(x + y for x, y in zip(v3_read, (10, 12, 1, 1000, 2000, 100, 300, 800, 0)))
        v3_write = tuple(x + y for x, y in zip(v3_write, (4, 5, 0, 400, 800, 40, 120, 400, 0)))
        v3_commit = tuple(x + y for x, y in zip(v3_commit, (1, 1, 0, 50, 50, 2, 4, 8, 0)))
        v41_getattr = tuple(x + y for x, y in zip(v41_getattr, (3, 3, 0, 75, 75, 3, 6, 12, 0)))
        v41_write = tuple(x + y for x, y in zip(v41_write, (2, 3, 0, 200, 400, 6, 20, 42, 0)))

    def block(source, path, filesystem, version, operations):
        if not versions:
            version = ""
        lines = [
            f"device {source} mounted on {path} with fstype {filesystem} statvers=1.1",
            f"\topts: rw,hard,vers={version},proto=tcp",
            "\tper-op statistics",
        ]
        lines.extend(f"\t{name}: {' '.join(map(str, counters))}" for name, counters in operations.items())
        return "\n".join(lines)

    blocks = [block("10.1.0.2:/share", "/synthetic/a", "nfs", "3",
                    {"READ": v3_read, "WRITE": v3_write, "COMMIT": v3_commit})]
    if alias:
        blocks.append(block("10.1.0.2:/share", "/synthetic/a-bind", "nfs", "3",
                            {"READ": v3_read, "WRITE": v3_write, "COMMIT": v3_commit}))
    blocks.append(block("10.1.0.2:/", "/synthetic/b", "nfs4", "4.1",
                        {"GETATTR": v41_getattr, "WRITE": v41_write}))
    return "\n".join(blocks)


class NfsLatencyTests(unittest.TestCase):
    def snapshot(self, text=None, info=None):
        return TRIAGE.parse_mountstats(
            mountstats() if text is None else text,
            TRIAGE.parse_mountinfo(mountinfo() if info is None else info),
        )

    def test_versions_are_separate_and_bind_alias_rpc_counters_count_once(self):
        old = self.snapshot(mountstats(before=True))
        new = self.snapshot(mountstats())
        totals = TRIAGE.compare_snapshots(old, new, 10)
        self.assertEqual(set(totals), {"3", "4.1"})
        self.assertEqual(totals["3"]["devices"], 1)
        self.assertEqual(totals["3"]["ops"], 15)
        self.assertEqual(totals["3"]["retrans"], 3)
        self.assertEqual(totals["3"]["timeouts"], 1)
        self.assertEqual(totals["3"]["write_ops"], 5)
        self.assertAlmostEqual(totals["3"]["rtt_ms"] / totals["3"]["ops"], 424 / 15)
        self.assertEqual(totals["4.1"]["devices"], 1)
        self.assertEqual(totals["4.1"]["ops"], 5)
        report = TRIAGE.format_report("test-node", 10, totals)
        self.assertIn("nfsvers=3", report)
        self.assertIn("nfsvers=4.1", report)
        self.assertNotIn("/synthetic", report)
        self.assertNotIn("10.1.0.2", report)

    def test_rpc_can_complete_between_aliases_without_double_counting(self):
        text = mountstats(before=True).replace("READ: 10 10", "READ: 9 9", 1)
        before = self.snapshot(text)
        self.assertEqual(before["0:51"].operations["READ"][0], 10)
        totals = TRIAGE.compare_snapshots(before, self.snapshot(), 10)
        self.assertEqual(totals["3"]["ops"], 15)

    def test_incompatible_aliases_are_rejected(self):
        for old, new in [("READ:", "READ_PLUS:"), ("vers=3", "vers=4.1")]:
            with self.subTest(old=old), self.assertRaises(TRIAGE.TriageError):
                self.snapshot(mountstats().replace(old, new, 1))

    def test_decreasing_alias_counters_are_rejected(self):
        text = mountstats(before=True).replace("READ: 10 10", "READ: 11 11", 1)
        with self.assertRaisesRegex(TRIAGE.TriageError, "conflicting shared RPC"):
            self.snapshot(text)

    def test_alias_source_labels_do_not_duplicate_shared_counters(self):
        text = mountstats(before=True).replace(
            "device 10.1.0.2:/share mounted on /synthetic/a-bind",
            "device 10.1.0.2:/share/alias mounted on /synthetic/a-bind",
        )
        parsed = self.snapshot(text)
        self.assertEqual(len(parsed), 2)

    def test_non_nfs_mountstats_records_are_skipped(self):
        text = "device tmpfs mounted on /tmp with fstype tmpfs statvers=1.0\n" + mountstats()
        self.assertEqual(len(self.snapshot(text)), 2)

    def test_missing_mountinfo_match_is_rejected(self):
        with self.assertRaisesRegex(TRIAGE.TriageError, "no matching mountinfo"):
            self.snapshot(info="")

    def test_mountstats_must_cover_each_nfs_mount_and_match_filesystem(self):
        with self.assertRaisesRegex(TRIAGE.TriageError, "device sets differ"):
            self.snapshot(mountstats(alias=False))
        with self.assertRaisesRegex(TRIAGE.TriageError, "no matching mountinfo"):
            self.snapshot(mountstats().replace("fstype nfs4", "fstype nfs", 1))

    def test_missing_protocol_version_is_rejected(self):
        with self.assertRaisesRegex(TRIAGE.TriageError, "explicit NFS version"):
            self.snapshot(mountstats(versions=False, alias=False))

    def test_incomplete_or_nonnumeric_counters_are_rejected(self):
        for replacement in ("READ: 1 1 0 100 100 0 1", "READ: 1 1 0 100 100 0 x 1 0"):
            with self.subTest(replacement=replacement):
                text = mountstats(before=True, alias=False).replace(
                    "READ: 10 10 0 1000 1000 20 30 60 0", replacement
                )
                with self.assertRaises(TRIAGE.TriageError):
                    self.snapshot(text)

    def test_reset_mount_set_and_empty_interval_fail_closed(self):
        old = self.snapshot(mountstats())
        with self.assertRaisesRegex(TRIAGE.TriageError, "counters reset"):
            TRIAGE.compare_snapshots(old, self.snapshot(mountstats(before=True)), 10)
        changed = dict(old)
        del changed["0:52"]
        with self.assertRaisesRegex(TRIAGE.TriageError, "device set changed"):
            TRIAGE.compare_snapshots(old, changed, 10)
        with self.assertRaisesRegex(TRIAGE.TriageError, "no NFS operations"):
            TRIAGE.compare_snapshots(old, old, 10)
        changed_operations = dict(old)
        device = changed_operations["0:51"]
        changed_operations["0:51"] = TRIAGE.DeviceStats(
            device.device_id, device.version, {"READ": device.operations["READ"]}
        )
        with self.assertRaisesRegex(TRIAGE.TriageError, "operation set changed"):
            TRIAGE.compare_snapshots(old, changed_operations, 10)

    def test_talos_reads_are_read_only_and_capture_private_text(self):
        result = Mock(returncode=0, stdout="private proc text", stderr="")
        with patch.object(TRIAGE.subprocess, "run", return_value=result) as run:
            self.assertEqual(
                TRIAGE._read_talos("10.1.0.199", "10.1.0.200", "/proc/1/mountstats"),
                "private proc text",
            )
        self.assertEqual(run.call_args.args[0], [
            "talosctl", "-e", "10.1.0.199", "-n", "10.1.0.200", "read", "/proc/1/mountstats"
        ])
        self.assertTrue(run.call_args.kwargs["capture_output"])
        self.assertEqual(run.call_args.kwargs["timeout"], 20)


if __name__ == "__main__":
    unittest.main()
