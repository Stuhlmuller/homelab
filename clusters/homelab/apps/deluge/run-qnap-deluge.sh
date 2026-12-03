#!/bin/sh
set -eu

test "$(stat -c '%u:%g:%a' /config)" = "${PUID}:${PGID}:700"
validate_session_states() {
  timeout 15s python3 - "$@" <<'PY'
import libtorrent as lt, sys
session = lt.session()
for path in sys.argv[1:]:
    with open(path, "rb") as state_file:
        state = lt.bdecode(state_file.read())
    session.load_state(state)
PY
}

normalize_web_daemon_host() {
  python3 - <<'PY'
import os
from deluge.config import Config

if os.path.exists("/config/hostlist.conf"):
    config = Config("hostlist.conf", config_dir="/config")
    hosts = config.get("hosts", [])
    changed = False
    for host in hosts:
        if isinstance(host, list) and len(host) > 1 and host[1] == "localhost":
            host[1] = "127.0.0.1"
            changed = True
    if changed:
        config["hosts"] = hosts
        if not config.save():
            raise RuntimeError("Unable to save normalized Deluge hostlist")
        print("Normalized Deluge Web daemon host to 127.0.0.1")
PY
}

state=/config/session.state
backup=${state}.bak
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"

if ! [ -e "$state" ] && ! [ -e "$backup" ]; then
  echo "No persisted session state found; allowing Deluge to initialize it"
elif ! [ -s "$state" ] || ! validate_session_states "$state"; then
  test -s "$backup"
  validate_session_states "$backup"
  if [ -e "$state" ]; then
    archive="${state}.broken-${timestamp}"
    cp -a "$state" "$archive"
    echo "Archived invalid session state at $archive"
  fi
  cp -a "$backup" "$state"
  echo "Restored validated session state backup"
elif [ -e "$backup" ]; then
  if ! [ -s "$backup" ] || ! validate_session_states "$state" "$backup"; then
    archive="${backup}.broken-${timestamp}"
    cp -a "$backup" "$archive"
    cp -a "$state" "$backup"
    echo "Archived incompatible session state backup at $archive and refreshed it from current state"
  fi
fi

python3 /scripts/recover-torrent-catalog.py
normalize_web_daemon_host
rm -f /etc/cont-init.d/30-config
exec /init
