#!/usr/bin/env bash
set -euo pipefail

case "${1:-}:${2:-}" in
  mcp:*|--disable-feedback:mcp) set -- "$@" --no-autostart ;;
esac

exec "${BASH_SOURCE[0]%/*}/../libexec/xerj" "$@"
