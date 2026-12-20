#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
test_dir="$(mktemp -d)"
trap 'rm -rf "$test_dir"' EXIT

config="$test_dir/config.xml"
printf '%s\n' \
	'<Config>' \
	'  <PostgresHost>old</PostgresHost>' \
	'  <PostgresHost>older</PostgresHost>' \
	'</Config>' >"$config"

script="$(
	yq -r '.controllers.prowlarr.initContainers.configure-postgres.command[2]' \
		"$repo_root/clusters/homelab/apps/prowlarr/values.yaml" |
		sed "s|^config=/config/config.xml$|config=$config|"
)"

PROWLARR_POSTGRES_HOST=new-host \
	PROWLARR_POSTGRES_PORT=5432 \
	PROWLARR_POSTGRES_USER=media_apps \
	PROWLARR_POSTGRES_PASSWORD='p&<x>' \
	PROWLARR_POSTGRES_MAIN_DB=prowlarr-main \
	PROWLARR_POSTGRES_LOG_DB=prowlarr-log \
	/bin/sh -ec "$script"

# Compare the complete minimal fixture without depending on tag order.
diff -u <(LC_ALL=C sort <<'XML'
<Config>
  <PostgresUser>media_apps</PostgresUser>
  <PostgresPassword>p&amp;&lt;x&gt;</PostgresPassword>
  <PostgresPort>5432</PostgresPort>
  <PostgresHost>new-host</PostgresHost>
  <PostgresMainDb>prowlarr-main</PostgresMainDb>
  <PostgresLogDb>prowlarr-log</PostgresLogDb>
</Config>
XML
) <(LC_ALL=C sort "$config")

python3 -I "$repo_root/scripts/ci/prowlarr-network-policy-test.py"
