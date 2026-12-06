#!/usr/bin/env bash
# Reuse only the trusted push workflow's successful offline Nix step.
set -euo pipefail

repo=Stuhlmuller/homelab
[[ "${GITHUB_ACTIONS:-}" == true && "${GITHUB_REPOSITORY:-}" == "$repo" ]]
[[ "${GITHUB_REF:-}" == refs/heads/main && "${GITHUB_SHA:-}" =~ ^[0-9a-f]{40}$ ]]

run_info="$(
  gh api --method GET "repos/$repo/actions/workflows/validate.yml/runs" \
    -f branch=main -f event=push -f head_sha="$GITHUB_SHA" -f status=success |
    jq -er --arg repo "$repo" --arg sha "$GITHUB_SHA" '
      first(.workflow_runs[] | select(
        .repository.full_name == $repo and .head_repository.full_name == $repo and
        .head_sha == $sha and .head_branch == "main" and .event == "push" and
        .path == ".github/workflows/validate.yml" and
        .status == "completed" and .conclusion == "success"
      )) | [.id, .run_attempt] | @tsv
    '
)"
read -r run attempt <<<"$run_info"
[[ "$run" =~ ^[1-9][0-9]*$ && "$attempt" =~ ^[1-9][0-9]*$ ]]

gh api "repos/$repo/actions/runs/$run/attempts/$attempt/jobs?per_page=100" |
  jq -e --arg sha "$GITHUB_SHA" --argjson run "$run" '
    [.jobs[] | select(.name == "repo")] as $jobs |
    ($jobs | length) == 1 and
    all($jobs[]; .run_id == $run and .head_sha == $sha and
      .status == "completed" and .conclusion == "success" and
      ([.steps[] | select(.name == "Verify Offline Nix Checks")] |
        length == 1 and all(.[]; .status == "completed" and .conclusion == "success")))
  ' >/dev/null

printf 'Reused offline Nix validation from %s/actions/runs/%s/attempts/%s for %s.\n' \
  "https://github.com/$repo" "$run" "$attempt" "$GITHUB_SHA"
