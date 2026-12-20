#!/bin/sh
set -eu
export LC_ALL=C

fail() {
  printf 'media PostgreSQL startup validation failed: %s\n' "$1" >&2
  exit 1
}

data_root=/var/lib/postgresql/data
data="$data_root/pgdata"
authorization=/run/media-postgres-transfer/expected
receipt="$data/.writer-transfer"

verify_nfs41_target() {
  # The provisioner names its PV subdirectory media-media-postgres-data-nfs41-pvc-<PVC UID>.
  awk -v target="$1" '
    $2 == target {
      records++
      source = $1
      source_prefix = "10.1.0.2:/homelab/media-media-postgres-data-nfs41-pvc-"
      valid_uid = index(source, source_prefix) == 1
      uid = substr(source, length(source_prefix) + 1)
      if (length(uid) != 36 || substr(uid, 9, 1) != "-" ||
          substr(uid, 14, 1) != "-" || substr(uid, 19, 1) != "-" ||
          substr(uid, 24, 1) != "-") valid_uid = 0
      for (j = 1; j <= length(uid); j++) {
        character = substr(uid, j, 1)
        if ((j == 9 || j == 14 || j == 19 || j == 24) && character == "-") continue
        if (character !~ /^[0-9a-f]$/) valid_uid = 0
      }
      filesystem = $3
      option_count = split($4, options, ",")
      for (i = 1; i <= option_count; i++) {
        option = options[i]
        if (seen_options[option]++) ambiguous = 1
        equals = index(option, "=")
        if (equals) {
          key = substr(option, 1, equals - 1)
          value = substr(option, equals + 1)
          if (key in values) ambiguous = 1
          values[key] = value
        } else {
          flags[option] = 1
        }
      }
    }
    END {
      version_keys = ("vers" in values) + ("nfsvers" in values)
      version = ("vers" in values) ? values["vers"] : values["nfsvers"]
      for (flag in flags)
        if (flag ~ /^soft/) soft_mount = 1
      if (records != 1 || !valid_uid ||
          (filesystem != "nfs" && filesystem != "nfs4") ||
          version_keys != 1 || version != "4.1" || ambiguous ||
          !("rw" in flags) || ("ro" in flags) || !("hard" in flags) ||
          soft_mount || ("nolock" in flags) || values["local_lock"] != "none")
        exit 1
      print uid
    }
  ' "${2:-/proc/mounts}"
}

pvc_uid="$(verify_nfs41_target "$data_root")" || fail 'data path is not one hard NFSv4.1 mount with remote locking'
[ ! -L "$data_root" ] || fail 'data mount path is a symlink'
[ ! -L "$data" ] || fail 'PGDATA is a symlink'
[ -d "$data" ] || fail 'PGDATA is missing; automatic initialization is disabled'
[ ! -L "$data/PG_VERSION" ] || fail 'PG_VERSION is a symlink'
[ -s "$data/PG_VERSION" ] || fail 'PG_VERSION is missing or empty'
[ "$(cat "$data/PG_VERSION")" = 14 ] || fail 'PG_VERSION is not 14'
[ -d "$data/global" ] && [ ! -L "$data/global" ] || fail 'PostgreSQL global directory is missing or unsafe'
[ -s "$data/global/pg_control" ] && [ ! -L "$data/global/pg_control" ] || fail 'PostgreSQL control file is missing or unsafe'
[ -d "$data/base" ] && [ ! -L "$data/base" ] || fail 'PostgreSQL database directory is missing or unsafe'
[ -d "$data/pg_wal" ] && [ ! -L "$data/pg_wal" ] || fail 'PostgreSQL WAL directory is missing or unsafe'
[ -d "$data/pg_tblspc" ] && [ ! -L "$data/pg_tblspc" ] || fail 'PostgreSQL tablespace directory is missing or unsafe'
[ -z "$(find "$data/pg_tblspc" -maxdepth 1 -type l -print -quit)" ] ||
  fail 'PostgreSQL data references an external tablespace'
for marker in "$data_root/.logical-restore-in-progress" "$data/.logical-restore-in-progress"; do
  [ ! -e "$marker" ] && [ ! -L "$marker" ] || fail 'an interrupted logical restore needs operator recovery'
done

for candidate in "$data_root"/pgdata.restoring-*; do
  [ ! -e "$candidate" ] && [ ! -L "$candidate" ] || fail 'an unfinished restore directory needs operator recovery'
done

control="$(pg_controldata --pgdata="$data" 2>&1)" || fail 'pg_controldata rejected the data directory'
if printf '%s\n' "$control" | grep -q '^WARNING:'; then
  fail 'pg_controldata reported corrupt or unsupported control data'
fi
system_identifier="$(printf '%s\n' "$control" | sed -n 's/^Database system identifier: *\([1-9][0-9]*\)$/\1/p')"
case "$system_identifier" in
  ''|*[!0-9]*)
    fail 'PostgreSQL system identifier is missing or ambiguous' ;;
esac
printf '%s\n' "$control" | grep -Eq '^Database cluster state: +[^[:space:]].*$' ||
  fail 'PostgreSQL cluster state is missing'

# Reuse the same authorization for restarts of this accepted copy. An offline
# transfer or logical restore requires a new operator-authorized transfer ID.
[ ! -L "${authorization%/*}" ] && [ -f "$authorization" ] && [ ! -L "$authorization" ] ||
  fail 'operator transfer authorization is missing or unsafe'
[ -f "$receipt" ] && [ ! -L "$receipt" ] ||
  fail 'PGDATA transfer receipt is missing or unsafe'
IFS= read -r transfer_line < "$authorization" ||
  fail 'operator transfer authorization has no transfer ID'
case "$transfer_line" in
  transfer_id=*) transfer_id="${transfer_line#transfer_id=}" ;;
  *) fail 'operator transfer authorization has no transfer ID' ;;
esac
case "$transfer_id" in
  *[!0-9a-f]*) fail 'operator transfer ID is malformed' ;;
esac
[ "${#transfer_id}" -eq 32 ] || fail 'operator transfer ID is malformed'

# Compare exact bytes to reject unknown fields, duplicate keys and partial records.
transfer_record() {
  printf 'transfer_id=%s\npvc_uid=%s\nsystem_identifier=%s\n' \
    "$transfer_id" "$pvc_uid" "$system_identifier"
}
transfer_record | cmp -s - "$authorization" ||
  fail 'operator transfer authorization does not match the mounted PVC and PostgreSQL identity'
transfer_record | cmp -s - "$receipt" ||
  fail 'PGDATA transfer receipt does not match the operator authorization'

printf 'validated existing PostgreSQL 14 data on hard NFSv4.1 with remote locking\n'
