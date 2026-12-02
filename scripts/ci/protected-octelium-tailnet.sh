#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ "${GITHUB_ACTIONS:-}" == true && "${GITHUB_REF:-}" == refs/heads/main ]]
[[ $# == 1 && "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ ]]
dir="${RUNNER_TEMP:?}/octelium-tailnet"
bin="$dir/tailscale_1.102.3_amd64"
unit=protected-octelium-tailscaled
host=octelium-api.stinkyboi.com

case "$1" in
  join)
    : "${TAILSCALE_AUTH_KEY:?Production enrollment key is missing}"
    export -n TAILSCALE_AUTH_KEY
    bash "${BASH_SOURCE[0]%/*}/terragrunt-current-main.sh"
    mkdir "$dir"
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
      --retry 3 --max-time 120 https://pkgs.tailscale.com/stable/tailscale_1.102.3_amd64.tgz -o "$dir/release.tgz"
    printf '%s  %s\n' 36ddd9b51be57ffc2990cf76323cfa13643bfbb1b8a969f6183fa164741cdef5 "$dir/release.tgz" |
      sha256sum --check --status
    tar -xzf "$dir/release.tgz" -C "$dir" tailscale_1.102.3_amd64/tailscale tailscale_1.102.3_amd64/tailscaled
    sudo systemd-run --quiet --collect --unit="$unit" --property=Type=exec --property=TimeoutStopSec=20s \
      --property=StandardOutput=null --property=StandardError=null \
      "$bin/tailscaled" --statedir="$dir/state" --socket="$dir/tailscaled.sock"
    for _ in {1..30}; do
      [[ -S "$dir/tailscaled.sock" ]] && break
      sleep 0.5
    done
    test -S "$dir/tailscaled.sock"
    builtin printf '%s' "$TAILSCALE_AUTH_KEY" | sudo "$bin/tailscale" --socket="$dir/tailscaled.sock" up \
      --auth-key=file:/dev/stdin --hostname="octelium-ci-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" \
      --accept-routes=false --accept-dns=true --timeout=2m
    unset TAILSCALE_AUTH_KEY
    # Accept only DNS answers belonging to a private ingress peer.
    for _ in {1..15}; do
      status_json="$(sudo "$bin/tailscale" --socket="$dir/tailscaled.sock" status --json)"
      printf '%s\n' "$status_json" >"$dir/status.json"
      jq -e '.BackendState == "Running" and .Self.Tags == ["tag:homelab-ci-apply"]' "$dir/status.json" >/dev/null
      if getent ahostsv4 "$host" | awk '{print $1}' | sort -u | jq -Rs -e --slurpfile status "$dir/status.json" '
        (split("\n") | map(select(length > 0))) as $answers |
        [($status[0].Peer // {})[] | select((.Tags // []) | index("tag:homelab-ingress")) | .TailscaleIPs[]] as $ingress |
        ($answers | length) > 0 and all($answers[]; . as $ip | $ingress | index($ip) != null)
      ' >/dev/null; then
        exit 0
      fi
      sleep 2
    done
    exit 1
    ;;
  leave)
    result=0
    if [[ -S "$dir/tailscaled.sock" ]]; then
      sudo timeout 20 "$bin/tailscale" --socket="$dir/tailscaled.sock" logout || result=1
    fi
    if [[ -x "$bin/tailscaled" ]]; then
      sudo systemctl stop "$unit" || result=1
      sudo "$bin/tailscaled" --cleanup || result=1
    fi
    sudo rm -rf -- "$dir"
    exit "$result"
    ;;
  *) exit 2 ;;
esac
