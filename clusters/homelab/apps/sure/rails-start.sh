#!/bin/sh
set -eu

# Ruby rejects the world-writable emptyDir mounted at /tmp without a sticky bit.
TMPDIR=/tmp/sure
mkdir -p "$TMPDIR"
chmod 0700 "$TMPDIR"
export TMPDIR

SECRET_KEY_BASE="$(cat /run/sure-secrets/session-key)"
POSTGRES_PASSWORD="$(cat /run/sure-secrets/POSTGRES_PASSWORD)"
test -n "$SECRET_KEY_BASE"
test -n "$POSTGRES_PASSWORD"
export SECRET_KEY_BASE POSTGRES_PASSWORD

exec /rails/bin/docker-entrypoint "$@"
