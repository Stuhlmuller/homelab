#!/usr/bin/env bash
set -euo pipefail

# Fixed production destinations; only ephemeral GitHub runner state is changed.
[[ ( $# -eq 1 || ( $# -eq 2 && ( "$2" == --tailscale || "$2" == --tailscale-kubernetes ) ) ) && ("$1" == publish-agentbox || "$1" == publish-deluge-vpn || "$1" == publish || "$1" == publish-harbor-core || "$1" == publish-openclaw-enterprise || "$1" == mirror || "$1" == mirror-fleet || "$1" == mirror-bazarr || "$1" == mirror-traefik || "$1" == mirror-chainguard || "$1" == mirror-mastodon || "$1" == mirror-harbor || "$1" == mirror-renovate || "$1" == mirror-n8n || "$1" == mirror-dns || "$1" == mirror-litellm || "$1" == mirror-prometheus || "$1" == mirror-immich || "$1" == mirror-uptime-kuma || "$1" == mirror-adguard || "$1" == mirror-cilium || "$1" == mirror-kagent || "$1" == mirror-image-updater-canary || "$1" == mirror-bazel-cache || "$1" == mirror-home-assistant || "$1" == mirror-homepage || "$1" == mirror-affine || "$1" == mirror-argocd || "$1" == mirror-cleanuparr || "$1" == mirror-maintainerr || "$1" == mirror-sure) ]] || {
  echo 'Usage: harbor-publish.sh publish|publish-agentbox|publish-deluge-vpn|publish-harbor-core|publish-openclaw-enterprise|mirror|mirror-fleet|mirror-bazarr|mirror-traefik|mirror-chainguard|mirror-mastodon|mirror-harbor|mirror-renovate|mirror-n8n|mirror-dns|mirror-litellm|mirror-prometheus|mirror-immich|mirror-uptime-kuma|mirror-adguard|mirror-cilium|mirror-kagent|mirror-image-updater-canary|mirror-bazel-cache|mirror-home-assistant|mirror-homepage|mirror-affine|mirror-argocd|mirror-cleanuparr|mirror-maintainerr|mirror-sure [--tailscale for public mirrors, --tailscale-kubernetes for private builds]' >&2
  exit 2
}
tailnet_https=false
tailnet_kubernetes=false
case "${2:-}" in
  --tailscale)
    [[ "$1" == mirror || "$1" == mirror-* ]] || exit 2
    tailnet_https=true
    ;;
  --tailscale-kubernetes)
    [[ "$1" == publish || "$1" == publish-* ]] || exit 2
    tailnet_kubernetes=true
    ;;
esac
mode="$1"
publish_outputs=(backend frontend)
core_publication=false
enterprise_publication=false
agentbox_publication=false
publisher_password_parameter=/homelab/harbor/robot-push-password
publisher_username="robot\$homelab+publisher"
signing_registry_key=signing-docker-config
signing_password_key=robot-push-password
publish_phase="preflight"
if [[ "$mode" == publish-openclaw-enterprise ]]; then
  # Preflight may fail before the private transport cleanup trap is installed.
  trap 'if [[ $? -ne 0 && -n "${GITHUB_STEP_SUMMARY:-}" ]]; then printf "Enterprise image publication failed at phase: %s\n" "$publish_phase" >>"$GITHUB_STEP_SUMMARY"; fi' EXIT
fi
publish_names=(homelab-nofx-backend homelab-nofx-frontend)
if [[ "$mode" == publish-harbor-core ]]; then
  core_publication=true
  mode=publish
  publish_names=(homelab-harbor-core)
  [[ "${GITHUB_EVENT_NAME:-}" == push ]]
  [[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/harbor-core-images.yml@refs/heads/main ]]
fi
if [[ "$mode" == publish-deluge-vpn ]]; then
  [[ "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
  [[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/deluge-vpn-image.yml@refs/heads/main ]]
  mode=publish
  publish_names=(homelab-deluge-vpn)
  publish_outputs=(image)
fi
if [[ "$mode" == publish-openclaw-enterprise ]]; then
  enterprise_publication=true
  [[ "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
  [[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/openclaw-enterprise-images.yml@refs/heads/main ]]
  mode=publish
  publish_names=(homelab-oce-controller homelab-oce-runtime homelab-oce-cli homelab-oce-operator)
  publish_outputs=(controller runtime cli operator)
fi
if [[ "$mode" == publish-agentbox ]]; then
  [[ "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
  [[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/agentbox-images.yml@refs/heads/main ]]
  [[ "$tailnet_kubernetes" == true ]]
  agentbox_publication=true
  mode=publish
  publish_names=(homelab-agentbox-runtime)
  publish_outputs=(image)
  publisher_password_parameter=/homelab/harbor/agentbox-robot-push-password
  publisher_username="robot\$agentbox+publisher"
  signing_registry_key=agentbox-dockerconfigjson
  signing_password_key=agentbox-robot-push-password
fi
mirror_manifest=scripts/config/harbor-images.json
canary_publication=false
canary_digest_a=sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e
canary_digest_b=sha256:fd8d9aa63ba2f0982b5304e1ee8d3b90a210bc1ffb5314d980eb6962f1a9715d
if [[ "$mode" == mirror-fleet ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-fleet-images.json
elif [[ "$mode" == mirror-bazarr ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-bazarr-images.json
elif [[ "$mode" == mirror-traefik ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-traefik-images.json
elif [[ "$mode" == mirror-mastodon ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-mastodon-images.json
elif [[ "$mode" == mirror-harbor ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-runtime-images.json
elif [[ "$mode" == mirror-renovate ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-renovate-images.json
elif [[ "$mode" == mirror-n8n ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-n8n-images.json
elif [[ "$mode" == mirror-chainguard ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-chainguard-images.json
elif [[ "$mode" == mirror-dns ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-dns-images.json
elif [[ "$mode" == mirror-litellm ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-litellm-images.json
elif [[ "$mode" == mirror-prometheus ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-prometheus-images.json
elif [[ "$mode" == mirror-immich ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-immich-images.json
elif [[ "$mode" == mirror-uptime-kuma ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-uptime-kuma-images.json
elif [[ "$mode" == mirror-adguard ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-adguard-images.json
elif [[ "$mode" == mirror-cilium ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-cilium-images.json
elif [[ "$mode" == mirror-kagent ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-kagent-images.json
elif [[ "$mode" == mirror-bazel-cache ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-bazel-cache-images.json
elif [[ "$mode" == mirror-home-assistant ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-home-assistant-images.json
elif [[ "$mode" == mirror-homepage ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-homepage-images.json
elif [[ "$mode" == mirror-affine ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-affine-images.json
elif [[ "$mode" == mirror-maintainerr ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-maintainerr-images.json
elif [[ "$mode" == mirror-sure ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-sure-images.json
elif [[ "$mode" == mirror-cleanuparr ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-cleanuparr-images.json
elif [[ "$mode" == mirror-argocd ]]; then
  mode=mirror
  mirror_manifest=scripts/config/harbor-argocd-images.json
elif [[ "$mode" == mirror-image-updater-canary ]]; then
  mode=mirror
  canary_publication=true
  mirror_manifest=scripts/config/harbor-image-updater-canary.json
  [[ "$tailnet_https" == true ]] || exit 2
fi
[[ "${GITHUB_ACTIONS:-}" == true && "$(uname -s)" == Linux ]]
[[ "${GITHUB_REPOSITORY:-}" == Stuhlmuller/homelab ]]
[[ "${GITHUB_REF:-}" == refs/heads/main ]]
[[ "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ ]]
if [[ "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]; then
  [[ "${EXPECTED_SHA:-}" == "$GITHUB_SHA" ]]
else
  [[ "$mode" == publish && "${GITHUB_EVENT_NAME:-}" == push ]]
fi

repository_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repository_root"
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
if [[ "$mode" == mirror ]]; then
  mirror_scope="${1#mirror-}"
  [[ "$1" == mirror ]] && mirror_scope=all
  bash scripts/ci/harbor-publication-source.sh "$mirror_scope"
else
  [[ "$(git ls-remote https://github.com/Stuhlmuller/homelab.git refs/heads/main | cut -f1)" == "$GITHUB_SHA" ]]
fi

# Enroll the independently checked public key through review before publication.
if [[ "$mode" == publish ]]; then
  signing_fingerprint="$(jq -er '.public_key_sha256 | strings | select(test("^[0-9a-f]{64}$"))' scripts/config/harbor-signing.json)" || {
    echo 'Enroll the Harbor signing public-key fingerprint before publishing.' >&2
    exit 1
  }
fi

# Validate the mirror inventory before installing credentials or contacting AWS.
if [[ "$mode" == mirror ]]; then
  manifest="$mirror_manifest"
  batch="${HARBOR_MIRROR_BATCH:-}"
  case "$batch" in
    "") ;; # Existing callers process their entire inventory.
    scope) [[ "$mirror_scope" != all ]] || exit 2 ;;
    [0-7]) [[ "$mirror_scope" == all ]] || exit 2 ;;
    *) exit 2 ;;
  esac
  jq --exit-status '
    (keys == ["images"]) and
    (.images | type == "array" and length > 0 and length <= 1000) and
    ([.images[].source] | unique | length) == (.images | length) and
    ([.images[].source | split("@")[0] | select(contains(":"))] |
      (unique | length) == length) and
    all(.images[];
      keys == ["source"] and
      (.source | type == "string" and
        (startswith("docker.io/library/busybox:issue-1846-canary@") | not) and test("^(docker[.]io|ghcr[.]io|quay[.]io|registry[.]k8s[.]io|gcr[.]io|mcr[.]microsoft[.]com|public[.]ecr[.]aws|ecr-public[.]aws[.]com|lscr[.]io|xpkg[.]crossplane[.]io|docker[.]langfuse[.]com|cgr[.]dev|codeberg[.]org|factory[.]talos[.]dev)/[a-z0-9]+([._-][a-z0-9]+)*(/[a-z0-9]+([._-][a-z0-9]+)*)*(:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?@sha256:[0-9a-f]{64}$")))
  ' "$manifest" >/dev/null
  if [[ "$manifest" == scripts/config/harbor-n8n-images.json ]]; then
    jq --exit-status '(.images | length == 1) and
      (.images[0].source | test("^ghcr[.]io/n8n-io/n8n:[0-9]+[.][0-9]+[.][0-9]+@sha256:[0-9a-f]{64}$"))' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-dns-images.json ]]; then
    jq --exit-status '.images == [{"source":"codeberg.org/k8s-gateway/k8s_gateway:1.9.0@sha256:0b556f261d46873d7d2e86e5d345bb99db30de6b3869b83e32d273a466e980e4"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-litellm-images.json ]]; then
    jq --exit-status '.images == [{"source":"ghcr.io/berriai/litellm-database@sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-prometheus-images.json ]]; then
    jq --exit-status '.images == [{"source":"quay.io/prometheus/prometheus:v3.11.3-distroless@sha256:cff72a3f49918f41c4b5c8a6174dd8433036bebf7878120da538b3720ba3fa0d"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-home-assistant-images.json ]]; then
    jq --exit-status '.images == [{"source":"ghcr.io/home-assistant/home-assistant:2026.11.2@sha256:493a07e8f6530fc640223f4a0a5248f20a61ca2f718bb1d31efbf08a2c5ea28f"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-bazel-cache-images.json ]]; then
    jq --exit-status '.images == [{"source":"quay.io/bazel-remote/bazel-remote:v2.6.4@sha256:10285c1183e606679eb450b725c2495c055a45eb532a6c80f6b6f9771f6d2f67"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-immich-images.json ]]; then
    jq --exit-status --slurpfile inventory scripts/config/harbor-images.json '
      (.images | length == 3) and
      ((.images | sort_by(.source)) == ($inventory[0].images | map(select(.source |
        test("^ghcr[.]io/immich-app/(immich-server:v3[.]4[.]2|postgres:18-vectorchord1[.]1[.]1)@|^docker[.]io/valkey/valkey:9@"))) | sort_by(.source)))
    ' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-affine-images.json ]]; then
    jq --exit-status '.images == [{"source":"ghcr.io/toeverything/affine@sha256:b649f5ce2384ffdf13c23bccf81d759e15973d59d0b0058af65d895a84373099"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-sure-images.json ]]; then
    jq --exit-status --slurpfile inventory scripts/config/harbor-images.json '
      (.images | length == 3) and
      ((.images | sort_by(.source)) == ($inventory[0].images | map(select(.source |
        test("^docker[.]io/library/postgres:18[.]6-bookworm@|^docker[.]io/library/redis:8[.]10[.]3-alpine@|^ghcr[.]io/we-promise/sure:2026[.]12[.]9@"))) | sort_by(.source)))
    ' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-maintainerr-images.json ]]; then
    jq --exit-status '.images == [{"source":"docker.io/library/busybox:1.38.0@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e"},{"source":"ghcr.io/maintainerr/maintainerr:3.33.0@sha256:124b53cfec9c17dae03a69243b0a2e7b6de740150112b5210b784ce8fa0a2852"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-cleanuparr-images.json ]]; then
    jq --exit-status '.images == [{"source":"ghcr.io/cleanuparr/cleanuparr:2.11.3@sha256:cdfeff21366be8a1018b90af9e98467f555ace2b738a5a50961546bdf673c1f5"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-argocd-images.json ]]; then
    jq --exit-status '.images == [{"source":"quay.io/argoproj/argocd:v3.4.14@sha256:487168f017d1d969e0378e665156633e517be6a86bfb139a935fa3d43f627560"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-homepage-images.json ]]; then
    jq --exit-status '.images == [{"source":"ghcr.io/gethomepage/homepage:v2.8.0@sha256:019d8f063a7299e7c1c51ee4a70b692291809af3244894fbec2c2ac7d1f71b18"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-uptime-kuma-images.json ]]; then
    jq --exit-status '.images == [{"source":"docker.io/louislam/uptime-kuma:2.5.11@sha256:7554dba313c84e44fee921ef3b5626ba1c711e412e82815e8c957517026112a9"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-adguard-images.json ]]; then
    jq --exit-status '.images == [{"source":"docker.io/adguard/adguardhome:v0.107.80@sha256:e2e1b48c832f7705be915873f95de0d5114de573736441d7f2923a8a6293027c"},{"source":"docker.io/library/python:3.14.7-alpine3.23@sha256:218761489de417a6eb0808e264cbdd7043ec6659fe5a61898815e9848536541d"}]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-cilium-images.json ]]; then
    jq --exit-status '.images == [
      {"source":"quay.io/cilium/cilium-envoy:v1.39.6-1794557904-dee711ff0e84b106edd0abcdd71961af1b870359@sha256:bdef13043ebaa7b9dcd8e3a86be41080bb5369e017cd759a12daf89e2b8fafe7"},
      {"source":"quay.io/cilium/cilium:v1.20.5@sha256:aa72499f075ad729947ea91b026218aceba24f1a8e4534bf36b8368c7c561526"},
      {"source":"quay.io/cilium/operator-generic:v1.20.5@sha256:c6e7de6665aa9701db86c4fe46828a75a0d167afe084a9ffb5bce34b2c4fa8c4"}
    ]' "$manifest" >/dev/null
  fi
  if [[ "$manifest" == scripts/config/harbor-kagent-images.json ]]; then
    jq --exit-status --slurpfile inventory scripts/config/harbor-images.json '
      (.images | length == 6) and
      ((.images | sort_by(.source)) == ($inventory[0].images | map(select(.source |
        test("^ghcr[.]io/kagent-dev/kagent/(app|controller|golang-adk|skills-init|ui):0[.]10[.]6@|^docker[.]io/library/postgres:18[.]6-bookworm@"))) | sort_by(.source)))
    ' "$manifest" >/dev/null
  fi
  if "$canary_publication"; then
    jq --exit-status --slurpfile inventory scripts/config/harbor-images.json \
      --arg a "docker.io/library/busybox@$canary_digest_a" --arg b "docker.io/library/busybox@$canary_digest_b" '
      .images as $selected |
      ($selected | length == 1) and
      ($selected[0].source == $a or $selected[0].source == $b) and
      any($inventory[0].images[];
        (.source | sub(":[^:@]+@"; "@")) == $selected[0].source)
    ' "$manifest" >/dev/null
  elif [[ "$manifest" != scripts/config/harbor-images.json ]]; then
    # The fixed rollout scope may only select exact reviewed catalog entries.
    # No caller-supplied repository, digest, manifest path, or destination exists.
    jq --exit-status --slurpfile inventory scripts/config/harbor-images.json '
      ($inventory | length == 1) and
      all(.images[]; . as $image | any($inventory[0].images[]; . == $image))
    ' "$manifest" >/dev/null
  fi
fi

: "${RUNNER_TEMP:?RUNNER_TEMP must be set by GitHub Actions}"
if [[ "$mode" == publish ]]; then
  : "${GITHUB_OUTPUT:?GITHUB_OUTPUT must be set by GitHub Actions}"
fi
if "$tailnet_kubernetes"; then
  case "$1" in
    publish) publisher_workflow=nofx-images ;;
    publish-deluge-vpn) publisher_workflow=deluge-vpn-image ;;
    publish-harbor-core) publisher_workflow=harbor-core-images ;;
    publish-openclaw-enterprise) publisher_workflow=openclaw-enterprise-images ;;
    publish-agentbox) publisher_workflow=agentbox-images ;;
    *) exit 2 ;;
  esac
  [[ "${GITHUB_WORKFLOW_REF:-}" == "Stuhlmuller/homelab/.github/workflows/$publisher_workflow.yml@refs/heads/main" ]]
  [[ ! -e "$HOME/.kube/config" ]]
elif "$tailnet_https"; then
  [[ "$mode" == mirror && "${GITHUB_EVENT_NAME:-}" == workflow_dispatch &&
     "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/harbor-mirror.yml@refs/heads/main ]] || exit 2
else
  : "${OCTELIUM_AUTH_TOKEN:?The production Octelium CI credential is required}"
  [[ "${KUBE_API_SERVER_URL:-}" == https://kubernetes-api-ci.stinkyboi.com ]]
  [[ ! -e "$HOME/.kube/config" ]] || {
    echo 'Refusing to replace an existing runner kubeconfig.' >&2
    exit 1
  }
fi
if grep -Eq '(^|[[:space:]])harbor[.]stinkyboi[.]com([[:space:]]|$)|# homelab-harbor-ci$' /etc/hosts; then
  echo 'Refusing to replace existing Harbor host routing.' >&2
  exit 1
fi

umask 077
if [[ "$mode" == mirror ]]; then
  rm -f -- "$RUNNER_TEMP/harbor-publication-error.gpg"
fi
scratch="$(mktemp -d "${RUNNER_TEMP}/harbor-publish.XXXXXX")"
if [[ "$mode" == mirror ]]; then
  # Capture setup stderr too; transfer commands replace it with their own buffer.
  exec 2>"$scratch/mirror-error"
fi
forward_pid=""
hosts_added=false
kubeconfig_added=false
mirror_source=setup
mirror_phase="setup"
mirror_category="command-failed"
publish_phase="private-route"
cleanup() {
  local result=$?
  trap - EXIT INT TERM
  if "$enterprise_publication" && [[ "$result" -eq 0 ]]; then
    publish_phase="cleanup"
  fi
  if [[ "$mode" == mirror && "$mirror_category" == command-failed && -f "$scratch/mirror-error" ]]; then
    if grep -Eiq 'toomanyrequests|too many requests|status code:? 429' "$scratch/mirror-error"; then
      mirror_category="rate-limited"
    elif grep -Fqi 'no space left on device' "$scratch/mirror-error"; then
      mirror_category="storage-full"
    elif grep -Eiq 'quota exceeded|exceed[^[:cntrl:]]*quota' "$scratch/mirror-error"; then
      mirror_category="quota-exceeded"
    elif grep -Eiq '403 Forbidden|HTTP status(:| code:?)?[[:space:]]*403|status code:?[[:space:]]*403' "$scratch/mirror-error"; then
      mirror_category="http-forbidden"
    elif grep -Eiq '413 Request Entity Too Large|HTTP status(:| code:?)?[[:space:]]*413|status code:?[[:space:]]*413' "$scratch/mirror-error"; then
      mirror_category="request-too-large"
    elif grep -Eiq 'HTTP status(:| code:?)?[[:space:]]*5[0-9]{2}|status code:?[[:space:]]*5[0-9]{2}|50[234] (Bad Gateway|Service Unavailable|Gateway Timeout)' "$scratch/mirror-error"; then
      mirror_category="server-error"
    elif grep -Eiq 'unauthorized|authentication required|access denied|denied:' "$scratch/mirror-error"; then
      mirror_category="authentication-denied"
    elif grep -Eiq 'connection refused|connection reset|unexpected EOF|TLS handshake timeout|i/o timeout|context deadline exceeded' "$scratch/mirror-error"; then
      mirror_category="transport-failed"
    elif [[ "$mirror_phase" == destination-copy ]] && grep -Eiq 'writing blob:|uploading blob:' "$scratch/mirror-error"; then
      mirror_category="blob-upload-failed"
    elif [[ "$mirror_phase" == destination-copy ]] && grep -Eiq 'writing manifest:|uploading manifest:' "$scratch/mirror-error"; then
      mirror_category="manifest-upload-failed"
    elif grep -Eiq 'manifest unknown|name unknown' "$scratch/mirror-error"; then
      mirror_category="manifest-missing"
    fi
  fi
  if [[ -n "$forward_pid" ]]; then
    kill -TERM "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
  fi
  if "$hosts_added"; then
    sudo -n sed -i '/# homelab-harbor-ci$/d' /etc/hosts || result=1
  fi
  if "$kubeconfig_added"; then
    rm -f -- "$HOME/.kube/config" || result=1
  fi
  if [[ "$mode" == mirror && "$result" -ne 0 ]]; then
    for diagnostic in port-forward.log readiness.log; do
      if [[ -s "$scratch/$diagnostic" ]]; then
        printf '\n%s:\n' "$diagnostic" >>"$scratch/mirror-error"
        tail -c 65536 -- "$scratch/$diagnostic" >>"$scratch/mirror-error"
      fi
    done
    if [[ -s "$scratch/mirror-error" ]]; then
      if ! python3 -I scripts/ci/harbor-encrypt-diagnostic.py "$scratch/mirror-error" \
          "$RUNNER_TEMP/harbor-publication-error.gpg" >"$scratch/encryption-status" 2>&1; then
        rm -f -- "$RUNNER_TEMP/harbor-publication-error.gpg"
      fi
    fi
  fi
  rm -rf -- "$scratch" || result=1
  if "$enterprise_publication" && [[ "$result" -ne 0 && -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    # Only a fixed publisher phase is public; transfer output remains encrypted.
    printf "Enterprise image publication failed at phase: %s\n" "$publish_phase" >>"$GITHUB_STEP_SUMMARY" || result=1
  fi
  if [[ "$mode" == mirror && "$result" -ne 0 ]]; then
    # Only reviewed catalog text, fixed labels, and the exit status are public.
    printf 'source=%s\nphase=%s\nexit_status=%s\ncategory=%s\n' \
      "$mirror_source" "$mirror_phase" "$result" "$mirror_category" >"$RUNNER_TEMP/harbor-mirror-status"
  fi
  exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ "$mode" == mirror ]]; then
  # Materialize the work list so a failed read or empty part cannot earn a receipt.
  if [[ "$batch" =~ ^[0-7]$ ]]; then
    jq -er --argjson batch "$batch" '
      .images | to_entries[] | select(.key % 8 == $batch) | .value.source
    ' "$manifest" >"$scratch/expected-sources"
  else
    jq -er '.images[].source' "$manifest" >"$scratch/expected-sources"
  fi
fi

# Use the scoped Kubernetes API for private builds. Kubernetes streams
# carry image uploads, avoiding the public HTTP Tunnel's request-size limit.
if ! "$tailnet_https"; then
  kubeconfig_added=true
  if "$tailnet_kubernetes"; then
    bash scripts/ci/install-kubeconfig.sh --tailscale
    python3 -I scripts/ci/tailscale-access-check.py apply
  else
    bash scripts/ci/install-kubeconfig.sh
  fi
  kubectl --request-timeout=15s version >/dev/null
  cp "$(command -v kubectl)" "$scratch/kubectl"
  chmod 700 "$scratch/kubectl"
  sudo -n setcap cap_net_bind_service=+ep "$scratch/kubectl"
fi
forward_timeout=2400
[[ "$mode" != mirror && "$mode" != mirror-renovate ]] || forward_timeout=19800
start_private_forward() {
  local attempt ready status probe_exit
  if "$tailnet_https"; then
    for attempt in 1 2 3; do
      if status="$(curl --silent --show-error --noproxy '*' --max-time 15 \
        --output /dev/null --write-out '%{http_code}' https://harbor.stinkyboi.com/v2/ \
        2>"$scratch/readiness.log")"; then
        [[ "$status" == 401 ]]
        return
      else
        probe_exit=$?
      fi
      # A failed connection can be transient. TLS errors and unexpected HTTP
      # responses still fail immediately on the same private route.
      if [[ "$probe_exit" != 7 || "$attempt" == 3 ]]; then
        return "$probe_exit"
      fi
      sleep "$attempt"
    done
    return 1
  fi
  for attempt in 1 2 3; do
    timeout --signal=TERM --kill-after=5s "$forward_timeout" \
      "$scratch/kubectl" --kubeconfig "$HOME/.kube/config" \
      --namespace traefik port-forward --address 127.0.0.1 \
      service/traefik-private 443:443 >>"$scratch/port-forward.log" 2>&1 &
    forward_pid=$!
    ready=false
    for _ in {1..30}; do
      if ! kill -0 "$forward_pid" 2>/dev/null; then
        break
      fi
      if status="$(curl --silent --show-error --noproxy '*' --max-time 5 \
        --output /dev/null --write-out '%{http_code}' https://harbor.stinkyboi.com/v2/ \
        2>"$scratch/readiness.log")" && [[ "$status" == 401 ]]; then
        ready=true
        break
      fi
      sleep 2
    done
    if "$ready" && kill -0 "$forward_pid" 2>/dev/null; then
      return 0
    fi
    stop_private_forward
    if [[ "$attempt" -lt 3 ]]; then
      sleep "$attempt"
    fi
  done
  echo 'Harbor TLS and private registry challenge are not ready.' >&2
  return 1
}

stop_private_forward() {
  if [[ -n "$forward_pid" ]]; then
    kill -TERM "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
    forward_pid=""
  fi
}

if ! "$tailnet_https"; then
  hosts_added=true
  printf '%s\n' '127.0.0.1 harbor.stinkyboi.com # homelab-harbor-ci' |
    sudo -n tee -a /etc/hosts >/dev/null
fi
start_private_forward

# Credentials stay in restrictive temporary files; transfer output is withheld
# by the workflow. Harbor validates its normal public hostname and certificate.
if [[ "$mode" == mirror ]]; then
  aws ssm get-parameter --region us-west-2 \
    --name /homelab/harbor/mirror-robot-push-password --with-decryption \
    --query Parameter.Value --output text >"$scratch/mirror-publisher-password"
  [[ -s "$scratch/mirror-publisher-password" ]]
  skopeo login --authfile "$scratch/mirror-publisher-auth.json" \
    --username "robot\$mirror+publisher" --password-stdin harbor.stinkyboi.com \
    <"$scratch/mirror-publisher-password" >/dev/null
  mkdir "$scratch/regctl-empty-docker"
  printf '%s\n' '{"auths":{}}' >"$scratch/regctl-empty-docker/config.json"
  REGCTL_CONFIG="$scratch/regctl-publisher.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
    regctl registry login harbor.stinkyboi.com --user "robot\$mirror+publisher" \
    --pass-stdin --skip-check <"$scratch/mirror-publisher-password" >/dev/null
  rm -f -- "$scratch/mirror-publisher-password"

  # Keep the publisher credential on destination writes only. This distinct
  # pull identity is the receipt for the private Harbor consumer path.
  aws ssm get-parameter --region us-west-2 \
    --name /homelab/harbor/mirror-robot-pull-password --with-decryption \
    --query Parameter.Value --output text >"$scratch/mirror-pull-password"
  [[ -s "$scratch/mirror-pull-password" ]]
  skopeo login --authfile "$scratch/mirror-pull-auth.json" \
    --username "robot\$mirror+pull" --password-stdin harbor.stinkyboi.com \
    <"$scratch/mirror-pull-password" >/dev/null
  REGCTL_CONFIG="$scratch/regctl-pull.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
    regctl registry login harbor.stinkyboi.com --user "robot\$mirror+pull" \
    --pass-stdin --skip-check <"$scratch/mirror-pull-password" >/dev/null
  rm -f -- "$scratch/mirror-pull-password"
else
  publish_phase="harbor-auth"
  aws ssm get-parameter --region us-west-2 \
    --name "$publisher_password_parameter" --with-decryption \
    --query Parameter.Value --output text >"$scratch/harbor-password"
  [[ -s "$scratch/harbor-password" ]]
  skopeo login --authfile "$scratch/auth.json" --username "$publisher_username" \
    --password-stdin harbor.stinkyboi.com <"$scratch/harbor-password" >/dev/null
  mkdir "$scratch/docker"
  docker --config "$scratch/docker" login --username "$publisher_username" \
    --password-stdin harbor.stinkyboi.com <"$scratch/harbor-password" >/dev/null
  rm -f -- "$scratch/harbor-password"
  publish_pull_auth="$scratch/auth.json"
  publish_verify_docker="$scratch/docker"
  if "$agentbox_publication"; then
    # Prove the developer's read-only identity can pull the complete artifact.
    aws ssm get-parameter --region us-west-2 \
      --name /homelab/harbor/agentbox-robot-pull-password --with-decryption \
      --query Parameter.Value --output text >"$scratch/agentbox-pull-password"
    [[ -s "$scratch/agentbox-pull-password" ]]
    publish_pull_auth="$scratch/agentbox-pull-auth.json"
    publish_verify_docker="$scratch/agentbox-pull-docker"
    skopeo login --authfile "$publish_pull_auth" --username "robot\$agentbox+pull" \
      --password-stdin harbor.stinkyboi.com <"$scratch/agentbox-pull-password" >/dev/null
    mkdir "$publish_verify_docker"
    docker --config "$publish_verify_docker" login --username "robot\$agentbox+pull" \
      --password-stdin harbor.stinkyboi.com <"$scratch/agentbox-pull-password" >/dev/null
    rm -f -- "$scratch/agentbox-pull-password"
  fi
fi

if [[ "$mode" == mirror ]]; then
  # Only anonymous upstream reads may populate this public project. Publish real
  # artifacts, not proxy-cache entries that remain dependent on upstream state.
  printf '%s\n' '{"auths":{}}' >"$scratch/anonymous-auth.json"
  mirror_retryable_server_error() {
    grep -Eiq 'HTTP status(:| code:?)?[[:space:]]*5[0-9]{2}|status code:?[[:space:]]*5[0-9]{2}|50[234] (Bad Gateway|Service Unavailable|Gateway Timeout)' "$scratch/mirror-error"
  }
  mirror_retryable_read_error() {
    ! grep -Eiq 'unauthorized|forbidden|denied|authentication required|manifest unknown|name unknown|not found|blob unknown|digest mismatch|digest invalid|hash mismatch|preserve digests|HTTP status(:| code:?)?[[:space:]]*4[0-9]{2}|status code:?[[:space:]]*4[0-9]{2}' "$scratch/mirror-error" &&
      { mirror_retryable_server_error ||
        { ! grep -Eiq 'HTTP status|status code' "$scratch/mirror-error" &&
          grep -Eiq 'connection refused|connection reset|unexpected EOF|TLS handshake timeout|i/o timeout|context deadline exceeded|stream error: stream ID [0-9]+; INTERNAL_ERROR; received from peer' "$scratch/mirror-error"; }; }
  }
  mirror_lookup_digest() {
    local attempt read_status
    for attempt in 1 2 3; do
      if skopeo inspect --raw --authfile "$scratch/mirror-pull-auth.json" \
        "docker://${artifact_ref}" >"$scratch/manifest.json" 2>"$scratch/mirror-error"; then
        return 0
      else
        read_status=$?
      fi
      if [[ "$attempt" == 3 ]] || ! mirror_retryable_read_error; then
        return "$read_status"
      fi
      sleep "$attempt"
    done
  }
  mirror_copy_from_upstream() {
    local publisher_config="$scratch/regctl-publisher.json"
    if [[ "$source_repository" == ghcr.io/home-assistant/home-assistant ]]; then
      # Bound requests for this image in both scoped and full publication.
      publisher_config="$scratch/regctl-chunked-publisher.json"
      cp -- "$scratch/regctl-publisher.json" "$publisher_config"
      REGCTL_CONFIG="$publisher_config" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
        regctl registry set harbor.stinkyboi.com --blob-chunk 16777216 --blob-max 16777216 \
        2>"$scratch/mirror-error"
    fi
    REGCTL_CONFIG="$publisher_config" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
      regctl image copy "${source_repository}@${source_digest}" "${destination}:${tag}" \
      2>"$scratch/mirror-error"
    oci_index_copy=true
  }
  mirror_alias() {
    local source_tag="$1" alias_needs_copy=true attempt lookup_status copy_status read_status observed_digest
    mirror_phase="alias-lookup"
    for attempt in 1 2 3; do
      if skopeo inspect --raw --authfile "$scratch/mirror-pull-auth.json" \
        "docker://${destination}:${source_tag}" >"$scratch/tag-manifest.json" 2>"$scratch/mirror-error"; then
        observed_digest="sha256:$(sha256sum "$scratch/tag-manifest.json" | cut -d ' ' -f 1)"
        if "$canary_publication"; then
          mirror_category="digest-mismatch"
          [[ "$observed_digest" == "$source_digest" ||
             ( "$source_digest" == "$canary_digest_b" && "$observed_digest" == "$canary_digest_a" ) ]]
          mirror_category="command-failed"
        fi
        if [[ "$observed_digest" == "$source_digest" ]]; then
          alias_needs_copy=false
        fi
        break
      else
        lookup_status=$?
      fi
      if grep -Eiq 'manifest unknown|name unknown' "$scratch/mirror-error" ||
          grep -Fq "artifact mirror/${source_repository}:${source_tag} not found" "$scratch/mirror-error" ||
          grep -Fq "repository mirror/${source_repository} not found" "$scratch/mirror-error"; then
        if "$canary_publication" && [[ "$source_digest" == "$canary_digest_b" ]]; then
          # B may advance an established canary but must not skip the A baseline.
          exit "$lookup_status"
        fi
        break
      fi
      if [[ "$attempt" == 3 ]] || ! mirror_retryable_read_error; then
        exit "$lookup_status"
      fi
      sleep "$attempt"
    done
    if [[ "$alias_needs_copy" == true ]]; then
      mirror_phase="alias-copy"
      if "$canary_publication"; then
        [[ "$(git ls-remote https://github.com/Stuhlmuller/homelab.git refs/heads/main | cut -f1)" == "$GITHUB_SHA" ]]
      fi
      if "$canary_publication" || "$oci_index_copy"; then
        REGCTL_CONFIG="$scratch/regctl-publisher.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
          regctl image copy "${destination}@${source_digest}" "${destination}:${source_tag}" \
          2>"$scratch/mirror-error"
      else
        if skopeo copy --all --preserve-digests \
            --src-authfile "$scratch/mirror-pull-auth.json" --dest-authfile "$scratch/mirror-publisher-auth.json" \
            "docker://${destination}@${source_digest}" "docker://${destination}:${source_tag}" 2>"$scratch/mirror-error"; then
          :
        else
          copy_status=$?
          if ! grep -Fq 'Manifest list must be converted to type' "$scratch/mirror-error" ||
              ! grep -Fq 'Instructed to preserve digests' "$scratch/mirror-error"; then
            exit "$copy_status"
          fi
          REGCTL_CONFIG="$scratch/regctl-publisher.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
            regctl image copy "${destination}@${source_digest}" "${destination}:${source_tag}" \
            2>"$scratch/mirror-error"
          oci_index_copy=true
        fi
      fi
    fi
    mirror_phase="alias-verify"
    for attempt in 1 2 3; do
      if skopeo inspect --raw --authfile "$scratch/mirror-pull-auth.json" \
        "docker://${destination}:${source_tag}" >"$scratch/tag-manifest.json" 2>"$scratch/mirror-error"; then
        break
      else
        read_status=$?
      fi
      if [[ "$attempt" == 3 ]] || ! mirror_retryable_read_error; then
        exit "$read_status"
      fi
      sleep "$attempt"
    done
    mirror_category="digest-mismatch"
    [[ "sha256:$(sha256sum "$scratch/tag-manifest.json" | cut -d ' ' -f 1)" == "$source_digest" ]]
    mirror_category="command-failed"
  }
  while IFS= read -r source; do
    oci_index_copy=false
    source_digest="${source##*@}"
    source_repository="${source%@*}"
    source_repository="${source_repository%:*}"
    destination="harbor.stinkyboi.com/mirror/${source_repository}"
    tag="${source_digest#sha256:}"
    mirror_source="$source"
    mirror_phase="digest-lookup"
    artifact_ref="${destination}:${tag}"
    if "$canary_publication"; then
      # This scope retags only an existing, completely readable Harbor artifact.
      artifact_ref="${destination}@${source_digest}"
    fi
    if mirror_lookup_digest; then
      : # Resume only after checking the exact bytes below.
    else
      lookup_status=$?
      if "$canary_publication"; then exit "$lookup_status"; fi
      if ! grep -Eiq 'manifest unknown|name unknown' "$scratch/mirror-error" &&
          ! grep -Fq "artifact mirror/${source_repository}:${tag} not found" "$scratch/mirror-error" &&
          ! grep -Fq "repository mirror/${source_repository} not found" "$scratch/mirror-error"; then
        exit "$lookup_status"
      fi
      mirror_phase="upstream-download"
      upstream_directory="$(mktemp -d "$scratch/upstream.XXXXXX")"
      if skopeo copy --all --preserve-digests --src-no-creds \
          --src-authfile "$scratch/anonymous-auth.json" \
          "docker://${source_repository}@${source_digest}" "dir:${upstream_directory}" 2>"$scratch/mirror-error"; then
        mirror_phase="upstream-verify"
        skopeo inspect --raw "dir:${upstream_directory}" >"$scratch/upstream-manifest.json" 2>"$scratch/mirror-error"
        mirror_category="digest-mismatch"
        [[ "sha256:$(sha256sum "$scratch/upstream-manifest.json" | cut -d ' ' -f 1)" == "$source_digest" ]]
        mirror_category="command-failed"
        mirror_phase="destination-copy"
        if [[ "$source_repository" == ghcr.io/home-assistant/home-assistant ]]; then
          mirror_copy_from_upstream
        elif skopeo copy --all --preserve-digests --src-no-creds \
            --src-authfile "$scratch/anonymous-auth.json" --dest-authfile "$scratch/mirror-publisher-auth.json" \
            "dir:${upstream_directory}" "docker://${destination}:${tag}" 2>"$scratch/mirror-error"; then
          :
        else
          copy_status=$?
          if grep -Fq 'Manifest list must be converted to type' "$scratch/mirror-error" &&
              grep -Fq 'Instructed to preserve digests' "$scratch/mirror-error"; then
            :
          elif jq -e '.mediaType == "application/vnd.oci.image.index.v1+json"' \
              "$scratch/upstream-manifest.json" >/dev/null &&
              grep -Fq "artifact mirror/${source_repository}@${source_digest} not found" \
                "$scratch/mirror-error"; then
            : # Harbor may fail to resolve a child while registering an OCI index.
          else
            exit "$copy_status"
          fi
          mirror_copy_from_upstream
        fi
      else
        grep -Fq 'Manifest list must be converted to type' "$scratch/mirror-error" || exit 1
        grep -Fq 'Instructed to preserve digests' "$scratch/mirror-error" || exit 1
        mirror_phase="destination-copy"
        mirror_copy_from_upstream
      fi
      rm -rf -- "$upstream_directory"
      mirror_phase="digest-verify"
      skopeo inspect --raw --authfile "$scratch/mirror-pull-auth.json" \
        "docker://${destination}:${tag}" >"$scratch/manifest.json" 2>"$scratch/mirror-error"
    fi
    mirror_phase="digest-verify"
    mirror_category="digest-mismatch"
    [[ "sha256:$(sha256sum "$scratch/manifest.json" | cut -d ' ' -f 1)" == "$source_digest" ]]
    mirror_category="command-failed"
    if jq -e '.mediaType == "application/vnd.oci.image.index.v1+json"' "$scratch/manifest.json" >/dev/null; then
      oci_index_copy=true
    fi
    tagged_source="${source%@*}"
    if [[ "$tagged_source" == *:* ]]; then
      # Operators and chart defaults may request tags rather than digests.
      source_tag="${tagged_source##*:}"
      mirror_alias "$source_tag"
    fi
    mirror_phase="authenticated-pull"
    pull_attempts=(1 2 3)
    if "$oci_index_copy"; then
      # OCI indexes use regctl here; give transient Harbor transport more time
      # without relaxing digest verification or retrying hard failures. Reuse
      # completed blobs across attempts; regctl verifies missing descendants.
      pull_attempts=(1 2 3 4 5)
    fi
    pull_directory=""
    for attempt in "${pull_attempts[@]}"; do
      if [[ -z "$pull_directory" ]]; then
        pull_directory="$(mktemp -d "$scratch/pull.XXXXXX")"
      fi
      if "$oci_index_copy"; then
        if REGCTL_CONFIG="$scratch/regctl-pull.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
          regctl image copy --force-recursive \
            "${destination}@${source_digest}" "ocidir://${pull_directory}:verify" \
          2>"$scratch/mirror-error"; then
          break
        else
          read_status=$?
        fi
      elif skopeo copy --all --preserve-digests \
        --src-authfile "$scratch/mirror-pull-auth.json" \
        "docker://${destination}@${source_digest}" "dir:${pull_directory}" 2>"$scratch/mirror-error"; then
        break
      else
        read_status=$?
      fi
      if ! "$oci_index_copy"; then
        rm -rf -- "$pull_directory"
        pull_directory=""
      fi
      if [[ "$attempt" == "${#pull_attempts[@]}" ]]; then
        if "$oci_index_copy" && mirror_retryable_read_error && ! mirror_retryable_server_error; then
          mirror_category="transport-retries-exhausted"
        fi
        exit "$read_status"
      fi
      if ! mirror_retryable_read_error; then
        exit "$read_status"
      fi
      if "$oci_index_copy"; then
        sleep "$((1 << attempt))"
      else
        sleep "$attempt"
      fi
      # A dropped Kubernetes stream can leave the long-lived forward unusable.
      # Recheck TLS and the registry challenge before every authenticated retry.
      mirror_category="transport-failed"
      stop_private_forward
      start_private_forward
      mirror_category="command-failed"
    done
    if "$oci_index_copy"; then
      mirror_phase="pull-verify"
      pulled_digest="$(REGCTL_CONFIG="$scratch/regctl-pull.json" DOCKER_CONFIG="$scratch/regctl-empty-docker" \
        regctl image digest "ocidir://${pull_directory}:verify" 2>"$scratch/mirror-error")"
      mirror_category="digest-mismatch"
      [[ "$pulled_digest" == "$source_digest" ]]
    else
      mirror_phase="pull-verify"
      skopeo inspect --raw "dir:${pull_directory}" >"$scratch/pulled-manifest.json" 2>"$scratch/mirror-error"
      mirror_category="digest-mismatch"
      [[ "sha256:$(sha256sum "$scratch/pulled-manifest.json" | cut -d ' ' -f 1)" == "$source_digest" ]]
    fi
    mirror_category="command-failed"
    rm -rf -- "$pull_directory"
    if "$canary_publication"; then
      tag=issue-1846-canary
      mirror_alias "$tag"
    fi
    printf '%s:%s@%s\n' "$destination" "$tag" "$source_digest" >>"$scratch/verified-digests"
    printf '%s\n' "$source" >>"$scratch/verified-sources"
  done <"$scratch/expected-sources"
  mirror_phase="acceptance"
  cmp "$scratch/expected-sources" "$scratch/verified-sources"
  cat "$scratch/verified-digests" >>"${GITHUB_STEP_SUMMARY:?GITHUB_STEP_SUMMARY is required}"
  exit 0
fi

is_current_main() {
  local current_main_ref
  current_main_ref="$(git ls-remote --exit-code https://github.com/Stuhlmuller/homelab.git refs/heads/main)" &&
    [[ "$current_main_ref" == "$GITHUB_SHA"$'\trefs/heads/main' ]]
}

push_private_image() {
  local reference="$1" status log="$scratch/docker-push.log"
  if docker --config "$scratch/docker" push "$reference" >"$log" 2>&1; then
    return 0
  else
    status=$?
  fi
  # Docker output may contain private request details. Classify its final error.
  if grep -Eiq 'denied|unauthorized|forbidden|authentication required|x509|certificate|quota|no space left|too many requests|digest mismatch|manifest invalid|blob unknown|HTTP status|status code' "$log" ||
     ! tail -n 1 "$log" |
       grep -Eiq 'connection reset by peer|broken pipe|connection refused|TLS handshake timeout|timeout awaiting response headers|i/o timeout|(^|: )(unexpected )?EOF[[:space:]]*$'; then
    echo 'Private Harbor image push failed without a retryable transport error.' >&2
    return "$status"
  fi

  echo 'Retrying the private Harbor image push on a fresh forward.' >&2
  stop_private_forward
  start_private_forward
  if ! is_current_main; then
    echo 'Private Harbor image push retry stopped because current main could not be verified.' >&2
    return 1
  fi
  docker --config "$scratch/docker" push "$reference" >"$log" 2>&1 || {
    status=$?
    echo 'Private Harbor image push failed after one transport retry.' >&2
    return "$status"
  }
}

for index in "${!publish_names[@]}"; do
  name="${publish_names[index]}"
  tag="homelab-${GITHUB_SHA}"
  destination="harbor.stinkyboi.com/homelab/${name}"
  if "$agentbox_publication"; then
    destination=harbor.stinkyboi.com/agentbox/agentbox-runtime
  fi
  publish_phase="push-${name#homelab-oce-}"
  docker tag "${name}:build" "${destination}:${tag}"
  if ((${#publish_names[@]} > 1)); then
    if ((index > 0)); then
      stop_private_forward
      start_private_forward
    fi
    push_private_image "${destination}:${tag}"
  else
    docker --config "$scratch/docker" push "${destination}:${tag}"
  fi
  publish_phase="upload-verify-${name#homelab-oce-}"
  source_digest="$(docker image inspect --format '{{json .RepoDigests}}' "${destination}:${tag}" |
    jq --raw-output --arg prefix "${destination}@" '.[] | select(startswith($prefix)) | split("@")[1]')"
  [[ "$source_digest" =~ ^sha256:[0-9a-f]{64}$ ]]
  skopeo inspect --raw --authfile "$publish_pull_auth" "docker://${destination}:${tag}" \
    >"$scratch/manifest.json"
  destination_digest="sha256:$(sha256sum "$scratch/manifest.json" | cut -d ' ' -f 1)"
  [[ "$destination_digest" == "$source_digest" ]]
  publish_phase="authenticated-pull-${name#homelab-oce-}"
  pull_directory="$(mktemp -d "$scratch/published-pull.XXXXXX")"
  skopeo copy --all --preserve-digests --src-authfile "$publish_pull_auth" \
    "docker://${destination}@${destination_digest}" "dir:${pull_directory}"
  skopeo inspect --raw "dir:${pull_directory}" >"$scratch/pulled-manifest.json"
  [[ "sha256:$(sha256sum "$scratch/pulled-manifest.json" | cut -d ' ' -f 1)" == "$destination_digest" ]]
  rm -rf -- "$pull_directory"
  printf '%s:%s@%s\n' "$destination" "$tag" "$destination_digest" >>"$scratch/verified-digests"
done

if [[ "$mode" == publish ]]; then
  publish_phase="signing-prepare"
  # Only verified, allowlisted digests enter the repository-owned Job template.
  signing_references=()
  while IFS=@ read -r tagged_repository digest; do
    signing_references+=("${tagged_repository%:*}@${digest}")
  done <"$scratch/verified-digests"
  [[ "${#signing_references[@]}" -eq "${#publish_names[@]}" ]]
  signing_subjects="$(printf '%s\n' "${signing_references[@]}" | jq -R . | jq -s .)"
  yq -o=json '.' clusters/homelab/apps/harbor/signing-job.yaml |
    jq --argjson subjects "$signing_subjects" \
      --arg registry_key "$signing_registry_key" --arg password_key "$signing_password_key" \
      'del(.metadata.name) | .metadata.generateName = "harbor-sign-" |
       .spec.template.spec.initContainers[1].args += $subjects |
       (.spec.template.spec.volumes[] | select(.name == "registry").secret.items[0].key) = $registry_key |
       (.spec.template.spec | (.initContainers[], .containers[]) | .env[] |
        select(.name == "COSIGN_PASSWORD").valueFrom.secretKeyRef.key) = $password_key' >"$scratch/signing-job.json"
  if "$core_publication"; then
    signer_image=harbor.stinkyboi.com/mirror/cgr.dev/chainguard/cosign:latest@sha256:3fad8be83b93869051c08bb98f36612afe81dabe06c288e70e41ce09a037ba18
    jq --arg image "$signer_image" \
      '.spec.template.spec.initContainers |= map(.image = $image) |
       .spec.template.spec.containers |= map(.image = $image)' \
      "$scratch/signing-job.json" >"$scratch/private-signing-job.json"
    mv "$scratch/private-signing-job.json" "$scratch/signing-job.json"
  fi
  publish_phase="signing-create"
  kubectl --namespace harbor create -f "$scratch/signing-job.json" -o json >"$scratch/created-job.json"
  signing_job="$(jq -er '.metadata.name' "$scratch/created-job.json")"
  signing_uid="$(jq -er '.metadata.uid' "$scratch/created-job.json")"
  [[ "$signing_job" =~ ^harbor-sign-[a-z0-9]+$ && "$signing_uid" =~ ^[a-f0-9-]{36}$ ]]
  publish_phase="signing-wait"
  kubectl --namespace harbor wait --for=condition=complete --timeout=360s "job/${signing_job}"
  # Pod status contains only the public key emitted by the successful signer.
  # CI never GETs the signing Secret or receives the private key.
  publish_phase="signing-key"
  kubectl --namespace harbor get pods -l "batch.kubernetes.io/controller-uid=${signing_uid}" -o json |
    jq -er --arg uid "$signing_uid" '
      .items | select(length == 1) | .[0] |
      select(any(.metadata.ownerReferences[]; .uid == $uid and .kind == "Job")) |
      .status.containerStatuses[] | select(.name == "public-key" and .state.terminated.exitCode == 0) |
      .state.terminated.message | rtrimstr("\n")' >"$scratch/signing.pub"
  [[ "$(sha256sum "$scratch/signing.pub" | cut -d ' ' -f 1)" == "$signing_fingerprint" ]] || {
    echo 'Harbor signing identity differs from the reviewed fingerprint.' >&2
    exit 1
  }
  publish_phase="signature-verify"
  for reference in "${signing_references[@]}"; do
    DOCKER_CONFIG="$publish_verify_docker" cosign verify \
      --key "$scratch/signing.pub" --insecure-ignore-tlog \
      --new-bundle-format=false "$reference" >"$scratch/signature-verification.json"
  done
fi

# Publish only allowlisted references after transfer and required acceptance pass.
if [[ "$mode" == publish ]]; then
  publish_phase="receipt"
  mapfile -t published_refs <"$scratch/verified-digests"
  if "$core_publication"; then
    [[ "${#published_refs[@]}" -eq 1 ]]
    [[ "${published_refs[0]}" =~ ^harbor\.stinkyboi\.com/homelab/homelab-harbor-core:homelab-${GITHUB_SHA}@sha256:[0-9a-f]{64}$ ]]

    # Promote the exact manifest that passed the pull and signature checks.
    stable_reference="${signing_references[0]%@*}:stable"
    stable_digest="${signing_references[0]##*@}"
    is_current_main
    skopeo copy --all --preserve-digests \
      --src-authfile "$publish_pull_auth" --dest-authfile "$scratch/auth.json" \
      "docker://${signing_references[0]}" "docker://$stable_reference"
    skopeo inspect --raw --authfile "$publish_pull_auth" "docker://$stable_reference" \
      >"$scratch/core-stable-manifest.json"
    [[ "sha256:$(sha256sum "$scratch/core-stable-manifest.json" | cut -d ' ' -f 1)" == "$stable_digest" ]]

    printf 'core=%s\n' "${published_refs[0]}" >>"$GITHUB_OUTPUT"
  elif "$agentbox_publication"; then
    [[ "${#published_refs[@]}" -eq 1 ]]
    [[ "${published_refs[0]}" =~ ^harbor\.stinkyboi\.com/agentbox/agentbox-runtime:homelab-${GITHUB_SHA}@sha256:[0-9a-f]{64}$ ]]
    printf 'image=%s\n' "${published_refs[0]}" >>"$GITHUB_OUTPUT"
  else
    [[ "${#published_refs[@]}" -eq "${#publish_names[@]}" ]]
    [[ "${#publish_names[@]}" -eq "${#publish_outputs[@]}" ]]
    for index in "${!publish_names[@]}"; do
      [[ "${published_refs[$index]}" =~ ^harbor\.stinkyboi\.com/homelab/${publish_names[$index]}:homelab-${GITHUB_SHA}@sha256:[0-9a-f]{64}$ ]]
    done
    for index in "${!publish_names[@]}"; do
      printf '%s=%s\n' "${publish_outputs[$index]}" "${published_refs[$index]}" >>"$GITHUB_OUTPUT"
    done
  fi
fi
cat "$scratch/verified-digests" >>"${GITHUB_STEP_SUMMARY:?GITHUB_STEP_SUMMARY is required}"
