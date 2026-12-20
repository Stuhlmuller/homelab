#!/usr/bin/env bash
set -euo pipefail

[[ $# -eq 1 ]] || exit 2
scope="$1"
case "$scope" in
  all) inventory=scripts/config/harbor-images.json ;;
  harbor) inventory=scripts/config/harbor-runtime-images.json ;;
  image-updater-canary) inventory=scripts/config/harbor-image-updater-canary.json ;;
  fleet|bazarr|mastodon|traefik|chainguard|renovate|n8n|dns|litellm|prometheus|immich|uptime-kuma|adguard|cilium|kagent|bazel-cache|home-assistant|homepage|affine|argocd|cleanuparr|maintainerr|sure)
    inventory="scripts/config/harbor-$scope-images.json"
    ;;
  *) exit 2 ;;
esac

[[ "${GITHUB_ACTIONS:-}" == true &&
   "${GITHUB_REPOSITORY:-}" == Stuhlmuller/homelab &&
   "${GITHUB_REF:-}" == refs/heads/main &&
   "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main &&
   ( "${GITHUB_EVENT_NAME:-}" == push || "${GITHUB_EVENT_NAME:-}" == schedule ) &&
   "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ ]] || {
  echo 'Invalid Harbor mirror protected-main context.' >&2
  exit 1
}

[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]] || {
  echo 'Harbor mirror checkout differs from the protected-main event commit.' >&2
  exit 1
}

export GIT_TERMINAL_PROMPT=0
repository=https://github.com/Stuhlmuller/homelab.git
remote_main="$(git ls-remote --exit-code "$repository" refs/heads/main)"
[[ "$remote_main" == "$GITHUB_SHA"$'\t'refs/heads/main ]] && exit 0
if [[ "$scope" == image-updater-canary ]]; then
  echo 'The mutable canary requires the exact current main commit.' >&2
  exit 1
fi

# Fetch the canonical ref, even when checkout has shallow history.
fetch_options=(--no-tags --no-recurse-submodules)
if [[ "$(git rev-parse --is-shallow-repository)" == true ]]; then
  fetch_options+=(--unshallow)
fi
git fetch "${fetch_options[@]}" "$repository" refs/heads/main
current_main="$(git rev-parse --verify 'FETCH_HEAD^{commit}')"
if ! git merge-base --is-ancestor "$GITHUB_SHA" "$current_main"; then
  echo 'The Harbor mirror event commit is no longer a proven ancestor of main.' >&2
  exit 1
fi

files=(
  .github/workflows/harbor-mirror.yml
  .checkov.yaml
  .github/actions/setup-ci/action.yml
  .github/actions/setup-ci/install.sh
  .github/actions/setup-ci/mise.toml
  .github/actions/setup-ci/mise.lock
  scripts/ci/harbor-publication-source.sh
  scripts/ci/harbor-publish.sh
  scripts/ci/harbor-mirror-batches.jq
  scripts/ci/harbor-publish-test.py
  scripts/ci/install-kubeconfig.sh
  scripts/ci/harbor-encrypt-diagnostic.py
  scripts/ci/offline-validation.sh
  scripts/ci/xerj-mcp-wrapper.sh
  scripts/ci/static-checks.sh
  scripts/ci/offline-checks.sh
  scripts/config/harbor-images.json
  "$inventory"
)
for path in "${files[@]}"; do
  if [[ "$(git cat-file -t "$GITHUB_SHA:$path" 2>/dev/null)" != blob ||
        "$(git cat-file -t "$current_main:$path" 2>/dev/null)" != blob ]]; then
    echo 'Harbor mirror publication inputs are missing from the reviewed history.' >&2
    exit 1
  fi
done
if [[ "$(git cat-file -t "$GITHUB_SHA:policy" 2>/dev/null)" != tree ||
      "$(git cat-file -t "$current_main:policy" 2>/dev/null)" != tree ]]; then
  echo 'Harbor mirror policy is missing from the reviewed history.' >&2
  exit 1
fi
if ! git diff --quiet --no-ext-diff --no-textconv --no-renames \
  "$GITHUB_SHA" "$current_main" -- "${files[@]}" policy; then
  echo 'Harbor mirror publication inputs changed after the event. Run again from current main.' >&2
  exit 1
fi
printf 'Harbor mirror publication inputs match current main %s. Publishing from %s.\n' "$current_main" "$GITHUB_SHA"
