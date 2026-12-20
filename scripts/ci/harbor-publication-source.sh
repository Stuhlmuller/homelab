#!/usr/bin/env bash
set -euo pipefail
export GIT_NO_REPLACE_OBJECTS=1

# This list is used only to reuse an existing receipt for artifact selection.
# These paths may change authorization or deployment. They cannot authorize
# an ancestor to perform a new write.
receipt_only_input() {
  case "$1:$2" in
    core:.github/workflows/harbor-core-images.yml|nofx:.github/workflows/nofx-images.yml|\
    *:clusters/homelab/apps/harbor/signing-job.yaml|\
    *:scripts/ci/harbor-core-*|*:scripts/ci/harbor-publish*|*:scripts/ci/harbor-publication-*|\
    *:scripts/ci/harbor-encrypt-diagnostic.py|*:scripts/ci/install-kubeconfig.sh|\
    *:scripts/ci/tailscale-access-check.py|*:scripts/config/harbor-signing.json)
      return 1 ;;
    *:.github/workflows/*|*:.agents/skills/*|*:policy/*|*:IaC/*|*:clusters/*|*:projects/*|\
    *:renovate.json|*:AGENTS.md|*:openwiki/*.md|*:README.md|*:scripts/ci/*|*:scripts/config/*|\
    *:scripts/*.py|*:scripts/*.sh)
      return 0 ;;
    *) return 1 ;;
  esac
}

verification_input() {
  case "$1" in
    .github/workflows/harbor-mirror.yml|.checkov.yaml|.github/actions/setup-ci/*|policy/workflows.rego|\
    scripts/ci/harbor-mirror-scope.py|scripts/ci/harbor-mirror-batches.jq|\
    scripts/ci/harbor-publication-source.sh|scripts/ci/harbor-publish.sh|\
    scripts/ci/harbor-encrypt-diagnostic.py|scripts/ci/harbor-images-check.py|scripts/ci/install-kubeconfig.sh|scripts/ci/offline-validation.sh|\
    scripts/ci/xerj-mcp-wrapper.sh|scripts/ci/static-checks.sh|scripts/ci/offline-checks.sh|\
    scripts/ci/nix-*|scripts/ci/tailscale-access-check.py|scripts/talos-harbor-mirrors.py|\
    IaC/terragrunt-catalog/modules/aws-github-actions-apply-role/*|\
    IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/*|\
    IaC/terragrunt-catalog/modules/aws-ssm-parameters/*|\
    IaC/terragrunt-catalog/units/operator/github-actions-apply-role/*|\
    IaC/terragrunt-catalog/units/operator/github-actions-role-policy/*|\
    IaC/terragrunt-catalog/units/live/aws-ssm-parameters/*|\
    scripts/config/harbor-images.json|scripts/config/harbor-signing.json|flake.nix|flake.lock|nix/*|.config/nix/*)
      return 0 ;;
    *) return 1 ;;
  esac
}

# The planner supplies the NUL-delimited diff from the checked event commit.
# A mixed push can narrow only if the catalog is its sole verification input.
if [[ "${1:-}" == --catalog-delta ]]; then
  [[ $# -eq 1 ]] || exit 2
  seen=false
  while IFS= read -r -d '' path; do
    if [[ "$path" == scripts/config/harbor-images.json ]]; then
      seen=true
    elif verification_input "$path"; then
      exit 1
    fi
  done
  "$seen"
  exit
fi

# For writes every unclassified path is an input. Inspect each main transition so a
# revert cannot conceal a change, deletion, rename, or mode change.
equivalent_inputs() (
  local scope="$1" older="$2" newer="$3" comparison="$4" chain revision parent boundary extra diff entry path after_mode before_mode
  [[ "$older" =~ ^[0-9a-f]{40}$ && "$newer" =~ ^[0-9a-f]{40}$ ]] || return 2
  [[ "$(git rev-parse --is-shallow-repository)" == false ]] || return 2
  git merge-base --is-ancestor "$older" "$newer" || return 2
  chain="$(git rev-list --first-parent --parents "$older..$newer")" || return 2
  [[ -n "$chain" ]] || return 0
  diff="$(mktemp)" || return 2
  trap 'rm -f -- "$diff"' EXIT
  while read -r revision parent extra; do
    if [[ -z "$parent" || -n "$extra" ]] ||
       ! git diff-tree -r --raw --no-commit-id --no-renames --ignore-submodules=none -z "$parent" "$revision" >"$diff"; then
      return 2
    fi
    while IFS= read -r -d '' entry && IFS= read -r -d '' path; do
      before_mode="${entry:1:6}"
      after_mode="${entry:8:6}"
      if [[ "$after_mode" == 100644 && ( "$before_mode" == 100644 || "$before_mode" == 000000 ) ]]; then
        case "$entry" in
          *' M'|*' A')
            case "$scope:$path" in
              *:README.md|*:openwiki/*.md|core:builds/nofx/*|nofx:builds/harbor-core/*|\
              core:scripts/ci/*-backup-test.*|nofx:scripts/ci/*-backup-test.*)
                continue ;;
            esac ;;
        esac
      fi
      if [[ "$scope" == verify ]] && ! verification_input "$path"; then
        continue
      fi
      if [[ "$comparison" == --same-release ]] && receipt_only_input "$scope" "$path"; then
        case "$before_mode:$after_mode:${entry: -1}" in
          100644:100644:M|100755:100755:M|000000:100644:A|000000:100755:A|100644:000000:D|100755:000000:D)
            continue ;;
        esac
      fi
      return 1
    done <"$diff"
    boundary="$parent"
  done <<<"$chain"
  [[ "$boundary" == "$older" ]] || return 2
)

if [[ "${1:-}" == --equivalent || "${1:-}" == --same-release ]]; then
  [[ $# -eq 4 ]] || exit 2
  case "$2" in core|nofx) ;; *) exit 2 ;; esac
  equivalent_inputs "$2" "$3" "$4" "$1"
  exit
fi

exact_tip=false
if [[ "${1:-}" == --exact ]]; then
  exact_tip=true
  shift
fi

[[ $# -eq 1 ]] || exit 2
scope="$1"
workflow=harbor-mirror.yml
events='push schedule'
case "$scope" in
  core) workflow=harbor-core-images.yml; events=push ;;
  nofx) workflow=nofx-images.yml; events='push workflow_dispatch' ;;
  agentbox) workflow=agentbox-images.yml; events=workflow_dispatch ;;
  deluge) workflow=deluge-vpn-image.yml; events=workflow_dispatch ;;
  enterprise) workflow=openclaw-enterprise-images.yml; events=workflow_dispatch ;;
  charts) workflow=harbor-helm-charts.yml; events=workflow_dispatch ;;
  verify) workflow=harbor-mirror.yml; events='push schedule' ;;
  all|harbor|image-updater-canary|fleet|bazarr|mastodon|traefik|chainguard|renovate|n8n|dns|litellm|prometheus|immich|uptime-kuma|adguard|cilium|kagent|bazel-cache|home-assistant|homepage|affine|argocd|cleanuparr|maintainerr|sure) ;;
  *) exit 2 ;;
esac

[[ "${GITHUB_ACTIONS:-}" == true &&
   "${GITHUB_REPOSITORY:-}" == Stuhlmuller/homelab &&
   "${GITHUB_REF:-}" == refs/heads/main &&
   "${GITHUB_WORKFLOW_REF:-}" == "Stuhlmuller/homelab/.github/workflows/$workflow@refs/heads/main" &&
   -n "${GITHUB_EVENT_NAME:-}" && " $events " == *" $GITHUB_EVENT_NAME "* &&
   "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ ]] || {
  echo 'Invalid Harbor protected-main publication context.' >&2
  exit 1
}

[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]] || {
  echo 'Harbor checkout differs from the protected-main event commit.' >&2
  exit 1
}

if [[ "$GITHUB_EVENT_NAME" == workflow_dispatch && "${EXPECTED_SHA:-}" != "$GITHUB_SHA" ]]; then
  echo 'Dispatch must match the reviewed event commit.' >&2
  exit 1
fi

unset GH_TOKEN
export GIT_TERMINAL_PROMPT=0
repository=https://github.com/Stuhlmuller/homelab.git
remote_main="$(git ls-remote --exit-code "$repository" refs/heads/main)"
current_main="${remote_main%%$'\t'*}"
[[ "$current_main" =~ ^[0-9a-f]{40}$ && "$remote_main" == "$current_main"$'\t'refs/heads/main ]]
[[ "$current_main" == "$GITHUB_SHA" ]] && exit 0
! "$exact_tip" || exit 1
if [[ "$GITHUB_EVENT_NAME" == workflow_dispatch ]]; then
  echo 'Dispatch requires the exact current main commit.' >&2
  exit 1
fi
if [[ "$scope" == image-updater-canary ]]; then
  echo 'The mutable canary requires the exact current main commit.' >&2
  exit 1
fi

# Fetch history only when the advertised tip is unavailable locally.
fetch_options=(--no-tags --no-recurse-submodules)
if [[ "$(git rev-parse --is-shallow-repository)" == true ]]; then
  fetch_options+=(--unshallow)
fi
if (( ${#fetch_options[@]} > 2 )) || ! git cat-file -e "$current_main^{commit}" 2>/dev/null; then
  git fetch "${fetch_options[@]}" "$repository" refs/heads/main
  fetched="$(git rev-parse --verify 'FETCH_HEAD^{commit}')"
  if [[ "$scope" == verify ]]; then
    # An unrelated push can land during the fetch. Inspect every transition
    # through the fetched tip, but never follow a rewritten branch.
    git merge-base --is-ancestor "$current_main" "$fetched"
    current_main="$fetched"
  fi
  [[ "$fetched" == "$current_main" ]] || {
    echo 'Canonical main changed while fetching publication history.' >&2
    exit 1
  }
fi
if ! git merge-base --is-ancestor "$GITHUB_SHA" "$current_main"; then
  echo 'The Harbor event commit is no longer a proven ancestor of main.' >&2
  exit 1
fi
if ! equivalent_inputs "$scope" "$GITHUB_SHA" "$current_main" --equivalent; then
  echo 'Harbor publication inputs changed or could not be verified.' >&2
  exit 1
fi
