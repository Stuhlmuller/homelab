#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 0 || { echo 'Usage: build.sh (no arguments)' >&2; exit 2; }
recipe_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$recipe_dir/../../projects/deluge-vpn"
context="$(mktemp -d "${TMPDIR:-/tmp}/deluge-vpn-build.XXXXXX")"
trap 'rm -rf -- "$context"' EXIT
cp -p "$recipe_dir/Dockerfile" "$project_dir/network.py" "$project_dir/health.py" "$context/"
docker build --platform=linux/amd64 --tag homelab-deluge-vpn:build "$context"
test "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' homelab-deluge-vpn:build)" = linux/amd64
docker run --rm --network none homelab-deluge-vpn:build sh -ec '
    ip -Version
    nft --version
    wg --version
    python3 -B -c "import ast; from pathlib import Path; [ast.parse(Path(path).read_text()) for path in (\"network.py\", \"health.py\")]"
'
