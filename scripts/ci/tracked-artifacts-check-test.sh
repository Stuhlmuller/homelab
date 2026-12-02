#!/usr/bin/env bash
set -euo pipefail

script="$PWD/scripts/ci/tracked-artifacts-check.sh"
fixture="$(mktemp -d)"
trap 'rm -rf -- "$fixture"' EXIT
cp .gitignore "$fixture/"
cd "$fixture"

git init -q
artifact=clusters/homelab/apps/compass/retired-pod-cleanup.yaml
mkdir -p "$(dirname "$artifact")"
touch "$artifact" local.tfstate desired.yaml
git add desired.yaml
bash "$script"

git add -f "$artifact" local.tfstate
if output="$(bash "$script" 2>&1)"; then
  echo 'Tracked artifact check accepted force-added artifacts' >&2
  exit 1
fi
grep -Fxq "$artifact" <<<"$output"
grep -Fxq local.tfstate <<<"$output"
