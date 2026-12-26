---
type: operation
title: "Validation Gates"
description: "Static, policy, render, secret-scan and live acceptance gates for homelab workloads."
tags: [operations, validation]
sources:
  - id: openwiki-source-3b9a4d642a8fbbac6cbed98b
    resource: repo://.checkov.baseline
  - id: openwiki-source-5639384dcb82d59768eb1132
    resource: repo://.github/workflows/harbor-core-images.yml
  - id: openwiki-source-bb8a89652a59628537fcc9b2
    resource: repo://.github/workflows/harbor-mirror.yml
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-664c834cf8c51093d63fbef4
    resource: repo://scripts/litellm-provider-credential.py
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-7f1128611d8d832ea8e26c38
    resource: repo://.github/workflows/validate.yml
  - id: openwiki-source-55e66a93073b222af31dbd6b
    resource: repo://clusters/homelab/talos/patches/nix-builder-seccomp.yaml
  - id: openwiki-source-d776ebf3a4d179a97fb3c239
    resource: repo://builds/harbor-core/build.sh
  - id: openwiki-source-5a4bc495baa769b6a5e9cae2
    resource: repo://builds/harbor-core/csrf-compat_test.go
  - id: openwiki-source-8ab7fab142e4f564e8f17f97
    resource: repo://builds/harbor-core/Dockerfile
  - id: openwiki-source-7f3d62c5274e4d54f118326a
    resource: repo://builds/harbor-core/patches/0006-proxy-manifest-digest.patch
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
  - id: openwiki-source-58caddf8069d72479935ea1e
    resource: repo://openwiki/runbooks/fleet-free-entra.md
  - id: openwiki-source-0f74d31324e8c8db68700f72
    resource: repo://clusters/homelab/apps/istio/upgrade-1.28.10.json
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-4fbefc48f7f8bb8df22af69f
    resource: repo://clusters/homelab/apps/nix-builder/deployment.yaml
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
    resource: repo://openwiki/runbooks/traefik-cutover.md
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
    resource: repo://openwiki/guides/ci-cd.md
  - id: openwiki-source-95ccd2be90fc4c1345dfbda6
    resource: repo://openwiki/evidence/acer-cordium-capacity-2026-10-17.json
  - id: openwiki-source-2d23b8001d89196fa1eba48a
    resource: repo://openwiki/evidence/harbor-core-advisory-assessment-2026-10-11.json
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://openwiki/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://openwiki/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://openwiki/guides/harbor-image-mirroring.md
  - id: openwiki-source-e6fd9160ab2341143a5d45c8
    resource: repo://openwiki/guides/image-egress-hardening.md
  - id: openwiki-source-e081ebe342fc946979516883
    resource: repo://openwiki/guides/nix-builder-seccomp.md
  - id: openwiki-source-1247eded2dab9841fec2a345
    resource: repo://openwiki/guides/nix-cache.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://openwiki/guides/openclaw-enterprise-rollout.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://openwiki/guides/runtime-isolation.md
  - id: openwiki-source-b1ffa4114052aa5dfacab93d
    resource: repo://openwiki/guides/talos-control-plane-maintenance.md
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
    resource: repo://openwiki/exec-plans/active/renovate-in-cluster.md
  - id: openwiki-source-111e7fc5206f50a28e4daf9c
    resource: repo://openwiki/runbooks/feature-validation/retire-public-app-dns-cutover.md
generated: { by: "codex", at: "2026-10-30T03:10:21.033Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Validation Gates

## Default Gate

Run the smallest validation that proves the change and record unavailable
checks in the PR or final response.

Use the [validation runbook](../guides/validation-runbook.md) for direct HCL, Helm, and Kustomize checks.

Codex review is optional on `main`. A missing or pending review does not
block merging unless the target branch's live rules require `Codex Code Review`.
See the [CI/CD security model](../guides/ci-cd.md#security-model).

The [Descheduler companion](../../clusters/homelab/apps/descheduler/networkpolicy.yaml)
selects the chart's account and Pod labels. Check the rendered identity and
the exact health and API ports. A successful cadence test still requires
live verification of the next scheduled Job and its policy verdicts.

After a [maintenance hold](../runbooks/descheduler.md#temporary-enrollment-hold),
compare the live CronJob with its pre-hold spec. The chart can omit the
false suspension flag, leaving a temporary field owned by the operator.
Check the actual flag, freshness monitor and scheduled Jobs even when
Argo CD reports Synced.

The [Compass template](../../clusters/homelab/apps/homepage/templates/deployment.yaml)
opts the existing dashboard into balancing. Check the effective Image Updater
override and compare the running image digest before and after rescheduling.
Require a Ready `compass` Service endpoint and HTTP 200 on the private
`/api/healthcheck` route. Suspend balancing and remove the template label
through a reviewed change if recovery fails. Keep the runtime override intact.

Before enabling the CronJob, the protected Terragrunt Apply runs the
live-capacity check against fresh node, Pod, lease, Job and kubelet evidence. The check includes the rendered job
that activation will schedule. Its 256 MiB Pod requires an eligible
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` node. Only those hosts
reserve the Job budget. The small worker still needs capacity for an
incoming portable Pod. The check rejects unsettled placements, stale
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
Verify signed cache publication by substituting the output into an independent
Nix store. Measure memory over a complete build.

The bounded attempt on `af18e0e6` passed private loopback setup but failed at
Nix sandbox `pivot_root` before either offline check ran. No signed outputs
were published; independent inspection found the lock and workspaces gone,
four Ready nodes, and a 1,012 MiB memory peak below the 1 GiB limit without
OOM events. The failure identified the operation, not its enforcement cause.
That attempt release was exhausted before the separately approved profile
recovery below. See the [dated incident](../guides/nix-cache.md).

The dated [post-rollout receipt](../guides/nix-builder-seccomp.md#verified-rollout-publication-headroom-hold)
records exact Argo revision `6dd7b02c`, a Ready replacement Pod and matching
running OCI profile, capabilities, sandbox/signature settings and actual 1 GiB
cgroup limit. At 2026-10-13 05:09 UTC, publication preflight still failed:
the selected worker had 1243.4 MiB measured headroom against the 1536 MiB guard.
No publication command or build attempt had run at that receipt; the newly
approved retry was still unused. Wait for fresh natural headroom and a separate release, or obtain
explicit approval for a concrete protected capacity change. Never lower the
guard, alter other workloads, restart Pods or reclaim host caches ad hoc.
That historical hold did not establish signed publication, warm-CI substitution
or full-check capacity. The later [signed publication and warm CI receipt](../guides/nix-builder-seccomp.md#signed-publication-and-warm-ci-receipt)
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

Synthetic retirement units reuse the canonical Kubernetes and Helm connection
configuration. Encrypted-state retirement remains gated on the decoder work in
[PR #837](https://github.com/Stuhlmuller/homelab/pull/837).

For most repo changes, start with:

In CI, `validate` checks whitespace from the event's pull-request base or push
`before` SHA to `HEAD`, using the empty tree for a new-branch push. This checks
changed lines even in the clean checkout.

Operator-owned AWS bootstrap units require a focused backend-free validation
and an administrator-authenticated plan before apply:

```sh
cd IaC/homelab/us-west-2/operator/github-actions-role-policy
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable init -reconfigure -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable state list
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-operator.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
AWS_PROFILE=<administrator-profile> terragrunt --log-disable plan \
  -out="$plan_dir/plan.out" -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable show -no-color "$plan_dir/plan.out"
```

Follow the [role handoff](../guides/operator-infrastructure.md#role-state-handoff)
for the existing role and its attachment. Require the
[saved plan checks](../guides/terragrunt-pipelines.md#saved-plan-policy)
before applying either unit. Do not change the External Secrets identity.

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

Conftest allows the reviewed Seerr pilot Gateway only with its exact HTTPS
listener, same-namespace routes, and local EnvoyProxy reference. It checks the
referenced EnvoyProxy declaration for a standalone Tailscale LoadBalancer with
NodePorts disabled. Other external Gateway resources still follow the existing
access-plane policy. Verify the generated Service and source isolation on the
live cluster before DNS cutover.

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
readiness, real mesh application access, Fleet device check-in, and an
uncached Talos registry pull from every node. Converge the exact LAN, bridge
and overlay source policies before host-only node migration. A successful
mapping or loopback preflight leaves the node's SNAT path unverified.
Verify public callback admin and root denial off mesh. Require fresh signed
delivery for the affected enabled GitHub callbacks under their
[acceptance gates](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback),
including the separate activation gate for n8n's signed replacement.
The network peer gate also checks Policy Bot's dedicated tokenless identity,
exact gateway/Traefik principal grants on TCP 8080, strict mTLS, and negative
cases for default identity, widened source/port, and permissive mTLS. A local
render pass does not replace the fresh signed-delivery rollout gate.

Verify affected protected CI workflows through the [Tailscale Kubernetes API
proxy](../guides/ci-cd.md#kubernetes-ci-access). Check scoped OIDC identity,
DNS and API reachability, and Kubernetes authorization. The plan identity
must pass a server-side dry run and receive the expected denial for the real
no-op write. The apply identity must prove its protected administration
binding. Local fixtures and HTTP health alone leave those live gates open.

The earlier CoreDNS switch used a temporary private TLS grant on 8443 for the
exact Octelium bridge principal. The [grant and bridge were
removed](../runbooks/tailnet-ingress.md#security-and-rollout-gates). Verify
current Traefik identities, listener boundaries and authenticated app access
after CoreDNS changes. Keep the separate operator connectivity checks where
operator access is affected.

The Talos helper regression covers full active/persistent resource capture,
additional-document divergence, a normal STATE-only boot with active version 1,
missing persistent after a later active change, duplicate resources, read failure,
and missing active config. Those checks repeat before and after apply while
preserving the node identity, configuration-scope and no-reboot gates.

**Kagent peer fixtures**

**Paused media reconciliation**

Before an authorized restart, qualify one backend at a time. Verify ambient
enrollment, strict mTLS, the existing clients' ALLOW rules, and remove legacy
plaintext reconciliation grants. A first ALLOW policy can block other clients.
Apply destination grants before the Job and test both the permitted port and
a denied identity. Bazarr validates keys against Sonarr and Radarr. Cleanuparr
also needs a read-only PostgreSQL query from an init container. Verify tunnel
readiness during init before enabling that hook. Maintainerr only contacts
its own API. On failure, stop the hook, wait for its Pod to exit, then revert
its grants and account without changing shared policies or storage.

The private DNS readiness checker accepts AFFiNE HTTP 500, 502, or 503 and
legacy OpenClaw HTTP 500 or 502 only when each reviewed declaration and live
Deployment specify zero replicas and no live replicas remain. The [routine
route check](../guides/networking-tailnet-ingress.md#routine-route-verification)
reports HTTP 502 or 503 for paused Bazarr, Cleanuparr, Dispatcharr,
Maintainerr, Immich, Radarr and Sonarr only after verifying the route, source,
live Deployment, Service, absence of Pods and empty owned EndpointSlices.
Routine checks report unexpected backend status codes after probing the
remaining hosts. The staged Enterprise Agent wildcard still returns 502
while its API is absent. Keep that failure visible until authorized activation.
These exceptions establish routing while the backend is stopped. Deployed
Traefik routes and TLS must match the reviewed checkout.
`--retire-private --check` probes the current routes from the original
migration inventory after filtering retired private names. Routine `--check`
also includes the current private-only names. The Enterprise Agent probe uses
an `agent-<32 hex>.agents.oce.stinkyboi.com` host matching Traefik's router
and rejects an edge 404. Enterprise backend readiness is a separate rollout
gate.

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

The [Tailscale proxy image checks](../guides/networking-tailnet-ingress.md#tailscale-proxy-image-migration)
cover both container images, the shared digest, cache use and scoped pull
reader. The [n8n callback](../guides/networking-tailnet-ingress.md#n8n-webhook-callback)
and both GitHub callbacks select the class independently. The private
Traefik Service uses the same class for its main and init containers.
The signer retains its dedicated class. Verify
device identity, image digest, private-route denial and the Cilium endpoint
after adoption. Keep webhook registration unchanged.

The [Connector](../../clusters/homelab/apps/tailscale/exit-node-connector.yaml)
also uses the Harbor proxy class. Compare the subnet and exit routes with
their approved values and keep the protected route checks in place.

The earlier Phase 2a cutover retired the public DNS restoration workflow and
helper, changed internal CoreDNS routing, and introduced n8n's Funnel URL.
Verify Funnel readiness before n8n changes `N8N_WEBHOOK_URL`, because startup
can register hooks. Follow the current [DNS preparation and verification
boundary](../guides/networking-tailnet-ingress.md#dns-model) and the callback
acceptance gates. The former Cordium CI runner and workflows were
[retired](../guides/cordium-ci.md). Dedicated Cordium catalog retirement and
separately owned operator access are independent of hosted workflow
acceptance through Tailscale.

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

After retiring Flannel, the
[service replacement gate](../runbooks/cilium.md#stage-service-replacement)
requires the manual four-file registration over the successful steady sync,
no temporary labels or NodeConfigs and both Cilium DaemonSets on manual
restart. The existing protected route job checks the new baseline with
`--inspect-staged-replacement`. Keep kube-proxy, Multus and Istio running
during qualification and verify the private receipt before activation.

After proxy retirement the [policy audit gate](../runbooks/cilium.md#stage-policy-audit)
uses `--inspect-staged-audit`. It requires a successful replacement sync,
the five-file candidate, both legacy DaemonSets absent, the five remaining
network DaemonSets ready and the original route checks. A new protected
receipt is required. Audit verdicts cannot prove effective denial.
Check [each running agent](../runbooks/cilium.md#verify-the-effective-agent-policy-mode)
against its rollout position. Compare endpoint readiness and filtered
verdicts with fresh traffic from the same workload identity.
Use the [per-node Service comparison](../runbooks/cilium.md#verify-the-service-backends-on-each-node)
to check Cilium frontends and active backends against Kubernetes. Verify
the private ingress NodePort independently of DNS and keep the normal
DNS and TLS checks in the same acceptance window.

The trial applies the reviewed [NodeConfig](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/node-migration.yaml)
and checks a fresh Pod's IPv4 route MTU and unfragmented UDP send.
Confirm the [physical MTU](../runbooks/cilium.md#verify-the-physical-mtu)
and actual application traffic separately. A successful local send alone
cannot prove delivery to a remote peer.

For an [in-place CNI handoff](../runbooks/cilium.md#in-place-handoff),
add `--allow-downtime` to the local first-worker `--check`. This read-only
mode reports application impact without requiring surviving endpoints or
running a drain dry run. It retains source, overlay, node, DaemonSet and
AgentBox checks. Inspect active Jobs, terminating Pods and claim bindings.
Confirm QNAP writer ownership and backups independently. A Bound claim with
Retain does not fence writers. The mode cannot initiate an evacuation.

The read-only [Octelium Service inventory](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/scripts/network-policy-octelium-service-inventory.py)
joins complete namespace Service, Pod, and EndpointSlice snapshots to the 25
source-declared emergency Deployments. Offline fixtures cover stale Service
UID ownership, false Ready endpoints, selector drift, and fallback loss. Its
sanitized output stays `admission: unproven` without a reviewed exact
54-Service baseline, direct-path probes, and protected CI checks.

The [Cordium expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json)
binds three complete policy shapes to pinned `v0.12.7` constructors. The
[Octelium fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium/generated-networkpolicies.json)
adds four Genesis policies from pinned `v0.35.0` constructors. The
[Octelium Enterprise fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json)
binds the remaining ten policies. Inventory tests compare all 17 complete
expected specs. This is source review, not a pinned generator-binary render
or live traffic result.
The pinned `ws-main` and `svc-upstream` constructors admit public IPv4 and
IPv6 on all ports without a public-egress input. Additive NetworkPolicies
cannot narrow those rules. Patch the owning generators upstream or build
reviewed forks, publish and pin corrected images, refresh fixtures from actual
generator renders, then qualify required destinations and private-range denial
on an isolated canary before enforcement. See the
[policy review](../evidence/openclaw-enterprise-policy-review.json).

The `image-policy` job in the same workflow runs a disposable Kind admission
check. It verifies that the shipped `Warn, Audit` binding admits public images
with warnings across regular, init, and ephemeral containers, then separately
tests the checked-in `Deny, Audit` binding for `home-assistant`, `immich`,
`nofx`, and `sure`. That scoped test covers Pod create, init containers, updates,
and ephemeral containers, plus a non-Pod resource in every selected namespace
and an unselected namespace.
It finally tests an isolated temporary full-cluster `Deny` binding; that binding
is fixture only. Live audit inventory and authenticated Harbor/node-pull proof
remain required before expanding production enforcement.

The earlier ingress cutover utilities have focused static tests for DNS ownership,
Mac credential/profile preservation, bounded same-profile reconnect and carrier
rollback, non-executing webhook
preflights, and fresh delivery receipts. The current resolver handoff uses the
observed `tailnet-dns` Service IP, direct UDP/TCP checks, owner restricted
nameserver setting, and then normal client DNS and HTTPS acceptance. The
[staged cutover](../runbooks/traefik-cutover.md) retains old access
until replacement acceptance.

### Tailnet DNS resolver handoff

After Argo reports `tailnet-dns` Synced/Healthy, verify its observed Service IP
and online proxy identity. Follow the [direct resolver
procedure](../guides/networking-tailnet-ingress.md#direct-resolver-verification):
probe A and AAAA for the current Traefik Service allowlist over UDP and TCP,
including a concrete Enterprise Agent wildcard child. Compare public apex
MX/TXT and an unrelated public name. Verify ordinary client DNS and canonical
HTTPS separately.

### Public app subdomain retirement

The [October 25 cutover](../../specs/005-retire-public-app-dns/tasks.md)
retired 26 non-apex public owners drawn from the original 27-name inventory.
That receipt covers the historical targets, including the Cordium wildcard
and its sampled child. The current private resolver checks use the active
Traefik Service inventory.

The [current cutover contract](../runbooks/feature-validation/retire-public-app-dns-cutover.md)
supports read-only preparation and verification while the execution path lacks
required private DNS validation. From reviewed `main`, run the scoped fixtures
and retain the exact-owner Cloudflare baseline, previous maximum TTL and each
off-tailnet caller decision in private evidence. Inspect the paginated public
zone for child delegations and covering wildcard NS and address conflicts.
Require complete, consistent evidence, confirmed Cloudflare delegation,
ready DNS-01 and matching issuer and solver references. Preserve public apex
and mail records, DNS-01 records, active shared connector names and unrelated
owners.

For names already retired, use the recorded previous maximum TTL and verify
that public A/AAAA/CNAME answers remain absent through authoritative and public
recursive resolvers. Recheck ordinary mesh DNS and canonical HTTPS for the
current inventory. Recover the owned private DNS path through GitOps.

The runner pins the authenticated `homelab-ci-api` service, including the
maintenance DNS checks and the protected AdGuard recovery allowlist. The
access check requires matching ProxyGroup URL, tag, class, authenticated mode
and readiness before checking the scoped identity. There is no runtime
fallback. Preserve the direct LAN recovery path. See the
[rollback procedure](../guides/ci-cd.md#dedicated-ci-api-proxygroup).

## Entra owner conversion and Octelium identity checks

The staged `homelab-ci-plan` policy has offline fixtures for reads, dry-run
writes, live-write denial, and subresource denial. These source checks do not
prove live Octelium enforcement or issue a plan credential.

The one-off owner-conversion helper and fixture have been removed. The
recovery-admin plan test still keeps its unit disabled by default and rejects
unrelated provider actions. Immutable-ID OIDC checks remain active; cleanup
does not resolve the federated owner target or establish a successful login.
See the [provider contract](../guides/entra-terraform-provider.md) and
[Fleet runbook](../runbooks/fleet-free-entra.md).

## GitHub Workflow Checks

Repository PR workflows run across base branches and run again when a PR
is retargeted. Existing path filters still apply. GitHub Actions environments
control branch eligibility for deploys, status publishers, and releases. The
`homelab-production` and `release` environments allow only the exact `main`
branch. See [GitHub configuration](../guides/ci-cd.md#github-configuration).

When a newer update triggers the same PR check workflow, GitHub cancels its
older queued or running run. Terragrunt and Release are exempt.
See [superseded pull request runs](../guides/ci-cd.md#superseded-pull-request-runs).

Static validation creates a private temporary Terragrunt download directory
outside the checkout and removes it on exit. The cache location is inherited by
child fixtures; it does not change infrastructure inputs. The artifact scanner
still rejects saved plan/state files in ignored checkout paths. See the
[validation runbook](../guides/validation-runbook.md).

The required `validate / repo` job runs offline validation on every PR and push
to `main`. The repository job also runs static policy and security checks on
PRs, including forks and changes outside the live plan scope. The credentialed
Terragrunt plan runs only on eligible same-repository PRs targeting `main`.

A September 26 protected squash was blocked by an unsigned ancestor despite a
verified tip. Check GitHub's verification for every PR-introduced commit.
Authorized signed-history repair must preserve a backup ref and exact content,
use `--force-with-lease=<ref>:<expected-old-head>`, then rerun exact-head CI and
obtain fresh approval; never bypass protection. See
[GitHub's signed-commit rule](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-signed-commits).

Cordium identity retirement requires removing both `cordium-check.yml` and
`cordium-login-denial.yml` in the reviewed retirement commit. The offline
retirement check rejects either remaining dispatch before any client access.

### Chainguard Actions

GitHub workflows pin their Chainguard Actions references by full commit SHA.
Checkout, artifact publication, AWS credential setup, CodeQL, and linting
retain explicit reviewed versions. Semantic-release uses the Node runtime
selected in its workflow and the integrity-locked root `package-lock.json`.
The serialized publisher runs on pushes to `main` and receives the release
token. The [release contract](../guides/ci-cd.md#release-publication)
includes a disposable Git-remote test for preview, intervening commits, and idempotence.

GitHub hosts the Ubuntu runners. Super-Linter's
[hardened manifest](https://github.com/chainguard-actions/super-linter-super-linter/blob/bf49e660c836f9c76777ae48293f937565e314d7/action.yml)
runs the upstream GHCR container pinned by digest. Other actions use
JavaScript or composite steps.

Before enabling CI, confirm the repository owner's Chainguard Actions entitlement;
its status has not been verified locally. GitHub's repository policy was checked:
Actions are enabled, all publishers are allowed, and SHA pinning is required.
See the
[vendor prerequisites](https://edu.chainguard.dev/chainguard/actions/overview/).
Review each pinned `source.json`, `action.yml`, and `HARDENING.md` when updating
Chainguard Actions.

Keep the artifact-upload prohibition effective for both upstream and Chainguard
names in `policy/workflows.rego`. Refresh the exact workflow security hashes only
after reviewing the full definitions. Validate with `actionlint`,
`conftest verify --policy policy`, workflow policy evaluation, and the static
gate. GitHub execution remains the integration check; rollback restores the
previous action references and their matching workflow security hashes.

### Workflow security contracts

The required CI `repo` job runs offline and static checks. All Terragrunt Apply
modes verify the requested SHA and current main without repeating that suite.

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
error recurs, follow the [recorded recovery finding](../guides/ci-cd.md#harbor-provider-plan-blocker-observed-october-7-2026-utc).
The separate reviewed owner operator plan later applied, with fresh owner
Octelium sessions verified before and after the mail change. The old SMTP alias
remained secondary, so the pilot rename was not retried. This operator execution
does not satisfy or bypass the protected CI plan gate; see the
[dated migration outcome](../runbooks/fleet-free-entra.md#owner-address-migration-alias-release-blocked).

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
maintained images. See [private-image bootstrap](../guides/nofx-private-images.md).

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
and pull requests targeting `main` and on its weekly schedule. It runs
separate buildless `actions` and `python` analysis jobs. The Python job is
named `CodeQL Python` to avoid colliding with the hosted Code Quality job
`Analyze (python)`, which does not appear on the observed fork PRs.
It runs the `security-and-quality` query suite for security, reliability and
maintainability analysis; this is not a claim of identical hosted Code Quality
coverage. Both jobs analyze the event checkout without repository build scripts.
Automatic CodeQL security setup remains disabled by the organization security
configuration; this checked-in workflow owns security analysis. Hosted Code
Quality is a separate producer and remains unchanged.

For docs-only or wiki-only changes, run the OpenWiki navigation check plus
focused Markdown and whitespace checks when the infrastructure graph is untouched:

```sh
git diff --check -- AGENTS.md openwiki/guides/homelab-onboarding.md openwiki .agents/skills
rg -n \
  "password|token|secret|api[_-]?key|PRIVATE KEY|BEGIN CERTIFICATE|kubeconfig" \
  openwiki .agents/skills
```

## Kubernetes Source Checks

The [AFFiNE checkpoint](../guides/affine-checkpoint.md) checks the stopped writer,
three PVC/PV bindings and restored workspace blobs. CI exercises negative cases
for a live writer, jobs, writable reader mounts, unsafe archives and missing blobs.

The [Langfuse probe policies](../../clusters/homelab/apps/langfuse/networkpolicy.yaml)
select web, worker, Valkey and ClickHouse separately. Match the ambient
kubelet source `169.254.7.127/32` only on TCP 3000, 3030, 6379 and 8123
respectively. Check live Pod labels and named probe ports after chart changes.
Verify fresh probe verdicts at each endpoint and stable readiness before
enforcing. An exec probe on PostgreSQL requires no network grant.

Use the renderer that matches the changed source:

```sh
kubectl kustomize clusters/homelab/apps/<app>
kubectl kustomize clusters/homelab/platform/<service>
helm template <release> <chart> -f clusters/homelab/apps/<app>/values.yaml
kubectl diff --server-side -k clusters/homelab/apps/<app>
```

For image automation changes, render the retirement source, validate Renovate,
and confirm no image bypasses digest policy:

For `platform-dns` changes, render the overlay and compare upstream answers
before rollout. After Argo CD syncs, verify CoreDNS contains the intended
resolvers and a workload pod receives a public answer rather than a sinkhole:

```sh
kubectl kustomize clusters/homelab/platform/dns
dig +short A iptorrents.com @1.1.1.1
kubectl -n kube-system get configmap coredns -o yaml
kubectl -n media exec deployment/prowlarr -c app -- getent ahostsv4 iptorrents.com
```

## Dormant Octelium resource-store capture

## Octelium Cutover Checks

The [historical cutover checks](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/openwiki/operations/validation-gates.md#octelium-cutover-checks)
cover the retired Octelium installation. The [retirement runbook](../runbooks/octelium.md#application-retirement)
records the named Application removals and retained storage.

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

Exit `0` means no in-window signatures; `1` means a matching failure; `2` means
invalid or incomplete input. The helper checks `(end - 24h, end]`, matching
Prometheus range boundaries, with nanosecond precision. It accepts UTC `Z`
timestamps from `kubectl logs --timestamps` and complete CRI `F` records from
Talos. Malformed timestamps, partial CRI `P` records, unreadable/empty files,
compressed files, symlinks, nested directories, and an empty inventory fail
closed. The file type and size checks use one lookup per input without
following symbolic links. Keep only the uncompressed log files in this
private directory.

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

The protected PR plan requires the `homelab-plan` Entra identity for affected
AzureAD units. Missing client and tenant selectors or an incomplete OIDC
session fail the plan.

CI uses `terragrunt find --filter-affected` for PR plans and full production
applies. Terragrunt discovers changed units from generated inputs, shared HCL,
and local module sources. A changed catalog unit also selects its deployed
instances. Exact paths keep each active phase in its assigned scope and keep
saved plans in the current checkout for Conftest and apply.

For an Application description change, compare the rendered `spec.info` against
the protected plan and verify that the plan updates only the intended info fields.
After the approved registration apply, read back `spec.info` on the existing
Application and check its sync and health. Preserve any planned workload pause
through that verification.

Deleted-unit handling compares tracked units and explicit-stack paths at
the base and head revisions. A catalog migration that preserves the state
identity keeps that state. Retirement requires Terragrunt to discover a unit
whose historical state identity is absent at the head revision. Full apply
requires AzureAD credentials when its selection includes an AzureAD unit.

Production applies resolve their affected-unit base from the newest successful
historical push apply or `Full apply @ <sha>` dispatch. An older `Full @ <sha>`
dispatch qualifies only when its workflow revision predates the
`existing_argocd_only` input. Existing-only, targeted, retirement and backup
storage dispatches leave that checkpoint in place. If the full saved plan would
create an Application, use its reviewed targeted activation first. A missing,
unreachable, or non-ancestor result fails closed so an
apply cannot become the new successful checkpoint while skipping an unknown
deleted-unit range. Manual-dispatch secret scans cover `HEAD^..HEAD`; the
working-tree Gitleaks scan still covers the complete checkout.

On October 7, [full apply run 37586972225](https://github.com/Stuhlmuller/homelab/actions/runs/37586972225)
succeeded at signed `main` commit `f47cf006e1108f2c1d13f7d002b0611fcdfc22df`.
That revision is now the checkpoint. The focused Fleet identity operator path
and Entra OIDC verification do not advance this checkpoint. Later recovery
still requires a reviewed successful full apply across its outstanding range;
never relabel a targeted run or manually skip an unapplied range. See the
[Fleet Free identity runbook](../runbooks/fleet-free-entra.md#repository-operator-workflow).

GitHub-hosted live jobs depend on the Octelium clientless Kubernetes route. If
that route is the failed dependency, restore reviewed
`IaC/homelab/us-west-2/shared/kubernetes-node-labels` state from a trusted LAN machine with a direct
`https://10.1.0.199:6443` kubeconfig, shared-backend AWS credentials, a saved
Terragrunt plan, and the Terraform-plan Conftest gate documented in
`openwiki/guides/ci-cd.md`. No repository kubeconfig secret is part of that recovery path.

Terragrunt Plan serializes protected live jobs per PR. The required
`validate / repo` job runs static checks in parallel with live planning. Interrupting
OpenTofu while it holds an S3 backend lock can leave a stale lock that blocks
later plans. Terragrunt Apply keeps its separate
production lock and queues each pending apply, subject to GitHub's queue limit.

## Live Rollout Rule

Do not mutate live cluster, Talos, cloud, Argo CD, or secret-manager state until
the relevant validation has passed or the unavailable validation is recorded
with the risk. Desired state must be represented in the repo before applying it.

For [Prometheus TSDB backups](../guides/application-recovery.md#prometheus-tsdb-chunks),
match the source Pod mount to the bound PVC before shutdown. Both capture
commands require the exact claim name and UID. Verify that the retrieved
receipt identifies the same claim. The source allowlist covers the original
NFS and retained XFS claims. A valid receipt alone cannot prove writer
shutdown or successful replay.

## Source Files

- `openwiki/guides/validation-runbook.md`

## Scheduled job egress

The [hourly Renovate job](../../clusters/homelab/apps/renovate/cronjob.yaml)
uses the primary job label and the tokenless Renovate service account.
Its [egress policy](../../clusters/homelab/apps/renovate/egress-policy.yaml)
allows CoreDNS, GitHub API and Git HTTPS, and Traefik over ambient HBONE
on TCP 15008. The [receiver policy](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml)
checks the Renovate principal and Harbor-only listener on TCP 9443. Verify
mutual TLS to the registry Service and positive transport counters. Package datasources, tool downloads, and lockfile
regeneration can require additional destinations. Keep this job in policy
audit until an hourly dry run proves complete discovery and identifies the
remaining required paths. Record approved destinations by dependency and
keep package names and credentials out of the evidence.

The [Harbor scan backfill policy](../../clusters/homelab/apps/harbor/scan-backfill-policy.yaml)
allows CoreDNS and the matching Harbor Core receiver on TCP 8080. Verify a
scheduled job completes and missing scans are queued through Core. QNAP
canaries and file-only backups use their mounted volumes. The Uptime Kuma
backup has a separate workload label and closed network policy even though
it shares the application service account.

## Deluge daemon health

Gluetun must accept both the UI and exporter on its Pod interface. Cilium
assigns a /32, so a same-node scrape cannot rely on a connected Pod subnet.
Keep VPN input separate and leave outbound subnet exceptions unset. The
[Deluge ingress policy](../../clusters/homelab/apps/deluge/networkpolicy.yaml)
selects Prometheus by namespace and service account on TCP 9797. This identity
check takes effect only after Cilium enforcement starts. During coexistence
the port is reachable on the cluster network. Do not add a router-IP exception
for traffic translated from Flannel.

After reviewed Argo reconciliation, run
`kubectl -n media exec deploy/deluge -c app -- timeout 25s python3 -B /scripts/daemon-status.py`.
Require zero exit status, expected torrent count, healthy cached RPC/VPN
metrics, a serving Service endpoint and successful access through the original
route. A direct loopback check alone does not prove browser access. See the
[Deluge runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/deluge/README.md#troubleshooting)
and [October incident](deluge-cpu-audit-2026-09-05.md#october-8-daemon-health-failure).

## Cordium remote repository gate

The optional remote workflow and staged runner workflows were removed.
The [remaining identity retirement](../guides/cordium-ci.md#rollback)
requires clean, exact reviewed main and absent CI catalog declarations. The
helper uses the pinned native client and private TLS carrier and verifies
absence of the three dedicated CI objects.

The Tunnel probe accepts the protocol-defined empty-body gRPC-Web response
with status trailers in headers. Live browser and native TCP-carrier probes
passed after PR 957. Malformed bodies and spoofed status headers fail.
[Protocol reference](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-WEB.md).

## OpenClaw Enterprise replacement gates

The Enterprise model-credential writer is protected by exact current-`main`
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
co-location scenario, not selected placement. The [pinned source correction](../evidence/openclaw-enterprise-acceptance.md)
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
the [maintenance runbook](../guides/talos-control-plane-maintenance.md).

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

## OpenClaw bootstrap gates

Bootstrap verifies its current offline archive, existing local database
integrity and direct-mount identity. It refuses missing databases and requires
a reviewed restore. Configuration and assistant checks preserve unrelated
state and remain idempotent.

## Octelium PostgreSQL Restore Drill

The [historical restore drill](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/openwiki/operations/validation-gates.md#octelium-postgresql-restore-drill)
describes the retained PostgreSQL backup format and former restore workload.

## OpenClaw container privilege gate

The app, bootstrap, and proxy declare UID/GID 1000, non-root execution, no
privilege escalation, and an empty capability set. Pod seccomp is explicitly
`RuntimeDefault`. The root Nix toolbox init remains a documented exception;
server-side Restricted warnings for that init are expected and must not be
misreported as full Pod compliance. See the OpenClaw README's container
privilege boundary for post-rollout process and functionality checks.

## NOFX runtime, image, and catalog gates

Image publication and deployment are separate changes. First-time packages
default to private, so public visibility and anonymous image access must be
verified before a reviewed PR changes runtime digests. Post-rollout acceptance
requires a blank-key model edit without trader initialization, a working AGPL
source download, rejected invalid backtest run IDs, and a completed short
simulation using the default OKX US public feed. Legacy saved runs retain
Binance. The September 14 storage rollout was `Synced`/`Healthy` but hit Binance
HTTP 451 on a new backtest; it did not satisfy this functional gate.

The [former NOFX catalog reconciler](../guides/octelium-nofx-reconciliation.md)
is historical. Its documented caller checked exact reviewed main and a clean
checkout before Nix evaluated the flake. The retained fixtures cover the
helper's redundant exact-main guard, isolated Python startup, pinned CLI and
checksum checks on Linux and Darwin, native apply errors, and missing-Service
handling. They verify the old authorization and convergence contract.

For current NOFX incidents, verify the private Traefik route and NOFX login.
Reconcile application desired state through GitOps.

## Historical Fleet device management rollout

Fleet's runtime and ingress are being retired. The acceptance procedures below
record past Fleet behavior and do not describe a live service or authorize a
new rollout. The namespace and retained PVCs remain for recovery; see the
[retirement storage note](../architecture/storage-and-state.md#retired-fleet-storage).

Fleet-only Company Portal and Platform SSO acceptance was retired before the
Fleet runtime retirement. The dated pilot records below remain historical.

Use optional `--password-file` for the existing administrator's current
password on policy or device execution, including removal, after the bootstrap
password has rotated. Local validation must reject an unsafe credential file
before authentication. This path changes no password and preserves session
revocation; see the runbook for its owner-only file contract.

On 2026-10-05 UTC, read-only `DeviceInformation` queries returned matching device
UDIDs for the enrolled local Mac and iPhone. No VPN profiles were installed;
the inspection session was revoked. This validates the enrollment guard only.

Entra provider authentication has its own
[operator bootstrap and CI acceptance gates](../guides/entra-terraform-provider.md).
Check the encrypted operator plan against exact application names, federation
subjects, read/owned-app permissions and retained human ownership. Reject
credentials, directory roles, licenses and unreviewed tenant-wide write grants.
Validate both GitHub environment protections before publishing identity
selectors. A human-operator plan does not prove GitHub OIDC or claims-assignment
refresh works; require actual CI runs for both identities and fresh no-change
plans. Keep private identity and authentication evidence out of public logs.

The [Free Entra acceptance checklist](../runbooks/fleet-free-entra.md)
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

The [Fleet policy](../../clusters/homelab/apps/fleet/networkpolicy.yaml)
admits ambient kubelet checks from `169.254.7.127/32` on TCP 8080.
Verify both HTTP probes and the Cilium ingress verdict after changes to the
Fleet Pod or the mesh. Keep the existing client identities unchanged.

Fleet adds bootstrap API regression tests for closed first-admin setup,
administrator identity validation, token revocation and credential redaction.
Backup tests cover dump and checksum failures, atomic publication, collision
handling, retention and matching scheduled/PostSync Pod contracts. Rendered
backup checks preserve the `6gi-plus` selector and verify required cross-namespace
anti-affinity on both the nightly CronJob and the PostSync Job. The MySQL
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
See the [Mac-only migration](../runbooks/fleet-free-entra.md#mac-only-baseline-through-individual-installs)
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

## Langfuse web placement and capacity gate

Render the [identity chart](../../clusters/homelab/apps/langfuse/identity-chart/Chart.yaml)
with the pinned Harbor dependency and parent values. For a preference change,
require the rendered diff to affect only web node affinity. Check the
[batch memory budget](../architecture/cluster-topology.md#workload-scheduling)
and node pressure before sync. Verify a Ready replacement, a single Ready
web Service endpoint and HTTP 200 from `https://langfuse.stinkyboi.com/api/public/ready`.
If the control plane comes under pressure, revert the preference through Git
and confirm recovery before enrolling more workloads.

## Harbor OCI rollout

The source contract checks the push revision against the exact current `main`
commit before credentials. Recheck live environment protection separately;
source configuration alone is not live acceptance.
The merged publisher suite retains current-main anonymous source staging and
reader-authenticated destination-pull checks alongside the fixed-core cases.
Its native offline OCI fixture still verifies multi-platform and repeated-descriptor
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
logical database backup. See [Harbor Private OCI Registry](harbor-oci.md); a
Healthy Application alone does not establish successful private image
publication.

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

The declared static suite runs the credential-free Renovate config and
cache-failure fixtures. Its offline Prometheus rule fixture covers missed
starts, incomplete cycles, a missing CronJob, late prior-Job completion,
and grace periods after a resume. The allowed 15-minute late start plus the
40-minute Job budget ends before the 56-minute completion alert and the
next hourly slot.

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

## Mastodon activation gates

The [scheduled verifier](../../clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml)
runs at 03:35 America/Los_Angeles after the backup execution window. Kustomize
copies that same isolated template into `mastodon-restore-verification-v4` for
immediate verification. The route/recovery fixtures check template equality,
schedule, exclusive batch placement, use of the backup's Harbor image, read-only
backup access, disabled API-token mounting, and absence of production database
or credential mounts. The verifier checks the dump checksum,
restored schema, owner and media catalog; failures cannot report success.

The check also supports recording an existing pause in Git. The only manifest
changes may set the web, Sidekiq, and streaming replicas to zero. Each live
Deployment must already be stopped at its observed generation. The Application
must be healthy with manual sync idle, with drift limited to those Deployments.
Both database recovery checks and the live Terragrunt plan still run.

A completed restore Job records a database rehearsal. Verify media files and
stable application keys independently. Verify login and streaming through the
private route, SMTP delivery, and approved public federation and media paths
as separate runtime checks. The [current Mastodon operator
guidance](../workloads/inventory.md#mastodon) owns the application scope and
links its retained shared connector.

## Reviewed secret-scan findings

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
`openwiki/examples/octelium/homelab-services.yaml` to its existing native Octelium
parser/CEL and multi-document YAML checks. Checkov mistakes its `Resources`
attribute names for CloudFormation and rejects the valid document stream. The
Secrets hook still scans the complete catalog; no scanner diagnostic is ignored.
The Cordium controller image reports bounded main-loop progress through its
read-only health command; it never restarts active jobs. Activation and live
probe behavior remain separate rollout acceptance.

### Harbor runtime audit follow-up

## Runtime image ownership

The offline suite exercises native HCL, shared-unit rendering, and
Renovate/Harbor ownership policy. The
[manual provider fixture and chart render](../runbooks/feature-validation/mutable-image-digests-validation.md)
cover digest preservation, conflicts, temporary handoff, and permanent removal.
See the [operator guide](../guides/argocd-image-updater.md) for enrollment and
live workload acceptance.

## Uptime Kuma validation

The [Uptime Kuma policy](../../clusters/homelab/apps/uptime-kuma/networkpolicy.yaml)
admits ambient kubelet checks from `169.254.7.127/32` on TCP 3001.
Verify both HTTP probes and the Cilium ingress verdict after changes to the
Uptime Kuma Pod or the mesh. Keep the existing client identities unchanged.

The [scheduled backup](../../clusters/homelab/apps/uptime-kuma/backup-cronjob.yaml)
uses its own tokenless account. Keep the existing deny-all backup policy.
Sync the account before the schedule and verify the next Job retains the
read-only source and backup destination. Leave the completed, immutable
first-backup Job unchanged. To roll back, restore the previous CronJob
template before retiring the unused account. Keep all backup files.

Run from repository root in the pinned Nix environment (it supplies `promtool`):

Catalog checks reconcile ownership and lifecycle, validate workload targets, and
check source cadence. The Compass fixture checks the Homepage Deployment. The
Descheduler fixture requires the effective CronJob suspension override for its
paused monitor. The
[pinned Image Updater chart check](../runbooks/feature-validation/mutable-image-digests-validation.md)
compares the controller monitor with the rendered Deployment. Prometheus
evaluation tests the 15-second source boundary at ages 30 and 31 seconds.
Native adapter tests cover ownership, duplicate preflight, uncertain adds,
settings retention and serialized repeatability.

The dedicated CI API proxy catalog test binds its monitor to the exact native
`StatefulSet/tailscale/homelab-ci-api` while preserving the separate operator
Deployment monitor. Prometheus fixtures require a missing StatefulSet to fail
health. Authenticated endpoint proof remains a
separate protected plan/apply rollout gate.
The backup test also renders the app overlay to verify the active CronJob's
exclusive-batch affinity, preserved Acer source PVC and deadlines, and that the
one-shot initial backup and staged restore Job remain outside the component.

Disposable pinned-image integrations require Docker:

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
[feature acceptance guide](../runbooks/feature-validation/uptime-kuma-validation.md)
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

The [split resolver preflight](../runbooks/feature-validation/adguard-tailnet-dns-validation.md#split-resolver-exit-node-preflight)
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

### AgentBox inference

### AgentBox Kata pilot
