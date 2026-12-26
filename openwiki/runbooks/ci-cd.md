---
type: runbook
title: "CI/CD"
description: "PR checks, production apply boundaries and historical credential recovery."
tags: ["runbook", "ci", "github-actions"]
sources:
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-29ced481494f3a85c0d7921b
    resource: repo://.github/workflows/terragrunt-apply.yml
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-7f1128611d8d832ea8e26c38
    resource: repo://.github/workflows/validate.yml
  - id: openwiki-source-bdda46b717c2e2415e19e8f3
    resource: repo://IaC/root.hcl
generated: { by: "codex", at: "2026-12-26T05:38:31.103Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T07:39:12.974Z
---

# CI/CD

Canonical runbook: [`openwiki/guides/ci-cd.md`](../guides/ci-cd.md)

[Lint](../../.github/workflows/lint.yml) reads changed files without
commit-status write permission. [Validation](../../.github/workflows/validate.yml)
checks whitespace against the PR base or the previous push revision.

The [plan job](../../.github/workflows/terragrunt-plan.yml) runs for
same-repository pull requests in `homelab-plan`. It checks saved plans
with Conftest and Checkov. [Apply](../../.github/workflows/terragrunt-apply.yml)
runs in `homelab-production` on main pushes, scheduled runs and manual
dispatches on main. A manual replay can specify an ancestor SHA. The
[apply hooks](../../IaC/root.hcl) compare the checkout to freshly fetched
`main` and reject tracked differences. Check each job's conclusion separately.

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
