"""Read-only, path-redacted NFS RPC latency summary from Talos mount counters."""

import argparse
import re
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass


class TriageError(ValueError):
    """Snapshots cannot support a safe interval comparison."""


@dataclass(frozen=True)
class DeviceStats:
    device_id: str
    version: str
    operations: dict[str, tuple[int, ...]]


COUNTER_COUNT = 9
NFS_TYPES = {"nfs", "nfs4"}
MOUNT_PATH_ESCAPE = re.compile(r"\\([0-7]{3})")


def _unescape_mount_path(value):
    if "\\" not in value:
        return value
    return MOUNT_PATH_ESCAPE.sub(lambda match: chr(int(match.group(1), 8)), value)


def parse_mountinfo(text):
    """Map NFS mount points to Linux device IDs; caller never prints paths."""
    mounts = {}
    for line_number, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        try:
            separator = fields.index("-")
        except ValueError:
            raise TriageError(f"mountinfo line {line_number} lacks a separator") from None
        if len(fields) <= separator + 2 or len(fields) < 5:
            raise TriageError(f"mountinfo line {line_number} is incomplete")
        filesystem = fields[separator + 1]
        if filesystem not in NFS_TYPES:
            continue
        device_id = fields[2]
        if not re.fullmatch(r"[0-9]+:[0-9]+", device_id):
            raise TriageError(f"mountinfo line {line_number} has an invalid device ID")
        mountpoint = _unescape_mount_path(fields[4])
        if mountpoint in mounts:
            raise TriageError(f"mountinfo line {line_number} duplicates an NFS mount point")
        mounts[mountpoint] = (device_id, filesystem)
    return mounts


def _parse_device_header(line, line_number):
    body = line[len("device "):]
    try:
        source, body = body.split(" mounted on ", 1)
        mountpoint, body = body.split(" with fstype ", 1)
        filesystem, *_ = body.split()
    except ValueError:
        raise TriageError(f"mountstats line {line_number} has an invalid device header") from None
    if filesystem not in NFS_TYPES:
        return None
    if not source:
        raise TriageError(f"mountstats line {line_number} lacks a device source")
    return _unescape_mount_path(mountpoint), filesystem


def parse_mountstats(text, mountinfo):
    """Parse operation counters, deduplicating aliases by mountinfo dev ID."""
    records = []
    current = None
    in_operations = False

    def finish():
        if current is not None:
            records.append(current)

    for line_number, line in enumerate(text.splitlines(), 1):
        if line.startswith("device "):
            finish()
            header = _parse_device_header(line, line_number)
            current = None if header is None else {
                "mountpoint": header[0], "filesystem": header[1],
                "options": None, "operations": {},
            }
            in_operations = False
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("opts:"):
            current["options"] = stripped.split(":", 1)[1].strip()
        elif stripped == "per-op statistics":
            in_operations = True
        elif in_operations and stripped:
            if ":" not in stripped:
                raise TriageError(f"mountstats line {line_number} has invalid operation counters")
            operation, raw_counters = stripped.split(":", 1)
            try:
                counters = tuple(map(int, raw_counters.split()))
            except ValueError:
                raise TriageError(f"mountstats line {line_number} has nonnumeric counters") from None
            if not operation or len(counters) not in (8, COUNTER_COUNT):
                raise TriageError(f"mountstats line {line_number} has insufficient counters")
            if operation in current["operations"]:
                raise TriageError(f"mountstats line {line_number} repeats an operation")
            current["operations"][operation] = counters + ((0,) if len(counters) == 8 else ())
    finish()

    devices = {}
    matched_mountpoints = set()
    for record in records:
        options = record["options"]
        if options is None:
            raise TriageError("mountstats lacks NFS mount options")
        version = next((item.split("=", 1)[1] for item in options.split(",")
                        if item.startswith("vers=")), None)
        if not version:
            raise TriageError("mountstats lacks an explicit NFS version")
        mount = mountinfo.get(record["mountpoint"])
        if mount is None or mount[1] != record["filesystem"]:
            raise TriageError("mountstats NFS entry has no matching mountinfo device")
        matched_mountpoints.add(record["mountpoint"])
        device_id, _ = mount
        if not record["operations"]:
            raise TriageError("mountstats has no NFS operation counters")
        device = DeviceStats(device_id, version, record["operations"])
        existing = devices.get(device_id)
        # Linux reads the live counters again for each bind mount. Keep the
        # last observation of the device, never a sum across its aliases.
        if existing is not None:
            if existing.version != version or existing.operations.keys() != device.operations.keys():
                raise TriageError("mount aliases disagree on NFS version or operation set")
            for operation, previous in existing.operations.items():
                if any(new < old for old, new in zip(previous, device.operations[operation])):
                    raise TriageError("mount aliases have conflicting shared RPC counters")
        devices[device_id] = device
    if not devices:
        raise TriageError("no NFS mount counters were available")
    if matched_mountpoints != set(mountinfo):
        raise TriageError("mountinfo and mountstats NFS device sets differ")
    return devices


def compare_snapshots(before, after, interval_seconds):
    if interval_seconds <= 0:
        raise TriageError("sample interval must be positive")
    if set(before) != set(after):
        raise TriageError("NFS device set changed between snapshots")
    totals = defaultdict(lambda: {
        "devices": 0, "ops": 0, "retrans": 0, "timeouts": 0,
        "queue_ms": 0, "rtt_ms": 0, "execute_ms": 0,
        "write_ops": 0, "write_rtt_ms": 0, "write_execute_ms": 0,
    })
    for device_id, old in before.items():
        new = after[device_id]
        if old.version != new.version:
            raise TriageError("NFS version changed between snapshots")
        if set(old.operations) != set(new.operations):
            raise TriageError("NFS operation set changed between snapshots")
        aggregate = totals[new.version]
        aggregate["devices"] += 1
        for operation, old_counters in old.operations.items():
            new_counters = new.operations[operation]
            if len(old_counters) != COUNTER_COUNT or len(new_counters) != COUNTER_COUNT:
                raise TriageError("NFS operation counters are incomplete")
            delta = tuple(right - left for left, right in zip(old_counters, new_counters))
            if any(value < 0 for value in delta):
                raise TriageError("NFS counters reset; discard this sample pair")
            operations, transmissions, timeouts, _, _, queue, rtt, execute, _ = delta
            retransmissions = transmissions - operations
            if retransmissions < 0:
                raise TriageError("NFS transmission counters are inconsistent")
            aggregate["ops"] += operations
            aggregate["retrans"] += retransmissions
            aggregate["timeouts"] += timeouts
            aggregate["queue_ms"] += queue
            aggregate["rtt_ms"] += rtt
            aggregate["execute_ms"] += execute
            if operation.upper() in {"WRITE", "COMMIT"}:
                aggregate["write_ops"] += operations
                aggregate["write_rtt_ms"] += rtt
                aggregate["write_execute_ms"] += execute
    if not any(total["ops"] for total in totals.values()):
        raise TriageError("no NFS operations occurred during the sample interval")
    return totals


def _read_talos(endpoint, node, path):
    try:
        result = subprocess.run(
            ["talosctl", "-e", endpoint, "-n", node, "read", path],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise TriageError("Talos read failed or timed out") from None
    if result.returncode:
        raise TriageError("Talos read failed")
    return result.stdout


def read_snapshot(endpoint, node):
    # Keep both private proc files in memory. Never write or print their contents.
    mountinfo = _read_talos(endpoint, node, "/proc/1/mountinfo")
    mountstats = _read_talos(endpoint, node, "/proc/1/mountstats")
    return parse_mountstats(mountstats, parse_mountinfo(mountinfo))


def format_report(node, interval_seconds, totals):
    lines = [f"node={node} interval_seconds={interval_seconds:.1f}"]
    for version, values in sorted(totals.items()):
        ops = values["ops"]
        if not ops:
            continue
        writes = values["write_ops"]
        write_rtt = values["write_rtt_ms"] / writes if writes else None
        write_execute = values["write_execute_ms"] / writes if writes else None
        lines.append(
            f"nfsvers={version} unique_devices={values['devices']} "
            f"ops_per_second={ops / interval_seconds:.2f} "
            f"retransmissions={values['retrans']} major_timeouts={values['timeouts']} "
            f"avg_queue_ms={values['queue_ms'] / ops:.3f} "
            f"avg_rtt_ms={values['rtt_ms'] / ops:.3f} "
            f"avg_execute_ms={values['execute_ms'] / ops:.3f} "
            f"write_commit_ops_per_second={writes / interval_seconds:.2f} "
            f"write_commit_avg_rtt_ms={write_rtt if write_rtt is not None else 'n/a'} "
            f"write_commit_avg_execute_ms={write_execute if write_execute is not None else 'n/a'}"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True, help="Talos API endpoint")
    parser.add_argument("--node", required=True, help="Talos node address")
    parser.add_argument("--interval-seconds", type=int, default=10)
    args = parser.parse_args(argv)
    if not 1 <= args.interval_seconds <= 300:
        parser.error("--interval-seconds must be between 1 and 300")
    try:
        before = read_snapshot(args.endpoint, args.node)
        started = time.monotonic()
        time.sleep(args.interval_seconds)
        after = read_snapshot(args.endpoint, args.node)
        elapsed = time.monotonic() - started
        totals = compare_snapshots(before, after, elapsed)
        print(format_report(args.node, elapsed, totals))
    except TriageError as error:
        print(f"NFS triage unavailable: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
