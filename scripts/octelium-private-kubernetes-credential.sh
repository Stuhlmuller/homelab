#!/usr/bin/env bash
set -euo pipefail
umask 077

mode="${1:-}"
[[ $# -eq 1 && $mode == "revoke" ]] || {
  echo "usage: scripts/octelium-private-kubernetes-credential.sh revoke" >&2
  exit 2
}

domain="stinkyboi.com"
repo="Stuhlmuller/homelab"
environment="homelab-production"
secret_name="OCTELIUM_CATALOG_AUTH_TOKEN"
user_name="homelab-catalog-ci"
credential_name="homelab-private-kubernetes-ci"
credential_template="openwiki/examples/octelium/homelab-private-kubernetes-ci-credential.yaml"

for command in octeliumctl gh jq yq; do
  command -v "$command" >/dev/null || {
    echo "error: $command is required" >&2
    exit 127
  }
done

list_credentials() {
  local output
  if ! output="$(octeliumctl get creds --items-per-page 1000 --domain "$domain" -o json 2>&1)"; then
    echo "error: could not list Octelium Credentials" >&2
    printf '%s\n' "$output" >&2
    return 1
  fi
  if grep -Eq '^[[:space:]]*No Credentials found[[:space:]]*$' <<<"$output"; then
    printf '{"items":[]}\n'
    return
  fi
  jq -ce '
    if type == "object" and (.items | type == "array") then .
    else error("invalid Credential list") end
  ' <<<"$output" 2>/dev/null || {
    echo "error: Octelium returned an invalid Credential list" >&2
    return 1
  }
}

target_credential() {
  local count credentials
  credentials="$(list_credentials)" || return
  count="$(jq -r --arg name "$credential_name" '[.items[] | select(.metadata.name == $name)] | length' <<<"$credentials")"
  [[ "$count" -le 1 ]] || {
    echo "error: multiple Octelium Credentials named ${credential_name}" >&2
    return 1
  }
  jq -c --arg name "$credential_name" '.items[] | select(.metadata.name == $name)' <<<"$credentials"
}

catalog_credential_spec() {
  yq -o=json -I=0 '.' "$credential_template" |
    jq -ce '
      if .kind == "Credential" and
        .metadata.name == "homelab-private-kubernetes-ci" and
        .spec.expiresAt == "1970-01-01T00:00:00Z"
      then .spec | del(.expiresAt)
      else error("invalid catalog Credential") end
    '
}

validate_revocable_credential() {
  local credential_json="$1"
  local expected_spec
  expected_spec="$(catalog_credential_spec)" || return
  jq -e --arg name "$credential_name" --argjson expected "$expected_spec" '
    .metadata.name == $name and
    (.spec.expiresAt | fromdateiso8601? | type == "number") and
    (.spec | del(.expiresAt)) == $expected
  ' >/dev/null <<<"$credential_json"
}

delete_sessions() {
  bash scripts/octelium-ci-credential.sh \
    --delete-user-sessions-only \
    --user "$user_name" \
    --credential-name "$credential_name" \
    --policy unused \
    --secret-name "$secret_name" \
    --env "$environment"
}

session_count() {
  local output
  if ! output="$(octeliumctl get sessions --user "$user_name" --items-per-page 1000 --domain "$domain" -o json 2>&1)"; then
    echo "error: could not list Octelium Sessions for ${user_name}" >&2
    printf '%s\n' "$output" >&2
    return 1
  fi
  if grep -Eq '^[[:space:]]*No Sessions found[[:space:]]*$' <<<"$output"; then
    printf '0\n'
    return
  fi
  jq -er '
    if type == "object" and (.items | type == "array") and
      all(.items[]; (.metadata.name | type == "string" and length > 0))
    then .items | length
    else error("invalid Session list") end
  ' <<<"$output" 2>/dev/null || {
    echo "error: Octelium returned an invalid Session list" >&2
    return 1
  }
}

secret_exists() {
  local secrets
  if ! secrets="$(gh secret list --repo "$repo" --env "$environment" --json name 2>&1)"; then
    echo "error: could not list GitHub environment secrets" >&2
    printf '%s\n' "$secrets" >&2
    return 1
  fi
  jq -r --arg name "$secret_name" '
    if type == "array" and all(.[]; .name | type == "string")
    then any(.[]; .name == $name)
    else error("invalid GitHub secret list") end
  ' <<<"$secrets"
}

delete_github_secret() {
  local exists
  exists="$(secret_exists)" || return
  if [[ "$exists" == "true" ]]; then
    gh secret delete "$secret_name" --repo "$repo" --env "$environment"
  fi
  exists="$(secret_exists)" || return
  [[ "$exists" == "false" ]] || {
    echo "error: GitHub environment secret ${secret_name} still exists" >&2
    return 1
  }
}

revoke_access() {
  local current="" failed=0 remaining_sessions

  if current="$(target_credential)"; then
    if [[ -n "$current" ]]; then
      if validate_revocable_credential "$current"; then
        octeliumctl delete cred "$credential_name" --domain "$domain" >/dev/null || failed=1
      else
        echo "error: refusing to delete an unexpected Credential" >&2
        failed=1
      fi
    fi
  else
    failed=1
  fi

  if current="$(target_credential)"; then
    if [[ -n "$current" ]]; then
      echo "error: Octelium Credential ${credential_name} still exists" >&2
      failed=1
    fi
  else
    failed=1
  fi

  delete_sessions || failed=1
  if remaining_sessions="$(session_count)"; then
    if [[ "$remaining_sessions" != "0" ]]; then
      echo "error: ${remaining_sessions} Octelium Session(s) still exist for ${user_name}" >&2
      failed=1
    fi
  else
    failed=1
  fi

  delete_github_secret || failed=1
  [[ "$failed" -eq 0 ]] || return 1
  echo "Temporary Octelium catalog access revoked and verified."
}

revoke_access
