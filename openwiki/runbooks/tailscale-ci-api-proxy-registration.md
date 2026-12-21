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
