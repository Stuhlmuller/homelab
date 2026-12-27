#!/usr/bin/env bash
# Run privately from an operator terminal. Only the exec session sees the login.
set -euo pipefail

media() {
  kubectl -n media "$@"
}

# Use the deployed image, policy and mounts, including any image promotion.
# A fixed name prevents concurrent pairing sessions.
pod=plextraktsync-pair
media get cronjob plextraktsync -o json |
  jq -e --arg pod "$pod" '
    .spec.jobTemplate.spec.template
    | {apiVersion: "v1", kind: "Pod", metadata: {name: $pod, labels: .metadata.labels}, spec}
    | .spec.activeDeadlineSeconds = 7200
    | .spec.containers[0].command = ["/bin/sleep", "7200"]
    | del(.spec.containers[0].args)
  ' | media create -f -
trap 'media delete pod "$pod" --ignore-not-found --wait=false' EXIT
media wait --for=condition=Ready "pod/$pod" --timeout=180s
# Expand the variables inside the pod and leave stdin free for the TTY.
pairing=$(cat <<'PAIR'
  umask 077
  chmod 700 /app/config
  if [ -e /app/config/enabled ]; then
    echo "Already paired. Suspend scheduled runs before changing accounts."
    exit 1
  fi
  python -m plextraktsync login
  for file in .env servers.yml .pytrakt.json; do
    test -s "/app/config/$file"
  done
  python -m plextraktsync --no-progressbar sync --dry-run > /tmp/preview 2>&1 || {
    cat /tmp/preview
    exit 1
  }
  cat /tmp/preview
  grep -q "Completed full sync" /tmp/preview
  printf "Review the preview, especially show resets. Type SYNC to enable hourly writes: "
  read -r choice
  if [ "$choice" = SYNC ]; then
    touch /app/config/enabled
    echo "Enabled. The first sync will start at the next scheduled run."
  else
    echo "Sync remains disabled."
  fi
PAIR
)
media exec -it "$pod" -c sync -- /bin/sh -ec "$pairing"
