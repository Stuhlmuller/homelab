#!/bin/sh
set -eu
export LC_ALL=C

fail() {
  printf 'Deluge QNAP config verification failed: %s\n' "$1" >&2
  exit 1
}

case "${1:-}:$#" in
  :0) writer=false ;;
  --writer:1) writer=true ;;
  *) fail 'invalid validation mode' ;;
esac

target=/target
expected=/run/deluge-transfer/expected
config="$target/active"
receipt="$config/.deluge-transfer"

pvc_uid="$(awk -v target="$target" '
  $2 == target {
    records++
    prefix = "10.1.0.2:/homelab/media-deluge-config-nfs41-pvc-"
    uid = substr($1, length(prefix) + 1)
    if (index($1, prefix) != 1 || length(uid) != 36 ||
        uid !~ /^[0-9a-f]+-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+$/ ||
        substr(uid, 9, 1) != "-" || substr(uid, 14, 1) != "-" ||
        substr(uid, 19, 1) != "-" || substr(uid, 24, 1) != "-")
      invalid = 1
    if ($3 != "nfs4" && $3 != "nfs")
      invalid = 1
    count = split($4, options, ",")
    for (i = 1; i <= count; i++) {
      split(options[i], option, "=")
      if (seen[option[1]]++ || option[1] ~ /^soft/ ||
          option[1] == "nolock")
        invalid = 1
      if (option[1] == "vers" || option[1] == "nfsvers") {
        versions++
        if (options[i] !~ /^(nfs)?vers=4[.]1$/)
          invalid = 1
      }
      flags[options[i]] = 1
    }
  }
  END {
    if (records != 1 || versions != 1 || invalid || !flags["hard"] ||
        !flags["ro"] || flags["rw"] || !flags["local_lock=none"])
      exit 1
    print uid
  }
' /proc/mounts)" || fail 'expected one read-only hard NFSv4.1 mount with remote locking'

[ -d "$target" ] && [ ! -L "$target" ] && [ -d "$config" ] && [ ! -L "$config" ] &&
  [ -d "$config/state" ] && [ ! -L "$config/state" ] ||
  fail 'active configuration or state directory is missing or unsafe'

for name in core.conf auth; do
  file="$config/$name"
  [ -f "$file" ] && [ ! -L "$file" ] && [ -s "$file" ] && [ -r "$file" ] ||
    fail 'required configuration or torrent state is missing or unsafe'
done

for name in torrents.state torrents.fastresume; do
  primary="$config/state/$name"
  [ ! -L "$primary" ] || fail 'required torrent state is missing or unsafe'
  if [ "$writer" = true ] && [ ! -e "$primary" ]; then
    backup="$primary.bak"
    interrupted="$primary.tmp"
    [ -f "$backup" ] && [ ! -L "$backup" ] && [ -s "$backup" ] && [ -r "$backup" ] &&
      [ -f "$interrupted" ] && [ ! -L "$interrupted" ] && [ -r "$interrupted" ] ||
      fail 'missing torrent state has no safe interrupted-save evidence'
  else
    [ -f "$primary" ] && [ -s "$primary" ] && [ -r "$primary" ] ||
      fail 'required torrent state is missing or unsafe'
  fi
done

for file in "$config/session.state" "$config/session.state.bak"; do
  [ ! -L "$file" ] || fail 'session state is unsafe'
done
if ! { [ -f "$config/session.state" ] && [ -s "$config/session.state" ] && [ -r "$config/session.state" ]; } &&
   ! { [ -f "$config/session.state.bak" ] && [ -s "$config/session.state.bak" ] && [ -r "$config/session.state.bak" ]; }; then
  fail 'session state and its backup are missing or unreadable'
fi

[ ! -L "${expected%/*}" ] && [ -f "$expected" ] && [ ! -L "$expected" ] ||
  fail 'operator authorization is missing or unsafe'
[ -f "$receipt" ] && [ ! -L "$receipt" ] || fail 'active transfer receipt is missing or unsafe'
{
  IFS= read -r transfer_line &&
  IFS= read -r claim_line &&
  IFS= read -r archive_line
} < "$expected" || fail 'operator authorization is incomplete'
case "$transfer_line" in
  transfer_id=*) transfer_id="${transfer_line#transfer_id=}" ;;
  *) fail 'operator transfer ID is missing' ;;
esac
case "$archive_line" in
  archive_sha256=*) archive_sha256="${archive_line#archive_sha256=}" ;;
  *) fail 'operator archive digest is missing' ;;
esac
case "$transfer_id$archive_sha256" in
  *[!0-9a-f]*) fail 'operator transfer ID or archive digest is malformed' ;;
esac
[ "${#transfer_id}" -eq 32 ] && [ "${#archive_sha256}" -eq 64 ] ||
  fail 'operator transfer ID or archive digest is malformed'
[ "$claim_line" = "pvc_uid=$pvc_uid" ] || fail 'operator authorization names a different PVC'

record() {
  printf 'transfer_id=%s\npvc_uid=%s\narchive_sha256=%s\n' "$transfer_id" "$pvc_uid" "$archive_sha256"
}
record | cmp -s - "$expected" || fail 'operator authorization is malformed'
record | cmp -s - "$receipt" || fail 'active transfer receipt does not match operator authorization'
