# Homelab Agent Guide

Read the [OpenWiki quickstart](openwiki/quickstart.md) for the task route, then
consult the owning source, tests, and relevant runbooks. Use
[reference coding](openwiki/guides/xerj-reference-coding.md) when nontrivial code
has a relevant upstream or peer implementation.

## Five required agent rules

Apply all five rules to every homelab task, in the order shown. Complete each
step before moving to the next. For read-only tasks, apply the same sequence
to the analysis or proposal.

1. **Question each requirement.** Confirm the goal, ask the user when a
   requirement is unclear, and define how to verify the outcome.
2. **Delete unnecessary work.** Remove redundant code or steps, including
   work outside the immediate change when warranted. Verify affected callers
   and recovery paths.
3. **Simplify and optimize.** Fix the owning component, reuse existing
   interfaces, and keep one source of truth for each decision.
4. **Accelerate cycle time.** Measure where time goes and shorten the slow
   steps while preserving validation.
5. **Automate last.** Automate recurring work once the simpler process works
   reliably. Verify repeat runs and rollback.

Use an isolated Git worktree and run the focused checks in the
[validation runbook](openwiki/guides/validation-runbook.md). Follow
[protected PR delivery](openwiki/guides/pr-delivery.md) with signed commits
through merge to `main` unless the user requests local work or PR preparation
only. Verify the deployed revision and exercise the service when a change rolls
out. Use the [task lifecycle guide](openwiki/guides/autonomous-task-lifecycle.md)
for multistage work and handoffs.

Open GitHub issues only when the user explicitly asks you to create them.
Work, PRs, and handoffs can proceed without an issue.

When acting as the Codex review bot, post exactly `👍` as a top-level PR comment
only after approval and when there are no P0 or P1 review alerts. A reaction
alone does not satisfy this requirement.

## Root-cause fixes and reusable design

Before writing custom code or adding a new dependency, always check the
relevant official registries and upstream catalogs for reusable components.
Prefer existing official packages, libraries, workflows, actions, charts, and
modules wherever they meet the requirement. Write custom code only when no
suitable official option meets the requirement. Record what you checked and
why custom code is needed in the PR.

Diagnose failures from read-only evidence. Make routine decisions independently
and escalate missing authorization or significant scope changes. Validate the
fix through the normal entry points and report material assumptions.

## Main defines desired state

`main` is the source of truth for desired state. Reconcile temporary operator
changes and capture lasting changes in a PR.

## Expected ownership

- `IaC/` owns OpenTofu modules and Terragrunt stacks. Use explicit inputs, the
  shared Argo CD Application module, and the documented single-apply bootstrap.
- `clusters/homelab/` owns GitOps configuration and Talos patches. Use
  hyphenated resource names and track `main` for Git-backed sources in this repo.
- Default new user-facing HTTP apps to private HTTPS over Tailscale via Traefik
  `websecure` and tailnet split DNS. Keep internal services cluster-only.
  Document storage, backup, and restore for stateful workloads.
- Commit maintained configuration, reproducible generators, and deterministic
  test inputs. Keep generated output and operator receipts outside Git.

## Repository OpenWiki Policy

Update affected authored pages in `openwiki/` with the change. Explain the
reason for changes to architecture or operations. Link new pages from wiki
navigation and point source-tree guides to the canonical page. Record material
findings with source context and a next step.

Use normal file edits for authored pages. OpenWiki owns generated artifacts.
If a search needs a workspace, use the matching repository workspace or follow
the quickstart links locally. See the [OpenWiki skill](.agents/skills/openwiki/SKILL.md).

## CI/CD Rules (applies to all agent workflows)

1. **No static credentials** – All cloud access uses GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static AWS keys, kubeconfigs, or Tailscale auth keys.
2. **Workflow layout** – Reusable templates live in `.github/workflows/templates/`; each logical area has a single top‑level workflow file that calls those templates via `workflow_call`.
3. **Permissions** – Jobs start with `contents: read`; opt‑in to `contents: write` or `id-token: write` only where required. No job may add new secrets or env vars without documented review.
4. **Manual ops** – Manual or bootstrap steps are never in CICD. Operators do those locally and document them in `openwiki/guides/repo-rules.md`.
5. **Plan artifacts** – Public GitHub Actions artifacts may retain only OpenTofu binary plans encrypted with the custom AWS KMS key, for one day after Conftest and Checkov pass. Keep JSON, logs and state private. Apply only the checked files on the same runner.
6. **Policy checks** – Checkov, Super‑Linter, and Conftest cover all policy validation; no custom rego policies are added without review.
7. **No dispatch‑only jobs** – All `workflow_dispatch` triggers are removed; operational work is done locally or via PR‑triggered workflows.
8. **Review** – All workflow changes require peer review and must pass the `Terragrunt Gate` ruleset `14700233` before any `Terragrunt Apply` job can run.

Run the workflow checks in the [validation runbook](openwiki/guides/validation-runbook.md) before committing workflow changes. See
[workflow headers](openwiki/guides/repo-rules.md#7-documentation) and the
[CI/CD guide](openwiki/guides/ci-cd.md).

<!-- BEGIN USER-SPECIFIED: Do not modify -->
These CI/CD rules were defined through a structured grilling process and must not be altered without re‑running the same decision protocol. Any changes to the eight numbered rules require a new review cycle.

<!-- END USER-SPECIFIED -->

### No custom CI/CD scripts

Never author or extend custom scripts that CI/CD runs. This applies to
repository scripts, generated scripts, inline workflow `run:` blocks, and
scripts hidden behind composite actions or reusable workflows.

Use official upstream actions pinned to full commit SHAs, declarative workflow
features, and direct calls to maintained tools. Prefer hardened
`chainguard-actions` equivalents where available. A `run:` step may invoke a tool
with its documented flags. Put custom orchestration in a documented local
operator procedure when supported actions or tool features cannot express it.
See [CI/CD implementation](openwiki/guides/repo-rules.md#cicd-implementation).

<!-- OPENWIKI:START -->

## OpenWiki

Read `openwiki/quickstart.md` for the repository task route. Retrieve other wiki pages only when they are relevant.

- Do not enumerate, preload, or search the rest of the wiki at task start. Use retrieval when the user asks for it, when unfamiliar architecture or dependency behavior materially affects the task, or when source inspection leaves an important uncertainty. Stop once the question is grounded.
- When those conditions apply and OpenWiki retrieval tools are available, use `openwiki_search` for just-in-time context and `openwiki_read` for the relevant complete sections.
- Use `openwiki_list_workspaces` or `openwiki_list_wikis` when workspace membership itself needs to be discovered.
- If the retrieval tools are unavailable, follow the relevant links from `openwiki/quickstart.md`.
- Treat source code and tests as authoritative. A brief's unknowns and review items are verification gaps, not automatic requirements.
- Prefer the narrowest quiet validation that proves the changed behavior. Preserve complete failure output.

No scheduled wiki workflow is installed. Update affected authored pages in the same PR through the OpenWiki update workflow. Do not hand-edit generated indexes, Claims, provenance, or run state.

<!-- OPENWIKI:END -->
