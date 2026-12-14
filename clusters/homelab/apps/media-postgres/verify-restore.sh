#!/bin/sh
set -eu
umask 077
export LC_ALL=C

# Discard the public log streams before loading restore SQL.
exec </dev/null >/work/restore.log 2>&1
stage=setup
scratch=
cleanup() {
  status=$?
  trap - EXIT HUP INT TERM
  if [ -n "$scratch" ]; then
    if [ -f "$scratch/data/postmaster.pid" ] &&
       ! pg_ctl -D "$scratch/data" -m immediate -w -t 20 stop; then
      stage=shutdown
      status=1
    elif ! find "$scratch" -depth -delete; then
      stage=cleanup
      status=1
    fi
  fi
  if [ "$status" -ne 0 ]; then
    printf 'Media PostgreSQL QNAP restore failed at %s\n' "$stage"
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
test ! -x /root
test ! -w /root/restore-termination-log

# BEGIN NFSv4.1 mount contract
verify_nfs41_target() {
  awk -v target="$1" '
    $2 == target {
      records++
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
      if (records != 1 || (filesystem != "nfs" && filesystem != "nfs4") ||
          version_keys != 1 || version != "4.1" || ambiguous ||
          !("rw" in flags) || ("ro" in flags) || !("hard" in flags) ||
          soft_mount || ("nolock" in flags) ||
          values["local_lock"] != "none")
        exit 1
    }
  ' "${2:-/proc/mounts}"
}
# END NFSv4.1 mount contract

stage=mount
if ! verify_nfs41_target /target; then
  printf 'Media PostgreSQL QNAP restore requires one hard NFSv4.1 /target mount with remote locking\n' >&2
  exit 1
fi

stage=backup
databases='sonarr-main sonarr-log radarr-main radarr-log prowlarr-main prowlarr-log'
latest=
for candidate in /backup/logical-backups/20??????T??????Z; do
  [ -d "$candidate" ] || continue
  printf '%s\n' "${candidate##*/}" | grep -Eq '^[0-9]{8}T[0-9]{6}Z$' || continue
  latest=$candidate
done
test -n "$latest"
test ! -L "$latest"
backup_id="${latest##*/}"
test "${backup_id%T*}" = "$(date -u +%Y%m%d)"
set -- globals.sql
for database in $databases; do
  set -- "$@" "$database.dump"
done
mkdir /work/backup
for file in SHA256SUMS "$@"; do
  test -f "$latest/$file"
  cp --no-dereference "$latest/$file" /work/backup/
  test ! -L "/work/backup/$file"
done
cd /work/backup
test "$(wc -l < SHA256SUMS)" -eq 7
for file; do
  digest="$(awk -v name="$file" 'NF == 2 && ($2 == name || $2 == "./" name) { print $1 }' SHA256SUMS)"
  printf '%s\n' "$digest" | grep -Eq '^[0-9a-f]{64}$'
  printf '%s  %s\n' "$digest" "$file" | sha256sum --strict --check -
done
test "$(grep -c '^CREATE ROLE media_apps;$' globals.sql)" -eq 1
sed '/^CREATE ROLE media_apps;$/d' globals.sql >/work/globals.sql

stage=init
scratch="$(mktemp -d /target/rehearsal.XXXXXXXX)"
socket=/work/socket
mkdir "$socket"
initdb -D "$scratch/data" -U media_apps \
  --auth-local=trust --auth-host=reject --locale=en_US.utf8 --encoding=UTF8
start_postgres() {
  pg_ctl -D "$scratch/data" -l /work/postgres.log -w -t 45 \
    -o "-c listen_addresses= -c unix_socket_directories=$socket -c fsync=on -c synchronous_commit=on -c shared_buffers=16MB" start
}
start_postgres

stage=logical-restore
psql -X -h "$socket" -U media_apps -d postgres -v ON_ERROR_STOP=1 -f /work/globals.sql
for database in $databases; do
  createdb -h "$socket" -U media_apps -T template0 "$database"
  pg_restore -h "$socket" -U media_apps -d "$database" --exit-on-error "$database.dump"
  psql -X -h "$socket" -U media_apps -d "$database" -At -v ON_ERROR_STOP=1 \
    -c "SELECT EXISTS (SELECT 1 FROM pg_tables WHERE schemaname='public')" | grep -qx t
done

stage=checkpoint
createdb -h "$socket" -U media_apps qnap_rehearsal
psql -X -h "$socket" -U media_apps -d qnap_rehearsal -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE commits (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY)'
started="$(date +%s%3N)"
psql -X -h "$socket" -U media_apps -d qnap_rehearsal -v ON_ERROR_STOP=1 -c CHECKPOINT
checkpoint_ms="$(( $(date +%s%3N) - started ))"

stage=commits
printf '%s\n' 'INSERT INTO commits DEFAULT VALUES;' >/work/commit.sql
pgbench -h "$socket" -U media_apps -n -c 2 -T 30 -R 8 \
  --log --log-prefix=/work/transactions -f /work/commit.sql qnap_rehearsal >/work/pgbench.out
transactions="$(awk '/^number of transactions actually processed: [0-9]+$/ { print $NF }' /work/pgbench.out)"
test "$transactions" -gt 0
grep -Eq '^latency average = [0-9.]+ ms$' /work/pgbench.out
# pgbench logs elapsed microseconds in field 3.
commit_max_ms="$(awk -v count="$transactions" '
  NF != 7 || $3 !~ /^[0-9]+$/ { bad=1 }
  $3 > max { max=$3 }
  END { if (bad || NR != count) exit 1; printf "%.3f", max / 1000 }
' /work/transactions.*)"

stage=restart
pg_ctl -D "$scratch/data" -w -t 45 -m immediate stop
start_postgres
test "$(psql -X -h "$socket" -U media_apps -d qnap_rehearsal -At -v ON_ERROR_STOP=1 \
  -c 'SELECT count(*) FROM commits')" -eq "$transactions"

stage=integrity
pg_amcheck -h "$socket" -U media_apps --all --install-missing --heapallindexed
pg_ctl -D "$scratch/data" -w -t 45 -m fast stop

stage=receipt
{
  printf 'backup_id=%s\ncompleted_at=%s\n' "$backup_id" "$(date -u +%FT%TZ)"
  printf 'databases=6\nreplayed_transactions=%s\ncheckpoint_ms=%s\n' "$transactions" "$checkpoint_ms"
  sed -n 's/^latency average = \([0-9.]*\) ms$/commit_average_ms=\1/p' /work/pgbench.out
  printf 'commit_max_ms=%s\n' "$commit_max_ms"
} >"$scratch/receipt"
mv -T "$scratch/receipt" /target/.restore-verification
