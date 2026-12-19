---
type: reference
title: "Cordium CI retirement"
description: "The remote check workflows, staged runner pool, and repository workspace"
tags: ['operations', 'runbook']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Cordium CI retirement

The remote check workflows, staged runner pool, and repository workspace
configuration were retired. The previous setup is available in the
[historical CI runbook](https://github.com/Stuhlmuller/homelab/blob/68b342bb8517dfb4fdfdc0384456499b051c7921/openwiki/operations/cordium-ci.md).

## Rollback

Stop dispatching this optional workflow and wait for active runs to finish.
Inspect the dedicated user's workspace inventory and remove only confirmed
disposable workspaces through the Cordium lifecycle before retiring its owner.
Existing required repository checks remain independent.

After the retirement PR merges, use an operator admin session and the fixed
helper below to remove the three dedicated CI catalog objects. The helper
verifies the pinned `octeliumctl` release and uses the private TLS carrier
for each inspection and deletion.
The dry run reports the fixed targets and opens no native transport.

```sh
nix develop --command python3 -I scripts/cordium-ci-retire.py \
  --homedir /PRIVATE/OPERATOR_LOGIN
(
set -euo pipefail
reviewed_main_sha=FULL_REVIEWED_RETIREMENT_SHA
checkout_status="$(git status --porcelain=v1 --untracked-files=all \
  --ignore-submodules=none)"
checkout_sha="$(git rev-parse HEAD)"
remote_main_sha="$(git ls-remote https://github.com/Stuhlmuller/homelab.git \
  refs/heads/main | cut -f1)"
test -z "$checkout_status"
test "$checkout_sha" = "$reviewed_main_sha"
test "$remote_main_sha" = "$reviewed_main_sha"
nix develop --command python3 -I scripts/cordium-ci-retire.py \
  --homedir /PRIVATE/OPERATOR_LOGIN \
  --execute --expected-sha "$reviewed_main_sha"
)
```

The helper refuses execution from a dirty checkout or when local, expected,
and remote main commits differ, before reading the catalog or deleting anything.
It also refuses retirement while either workflow or CI catalog definitions remain.
Unmerged or local-only removals cannot authorize retirement. It removes only
`homelab-cordium-ci-oidc`, `homelab-cordium-ci`, and
`homelab-cordium-ci-execution`, in that order, and verifies each is absent.
Authentication/network errors are failures, not evidence of absence. Repeating
it skips already-absent objects. Unpinned clients and failed carrier setup stop
before native operations. The carrier and its private temporary logs are closed
on success, failure, or SIGTERM. Keep the helper until retirement is verified.
Restore previous Cordium capacity limits through Argo CD only if reverting that
capacity decision is intended. OpenClaw execution uses a separate future
identity and is not enabled by this CI workflow.
