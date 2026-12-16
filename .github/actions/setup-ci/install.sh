#!/usr/bin/env bash
set -euo pipefail

if [[ "$CI_TOOLS" == validation ]]; then
  tools=(argocd cloudflared conftest cosign gitleaks helm kubectl kustomize node opentofu promtool regctl sops talosctl terragrunt yq)
else
  read -r -a tools <<<"$CI_TOOLS"
fi

manifest="$(dirname "${BASH_SOURCE[0]}")/tools.json"
versions=()
for tool in ripgrep "${tools[@]}"; do
  version="$(jq -er --arg tool "$tool" '.[$tool]' "$manifest")"
  versions+=("$version")
done
mise install "${versions[@]}"
mise bin-paths "${versions[@]}" >>"$GITHUB_PATH"

if [[ "$CI_TOOLS" == validation ]]; then
  # These two PostgreSQL majors exercise distinct backup and restore contracts.
  # Restrict the PGDG key to its own apt source.
  key="$(mktemp)"
  trap 'rm -f "$key"' EXIT
  curl --fail --silent --show-error --location --retry 3 \
    https://www.postgresql.org/media/keys/ACCC4CF8.asc -o "$key"
  gpg --batch --show-keys --with-colons "$key" |
    awk -F: '$1 == "fpr" && $10 == "B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8" { found = 1 } END { exit !found }'
  sudo install -m 0644 "$key" /usr/share/keyrings/homelab-pgdg.asc
  # shellcheck disable=SC1091 # Ubuntu runner metadata.
  . /etc/os-release
  printf 'deb [signed-by=/usr/share/keyrings/homelab-pgdg.asc] https://apt.postgresql.org/pub/repos/apt %s-pgdg main\n' \
    "$VERSION_CODENAME" | sudo tee /etc/apt/sources.list.d/homelab-pgdg.list >/dev/null
  sudo apt-get update -q
  sudo apt-get install -y --no-install-recommends bind9-dnsutils postgresql-14 postgresql-18
  printf '%s\n' /usr/lib/postgresql/14/bin /usr/lib/postgresql/18/bin >>"$GITHUB_PATH"

  python3 -m venv "$RUNNER_TEMP/homelab-ci-python"
  "$RUNNER_TEMP/homelab-ci-python/bin/pip" install --disable-pip-version-check checkov==3.2.529 pre-commit==4.5.1
  # Expose only scanner entrypoints and keep workflow Python on the runner PATH.
  scanner_bin="$RUNNER_TEMP/homelab-ci-scanners"
  mkdir -p "$scanner_bin"
  ln -s "$RUNNER_TEMP/homelab-ci-python/bin/"{checkov,pre-commit} "$scanner_bin/"
  printf '%s\n' "$scanner_bin" >>"$GITHUB_PATH"
fi
