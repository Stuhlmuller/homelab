---
type: runbook
title: "CI/CD"
description: "Trusted Terragrunt plan and exact-SHA apply workflows, Policy Bot merge rules, environment approvals, and credential recovery."
tags: ["runbook", "ci", "github-actions"]
sources:
  - id: openwiki-source-28a7f340da431caf1c218c7d
    resource: repo://.github/workflows/cordium-runner-canary.yml
  - id: openwiki-source-36db39acd9400bc022704939
    resource: repo://.github/workflows/cordium-runner-credentials.yml
  - id: openwiki-source-d63f608fcb391d5edcf496e7
    resource: repo://.github/workflows/cordium-runner-images.yml
  - id: openwiki-source-ae9e276e4f1f0876814f04a2
    resource: repo://.github/workflows/harbor-native-chainguard-receipt-provenance.yml
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-3b8a5a1dece086403bc8ab75
    resource: repo://.github/workflows/nofx-images.yml
  - id: openwiki-source-66763af1d94960a2aaf14e95
    resource: repo://.github/workflows/validate.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-664c834cf8c51093d63fbef4
    resource: repo://scripts/litellm-provider-credential.py
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-cd4f78e3208dc4d64a31699a
    resource: repo://builds/openclaw-enterprise/build-operator.sh
  - id: openwiki-source-ce0cca7cf82efeb87c709d2b
    resource: repo://clusters/homelab/apps/tailscale/ci-rbac.yaml
  - id: openwiki-source-e0d1dba87aa9213350b1234a
    resource: repo://openwiki/guides/ci-cd.md
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://openwiki/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://openwiki/guides/harbor-image-mirroring.md
  - id: openwiki-source-2170f836209310971c5e7b70
    resource: repo://openwiki/guides/secrets-aws-ssm.md
  - id: openwiki-source-bdda46b717c2e2415e19e8f3
    resource: repo://IaC/root.hcl
  - id: openwiki-source-d15d8af567654cd0f94c3158
    resource: repo://IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl
  - id: openwiki-source-fdad4f74fd023e19134fcc88
    resource: repo://policy/workflows_test.rego
  - id: openwiki-source-8853fb993dc68b93d8f20498
    resource: repo://policy/workflows.rego
  - id: openwiki-source-6044cd3de00b52da78c6cf44
    resource: repo://scripts/ci/harbor-native-chainguard-receipt-import.py
  - id: openwiki-source-d9d387d4c8e269e62340179d
    resource: repo://scripts/ci/harbor-publish.sh
  - id: openwiki-source-a176afce8833edc1068e3844
    resource: repo://scripts/ci/octelium-private-kubernetes-apply-test.py
  - id: openwiki-source-2b445535596913b662665f3c
    resource: repo://scripts/ci/octelium-private-kubernetes-apply.sh
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-d0de55404aabd71445d94e5a
    resource: repo://scripts/ci/openclaw-enterprise-download.py
  - id: openwiki-source-8483d28614308625b1073872
    resource: repo://scripts/ci/openclaw-enterprise-full-sync.sh
  - id: openwiki-source-b3bdcadf54edf75020440bdd
    resource: repo://scripts/ci/openclaw-enterprise-operations.sh
  - id: openwiki-source-38f54948f5bf90d0cb9bddb7
    resource: repo://scripts/ci/openclaw-enterprise-stage.sh
  - id: openwiki-source-379810dcab1205ffb941d2cb
    resource: repo://scripts/ci/platform-maintenance-stage.sh
  - id: openwiki-source-8564baaf10e1673a998e5188
    resource: repo://scripts/ci/terragrunt-apply.sh
  - id: openwiki-source-181c84b7cc75d240ee7654cc
    resource: repo://scripts/ci/terragrunt-current-main.sh
  - id: openwiki-source-d4c5f4ea43a9c10ac5e00082
    resource: repo://scripts/ci/terragrunt-plan-stage-test.py
  - id: openwiki-source-60b00db0363e7f9e27d7fa7f
    resource: repo://scripts/ci/terragrunt-plan.sh
  - id: openwiki-source-13711977c9ca794932b4c8ee
    resource: repo://scripts/config/platform-maintenance.json
  - id: openwiki-source-87a43c568d1aa897dc611cdf
    resource: repo://scripts/config/tailscale-policy.json
  - id: openwiki-source-79ade26d1f528d349dc08fed
    resource: repo://scripts/network-policy-canary-node.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-ba849f5dbd0942cee0b0087d
    resource: repo://scripts/network-policy-ownership.py
  - id: openwiki-source-fdfe98760ed73d2ac287a83c
    resource: repo://scripts/openclaw-enterprise-startup.py
generated: { by: "codex", at: "2026-10-31T22:18:24.858Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# CI/CD

Canonical runbook: [`openwiki/guides/ci-cd.md`](../guides/ci-cd.md)

The [Terragrunt cutover status](../guides/terragrunt-pipelines.md) describes
the required PR gate, hosted apply hold, and candidate activation checks.

## Credential recovery: 2026-09-26

The existing credential helper passed Bash, ShellCheck, and dry-run checks,
then rotated the `homelab-plan` and `homelab-production` environment secrets
at 18:19:53 and 18:19:54 UTC. Protected read-only
[diagnostics 36262232916](https://github.com/Stuhlmuller/homelab/actions/runs/36262232916)
at main `c3181b5adf867ae52c8f80733f7bf3fed67d89eb` passed authenticated
Kubernetes API and Grafana readiness checks. Operator logout succeeded and
the temporary home and transport were removed. No production apply ran.

The next planned rotation was October 17, 2026, under the old 21-day
schedule. The clientless credential path retired in December.
See the [current CI access procedure](../guides/ci-cd.md#kubernetes-ci-access)
for the Tailscale identity and authenticated verification.
