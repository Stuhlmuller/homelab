---
type: runbook
title: "AWS SSM Secret References"
description: "SSM and ExternalSecret contracts plus coordinated Multica PostgreSQL password rotation on an initialized persistent volume."
tags: ["runbook", "secrets", "aws"]
sources:
  - id: openwiki-source-e0b65a42f5873ab62a3cd082
    resource: repo://clusters/homelab/apps/argocd-image-updater/kustomization.yaml
  - id: openwiki-source-43413ec2068dd0ec052c1fea
    resource: repo://clusters/homelab/apps/argocd-image-updater/proxy-readers-externalsecrets.yaml
  - id: openwiki-source-f6d90292074ee837d918e89e
    resource: repo://clusters/homelab/apps/argocd-image-updater/values.yaml
  - id: openwiki-source-64bca48d4f10b0676e24742b
    resource: repo://clusters/homelab/apps/harbor/externalsecret.yaml
  - id: openwiki-source-584942349e9deaf323c58e09
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/externalsecret.yaml
  - id: openwiki-source-500c19e4044fe1088cd60c0d
    resource: repo://clusters/homelab/apps/openclaw-enterprise/values.yaml
  - id: openwiki-source-6680389f3ee90f86c4c9a782
    resource: repo://clusters/homelab/apps/renovate/externalsecret.yaml
  - id: openwiki-source-1f0ad12bbff1986d64be6620
    resource: repo://IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
---

# AWS SSM Secret References

## Bulldozer GitHub App

Canonical runbook: [`openwiki/guides/secrets-aws-ssm.md`](../guides/secrets-aws-ssm.md)

## Image automation identities

[Argo CD Image Updater](../../clusters/homelab/apps/argocd-image-updater/values.yaml)
requests one controller replica. Its [reader configuration](../../clusters/homelab/apps/argocd-image-updater/proxy-readers-externalsecrets.yaml)
uses External Secrets and the `aws-ssm` store. Check the registry reader
separately from Renovate's GitHub App credentials.

Commit SSM paths, ExternalSecret contracts, and safe placeholders only. Runtime
values stay outside git; External Secrets materializes application credentials
after the repository-managed bootstrap secret is available.

## Renovate App transfer and role retirement

The [Renovate runbook](../guides/renovate.md) declares
two fixed SSM parameters for the existing GitHub App issuer and private key.
The [2026-10-19 operator receipt](../guides/operator-infrastructure.md#renovate-app-credential-transfer-and-role-retirement)
records a successful companion transfer: both parameters reached version 2,
then `automation/renovate` refreshed with `Ready=True`; the CronJob stayed
suspended with no Job. Inspect only parameter and Secret metadata, never values.
Current IAM source removes the temporary exact-scope OIDC writer role from
desired state. After [#1390](https://github.com/Stuhlmuller/homelab/pull/1390)
merged, an operator applied a private, un-targeted saved plan deleting only
that role and inline policy. Read-only IAM lookup returned `NoSuchEntity`, and
a fresh full-unit plan had no changes. A later rotation needs a reviewed
reintroduction of the exact-scope grant. The CronJob is now declared
unsuspended on an hourly UTC schedule in full dry-run mode. Its earlier 19:00
and 20:00 UTC Jobs each finished all eight eligible repositories with no
reported errors. The legacy GitHub Action remains the only writer. Full App-policy parity, fault recovery,
the old-writer workflow deletion, guarded Actions-key retirement, and cluster
writer activation remain separate gates.

## OpenClaw Enterprise model key

The [foundation](../../clusters/homelab/apps/openclaw-enterprise-foundation/externalsecret.yaml)
declares eight retained `OnChange` ExternalSecret targets across
`openclaw-system` and `openclaw-agents`. `occ-database` templates separate
application and migration URLs from generated passwords; both require
PostgreSQL `verify-full` TLS against the declared retained root CA. The admin
and backup passwords remain in separate Secrets. Rotation needs a committed
`generated-secret-revision` advance and consumer verification. The manifests
are declared under an auto-sync-disabled Application. Verify the dedicated
model key separately from the chart's installation Secret. Source alone
cannot prove materialization, certificate issuance or database readiness.

## Protected Talos access

The Cilium preflight uses a one-hour Talos `os:reader` client in the
`homelab-production` environment secret `CILIUM_TALOSCONFIG_B64`.
The [operator procedure](../guides/repo-rules.md#cilium-route-preflight)
covers issuance and cleanup for each run.
The former platform upgrade workflow used separate control-plane and worker
configs. Use the [Talos operator runbook](../guides/talos-control-plane-maintenance.md#operator-talos-access)
for current human access and upgrade procedures.

## Harbor native receipt prerequisite

The [Harbor ExternalSecret](../../clusters/homelab/apps/harbor/externalsecret.yaml)
reads `/homelab/harbor/robot-scan-password`. The October 18 inspection
recorded version 1 and a matching reader grant at `f6506136`. Check current
metadata, reconciliation and bootstrap results before relying on scanner
access. See the [Harbor contract](../operations/harbor-oci.md).

## Multica PostgreSQL Password Rotation

The Multica chart reads `POSTGRES_PASSWORD` when the built-in PostgreSQL data
directory is initialized. On a retained, already-initialized PVC, refreshing
`multica-secrets` does not change the existing `multica` database role
password. The generated SSM value is declared in the committed
`IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl` catalog source and
rendered into the `IaC/homelab/us-west-2/shared/aws-ssm-parameters` OpenTofu stack, so do not
hand-edit
`/homelab/multica/postgres-password`; the next apply would restore the
repository-owned generated value.

Rotate it through a reviewed change window so the generated parameter, database
role, and consumers move together.

1. Open a reviewed PR that changes the declared rotation trigger or keeper for
   `/homelab/multica/postgres-password` in
   `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl`. If the
   generated-parameter workflow does not have an explicit keeper yet, add one
   before rotating.
2. regenerate the live stack, then plan and apply it so OpenTofu writes the new
   SecureString value to SSM.
3. Pause Multica writes through GitOps, such as a reviewed change that
   disables automated sync or scales the backend in desired state, then wait for
   Argo CD to report the paused state. Do not rely on manual `kubectl scale`
   while automated self-heal is enabled.
4. Read the new value from SSM in an operator shell without printing it in
   history or logs, then exec into the PostgreSQL pod while the old Secret still
   works and run `ALTER USER multica WITH PASSWORD '<new-password>';` through
   `psql` as the database superuser.
5. Bump `homelab.stuhlmuller.dev/generated-secret-revision` on both
   ExternalSecrets in `clusters/homelab/apps/multica/externalsecret.yaml` so
   External Secrets refreshes `multica-secrets` and `multica-backend-secrets`.
6. Confirm both target Secrets contain the new version, then roll the backend
   and PostgreSQL through repository-owned pod-template changes. Argo CD's Helm
   render cannot use the chart's live Secret checksum to trigger a restart.
7. Verify backend readiness, login/signup, and a simple workspace read/write
   before reopening writes.

If any step fails after the role password changes, either complete the Secret
refresh and pod restart or revert the rotation PR, regenerate and re-apply the generated
parameter stack, and run another `ALTER USER` back to the restored password
before bringing the backend up.

See [Secrets And Identity](../architecture/secrets-and-identity.md) and [Workload Inventory](../workloads/inventory.md).

## Signing and staged pull readers

The External Secrets application owns the Harbor namespace GHCR pull
reader for signing jobs. The staged OpenClaw foundation owns its Docker
Hub reader so installation does not require a pre-existing namespace.
Both use the shared Harbor reader components and existing pull-only robots.
