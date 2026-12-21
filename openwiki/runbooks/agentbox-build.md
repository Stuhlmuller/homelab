---
type: runbook
title: "AgentBox runtime build"
description: "AgentBox runtime build in the homelab."
tags: [homelab, operations]
---

# AgentBox runtime build

From the repository root, with a running Docker daemon:

The build downloads into an empty temporary directory, runs the provider's
actual ten-file Docker context check, and uses its unmodified runtime recipe.
It then checks image architecture and revision and runs the real entrypoint
with networking disabled. No host home directory, account files or registry
credentials enter the build. Native Claude/Codex installation and account
acceptance remain the provider and pilot tests' responsibility.

See [pilot image publication](../guides/agentbox-pilot.md) for the protected
Harbor workflow, credential contract, digest handoff and activation gates.
