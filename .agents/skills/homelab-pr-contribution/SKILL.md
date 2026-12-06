---
name: homelab-pr-contribution
description: Prepare a homelab fix, upgrade, or app change as a reviewable pull request with the right source ownership, focused validation, and documentation. Use for creating a PR, then hand off to protected-prs for default delivery; use release-verification for deployment.
---

# Homelab PR Contribution

Inspect the owning source, callers, tests, and affected runbook. Consult
[the task route](../../../openwiki/quickstart.md) when the user asks for wiki
context or source inspection leaves an important architecture or dependency
uncertainty. Keep desired state
in the repository: `clusters/homelab/` for runtime resources, `IaC/` and
`IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` for registration, `IaC/terragrunt-catalog/modules/` for typed
infrastructure, and `clusters/homelab/talos/` for published Talos patches.
Edit the source templates for generated `IaC/homelab/us-west-2/shared/` units.
Put new custom application and service source and tests under
[`projects/<project-name>/`](../../../projects/README.md).
For authorized live work, follow the
[operating policy](../../../AGENTS.md#main-defines-desired-state).

Load only the matching specialist skill: [app onboarding](../homelab-app-onboarding/SKILL.md)
for a new Application, [Terragrunt](../terragrunt-workflows/SKILL.md) for IaC,
[secret contracts](../homelab-secret-contracts/SKILL.md) for credentials, or
[Harbor images](../homelab-harbor-images/SKILL.md) for image changes. An image
upgrade that needs a new mirror digest requires a separate catalog PR and
successful publication before its consuming PR merges.

Run the focused tests and [validation gates](../../../openwiki/operations/validation-gates.md)
for the touched surface: render and policy checks for Kubernetes, format and
plan for IaC, strict validation for Talos, and the relevant script fixture for
code. Run the repository static gate when available; record any unavailable
gate. Check `git diff --check` and inspect the final diff for secret material.

Update the workload runbook and affected OpenWiki context when the
change alters operations, contracts, or topology. Follow
[wiki maintenance](../../../openwiki/operations/wiki-maintenance.md) and the
repository's authored-page policy. Do not hand-edit generated Claims, indexes,
provenance, or run state.

Create a signed conventional commit and a PR with a conventional title. Include
the reason, affected path, validation evidence, and rollout or rollback
implications. Record parent PRs and a concrete ready condition for any draft.
A parent waiting on repair requires follow-through; it is not an indefinite
reason to leave the child draft. Keep source readiness distinct from later
activation, while preserving gates for merges that change live desired state.

Continue through [protected PRs](../homelab-protected-prs/SKILL.md) by default,
including necessary dependency repair within the user's task scope. Stop at
PR preparation only when the user requested that limit. Use existing task
authorization; do not ask again for routine delivery steps it already covers.
For authorized deployment, continue through
[release verification](../homelab-release-verification/SKILL.md).
