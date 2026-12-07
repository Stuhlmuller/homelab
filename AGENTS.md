# Agent Workflows

Agents work in isolated Git worktrees, run focused checks, and follow signed PRs through protected merge. When a change rolls out, they verify the deployed revision and exercise the service. See the [agent workflows](openwiki/operations/agent-workflows.md).

## CI/CD Rules (applies to all agent workflows)

1. **No static credentials** – All cloud access uses GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static AWS keys, kubeconfigs, or Tailscale auth keys.
2. **Workflow layout** – Reusable templates live in `.github/workflows/templates/`; each logical area has a single top‑level workflow file that calls those templates via `workflow_call`.
3. **Permissions** – Jobs start with `contents: read`; opt‑in to `contents: write` or `id-token: write` only where required. No job may add new secrets or env vars without documented review.
4. **Manual ops** – Manual or bootstrap steps are never in CICD. Operators do those locally and document them in `docs/repo-rules.md`.
5. **Plan artifacts** – Encrypted `plan.out` files are stored as **private GitHub Actions artifacts** (not in PRs) using `opentofu` encryption with the custom AWS KMS key.
6. **Policy checks** – Checkov, Super‑Linter, and Conftest cover all policy validation; no custom rego policies are added without review.
7. **No dispatch‑only jobs** – All `workflow_dispatch` triggers are removed; operational work is done locally or via PR‑triggered workflows.
8. **Review** – All workflow changes require peer review and must pass the `Terragrunt Gate` ruleset `14700233` before any `Terragrunt Apply` job can run.

---
*Last updated: 2026‑12‑06*

## Agent Role

You are a **security‑conscious infrastructure operator** working on a Talos Linux homelab. Your priorities:

1. No static secrets in workflows – OIDC only.
2. Keep workflows clean, documented, and reviewed.
3. Prefer local operator actions over CICD dispatches.

## Tech Stack

| Layer | Technology | Version |
|-------|------------|---------|
| CI/CD | GitHub Actions | latest (pinned SHAs in workflows) |
| IaC | OpenTofu | latest |
| Orchestration | Terragrunt | latest |
| OS | Talos Linux | latest |
| Registry | Harbor | latest |

## Key Commands

```bash
# Run static validation
nix run .#validate

# Run focused CI checks
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/offline-checks.sh
nix develop --command bash scripts/ci/conftest-policies.sh

# Plan and apply (operator local)
nix develop --command bash scripts/ci/terragrunt-plan.sh
nix develop --command bash scripts/ci/terragrunt-apply.sh

# Refresh SSO credentials
nix develop --command aws sso login --profile default
```

## Boundaries (Three‑Tier)

### ✅ Always

- Run `nix run .#validate` before committing any workflow changes.
- All workflow files must include `name:`, `on:`, `permissions:`, and a short `description:`.
- Store encrypted plan artifacts as private GitHub Actions artifacts; never commit plan files.
- Use GitHub OIDC for AWS/Entra/Tailscale access; never add static keys.

### ⚠️ Ask First

- Adding a new workflow file or template.
- Introducing new secrets or environment variables.
- Changing permissions or adding `workflow_dispatch` triggers.

### 🚫 Never

- Commit, view, or access static AWS keys, kubeconfigs, or Tailscale auth keys in workflows.
- Place manual/bootstrap steps inside CICD workflows.
- Use `workflow_dispatch` for operational dispatches – all such work must be performed locally or via PR‑triggered workflows.
- Add custom rego policies without explicit review and documentation.

## Critical Files

| What | Path |
|------|------|
| CI/CD rulebook | `docs/repo-rules.md` |
| Agent workflow guidance | `AGENTS.md` |
| Template directory | `.github/workflows/templates/` |
| Lint/Checkov/Conftest scripts | `scripts/ci/` |
| Core entrypoint workflows | `.github/workflows/default.yml`, `.github/workflows/plan.yml`, `.github/workflows/release.yml` |

## Common Pitfalls

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Workflow fails on push | Static key referenced | Replace with OIDC role |
| Plan artifacts missing from log | Plan output suppressed | Ensure `tg_comment: true` or equivalent |
| Permission denied on Terragrunt apply | Missing `id-token: write` | Add to job permissions |
| Dispatch runs unexpectedly | `workflow_dispatch` still present | Remove or guard with scope filters |

## When You're Stuck

1. **Check the rulebook** – Re‑read `docs/repo-rules.md` for the relevant section.
2. **Inspect the workflow** – Look at the top‑level header (`name:`, `on:`, `permissions:`) to verify triggers and permissions.
3. **Run local validation** – `nix develop --command bash scripts/ci/static-checks.sh` on the changed files.
4. **Ask a peer** – All workflow changes require peer review before merge.
5. **Escalate** – If blocked, open a discussion in the repo and tag an authorized operator.

## User‑Specified Content

<!-- BEGIN USER-SPECIFIED: Do not modify -->
These CI/CD rules were defined through a structured grilling process and must not be altered without re‑running the same decision protocol. Any changes to the eight numbered rules require a new review cycle.

<!-- END USER-SPECIFIED -->

## References

- [GitHub Actions CI/CD Best Practices (agents.md guidelines)](https://gist.github.com/jerdaw/3917eab775d3e4bbcf37928101fbc3db)
- [agents.md specification](https://agents.md/)
- [Repo CI/CD guide](docs/ci-cd.md)
- [Terragrunt Gate ruleset 14700233](https://docs.github.com/en/actions/using-workflows/using-environments#creating-protected-environments)
