#!/usr/bin/env bash
set -euo pipefail

[[ "${GITHUB_ACTIONS:-}" == true && "${GITHUB_REPOSITORY:-}" == Stuhlmuller/homelab ]]
[[ "${GITHUB_REF:-}" == refs/heads/main && "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
[[ "${GITHUB_WORKFLOW_REF:-}" == Stuhlmuller/homelab/.github/workflows/harbor-proxy-pilot.yml@refs/heads/main ]]
[[ "${PHASE:-}" == preflight || "${PHASE:-}" == verify ]]
[[ "${EXPECTED_SHA:-}" =~ ^[0-9a-f]{40}$ && "$EXPECTED_SHA" == "$GITHUB_SHA" ]]
test "$(git rev-parse HEAD)" = "$EXPECTED_SHA"
test "$(gh api "repos/${GITHUB_REPOSITORY}/commits/main" --jq .sha)" = "$EXPECTED_SHA"
test ! -e "$HOME/.kube/config"

umask 077
transport_log="$(mktemp)"
reader_file="$(mktemp)"
forward_pid=""
# shellcheck disable=SC2329  # Invoked by the EXIT trap.
cleanup() {
  if [[ -n "$forward_pid" ]]; then
    kill "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
  fi
  rm -f -- "$transport_log" "$reader_file" "$HOME/.kube/config"
}
trap cleanup EXIT
if ! {
  bash scripts/ci/install-kubeconfig.sh --tailscale &&
    python3 -I scripts/ci/tailscale-access-check.py apply
} >"$transport_log" 2>&1; then
  echo '::error::Private pilot transport could not be configured'
  exit 1
fi
aws ssm get-parameter --region us-west-2 --name /homelab/harbor/proxy-ghcr-pilot-evidence-password \
  --with-decryption --query Parameter.Value --output text >"$reader_file" 2>>"$transport_log" || {
  echo '::error::Pilot reader credential could not be read'
  exit 1
}
export HARBOR_PILOT_READER_FILE="$reader_file"
kubectl --request-timeout=15s -n traefik port-forward --address 127.0.0.1 service/traefik-private 18443:443 >>"$transport_log" 2>&1 &
forward_pid=$!
for _ in {1..30}; do
  kill -0 "$forward_pid"
  status="$(curl --silent --show-error --noproxy '*' --max-time 3 --output /dev/null --write-out '%{http_code}'     --connect-to harbor.stinkyboi.com:443:127.0.0.1:18443 https://harbor.stinkyboi.com/v2/ 2>>"$transport_log")" || status=""
  if [[ "$status" == 401 ]]; then
    exec_result=0
    python3 -I scripts/ci/harbor-proxy-pilot.py "$PHASE" || exec_result=$?
    exit "$exec_result"
  fi
  sleep 1
done
echo '::error::Harbor registry challenge did not become available'
exit 1
