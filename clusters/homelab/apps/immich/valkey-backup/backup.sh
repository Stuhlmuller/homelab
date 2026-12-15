#!/bin/sh
# Periodic point-in-time RDB capture; this component is intentionally inactive.
set -eu
umask 077
exec </dev/null
# Keep native diagnostics and queue contents out of Pod logs.
exec 3>&2 >/dev/null 2>&1

restore_pid=
stage=mount
cleanup() {
  result=$?
  trap - EXIT HUP INT TERM
  if [ -n "$restore_pid" ]; then
    kill -TERM "$restore_pid" 2>/dev/null || true
    wait "$restore_pid" 2>/dev/null || true
  fi
  if [ "$result" -ne 0 ]; then
    printf 'Valkey backup failed during %s. No retained recovery point was removed.\n' "$stage" >&3
  fi
  exit "$result"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

backup_root=/backup/immich-valkey
source_host=immich-valkey.immich.svc.cluster.local

# Require the same effective NFSv4.1 and remote-lock contract as the writer.
awk '
  $2 == "/backup" {
    records++; filesystem=$3
    n=split($4, options, ",")
    for(i=1; i<=n; i++) {
      option=options[i]; if(seen[option]++) bad=1
      eq=index(option,"=")
      if(eq) { key=substr(option,1,eq-1); if(key in values) bad=1; values[key]=substr(option,eq+1) }
      else { flags[option]=1; if(option ~ /^soft/) bad=1 }
    }
  }
  END {
    versions=("vers" in values)+("nfsvers" in values)
    version=("vers" in values)?values["vers"]:values["nfsvers"]
    if(records!=1 || (filesystem!="nfs" && filesystem!="nfs4") || bad ||
       versions!=1 || version!="4.1" || !("hard" in flags) || !("rw" in flags) ||
       ("ro" in flags) || ("nolock" in flags) || values["local_lock"]!="none") exit 1
  }
' /proc/mounts
test -d /backup
test ! -L /backup
if [ -e "$backup_root" ]; then
  test -d "$backup_root"
  test ! -L "$backup_root"
else
  mkdir "$backup_root"
fi
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
printf '%s\n' "$timestamp" | grep -Eq '^[0-9]{8}T[0-9]{6}Z$'
complete="$backup_root/$timestamp"
test ! -e "$complete"
test ! -L "$complete"
partial="$(mktemp -d "$backup_root/.$timestamp.partial.XXXXXXXX")"
stage=capture
# Full synchronization can fork the source. Check its headroom before activation.
valkey-cli -e -h "$source_host" -p 6379 --rdb "$partial/dump.rdb"
stage=validation
test -s "$partial/dump.rdb"
valkey-check-rdb "$partial/dump.rdb"

# Only the child can serve this socket. Wait for loading to finish before DBSIZE.
stage=restore
mkdir -m 700 /work/restore
cp "$partial/dump.rdb" /work/restore/dump.rdb
cmp "$partial/dump.rdb" /work/restore/dump.rdb
valkey-server --dir /work/restore --dbfilename dump.rdb --port 0 \
  --unixsocket /work/restore.sock --unixsocketperm 0600 --appendonly no \
  --save '' --daemonize no &
restore_pid=$!
local_cli() {
  valkey-cli -e --raw -s /work/restore.sock "$@"
}
attempt=0
until [ "$(local_cli ping)" = PONG ]; do
  kill -0 "$restore_pid"
  attempt=$((attempt + 1))
  test "$attempt" -lt 60
  sleep 1
done
dbsize="$(local_cli dbsize)"
case "$dbsize" in ''|*[!0-9]*) exit 1 ;; esac
local_cli shutdown nosave
wait "$restore_pid"
restore_pid=
printf 'isolated_restore=ready\ndbsize=%s\n' "$dbsize" >"$partial/restore-check.txt"

stage=publication
(
  cd "$partial"
  sha256sum dump.rdb restore-check.txt >SHA256SUMS
  sha256sum --check SHA256SUMS
)
sync -f "$partial"
mv -T --no-clobber -- "$partial" "$complete"
test ! -e "$partial"
sync -f "$backup_root"
# No pruning: preserve every retained recovery point until a separate retention
# policy proves an older version exists in independent, verified storage.
