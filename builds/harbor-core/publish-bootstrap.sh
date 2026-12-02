#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
[[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main ]]
[[ "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ ]]
[[ "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ ]]
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
[[ "$(git ls-remote https://github.com/Stuhlmuller/homelab.git refs/heads/main | cut -f1)" == "$GITHUB_SHA" ]]

scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch/docker"
export DOCKER_CONFIG="$scratch/docker"
registry=716182248480.dkr.ecr.us-west-2.amazonaws.com
repository="$registry/homelab-harbor-core"
tag="homelab-${GITHUB_SHA}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
image="$repository:$tag"
aws ecr get-login-password --region us-west-2 | docker login --username AWS --password-stdin "$registry" >/dev/null

docker tag homelab-harbor-core:build "$image"
docker push "$image" >"$scratch/push.log"
digest="$(docker image inspect --format '{{json .RepoDigests}}' "$image" |
  jq -er --arg prefix "$repository@" '.[] | select(startswith($prefix)) | split("@")[1]')"
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]

reference="$repository@$digest"
skopeo copy --all --preserve-digests "docker://$reference" "dir:$scratch/pull" >"$scratch/pull.log"
skopeo inspect --raw "dir:$scratch/pull" >"$scratch/manifest.json"
[[ "sha256:$(sha256sum "$scratch/manifest.json" | cut -d ' ' -f1)" == "$digest" ]]
[[ "$(jq -er '.config.digest' "$scratch/manifest.json")" == "$(docker image inspect --format '{{.Id}}' homelab-harbor-core:build)" ]]

cosign sign --yes "$reference"
cosign verify --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity "https://github.com/$GITHUB_WORKFLOW_REF" \
  --certificate-github-workflow-sha "$GITHUB_SHA" "$reference" >"$scratch/signature.json"
printf 'core=%s@%s\n' "$image" "$digest" >>"${GITHUB_OUTPUT:?}"
