---
type: runbook
title: "Cordium CI retirement"
description: "Cordium CI retirement for the homelab."
tags: [homelab, guides]
---

# Cordium CI retirement

The remote check workflows, staged runner pool, and repository workspace
configuration were retired. The previous setup is available in the
[historical CI runbook](https://github.com/Stuhlmuller/homelab/blob/68b342bb8517dfb4fdfdc0384456499b051c7921/docs/cordium-ci.md).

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
