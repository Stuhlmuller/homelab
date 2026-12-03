---
type: operation
title: "Validation Gates"
description: "Static, policy, render, secret-scan and live acceptance gates for homelab workloads."
tags: [operations, validation]
sources:
  - id: openwiki-source-3b9a4d642a8fbbac6cbed98b
    resource: repo://.checkov.baseline
  - id: openwiki-source-e82cbcffb5df1a3ee146efb1
    resource: repo://.cordium/runner-pool.json
  - id: openwiki-source-5639384dcb82d59768eb1132
    resource: repo://.github/workflows/harbor-core-images.yml
  - id: openwiki-source-bb8a89652a59628537fcc9b2
    resource: repo://.github/workflows/harbor-mirror.yml
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-f3c1ec74b74e361ea2192c05
    resource: repo://.github/workflows/mastodon-public-dns.yml
  - id: openwiki-source-70a103e770a716ccc6d4024b
    resource: repo://.github/workflows/octelium-private-kubernetes-apply.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-664c834cf8c51093d63fbef4
    resource: repo://.github/workflows/openclaw-enterprise-model-credential.yml
  - id: openwiki-source-02c6601e3ee1ac6a7a26e042
    resource: repo://.github/workflows/openclaw-enterprise-operations.yml
  - id: openwiki-source-f85a2f83ac2451fd051bfc74
    resource: repo://.github/workflows/platform-maintenance.yml
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-7f1128611d8d832ea8e26c38
    resource: repo://.github/workflows/validate.yml
  - id: openwiki-source-55e66a93073b222af31dbd6b
    resource: repo://.talos/patches/nix-builder-seccomp.yaml
  - id: openwiki-source-d776ebf3a4d179a97fb3c239
    resource: repo://builds/harbor-core/build.sh
  - id: openwiki-source-5a4bc495baa769b6a5e9cae2
    resource: repo://builds/harbor-core/csrf-compat_test.go
  - id: openwiki-source-8ab7fab142e4f564e8f17f97
    resource: repo://builds/harbor-core/Dockerfile
  - id: openwiki-source-06f6e19e20cbeda12ce6f3b0
    resource: repo://builds/harbor-core/patches/0003-security-dependencies.patch
  - id: openwiki-source-4809fcf6b821691d424ca089
    resource: repo://builds/harbor-core/registry-test.py
  - id: openwiki-source-ce77d7835e45f7370160e6c6
    resource: repo://builds/harbor-core/signer-test.sh
  - id: openwiki-source-db4fcfb731a7d9f94926969c
    resource: repo://builds/harbor-core/token-trust_test.go
  - id: openwiki-source-cd4f78e3208dc4d64a31699a
    resource: repo://builds/openclaw-enterprise/build-operator.sh
  - id: openwiki-source-d9e93037542f56be8db8a431
    resource: repo://clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json
  - id: openwiki-source-58caddf8069d72479935ea1e
    resource: repo://clusters/homelab/apps/fleet/FREE-ENTRA.md
  - id: openwiki-source-0f74d31324e8c8db68700f72
    resource: repo://clusters/homelab/apps/istio/upgrade-1.28.10.json
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-4fbefc48f7f8bb8df22af69f
    resource: repo://clusters/homelab/apps/nix-builder/deployment.yaml
  - id: openwiki-source-06c51d450592da5906a7761d
    resource: repo://clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json
  - id: openwiki-source-f8f5d3b6cb788d6762c27993
    resource: repo://clusters/homelab/apps/octelium/generated-networkpolicies.json
  - id: openwiki-source-3cae87753a0e502a1e05c1f3
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/backup.sh
  - id: openwiki-source-0937bc5dca6b0bf79ccdb46a
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/rbac.yaml
  - id: openwiki-source-8918085c21c3a103803f7fbe
    resource: repo://clusters/homelab/apps/openclaw-enterprise/profile-input.json
  - id: openwiki-source-436aa6b493bbff8d5c17b3ff
    resource: repo://clusters/homelab/apps/prometheus/renovate-prometheusrules.yaml
  - id: openwiki-source-52536621afbfff1f8abeed59
    resource: repo://clusters/homelab/apps/renovate/config.js
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-54c2f556ce1e78fb3ef2d1df
    resource: repo://clusters/homelab/apps/traefik/certificate.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://clusters/homelab/apps/traefik/CUTOVER.md
  - id: openwiki-source-f7b4195d4d622f91da5cc07b
    resource: repo://clusters/homelab/apps/traefik/funnel.yaml
  - id: openwiki-source-2b75865bb7a2424915c916d3
    resource: repo://clusters/homelab/platform/dns/coredns-deployment.yaml
  - id: openwiki-source-8aef4e7455acf1892a6ac497
    resource: repo://clusters/homelab/platform/dns/coredns-service.yaml
  - id: openwiki-source-45967fd30b5845212c1a62be
    resource: repo://clusters/homelab/platform/image-policy/binding.yaml
  - id: openwiki-source-c14c7585bd2e583682b8b7f7
    resource: repo://clusters/homelab/platform/image-policy/policy.yaml
  - id: openwiki-source-e0d1dba87aa9213350b1234a
    resource: repo://docs/ci-cd.md
  - id: openwiki-source-95ccd2be90fc4c1345dfbda6
    resource: repo://docs/evidence/acer-cordium-capacity-2026-10-17.json
  - id: openwiki-source-2d23b8001d89196fa1eba48a
    resource: repo://docs/evidence/harbor-core-advisory-assessment-2026-10-11.json
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://docs/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://docs/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://docs/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://docs/harbor-image-mirroring.md
  - id: openwiki-source-e6fd9160ab2341143a5d45c8
    resource: repo://docs/image-egress-hardening.md
  - id: openwiki-source-e081ebe342fc946979516883
    resource: repo://docs/nix-builder-seccomp.md
  - id: openwiki-source-1247eded2dab9841fec2a345
    resource: repo://docs/nix-cache.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://docs/openclaw-enterprise-rollout.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://docs/runtime-isolation.md
  - id: openwiki-source-b1ffa4114052aa5dfacab93d
    resource: repo://docs/talos-control-plane-maintenance.md
  - id: openwiki-source-3eda5d2b85501c78fc0ba02d
    resource: repo://flake.nix
  - id: openwiki-source-448b545e6f61d70638ce3d37
    resource: repo://IaC/homelab/us-west-2/apps/istio/stack.hcl
  - id: openwiki-source-249f8996a9ec8263ee227cf0
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise-foundation/stack.hcl
  - id: openwiki-source-1ce4e7c935caaec6b4eb2529
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl
  - id: openwiki-source-bdda46b717c2e2415e19e8f3
    resource: repo://IaC/root.hcl
  - id: openwiki-source-f9b9c190e30dec01f9ffe9c9
    resource: repo://IaC/terragrunt-catalog/modules/entra-owner-mail/main.tf
  - id: openwiki-source-d15d8af567654cd0f94c3158
    resource: repo://IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl
  - id: openwiki-source-a3ec8939cc4b10401bd16cd8
    resource: repo://policy/kubernetes.rego
  - id: openwiki-source-fdad4f74fd023e19134fcc88
    resource: repo://policy/workflows_test.rego
  - id: openwiki-source-8853fb993dc68b93d8f20498
    resource: repo://policy/workflows.rego
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-714484b73b4ba165201cb06d
    resource: repo://scripts/ci/cordium-runner-test.py
  - id: openwiki-source-ebb70c48f85bc6100b070f01
    resource: repo://scripts/ci/deluge-daemon-status-test.py
  - id: openwiki-source-5a9844f09df0d8ff89f969be
    resource: repo://scripts/ci/entra-emergency-global-admin-plan-test.py
  - id: openwiki-source-2891520885ecf43be10fd7b5
    resource: repo://scripts/ci/harbor-core-audit-status.sh
  - id: openwiki-source-c6bd7de8d27299a6b6fb92d3
    resource: repo://scripts/ci/harbor-core-scan-check-test.py
  - id: openwiki-source-6bf00c52458ec78a0c3b6077
    resource: repo://scripts/ci/harbor-core-scan-check.py
  - id: openwiki-source-faf0c71b216725764a045c19
    resource: repo://scripts/ci/harbor-core-source-test.py
  - id: openwiki-source-fb4f4b5b36278b2db27610f2
    resource: repo://scripts/ci/harbor-images-check-test.py
  - id: openwiki-source-987548d3c95bf43aede062de
    resource: repo://scripts/ci/harbor-images-check.py
  - id: openwiki-source-d5f1c32d62a29aa3ee78ec67
    resource: repo://scripts/ci/harbor-native-chainguard-receipt-test.py
  - id: openwiki-source-0e4e3673c8be0ce1ef65beca
    resource: repo://scripts/ci/harbor-publish-test.py
  - id: openwiki-source-d9d387d4c8e269e62340179d
    resource: repo://scripts/ci/harbor-publish.sh
  - id: openwiki-source-f957231327bdd56401fbc4e2
    resource: repo://scripts/ci/image-policy-check.py
  - id: openwiki-source-dce02546543e605cb2ccbb06
    resource: repo://scripts/ci/langfuse-startup-check.sh
  - id: openwiki-source-9572753e0a38126e57fa7042
    resource: repo://scripts/ci/multica-desktop-connect-test.py
  - id: openwiki-source-16c66cdb690dec6706cb1de1
    resource: repo://scripts/ci/n8n-runtime-check.py
  - id: openwiki-source-e2baf610aa52fccbe2535d65
    resource: repo://scripts/ci/network-policy-canary-node-test.py
  - id: openwiki-source-6fc8139a15619bb0b0107205
    resource: repo://scripts/ci/network-policy-cleanup-test.py
  - id: openwiki-source-263c9c13d476aa142f8ebd42
    resource: repo://scripts/ci/network-policy-enforcement-check.py
  - id: openwiki-source-28fa6202184199322ab68bca
    resource: repo://scripts/ci/network-policy-inventory-test.py
  - id: openwiki-source-54e352b5d1969695ce29dabe
    resource: repo://scripts/ci/network-policy-peers-test.py
  - id: openwiki-source-2a039ed5aad5ca72f1f03c9a
    resource: repo://scripts/ci/network-policy-registration-test.py
  - id: openwiki-source-47792446a9e092544c3c1857
    resource: repo://scripts/ci/nix-checks.sh
  - id: openwiki-source-f6fba8ad33526ba318c4d722
    resource: repo://scripts/ci/octelium-api-response-test.py
  - id: openwiki-source-9d1513ec6ffec6dad14a5d87
    resource: repo://scripts/ci/octelium-entra-oidc-test.py
  - id: openwiki-source-94b1fdad9ed1c1d7d6286c4a
    resource: repo://scripts/ci/octelium-plan-policy-test.py
  - id: openwiki-source-a176afce8833edc1068e3844
    resource: repo://scripts/ci/octelium-private-kubernetes-apply-test.py
  - id: openwiki-source-2b445535596913b662665f3c
    resource: repo://scripts/ci/octelium-private-kubernetes-apply.sh
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-4091442a62f62f0adc73ce96
    resource: repo://scripts/ci/openclaw-enterprise-access-test.py
  - id: openwiki-source-d070446e78bc2444fe729dec
    resource: repo://scripts/ci/openclaw-enterprise-active-test.py
  - id: openwiki-source-8047752c8d0bc59d19d7605b
    resource: repo://scripts/ci/openclaw-enterprise-bind-installation-test.py
  - id: openwiki-source-18423e8d68f98d1e991a1691
    resource: repo://scripts/ci/openclaw-enterprise-chart-hooks-test.py
  - id: openwiki-source-d0de55404aabd71445d94e5a
    resource: repo://scripts/ci/openclaw-enterprise-download.py
  - id: openwiki-source-80b544ebc719878ac3f31bac
    resource: repo://scripts/ci/openclaw-enterprise-foundation-test.py
  - id: openwiki-source-97ce7e27aba2d6e5fa8a5c6f
    resource: repo://scripts/ci/openclaw-enterprise-full-sync-test.py
  - id: openwiki-source-8483d28614308625b1073872
    resource: repo://scripts/ci/openclaw-enterprise-full-sync.sh
  - id: openwiki-source-fc079e0e542f990a412aa90f
    resource: repo://scripts/ci/openclaw-enterprise-journal-operator-test.py
  - id: openwiki-source-67b7023614bb46ffd2f06e85
    resource: repo://scripts/ci/openclaw-enterprise-operations-test.py
  - id: openwiki-source-b3bdcadf54edf75020440bdd
    resource: repo://scripts/ci/openclaw-enterprise-operations.sh
  - id: openwiki-source-0f5131d44d4433656e1f24db
    resource: repo://scripts/ci/openclaw-enterprise-operator-image-test.py
  - id: openwiki-source-6514a0140b512caa7259f135
    resource: repo://scripts/ci/openclaw-enterprise-postgres-test.py
  - id: openwiki-source-7d23244901f610ddb0d3ae2a
    resource: repo://scripts/ci/openclaw-enterprise-quiesce-test.py
  - id: openwiki-source-91161c3887f6aa107b3c0d6b
    resource: repo://scripts/ci/openclaw-enterprise-recovery-test.py
  - id: openwiki-source-951ba7ecb3cb1ee7f5c4cb26
    resource: repo://scripts/ci/openclaw-enterprise-registration-test.py
  - id: openwiki-source-38f54948f5bf90d0cb9bddb7
    resource: repo://scripts/ci/openclaw-enterprise-stage.sh
  - id: openwiki-source-86a40ee4669b4b7843917e87
    resource: repo://scripts/ci/openclaw-enterprise-startup-test.py
  - id: openwiki-source-4c0fec174d4f7cf025f2e7f8
    resource: repo://scripts/ci/openclaw-enterprise-test.py
  - id: openwiki-source-b5946e8eb5b294e910c57270
    resource: repo://scripts/ci/platform-maintenance-stage-test.py
  - id: openwiki-source-379810dcab1205ffb941d2cb
    resource: repo://scripts/ci/platform-maintenance-stage.sh
  - id: openwiki-source-719a8f57b80adfae662090ca
    resource: repo://scripts/ci/platform-maintenance-test.py
  - id: openwiki-source-54912e76b9bc176f1d28ff87
    resource: repo://scripts/ci/policy-bot-webhook-test.py
  - id: openwiki-source-5028d06d31a177019a8bf782
    resource: repo://scripts/ci/renovate-alert-check.py
  - id: openwiki-source-b7865f8f7c461f149710edda
    resource: repo://scripts/ci/renovate-cache-recovery-test.mjs
  - id: openwiki-source-039f74d4187431e0344dd883
    resource: repo://scripts/ci/renovate-cache-stats-log-test.mjs
  - id: openwiki-source-9100b7266ad774f6eeda0265
    resource: repo://scripts/ci/renovate-config-test.js
  - id: openwiki-source-7f41167da18dbfa043cfc3ca
    resource: repo://scripts/ci/static-checks.sh
  - id: openwiki-source-1d25596b50032267f565d3f3
    resource: repo://scripts/ci/tailnet-dns-check-test.py
  - id: openwiki-source-a98a02c20ac8079466bdbdb6
    resource: repo://scripts/ci/tailnet-dns-test.py
  - id: openwiki-source-2ec3653fcc5fbc3a0f24c7a1
    resource: repo://scripts/ci/tailscale-access-check-test.py
  - id: openwiki-source-f8287cec4efc309562629516
    resource: repo://scripts/ci/tailscale-access-check.py
  - id: openwiki-source-511191e55632b55651ad4318
    resource: repo://scripts/ci/tailscale-private-dns-test.py
  - id: openwiki-source-bd3e0276a60a943533e8286a
    resource: repo://scripts/ci/talos-harbor-mirror-credential-test.py
  - id: openwiki-source-b5db2a15b5e0f805364647e7
    resource: repo://scripts/ci/talos-harbor-mirrors-test.py
  - id: openwiki-source-c65516e351b2fe2cbdfc5a79
    resource: repo://scripts/ci/talos-nix-builder-seccomp-test.py
  - id: openwiki-source-8564baaf10e1673a998e5188
    resource: repo://scripts/ci/terragrunt-apply.sh
  - id: openwiki-source-181c84b7cc75d240ee7654cc
    resource: repo://scripts/ci/terragrunt-current-main.sh
  - id: openwiki-source-d4c5f4ea43a9c10ac5e00082
    resource: repo://scripts/ci/terragrunt-plan-stage-test.py
  - id: openwiki-source-60b00db0363e7f9e27d7fa7f
    resource: repo://scripts/ci/terragrunt-plan.sh
  - id: openwiki-source-c5bae48eacfc2b48af15ad5a
    resource: repo://scripts/ci/traefik-routes-test.py
  - id: openwiki-source-c78947a32d84fb4e618c32da
    resource: repo://scripts/ci/traefik-runtime-check.py
  - id: openwiki-source-d7eb11085c35d4a03ba4c1a2
    resource: repo://scripts/config/harbor-images.json
  - id: openwiki-source-f9b3281815e3adb0fb2d9b59
    resource: repo://scripts/config/harbor-litellm-images.json
  - id: openwiki-source-d8592edfd3a777f41c6b1623
    resource: repo://scripts/config/harbor-prometheus-images.json
  - id: openwiki-source-85a2ae8a5ccc5550950c86b5
    resource: repo://scripts/config/harbor-renovate-images.json
  - id: openwiki-source-8a05c67bc78632e51f4366db
    resource: repo://scripts/config/harbor-runtime-images.json
  - id: openwiki-source-d2206c7f78c1ec59c3551c13
    resource: repo://scripts/config/openclaw-enterprise.json
  - id: openwiki-source-13711977c9ca794932b4c8ee
    resource: repo://scripts/config/platform-maintenance.json
  - id: openwiki-source-79ade26d1f528d349dc08fed
    resource: repo://scripts/network-policy-canary-node.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-221eda5e9e283a2549066105
    resource: repo://scripts/network-policy-inventory.py
  - id: openwiki-source-4bbfe00c406fec8a213babcb
    resource: repo://scripts/nix-builder.py
  - id: openwiki-source-b4247f9b4622fc86c02f0ce3
    resource: repo://scripts/octelium-api-response.py
  - id: openwiki-source-2eea896f325c470e4979019b
    resource: repo://scripts/openclaw-enterprise.py
  - id: openwiki-source-cdfffc7b29677732b4694b38
    resource: repo://scripts/platform-maintenance.py
  - id: openwiki-source-3a59e2e385041c09f8b021a1
    resource: repo://scripts/policy-bot-webhook.py
  - id: openwiki-source-9e73eddbbea62807ee2ea389
    resource: repo://scripts/tailnet-dns-check.py
  - id: openwiki-source-c5a2a233fdc6138ea6e6bb69
    resource: repo://scripts/tailscale-private-dns-check.py
  - id: openwiki-source-c4ba7c9b8c99ef7f9cfb598b
    resource: repo://scripts/tailscale-private-dns.sh
  - id: openwiki-source-43db0977cfa60875fd0350f6
    resource: repo://scripts/talos-harbor-mirror-credential.py
  - id: openwiki-source-b4d9581a96236cc288a1836f
    resource: repo://scripts/talos-harbor-mirrors.py
  - id: openwiki-source-1c2e8ef619584eb7386e226a
    resource: repo://scripts/talos-nix-builder-seccomp.py
  - id: openwiki-source-aa83e90c74e65ee6187dbbb5
    resource: repo://specs/003-replace-openclaw-enterprise/research.md
  - id: openwiki-source-4f1f492ff2ee386585deee86
    resource: repo://specs/003-replace-openclaw-enterprise/tasks.md
  - id: openwiki-source-2031a4cf1c03de6b7fcceacb
    resource: repo://specs/004-run-renovate-in-cluster/dry-run-parity-receipt.md
  - id: openwiki-source-7bc39840de078c7eb3baf2e5
    resource: repo://specs/004-run-renovate-in-cluster/quickstart.md
  - id: openwiki-source-ec40e0ee801281b6064f8319
    resource: repo://specs/004-run-renovate-in-cluster/reliability-receipt.md
  - id: openwiki-source-a44b67b396abfe9ddff04314
    resource: repo://specs/004-run-renovate-in-cluster/tasks.md
  - id: openwiki-source-111e7fc5206f50a28e4daf9c
    resource: repo://specs/005-retire-public-app-dns/contracts/cutover.md
generated: { by: "codex", at: "2026-10-30T03:10:21.033Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Validation Gates

## Default Gate

The required `repo` check runs
[the tracked-artifact check](../../scripts/ci/tracked-artifacts-check.sh)
before installing tools. It rejects tracked paths matching the repository's
root `.gitignore`, even when someone force-adds them.

Run the smallest validation that proves the change and record unavailable
checks in the PR or final response.

For most infrastructure or GitOps changes, run `nix run .#validate` from the
repository root. Its flake app generates the Terragrunt stack before HCL format
and validation, then runs static checks and Conftest policies with pinned tools.
Docs-only changes can use focused checks; this local gate does not replace live
plans or rollout acceptance. See the [validation runbook](../../docs/validation-runbook.md).

The [pre-commit configuration](../../.pre-commit-config.yaml) gives ShellCheck
the two declared shared helpers explicitly, so their callers remain analyzable
when hooks split files into batches. Source annotations name repository paths;
unrestricted external source following is not enabled. Codespell ignores only
complete JSON `integrity` lines containing SRI hashes. Other JSON text and all
secret and saved-state scans remain checked.

The static wrapper verifies source-bound offline fixture and manifest-policy
Nix outputs, then runs remaining provider, network and security checks fresh.
Fixture calls and source contracts live in `scripts/ci/offline-checks.sh`.
One hosted runner builds the private DNS, n8n recovery, Harbor publication,
and remaining groups concurrently. The offline result requires every group
to pass. The n8n fixtures use the inputs listed in `flake.nix` and publish a
separate signed result for reuse across unrelated changes. CI verifies signed
results from the protected main cache and uses sandboxed builds. Live plans
and runtime acceptance run separately.
See [signed offline validation](../../docs/nix-cache.md).

The offline Nix gate also runs the pinned XERJ release against the Octelium
Enterprise manifest on an authenticated loopback node. It requires a committed
catalog and a searchable result sorted by the dotted upgrade annotation.
It also checks that MCP can query the running node and leaves it stopped
after the operator shuts it down.
See [XERJ reference coding](../../docs/xerj-reference-coding.md) for the
workstation index migration.

The required Codex review status is published on a lightweight GitHub runner.
A new publisher run for the same PR replaces the prior run and reads the
latest PR head and trusted review receipt. See the
[CI/CD security model](../../docs/ci-cd.md#security-model).

For Descheduler changes, run `bash scripts/ci/descheduler-cadence-check.sh`.
The pinned chart must render a 30-minute CronJob with no overlap and a
two-minute deadline to start missed runs. The values source tracks `main`
and defaults to suspended. Only the Terragrunt-owned Application override
can enable the CronJob. The rendered policy preserves PVC, replica count,
system-critical Pod and node-fit guards, with at most one eviction per run.

Before enabling the CronJob, the protected Terragrunt Apply verifies all
three dataplane labels and runs the live-capacity check against fresh node,
Pod, lease, Job and kubelet evidence. The check includes the rendered job
that activation will schedule. It rejects unsettled placements, stale
metrics and insufficient destination headroom. Rolling back the override to
suspended requires no capacity check. After activation, verify two scheduled
cycles without profile errors. Zero evictions is expected when no nodes have
room below the 70% request threshold. The overutilization target is 85%.

On November 2, 2026, revision-bound inspection verified cadence PR #1803:
Argo applied `07672f6d13114a6e695c28339dd99e401c840972`, then compared its
descendant `94cce69604b9dc019f9ae470a767c7a905daaca5` as Synced/Healthy.
Four cycles from the same Pod occurred 30 minutes apart, satisfying #893.
Each cycle also exposed the pre-existing missing-plugin configuration error;
Issue #1805 tracks its source repair and two-cycle functional acceptance.
Do not equate zero evictions or Ready status with successful policy evaluation.

The [Linux builder](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/nix-builder/README.md) uses
`NET_ADMIN` to raise loopback in each private Nix network namespace when
Talos disables user namespaces. That capability also permits Pod networking
changes; reviewed homelab source remains the trust boundary. Keep strict
sandbox/signature checks, Pod RuntimeDefault and the dedicated container
Localhost profile, the 1 GiB reservation/limit,
serial substitutions and original-Pod/attempt-ID cancellation. Fresh node
health, leases, metrics and at least 1.5 GiB measured headroom gate each attempt.
A render or healthy rollout proves neither full-check memory sufficiency nor
signed cache publication; verify actual substitution in fresh CI separately.

The bounded attempt on `af18e0e6` passed private loopback setup but failed at
Nix sandbox `pivot_root` before either offline check ran. No signed outputs
were published; independent inspection found the lock and workspaces gone,
four Ready nodes, and a 1,012 MiB memory peak below the 1 GiB limit without
OOM events. The failure identified the operation, not its enforcement cause.
That attempt release was exhausted before the separately approved profile
recovery below. See the [dated incident](../../docs/nix-cache.md).

The [dedicated builder seccomp profile](../../docs/nix-builder-seccomp.md)
is declared separately from container selection. It preserves the captured
containerd 2.1.4 amd64 builder rules and adds only `pivot_root` while retaining
the deny-by-default action. Stage 1 installs the named profile on the two
eligible workers through `talos-nix-builder-seccomp.py`, after protected merge
and explicit release. The helper requires matching active/persistent configs,
preserves other profiles, rejects configuration/boot drift, validates strictly,
and uses a no-reboot apply with bounded exact profile readback, waiting
for asynchronous controller convergence without repeating apply. Stage 2 may select
Localhost only for the builder container after both node files are verified.
The current manifest declares that container-only selection and retains Pod
RuntimeDefault. Source/render validation proves neither applied OCI rules nor
successful publication. Offline validation
runs nine focused profile tests, including the exact one-syscall baseline
hash, idempotence, conflicting-profile refusal, configuration races and
refusal to remove a profile still selected by a Pod, delayed readback,
wrong content and deadline expiry. Rollback must verify actual file absence;
authentication or transport failures cannot establish deletion. Read the pinned
Talos 1.11.3 host path `/var/lib/kubelet/seccomp/profiles`; Kubernetes selection
stays relative to kubelet as `profiles/<name>`. The initial worker-0 helper
installed the approved file but stopped at a legacy-path readback. Worker-1
installation and all selection/publication were held at that failure. After
the protected path repair, worker 0 was verified read-only and worker 1's first
released helper completed. Both node files matched the reviewed profile with
active/persistent agreement and unchanged boots; the original builder remained
RuntimeDefault at that receipt. Stage 2 still requires exact protected review,
Argo rollout and actual OCI-profile verification. Retain sandboxing,
signatures, the 1 GiB limit and fresh preflight before a separately released
single bounded publication retry; any terminal failure consumes that attempt.

The dated [post-rollout receipt](../../docs/nix-builder-seccomp.md#verified-rollout-publication-headroom-hold)
records exact Argo revision `6dd7b02c`, a Ready replacement Pod and matching
running OCI profile, capabilities, sandbox/signature settings and actual 1 GiB
cgroup limit. At 2026-10-13 05:09 UTC, publication preflight still failed:
the selected worker had 1243.4 MiB measured headroom against the 1536 MiB guard.
No publication command or build attempt had run at that receipt; the newly
approved retry was still unused. Wait for fresh natural headroom and a separate release, or obtain
explicit approval for a concrete protected capacity change. Never lower the
guard, alter other workloads, restart Pods or reclaim host caches ad hoc.
That historical hold did not establish signed publication, warm-CI substitution
or full-check capacity. The later [signed publication and warm CI receipt](../../docs/nix-builder-seccomp.md#signed-publication-and-warm-ci-receipt)
records natural headroom recovery to 1589.9 MiB, fresh full preflight and a
separately released bounded retry on exact main `6dd7b02c`. Both Linux checks
completed, were signed and published, and passed independent fresh-store
signature acceptance plus unknown-key/unsigned rejection. Original-Pod cleanup
passed; peak memory was 905 MiB with no max/OOM/OOM-kill events. Main validation
run `38349343865` attempt 2, repo job `115167993774`, copied both exact published
outputs from the committed release URL without rebuilding either check and
finished successfully with remaining validation fresh. Acceptance applies to
that exact source tree; later tracked docs change the broad fingerprint. The separate fresh plan-only run `38506080728` completed successfully on signed
PR #1277 head `12eaf629`, base `0a442055`. Live plan job `115665635536` and its
policy gate passed fresh API-proxy checks and Terraform planning. Independent
cluster checks found four Ready nodes without pressure and the original builder
Ready with its 1GiB limit; Argo was Synced/Healthy/Succeeded at that base. Those
live checks ran separately from cached offline receipts. Migration apply,
retirement and further cache publication remain held; merging this docs receipt
releases none of them.

Deleted-unit cleanup is limited to deployed units under `IaC/bootstrap` and
`IaC/live`, including removals from the explicit stack. Catalog templates and
`IaC/homelab/us-west-2/operator` are never retired by the workflow. Every saved destroy plan must
pass the same Conftest policy as ordinary plans before production applies it;
protected resource deletion cannot bypass policy through unit removal.
The [shared comparison helper](../../scripts/ci/terragrunt-filter-base.sh)
normalizes automatic pull-request bases to the common ancestor of the fetched
base branch and the checked-out PR merge. A main-only unit added while a PR is
queued must not appear as a retirement in that PR. Missing common ancestry,
including truncated shallow history, fails closed; the workflow fetches full
history. Explicit reproduction bases
and the protected apply's last-successful `APPLY_BASE_SHA` remain exact, so
retirements across multiple unapplied commits are still included. The
[stack regression tests](../../scripts/ci/terragrunt-stack-test.py) exercise
these Git histories without accessing remote state.

Synthetic retirement units reuse the canonical Kubernetes and Helm connection
configuration. Encrypted-state retirement remains gated on the decoder work in
[PR #837](https://github.com/Stuhlmuller/homelab/pull/837).

For most repo changes, start with:

```sh
terragrunt hcl fmt --check
terragrunt hcl validate
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/conftest-policies.sh
git diff --check
```

In CI, `validate` checks whitespace from the event's pull-request base or push
`before` SHA to `HEAD`, using the empty tree for a new-branch push. This checks
changed lines even in the clean checkout.

The static gate's `scripts/ci/terragrunt-stack-test.py` generates sparse and
overridden Applications from the real shared template, checking default
inheritance, list replacement, historical backend keys, changed-unit selection,
Azure credential isolation, and retirement ownership. Catalog fixtures carry
shape only; production defaults belong in `IaC/stack-defaults.hcl`, with app
inputs in `IaC/homelab/us-west-2/apps/<app>/stack.hcl`.
For a stack refactor, also compare every affected generated unit's inputs,
dependencies, backend configuration, provider generation, and module source
against the pre-change revision. HCL validity alone does not prove equivalence.

The static gate runs `scripts/ci/job-alert-recovery-check.py` with the Nix-pinned
promtool against the actual Job recovery rules. Its synthetic histories cover
failure/success ordering, false/unknown condition gauges and transitions to true,
overlap, later failed runs, namespace isolation,
missing metrics, conflicting owners, duplicate recovered and unrecovered
scrapes, target turnover during a pending alert, recreated names, and
the existing 15-minute firing hold after five-minute group detection. The check
also requires the custom rule's
Kustomize registration, the chart-default replacement switch, and matching
15-day retention. Live rollout must leave one healthy `KubeJobFailed` rule;
see [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/prometheus/README.md) for verification and rollback.

The static gate also runs `scripts/ci/memory-overcommit-check.py` against the
repository-owned `KubeMemoryOvercommit` rule. It checks the accepted non-HA
total-capacity threshold, the 10-minute hold, recovery, cluster isolation, and
replacement registration. Live rollout must leave one healthy rule in
`homelab.memory` and no alert while requests fit total allocatable capacity.
See [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/prometheus/README.md#memory-capacity-policy).

Operator-owned AWS bootstrap units require a focused backend-free validation
and an administrator-authenticated plan before apply:

```sh
cd IaC/homelab/us-west-2/operator/github-actions-role-policy
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable init -reconfigure -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable state list
AWS_PROFILE=<administrator-profile> terragrunt --log-disable import \
  'aws_iam_role.github_actions' Github-TF-State
AWS_PROFILE=<administrator-profile> terragrunt --log-disable import \
  'aws_iam_user.external_secrets' external-secrets_aws-ssm-auth
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-operator.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
AWS_PROFILE=<administrator-profile> terragrunt --log-disable plan \
  -out="$plan_dir/plan.out" -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable show -no-color "$plan_dir/plan.out"
AWS_PROFILE=<administrator-profile> terragrunt --log-disable apply -no-color "$plan_dir/plan.out"
```

Run each import only on the first rollout, or during state recovery, when
`state list` does not contain its address: `aws_iam_role.github_actions` or
`aws_iam_user.external_secrets`. Backend-free validation deliberately leaves
the working directory detached from shared state, so the authenticated
`init -reconfigure` must precede every import, production plan, or apply from
that directory.

The GitHub workflow role must not plan or apply `IaC/homelab/us-west-2/operator`; those units own
the permissions that protect the workflow from self-administration.
The operator policy allows only `GetPolicy`, `GetPolicyVersion`, and
`ListPolicyTags` on `homelab-oce-recovery-publisher-boundary` for the CI
application-backup-storage refresh. Its boundary test checks the exact action
and resource set; the workflow cannot install this grant itself.
The same test restricts publisher-role refresh to `GetRole`, `GetRolePolicy`,
`ListRolePolicies`, and `ListAttachedRolePolicies` on the exact
`homelab-oce-recovery-publisher` role, without assumption, pass-role, or writes.
Keep `--no-auto-init` on the backend-free validation and test commands;
otherwise Terragrunt can initialize the real S3 backend before running them.

## Tailscale and Traefik foundation

Offline validation runs `traefik-routes-test.py` and
`install-kubeconfig-test.py`. The first checks the fixed private inventory,
callback/registry boundaries, Fleet setup denial, and the exact four LAN, four
bridge, and four overlay `/32` sources for registry port 9443 in both ingress
policies. Adjacent LAN addresses and ordinary Pod addresses remain outside that
source boundary. It also requires Renovate's dedicated no-token service identity
and canonical Harbor host alias on the registry-only listener, while excluding
the default identity and shared private listener. The second checks tokenless
API-proxy configuration and plan-only dry-run admission. Render the exact
Traefik chart plus Kustomization
and run Conftest on all declared routing resources.

Separately invoke `traefik-runtime-check.py --binary /absolute/path/to/traefik`
with the declared version to exercise the actual proxy on loopback. It downloads
nothing and checks Host/path isolation, encoded path rejection, WebSockets, h2c,
console upstream TLS/SNI, Harbor Authorization preservation, and projected
certificate reload. Test certificate verification bypasses are confined to this
local harness. Neither fixture replaces live ingress acceptance.

Private DNS readiness uses the transport-neutral `octelium-api-response.py`
parser. It checks only the final HTTP/2 response, retains duplicate fields for
rejection, accepts native `+proto` and gRPC-Web trailer frames, and requires one
unambiguous unauthenticated status. Focused tests reject conflicting statuses,
earlier-response confusion, and malformed bodies before DNS can change.

Validate and test the Tailscale provider module, compare the complete live policy,
and import the existing ACL before the private authenticated saved plan. Do not
apply a plan that replaces the existing ACL. After foundation adoption, the
CI key configuration must preserve scoped tags, existing policy and protected
identities. Keep state, tokens and saved plans private. Generation rotation must
replace keys, not merely update a description. Validate provider key tag, expiry
and rotation contracts; real provider planning proves replacement behavior.

For proxy acceptance, verify the controller-owned Kubernetes resource, online
Tailscale device identity, hostname, tag and observed address. Candidate Service
hosts also require exact policy grants, pending-host identity and raw TCP Serve
configuration. Prove actual traffic and wrong-host/withdrawal refusal paths.

Before traffic cutover, verify observed Argo revision and health, certificate
readiness, real mesh application access, Fleet device check-in, native Cordium
execution/reconnection, and an uncached Talos registry pull from every node.
Converge the exact LAN/bridge/overlay source policies before host-only node migration;
a successful mapping or loopback preflight does not prove the node's SNAT path.
Prove callback
admin/root rejection off mesh and actual signed webhook delivery. Run protected
CI plan/apply through the operator API proxy, with a denied real plan-identity
write. Local tests and HTTP health alone do not satisfy these gates.

The retained ambient `octelium-client` is an authenticated principal, so the
private TLS listener temporarily permits its exact service account on 8443.
The focused regression rejects wrong namespace/account identities and callback
or registry ports, and requires the matching exact Pod/namespace NetworkPolicy
selector. Require connector readiness and authenticated native API access after
CoreDNS reconciliation; offline assertions do not prove live authorization.

The Talos helper regression covers full active/persistent resource capture,
additional-document divergence, a normal STATE-only boot with active version 1,
missing persistent after a later active change, duplicate resources, read failure,
and missing active config. Those checks repeat before and after apply while
preserving the node identity, configuration-scope and no-reboot gates.

The private DNS readiness checker accepts AFFiNE HTTP 500, 502, or 503 and
legacy OpenClaw HTTP 500 or 502 only when each reviewed declaration and live
Deployment specify zero replicas and no live replicas remain. Other application
5xx responses fail. These stopped-app exceptions check routing, not runtime
health. Deployed Traefik routes and TLS must match the reviewed checkout.
`--retire-private --check` probes the original 27 migration routes; bare
`--check` also probes the two staged Enterprise routes. Its Agent probe uses an
`agent-<32 hex>.agents.oce.stinkyboi.com` host matching Traefik's router and
rejects an edge 404. Enterprise backend readiness is a separate rollout gate.

The DNS regression includes a dual-address peer whose LoadBalancer Service
publishes only IPv4: it must produce A records and no AAAA. Probe each published
address, never synthesize application endpoints from the peer's other family.
PolicyBot's safe GET probe requires hook HTTP 404 with one valid 20-character
backend `X-Request-ID`, and root HTTP 404 without that header. Tests reject wrong
statuses, missing/malformed/duplicate IDs and a root forwarded to the backend.
This proves routing only; fresh successful signed GitHub delivery proves the
callback path after cutover. No webhook POST or redelivery is part of preflight.
Keep raw CI auth keys out of arguments, temporary files and public logs.
Credential-bearing command failures require private output handling.

Phase 2a removes the public DNS restoration workflow and helper, changes internal
CoreDNS routing, and advertises n8n's Funnel URL. Confirm Funnel readiness before
n8n rolls out because it can register hooks on startup. External DNS execution,
Mac hosts migration, old-TTL expiry and normal canonical DNS/API verification
remain ordered steps; callback receipts require fresh natural deliveries. Old
CI and native operator transport stay until their later acceptance stage.

The current Flannel CNI does not enforce NetworkPolicy. Do not count those
manifests as isolation evidence; validate Tailscale ACLs, Istio authorization,
listener path boundaries and application authentication through their real paths.
The offline peer regression checks Cloudflared origins and gateway selectors,
Harbor monitoring peers, Harbor and Mastodon gateway peers, and Mastodon's
ambient HBONE TCP/15008 allowance. It cannot prove traffic through an
enforcing dataplane; require the isolated canary before activation.
See [ingress](../runbooks/tailnet-ingress.md) and the
[provider runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/IaC/terragrunt-catalog/modules/tailscale-access/README.md).

The offline static gate renders all nine DNS egress policies and requires their
TCP/UDP port 53 peers to select only `kube-system` Pods labeled
`k8s-app=kube-dns`. It also checks that the `kube-dns` Service selector and
CoreDNS Deployment Pod selector contain exactly that label. These source checks
do not qualify DNS traffic on the isolated enforcement canary.

The read-only [NetworkPolicy inventory](../../scripts/network-policy-inventory.py)
compares normalized ingress and egress rules with rendered source and hashes
both directions for private review. `--fail-on-findings` flags live-only,
drifted, and source-only ingress policies as well as egress policies. Refresh
older private review hashes before relying on them. The check cannot supply
missing generator renders or prove live enforcement. Mixed Ingress/Egress
policies use direction-neutral `unowned-policy`, `drifted-policy`, or
`source-only-policy` findings; single-direction names keep ingress or egress.
Drift labels consider both live and rendered policy types, so a transition
between single-direction and mixed also uses `drifted-policy`. Omitted or empty
`policyTypes` defaults to Ingress and adds Egress only when `egress` has rules;
an empty `egress` field alone does not add Egress.
Pods that request Multus secondary networks require interface-specific
qualification even when their primary-network policy denies all egress.

The read-only [Octelium Service inventory](../../scripts/network-policy-octelium-service-inventory.py)
joins complete namespace Service, Pod, and EndpointSlice snapshots to the 25
source-declared emergency Deployments. Offline fixtures cover stale Service
UID ownership, false Ready endpoints, selector drift, and fallback loss. Its
sanitized output stays `admission: unproven` without a reviewed exact
54-Service baseline, direct-path probes, and protected CI checks.

The [Cordium expected-spec fixture](../../clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json)
binds three complete policy shapes to pinned `v0.12.7` constructors. The
[Octelium fixture](../../clusters/homelab/apps/octelium/generated-networkpolicies.json)
adds four Genesis policies from pinned `v0.35.0` constructors. The
[Octelium Enterprise fixture](../../clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json)
binds the remaining ten policies. Inventory tests compare all 17 complete
expected specs. This is source review, not a pinned generator-binary render
or live traffic result.
The pinned `ws-main` and `svc-upstream` constructors admit public IPv4 and
IPv6 on all ports without a public-egress input. Additive NetworkPolicies
cannot narrow those rules. Patch the owning generators upstream or build
reviewed forks, publish and pin corrected images, refresh fixtures from actual
generator renders, then qualify required destinations and private-range denial
on an isolated canary before enforcement. See the
[policy review](../../docs/evidence/openclaw-enterprise-policy-review.json).

The `network-policy` job in [validate](../../.github/workflows/validate.yml)
runs a 30-minute disposable dual-stack Kind
[enforcement check](../../scripts/ci/network-policy-enforcement-check.py) on
pull requests and `main` pushes. It checks unrestricted baseline traffic,
NRI registration, denied startup connections, allowed Service and DNS traffic,
established-connection revocation, and denial while the worker enforcer process
is paused without cleanup. This retained NRI fixture is separate from the
staged, dormant firewall-only kube-router path. A passing fixture does not
qualify the kube-router canary, establish production Flannel enforcement, or
approve a worker rollout.

The `image-policy` job in the same workflow runs a disposable Kind admission
check. It verifies that the shipped `Warn, Audit` binding admits public images
with warnings across regular, init, and ephemeral containers, then separately
tests an isolated temporary `Deny` binding. The temporary binding is fixture
only. Live audit inventory and authenticated Harbor/node-pull proof remain
required before a reviewed production `Deny` change.

The earlier ingress cutover utilities have focused static tests for DNS ownership,
Mac credential/profile preservation, bounded same-profile reconnect and carrier
rollback, non-executing webhook
preflights, and fresh delivery receipts. The current resolver handoff uses the
observed `tailnet-dns` Service IP, direct UDP/TCP checks, owner restricted
nameserver setting, and then normal client DNS and HTTPS acceptance. The
[staged cutover](../../clusters/homelab/apps/traefik/CUTOVER.md) retains old access
until replacement acceptance.

### Tailnet DNS resolver handoff

`static-checks.sh` runs the full pinned Helm render and route/annotation parity
gate in `tailnet-dns-test.py`; `offline-checks.sh` runs its declaration and
read-only handoff fixtures. The static gate and isolated runtime fixture render
the reviewed upstream release package from the checkout after verifying its
SHA-256 against the Harbor chart catalog. The protected Helm chart publisher
verifies the same hash with a separate authenticated Harbor reader pull. The
static gate checks the resource contract and withholds raw Helm errors. Route additions, renames and
removals must retain parity with the resolver allowlist. The one-time initial
inventory mode has been removed after the completed cutover. The fixed
`image_scope=dns` Harbor
publisher selects only the pinned k8s_gateway image; catalog and publisher
fixtures reject missing, extra, or changed scope entries before credentials.
Protected DNS mirror run `39161113974` passed at `main` `5558f8c1` with
unchanged digest and complete authenticated Harbor pull. This scoped receipt
does not prove live resolver health.

After Argo reports `tailnet-dns` Synced/Healthy, verify its observed Service IP
and online proxy identity. Probe current approved A/AAAA names over UDP and TCP,
including a concrete Cordium wildcard child. Compare public apex MX/TXT and an
unrelated public name. Direct queries establish resolver reachability; ordinary
client resolution also requires the correct tailnet nameserver configuration.

### Public app subdomain retirement

The [feature 005 cutover](../../specs/005-retire-public-app-dns/quickstart.md)
is a separate live gate. Its public deletion set is the 26 approved non-apex
app subdomains from the fixed first 27 migration names. Private DNS checks
cover all 29 current names; retirement HTTPS checks cover the original 27 routes.
Run the focused retirement fixtures and fresh checks from reviewed `main`.
Record a per-name off-tailnet decision, the exact Cloudflare record baseline,
and the previous maximum TTL in private evidence. A 27-name public-retirement
template is invalid.

Before the first DELETE, inspect the complete paginated public-zone
A/AAAA/CNAME/NS inventory. The helper blocks relevant child NS delegation and
covering wildcard NS delegation such as `*.stinkyboi.com`, plus any out-of-set
covering wildcard A/AAAA/CNAME; it does not traverse child zones.
It checks Cloudflare authoritative answers for all 26 names and a concrete
Cordium wildcard child. An unexplained answer, drift, or incomplete evidence
blocks execution. A full-field target reread after the zone scan blocks changed
content, proxy status, or TTL before the first DELETE. Preserve the public apex
A/MX/TXT and any CAA, the zone, four legacy endpoint names, and unrelated
public services. Confirm Cloudflare delegation, Ready DNS-01 ExternalSecret and
ClusterIssuer, matching solver/Secret references, and Ready application
Certificates before deletion and after the old TTL.

After the old TTL, require no public A/AAAA/CNAME answers for the 26 names and
Cordium child from authoritative and recursive resolvers. Recheck ordinary
tailnet client answers and HTTPS routes. The fail-closed check applies to the
retired subdomains; the apex keeps its public A answer. Resolver recovery
restores private DNS without republishing app records.

The CI boundary helper is
`scripts/ci/tailscale-access-check.py`. Its `plan` mode verifies the impersonated
tag, permits an empty server-side dry-run patch and requires the identical real
empty patch to receive the specific admission denial. Its `apply` mode verifies
the protected tag's administration permission without changing resources.

## Entra owner conversion and Octelium identity checks

The staged `homelab-ci-plan` policy has offline fixtures for reads, dry-run
writes, live-write denial, and subresource denial. These source checks do not
prove live Octelium enforcement or issue a plan credential.

Offline validation runs `scripts/ci/octelium-entra-oidc-test.py` against mocked
native APIs to retain the immutable owner `oid` and disabled email fallback.
The historical mail-only Graph PATCH is retired: the owner-mail Terraform unit
uses `removed { destroy = false }` and any saved plan must forget only that
state address. No alias-release or additional mail write is accepted.

The one-off owner-conversion helper and fixture have been removed. The
recovery-admin plan test still keeps its unit disabled by default and rejects
unrelated provider actions. Immutable-ID OIDC checks remain active; cleanup
does not resolve the federated owner target or establish a successful login.
See the [provider contract](../../docs/entra-terraform-provider.md) and
[Fleet runbook](../../clusters/homelab/apps/fleet/FREE-ENTRA.md).

## GitHub Workflow Checks

Repository PR workflows run across base branches and run again when a PR
is retargeted. Existing path filters still apply. GitHub Actions environments
control branch eligibility for deploys, status publishers, and releases. The
`homelab-production` and `release` environments allow only the exact `main`
branch. See [GitHub configuration](../../docs/ci-cd.md#github-configuration).

When a newer update triggers the same PR check workflow, GitHub cancels its
older queued or running run. Terragrunt and Release are exempt.
See [superseded pull request runs](../../docs/ci-cd.md#superseded-pull-request-runs).

Static validation creates a private temporary Terragrunt download directory
outside the checkout and removes it on exit. The cache location is inherited by
child fixtures; it does not change infrastructure inputs. The artifact scanner
still rejects saved plan/state files in ignored checkout paths. See the
[validation runbook](../../docs/validation-runbook.md).

The required `validate / repo` job verifies signed offline Nix outputs on
every PR and push. The credentialed Terragrunt plan runs only on same-repository
PRs targeting `main`. The repository job also runs static
policy and security checks on PRs, including forks and changes that do not
need a live plan. Bazel can reuse offline check results from the trusted
writer to the [Homelab Bazel cache](../../docs/bazel-cache.md). On a miss, Nix
uses the signed release cache or builds the check locally.

A September 26 protected squash was blocked by an unsigned ancestor despite a
verified tip. Check GitHub's verification for every PR-introduced commit.
Authorized signed-history repair must preserve a backup ref and exact content,
use `--force-with-lease=<ref>:<expected-old-head>`, then rerun exact-head CI and
obtain fresh approval; never bypass protection. See
[GitHub's signed-commit rule](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-signed-commits).

Cordium identity retirement requires removing both `cordium-check.yml` and
`cordium-login-denial.yml` in the reviewed retirement commit. The offline
retirement check rejects either remaining dispatch before any client access.

Workflow changes are covered by `scripts/ci/conftest-policies.sh` and
`policy/workflows.rego`. External `uses:` references must be pinned to a full
40-character commit SHA; keep an optional trailing version comment when it helps
reviewers map the immutable pin back to the upstream release tag.

The [Codex code review publisher](../../.github/workflows/codex-review-gate.yml)
checks the GitHub App's summary against the current head SHA of a PR into
`main`. Only a completed code review with zero findings passes. The
[fixtures](../../scripts/ci/codex-review-gate-test.py) reject stale, incomplete,
and spoofed reviews. See [the CI runbook](../../docs/ci-cd.md#security-model)
for rechecks and ruleset ownership.

### Chainguard Actions

GitHub workflows pin their Chainguard Actions references by full commit SHA.
Checkout, artifact publication, Nix installation, AWS credential setup, CodeQL,
and linting retain explicit reviewed versions. Semantic-release uses the
flake-pinned Node/npm runtime and integrity-locked root `package-lock.json`.
The serialized publisher runs on pushes to `main` and receives the release
token. The [release contract](../../docs/ci-cd.md#release-publication)
includes a disposable Git-remote test for preview, intervening commits, and idempotence.

This uses hardened **actions**, not replacement runner images. Super-Linter's
[hardened manifest](https://github.com/chainguard-actions/super-linter-super-linter/blob/bf49e660c836f9c76777ae48293f937565e314d7/action.yml)
still runs the upstream GHCR container, pinned by digest. Other
actions use JavaScript or composite steps. Ubuntu hosted runners and Nix-managed
tools remain; application images built or inspected by CI are separate workload
contracts. `terragrunt-apply-request.yml` has no external actions to replace.

`nix-community/cache-nix-action` remains pinned upstream: no corresponding
Chainguard repository was available at the recorded review. Recheck the catalog
before replacing it; do not remove caching or substitute a different cache
implementation merely to change the publisher.

Before enabling CI, confirm the repository owner's Chainguard Actions entitlement;
its status has not been verified locally. GitHub's repository policy was checked:
Actions are enabled, all publishers are allowed, and SHA pinning is required.
See the
[vendor prerequisites](https://edu.chainguard.dev/chainguard/actions/overview/).
The selected Nix action includes vendor usage telemetry;
the Nix action sends repository/action identity and uses an audience-specific
OIDC token when the job already permits it. No new credentials or permissions
are added. Review each pinned `source.json`, `action.yml`, and `HARDENING.md`
when updating these dependencies.

Keep the artifact-upload prohibition effective for both upstream and Chainguard
names in `policy/workflows.rego`. Refresh the exact workflow security hashes only
after reviewing the full definitions. Validate with `actionlint`,
`conftest verify --policy policy`, workflow policy evaluation, and the static
gate. GitHub execution remains the integration check; rollback restores the
previous action references and their matching workflow security hashes.

### Workflow security contracts

The pull-request `Terragrunt Gate` is an always-present aggregate. Its
unprivileged scope job runs for every PR and owns live-scope detection. Only a
trusted same-repository PR whose diff contains a declared live input may enter
the `homelab-plan` environment; forks and other changes must leave the live job
skipped. An unreadable base diff fails scope detection before it can emit a
successful skip decision. The offline fixture exercises this failure. The
aggregate uses `ubuntu-slim` to check scope detection and the expected live
plan result. It logs the reason for a skipped live plan. Keep the
exact workflow contract asserted in `scripts/ci/static-checks.sh`.
That assertion pins the normalized live-scope and aggregate-gate bodies by
SHA-256 and pins each credentialed job as normalized JSON, so comments, dead
code, or added post-authentication steps cannot satisfy the check. Its closed
inventory rejects new environment-, secret-, token-, or write-permission jobs
until their complete job definition is reviewed and hashed. Conftest also
rejects direct live `kubectl`, `talosctl`, AWS, Terragrunt, OpenTofu, Terraform,
or non-rendering Helm output and any command after the private-log wrapper;
credentials stay scoped to the one live step.

The `validate` runtime checks for image admission, network enforcement, and
Harbor Core run on pushes. In PRs,
[`validate-runtime-scope.sh`](../../scripts/ci/validate-runtime-scope.sh) checks
the exact event diff, including removed paths, for each check's inputs. If the
shallow checkout lacks the event base commit, the script fetches that commit.
An unavailable diff runs the full runtime suite.

The `validate` repository and runtime jobs share a GitHub Actions Nix store
cache keyed by runner OS, architecture, and the two flake files. The cache
publisher runs after successful repository validation in the main-only
`homelab-production` environment. Check the `Publish Nix Store Cache On Miss`
or `Restore Nix Store Cache` step on a later run with the same key to verify
reuse. Revert the cache steps and their matching workflow
hash to roll back.
See [cache trust and freshness](../../docs/nix-cache.md#ci-trust-and-freshness).

The Platform Maintenance Conftest rule accepts only `workflow_dispatch` and binds
the explicit empty permissions map, fixed inputs and endpoint, both jobs'
commands, pinned actions, job settings and private credential mapping. Regression
fixtures reject an added `workflow_call` trigger and a missing permissions key
paired with a custom shell; either could bypass the reviewed manual workflow
boundary. A shared rule also rejects workflow and job run defaults or extra
environment, step shell and working-directory overrides, and `BASH_ENV` or
`ENV` on any step. The repository also hashes the credentialed workflow and
inventories both jobs. Private recovery and capacity receipts gate live
activation. The read-only `cilium-route-preflight` stage can run before
activation using the protected Kubernetes and Talos connections. Dispatch
Platform Maintenance from `main` with `stage=cilium-route-preflight` and its
current commit as `expected_sha`. The source gate can reuse successful
offline Nix checks from the trusted `validate.yml` main-push workflow, bound
to the same SHA and run attempt. It runs offline checks locally if evidence
is missing or mismatched, and runs the remaining static checks and stage
fixtures in either case. A standard targeted Argo CD Application apply uses
the same offline receipt and fallback. Full, retirement, existing-Application
reconciliation, state repair, and backup storage applies run the full static
suite. All modes run the remaining static checks and current-main guards.
The cache signature test builds its own
input-addressed fixture on the current runner. Preflight requires the
Cilium DaemonSet to be absent
and checks the proposed Cilium pool against Kubernetes Pod and Service CIDRs
and the four reviewed Talos nodes' routes. The encrypted, versioned
`openclaw-enterprise/platform/<sha>/<run>/cilium-route-preflight-<attempt>.json`
receipt records which credential check, transport setup, inventory read, or
route comparison failed. A route comparison records any overlapping prefix.
A failed Talos route read records the reviewed node name and a fixed failure
category, such as certificate validity or timeout. The receipt omits raw transport output. A successful result requires the
checksum-verified receipt.

For the Cilium route inventory the runner also verifies that the online
`homelab-exit-node` is the sole active subnet router and owns only
`10.1.0.0/24`. It pings that peer through Tailscale, accepts the advertised
subnet, and checks the kernel route to both Octelium gateway workers before
opening the authenticated Octelium CLIENT tunnel. The protected receipt
distinguishes subnet peer selection, subnet reachability, and the Talos RPC.
A rejected peer selection records counts and fixed identity and route checks
from the runner's snapshot. These diagnostics contain counts and booleans.

The protected catalog job and Talos transport stages use the existing
production Tailscale CI identity to reach the private Octelium API. The
enrollment helper checks the expected tag and rejects public DNS answers
before either job authenticates to Octelium. Cleanup runs after failure too.

If the dedicated Talos transport is absent, use the
[private catalog workflow](../../docs/ci-cd.md#private-cluster-access-catalog-rollout)
and its fixed reconciliation exit codes to diagnose the prerequisite without
publishing raw output. Then use the documented Talos credential helper before
retrying the protected route check.

After Cilium coexistence is Synced and Healthy, use Platform Maintenance
`stage=cilium-evacuate-worker` on current `main` to evacuate `zimaboard-2`.
Verify healthy Cilium, Envoy, Flannel, and Multus rollouts and confirm AdGuard
and Harbor core are Ready on surviving nodes. The stage runs a server-side
drain dry run, rechecks Harbor before eviction, and verifies that Harbor core
remains Ready after the drain. It leaves the worker cordoned and drained.
Verify authenticated registry pulls and tailnet DNS before the separate cutover.
If evacuation fails, confirm the worker's cordon and eviction state. Keep
cutover paused and review a protected scheduling recovery before retrying.

The Enterprise Startup Candidate and Enterprise Operations Conftest rules also
require `workflow_dispatch` as their sole event and use the same run-setting
guard. Regression fixtures reject a reusable `workflow_call` trigger, shell or
working-directory overrides, and shell-prelude environment variables. The
credentialed legacy operation has an exact eight-variable environment map. These
are source checks, not evidence that either workflow has run.

The live-plan diagnostic exception checks the classifier's SHA-256 before it
reads private output. It reports only a fixed stage label and error hint.
Protected apply reports the command's exit status and discards both output
streams. Saved plans and credentials remain private.

On September 26, PR #970 head `a51a820d` against base `ad91327d` passed the local
declared read-only plan: bootstrap, all 39 app registrations, and plan policies;
AzureAD was skipped without local credentials. Protected CI run `36272981407`
failed at the app stage. Its cause remains unknown; the fixed hints improve the
next failure report without changing plan behavior or proving a CI fix. Local
operator credentials, transport, and provider cache differ from CI.

On October 7, 2026 UTC, PR #1219's live plan failed at the application stage.
A private reproduction identified Harbor's Kubernetes provider `spec.sources`
tuple reconciliation as the sole application failure. Stored, desired, and live
source counts were all three; the resource was not tainted, so the existing
untaint path is inapplicable. The operator-stack addition selects all application
plans and exposed this blocker. The subsequent protected plan
[37580800923](https://github.com/Stuhlmuller/homelab/actions/runs/37580800923)
passed on `861fb9d7` against `427b01ad`, including the aggregate gate, without
a Harbor repair by this investigation. Keep the required gate intact; if the
error recurs, follow the [recorded recovery finding](../../docs/ci-cd.md#harbor-provider-plan-blocker-observed-october-7-2026-utc).
The separate reviewed owner operator plan later applied, with fresh owner
Octelium sessions verified before and after the mail change. The old SMTP alias
remained secondary, so the pilot rename was not retried. This operator execution
does not satisfy or bypass the protected CI plan gate; see the
[dated migration outcome](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#owner-address-migration-alias-release-blocked).

The Tunnel DNS workflow is also bound to an explicit reviewed main SHA and
included in that closed credentialed-workflow inventory. It uses only the
existing production AWS role and Cloudflare rule-removal secret, with private
API output withheld. Validate its full definition before updating the hash.

The `NOFX Registry Credential` workflow uses the same reviewed-main and protected
environment boundaries. Its AWS session can update only the dedicated NOFX
registry parameter after validating the PAT's owner, exact `read:packages`
scope, and both pinned image pulls. The static gate runs offline failure and
secret-handling tests for its helper; the runtime gate validates the dedicated
ExternalSecret and requires pull-secret references only with the private
maintained images. See [private-image bootstrap](../../docs/nofx-private-images.md).

The local secret hook rejects common plan/state filenames and inspects ZIP
members or JSON structure for OpenTofu plan/state signatures, including staged
blobs whose working-tree file was removed.

The local Checkov hook scans the full `clusters` directory for Kubernetes YAML
changes. A changed-files-only scan omits unchanged NetworkPolicies and can
incorrectly fail `CKV2_K8S_6` for a Deployment. Other files retain the diff scan;
the dedicated secrets hook still scans every changed file with the upstream
`--enable-secret-scan-all-files` entry and required `-f` argument. Do not override
that argument with `-v`, which prints Checkov's version instead of scanning.
The file-based secrets hook skips an empty selection, including conflict-free
merges, because `-f` requires at least one filename.

Do not require a new Actions context in ruleset `14700233` before the workflow
that emits it is merged. First observe `Terragrunt Gate` on a no-live-plan PR, a
trusted live-plan PR, and a fork; then add only that context while preserving
the existing required checks and verify a fresh no-live-plan PR does not
deadlock.

The CodeQL workflow in `.github/workflows/codeql.yml` runs on pushes
and pull requests targeting `main` and on its weekly schedule. It has one
buildless `actions` analysis job because this repository has no compiled
application source. Treat it as CI/CD security automation: workflow edits
should pass the static policy gate locally before relying on GitHub's code
scanning result.
The Chainguard CodeQL action v4.38.2 pin (`05a2b18f97905888db8f883471cc925f1a97a01c`)
is recorded in the exact normalized workflow security hash. Updating action
revisions requires reviewing that workflow and refreshing its hash alongside
the pin; the credentialed-job inventory and permission checks still apply.

For docs-only or wiki-only changes, run the OpenWiki navigation check plus
focused Markdown and whitespace checks when the infrastructure graph is untouched:

```sh
git diff --check -- AGENTS.md ONBOARDING.md openwiki .agents/skills
rg -n \
  "password|token|secret|api[_-]?key|PRIVATE KEY|BEGIN CERTIFICATE|kubeconfig" \
  openwiki .agents/skills
```

## Kubernetes Source Checks

`scripts/ci/langfuse-valkey-recovery-test.py` checks stopped-writer guards,
backup integrity and candidate-only AOF repair. Its optional `--checker` runs
a synthetic corrupt tail through the matching Valkey 8.0.11 executable.
The [capture runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#valkey-offline-capture-and-candidate-inspection)
requires offline live guards, off-NAS hashes and measured loss before requesting
live replacement; fixture success alone is not production recovery.

AI routing requires both the source gates and per-caller live evidence in
[AI observability](../architecture/ai-observability.md).
`scripts/ci/n8n-runtime-check.py` checks that startup has only the PostgreSQL
readiness init container, no workflow Job, and an authorized n8n-to-LiteLLM
route. The old one-time workflow conversion overlays and their synthetic
migration fixtures have been removed. Runtime checks do not prove live workflow
execution or signed callback acceptance.
On 2026-10-31, read-only GitHub API inspection found `repository_hooks`
absent from both the n8n App registration and its organization installation.
GitHub requires repository `Webhooks: write` to create a hook, and an installed
App's added repository permission takes effect only after account approval
([webhook permission](https://docs.github.com/en/rest/repos/webhooks#create-a-repository-webhook),
[App permission approval](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)).
Migration activation remains blocked until the registration and installation
both show the permission and a fresh signed delivery passes.
The [n8n callback helper](../../scripts/n8n-github-webhooks.py) now has a
read-only `--verify-signed-trigger --activated-after ACTIVATION_UTC` gate for
after a separately approved activation and restart. Record the UTC boundary
immediately before activation. The gate discovers one exact active JSON/TLS
native hook, reads back a masked signing secret, and requires the latest pull
request delivery after both that boundary and the hook's `updated_at` to have
a SHA-256 signature header and 2xx response. It confirms the old hook's
Funnel path retains Traefik's plain-text 404 under safe OPTIONS. It sends no
webhook and does not prove HMAC validation or workflow execution; verify a real
workflow run separately before retiring the old unsigned hook. Run
`python3 -I scripts/ci/n8n-github-webhooks-test.py` for the source fixture.
The inactive [n8n maintenance fence](../../clusters/homelab/apps/n8n/maintenance-fence.values.yaml)
has a [pinned chart render gate](../../scripts/ci/n8n-maintenance-fence-check.sh):
the active values render one Deployment replica and the fence overlay renders
zero, with no migration Job in either render. Its
[workload runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/n8n/README.md#inactive-paired-backup-maintenance-fence)
requires exact Argo revision, zero-writer, and PostgreSQL readiness checks
before a paired capture; source rendering alone is not a live backup.
The [AFFiNE checkpoint](../../docs/affine-checkpoint.md) checks the stopped writer,
three PVC/PV bindings and restored workspace blobs. CI exercises negative cases
for a live writer, jobs, writable reader mounts, unsafe archives and missing blobs.

The staged [paired checkpoint workflow](../../.github/workflows/n8n-paired-checkpoint.yml)
is manual and exact-main. It pins the capture script, restore helper,
excluded reader Job, and deny-all policy by SHA-256 before AWS or Octelium
access. Read-only GitHub API inspection on 2026-10-31 found
`homelab-production` has a branch policy but no required reviewer; a live
dispatch needs explicit operator approval before starting. The offline
`n8n-paired-checkpoint-test.py` checks stale-main, UID, permission, and
zero-writer failures before Job creation, committed creates with lost responses,
foreign ownership refusal, bounded stream and control-plane timeouts, lingering
reader Pods that keep the deny-all policy, cleanup failure without a success
receipt, partial expected output followed by a failed GitHub, AWS,
Kubernetes, PostgreSQL, or S3 command, and restore checks under the `n8n`
database role;
`n8n-pvc-restore-check-test.py`
checks safe extraction and persisted-key validation without logging a key.
Before removing a reader policy, the cleanup gate requires a complete empty
Kubernetes PodList with a server resource version for the run's owner label.
`n8n-paired-residual-cleanup-test.py` checks the separate source-owned recovery
path: stale main or fence, foreign UID/owner/spec, failed Job deletion, and a
remaining reader Pod must prevent deny-all policy removal. It does not run
against the cluster during source validation.
Only a live success receipt binding both exact S3 object versions and an
isolated restore qualifies for migration activation.
`scripts/ci/litellm-runtime-hardening-check.py` lints and renders the declared
LiteLLM chart with anonymous registry access. It verifies the tokenless
ServiceAccount, RuntimeDefault seccomp, disabled privilege escalation and
capability drop, including negative-control fixtures. Static CI runs it before
delivery; it does not prove native database startup or active caller behavior.
Issue #844 still requires live Pod checks and its 24-hour acceptance window;
nonroot/read-only-root controls need a separate current-image rehearsal.
`scripts/ci/litellm-native-auth-test.py` runs with the pinned attribution-test
dependencies and exercises native key lookup, blocking/deletion, model and
route restrictions against an in-memory store. It does not prove database
import, UI revocation or cache invalidation in production.
`scripts/ci/litellm-native-database-test.py` runs pinned native migrations in
disposable PostgreSQL as a nonsuperuser owner, then tests concurrent atomic
import, collision rollback, private file-backed config and persistence of key
blocks/deletions across repeat startup. The attribution gate now invokes its
previously uncalled streaming fixture with native auth and isolated SDK caches.
`scripts/ci/langfuse-staging-check.py` preserves current runtime secret/provider
contracts and verifies that the incomplete activation hook/template is absent.
It must pass again after overlapping caller changes. The separate activation
PR must replace that invariant with production-matched SDK checks: native
startup, pre-auth admission, success/failure credential redaction, streaming
and exact usage. Include the real authentication-failure logging path; a
pre-call-hook-only fixture misses dynamic callback extraction. Confirm actual
Langfuse generations after rollout; a Ready Secret may still contain a provider
placeholder and direct Astra recovery is outside gateway-only accounting.
The [Langfuse capture fixture](../../scripts/ci/langfuse-postgres-checkpoint-test.py)
checks protected CI capture and local upload-only mode, including source UID,
exact-main, S3 readback and no verified receipt on local capture. The separate
[object restore fixture](../../scripts/ci/langfuse-postgres-object-restore-test.py)
rejects wrong key, version, digest, UID metadata and advanced main before a
networkless Docker restore or final receipt. These mocked results do not
replace the live exact-version restore receipt before moving PostgreSQL.

Use the renderer that matches the changed source:

```sh
kubectl kustomize clusters/homelab/apps/<app>
kubectl kustomize clusters/homelab/platform/<service>
helm template <release> <chart> -f clusters/homelab/apps/<app>/values.yaml
kubectl diff --server-side -k clusters/homelab/apps/<app>
```

For image automation changes, render the retirement source, validate Renovate,
and confirm no image bypasses digest policy:

```sh
npx --yes --package renovate renovate-config-validator renovate.json
nix develop --command bash scripts/ci/static-checks.sh
```

For `platform-dns` changes, render the overlay and compare upstream answers
before rollout. After Argo CD syncs, verify CoreDNS contains the intended
resolvers and a workload pod receives a public answer rather than a sinkhole:

```sh
kubectl kustomize clusters/homelab/platform/dns
dig +short A iptorrents.com @1.1.1.1
kubectl -n kube-system get configmap coredns -o yaml
kubectl -n media exec deployment/prowlarr -c app -- getent ahostsv4 iptorrents.com
```

### Multica Argo project boundary

Multica uses `homelab-workloads`, whose cluster-resource allowlist is empty.
The repository-owned overlay renders only resources in `ai`; LiteLLM owns
that namespace. The project admits the exact Multica chart repository rather
than a registry wildcard. The current live Argo resource tree also lists only
`ai` resources. Offline checks validate the overlay and project; the hosted
static gate anonymously pulls the pinned OCI chart, verifies its reviewed
package SHA-256, and rejects rendered cluster-scoped objects. Before applying
the project change, verify that its source has synced and the protected plan
contains only the reviewed Application project update. After apply, require
Multica Synced/Healthy; any new chart cluster object must fail under the empty
cluster-resource allowlist.

## Dormant Octelium resource-store capture

`scripts/ci/octelium-rscstore-capture-test.py` exercises exact PVC/PV identity,
the unpaginated namespaced PodList guard, all-node kubelet desired/CRI and
Talos container inventories, fresh kubelet leases, stable boot IDs, zero other
PVC mounts, the read-only inspector's exact kubelet UID/full container ID and
single Talos sandbox/container matching its 12-hex ID prefix, three matching
archive hashes, complete tar members, publisher
allowlisting, and isolated extraction. Run it with the existing application
backup fixtures and render the active app. The active render must still show
one `octeliumee-rscstore` replica, the inspector Pod, and its exact-label
NetworkPolicy. The fence component renders only when added to the app
Kustomization. See the [capture runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/octelium-enterprise/README.md#dormant-resource-store-capture-stage).

```sh
python3 -I scripts/ci/octelium-rscstore-capture-test.py
python3 -I scripts/ci/application-backup-test.py
kubectl kustomize clusters/homelab/apps/octelium-enterprise
python3 -I scripts/ci/openwiki-check.py
```

Before any future fence, the inspector-only GitOps stage must be Synced and
the pinned Harbor image pulled on its scheduled node. Verify the source PVC
ownership and modes: retain the proposed inspector UID/GID 0 only if complete
file access requires it; otherwise revise to a proven nonroot UID. Readiness
checks `store.db` readability, while capture must read the whole PVC. The
later fence stage must be Synced at the exact reviewed `main` SHA, with the Deployment at zero
and no other Pod mounting the claim. The capture guard also requires explicit
Talos credentials and reachable `acer`/three Zimaboards. It rejects an orphan
writer still running on a disconnected node; a missing node inventory does not
count as zero writers. Capture then requires private off-NAS
storage, exact PVC/PV UIDs, versioned S3 publication with exact-version
readback, and isolated file extraction. The capture helper repeats the
current-main and Argo fence checks before issuing its receipt; the proof
command fetches fresh S3 versions itself and cannot accept a supplied local
retrieval directory. Repeat the exact-main and zero-writer checks before
publication or a recovery decision. These gates do not prove a DuckDB
reopen or authorize WAL quarantine or writer restart.

The source guard requires the future fenced Kustomization to retain the
inspector's exact-label NetworkPolicy. The Argo guard reads the live
Application's single `spec.sources` and `status.sync.revisions` entries;
singular source/revision fields do not exist there. It rejects extra entries,
source drift, and any revision other than the reviewed `main` SHA.

The protected [resource-store backup workflow](../../.github/workflows/octelium-rscstore-backup.yml)
reports a fixed category when the cluster stage fails. A revision mismatch
means the dispatch, checkout, or current main differ. Dispatch against current
main after the intended changes land. A missing binding points to the dedicated
Kubernetes and Talos credentials in the backup environment. A transport or
remote-command failure calls for checking endpoint access and client setup.
A scratch failure points to runner storage permissions, mount type, or capacity.
A live evidence failure calls for checking inspector, writer and volume state
against the [capture checks](../../scripts/octelium-rscstore-capture.py).
The workflow keeps command output private for all categories.

## Octelium Cutover Checks

Before running `octops init`, validate the self-hosted Cluster prerequisites:

```sh
kubectl kustomize clusters/homelab/platform/multus
kubectl kustomize clusters/homelab/apps/octelium-storage
kubectl kustomize clusters/homelab/apps/octelium-cluster
kubectl kustomize clusters/homelab/apps/octelium-public
bash -n \
  scripts/octelium-gateway-dns.sh \
  scripts/tailscale-private-dns.sh \
  scripts/octelium-entra-oidc.sh
scripts/octelium-cluster-bootstrap.sh --help
```

After a Multus rollout or burst of Octelium service pod replacements, verify
all Multus pods remain ready and below their 512Mi memory limit. A daemon at its
limit plus `multus-shim` timeouts means the Octelium ingress can lose every
endpoint while Argo CD still reports `platform-multus` healthy.

```sh
kubectl -n kube-system rollout status daemonset/kube-multus-ds
kubectl -n kube-system top pod -l app=multus --containers
kubectl -n octelium get events --field-selector reason=FailedCreatePodSandBox
```

After the prerequisite apps are applied, `scripts/octelium-cluster-bootstrap.sh`
checks the Multus CRD, Multus DaemonSet rollout, Octelium node labels, and
PostgreSQL/Redis readiness before it calls `octops init` in front-proxy mode.
The `octelium-cluster` app renders the Istio front-door route, its HTTP/2
upstream `DestinationRule`, and the scoped console login-return `EnvoyFilter`
in `istio-system`; it must not create the
`octelium` namespace because Octelium genesis owns that namespace during
bootstrap. The bootstrap wrapper applies the required privileged Pod Security
labels to the namespace after `octops` creates it.

The filter rewrites only the exact unauthorized browser login redirect for
`console.stinkyboi.com`. Validate its rendered Lua with the static gate and
the public browser probe in `scripts/octelium-e2e-check.sh`, then verify
authenticated page rendering and audit queries. Revalidate Envoy compatibility
when upgrading Istio. Automated pruning is disabled for this app: rollback
must commit an empty `spec.configPatches` list and adjust the filter test gate,
as described in [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/octelium-cluster/README.md); deleting
the file alone leaves the live filter installed.

Before declaring Octelium-backed app UI access healthy, the replacement path
must pass:

```sh
nix develop --command python3 scripts/octelium-tunnel-check.py
scripts/octelium-e2e-check.sh
```

The transport probe resolves the browser API through `1.1.1.1` and validates
its gRPC-Web status-16 trailer. A trailers-only response may carry that status
in its headers with an empty body, as the
[gRPC-Web protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-WEB.md)
permits. The September 12 audit reproduced this response from the healthy
public endpoint; requiring a body trailer incorrectly failed the transport
gate. Nonempty responses still require their final trailer frame, and the
probe retains its HTTP/2, content-type, status and TLS checks.
The probe parses the final HTTP response in curl's header dump, excluding
informational and proxy CONNECT responses. It requires one actual content-type
field with the expected media type; optional parameters are permitted.
Duplicate status or content-type fields cannot satisfy the gate. Native gRPC
may return status in its actual HTTP trailers, while a nonempty gRPC-Web body
must carry its sole status in the final body trailer frame.
It separately starts a temporary TCP carrier
and requires verified origin TLS, HTTP/2, and native gRPC status 16. Generic
HTTP responses and local listener readiness do not pass. The catalog checks
still require authenticated `octeliumctl` with a configured native transport
or the existing private route. Also verify authenticated console rendering,
audit queries, and real Cordium execution/reconnects before declaring recovery.

The E2E checker records a catalog parse failure without aborting its final
summary or printing YAML diagnostics. It requires exactly one private
Kubernetes policy and one private Talos policy. The offline regression
`python3 -I scripts/ci/octelium-catalog-test.py` exercises the actual catalog
check and summary with valid, missing, malformed and duplicate inputs.
Issue #848 remains open until the authenticated owner/Cordium matrix and
trusted access-log attestation also pass.

For retained native Cordium access, validate the existing human and Workspace
paths from outside the homelab. On the operator workstation, run
`octelium connect -d`, generate the client kubeconfig with `octelium config
kubernetes-api.homelab`, run its printed export, set the file to mode `0600`,
and require `kubectl --request-timeout=15s get nodes` to succeed. Repeat the
config and file-mode steps inside a Cordium Workspace, whose client session
is created automatically, then use `kubectl --request-timeout=15s -n ai get pods`
for its positive probe. After protected catalog activation, nodes, cluster-wide
lists, Secret reads and server-side dry-run creates must be denied there.
Cordium's staged resource/API allowlist is tested against the pinned native
request parser and CEL evaluator by
`python3 -I scripts/ci/octelium-kubernetes-policy-check.py` in network static CI.
The test includes missing-field cases and rejects a broadened read policy.
It does not prove live identity enforcement or separate credential boundaries;
Issues #846, #847, #848 and #879 retain their remaining acceptance requirements.
Keep Tailscale for private applications and remote Talos/LAN access. These legacy
checks do not replace the staged Traefik DNS and CI acceptance gates above.

Pass `--octelium-context` and `--homelab-context` when the Octelium control
plane and homelab connector live in different Kubernetes clusters.

CI/CD Octelium changes should also pass shell syntax checks for
`scripts/ci/install-kubeconfig.sh`, `scripts/octelium-ci-credential.sh`, and
`scripts/octelium-ci-kubeconfig-secret.sh`. Validate that
`docs/examples/octelium/homelab-services.yaml` parses and contains Service
`kubernetes-api-ci` plus core `ClusterConfig` `default` with human
`maxPerUser: 32`, and that User `homelab-ci` keeps matching 30-day clientless
Session and access-token lifetimes before applying it with `octeliumctl`.
Apply the `ClusterConfig` with `--include ClusterConfig` before the normal
catalog apply because the include flag replaces the default resource-kind list.
Grafana diagnostics use the private operator Kubernetes context and stay
out of GitHub Actions. The static gate requires manual Terragrunt Apply
dispatches to carry an exact expected `main` SHA and fail before work when the
resolved workflow commit differs. Every push to `main` runs only the cancellable
`Terragrunt Apply Request` check; it uses no protected environment, stored
secret, or OIDC permission and prints the exact dispatch command plus active
apply links. Production is restricted to `main`, without reviewer approval;
Same-repository PR plans also enter their environment automatically. The apply's first live-job step requires the expected, workflow, and current `main` SHAs to
match before credentials or live commands.
The 90-minute apply job requests a 7,200-second AWS session.
`scripts/ci/terragrunt-credential-duration-test.py` checks that the explicit
request covers the job timeout without exceeding the declared IAM maximum,
and rejects missing, shorter and dynamic durations. Confirm the live role's
maximum before dispatch; #873 remains open until a same-session AWS read
succeeds after the former 3,600-second expiry boundary.
During production apply, the script rechecks current `main` immediately before
each import, untaint, direct Kubernetes write, and apply. The root Terragrunt
`before_hook` also checks before each unit's `apply` in a multi-unit run; the
bootstrap `after_hook` checks before each self-management manifest write. The
checks fail closed when `main` advances or cannot be read. These source guards
have not been exercised by a live apply in this update.
The live job retains only the newest pending run and never cancels an
in-progress apply. Main-only diagnostics use the same production environment.

The focused Octelium private Kubernetes workflow has the same exact-`main`,
current-head, production-branch, serialized-run, private-log, static, and
Conftest gates. Its fixed helper selects exactly three private Kubernetes/Talos
Policies and three Services, and never prunes. It checks current `main` before
each of the two catalog writes, stopping the next write if lookup fails or
`main` advances. The second apply must report no changes; offline fixtures
cover both stale-SHA points and lookup failure. The lifecycle helper installs
cleanup before creating its 30-minute, one-authentication Credential, binds its
watch to the unique run it
dispatches, and verifies Credential, Session, and GitHub-secret revocation on
exit. See `docs/ci-cd.md`.

The gate checks the Octelium control plane, IdentityProvider `entra`, private
`kubernetes-api.homelab` Service, synced
workload credential, ready connector replica, and
`ambient.istio.io/redirection=enabled` on every active connector pod. It also
checks Cluster/API/portal TLS responses, the complete homelab WEB Service
catalog, public DNS for each existing
`*.stinkyboi.com` app hostname, and HTTPS access to each app hostname through
Octelium public WEB access. Langfuse is included as a non-anonymous public WEB
Service. It requires AFFiNE's anonymous Service mode, NOFX's
`homelab-human-web-access` policy, and unauthenticated NOFX `/` and `/api/health`
responses to carry Octelium's `401` denial header. It also validates AFFiNE's
native-client CORS preflight plus public `serverConfig` GraphQL query, confirms
AFFiNE rejects an unauthenticated workspace query, and ensures every other
public app Service remains non-anonymous. App hostnames
must not resolve to private
Octelium service IPs or the old Tailscale wildcard. The same script probes the
Cordium nested workspace wildcard for valid edge TLS and probes the reviewed
callback hostnames for public DNS and path-limited reachability; the
n8n expected-negative webhook probe must see an n8n webhook response body, not
only a generic HTTP 404 from Cloudflare or the Istio gateway, while the Policy
Bot webhook probe must use the POST shape GitHub sends and require the app-level
HTTP 400 webhook validation response, not just any non-404 response.

Rendered Kubernetes policy also enforces the access contract:
`policy/kubernetes.rego` rejects unreviewed Tailscale Funnel and classifies every
gateway-attached `VirtualService`, every `Gateway`, and every `Ingress` except
the explicit `compass-discovery` class as externally reachable by default.
Legacy resources must declare `homelab.rst.io/access-plane: octelium`; the three
reviewed Traefik-backed Tailscale callback Ingresses are explicitly allowed. Only
gatewayless or mesh-only `VirtualService` resources and Compass discovery
entries are exempt. The policy also requires reviewed
`homelab.rst.io/public-callback-*` annotations for unauthenticated callback
hosts such as `n8n-webhook.stinkyboi.com` and
`policy-bot-hook.stinkyboi.com`. Run `scripts/ci/conftest-policies.sh` after
changing route manifests or the Octelium public tunnel/DNS host list.

The script must report failed probes as `FAIL:` lines and finish with a nonzero
exit code when any check fails. Keep expected-negative probes inside guarded
conditionals and avoid empty-array expansion under `set -u`, so macOS Bash 3.2
does not exit before the failure summary.

## Istio Ambient Recovery

Use these read-only checks after node recovery or an ambient configuration
rollout. All must pass before closing the readiness finding; connector access
alone is insufficient. Keep raw logs outside git.

The [held 1.28.10 candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/istio/README.md)
is disabled and outside Argo. The offline static gate pins all six active
1.27.3 chart source URLs and revisions, automated self-heal, and the candidate's
replacement chart URL and archive hashes. All six declared active sources and
the chart inventories now use `https://blob.istio.io/istio-release/charts` with
unchanged 1.27.3 versions and package hashes. The old GCS AppProject entry stays
for rollback until a scoped Terragrunt apply and live Argo source verification
pass; this source gate is not a live upgrade receipt.

Require every node Ready and both DaemonSets fully updated, observed, and
available on every node, with no misscheduled instances:

```sh
(
set -euo pipefail
kubectl get nodes -o json | jq -e '
  (.items | length) > 0 and
  all(.items[]; any(.status.conditions[]; .type == "Ready" and .status == "True"))'
ambient_node_count="$(kubectl get nodes -o json | jq '.items | length')"
kubectl -n istio-system get ds istio-cni-node ztunnel -o json |
  jq -e --argjson n "$ambient_node_count" '
    (.items | length) == 2 and all(.items[];
      .status.observedGeneration == .metadata.generation and
      .status.desiredNumberScheduled == $n and
      .status.updatedNumberScheduled == $n and
      .status.numberReady == $n and .status.numberAvailable == $n and
      .status.numberMisscheduled == 0)'
)
```

Check the live CNI ConfigMap, the rolled CNI Pods' configuration references,
every ztunnel Pod's IPv6 setting, active connector enrollment, and Argo state:

```sh
(
set -euo pipefail
kubectl -n istio-system get cm istio-cni-config -o json |
  jq -e '.data.AMBIENT_IPV6 == "false"'
kubectl -n istio-system get pods -l k8s-app=istio-cni-node -o json |
  jq -e '(.items | length) > 0 and all(.items[];
    .metadata.annotations["homelab.rst.io/ambient-ip-family"] == "ipv4" and
    any(.spec.containers[] | select(.name == "install-cni") | .envFrom[]?;
      .configMapRef.name == "istio-cni-config"))'
kubectl -n istio-system get pods -l app=ztunnel -o json |
  jq -e '(.items | length) > 0 and all(.items[];
    any(.spec.containers[] | select(.name == "istio-proxy") | .env[]?;
      .name == "IPV6_ENABLED" and .value == "false"))'
kubectl -n octelium-client get pods -l app.kubernetes.io/instance=octelium-client -o json |
  jq -e '[.items[] | select(.status.phase != "Succeeded" and .status.phase != "Failed")] as $pods |
    ($pods | length) > 0 and all($pods[];
      .metadata.annotations["ambient.istio.io/redirection"] == "enabled" and
      any(.status.conditions[]; .type == "Ready" and .status == "True"))'
kubectl -n argocd get application istio -o json |
  jq -e '.status.sync.status == "Synced" and .status.health.status == "Healthy"'
)
```

Query the existing Prometheus service through the Kubernetes API. This helper
uses the operator's kubeconfig and does not expose Prometheus publicly. Capture
one UTC endpoint for every query and the later log check; keep
`ambient_window_end` available until all checks finish:

```sh
ambient_window_end="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
(
set -euo pipefail
test -n "$ambient_window_end"
ambient_promql() {
  kubectl get --raw "/api/v1/namespaces/monitoring/services/http:prometheus-kube-prometheus-prometheus:9090/proxy/api/v1/query?$(
    python3 -c 'import sys, urllib.parse; print(urllib.parse.urlencode({"query": sys.argv[1], "time": sys.argv[2]}))' \
      "$1" "$ambient_window_end"
  )" | jq -e 'if .status != "success" then error("Prometheus query failed") else .data.result end'
}
ambient_ds_uids="$(kubectl -n istio-system get ds istio-cni-node ztunnel -o json | jq -ce '
  def text: type == "string" and length > 0;
  if (.items | type) == "array" and (.items | length) == 2 and
     ([.items[].metadata.name] | sort) == ["istio-cni-node", "ztunnel"] and
     all(.items[]; .kind == "DaemonSet" and .metadata.namespace == "istio-system" and
       .metadata.deletionTimestamp == null and (.metadata.uid | text)) and
     ([.items[].metadata.uid] | unique | length) == 2
  then [.items[].metadata.uid] | sort else error("Invalid ambient DaemonSet inventory") end')"
ambient_pods="$(kubectl -n istio-system get pods -o json | jq -ce --argjson owners "$ambient_ds_uids" '
  def text: type == "string" and length > 0;
  if (.items | type) != "array" then error("Invalid Pod inventory") else .items end |
  [.[] | select(.metadata.deletionTimestamp == null and
      .status.phase != "Failed" and .status.phase != "Succeeded") |
    .status.phase as $phase | (.metadata.ownerReferences // []) as $refs |
    if .kind == "Pod" and .metadata.namespace == "istio-system" and
       (.metadata.name | text) and (.metadata.uid | text) and
       (["Pending", "Running", "Unknown"] | index($phase)) != null and
       ($refs | type) == "array" and all($refs[];
         (.kind | text) and (.name | text) and (.uid | text))
    then . else error("Malformed live Pod identity or owner") end |
    [$refs[] | select(.uid as $uid | $owners | index($uid))] as $matching |
    select(($matching | length) > 0) |
    [$refs[] | select(.controller == true)] as $controllers |
    if ($matching | length) == 1 and $controllers == $matching and
       $matching[0].kind == "DaemonSet"
    then [.metadata.namespace, .metadata.name, .metadata.uid, $matching[0].uid]
    else error("Ambiguous ambient Pod controller") end] as $pods |
  if ($pods | length) > 0 and ([$pods[][3]] | sort | unique) == $owners and
     ([$pods[] | .[0:2]] | unique | length) == ($pods | length) and
     ([$pods[][2]] | unique | length) == ($pods | length)
  then [$pods[] | .[0:3]] | sort else error("Missing or duplicate ambient Pods") end')"
ambient_promql 'min_over_time(kube_pod_status_ready{namespace="istio-system",pod=~"(ztunnel|istio-cni-node)-.*",condition="true"}[24h])' |
  jq -e --argjson expected "$ambient_pods" '
    if ([.[] | [.metric.namespace, .metric.pod, .metric.uid]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) == 1)
    then . else error("Missing, replaced or unhealthy readiness series") end'
ambient_promql 'count_over_time(kube_pod_status_ready{namespace="istio-system",pod=~"(ztunnel|istio-cni-node)-.*",condition="true"}[24h])' |
  jq -e --argjson expected "$ambient_pods" '
    if ([.[] | [.metric.namespace, .metric.pod, .metric.uid]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) >= 2880)
    then . else error("Missing or incomplete readiness history") end'
ambient_promql 'sum by (namespace, pod, pod_uid) (increase(prober_probe_total{namespace="istio-system",pod=~"(ztunnel|istio-cni-node)-.*",probe_type="Readiness",result="failed"}[24h1m]))' |
  jq -e --argjson expected "$ambient_pods" '
    if ([.[] | [.metric.namespace, .metric.pod, .metric.pod_uid]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) == 0)
    then . else error("Missing probe history or observed probe failures") end'
ambient_promql 'count_over_time(prober_probe_total{namespace="istio-system",pod=~"(ztunnel|istio-cni-node)-.*",probe_type="Readiness",result="failed"}[1m] offset 24h)' |
  jq -e --argjson expected "$ambient_pods" '
    if ([.[] | [.metric.namespace, .metric.pod, .metric.pod_uid]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) >= 1)
    then . else error("Missing pre-window probe counter baseline") end'
ambient_promql 'count_over_time(prober_probe_total{namespace="istio-system",pod=~"(ztunnel|istio-cni-node)-.*",probe_type="Readiness",result="failed"}[24h])' |
  jq -e --argjson expected "$ambient_pods" '
    if ([.[] | [.metric.namespace, .metric.pod, .metric.pod_uid]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) >= 2880)
    then . else error("Missing or incomplete probe history") end'
ambient_nodes="$(kubectl get nodes -o json | jq -ce '
  [.items[] | [.metadata.name,
    (([.status.addresses[] | select(.type == "InternalIP" and (.address | contains(":") | not)) | .address][0]) + ":10250")]] |
  sort | unique | if length > 0 then . else error("No expected kubelet targets") end')"
ambient_ksm_selector="$(kubectl -n monitoring get service prometheus-kube-state-metrics -o json |
  jq -er '.spec.selector | to_entries | map("\(.key)=\(.value)") | join(",") | select(length > 0)')"
ambient_ksm="$(kubectl -n monitoring get pods -l "$ambient_ksm_selector" -o json | jq -ce '
  [.items[] | select(.metadata.deletionTimestamp == null and
    .status.phase != "Failed" and .status.phase != "Succeeded") |
    [.metadata.name, (.status.podIP + ":8080")]] |
  sort | unique | if length > 0 then . else error("No expected kube-state-metrics targets") end')"
ambient_promql 'min_over_time(up{job="kube-state-metrics"}[24h])' |
  jq -e --argjson expected "$ambient_ksm" '
    if ([.[] | [.metric.pod, .metric.instance]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) == 1)
    then . else error("Missing, replaced or unhealthy kube-state-metrics targets") end'
ambient_promql 'count_over_time(up{job="kube-state-metrics"}[24h])' |
  jq -e --argjson expected "$ambient_ksm" '
    if ([.[] | [.metric.pod, .metric.instance]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) >= 2880)
    then . else error("Missing or incomplete kube-state-metrics history") end'
ambient_promql 'min_over_time(up{job="kubelet",metrics_path="/metrics/probes"}[24h])' |
  jq -e --argjson expected "$ambient_nodes" '
    if ([.[] | [.metric.node, .metric.instance]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) == 1)
    then . else error("Missing, replaced or unhealthy kubelet probe targets") end'
ambient_promql 'count_over_time(up{job="kubelet",metrics_path="/metrics/probes"}[24h])' |
  jq -e --argjson expected "$ambient_nodes" '
    if ([.[] | [.metric.node, .metric.instance]] | sort | unique) == $expected and
       all(.[]; (.value[1] | tonumber) >= 2880)
    then . else error("Missing or incomplete kubelet probe scrape history") end'
)
```

The subshell stops at the first failed command without changing the caller's
shell options. Each assertion must exit zero; empty results, bad values, and
short observation windows fail. Require readiness minimum `1` and failed-probe
increase `0` for every current CNI and ztunnel Pod. At the declared 30-second
scrape cadence, each readiness and failed-probe counter series needs at least
2,880 samples over 24 hours. Exporter `up` checks require the same coverage and
match each live Pod/node and scrape address; the current IPv4 endpoints use
ports 8080 and 10250. Every expected target must remain `up == 1`.
All readiness/probe assertions match namespace, Pod name and UID against
current nonterminal, nondeleting Pods controlled by the live DaemonSet UIDs.
Read-only inspection confirmed the readiness `uid` and prober `pod_uid` labels;
the probe aggregation retains that identity. Invalid/empty inventory, missing
series, gaps, counter absence, or a replacement with less than 24 hours
of observation do not prove recovery. If scrape cadence or target identity
changed, establish equivalent complete coverage before closing the finding;
do not replace missing data with zero. The failed-probe increase spans 24 hours
plus one minute and requires a sample at or before the 24-hour boundary from
that preceding minute. This catches a failure before the first in-window scrape.
It conservatively rejects failures in the extra minute too; wait for a clean
window instead of dropping the baseline. The executable Promtool fixture in
`scripts/ci/istio-ambient-probe-check.py` covers that boundary and missing data.

Inspect all CNI and ztunnel logs for the same 24-hour window. Save current logs
privately and print only their first/last timestamps when assessing retention:

```sh
ambient_logs="$(umask 077; mktemp -d)"
(
set -euo pipefail
umask 077
test -n "$ambient_logs"
test -d "$ambient_logs"
kubectl -n istio-system get pods -o json | jq -er '
  [.items[] | select(any(.metadata.ownerReferences[]?;
    .kind == "DaemonSet" and (.name == "istio-cni-node" or .name == "ztunnel"))) |
    [.metadata.name, .spec.containers[0].name]] |
  if length > 0 then .[] | @tsv else error("No ambient Pods to collect") end' |
  while IFS="$(printf '\t')" read -r ambient_pod ambient_container; do
    kubectl -n istio-system logs "$ambient_pod" -c "$ambient_container" --timestamps \
      > "$ambient_logs/$ambient_pod.current.log"
    test -s "$ambient_logs/$ambient_pod.current.log"
  done
for ambient_file in "$ambient_logs"/*.log; do
  test -s "$ambient_file"
  awk 'NR == 1 {print FILENAME, "first", $1} END {print FILENAME, "last", $1}' "$ambient_file"
done
)
```

The directory variable remains available to later commands. Any failed fetch,
empty log or empty Pod inventory exits nonzero; discard that incomplete capture
and rerun the block before assessing retention.

`kubectl logs --since=24h` alone cannot establish that rotated records still
cover the window. If any current log starts too recently, identify its Pod UID,
node InternalIP, and container name with
`kubectl -n istio-system get pod POD -o json` and
`kubectl get node NODE -o json`. Use authenticated Talos access to list
`/var/log/pods/istio-system_<pod>_<uid>/<container>/` on that node:

```sh
talosctl --endpoints 10.1.0.199 --nodes NODE_INTERNAL_IP ls POD_LOG_DIRECTORY
talosctl --endpoints 10.1.0.199 --nodes NODE_INTERNAL_IP read ROTATED_LOG_PATH > "$ambient_logs/rotated.log"
```

Replace the uppercase placeholders with the observed values. Preserve distinct
local filenames for each Pod/rotation; decompress `.gz` files before inspection.
If a container restarted, include its previous logs. Require a complete retained
file chain covering the observation window on every node. Missing older files
leave the log gate unverified even if current readiness is healthy.

Search the collected, uncompressed logs for readiness failures and the observed
IPv6 bind/route signatures using the same captured endpoint:

```sh
python3 scripts/istio-ambient-log-check.py \
  --window-end "$ambient_window_end" "$ambient_logs"
```

Exit `0` means no in-window signatures; `1` means a matching failure; `2` means
invalid or incomplete input. The helper checks `(end - 24h, end]`, matching
Prometheus range boundaries, with nanosecond precision. It accepts UTC `Z`
timestamps from `kubectl logs --timestamps` and complete CRI `F` records from
Talos. Malformed timestamps, partial CRI `P` records, unreadable/empty files,
compressed files, symlinks, nested directories, and an empty inventory fail
closed. Keep only the uncompressed log files in this private directory.

Older and future signatures are excluded; every input record must still parse.
Output contains only the window and aggregate counts, never raw log messages.
This signature check does not establish Pod identity or retained rotation
coverage: the preceding gates remain required. Record the observation window
and aggregate verdicts; never commit raw logs or substitute a shorter window
for this recovery gate.

## Policy Bot Checks

Repository-local `.policy.yml` changes need Policy Bot validation, not just YAML
parsing:

```sh
policy-bot validate -p .policy.yml
curl -sS --fail-with-body https://policy-bot.stinkyboi.com/api/validate -T .policy.yml
```

Use the live endpoint when the local binary and Docker validator are
unavailable.

## Terragrunt Checks

OpenTofu generates `.terraform.lock.hcl` during initialization. These provider
lockfiles are ignored at every directory level; do not commit them or copy a
peer unit's lock. Exact provider versions live in module/template HCL; CI
regenerates locks and checksums during init. This policy supersedes the
provider-lock requirement recorded in [Homelab Audit — 2026-09-02](audit-2026-09-02.md).
Fresh runners trust the registry checksum set because prior provider checksums
are not committed. Exact versions constrain selection, but do not independently
prove identical provider bytes across clean runs.

Generate explicit stack units before focused validation:

```sh
cd IaC
terragrunt stack generate
```

Focused unit validation:

```sh
cd IaC/homelab/us-west-2/shared/<stack>/<unit>
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
# Only before an authenticated live plan, reconnect to the intended backend:
terragrunt --log-disable init -reconfigure -no-color
terragrunt --log-disable plan -no-color
```

Backend-free OpenTofu validation does not guarantee credential-free Terragrunt
initialization: existing backend metadata or Terragrunt's S3 checks can still
require AWS access. Use an isolated module copy for offline validation when
that access is unavailable; do not silently switch a later plan to local state.

Full IaC planning with operator credentials:

```sh
cd IaC
terragrunt run plan -all
```

[`.terragrunt-filters`](../../IaC/.terragrunt-filters) excludes catalog templates
from the run queue. All generated deployment units, including operator units,
remain in scope. Keep full plan output private because it includes units that
read secrets.

The pull request workflow renders temporary Terragrunt plans to policy JSON and
runs Terraform-plan Conftest policy during `scripts/ci/terragrunt-plan.sh`. It
then runs `scripts/ci/conftest-policies.sh` for static YAML policy checks. The
human-readable plan streams to the Actions log. Saved plan files and
JSON policy inputs remain temporary and are removed on exit. Run the same
order locally when reproducing a failure.

The protected PR plan requires the `homelab-plan` Entra identity for affected
AzureAD units. Missing client and tenant selectors or an incomplete OIDC
session fail the plan.

CI uses `terragrunt find --filter-affected` for PR plans and full production
applies. Terragrunt discovers changed units from generated inputs, shared HCL,
and local module sources. A changed catalog unit also selects its deployed
instances. Exact paths keep each active phase in its assigned scope and keep
saved plans in the current checkout for Conftest and apply.

Production Argo CD Application registration saves each affected plan, evaluates
the Terraform policy JSON, rejects manifest replacement/deletion, then applies
that exact plan. A protected manual dispatch may set one exact `argocd_app` unit
name to reconcile committed desired state without widening the run to its group
or running any unrelated production apply phase. Langfuse also reconciles its
shared SSM and S3 producers first, with pre-write platform readiness checks;
see [GitOps Flow](../architecture/gitops-flow.md). The offline
`scripts/ci/terragrunt-apply-test.py` regression checks prerequisite ordering,
saved-plan policy gates and failure-before-downstream-write behavior without
cloud or cluster access. Manual production and
diagnostic dispatches reject every ref except `refs/heads/main`; the production
environment independently limits deployments to the `main` branch.
Deleted-unit handling compares tracked units and explicit-stack paths at
the base and head revisions. A catalog migration that preserves the state
identity keeps that state. Retirement requires Terragrunt to discover a unit
whose historical state identity is absent at the head revision. Full apply
requires AzureAD credentials when its selection includes an AzureAD unit.

Production applies resolve their affected-unit base from the newest successful
historical push apply or full dispatch. Full runs are named `Full @ <sha>`;
targeted runs are named `Targeted <app> @ <sha>` and never advance that
checkpoint. A missing, unreachable, or non-ancestor result fails closed so an
apply cannot become the new successful checkpoint while skipping an unknown
deleted-unit range. Manual-dispatch secret scans cover `HEAD^..HEAD`; the
working-tree Gitleaks scan still covers the complete checkout.

On October 7, [full apply run 37586972225](https://github.com/Stuhlmuller/homelab/actions/runs/37586972225)
succeeded at signed `main` commit `f47cf006e1108f2c1d13f7d002b0611fcdfc22df`.
That revision is now the checkpoint. The focused Fleet identity operator path
and Entra OIDC verification do not advance this checkpoint. Later recovery
still requires a reviewed successful full apply across its outstanding range;
never relabel a targeted run or manually skip an unapplied range. See the
[Fleet Free identity runbook](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#repository-operator-workflow).

GitHub-hosted live jobs depend on the Octelium clientless Kubernetes route. If
that route is the failed dependency, restore reviewed
`IaC/homelab/us-west-2/shared/kubernetes-node-labels` state from a trusted LAN machine with a direct
`https://10.1.0.199:6443` kubeconfig, shared-backend AWS credentials, a saved
Terragrunt plan, and the Terraform-plan Conftest gate documented in
`docs/ci-cd.md`. No repository kubeconfig secret is part of that recovery path.

Terragrunt Plan serializes protected live jobs per PR. The required
`validate / repo` job runs static checks in parallel with live planning. Interrupting
OpenTofu while it holds an S3 backend lock can leave a stale lock that blocks
later plans. Terragrunt Apply keeps its separate
production lock and queues each pending apply, subject to GitHub's queue limit.

## Live Rollout Rule

Do not mutate live cluster, Talos, cloud, Argo CD, or secret-manager state until
the relevant validation has passed or the unavailable validation is recorded
with the risk. Desired state must be represented in the repo before applying it.

## Source Files

- `docs/validation-runbook.md`
- `.agents/skills/terragrunt-workflows/SKILL.md`

## Deluge daemon health

Run `nix develop --command python3 -I scripts/ci/deluge-daemon-status-test.py`
for aggregate counts, missing/malformed credentials, RPC failure and timeout,
malformed replies, and disconnect failures. These offline coroutine tests mock
Deluge/Twisted; they do not prove reactor behavior in the deployed image.
Render app-template 4.4.0 and the Deluge Kustomization, verifying that app and
daemon-metrics both mount `/scripts/daemon-status.py` and retain their existing
timeouts and VPN gating.

After reviewed Argo reconciliation, run
`kubectl -n media exec deploy/deluge -c app -- timeout 25s python3 -B /scripts/daemon-status.py`.
Require zero exit status, expected torrent count, healthy cached RPC/VPN
metrics, a serving Service endpoint and successful access through the original
route. A direct loopback check alone does not prove browser access. See the
[Deluge runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/deluge/README.md#troubleshooting)
and [October incident](deluge-cpu-audit-2026-09-05.md#october-8-daemon-health-failure).

## Gluetun CPU capture

The static gate exercises the bounded profiling helper with synthetic Pod,
process, and HTTP responses. Wrong or insecure API endpoints, identity,
readiness, image, listener, deadline, response-size, and cleanup failures must
stop capture. Endpoint flags remain pinned if the ambient context changes;
an already-absent capture directory counts as cleaned. Chart rendering must
retain the existing Deluge networking, CPU limits, capabilities, and storage;
only Gluetun mounts the two private-listener configuration files. Rendering
the committed disabled configuration with `pprof_enabled: "on"` must change
the Pod's ConfigMap checksum; the default remains `"off"`.

Synthetic checks do not prove a runtime bind address, safe profiling overhead,
or the cause of saturation. After reviewed activation, the helper verifies the
actual listener before collecting a private profile. After a reviewed disable
rollout, `check-disabled` verifies its absence. See
[Deluge CPU Audit — 2026-09-05](deluge-cpu-audit-2026-09-05.md) for measurement and rollback requirements.

## Cordium remote repository gate

The optional manual `cordium-check.yml` workflow executes the exact reviewed
main commit inside a disposable Cordium workspace using dedicated GitHub OIDC.
Its workflow is included in the credentialed-job inventory, normalized hash,
and exact-SHA dispatch guard. The `homelab-cordium-ci` GitHub environment
admits only `main`. The wrong-ref login case uses `homelab-cordium-denial`,
which admits only the fixed test branch. The static gate runs local lifecycle
tests. Acceptance also requires live execution, cleanup, denied identity and
method cases, and audit correlation. See [Cordium CI](../../docs/cordium-ci.md).

Fixed acceptance modes add exact-SHA exit-42 cleanup, read-only ListSpace
denial, and genuine wrong-ref/workflow assertion cases. Workspace execution
stays main-only; the two login cases cannot invoke Cordium. A matching server
error must occupy all stdout, with its matching raw Cobra error and known
usage on stderr. Transport failures and mixed output do not count as denial.
The intentional failure stays failed in CI and emits a notice only after
exit 42 and verified workspace deletion. Local regressions cover these bounds.
See the [fixed case matrix](../../docs/cordium-ci.md#fixed-acceptance-cases).

Wrong-ref Unauthenticated also covers provider/key errors. A fresh successful
allowed-main control and correlated private audit records remain required;
there is no workflow audit-record assertion or export helper. The pinned
logout attempts remote revocation but hides RPC failures, so unexpected login
success always fails acceptance and requires private session inspection.

Cordium work shares a deadline captured before Nix setup and reserves three
minutes for verified deletion and wrapper cleanup. Startup/check limits are
five/20 minutes; API calls cannot consume the cleanup reserve. Lifecycle tests
exercise timeout cleanup and exhausted setup without creating a workspace.
Cordium cleanup polls bounded inventory until asynchronous deletion completes.
Its fixed retirement helper requires the workflow and CI catalog definitions
to be removed on clean, exact reviewed local/remote main first, deletes only
the three dedicated CI identity resources,
and verifies absence. Tests reject remaining declarations, network errors,
and incomplete deletion. Ordinary catalog apply does not prune these objects.
Retirement verifies the pinned native client and reuses the private TLS carrier
for every inspection and deletion. Transport/pin failures prevent native calls;
the read-only target preview opens no carrier. Tests require carrier-scoped
environment on every request and cleanup after failed inspection.

The Tunnel probe accepts the protocol-defined empty-body gRPC-Web response
with status trailers in headers. Live browser and native TCP-carrier probes
passed after PR 957; malformed bodies and spoofed status headers still fail.
[Protocol reference](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-WEB.md).

Cordium native CI installation tests verify read-only previews, fixed
three-resource selection, policy-first ordering, exact-main guards, and
repeated-apply convergence. Missing resources are distinguished from failed
native reads; wrong identities, duplicate definitions, reported apply errors,
and post-apply specification drift fail closed. Use the bounded
[CI catalog command](../../docs/cordium-ci.md#fixed-native-catalog-reconciliation)
for rollout; broad catalog application is not required.
Operator commands use `python3 -I`; the documented caller checks clean reviewed
main before evaluating Nix or repository Python. A copied-checkout regression
proves an untracked `scripts/json.py` cannot run before these helper guards.

Cordium retirement checks cover the pinned CLI's stdout `gRPC error NotFound:`
format as well as raw gRPC stderr errors. Already-absent resources are skipped;
other native failures remain errors.

The staged Cordium runner path has separate source checks for fixed
runner/controller builds, one-job JIT provisioning, credential refresh,
per-Workspace UID network policy, controller access, and verified cleanup.
Protected publication must build before credentials, completely pull both
fixed Harbor digests, and verify signatures. Canary modes cover success,
intentional failure, and session renewal. These fixtures establish only the
declared contract: live NRI enforcement, denied traffic, credential refresh,
cold pulls, canary cleanup, and workflow execution remain gates before
enabling registration or changing job selectors. See the
[runner source contract](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/cordium-runner/README.md).

## OpenClaw Enterprise replacement gates

The Enterprise model-credential workflow is protected by exact current-`main`
source checks and validates an owner-supplied OpenRouter key before writing only
`/homelab/openclaw-enterprise/model-api-key`. No key has been supplied or written.
The stopped legacy inventory, off-NAS archive publication and separate
multi-root restore verification are complete. The 214-image catalog passed
protected `all` publication and authenticated pulls in
[run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180).
The isolated canary, platform upgrades, compatible legacy boot and new-state
restore remain acceptance gates. Source-only static
checks do not activate the agent.

Protected `publish-archive` run `39466313228` completed bounded multipart
upload but failed in its former broad `publication-version` phase. That attempt
produced no final receipt. The reviewed helper now reports fixed public
post-upload and pre-upload phases while the workflow withholds private details.

Detached source archive `39366476872` produced the private worker result.
Protected [publication run `39501240221`](https://github.com/Stuhlmuller/homelab/actions/runs/39501240221)
used that source and succeeded after versioned off-NAS upload, restore, archive
verification and private final receipt. Later runs `39700564687` and
`39908653791` mistakenly used that publication as a worker reference and failed
before upload; the latter reported `publication-archive-result`. The separate
[verify run `39910018168`](https://github.com/Stuhlmuller/homelab/actions/runs/39910018168)
succeeded at 2026-10-23 09:52 UTC against publication reference
`9f64b56a15c8a1c1b81606e0fa751157b09f47fb/39501240221`, re-fetching
the exact versioned archive and receipt and restoring the full local/NAS trees,
both SQLite databases and required historical backups. T013 is complete.

Merged [PR #1436](https://github.com/Stuhlmuller/homelab/pull/1436) declared a
fixed `prepare-restore` stage guarded by exact current `main`. Its first
[protected run `39942297939`](https://github.com/Stuhlmuller/homelab/actions/runs/39942297939)
left an incomplete, unverified archive in scratch. The [retry
`39951803625`](https://github.com/Stuhlmuller/homelab/actions/runs/39951803625)
failed in fixed `verification-archive-download`; neither reached receipt
download or the restore worker. The next [retry
`39966041305`](https://github.com/Stuhlmuller/homelab/actions/runs/39966041305)
failed in the same broad phase, still before receipt download or worker start;
no accepted copy resulted. Its helper did not identify whether the source range,
reader transfer or finalization failed. The source-only
transfer repair fetches exact S3 versions in at most 128 MiB ranges, checks
version, interval and length metadata, then uploads at most 8 MiB SHA-256-checked
reader slices. Interrupted appends roll back to the prior offset; full size
and SHA-256 checks precede no-clobber promotion. The workflow exposes
fixed source-range, reader-transfer and finalization subphases for archive and
receipt downloads while withholding private diagnostics. These identify the
failing boundary on a future run, not the private underlying error. Source
fixtures reject short and wrong-metadata
ranges, same-size corruption, reader transport failures, interrupted appends,
and destination collisions, as well as changed source identities, corrupt
archives/databases and unsafe symlinks. The later guarded
[`resume-restore` run `40050057926`](https://github.com/Stuhlmuller/homelab/actions/runs/40050057926)
passed exact-main and prior-job provenance, verified the cached archive and
receipt, and prepared a separate private NAS scratch recovery tree and link
report. This source-bound copy does not prove an isolated old-image boot or
complete T014.

The [cache builder](../../scripts/openclaw-discord-offline-cache.py)
pins the legacy image and npm package integrity, then checks a fresh pinned-CLI
install and runtime inspection from a restored npm cache under Docker
`--network none`. The
[fixture](../../scripts/ci/openclaw-discord-offline-cache-test.py)
checks integrity and dependency-lock comparison; the
[PR workflow](../../.github/workflows/openclaw-discord-offline-cache.yml)
runs the proof and discards the artifacts. This validates public-package
installation feasibility only. It does not publish a private cache, verify a
transfer to the recovery host, or boot the retained state, so T014 stays open.

T014 compatible legacy recovery remains open: nine NAS symlinks leave the
archived roots. Six `/app` links resolve to five nonempty directories in the
pinned image baseline without an `/app` volume. The former gateway had a
writable root, so its original overlay contents remain unclassified; compare
them with retained evidence before claiming compatible recovery. Three
external `/home` targets are absent in the fresh reader; the October 25
report also identifies an already-dangling NAS skill link. Their former
purpose still needs disposition. A rehearsal needs
writable UID 1000 local-state and isolated NAS copies, and an enforced offline
network boundary that blocks
Discord, heartbeat, and job deliveries. Flannel does not enforce the declared
NetworkPolicies, so a deny policy alone cannot isolate the old image. Keep
production writers stopped and original claims read-only; no isolated
old-image boot has run.
The 2026-10-20 13:07–13:15 UTC post-shutdown read-only recheck still rejects
T022: the best worker, `zimaboard-1`, has about 3,398 MiB unreserved against
Enterprise's initial 4,096 MiB steady reservation, 6,308 MiB in use, and
9.74 GB root-filesystem space free. Talos confirms every worker's `/var` is on
eMMC; each has less than 10.74 GB for one new 10 GiB local claim if T035 uses
the existing `/var/lib` pattern. `acer` has only 1,802 MiB unreserved, below
the 2,304 MiB database-plus-gateway minimum. Unrelated Pods remain on every
worker, so a new `NoSchedule` taint cannot isolate a canary. Storage placement
and actual network-policy lifecycle traffic are separate unpassed gates.

A fresh read-only check at about 21:00 UTC still found every node Ready
and untainted. `zimaboard-1` had about 3,397 MiB unreserved and 9.08 GiB
node-filesystem free; other workers had 5 or 230 MiB unreserved and 5.03 or
8.65 GiB free. Only control-plane `acer` had space for the distinct 21 GiB
local claims, but its 1,801 MiB unreserved was below the 2,304 MiB database-
plus-gateway request. Unrelated running Pods and absent custom canary taint
tolerations prevent isolation by a `NoSchedule` taint. T022, T027 and T035
remain blocked; no live taint, relocation or storage admission occurred.

The 2026-10-23 read-only recheck confirms that only `acer` can hold a new
10 GiB local claim, yet it is 503 MiB short of the 2,304 MiB minimum request.
`zimaboard-1` has 9.00 GiB filesystem free; clearing its 38 non-DaemonSet
Pods would need about 3,342 MiB, exceeding the other nodes' combined
2,036 MiB unreserved. Crossplane source declares two zero-replica controllers
but live `acer` still runs both at 256 MiB each. Their 512 MiB is a separate
drift finding; even if reclaimed, only about 9 MiB remains after the minimum,
with no isolated canary or transient margin. T022/T035 stay blocked.
The 08:18 UTC recheck on `main` `bcc08cb` leaves the same stop gate. The
503 MiB deficit is only the declared database-plus-gateway floor; co-locating
the [4,096 MiB initial planning reservation](../../specs/003-replace-openclaw-enterprise/research.md)
for API, worker, database, Envoy and gateway on `acer` exceeds its unreserved
requests by about 2,295 MiB before transient or peak margin. This is a
co-location scenario, not selected placement. The [pinned source correction](../../docs/evidence/openclaw-enterprise-acceptance.md)
shows that this Embedded Agent has one 1,792 MiB Gateway Pod on
`oce-role: agents` with a 10 GiB local state claim. The 768 MiB Harness
request applies only to Dedicated mode; it is not another Embedded Pod.
At 09:32 UTC on `main` `111b58f`, only `acer` had disk for both 10 GiB local
Gateway and database claims. Their 2,304 MiB combined request exceeded its
1,802 MiB unreserved RAM by 502 MiB. A hypothetical split putting API,
worker and the full Envoy planning allowance on `zimaboard-1` would leave
only 122 MiB against its observed memory margin before peaks. No worker has
an admitted isolated tainted canary, and no local Enterprise storage is
admitted.

The staged platform source tests exact-main maintenance receipts, safe node
order, private prerequisite readback, Talos role/disk preservation, immutable
Kubernetes tag readback, NetworkPolicy inventory, fixture traffic and
ownership-limited cleanup. The protected workflow wires fixed upgrade stages
to that executor with a pinned helper hash and bounded private results. Its
execute path also binds canonical platform inputs to the exact dispatched
commit, rejecting a runner-local override before an upgrade. The activation
flag and canary node remain unset. The full-catalog publication receipt
passed; current-SHA recovery receipts, five-tag Harbor lock and an isolated
canary remain live gates. Passing these fixtures does not qualify a live Talos node or make
existing policies effective.
The static registration fixture accepts only five exact policy/canary GitOps
source phases: dormant, fixtures active, fixtures pruned, enforcer pruned, and
canary retired. It rejects mismatched sync settings and manifests. Protected
maintenance fetches full Git history and walks first-parent commits from the
qualified evidence SHA to current `main`, requiring the two dedicated prunes
in order while allowing unrelated merges and rejecting intervening policy
runtime-source edits, including the private receipt bucket and static gate.
Static phase acceptance does not replace current-SHA private
ownership capture, approval, and cleanup receipts or live resource checks.
The Kubernetes stage also reads live Istiod, CNI, ztunnel and both injected
gateway workloads before the command and after stage verification. It rejects
missing, deleting, or degraded controllers, including Deployments with old
terminating replicas that keep total replicas above desired, and any image reference without the reviewed
Istio 1.30.6 digest, including matching mutable tags in gateway Pods. T025
must align the chart image hub and digest-bearing templates/injection with the
reviewed catalog. Source fixtures pass; no live Istio or Kubernetes upgrade
was performed.

Before `owned-cleanup` can touch the firewall, the protected stage reads the
approved `firewall-ownership/<capture-run-id>.json` under the private
`openclaw-enterprise/platform/receipts/<source-sha>/` prefix, then follows its
`evidenceSourceSha` to the original `receipts/<evidence-sha>/placement.json`.
Each exact key must
have an untruncated listing with exactly one latest S3 version and no delete
markers; a version-pinned metadata read must show KMS encryption, a 1-byte to
1-MiB object, and a SHA-256 checksum matching the version-pinned download. A
missing, duplicated, deleted, oversized, unencrypted, or mismatched receipt
stops the stage before the `cleanup-attempt` marker or firewall helper. Inspect
private version history and receipt contents, then obtain fresh independent
placement and firewall ownership review under a new exact-current-`main`
source SHA; do not rewrite ambiguous history or infer cleanup ran. These are
source checks; cleanup stays disabled until its separate live prerequisites are
met. Ownership capture, approval and cleanup also refuse a live
`network-policy-canary` Namespace or any remaining fixture workload before
they read the firewall. Capture, approval, cleanup and release also require a
complete live list of Pods assigned to the canary: exactly the reviewed system
DaemonSet namespace/name/UID identities plus the validated cleanup Pod while
it runs. After the cleanup Pod disappears, release rechecks a complete list
containing only the reviewed system Pod identities immediately before removing
the taint. An incomplete, extra, terminating, missing or replaced Pod blocks
the stage. A normal system DaemonSet restart changes its UID, while the
immutable qualify-SHA placement cannot be refreshed after removal through
this workflow; stop for a separately reviewed recovery path. Pod inventory
checks and firewall deletion are not atomic: a Pod tolerating the taint could
arrive during deletion. Live activation stays blocked until isolated placement
rules that out or a reviewed repository-owned isolation path is added. See
the [maintenance runbook](../../docs/talos-control-plane-maintenance.md).

The staged protected `canary-admit` path remains dormant while `canary.node` is
unset. With a fresh placement receipt, it verifies the exact Node UID and boot
ID, system DaemonSet Pod identities, and absence of firewall enforcers, cleanup
Pods, and fixture traffic before adding the dedicated `NoSchedule` taint and
then the selector label. A complete cluster-wide selector inventory must show
no labeled Node before mutation and again just before labeling; if another
Node appears after the patch, admission removes its own label and retains the
taint. `canary-release` requires the reviewed cleanup receipt
and an empty owned firewall. It removes the label, waits until cleanup
DaemonSet Pods are gone cluster-wide, then rechecks the complete canary-node
Pod inventory against reviewed system Pod UIDs before removing the taint. A
survivor, incomplete inventory, changed Pod or timeout leaves the taint and an
interrupted private receipt. Source fixtures do not supply live capacity or
traffic qualification.

The dormant foundation adds
[`openclaw-enterprise-foundation-test.py`](../../scripts/ci/openclaw-enterprise-foundation-test.py)
and [`openclaw-enterprise-postgres-test.py`](../../scripts/ci/openclaw-enterprise-postgres-test.py)
to `static-checks.sh`. The first renders the Kustomization and checks restricted
namespaces outside ambient mesh, system-side default-deny ingress, fixed tenant
RoleBindings, exact `OnChange` SSM projections, the retained PostgreSQL CA,
private server SAN, and `activationEnabled: false`. The PostgreSQL 18 fixture
checks TLS 1.3, separate roles and backup boundaries, and runs pinned upstream
migration 0008 as the migrator. It proves the app role can use its migrated
auth table but cannot create schema objects or read a new ungranted table.
The offline [recovery fixture](../../scripts/ci/openclaw-enterprise-recovery-test.py)
executes the [backup preflight](../../clusters/homelab/apps/openclaw-enterprise-foundation/backup.sh)
against false, missing, empty-UID, malformed and concatenated writer markers,
and accepts exactly one valid stopped-writer object. This does not attest a live
claim UID, sustained writer fence or scheduled off-node backup.
Local results do not establish live PVC, TLS or restore acceptance. The separate
[`openclaw-enterprise-test.py`](../../scripts/ci/openclaw-enterprise-test.py)
now runs in both `static-checks.sh` and `offline-checks.sh`. Its portable
fixtures exercise reconciliation and workload attestation. Config validation
pins the bootstrap service-key destination to
`https://console.oce.stinkyboi.com` before reading the key. When activation is
requested, it requires the exact `openai` transport, OpenRouter base URL,
`openai-completions` API, `openrouter/free` model, and dedicated key reference;
fixtures reject changed, missing, and extra model fields. The stable
receipt compares nonempty resource versions for the immutable Secret,
Deployments, ReplicaSets, and Pods across two read-only snapshots. The
read-only `check` uses those snapshots to prove the selected Drivers. With a
file-backed service key and protected
journal, `reconcile` can POST the logical `claw` Namespace for the prepared
`openclaw-agents` namespace. It checks the external namespace, restricted PSA,
exact tenant RBAC and policy ownership before the first POST, records pending
intent first, and recovers an uncertain response only through unique API
readback. A ready result needs exact API and owned Kubernetes readback,
including exactly the three pinned base NetworkPolicies. With the committed
`activationEnabled: false`, reconciliation creates or adopts one owned native
Configuration and one stopped unauthenticated Embedded Agent; it attaches no
model key or runtime revision. Read-only `verify` checks those journaled IDs,
Configuration values and generation, stopped state and Kubernetes ownership
without inference. A blocked run may already have
changed Enterprise and Kubernetes state: inspect the journal, exact API object,
namespace and policies before retrying. Rollback needs a reviewed cleanup path
for the logical Namespace; retain the physical tenant Namespace. These local
tests do not prove live Secret readiness, certificate issuance, PostgreSQL TLS,
network-policy enforcement, hooks, routes, Namespace adoption or restore.
The local `--expected-sha` guard is not an exact-remote-main check. The staged
[journal operator](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise-operator/README.md)
adds an exact-main one-shot Job dispatcher, retained journal PVC declaration,
scoped proof RBAC and private-network intent. The static gate runs its
[failure and restart fixtures](../../scripts/ci/openclaw-enterprise-journal-operator-test.py).
The source-built operator image recipe and its offline fixture check a clean
exact-source build context, embedded SHA, non-root read-only startup, and fixed
`kubectl`/`yq` tools before registry credentials. Protected publisher
[run `40056484158`](https://github.com/Stuhlmuller/homelab/actions/runs/40056484158)
signed and fully pulled all four images from source `fda0d68`; the selected
operator is pinned at
`sha256:f0a2f2757218ebd1e09323cb360f787794bcbbd204d0179ebc1ed553ce8e1e08`.
Static PV placement, an admitted node and proved bootstrap-key ownership
remain absent, so `journalOperator.enabled: false` blocks live dispatch.
The source-only active path is exercised by
[`openclaw-enterprise-active-test.py`](../../scripts/ci/openclaw-enterprise-active-test.py)
in static and offline checks. Its fixtures cover the model-key file boundary,
exact Agent-only Secret grant, Configuration and runtime credential readback,
deployment response loss and repeat, verification without inference, and
stopping the journaled revision without deleting retained state. With an
owner-reviewed native origin, the source-only path verifies the first active
revision, patches its Configuration from generation 1 to 2 with an exact
generation guard, and journals one second deployment. Lost responses are
adopted only from one exact new revision; absent or foreign outcomes block
reposting. Read-only verification checks both revisions and the selected
deployment. The committed
`activationEnabled: false` and absent dedicated OpenRouter key block the active
path. These are offline state-machine checks, not live activation or recovery
acceptance; the staged operator storage and protected execution remain
unadmitted.
The stop fixture now keeps the pending intent when the OCE API reports zero
runtime Pods but an unlabelled Pod remains in `openclaw-agents`. Both stop and
stopped-state verification read the raw namespaced Kubernetes PodList; it
must have a resource version, no continuation page, and no items. The staged
operator Role grants `pods/list`
only in that tenant Namespace; this source check still needs live proof.
The static-gate [recovery fixture](../../scripts/ci/openclaw-enterprise-recovery-test.py)
checks unknown stop intent, interrupted runtime reads and retention of the
separate legacy archive after a new-Agent stop failure. This is source-only
recovery evidence, not a live restore receipt.
The dormant chart gate renders pinned upstream Helm values with the reviewed
Installation bytes, fixed immutable startup Secret name, and the single local
Envoy image override. Startup, quiesce, and lifecycle fixtures check exact-main
Secret creation/readback and bounded hook behavior; Checkov uses an exact
four-finding baseline: three public Secret-name strings in the dormant chart
and one generated `octeliumee-secretman` policy name paired with its reviewed
spec hash. The static gate rejects any wider baseline. These offline checks do
not establish running Pod/Secret binding or a successful live hook.
The static gate also runs the source-only
[Installation binder fixture](../../scripts/ci/openclaw-enterprise-bind-installation-test.py).
It checks the exact-main guard, returned Installation ID, stable Ready-Pod
proof, UID/resource-version guarded Secret annotation patch, and idempotent
readback. The [protected operations workflow](../../.github/workflows/openclaw-enterprise-operations.yml)
now offers fixed `bind-installation`, `full-sync`, `reconcile`, `stop`,
`verification`, `restore` and `acceptance` selections. It rechecks exact
current `main`, pins the binder and stage helper, serializes the production
jobs, and withholds private output. Binding requires the configured
owner-controlled 0600 service-key file; no declared hosted-runner delivery or
live binding exists. The six runtime selections invoke the
[stage guard](../../scripts/ci/openclaw-enterprise-stage.sh). Its `full-sync`
branch calls the pinned [helper](../../scripts/ci/openclaw-enterprise-full-sync.sh),
which checks source, approved installation phase, and Application state before
sync, then rechecks current `main` after the final Argo health readback. A
[forced-race fixture](../../scripts/ci/openclaw-enterprise-full-sync-test.py)
requires a blocked result if `main` advances during sync. The committed
`unselected` phase blocks sync before cluster access.
`reconcile`, `stop`, and `verification` now enter the pinned dispatcher only if
its reviewed gate is enabled; the committed disabled gate stops before a Job
write. The dispatcher checks current `main`, source parity, retained claim and
PV identity, and prior Job state before creating a fresh one-shot Job per
workflow attempt. It keeps the journal and lock inside the future in-cluster
Job, never on the hosted runner. `restore` and `acceptance` still exit before
mutation pending separate recovery and human-session contracts.
Offline dependency-order fixtures and policy checks do not prove a live sync,
reconciliation, rollback, or runtime acceptance.
The static gate also runs
[`openclaw-enterprise-registration-test.py`](../../scripts/ci/openclaw-enterprise-registration-test.py).
It renders both generated Applications, checks disabled automatic sync and the
scoped AppProject, and compares the pinned chart's resource kinds and namespaces
with its allowlist when that upstream source is available. This is source
validation; the Applications have not been applied or synced.
The staged private-access check runs
[`openclaw-enterprise-access-test.py`](../../scripts/ci/openclaw-enterprise-access-test.py)
in the static gate. It validates the scoped Octelium catalog and exact-main
reconciler without applying it. The Traefik route and executable runtime checks
cover the authenticated console host, exact 32-hex native Agent host, rejected
lookalikes, WebSockets, and certificate SANs. The console needs the explicit
`console.oce.stinkyboi.com` SAN: `*.stinkyboi.com` covers only one label.
Live console authentication and native Agent access still require the inactive
Enterprise API, policy prerequisites, and final cutover.
See the [rollout runbook](../../docs/openclaw-enterprise-rollout.md) and
[acceptance ledger](../../docs/evidence/openclaw-enterprise-acceptance.md).

## OpenClaw bootstrap gates

Bootstrap verifies its current offline archive, existing local database
integrity and direct-mount identity. It refuses missing databases and requires
a reviewed restore. Configuration and assistant checks preserve unrelated
state and remain idempotent.

Configuration batches have two complementary gates. The static shell fixtures
check bootstrap ordering, independent optional credentials, preservation, repeat
runs, failure stops, and private temporary-file cleanup. `OpenClaw native config`
runs `scripts/ci/openclaw-batch-native-check.py` on Linux amd64 using the exact
committed image digest. Synthetic config cases verify typed assignments,
SecretRefs, duplicate-path ordering, one write per batch, dry-run behavior,
failure atomicity, and the legacy hook-token unset sequence. The container has
no network or credentials and starts no gateway. This proves vendor semantics,
not production startup speed; see [OpenClaw bootstrap batching](openclaw-bootstrap-batching.md).

## Octelium PostgreSQL Restore Drill

`scripts/ci/octelium-restore-drill-test.py` exercises the candidate shell entry
point against disposable PostgreSQL 14 fixtures using the pinned Nix toolchain.
It requires actual globals/database restore, preserved backup source, private
output, and actual globals-triggered shell and PostgreSQL `COPY TO PROGRAM`
regressions that cannot write synthetic private markers through inherited log
descriptors. Both programs must execute, and all normal output must stay in
scratch. Success and failure both require empty public streams; Job exit status
is the completion signal. The render guard rejects a console-bearing entry-point
wrapper or a shared/host PID namespace. It also requires failure on corrupt or
stale newest archives, invalid checksum paths,
empty required tables, missing encrypted-resource keys, and previous-day-only
backups. A current invalid set fails even when a valid previous-day set exists.
The fixture and normal failure cleanup stop PostgreSQL with fast shutdown;
candidate cleanup tries bounded immediate shutdown only if fast stop fails.
Rendered timing guards include the backup's late-start and execution deadlines
plus a 15-minute margin. Rendered guards
require only the read-only backup PVC plus bounded scratch, no credentials, and
no additive NetworkPolicy allow selecting the drill. The full static gate runs
this check; `postgresql_14` is a validation dependency in `flake.nix`.

The live application excludes the resources in
`clusters/homelab/apps/octelium-storage/restore-drill-candidate/`. The render
fixture asserts that exclusion and the candidate CronJob's secondary suspension.
Only a separate reviewed activation after image/launcher and Talos runtime proof
may add it to GitOps and lift suspension. Post-activation acceptance
requires its scheduled Job success and `lastSuccessfulTime`, plus the shared
30-hour staleness alert. Static fixtures alone do not prove live restoration.
See [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/octelium-storage/README.md) for private diagnostics,
rollback, and the limits of this PostgreSQL-only drill.

## OpenClaw container privilege gate

The app, bootstrap, and proxy declare UID/GID 1000, non-root execution, no
privilege escalation, and an empty capability set. Pod seccomp is explicitly
`RuntimeDefault`. The root Nix toolbox init remains a documented exception;
server-side Restricted warnings for that init are expected and must not be
misreported as full Pod compliance. See the OpenClaw README's container
privilege boundary for post-rollout process and functionality checks.

## NOFX runtime, image, and catalog gates

The static gate also renders the NOFX workload and runs
`scripts/ci/nofx-runtime-check.py`. It resolves relative backtest/log writes
against the effective working directory and most-specific mount, preserving
the existing SQLite path and claim while requiring an absolute executable and
read-only image root. A running health endpoint does not test these writes;
live acceptance additionally requires a short simulated Backtest Lab run.

Changes under `builds/nofx` also require `bash builds/nofx/test.sh` and
`bash builds/nofx/build.sh` on a Linux Docker host. The tests exercise the actual
patched backend and frontend build targets. The NOFX Images workflow runs these
without publishing credentials on PRs. Its main-only publishing job rebuilds
before registry login, rejects stale or mismatched main SHAs, and records fixed
GHCR image digest references. Both jobs are included in the closed credentialed
workflow inventory and the exact normalized workflow hash; actionlint,
Conftest, and Checkov cover workflow edits.

Image publication and deployment are separate changes. First-time packages
default to private, so public visibility and anonymous image access must be
verified before a reviewed PR changes runtime digests. Post-rollout acceptance
requires a blank-key model edit without trader initialization, a working AGPL
source download, rejected invalid backtest run IDs, and a completed short
simulation using the default OKX US public feed. Legacy saved runs retain
Binance. The September 14 storage rollout was `Synced`/`Healthy` but hit Binance
HTTP 451 on a new backtest; it did not satisfy this functional gate.

The fixed NOFX reconciliation command defaults to read-only inspection.
The documented caller verifies exact local/remote reviewed main and a clean
checkout before Nix evaluates `flake.nix` or `flake.lock`. The helper repeats
that guard before parsing the catalog or opening transport; it cannot protect
Nix code that a caller already evaluated. Staged and untracked files also fail
execution.
Tests reject wrong resource identities, missing or mismatched pinned CLI builds,
reported native apply errors, missing convergence, and remaining anonymous
access. Live acceptance requires an unauthenticated denial,
authorized human access, and audit correlation after the reviewed apply.
The operator entrypoint requires `python3 -I` before non-built-in imports.
A copied-script fixture proves untracked `scripts/json.py` never executes.
Tests also cover Linux `sha256sum`, Darwin `shasum`, failed-checksum rejection,
missing-Service recreation without treating auth failures as absence, and
live `authorizationMode: PASS` verification.
See [the operator path](../../docs/octelium-nofx-reconciliation.md).

## Fleet device management rollout

Fleet-only Company Portal and Platform SSO acceptance is retired. The dated
pilot records below do not authorize repeating that unsupported enrollment.
Use the current [Fleet boundary](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#retired-platform-sso-pilot).

The [WireGuard/AirVPN workflow](../../clusters/homelab/apps/fleet/WIREGUARD-AIRVPN.md)
adds `python3 -I scripts/ci/fleet-airvpn-setup-test.py` to static checks. Its
synthetic tests cover private-file handling, current-password file validation,
dry runs without credential reads, authentication without fallback or retries,
supported Apple VPN payloads,
explicit device targeting, enrollment checks, policy reconciliation and secret
redaction. Both Apple platforms require a freshly queried matching device UDID;
tests reject missing identifiers, including responses containing only an
enrollment/command-envelope identifier. App installation, MDM profile receipt
and a real AirVPN connection remain separate acceptance gates. Owner-supplied
configurations are required for live VPN provisioning; the installation policy
only checks the Mac app.

Use optional `--password-file` for the existing administrator's current
password on policy or device execution, including removal, after the bootstrap
password has rotated. Local validation must reject an unsafe credential file
before authentication. This path changes no password and preserves session
revocation; see the runbook for its owner-only file contract.

On 2026-10-05 UTC, read-only `DeviceInformation` queries returned matching device
UDIDs for the enrolled local Mac and iPhone. No VPN profiles were installed;
the inspection session was revoked. This validates the enrollment guard only.

Entra provider authentication has its own
[operator bootstrap and CI acceptance gates](../../docs/entra-terraform-provider.md).
Check the encrypted operator plan against exact application names, federation
subjects, read/owned-app permissions and retained human ownership. Reject
credentials, directory roles, licenses and unreviewed tenant-wide write grants.
Validate both GitHub environment protections before publishing identity
selectors. A human-operator plan does not prove GitHub OIDC or claims-assignment
refresh works; require actual CI runs for both identities and fresh no-change
plans. Keep private identity and authentication evidence out of public logs.

The [Free Entra acceptance checklist](../../clusters/homelab/apps/fleet/FREE-ENTRA.md)
separates console SAML from host-scoped Apple baselines. Fleet-only Company
Portal/Platform SSO is retired; the profile operator can remove its owned
profile but cannot install it. The operator is dry-run by default and validates
Apple profiles through `configuration_profiles/batch?dry_run=true` without
global assignment. Require exact device identity, acknowledged installation,
unrelated-profile retention and session revocation. The blocked one-off Entra
owner conversion procedure has been removed. Immutable-ID references and the
disabled recovery-admin unit remain unchanged. Fleet console
SAML still needs a real browser callback and independent recovery login; API
readback, Argo health and source tests do not establish live acceptance.

Fleet adds bootstrap API regression tests for closed first-admin setup,
administrator identity validation, token revocation and credential redaction.
Backup tests cover dump and checksum failures, atomic publication, collision
handling, retention and matching scheduled/PostSync Pod contracts. The MySQL
server and dump client both permit 512 MiB packets for stored MDM packages.

The targeted protected apply validates existing platform readiness before shared
SSM/IAM reconciliation and Fleet registration. The fixed Fleet mirror inventory
must match the application's rendered images exactly and remain a subset of the
full reviewed inventory; scoped publication retains digest and complete authenticated
Harbor-pull verification. Require published Harbor digests,
ready workloads and secrets, Bound claims, the pinned public version, blocked
setup aliases, authenticated administrator access and the PostSync backup's
verified-publication log. Nightly recurrence, offsite recovery, actual device
enrollment and reversible profile delivery are separate gates. See the
[Fleet runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#rollout-and-validation).

On October 3, the reviewed scoped mirror, targeted apply, DNS reconciliation,
public administrator/API checks and initial backup passed; the Fleet runbook
records their workflow IDs. Omitted ExternalSecret server defaults caused
repeated Argo self-healing, so Fleet now declares refresh interval, remote-ref
strategies and template merge policy explicitly, matching the live API defaults.

The [Apple acceptance record](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#apple-activation-and-device-acceptance-2026-10-03)
confirms active APNs, a user-approved Mac, a freshly acknowledged MDM query and
verified temporary profile installation/removal with baseline profiles retained.
Free enrollment uses **Personal (BYOD)** through `/enroll`; the administrator
manual-profile endpoint requires Premium and returns HTTP 402. iOS inventory
and command acceptance remain pending; the runbook owns detailed evidence,
the observed unexplained push delay and certificate renewal metadata. The
[profile verifier](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#verify-reversible-profile-delivery-on-this-mac)
defaults to a preview; `--execute` targets only the exact local Mac and requires
verified removal of its temporary profile while retaining the baseline.

Sandboxed `profiles status -type enrollment` can falsely report **No**. Verify
through an approved local read outside the sandbox before diagnosing
unenrollment, and privately match serial/hardware UUID to the exact Fleet host.
Keep device identifiers, certificates and secrets out of git.
Compare agent heartbeat with MDM check-in/acknowledgement when diagnosing
delivery delays; do not duplicate writes while a command remains pending.

The October 3 Free/Entra pilot merged in [PR #1152](https://github.com/Stuhlmuller/homelab/pull/1152)
and applied the two focused Entra units without modifying existing identities
or adding licenses. Mac baseline and native PSSO profile installation passed
MDM acknowledgement, exact identifier/UUID readback and unrelated-profile
retention. Local inspection retained user-approved Fleet MDM, FileVault and the
existing secure token; screen-lock delay became immediate. Managed screensaver
preferences read back `idleTime=300`, `askForPassword=1`, and
`askForPasswordDelay=0` (display-sleep timers are separate). A supported host
refetch produced fresh inventory and a passing FileVault SQL policy result.
Company Portal, PSSO registration and password/login acceptance were unproven;
the Fleet-only route was subsequently retired.

The first real console SAML callback returned `account_disabled`: Fleet matched
the signed NameID to the existing password-login account, whose SSO flag is
deliberately false. Settings readback alone had not detected this external-MSA
identity mapping difference. Preserve recovery access and correct the dedicated
Entra application's claim mapping through the SAML module; retest the browser
callback after apply.

Read-only Fleet inspection on 2026-10-06 UTC confirmed the managed **Family Mac
security baseline** appeared on the iPhone with installation status `failed`:
`MCInstallationErrorDomain (4035): Invalid profile target` and
`MCProfileErrorDomain (1015): The target device does not match this platform`.
This confirms Apple rejected that installation; Fleet's global assignment is
still visible. The same catalog profile was `verified` on one Mac and `pending`
on another. No profile settings were changed, and the operator session was
revoked. A fresh device `ProfileList` was not requested during this inspection.
See the [Mac-only migration](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#mac-only-baseline-through-individual-installs)
before treating a visible Fleet assignment as installed configuration or
removing the catalog entry, which also removes Mac assignment.

The owner then selected individual Mac installs with no global baseline
assignment. The operator now rejects global upload before credential access;
`mac-baseline --host-id <MAC_FLEET_ID>` requires an enrolled `darwin` host.
The replacement preserves every security setting but uses distinct profile and
payload identities so delayed global removals cannot erase it. The 51-test
setup suite checks phone exclusion, host identity/enrollment, unchanged settings,
unrelated-profile retention and guarded catalog removal. The Apple API/MDM
suite (17 tests), dependent AirVPN suite (24 tests), both operator dry runs and
`git diff --check` passed. Live migration requires acknowledged replacement
installation before removing existing Mac protection; these tests alone do not
establish device delivery or removal of the iPhone assignment.

An external Python `urllib` probe with its default user agent received HTTP 403
with a Cloudflare response header. The same endpoint returned 200 for curl, the
browser and an identified `Fleet-verification/1.0` client; authenticated API
checks passed with that client. The exact edge rule was not identified or
changed. If a device client receives 403, inspect edge events and capture any
needed exception in desired state; this probe does not establish device
enrollment compatibility.

## Cordium workspace capacity gate

The pinned Langfuse chart render requires one web replica with no explicit
strategy, a 1280 MiB request, unchanged 2 GiB limit, and required Acer node
affinity. This checks the declared rolling replacement path. A live Workspace
still requires the new web Pod Ready on Acer, the old web Pod gone from
`zimaboard-1`, recovered SQL/web behavior, and fresh node headroom and pressure
readback. The [capacity receipt](../../docs/evidence/acer-cordium-capacity-2026-10-17.json)
is a projection, not rollout acceptance.

## Harbor OCI rollout

The core compatibility candidate adds `scripts/ci/harbor-core-source-test.py`
to offline fixtures. It checks verified source preparation, patch validation,
retained original-manager baseline, hash mismatch refusal, unexpected archive
roots, escaping symlinks and nonempty-context refusal without network access.
The Linux `harbor-core-compatibility` job declares read-only contents and uses a
checkout without persisted credentials. It builds the pinned candidate: original
repeated-child failure must precede repaired manager tests, upstream API generation,
and complete core compilation. Networking is disabled for tests/build after
dependency download. No production inputs are mounted.
The candidate also runs the complete CSRF middleware suite and ten browser/session
compatibility cases against the replacement library. They require valid same-origin
requests and legacy response headers, reject cross-site/same-site browser requests,
and retain the non-session API exemption. The middleware unit tests use in-memory
configuration; their unused PostgreSQL bootstrap is removed.
The native suite also accepts a trusted JWK and rejects attacker key material
using its key ID. A compiled-package graph guard fails if core introduces
OpenPGP or Distribution proxy/storage/handler server packages. These are
specific prerequisite checks; unfiltered module-level findings remain in the
audit receipts and final-container/component scans are still required.
The Linux job runs the checker and private runtime-audit command for the
candidate exported by inspected image ID. Offline fixtures accept legacy
JSON and current blob-path Docker-save config layouts. Classic Docker archives
bind the inspected ID to the self-hashed config; containerd archives bind the
inspected ID to a saved OCI root descriptor and verify the unique Linux amd64
manifest and its selected config. Fixtures cover an index root, direct manifest,
wrong root ID, wrong selected config and corrupted root blob. They also refuse
wrong Grype raw config or reported image ID, platform/distro, stale or invalid
databases, filters/exclusions, and available fixes; unresolved findings remain counted.
A privacy case requires sanitized receipts to omit raw image metadata and
explicitly deny CVE clearance. The [failure-status fixture](../../scripts/ci/harbor-core-scan-check-test.py)
exercises a failed scan stage, fixed archive hash, inspected descriptor and
descriptor-graph categories, report identity, and remediation
category, and malformed status input. CI prints only the allowlisted
stage/category or `unknown` through the
[status helper](../../scripts/ci/harbor-core-audit-status.sh); the full log
remains private and every failed audit still fails the job.
Full registry and runtime acceptance still needs fresh Linux CI evidence.
Core publication regression cases additionally require one fixed subject,
dedicated workflow/current-main binding, complete private pulls before signing,
the enrolled signer, Harbor-only signing Pod images, and withheld outputs on
pull/digest/signature failures. The credentialed job inventory and canonical
workflow hash enroll both the publisher and pinned-reference reporting job;
dispatch verification precedes checkout and repeats before credentials.
The protected publisher also requires zero matches in the exact full-container
Grype report before registry credentials; ordinary audit fixtures continue to
retain unresolved findings for review.
No publication workflow has been dispatched as part of these source tests.
The Harbor Core publication workflow runs the pinned public Chainguard signer
fixture before AWS credential configuration, and `validate` runs the same fixture.
It imports a disposable P-256 key, requires the emitted public key to equal
OpenSSL's output, and checks the signing API flags used by the producer. A
dated 2026-10-11 read-only check found a production reviewer, but the current
source contract now declares automatic plan/production environments, with
production restricted to the exact `main` branch. Recheck live settings before
dispatch; source configuration alone is not live acceptance.
The merged publisher suite retains current-main anonymous source staging and
reader-authenticated destination-pull checks alongside the fixed-core cases. Its native
offline OCI fixture still verifies multi-platform and repeated-descriptor
byte preservation with network transports rejected.
The build then runs an isolated pinned Harbor/PostgreSQL stack. It requires
unchanged registry push/pull of eight repeated child descriptors and all blobs,
with exactly one database relation. Offline fixtures also validate the OCI
payload hashes, reject upload locations outside the disposable endpoint, and
require no published host ports, internal networking and core health ordering.
The registry client shares the proxy's network namespace and uses its loopback
listener; this avoids publishing a port from an internal-only Docker bridge.
Passing this fixture does not prove full-catalog or CVE-free publication;
see the [candidate gates](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/harbor-core/README.md).

Harbor requires chart/Kustomize rendering, bootstrap and transport regression
tests, policy checks, and a state-backed Terragrunt plan. Live acceptance adds
verified TLS, API health, denied anonymous artifact pulls, successful robot
push/pull at the declared image digests, ready consumer Pods and a verified
logical database backup. See [Harbor Private OCI Registry](harbor-oci.md); a Healthy Application alone does
not establish successful private image publication.

The fixed Harbor 2.15.4 scope must contain exactly the nine digests from the
reviewed full catalog. Publisher fixtures reject an unreviewed scope and prove
selected-image pull verification. A successful scoped run proves only those nine
components. The revised LiteLLM catalog later passed protected `all` run
`40011909180` for full-catalog acceptance.

The fixed LiteLLM scope selects the one reviewed Linux amd64 child digest
from the repeated-descriptor index. The consumer source now pins that child and
the catalog excludes the failing root index. Coverage and publisher fixtures
reject a missing, altered or extra scope entry before credentials. The shared
publisher verifies original manifest bytes and a fresh complete authenticated
Harbor pull. Exact-main protected
[run `39210811031`](https://github.com/Stuhlmuller/homelab/actions/runs/39210811031)
passed the one-image publication receipt; local fixtures alone cannot prove
that live result, and the scoped run alone did not clear full-catalog coverage.
The later protected `all` run `40011909180` passed all 214 catalog images.

The fixed Prometheus qualification scope selects one exact digest already in
the full catalog. Inventory and publisher fixtures reject missing, altered,
extra or caller-supplied images before credentials; workflow policy pins the
same fixed dispatch and reviewed publisher hash. Destination-copy fixtures
allow only fixed public blob/manifest write-stage categories when the private
diagnostic matches, retain `server-error` for HTTP 5xx, and leave unknown
copy errors terminal as `command-failed`. These source checks do not pass T004:
full run [39906968373](https://github.com/Stuhlmuller/homelab/actions/runs/39906968373)
failed at this Prometheus image without a complete receipt; the later
protected `all` run `40011909180` passed the revised catalog.

The fixed Renovate scope contains eight cataloged update digests. Publisher
fixtures reject an unreviewed scoped entry and exercise its selected-image
copy and authenticated-pull path. The workflow's exact security hash
locks the reviewed fixed-scope choices; a passing fixture does not publish the images or
validate consuming workloads.

The staged hourly Renovate runner has a credential-free config and discovery
test in `static-checks.sh`. The config test injects a cache write failure and
checks that no GitHub API request follows; live PVC-failure behavior remains
unverified. `offline-checks.sh` runs its Prometheus rule
fixture, which checks missed starts, incomplete cycles, a missing CronJob,
late prior-Job completion, and schedules before and after suspension. These
fixtures also enforce that the 15-minute allowed late start plus the 40-minute
Job runtime ends before the completion alert's 56-minute threshold and the next
hourly slot. These checks verify declared behavior. The unsuspended full
dry-run runner passed T017's 18:00 UTC scheduled discovery cycle after the
17:00 datasource mutex timeout. The 19:00 and 20:00 scheduled Jobs each
finished all eight eligible repositories with no reported errors and one
exact public canary datasource-key cache hit on distinct Pods using the same
bound PVC. After the protected `v0.0.2` release, the 21:00 scheduled dry run
hit that key, refreshed its record, and selected the new public canary branch
proposal. The [aggregate receipt](../../specs/004-run-renovate-in-cluster/dry-run-parity-receipt.md)
closes [T022](../../specs/004-run-renovate-in-cluster/tasks.md). This does not
prove general cache freshness, eligible Harbor discovery, full owner/App
policy parity, or write safety.
The alert fixture also checks a resume just before an hour boundary: it stays
quiet during the first slot's grace period and alerts if that slot is missed.
The historical cache-timing diagnostic has a separate pinned
[`renovate-cache-stats-log-test.mjs`](../../scripts/ci/renovate-cache-stats-log-test.mjs)
fixture. Run it with the installed Renovate 44.167.4 package path using the
[quickstart command](../../specs/004-run-renovate-in-cluster/quickstart.md).
It verifies the actual logger, package statistics, and cleanup messages with
cleared and stale repository context, while rejecting cache-key, URL, and
package fields in promoted records. That fixture supplies its own remaps;
the config fixture now requires runtime remaps to be absent while retaining
the pinned image, full dry-run mode, hourly schedule, and `Forbid`. Local
success proves diagnostic behavior, not live cache latency or the mutex
failure's cause. Publish only numeric aggregates from restricted logs.

The same config suite validates the retained local-cache SC/PV/PVC binding,
`acer` placement, unchanged schedule/deadline/image, initializer privilege and
credential boundaries, and preservation of the old NFS claim and staged NAS
resources. Its initializer fixture checks real warm file bytes and metadata,
symlink preservation, repeat execution, and failure on ownership/mode errors;
the root ownership syscall is simulated locally. Render both Renovate and
platform-storage and run policy checks. After protected merge, verify both
Argo Applications, exact binding and successful real initialization, then
observe distinct scheduled runs through all repositories and cleanup. See
the [reliability receipt](../../specs/004-run-renovate-in-cluster/reliability-receipt.md).
Local tests do not prove deployment, same-key reuse, or capacity recovery.

The recorded October 30 local-cache verification passed both Argo Applications,
exact storage identities, and real initialization on distinct 02:00/03:00
scheduled Pods. Each completed all nine discovered repositories exactly once
with zero exits and no error or mutex markers; both Jobs completed within the
unchanged deadline. Runtime was 304/267 seconds and cleanup 13.299/13.720
seconds, versus NFS baselines of 1,679/1,566 and 518.455/415.454 seconds.
Node observations showed Ready without pressure. This proves scoped runtime
improvement, not isolated NFS causality, same-key reuse or the separate
migration gates. Ordinary protected static and policy checks remain required.

The pinned Renovate 44.167.4 cache fixture checks local recovery from missing
and malformed package and repository cache entries. Neither fixture proves
live PVC-failure recovery. Credential transfer and temporary writer-grant
retirement are complete. Retained 17:00 logs attribute three Docker lookup
errors to one repository; that Job exited 1, its failed-Job and incomplete-cycle
alerts fired, and the 18:00 Job recovered. The protected missed-slot drill
created no 03:00 Job; `RenovateHourlyCycleMissing` fired at 03:20:47 UTC.
Recovery restored the hourly schedule at 03:35:11 UTC. The rule was inactive
by 04:00:38 UTC, and the 04:00 Job succeeded at 04:20:23 UTC with eight
repository starts and finishes, one exact public canary cache hit, and zero
errors. Correlate restricted `ERROR`/`FATAL` repository tags with final
summaries; a `done`/`exitCode 0` processing summary alone does not prove
lookup success. These results close [T045](../../specs/004-run-renovate-in-cluster/tasks.md)
without claiming a separate per-repository Prometheus alert. Live cache-fault
recovery, a declared QNAP capacity-restoration path, full parity, writer
cutover, and seven-day acceptance remain open.

Run `nix develop --command python3 -I scripts/ci/harbor-publish-test.py` for
publication gates. Its native staging test uses generated local OCI fixtures
and actual Skopeo, rejecting network transports and requiring exact root and
both architecture-child manifest digests through `dir:` staging and a second
copy. The fixture retains repeated child descriptors; omitting all-platform
copying fails the original-index digest assertion. This gate requires Skopeo,
not Docker or production credentials. It proves local staging behavior;
complete Harbor pulls, destination signatures, scans and live consumers still
require separate acceptance.

Mocked transport fixtures cover the exact OCI conversion failure at destination
upload and at alias copy after a resumed digest tag. Both require the `regctl`
fallback, unchanged root digest and alias, and a complete authenticated pull;
generic destination errors still fail closed. Alias lookup fixtures also require
one transient read to recover and an authorization failure to stop without a
retry. These fixtures do not establish that the protected full-catalog
publication succeeded. OCI-index pull fixtures also require recovery after
four classified transport failures while retaining partial content in one
temporary OCI directory, forcing recursive checks on each attempt, and
2/4/8/16-second backoff. They require exhaustion after five attempts and an
immediate stop on hard errors. Separate HTTP 5xx fixtures require a recovered
Skopeo and OCI-index pull, bounded exhaustion with the public `server-error`
category, and no retry for HTTP 404, auth or digest failures.

Enterprise image publisher fixtures also check fixed preflight, authenticated
pull, signing and cleanup failure-phase labels without exposing private output.
These local checks do not replace a successful protected four-image receipt.

The native Chainguard receipt fixture uses actual Skopeo and generated local
OCI indexes to check complete two-platform downloads with repeated child
descriptors. Its scan-client fixture requires Harbor's exact vulnerability
report negotiation header. The static gate rejects commit-status write grants
in pull-request workflows, so the trusted base receipt provenance status cannot
be forged by the ordinary lint job. These checks do not dispatch the receipt.
The trusted provenance workflow has an exact job/script allowlist and canonical
workflow hash; reviewed edits must update both and test the actual workflow.
The static secret scan derives a local system hook from the pinned pre-commit
configuration, preserving text selection and reviewed findings without fetching
remote hook environments inside offline fixtures.

`talos-harbor-mirror-credential-test.py` rejects unsafe directories, files,
profile names, inherited AWS credentials and proxies, stale main, and leaked
values while exercising the owner-only credential materializer. The Talos
regression then limits the auth patch to `robot$mirror+pull`, rejects unrelated
Harbor auth, and verifies rollback removes only that owned entry. An executable
ordinary mirror rollout requires supplied reader auth unless its captured config already has the
owned reader auth. The missing-reader fixture reaches neither Harbor receipt
checks nor candidate machine-config rendering or `apply-config`. These fixtures
do not read SSM or change a node.

The registry pre-pull fixture checks that dry-run mode does not pull, execution
checks exact reviewed `main`, already-cached digests are skipped, and a pull
without the expected cache alias fails. The live operator must still verify
both pins on all four nodes immediately before a Harbor consumer merge. See
the [Talos test](../../scripts/ci/talos-harbor-mirrors-test.py) and
[operator](../../scripts/talos-harbor-mirrors.py).

The fixed Traefik publication scope retains all-platform digest, tag alias and
fresh complete authenticated Harbor-pull checks. The Talos regression rejects scoped,
untitled and mismatched-revision run receipts as full-catalog evidence before
provenance or registry access; cluster-wide mirror verification requires
`Mirror all @ <run head SHA>` and the unchanged publication bundle. The full
workflow runs up to eight serial production jobs. Its final check requires success from the complete matrix
before the dispatch can authorize a consumer.

The full Harbor chart is rendered twice to reject randomly generated state,
then combined with the owned manifests to validate prerequisite references and
sync ordering. A narrow policy exception accepts only the six exact empty or
public-configuration Secret payloads emitted by chart 1.19.2; actual credential
data or an added field still fails the raw-Secret gate.

## Task lifecycle verification

The [read-only GitOps verifier](../../scripts/verify-gitops.py) binds Application
source comparisons to an exact homelab revision, checks Deployment convergence
and ReplicaSet/Pod ownership, then rechecks for drift. Last successful operation
revisions are separate because unchanged manifests need no new apply.
Its [failure fixtures](../../scripts/ci/verify-gitops-test.py) run in the existing
offline gate. The receipt explicitly excludes service-specific acceptance.
The [lifecycle runbook](../../docs/autonomous-task-lifecycle.md) requires that
acceptance before closure and retains blocked handoffs outside the cluster.
Prometheus's OutOfSync annotation routes operators to the same recovery path;
its loaded-rule API check is distinct from controller health.

## Mastodon activation gates

The [offline checks](../../scripts/ci/offline-checks.sh) exercise the Ruby launcher,
idempotent owner bootstrap, routes, fixed SMTP injection and conflict-safe public
DNS helpers. Canonical workflow security hashes include the SMTP and DNS lanes;
the DNS job installs Nix and runs both kubeconfig setup and publication inside
the pinned shell. These fixtures do not contact SMTP or publish DNS.

The [scheduled verifier](../../clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml)
runs at 03:35 America/Los_Angeles after the backup execution window. Kustomize
copies that same isolated template into `mastodon-restore-verification-v2` for
immediate verification. The route/recovery fixtures check template equality,
schedule, read-only backup access, disabled API-token mounting, and absence of
production database or credential mounts. The verifier checks the dump checksum,
restored schema, owner and media catalog; failures cannot report success.

These declarations and fixtures are not live recovery receipts. Job outcomes
record individual database rehearsals; they do not prove media-file or stable-key
recovery. Protected CI and GitOps own delivery conditions. Login, SMTP, public
HTTP, WebFinger, media and streaming remain distinct runtime observations.
The DNS workflow checks Mastodon and the shared connector Synced/Healthy at
its reviewed revision; this page adds no separate activation approval.
See the [Mastodon runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/mastodon/README.md).

## Reviewed secret-scan findings

The separately pinned Checkov hooks (3.2.495) and Nix static gate (3.2.529) share
[`checkov-reviewed-findings.py`](../../scripts/ci/checkov-reviewed-findings.py).
Reviewed public identifiers and synthetic fixtures are bound to exact repository
paths, check IDs, value fingerprints and occurrence limits in
[`checkov-reviewed-findings.json`](../../scripts/config/checkov-reviewed-findings.json).
A copied value in another file, changed value or extra occurrence needs review.
Unreadable, non-UTF-8 or over-5-MB inputs fail before Checkov can silently skip
them. Malformed reports, parser failures and scanner failures remain blocking; a valid
pinned zero-finding report is accepted. Raw diagnostics stay in private temporary
files; public output contains only check IDs, paths and line numbers.

Static scanning uses tracked regular files, matching the hooks' symlink exclusion.
The older Checkov baseline is not used for these secret exemptions because its
matching does not bind a finding to its reviewed path. Two exact Terragrunt files, `IaC/root.hcl` and the operator
`entra-emergency-global-admin/terragrunt.hcl`, use native syntax unsupported by
Checkov's Terraform parser. Only the Diff hook routes these to the existing
Terragrunt format/parser check and static native HCL validation. The Secrets hook
and static secret scan still inspect both; all Terraform modules and other HCL
files retain their Diff scans. No backend key or emergency-admin guard is changed.
Remove this narrow compatibility split when the pinned parser supports both.
The Diff hook also routes exactly
`docs/examples/octelium/homelab-services.yaml` to its existing native Octelium
parser/CEL and multi-document YAML checks. Checkov mistakes its `Resources`
attribute names for CloudFormation and rejects the valid document stream. The
Secrets hook still scans the complete catalog; no scanner diagnostic is ignored.
The Cordium controller image reports bounded main-loop progress through its
read-only health command; it never restarts active jobs. Activation and live
probe behavior remain separate rollout acceptance.

### Harbor runtime audit follow-up

The [November 2 compatibility job](https://github.com/Stuhlmuller/homelab/actions/runs/41383677711/job/125083851520)
passed its 14 audit fixtures, then failed the actual image audit with
`validation:remediation`. The
[audit validator](../../scripts/ci/harbor-core-scan-check.py) rejects matches
reported as fixed or with available fix versions. Package-specific details
were deliberately withheld, so the affected component is unconfirmed.
Reproduce the protected Linux audit privately, identify the package and fixed
version, then deliver the image correction and rerun the complete audit. Do
not waive the finding or infer runtime clearance from passing fixtures.

## Runtime image ownership

The offline suite exercises native HCL, shared-unit rendering, and
Renovate/Harbor ownership policy. The
[manual provider fixture and chart render](../../specs/20261117-050238-mutable-image-digests/quickstart.md)
cover digest preservation, conflicts, temporary handoff, and permanent removal.
See the [operator guide](../../docs/argocd-image-updater.md) for enrollment and
live workload acceptance.
## Uptime Kuma validation

Run from repository root in the pinned Nix environment (it supplies `promtool`):

```sh
python3 -I scripts/ci/uptime-kuma-check.py
python3 -I scripts/ci/uptime-kuma-check-test.py
node --test scripts/ci/uptime-kuma-test.js
python3 -I scripts/ci/uptime-kuma-backup-test.py
```

Catalog checks reconcile app ownership/lifecycle and reject missing coverage,
unsafe targets and cadence claims that disagree with committed scrape sources.
Real Prometheus evaluation tests the 15-second source boundary: age 30 is
eligible, age 31 is stale. Native adapter tests cover ownership, duplicate
preflight, uncertain adds, settings retention and serialized repeatability.

Disposable pinned-image integrations require Docker:

```sh
bash scripts/ci/uptime-kuma-integration.sh
bash scripts/ci/uptime-kuma-backup-integration.sh
```

They exercise real native login/configuration, three observations, controlled
failure/recovery, rejected 401/302 and malformed health data, plus read-only WAL
backup and native restored identity/history. The restore fixture keeps network
access enabled: an unfenced healthy-to-down control must emit probes/webhooks;
the fenced clone must emit none for at least two configured intervals. Actual
pinned updater/tunnel guards have positive/negative counters. Schema, settings,
activation, environment, archive, cleanup and bounded-memory failures are tested.
A network-none restore alone does not prove deployment execution fencing.

Publication must establish the exact fixed `uptime-kuma` image scope before
consumer delivery. Targeted Terragrunt tests check prerequisites and SSM-before-
Application ordering; chart/overlay renders and policy checks cover mounts,
identity and private routes. Local successes do not establish live uptime.
Follow [the runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/uptime-kuma/README.md) and
[feature acceptance guide](../../specs/20261116-210437-uptime-kuma/quickstart.md)
for exact-revision private login, catalog observations, controlled recovery,
repeat reconciliation, replacement continuity and actual backup/restore jobs.
Record unhealthy targets as findings rather than weakening predicates.

## AdGuard rollout and DNS activation

The [AdGuard runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md) separates
source validation, rollout, direct acceptance and normal-client acceptance.
Offline checks cover manifests/init, live-evidence validation, exact saved-plan
cutover/rollback, protected recovery boundaries, routes and targeted
Terragrunt apply. The required repository job also runs the pinned AdGuard Docker
fixture against synthetic DNS/filter servers, including cache failure, privacy,
replacement and fresh restore. `bind.dnsutils` supplies the same `dig` used by the
operator checker. Synthetic tests do not prove Harbor publication or live access.

Live acceptance requires the published pinned image, current GitOps resources,
online operator-owned proxy, both DNS transports, private names, authenticated HTTPS
administration and protected-source recovery. The DNS cutover helper binds a
fresh administrator saved plan to observed service/peer/source/configuration and
live policy. Rollback excludes AdGuard health dependencies. Native client mode
currently supports macOS and records daemon/exit-node metadata; direct queries
cannot count as normal-client or exit-node proof. These live gates remain pending.

The [split resolver preflight](../../specs/20261115-185603-adguard-tailnet-dns/quickstart.md#split-resolver-exit-node-preflight)
reads the exact-main policy, private saved plan and live DNS. It accepts one
in-place exit-node flag repair and only its matching inverse refresh drift.
It reports plan readiness without applying or recording a cutover receipt.

### Source-only Application stack refactors

The Mastodon release preflight can prove equivalence for a `stack.hcl` change or
an `IaC/root.hcl` change without Mastodon-specific edits. Terragrunt generation
and rendering at the merge base and PR head must produce identical module
files, declared inputs, backend and provider config, and normalized dependency
edges. Changed workload files, missing evidence, or any runtime contract
difference retain the Synced/Healthy, backup, and restore requirements.
The comparison also evaluates shared roots and templates. Negative tests cover
manifest, dependency, backend, provider, and module changes. Shared
root, template, and module edits trigger protected preflight. Equivalence
supports the current local Application root module. Unsupported JSON or
generated variables, indirect file or module inputs, extra arguments, and hooks
fail closed.
The existing apply guard is matched exactly and its script contents are compared.

On 2026-11-18, PR #1866 found Mastodon `OutOfSync` but `Healthy` against main
`6f8112890`; three Deployments were out of sync and the live web replica count
was zero. Image pins matched source. No workload was changed by this layout
refactor. Follow-up: inspect the existing workload pause/drift ownership and
reconcile through reviewed GitOps before a runtime change; the live release
gate continues rejecting that baseline for material changes.

### Application plan API concurrency

The [PR plan runner](../../scripts/ci/terragrunt-plan.sh) limits Application
registration plans to two concurrent units. Runs at eight concurrent units
intermittently failed Kubernetes OpenAPI discovery through the CI API proxy
(connection resets and deadlines across different units). This reduces discovery
pressure while preserving every selected unit, plan policy, and failure status.
AzureAD planning retains its separate concurrency limit.
