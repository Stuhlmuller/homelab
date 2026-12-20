# Agent Workflows

Apply these five steps in order to every homelab task. For read-only
requests, apply them to the analysis or proposal.

1. **Question each requirement.** Ask the user if a requirement is unclear.
   Define how to verify the outcome.
2. **Delete unnecessary work.** Remove redundant code or steps, even outside
   the original scope. Verify affected callers and recovery paths still work.
3. **Simplify and optimize.** Reuse existing interfaces and keep one source
   of truth for each decision.
4. **Accelerate cycle time.** Measure where time goes and shorten the slow
   parts without weakening validation.
5. **Automate last.** Automate recurring work once the simpler process works
   reliably. Verify repeat runs and rollback.

Agents work in isolated Git worktrees, run focused checks, and follow signed PRs through protected merge. When a change rolls out, they verify the deployed revision and exercise the service. See the [agent workflows](openwiki/operations/agent-workflows.md).

## CI/CD Rules (applies to all agent workflows)

1. **No static credentials** – All cloud access uses GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static AWS keys, kubeconfigs, or Tailscale auth keys.
2. **Workflow layout** – Reusable templates live in `.github/workflows/templates/`; each logical area has a single top‑level workflow file that calls those templates via `workflow_call`.
3. **Permissions** – Jobs start with `contents: read`; opt‑in to `contents: write` or `id-token: write` only where required. No job may add new secrets or env vars without documented review.
4. **Manual ops** – Manual or bootstrap steps are never in CICD. Operators do those locally and document them in `openwiki/guides/repo-rules.md`.
5. **Plan artifacts** – Public GitHub Actions artifacts may retain only OpenTofu binary plans encrypted with the custom AWS KMS key, for one day after Conftest and Checkov pass. Keep JSON, logs and state private. Apply only the checked files on the same runner.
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
| --- | --- | --- |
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
- Follow Rule 5 for encrypted binary plans. Never commit plan files.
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
| --- | --- |
| CI/CD rulebook | `openwiki/guides/repo-rules.md` |
| Agent workflow guidance | `AGENTS.md` |
| Template directory | `.github/workflows/templates/` |
| Lint/Checkov/Conftest scripts | `scripts/ci/` |
| Core entrypoint workflows | `.github/workflows/default.yml`, `.github/workflows/plan.yml`, `.github/workflows/release.yml` |

## Common Pitfalls

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Workflow fails on push | Static key referenced | Replace with OIDC role |
| Plan artifacts missing from log | Plan output suppressed | Ensure `tg_comment: true` or equivalent |
| Permission denied on Terragrunt apply | Missing `id-token: write` | Add to job permissions |
| Dispatch runs unexpectedly | `workflow_dispatch` still present | Remove or guard with scope filters |

## When You're Stuck

1. **Check the rulebook** – Re‑read `openwiki/guides/repo-rules.md` for the relevant section.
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
- [Repo CI/CD guide](openwiki/guides/ci-cd.md)
- [Terragrunt Gate ruleset 14700233](https://docs.github.com/en/actions/using-workflows/using-environments#creating-protected-environments)

---

## Agent Harness

## Main defines desired state

`main` is the source of truth for repo-managed configuration. CI/CD validates
changes and helps detect and reconcile drift from `main`. Executable checks,
GitHub protections, admission policies, and workflow inputs govern the paths
they enforce.

Authorized operators can bootstrap, run Terragrunt locally, deploy changes,
and perform maintenance or recovery using appropriate operator tools. Apply
the current `main` revision for routine reconciliation. Capture lasting changes
in a PR, including changes first made during bootstrap or recovery. Reconcile
temporary changes once the work is complete.

Use the applicable validation and respect existing protections, access controls,
and task authorization. Report failed workflow checks with their job links and
follow the root-cause workflow below.

This public repository is the control surface for a Kubernetes homelab running
on Talos Linux. It has two goals:

- Operate the homelab through repeatable code changes, PRs, and agent-assisted
  maintenance.
- Teach the system as it evolves so readers can learn how to start, operate,
  and upgrade their own homelab.

Agents should treat the repo as homelab infrastructure, not production, and as
educational material. A good change should be safe to apply, easy to review,
and useful to someone learning the pattern for the first time.

## Root-cause fixes and reusable design

When an issue surfaces, start with read-only diagnosis. Identify the failure,
its impact, the owning component, and the known or suspected root cause. Use
official upstream guidance where available. Make routine design, implementation,
and recovery decisions yourself. Use reasonable, reversible assumptions and
carry the fix through validation and delivery within the authorized scope.
Report material assumptions, workaround trade-offs, and remaining risks.

Ask for input only when a significant scope change, an irreversible destructive
action, or a missing decision or authorization prevents further progress.
Continue independent work while blocked. All CI/CD gates still apply.

Fix the owning component through shared interfaces that cover supported use
cases. Prefer extending existing mechanisms and following official recommended
patterns. Do not apply symptom-only patches, pin a working version or revision
to avoid a failure, run hand-picked file paths in place of the declared workflow,
or selectively skip or weaken CI or deployment tests. Focused reproductions can
inform diagnosis. Verify the fix through the declared entry points and gates.
See [the constitution](.specify/memory/constitution.md#vii-root-cause-fixes-and-reusable-design).

## Repository intent

- Keep lasting cluster configuration declarative and reproducible.
- Use OpenTofu modules orchestrated by Terragrunt for infrastructure as code,
  and preserve a documented path that can stand the project up from scratch with
  one `terragrunt apply` command after public prerequisites and external secret
  material are available.
- Keep Kubernetes runtime desired state in Argo CD, Helm, Kustomize,
  or repository-owned manifests.
- Keep Talos, Kubernetes, networking, storage, and secret-management decisions
  documented near the code that implements them.
- Make PRs the normal unit of change for cluster setup, maintenance, upgrades,
  and documentation.
- Complete repository change tasks by merging their PRs into `main`, unless the
  user explicitly requests only local work or PR preparation.
- Include the "why" when changing architecture, workflows, or operational
  assumptions.
- Keep examples copyable, but clearly mark values that are specific to this
  homelab.

## Expected ownership

The exact tree may change as the homelab grows. Preserve these ownership
boundaries when adding or moving files:

- `clusters/homelab/talos/` owns published Talos patches. The ignored local
  `.talos/` path holds private operator configuration when needed.
- Kubernetes app and cluster directories own manifests, Helm values, Kustomize
  overlays, GitOps resources, and namespace-scoped configuration.
- [`projects/`](projects/README.md) owns new custom application and service
  source code, including its tests. Use one subdirectory per project.
- `builds/` owns image build recipes.
- Infrastructure-as-code directories own OpenTofu modules, Terragrunt stacks,
  Terragrunt includes, generated backend/provider configuration, and cloud or
  external dependencies such as DNS, object storage, IAM, and state backends.
- `openwiki/` is the home for homelab documentation, including operator
  runbooks, learner guides, diagrams, architecture, inventories, and decisions.
  Start at [OpenWiki quickstart](openwiki/quickstart.md).
- `scripts/` owns repeatable operator commands and validation helpers.
- `.agents/skills/` owns project-local Codex skills that wrap validated
  workflows.

Do not reintroduce Nomad, Ansible, or host-bootstrap assumptions unless the code
base intentionally adopts them again and the documentation explains why.

## Safety rules

- This is a public repository. Never commit secrets, kubeconfigs with private
  credentials, Talos secrets, age keys, tokens, private SSH keys, private
  hostnames that should not be public, or raw certificate material.
- Commit secret references, sealed/encrypted secret manifests, external-secret
  names, and non-secret defaults only when they are safe for a public repo.
- Do not use environment variables as normal inputs for Terragrunt, OpenTofu,
  Helm, Kustomize, Talos config, application config, or local operator
  workflows. Desired-state inputs must be committed as non-secret code or data.
- Use supported local authentication for operator commands and scoped
  credential injection in CI/CD. Keep only safe references, templates,
  encrypted values, or contracts in Git.
- Treat live Talos and Kubernetes operations as consequential changes to this
  homelab.
- For manual operations, verify the target and scope before changing live
  state. Record manual prerequisites that Git does not manage in the relevant
  runbook, keeping sensitive values outside Git.
- Renovate NAS setup: after direct owner authorization and the
  reviewed dedicated-cache staging PR merges, one QTS setup may create only a
  20 GiB thick volume in existing Storage Pool 1 and its `renovate-cache`
  shared folder and NFSv3 export at `10.1.0.2:/renovate-cache`. Grant read/write
  access only to `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and `10.1.0.202`
  with `sys` security and guest all-squash. Do not change a pool or existing
  export. Verify the separate volume and exact export before activating the
  staged PV and PVC through reviewed GitOps.
- Do not change live cluster state until the relevant validation commands have
  passed or you have recorded why they are unavailable.
- Prefer read-only inspection before changing bootstrap, networking, storage,
  or upgrade assumptions.
- Make cleanup commands idempotent. When moving generated or one-shot files to
  trash, check that the source exists first; an already-absent file means the
  cleanup is complete, not a tool failure. This matters for agent workspace
  files such as `BOOTSTRAP.md`, which OpenClaw may remove or stop injecting as
  part of first-run completion.
- Use `--insecure` with `talosctl` only for nodes that are known to be in Talos
  maintenance mode before machine config has been applied.
- After Talos machine config is applied, use authenticated Talos access through
  the configured Talos client config.
- Default new apps with a user-facing HTTP endpoint to private HTTPS over
  Tailscale. Use the shared Traefik `websecure` listener and tailnet split DNS.
  Keep internal services cluster-only. Document the access boundary and verify
  the app from a connected client. Public endpoints require separate review
  and an explicit route through the chosen ingress controller.
- Keep persistent storage, backup, and restore implications documented for any
  stateful workload.
- Prefer file-backed or controller-managed runtime secrets over direct
  environment-variable injection.

## Default agent workflow

For multistage tasks and interrupted handoffs, use
[task lifecycle](.agents/skills/homelab-task-lifecycle/SKILL.md) to retain ownership,
authority and evidence through functional acceptance.

1. Read `openwiki/quickstart.md`, choose its task route, and inspect the relevant
   wiki sections and source before changing behavior. Use the `openwiki` skill
   for search and native updates.
2. Inspect current state with read-only commands when the task depends on live
   cluster reality.
3. Before nontrivial code with a relevant upstream or peer implementation,
   search the pinned XERJ reference corpus and inspect the cited source. See
   [reference coding](openwiki/guides/xerj-reference-coding.md).
4. Run the change-specific validation gates in the
   [OpenWiki validation runbook](openwiki/guides/validation-runbook.md).
5. Make the smallest well-architected change that solves the request across
   supported use cases. Follow the root-cause workflow when an issue surfaces.
6. Update affected knowledge-base notes under `openwiki/` when the
   change creates, removes, renames, or materially changes an app, platform
   dependency, workflow, topology assumption, secret contract, storage
   requirement, validation gate, or build pattern.
7. Re-run relevant validation.
8. Complete repository changes through
   [protected PR delivery](.agents/skills/homelab-protected-prs/SKILL.md), unless
   the user requested only local work or PR preparation. A dependent PR remains
   the delivery owner's responsibility: repair authorized ancestors first,
   merge them, then restack and deliver the requested descendants. Use one
   writer per branch and one owner for the stack.
9. For live rollout work, run any documented live-cluster validation before
   applying changes. A source-only change need not wait for later activation;
   a merge that changes running desired state must satisfy its rollout gates.
10. Summarize what changed, what was validated, and any remaining operational
    risk. If delivery must wait, preserve the exact blocker, owner, next action,
    head/base revisions, and condition for resuming in a durable checkpoint.
    A draft or auto-merge request is not completion.

Treat security and reliability improvement as ongoing stewardship. When you
notice a risk, drift, weak assumption, missing validation, or hardening
opportunity, either fix it through the normal repository workflow or record it
as an explicit finding in `openwiki/` with source context and next
steps. Do not leave important homelab observations only in chat history.

If a checkout is intentionally incomplete and expected scripts or Nix targets
are missing, record the unavailable checks in the PR or final response. Use any
available focused validation as supplemental evidence and report the declared
workflow as unverified until it runs.

## Review guidelines

- Validate behavior through the normal entry point. Read versions and other
  changeable inputs from their owning declaration. Routine version bumps
  should run the existing tests without requiring test edits.
- Fix a shared cause and its affected callers together. Put cleanup of
  independent copies in a separate PR.
- When acting as the Codex review bot on a pull request, add a top-level PR
  comment containing exactly `👍` only after the pull request is approved and
  no P0 or P1 review alerts exist.
- This top-level comment is required in addition to any thumbs-up reaction the
  bot adds to the PR description, review summary, or another PR object.
- If the pull request is not approved, or any P0 or P1 review alert exists, do
  not add the thumbs-up comment.

## Repository artifacts

- Commit maintained desired state, reproducible generators, and deterministic
  test inputs. Keep local build output, caches, state, generated infrastructure
  plans, rollback exports, and operator receipts outside git. The repository
  check rejects tracked paths covered by the root `.gitignore`, including
  force-added paths.
- Use supported declarative install and reconcile paths for recurring setup.
  Do not add standalone one-time bootstrap, migration, or cleanup scripts,
  manifests, or workflows. Keep transient execution and evidence in CI
  artifacts or linked issues and PRs.
- Remove completed transition code, its tests, and its callers once the
  replacement passes installation, upgrade, and recovery checks applicable to
  that component. Add retired paths to `.gitignore` to block reintroduction.

## Documentation standards

- Keep skills that teach a repeatable procedure or a decision agents
  routinely get wrong. Link to repo-wide rules from skills and runbooks.
- Routine changes need no permanent plan. After a complex migration, update
  the runbook for whoever operates the system today, and keep one completed
  plan for whoever needs to understand the migration later.
- For a complex migration, check in one execution plan and record decisions
  as the work progresses. When it finishes, keep that plan under
  `openwiki/exec-plans/completed/`. Preserve the rationale, how the migration was
  verified, and any unresolved work. Fold unique details from task lists,
  checklists, and rollout receipts into the plan before retiring duplicates.
- Write for a reader who is technical but may be new to Talos, Kubernetes, or
  homelab operations.
- Keep operational runbooks concrete: include commands, expected outputs, and
  failure modes when useful.
- Separate public teaching values from private local values. Use placeholders
  for anything that should not be copied directly.
- When adding automation, document what it changes, how to verify it, and how
  to roll it back.
- Prefer diagrams and short explanations for architecture changes, but keep the
  source of truth in code.
- Add and update guides, runbooks, and validation procedures in `openwiki/`
  in the same PR as the source change. Link to relevant source files and add new
  pages to wiki navigation. Use source-tree READMEs and feature quickstarts as
  links to the canonical wiki pages.

## Infrastructure-as-code conventions

- Use OpenTofu for infrastructure modules and Terragrunt for stack orchestration.
- Register Applications managed by Terragrunt through the shared Argo CD
  Application module. Keep each app's chart, revision, and app-specific
  overrides visible from its stack inputs.
- Keep module inputs small, typed, and readable. If adding another similar
  resource requires copying a large block, introduce or extend a module first.
- Keep module and stack inputs explicit in repository-owned code or data. Do
  not use `get_env`, `TF_VAR_*`, shell-exported values, or process environment
  lookups to change desired state outside CI/CD credential or secret injection.
- Keep the steady-state bootstrap path compatible with one documented
  `terragrunt apply` command from the chosen root. If a temporary staged
  bootstrap is unavoidable, document why and what follow-up restores the single
  apply path.
- Run Terragrunt/OpenTofu formatting and planning for affected stacks before
  applying infrastructure changes, or record why those checks were unavailable.

## Kubernetes and Talos conventions

- Use hyphenated Kubernetes object and node names.
- Keep Talos machine config changes patch-oriented when only one node differs
  from the shared baseline.
- Validate Talos configs with `talosctl validate --mode metal --strict` before
  applying them.
- Use `kubectl diff`, server-side dry runs, Helm rendering, or Kustomize builds
  before applying Kubernetes changes when those tools match the change.
- Argo CD can overwrite manual changes to resources it manages. Verify
  reconciliation after a manual operation and capture lasting configuration in
  the owning manifests.
- For Argo CD Applications or other Git-backed chart/manifest references that
  point at this repository, set the remote target revision to the default branch
  `main` unless the change explicitly documents a temporary non-default branch
  for testing or recovery.
- When upgrading Talos, Kubernetes, CNI, CSI, ingress, or cert-manager, include
  version notes and rollback considerations.

## Current cluster notes

Known details from the existing onboarding guide:

- Talos control plane endpoint: `10.1.0.199`
- Kubernetes API endpoint: `https://10.1.0.199:6443`
- Talos config reference: `.talos/talosconfig`
- Base worker config reference: `.talos/worker.yaml`
- Worker nodes use hyphenated names such as `zimaboard-0`, `zimaboard-1`, and
  `zimaboard-2`.
- Persistent storage NAS: QNAP NFS share `homelab` at `10.1.0.2`.
- The old control-plane address `10.1.0.216` is stale. If it appears in
  kubeconfig, Talos config, Kubernetes service-account issuer discovery, or
  OIDC-related troubleshooting, fix the repository-owned desired state so it
  points at `https://10.1.0.199:6443`.

Refresh these notes whenever the cluster topology changes. If they conflict
with a newer runbook or live read-only inspection, update the docs in the same
PR as the operational change.

## Active Technologies

- OpenWiki Markdown documentation under `openwiki` + project-local Codex
  skill `openwiki` for cross-change architecture notes,
  inventories, build patterns, and knowledge-base update workflow
- HCL for Terragrunt/OpenTofu; Kubernetes YAML and Helm values for GitOps desired state + repository-local module `IaC/terragrunt-catalog/modules/argocd-application-kubernetes` for Argo CD Application CRDs; Argo CD; Helm/Kustomize-compatible application sources; AWS SSM Parameter Store through external-secrets
- Kubernetes persistent volumes for stateful apps that require data retention: Prometheus, Grafana, n8n, Prowlarr, Radarr, Sonarr, Deluge, OpenClaw, and LiteLLM when configured with persistent state; no persistent storage expected for cert-manager, external-secrets, Istio, Tailscale, or descheduler except controller-managed runtime objects

## Repository OpenWiki Policy

Scoped authored-page edits use normal file tools alongside their source change.
CI runs `scripts/ci/openwiki-check.py` for links, navigation, frontmatter and
agent entrypoints. Native OpenWiki remains the owner of generated Claims,
indexes, provenance and run state when those artifacts are refreshed; an
unrelated native refresh queue is not a merge or deployment prerequisite.
This policy overrides native sequencing in generated setup text and local
skills for ordinary authored-page edits. Do not hand-edit generated artifacts.

No scheduled wiki workflow is installed. Update affected pages in the same PR
as source changes. Read the quickstart task route before substantive work,
then retrieve only the relevant sections. These repository rules take
precedence over upstream OpenWiki defaults.

When `openwiki_search` returns `workspace_required`, infer the workspace from
the Git repository, task, and listed workspace membership. Retry with the
matching workspace ID. If no workspace is a clear match, use the relevant
local wiki pages and source. Ask only if the ambiguity still blocks the task.
This policy takes precedence over workspace-selection prompts in the OpenWiki
skill and generated setup text.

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
