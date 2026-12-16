#!/usr/bin/env bash
set -euo pipefail

root="$(git rev-parse --show-toplevel)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Give the clone-based checks a disposable, credential-free Git repository.
mkdir -p "$work/source"
git -C "$root" archive HEAD | tar -xf - -C "$work/source"
cd "$work/source"
git init -q -b main
git add --all --force
git -c user.name=Fixture -c user.email=fixture@example.invalid \
  -c commit.gpgsign=false commit -qm fixture

# Fixtures create their own CI contexts. Avoid passing the real event, Git
# config or runner credentials into their disposable repository.
fixture_home="$work/home"
mkdir -p "$fixture_home" "$work/tmp" "$work/config" "$work/cache"
fixture_env=(env -i "PATH=$PATH" "HOME=$fixture_home" "TMPDIR=$work/tmp" "XDG_CONFIG_HOME=$work/config"
             "XDG_CACHE_HOME=$work/cache" LANG=C.UTF-8 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)
"${fixture_env[@]}" bash scripts/ci/offline-checks.sh
"${fixture_env[@]}" bash scripts/ci/conftest-policies.sh

echo "::group::OpenWiki package"
wiki="$work/openwiki/libexec/openwiki"
mkdir -p "$wiki"
cp builds/openwiki/package{,-lock}.json "$wiki/"
npm ci --prefix "$wiki" --cache "$work/npm-cache" --ignore-scripts --no-audit --no-fund
python3 -I - "$wiki/node_modules/openwiki/dist/ingestion/code-mode.js" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1])
before = "    await writeCodeModeAgentSnippets(cwd);"
after = "    if (options.createWorkflow) await writeCodeModeAgentSnippets(cwd);"
contents = source.read_text()
if contents.count(before) != 1:
    raise SystemExit("OpenWiki package setup no longer matches the repository patch")
source.write_text(contents.replace(before, after))
PY
patch -d "$wiki/node_modules/openwiki" -p1 < builds/openwiki/durable-coverage.patch
node scripts/ci/openwiki-package-test.mjs "$work/openwiki"
echo "::endgroup::"

echo "::group::XERJ reference indexing"
xerj_release=xerj-1.0.0-rc.104-x86_64-unknown-linux-musl
curl --fail --silent --show-error --location --retry 3 \
  "https://github.com/xerj-org/xerj/releases/download/v1.0.0-rc.104/$xerj_release.tar.gz" -o "$work/xerj.tar.gz"
printf '%s  %s\n' 1628ee401a9a121156cc380950f9d48923e6e856458ae1e6648f0ef18db7b693 "$work/xerj.tar.gz" |
  sha256sum --check --status
tar -xzf "$work/xerj.tar.gz" -C "$work" "$xerj_release/xerj"
install -Dm755 "$work/$xerj_release/xerj" "$work/xerj/libexec/xerj"
install -Dm755 scripts/ci/xerj-mcp-wrapper.sh "$work/xerj/bin/xerj"
PATH="$work/xerj/bin:$PATH" python3 -I scripts/ci/xerj-autoindex-check.py
echo "::endgroup::"
