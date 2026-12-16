#!/usr/bin/env bash
set -euo pipefail
[[ $# -eq 0 ]] || { echo 'Usage: build.sh (no arguments)' >&2; exit 2; }

recipe_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
build_context="$(mktemp -d "${TMPDIR:-/tmp}/agentbox-build.XXXXXX")"
trap 'rm -rf -- "$build_context"' EXIT
revision="$(python3 -I "$recipe_dir/prepare-source.py" "$build_context")"
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
cd "$build_context/source"

# Exercise Docker's real context filtering before the reviewed runtime recipe.
bash scripts/check-build-context.sh
docker build --platform=linux/amd64 --file runtime/Dockerfile \
  --label "org.opencontainers.image.revision=$revision" \
  --tag homelab-agentbox-runtime:build .
[[ "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' homelab-agentbox-runtime:build)" == linux/amd64 ]]
[[ "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' homelab-agentbox-runtime:build)" == "$revision" ]]

# Run the real entrypoint without a host mount, account, agent install or network.
docker run --rm --network none homelab-agentbox-runtime:build bash -ec '
    test "$(id -un)" = vscode
    test "$(stat -c %U /home/vscode/.local/share/npm)" = vscode
    test -f /run/agentbox-k8s-ready
    test -f /home/vscode/.agentbox-k8s-home-initialized
    test "$(readlink /etc/agentbox)" = /var/lib/agentbox-data/config
    test "$(readlink /var/lib/agentbox)" = /var/lib/agentbox-data/state
    test -x /usr/local/bin/agentbox-open
    test -x /usr/local/bin/agentbox-ctl
    test -s /usr/local/share/licenses/agentbox-provider-k8s/LICENSE
    test ! -e /home/vscode/.claude/.credentials.json
    test ! -e /home/vscode/.codex/auth.json
    test ! -e /etc/agentbox/box.env
    test ! -e /run/agentbox/agent.env
    node --check /usr/local/bin/agentbox-ctl
'
