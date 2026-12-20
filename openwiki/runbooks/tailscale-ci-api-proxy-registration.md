---
type: runbook
title: "Staged CI API proxy registration"
description: "Staged CI API proxy registration in the homelab."
tags: [homelab, operations]
---

# Staged CI API proxy registration

This unit registers the standalone chart from
`clusters/homelab/apps/tailscale/ci-api-proxy` as an Argo CD Application targeting
`main`. The Application is intentionally registered with automated sync
disabled, pruning disabled, and retries disabled. Its destination is the
existing `tailscale` namespace; the unit does not create or activate chart
resources. The chart path is staged by PR #2624 and must land on `main` before
this registration is applied.

The Application manifest omits `spec.source.helm.parameters`; provider default
mode leaves that controller-owned runtime field out of Terraform's apply
payload. Reviewed runtime `enabled` and `image.digest` overrides therefore stay
outside this stack. The focused
`scripts/ci/argocd-image-updater-provider-test.py` regression checks those two
parameters survive a source edit without enrollment. The chart's default
remains disabled. Keep the unit inactive until its separate policy,
AppProject admission, image provenance, pull reference, capacity, and runtime
acceptance gates are verified.
