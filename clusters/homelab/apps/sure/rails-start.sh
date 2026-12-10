#!/bin/sh
set -eu

SECRET_KEY_BASE="$(cat /run/sure-secrets/SECRET_KEY_BASE)"
POSTGRES_PASSWORD="$(cat /run/sure-secrets/POSTGRES_PASSWORD)"
test -n "$SECRET_KEY_BASE"
test -n "$POSTGRES_PASSWORD"
export SECRET_KEY_BASE POSTGRES_PASSWORD

exec /rails/bin/docker-entrypoint "$@"
