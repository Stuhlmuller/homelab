#!/usr/bin/env bash
set -euo pipefail

# GitHub checksum metadata can exceed OpenTofu's ten-second default.
if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
  export TF_REGISTRY_CLIENT_TIMEOUT=60
fi

# Cache plumbing only: cover Terragrunt invoked by this shell and child fixtures.
static_download_dir="$(mktemp -d /tmp/homelab-static-terragrunt.XXXXXX)"
readonly static_download_dir
cleanup_static_downloads() {
  [[ ! -d "$static_download_dir" ]] || rm -rf -- "$static_download_dir"
}
trap cleanup_static_downloads EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export TG_DOWNLOAD_DIR="$static_download_dir"

# Kuma offline contracts are included by nix-checks.sh via offline-checks.sh.
# Pinned Docker behavior fixtures are documented in the workload runbook.
case "${1:-}" in
  "") bash scripts/ci/nix-checks.sh ;;
  --offline-verified) [[ $# == 1 ]] ;;
  *) echo 'Usage: static-checks.sh [--offline-verified]' >&2; exit 2 ;;
esac
python3 -I scripts/ci/nix-cache-signature-test.py
python3 -I scripts/ci/openclaw-retirement-test.py
python3 -I scripts/ci/openclaw-retirement-status-test.py
python3 -I scripts/ci/openclaw-enterprise-operations-test.py
python3 -I scripts/ci/openclaw-legacy-netns-preflight-test.py
python3 -I scripts/ci/openclaw-discord-cache-publication-test.py
python3 -I scripts/ci/openclaw-enterprise-resume-test.py
python3 -I scripts/ci/openclaw-enterprise-journal-operator-test.py
python3 -I scripts/ci/openclaw-enterprise-operator-image-test.py
python3 -I scripts/ci/openclaw-enterprise-full-sync-test.py
python3 -I scripts/ci/openclaw-enterprise-foundation-test.py
python3 -I scripts/ci/openclaw-enterprise-postgres-test.py
python3 -I scripts/ci/openclaw-enterprise-chart-hooks-test.py
python3 -I scripts/ci/openclaw-enterprise-lifecycle-test.py
python3 -I scripts/ci/openclaw-enterprise-startup-test.py
python3 -I scripts/ci/openclaw-enterprise-bind-installation-test.py
python3 -I scripts/ci/openclaw-enterprise-quiesce-test.py
python3 -I scripts/ci/openclaw-enterprise-test.py
python3 -I scripts/ci/openclaw-enterprise-active-test.py
python3 -I scripts/ci/openclaw-enterprise-recovery-test.py
python3 -I scripts/ci/cordium-genesis-recovery-test.py
python3 -I scripts/ci/openclaw-enterprise-access-test.py
python3 -I scripts/ci/affine-migration-exit-test.py
node --test scripts/ci/renovate-config-test.js
node --test scripts/ci/renovate-cache-corruption-drill-test.mjs
python3 -I scripts/ci/renovate-cache-capacity-drill-test.py
python3 -I scripts/ci/renovate-acceptance-app-test.py
node --test scripts/ci/renovate-acceptance-observer-test.js
node --test scripts/ci/renovate-acceptance-schedule-collector-test.js
node --test scripts/ci/renovate-acceptance-inventory-test.js
python3 -I scripts/ci/renovate-acceptance-review-test.py
python3 -I scripts/ci/renovate-acceptance-schedule-test.py
python3 -I scripts/ci/renovate-acceptance-schedule-assemble-test.py
python3 -I scripts/ci/renovate-acceptance-schedule-job-test.py
node --test scripts/ci/renovate-acceptance-report-test.js
node --test scripts/ci/renovate-acceptance-pr-proof-test.js
node --test scripts/ci/renovate-acceptance-policy-proof-test.js
node --test scripts/ci/renovate-acceptance-source-review-test.js
python3 -I scripts/ci/renovate-acceptance-secret-boundary-test.py
python3 -I scripts/ci/renovate-acceptance-final-report-test.py
python3 -I scripts/ci/renovate-acceptance-ledger-cleanup-test.py
python3 -I projects/codex-cloud-signer/codex-cloud-signer-test.py
python3 -I scripts/ci/codex-cloud-signer-manifest-test.py
python3 -I scripts/ci/tailnet-dns-chart-test.py
python3 -I scripts/ci/tailnet-dns-test.py
python3 -I scripts/ci/public-tunnel-connector-test.py
python3 -I scripts/ci/platform-maintenance-test.py
python3 -I scripts/ci/platform-maintenance-stage-test.py
python3 -I scripts/ci/platform-maintenance-credentials-test.py
python3 -I scripts/ci/istio-image-overlays-test.py
python3 -I scripts/ci/network-policy-canary-node-test.py
python3 -I scripts/ci/network-policy-enforcement-test.py
python3 -I scripts/ci/network-policy-qualification-test.py
python3 -I scripts/ci/network-policy-ownership-test.py
python3 -I scripts/ci/network-policy-cleanup-test.py
python3 -I scripts/ci/envoy-gateway-prerequisite-test.py

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091 # Shared helper is linted separately.
source "${script_dir}/terragrunt-filter-base.sh"

terragrunt_generate_stack

if [[ "${GITHUB_EVENT_NAME:-}" == pull_request ]]; then
  argocd_changes="$(git diff --name-only origin/main...HEAD -- \
    IaC/terragrunt-catalog/units/bootstrap/argocd \
    clusters/homelab/argocd/self-management \
    scripts/ci/argocd-root-registration-test.py \
    scripts/ci/argocd-root-registration-readiness-test.py)"
  if [[ -n "$argocd_changes" ]]; then
    python3 -I scripts/ci/argocd-root-registration-readiness-test.py
    python3 -I scripts/ci/argocd-root-registration-test.py
  fi
fi
python3 -I scripts/ci/openclaw-enterprise-registration-test.py
python3 -I scripts/ci/envoy-gateway-registration-test.py
python3 -I scripts/ci/network-policy-registration-test.py

echo "::group::Argo CD command-parameter ownership handoff"
bash scripts/ci/argocd-command-params-check.sh
echo "::endgroup::"

echo "::group::Operator OpenTofu validation"
(
  cd IaC/homelab/us-west-2/operator/tailscale-access
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- validate -no-color
  terragrunt --log-disable run --no-auto-init -- test -no-color
)
rg -Fq 'sid       = "DenyTemporarySessionCredentials"' IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/main.tf
rg -Fq 'variable = "aws:TokenIssueTime"' IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/main.tf
rg -Fq 'variable = "aws:ViaAWSService"' IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/main.tf
for parameter in \
  '/homelab/external-secrets/aws-ssm/access-key-id' \
  '/homelab/external-secrets/aws-ssm/secret-access-key' \
  '/homelab/github-actions-runner/registration-token' \
  '/homelab/deluge/vpn/wireguard-addresses' \
  '/homelab/deluge/vpn/wireguard-endpoint-ip' \
  '/homelab/deluge/vpn/wireguard-endpoint-port' \
  '/homelab/deluge/vpn/wireguard-preshared-key' \
  '/homelab/deluge/vpn/wireguard-private-key' \
  '/homelab/deluge/vpn/wireguard-public-key' \
  '/homelab/octelium/cloudflare-zone-settings-token' \
  '/homelab/octelium/client-auth-token' \
  '/homelab/octelium/postgres-password' \
  '/homelab/octelium/redis-password' \
  '/homelab/cordium/agent-auth-token' \
  '/homelab/argocd-image-updater/github-app/id' \
  '/homelab/argocd-image-updater/github-app/installation-id' \
  '/homelab/argocd-image-updater/github-app/private-key' \
  '/homelab/fleet/google-oauth' \
  '/homelab/entra/google-workspace-federation-metadata'; do
  parameter_block="$(
    awk -v target="\"${parameter}\" = {" '
      index($0, target) { found = 1 }
      found { print }
      found && /^    }$/ { exit }
    ' IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl
  )"
  rg -q '^[[:space:]]*reader_access[[:space:]]*=[[:space:]]*false$' <<<"$parameter_block"
done
(
  cd IaC/homelab/us-west-2/operator/github-actions-role-policy
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- validate -no-color
  terragrunt --log-disable run --no-auto-init -- test -no-color
)
(
  cd IaC/homelab/us-west-2/operator/azuread-ci-identities
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- validate -no-color
)
rg -Fq 'data "msgraph_resource" "domain"' IaC/terragrunt-catalog/modules/entra-domain-verification/main.tf
rg -Fq 'resource "msgraph_resource" "domain"' IaC/terragrunt-catalog/modules/entra-domain-verification/main.tf && exit 1
verify_action_block="$(sed -n '/^resource "msgraph_resource_action" "verify" {/,/^}$/p' IaC/terragrunt-catalog/modules/entra-domain-verification/main.tf)"
rg -Fq 'method       = "POST"' <<<"$verify_action_block"
if rg -q '^[[:space:]]*(body[[:space:]]*=|forceTakeover[[:space:]]*=)' <<<"$verify_action_block"; then
  echo "The standard Entra domain verification action must use a bodyless POST." >&2
  exit 1
fi
rg -Fq 'local.user_principal_domain == var.required_verified_domain' IaC/terragrunt-catalog/modules/entra-verified-family-user/main.tf
domain_attestation=IaC/terragrunt-catalog/modules/entra-domain-attestation
rg -Fq '/entra-domain-attestation"' IaC/terragrunt-catalog/units/operator/entra-stuhlmuller-domain/terragrunt.hcl
rg -Fq 'from = msgraph_resource_action.verify' "$domain_attestation/main.tf"
rg -Fq 'destroy = false' "$domain_attestation/main.tf"
if rg -q '^[[:space:]]*(resource|module|import)[[:space:]]' "$domain_attestation" -g '*.tf'; then
  echo "The federated Entra domain attestation must remain read-only." >&2
  exit 1
fi
rg -Fq 'required_verified_domain = "stuhlmuller.net"' IaC/terragrunt-catalog/units/operator/entra-stuhlmuller-pilot-user/terragrunt.hcl
rg -Fq 'user_principal_name      = "rodman.mac@stuhlmuller.net"' IaC/terragrunt-catalog/units/operator/entra-stuhlmuller-pilot-user/terragrunt.hcl
rg -Fq '/modules/entra-retained-mac-pilot"' IaC/terragrunt-catalog/units/operator/entra-stuhlmuller-pilot-user/terragrunt.hcl
if rg -q '^[[:space:]]*(resource|import)[[:space:]]' IaC/terragrunt-catalog/modules/entra-retained-mac-pilot/*.tf; then
  echo "The retained Mac pilot must only read directory objects and forget legacy state." >&2
  exit 1
fi
rg -Fq 'homelab-emergency-admin' IaC/terragrunt-catalog/modules/entra-emergency-global-admin/main.tf
rg -Fq '62e90394-69f5-4237-9190-012177145e10' IaC/terragrunt-catalog/modules/entra-emergency-global-admin/main.tf
rg -Fq 'azuread_directory_role_assignment' IaC/terragrunt-catalog/modules/entra-emergency-global-admin/main.tf
rg -Fq 'disable_password_expiration = true' IaC/terragrunt-catalog/modules/entra-emergency-global-admin/main.tf
gate_unit="IaC/homelab/us-west-2/operator/entra-emergency-global-admin"
gate_config="$gate_unit/terragrunt.hcl"
if rg -Fq 'feature "emergency_global_admin"' "$gate_config"; then
  echo "The emergency administrator activation must remain source-controlled." >&2
  exit 1
fi
gate_enabled="$(rg -o '^[[:space:]]*emergency_global_admin_enabled[[:space:]]*=[[:space:]]*(true|false)[[:space:]]*$' "$gate_config" | sed -E 's/.*=[[:space:]]*//; s/[[:space:]]*$//')"
case "$gate_enabled" in
  true|false) ;;
  *)
    echo "The emergency administrator activation literal is invalid." >&2
    exit 1
    ;;
esac
rg -Fq 'if      = !local.emergency_global_admin_enabled' "$gate_config"
rg -Fq 'no_run  = true' "$gate_config"
rg -Fq 'actions = ["apply", "destroy"]' "$gate_config"
(
  terragrunt --working-dir "$gate_unit" --log-disable render --json --write=false --no-color \
    | jq -e --argjson enabled "$gate_enabled" '
        .locals.emergency_global_admin_enabled == $enabled and
        .exclude.if == (if $enabled then false else true end) and
        .exclude.actions == ["apply", "destroy"]
      ' >/dev/null
  if [ "$gate_enabled" = false ]; then
    gate_dir="$(mktemp -d)"
    trap 'rm -rf "$gate_dir"' EXIT
    gate_tofu="$gate_dir/tofu-blocker"
    cat > "$gate_tofu" <<'EOF'
#!/bin/sh
case "$1" in
  -version|version)
    echo "OpenTofu v1.10.0"
    exit 0
    ;;
  *)
    exit 99
    ;;
esac
EOF
    chmod 700 "$gate_tofu"
    terragrunt --working-dir "$gate_unit" --log-disable apply --tf-path "$gate_tofu" \
      -auto-approve -no-color
  fi
)
python3 -I scripts/ci/entra-emergency-global-admin-plan-test.py
rg -Fq 'from = msgraph_update_resource.mail' IaC/terragrunt-catalog/modules/entra-owner-mail/main.tf
rg -Fq 'destroy = false' IaC/terragrunt-catalog/modules/entra-owner-mail/main.tf
for operator_unit in entra-stuhlmuller-domain entra-stuhlmuller-pilot-user entra-emergency-global-admin entra-owner-mail entra-google-workspace-federation; do
  (
    cd "IaC/homelab/us-west-2/operator/${operator_unit}"
    terragrunt --log-disable init -backend=false -no-color
    terragrunt --log-disable run --no-auto-init -- validate -no-color
  )
done
for operator_unit in entra-stuhlmuller-domain entra-stuhlmuller-pilot-user; do
  (
    cd "IaC/homelab/us-west-2/operator/${operator_unit}"
    terragrunt --log-disable run --no-auto-init -- test -no-color
  )
done
python3 -I scripts/ci/entra-google-workspace-federation-metadata-test.py
python3 -I scripts/ci/azuread-saml-uuid-validation-test.py
echo "::endgroup::"

echo "::group::LiteLLM Bedrock IAM policy"
(
  cd IaC/homelab/us-west-2/operator/litellm-bedrock
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- test -no-color
)
echo "::endgroup::"

echo "::group::Backup infrastructure offline guards"
for backup_unit in etcd-backup-storage octelium-rscstore-backup; do
  (
    cd "IaC/homelab/us-west-2/operator/${backup_unit}"
    terragrunt --log-disable init -backend=false -no-color
    terragrunt --log-disable run --no-auto-init -- validate -no-color
    terragrunt --log-disable run --no-auto-init -- test -no-color
  )
done
echo "::endgroup::"

echo "::group::Media backup identity and storage guards"
(
  cd IaC/homelab/us-west-2/operator/media-backup-storage
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- validate -no-color
  terragrunt --log-disable run --no-auto-init -- test -no-color
)
echo "::endgroup::"

echo "::group::Octelium bootstrap node containment"
(
  cd IaC/homelab/us-west-2/shared/kubernetes-node-labels
  terragrunt --log-disable init -backend=false -no-color
  terragrunt --log-disable run --no-auto-init -- test -no-color
)
(
  # Run the actual prerequisites against mocked API responses, without cluster access.
  bootstrap_label_checks="$(awk '/^require_label\(\)/,/^}/; /^require_label /' scripts/octelium-cluster-bootstrap.sh)"
  check_bootstrap_labels() (
    missing_dataplane="$1"
    # Used by the prerequisites evaluated below.
    # shellcheck disable=SC2034
    kubectl_cmd=(kubectl)
    # shellcheck disable=SC2329
    kubectl() {
      case "$4" in
        octelium.com/node-mode-dataplane)
          [[ "$missing_dataplane" != api-error ]] || return 1
          local worker
          for worker in zimaboard-0 zimaboard-1 zimaboard-2; do
            if [[ "$worker" != "$missing_dataplane" ]]; then printf 'node/%s\n' "$worker"; fi
          done
          ;;
        octelium.com/node-mode-controlplane) printf '%s\n' node/zimaboard-1 ;;
        '!octelium.com/node-mode-dataplane')
          if [[ "$missing_dataplane" != acer-labeled ]]; then printf '%s\n' node/acer; fi
          ;;
        *) return 1 ;;
      esac
    }
    eval "$bootstrap_label_checks"
  )
  check_bootstrap_labels none
  for placement in zimaboard-0 zimaboard-1 zimaboard-2 acer-labeled api-error; do
    if check_bootstrap_labels "$placement"; then
      echo "Octelium bootstrap accepted invalid placement: ${placement}" >&2
      exit 1
    fi
  done
)
echo "::endgroup::"

echo "::group::Harbor chart, credentials and cold bootstrap"
bash scripts/ci/harbor-check.sh
echo "::endgroup::"

echo "::group::Langfuse migration startup allowance"
bash scripts/ci/langfuse-startup-check.sh
echo "::endgroup::"

echo "::group::LiteLLM runtime hardening"
python3 -I scripts/ci/litellm-runtime-hardening-check.py
python3 -I scripts/ci/multica-project-boundary-test.py --chart
echo "::endgroup::"

echo "::group::Descheduler cadence"
bash scripts/ci/descheduler-cadence-check.sh
python3 -I scripts/ci/octelium-kubernetes-policy-check.py
echo "::endgroup::"

echo "::group::n8n inactive maintenance fence"
python3 -I scripts/ci/n8n-maintenance-fence-negative-test.py
bash scripts/ci/n8n-maintenance-fence-check.sh
# Paired checkpoint and PVC restore unit tests run in the verified Nix offline suite.
echo "::endgroup::"

echo "::group::Secret scan"
bash scripts/ci/secret-scan.sh --self-check
bash scripts/ci/secret-scan.sh
echo "::endgroup::"

echo "::group::Checkov"
if command -v checkov >/dev/null 2>&1; then
  (
    checkov_output="$(mktemp "${TMPDIR:-/tmp}/homelab-checkov.XXXXXX")"
    trap 'rm -f "$checkov_output"' EXIT

    run_checkov() {
      local framework="$1"
      local directory="$2"
      if ! checkov --config-file .checkov.yaml --framework "$framework" --directory "$directory" >"$checkov_output" 2>&1; then
        echo "Checkov ${framework} scan failed; detailed output was withheld to prevent publishing a detected secret." >&2
        return 1
      fi
    }

    run_checkov terraform IaC/terragrunt-catalog/modules
    run_checkov kubernetes clusters
    # Reuse hook selection with the installed reviewed scanner, without fetching hook environments.
    checkov_hook_config="$static_download_dir/checkov-pre-commit.json"
    yq -o=json '.repos = [{"repo": "local", "hooks": [.repos[].hooks[] |
      select(.id == "checkov_secrets") |
      . * {"name": "Checkov Secrets", "language": "system", "args": ["-f"], "require_serial": true}]}]' \
      .pre-commit-config.yaml >"$checkov_hook_config"
    env -u PYTHONPATH -u PYTHONHOME PRE_COMMIT_HOME="$static_download_dir/pre-commit" \
      pre-commit run checkov_secrets --all-files --config "$checkov_hook_config"
  )
elif [[ "${CI:-}" == "true" ]]; then
  echo "checkov is required in CI but was not found in PATH" >&2
  exit 1
else
  echo "::warning::checkov is not available in this local shell; GitHub Actions still enforces Checkov on Linux."
fi
echo "::endgroup::"

if [[ "${GITHUB_ACTIONS:-}" != true ]]; then
  git diff --check HEAD
fi
