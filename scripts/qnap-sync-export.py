#!/usr/bin/env python3
"""Read the dedicated QTS export over the operator's existing SSH connection."""

import argparse
import re
import subprocess

NODES = {f"10.1.0.{n}" for n in range(199, 203)}
SHARE = "homelab-sync"
LOCAL = f"/share/CACHEDEV1_DATA/{SHARE}"
V4 = f"/share/NFSv=4/{SHARE}"

# Do not collect other export records, account configuration or file contents.
READ = f"""set -eu
test "$(getcfg {SHARE} path -f /etc/config/smb.conf)" = {LOCAL}
test "$(readlink -f {LOCAL})" = {LOCAL}
test -d {LOCAL}
getcfg Sync_option {LOCAL} -f /etc/config/nfssetting
awk '$5 == "{V4}" {{print "mount", $4, $5}}' /proc/self/mountinfo
for file in /etc/exports /var/lib/nfs/etab /proc/fs/nfsd/exports; do
  awk -v src="$file" '{{gsub(/"/,"",$1)}}
    $1 == "{LOCAL}" || $1 == "{V4}" {{print src, $0}}' "$file"
done
"""


def verify(text, client=None):
    lines = text.splitlines()
    if lines[:2] != ["1", f"mount /{SHARE} {V4}"]:
        raise ValueError("dedicated QTS path, NFSv4 bind or sync option missing")
    configured = {"/etc/exports": {}, "/var/lib/nfs/etab": {}}
    active = {}
    kernel = "/proc/fs/nfsd/exports"
    for line in lines[2:]:
        fields = line.split()
        if len(fields) < 3 or fields[0] not in (*configured, kernel) or fields[1] not in (LOCAL, V4):
            raise ValueError("unexpected export record")
        table, path, *entries = fields
        records = active if table == kernel else configured[table]
        for entry in entries:
            # QTS displays cached domains as *,<address>. Never allow a wildcard export.
            if table == kernel:
                entry = entry.removeprefix("*,")
            match = re.fullmatch(r"([0-9.]+)\(([^()]+)\)", entry)
            if not match or match[1] not in NODES or (path, match[1]) in records:
                raise ValueError("unexpected or duplicate NFS client")
            options = set(match[2].split(","))
            required = {"sync", "rw", "all_squash"}
            required.update({"sec=1", "root_squash"} if table == kernel else
                            {"anonuid=65534", "anongid=65534", "sec=sys"})
            if not required <= options or options & {"async", "ro", "no_all_squash", "no_root_squash"}:
                raise ValueError(f"unsafe export options in {table}")
            for prefix in ("anonuid=", "anongid=", "sec="):
                if any(v.startswith(prefix) and v not in required for v in options):
                    raise ValueError("conflicting export identity or security flavor")
            records[path, match[1]] = options
    expected = {(path, ip) for path in (LOCAL, V4) for ip in NODES}
    if any(set(rows) != expected for rows in configured.values()):
        raise ValueError("both QTS export tables must cover exactly the four Talos nodes")
    if client is not None and (V4, client) not in active:
        raise ValueError("no effective NFSv4 kernel record for this client")
    return sum(path == V4 for path, _ in active)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=sorted(NODES), help="require an active NFSv4 record for this node")
    args = parser.parse_args()
    try:
        result = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
             "-o", "ConnectTimeout=8", "10.1.0.2", "sh", "-s"],
            input=READ, capture_output=True, text=True, timeout=30, check=True)
        count = verify(result.stdout, args.client)
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemExit("QTS read failed or dedicated share absent. Check SSH and the share path.") from error
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f"QTS sync configured for four nodes. Kernel NFSv4 client records checked: {count}.")
    if args.client is None:
        print("Configuration check only. Repeat with --client during each mount test.")


if __name__ == "__main__":
    main()
