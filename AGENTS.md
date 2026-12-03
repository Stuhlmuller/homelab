# Agent Harness

## CI/CD owns operational policy

Executable checks, GitHub branch/environment protections, admission policies,
and workflow inputs are the source of truth for merge and deployment decisions.
This applies repository-wide, including runbooks, OpenWiki, specs,
and local skills. Prose describes behavior and troubleshooting; it does not add
approval rounds, acceptance checklists, or deployment vetoes.

Within the user's authorized task, run the declared pipeline and let its checks
decide readiness. Do not ask for another approval because a document says
"separately approved", "required", or "blocked". Report a failed check with its
workflow/job link and follow the root-cause workflow below. Do not bypass a
failing executable check, protection, or access denial.

When a documented merge or deployment condition has no executable enforcement,
implement that check in the applicable CI/CD path with a negative test, then
describe its behavior in the docs. Do not treat prose or a human assertion as
proof that a check passed. The original user authorization and the host's
permission controls still apply.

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

- Prefer declarative, reproducible configuration over manual cluster mutation.
- Use OpenTofu modules orchestrated by Terragrunt for infrastructure as code,
  and preserve a documented path that can stand the project up from scratch with
  one `terragrunt apply` command after public prerequisites and external secret
  material are available.
- Deliver Kubernetes runtime changes through Argo CD, Helm, Kustomize,
  repository-owned manifests, or another declared code path in this repository.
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
- Infrastructure-as-code directories own OpenTofu modules, Terragrunt stacks,
  Terragrunt includes, generated backend/provider configuration, and cloud or
  external dependencies such as DNS, object storage, IAM, and state backends.
- `docs/` and top-level guides own learner-facing explanations, walkthroughs,
  diagrams, and runbooks.
- `openwiki/` owns the OpenWiki Markdown wiki for cross-cutting homelab
  context, architecture notes, inventories, build patterns, and durable
  decisions that need to be referenced across future changes.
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
- Use environment variables only inside CI/CD pipelines for credentials or
  secret injection. If a secret is required, inject it in the CI/CD pipeline and
  keep only safe references, templates, encrypted values, or contracts in git.
- Treat live Talos and Kubernetes operations as consequential changes to this
  homelab.
- Never make manual infrastructure, cloud, Talos, Kubernetes, Argo CD, or
  secret-manager changes to fix live state. All desired-state changes must be
  represented in repository-owned code first and then applied through the
  declared code path, such as Terragrunt, Argo CD, Helm, Kustomize, Talos
  config, or a repo-owned script.
- Do not use ad hoc live mutation commands such as `kubectl apply`,
  `kubectl patch`, `kubectl delete`, `kubectl annotate`, `talosctl apply-config`,
  cloud-provider CLIs, or provider web consoles to repair drift or unblock a
  rollout. If the required change cannot be expressed in this repository, stop
  and add or request the missing code path before changing live state.
- Narrow Renovate NAS exception: after direct owner authorization and the
  reviewed dedicated-cache staging PR merges, one QTS setup may create only a
  20 GiB thick volume in existing Storage Pool 1 and its `renovate-cache`
  shared folder and NFSv3 export at `10.1.0.2:/renovate-cache`. Grant read/write
  access only to `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and `10.1.0.202`
  with `sys` security and guest all-squash. Do not change a pool or existing
  export. Verify the separate volume and exact export before activating the
  staged PV and PVC through reviewed GitOps. No other manual NAS change is
  authorized by this exception.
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
- Keep Kubernetes ingress explicit and documented. Public HTTP entry points
  should be intentional, reviewed, and routed through the chosen ingress
  controller.
- Keep persistent storage, backup, and restore implications documented for any
  stateful workload.
- Prefer file-backed or controller-managed runtime secrets over direct
  environment-variable injection.

## Default agent workflow

For multistage tasks and interrupted handoffs, use
[task lifecycle](.agents/skills/homelab-task-lifecycle/SKILL.md) to retain ownership,
authority and evidence through functional acceptance.

1. Read `openwiki/quickstart.md`, choose its task route, and inspect the relevant
   wiki sections and source before changing behavior. Use the repository
   `homelab-knowledge-base` skill for context and `openwiki` for search/updates.
2. Inspect current state with read-only commands when the task depends on live
   cluster reality.
3. Before nontrivial code with a relevant upstream or peer implementation,
   search the pinned XERJ reference corpus and inspect the cited source. See
   [reference coding](docs/xerj-reference-coding.md).
4. Run the change-specific validation gates in `README.md` and
   `docs/validation-runbook.md`.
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

- When acting as the Codex review bot on a pull request, add a top-level PR
  comment containing exactly `👍` only after the pull request is approved and
  no P0 or P1 review alerts exist.
- This top-level comment is required in addition to any thumbs-up reaction the
  bot adds to the PR description, review summary, or another PR object.
- If the pull request is not approved, or any P0 or P1 review alert exists, do
  not add the thumbs-up comment.

## Repository artifacts

- Commit maintained desired state, reproducible generators, and deterministic
  test inputs. Keep local build output, caches, state, plans, rollback exports,
  and operator receipts outside git. The repository check rejects tracked
  paths covered by the root `.gitignore`, including force-added paths.
- Use supported declarative install and reconcile paths for recurring setup.
  Do not add standalone one-time bootstrap, migration, or cleanup scripts,
  manifests, or workflows. Keep transient execution and evidence in CI
  artifacts or linked issues and PRs.
- Remove completed transition code, its tests, and its callers once the
  replacement passes installation, upgrade, and recovery checks applicable to
  that component. Add retired paths to `.gitignore` to block reintroduction.

## Documentation standards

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
- Use `openwiki/` for source-linked context that spans multiple
  runbooks or source directories. Keep notes concise, link to source files, and
  update the wiki in the same PR as the code or runbook change.

## Infrastructure-as-code conventions

- Use OpenTofu for infrastructure modules and Terragrunt for stack orchestration.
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
- Do not hand-edit, patch, delete, restart, annotate, or otherwise mutate live
  resources to make a change. Capture the desired state in git and apply through
  the documented workflow.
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
  skill `homelab-knowledge-base` for cross-change architecture notes,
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
