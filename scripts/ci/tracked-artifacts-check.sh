#!/usr/bin/env bash
set -euo pipefail

tracked_artifacts="$(git ls-files --cached --ignored --exclude-from=.gitignore)"
if [[ -n "$tracked_artifacts" ]]; then
  printf 'Remove ignored artifacts from Git:\n%s\n' "$tracked_artifacts" >&2
  exit 1
fi
