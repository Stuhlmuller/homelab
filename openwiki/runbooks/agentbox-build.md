---
type: runbook
title: "AgentBox runtime build"
description: "AgentBox runtime build in the homelab."
tags: [homelab, operations]
---

# AgentBox runtime build

From the repository root, with a running Docker daemon:

```sh
nix develop --command bash builds/agentbox/build.sh
```

The command builds `homelab-agentbox-runtime:build` for `linux/amd64` from the
public provider revision and archive SHA-256 in [source.json](../../builds/agentbox/source.json).
The provider is GPL-3.0-only; the source Dockerfile retains its bundled MIT
AgentBox notice and both license texts.

The build downloads into an empty temporary directory, runs the provider's
actual ten-file Docker context check, and uses its unmodified runtime recipe.
It then checks image architecture and revision and runs the real entrypoint
with networking disabled. No host home directory, account files or registry
credentials enter the build. Native Claude/Codex installation and account
acceptance remain the provider and pilot tests' responsibility.

See [pilot image publication](../guides/agentbox-pilot.md) for the protected
Harbor workflow, credential contract, digest handoff and activation gates.
