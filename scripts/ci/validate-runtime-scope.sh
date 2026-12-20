#!/usr/bin/env bash
set -euo pipefail

base_sha="${1:?pass the pull request base SHA}"
[[ "$base_sha" =~ ^[0-9a-f]{40}$ ]]

# The pull request's merge ref may advance while a run is queued.
if ! git cat-file -e "${base_sha}^{commit}" 2>/dev/null; then
  git fetch --quiet --no-tags --depth=1 origin "$base_sha"
fi

changed_paths="$(mktemp)"
trap 'rm -f "$changed_paths"' EXIT
# Include both ends of renames so moving an input out of scope also runs its check.
git diff --name-only --no-renames -z "$base_sha" HEAD >"$changed_paths"

native=false
discord=false
operator=false
image_policy=false
network_policy=false
harbor_core=false
while IFS= read -r -d '' path; do
  case "$path" in
    .github/workflows/validate.yml|.github/actions/setup-ci/*|.github/actions/public-docker/*|scripts/ci/validate-runtime-scope.sh)
      image_policy=true
      network_policy=true
      harbor_core=true
      ;;
    clusters/homelab/platform/image-policy/*|projects/image-rewrite/*|scripts/ci/image-policy-check.py)
      image_policy=true
      ;;
    clusters/homelab/platform/network-policy*|clusters/homelab/platform/cilium/*|scripts/ci/network-policy-*|scripts/ci/fixtures/network-policy-*)
      network_policy=true
      ;;
    .github/workflows/harbor-core-images.yml|builds/harbor-core/*|scripts/ci/harbor-core-*|scripts/ci/harbor-encrypt-diagnostic*)
      harbor_core=true
      ;;
  esac
  case "$path" in
    .github/workflows/validate.yml|scripts/ci/validate-runtime-scope.sh|clusters/homelab/apps/openclaw/values.yaml|scripts/ci/openclaw-config-check.py|scripts/ci/openclaw-batch-native-check.py|.github/actions/setup-ci/*) native=true ;;
  esac
  case "$path" in
    .github/workflows/validate.yml|scripts/ci/validate-runtime-scope.sh|scripts/openclaw-discord-offline-cache.py|scripts/ci/openclaw-discord-offline-cache-test.py|scripts/config/openclaw-enterprise.json|clusters/homelab/apps/openclaw/values.yaml) discord=true ;;
  esac
  case "$path" in
    .github/workflows/validate.yml|scripts/ci/validate-runtime-scope.sh|builds/openclaw-enterprise/*|projects/openclaw-enterprise/openclaw-enterprise.py|scripts/ci/openclaw-enterprise-operator-image-test.py|clusters/homelab/apps/openclaw-enterprise/installation.yaml|clusters/homelab/apps/openclaw-enterprise/values.yaml|.github/actions/setup-ci/*) operator=true ;;
  esac
done <"$changed_paths"

{
  printf 'image-policy=%s\nnetwork-policy=%s\nharbor-core=%s\n' \
    "$image_policy" "$network_policy" "$harbor_core"
  printf 'openclaw-native=%s\n' "$native"
  printf 'openclaw-discord=%s\n' "$discord"
  printf 'openclaw-operator=%s\n' "$operator"
} >>"$GITHUB_OUTPUT"
