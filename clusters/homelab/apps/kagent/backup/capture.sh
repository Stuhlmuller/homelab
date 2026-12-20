#!/bin/sh
# Full logical PostgreSQL capture; credentials and detailed output stay private.
set -eu
umask 077
exec </dev/null >/dev/null 2>&1
exec >>/work/capture.log 2>&1

backup_root=/backup/logical-backups
password_file=/run/secrets/kagent-postgres/password
passfile=/work/pgpass
host=kagent-postgres.kagent.svc.cluster.local
connection="host=$host port=5432 user=kagent dbname=kagent passfile=$passfile connect_timeout=10"
cleanup() { rm -f "$passfile"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

# The existing password Secret is projected read-only. Never place it in argv,
# environment configuration, public logs or the completed recovery set.
password="$(cat "$password_file")"
test -n "$password"
test "$password" != REPLACE_ME
test "$password" = "$(printf '%s' "$password" | tr -d '\r\n')"
escaped_password="$(printf '%s' "$password" | sed 's/[\\:]/\\&/g')"
printf '%s:5432:*:kagent:%s\n' "$host" "$escaped_password" >"$passfile"
chmod 0600 "$passfile"
unset password escaped_password

# Refuse an unexpected destination or a reused timestamp; completed sets and
# failed partials remain available for independent publication and diagnosis.
# Match the media PostgreSQL restore's effective NFSv4.1/remote-lock contract.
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
mkdir -p "$backup_root"
test ! -L "$backup_root"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
printf '%s\n' "$timestamp" | grep -Eq '^[0-9]{8}T[0-9]{6}Z$'
complete="$backup_root/$timestamp"
test ! -e "$complete"
partial="$(mktemp -d "$backup_root/.$timestamp.partial.XXXXXXXX")"
pg_dumpall --database="$connection" --no-password --no-role-passwords \
  --globals-only >"$partial/globals.sql"
pg_dump --dbname="$connection" --no-password --format=custom \
  --lock-wait-timeout=5s --file="$partial/kagent.dump"
test -s "$partial/globals.sql"
test -s "$partial/kagent.dump"
pg_restore --list "$partial/kagent.dump" >/dev/null
(
  cd "$partial"
  sha256sum globals.sql kagent.dump >SHA256SUMS
  sha256sum --check SHA256SUMS
)
sync -f "$partial"
# GNU mv -T prevents nesting into a destination created concurrently.
mv -T --no-clobber -- "$partial" "$complete"
test ! -d "$partial"
sync -f "$backup_root"
# No pruning: offsite publication is operator-owned, so this producer cannot
# determine whether an older capture is the last independently retained copy.
