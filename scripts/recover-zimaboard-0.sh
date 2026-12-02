#!/usr/bin/env bash
set -euo pipefail

node=zimaboard-0
worker=10.1.0.200
claim=maintainerr-config-local
directory=/var/lib/maintainerr
database=maintainerr.sqlite
talos=(talosctl --endpoints 10.1.0.199 --nodes "$worker")
fail() { echo "$*" >&2; exit 1; }

case "${1:-}" in
  --preflight|--recover) mode=$1 ;;
  *) fail "Usage: $0 --preflight|--recover" ;;
esac
[[ $# == 1 ]] || fail "Expected exactly one argument"

if [[ "$mode" == --recover ]]; then
  root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
  git -C "$root" fetch origin main
  git -C "$root" show FETCH_HEAD:scripts/recover-zimaboard-0.sh | cmp - "$0" ||
    fail "Run the recovery script from reviewed main"
fi

kubectl --request-timeout=10s get nodes acer zimaboard-0 zimaboard-1 zimaboard-2 -o json |
  jq -e --arg node "$node" --arg worker "$worker" '
    all(.items[];
      .metadata.name as $name |
      any(.status.conditions[];
        .type == "Ready" and .status == (if $name == $node then "Unknown" else "True" end))) and
    any(.items[]; .metadata.name == $node and
      any(.status.addresses[]; .type == "InternalIP" and .address == $worker))
  ' >/dev/null || fail "Expected one unreachable worker and three Ready peers"

kubectl --request-timeout=10s get pv "$claim" -o json |
  jq -e --arg node "$node" --arg path "$directory" --arg claim "$claim" '
    .spec.hostPath.path == $path and .spec.persistentVolumeReclaimPolicy == "Retain" and
    .spec.claimRef.namespace == "media" and .spec.claimRef.name == $claim and
    .spec.nodeAffinity.required.nodeSelectorTerms ==
      [{matchExpressions:[{key:"kubernetes.io/hostname",operator:"In",values:[$node]}]}]
  ' >/dev/null || fail "Unexpected Maintainerr volume binding"
[[ $(kubectl --request-timeout=10s -n media get pvc "$claim" -o jsonpath='{.spec.volumeName}') == "$claim" ]] ||
  fail "Maintainerr claim is not bound to its retained volume"

boot=$("${talos[@]}" read /proc/sys/kernel/random/boot_id)
[[ "$boot" =~ ^[[:xdigit:]-]{36}$ ]] || fail "Unable to identify current worker boot"
[[ $(kubectl --request-timeout=10s get node "$node" -o jsonpath='{.status.nodeInfo.bootID}') == "$boot" ]] ||
  fail "Talos and Kubernetes disagree on the worker boot"

# Keep the recovery copy outside Git. SQLite contains integration credentials.
umask 077
backup=$(mktemp -d "${TMPDIR:-/tmp}/maintainerr-recovery.XXXXXXXX")
check_sidecars() {
  local listing
  listing=$("${talos[@]}" ls "$directory")
  if [[ "$listing" =~ maintainerr\.sqlite-(wal|shm|journal) ]]; then
    fail "SQLite sidecars present. Use the online backup path instead."
  fi
}
capture() {
  check_sidecars
  "${talos[@]}" read "$directory/$database"
  check_sidecars
}
capture >"$backup/$database"
capture | cmp - "$backup/$database" || fail "SQLite changed during capture"
[[ $(sqlite3 -readonly "$backup/$database" 'PRAGMA integrity_check;') == ok ]] ||
  fail "SQLite recovery copy failed integrity_check"
echo "Verified private SQLite copy at $backup/$database"

[[ "$mode" == --recover ]] || exit 0
# No eviction or forced deletion. A new boot ID confirms the old writers stopped.
if ! "${talos[@]}" reboot --wait --timeout 5m; then
  echo "Reboot did not report success. Checking the boot ID without retrying." >&2
fi
kubectl wait --for=condition=Ready "node/$node" --timeout=5m
new_boot=$("${talos[@]}" read /proc/sys/kernel/random/boot_id)
[[ "$new_boot" != "$boot" &&
   "$new_boot" == "$(kubectl get node "$node" -o jsonpath='{.status.nodeInfo.bootID}')" ]] ||
  fail "Talos and Kubernetes must agree on a fresh worker boot"
kubectl -n media rollout status deployment/maintainerr --timeout=5m
for path in /api/health/ready /; do
  status=$(curl --silent --show-error --max-time 10 -o /dev/null -w '%{http_code}' "https://maintainerr.stinkyboi.com$path")
  [[ "$status" == 200 ]] || fail "Maintainerr $path returned HTTP $status"
done
echo "Maintainerr readiness and UI responded after worker recovery."
