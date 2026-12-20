# OpenTofu state encryption delivery

[PR #1882](https://github.com/Stuhlmuller/homelab/pull/1882) centralized
state and saved-plan encryption in `IaC/root.hcl`, removed eleven duplicate
module policies, and closed [#1869](https://github.com/Stuhlmuller/homelab/issues/1869).
Normal and retired units inherit the policy. Existing backend locations, the
KMS key, and persisted key-provider metadata identity were preserved.

The PR records passing encrypted round-trip and plaintext rejection tests,
stack and provider fixtures, formatting, generation, and policy tests.
Authenticated plans and live apply were outside that delivery. Existing
plaintext records require explicit adoption before apply.

See the [state encryption runbook](../../openwiki/guides/state-encryption.md) for
validation, adoption, and rollback.
