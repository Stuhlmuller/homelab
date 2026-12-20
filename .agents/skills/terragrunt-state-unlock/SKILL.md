---
name: terragrunt-state-unlock
description: Diagnose an OpenTofu lock timeout for one homelab Terragrunt unit and recover a confirmed stale S3 lock locally. Excludes bulk unlocks and state edits.
---

# Recover one lock

1. From the failed run record the unit, stack, lock ID, owner, time and
   backend path privately. Check running and queued plans, applies and
   local operators. Wait for a live owner. Stop if ownership is uncertain.
2. In a clean current main checkout with operator SSO, compare the account
   from `aws sts get-caller-identity` and the [state key](../../../IaC/root.hcl)
   with the failure. Include legacy path overrides. Generate the owning stack
   before entering its generated unit.
3. Confirm the same ID still blocks a normal plan after the owner has stopped.
   For an authorized recovery, substitute the verified stack and unit below.
   Stop on a backend migration prompt, missing unit or changed lock ID.

```sh
nix develop --command terragrunt --working-dir <stack> stack generate
nix develop --command terragrunt --working-dir <unit> init
nix develop --command terragrunt --working-dir <unit> run -- force-unlock <lock-id>
nix develop --command terragrunt --working-dir <unit> run -- plan -lock-timeout=5m
```

Keep the interactive confirmation. Never delete lock objects, reset a table,
disable locking or unlock all units. If already unlocked, verify with the
plan alone. Record only the unit, outcome and sanitized run reference.
See [Gruntwork unlock](https://docs.gruntwork.io/2.0/docs/pipelines/guides/unlock/)
and [OpenTofu force-unlock](https://opentofu.org/docs/cli/commands/force-unlock/).
