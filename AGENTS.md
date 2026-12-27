# Homelab Agent Guide

Start with the [OpenWiki quickstart](openwiki/quickstart.md). Use
[reference coding](openwiki/guides/xerj-reference-coding.md) when nontrivial code
has a relevant upstream or peer implementation.

## Package patches

Never patch a package unless the user explicitly asks for that patch. This
includes patch files, inline source edits, and Nix overrides that modify
package code. Use supported configuration or report the upstream issue.

## Homelab delivery

Use an isolated Git worktree and run the focused checks in the
[validation runbook](openwiki/guides/validation-runbook.md). Follow
[protected PR delivery](openwiki/guides/pr-delivery.md) with signed commits
through merge to `main` unless the user requests local work or PR preparation
only. Verify the deployed revision and exercise the service when a change rolls
out. Use the [task lifecycle guide](openwiki/guides/autonomous-task-lifecycle.md)
for multistage work and handoffs.

If a CI check or pre-commit hook blocks your work, you own the fix even when
the failure is unrelated to your changes. First search open PRs for a fix.
If one addresses the failure, stack your PR on its branch. Otherwise, have a
subagent fix the failure in a separate PR and stack your PR on that branch.
Rerun the failing check or hook, then follow the stack through merge, starting
with the fix PR.

## Main defines desired state

`main` is the source of truth for desired state. Reconcile temporary operator
changes and capture lasting changes in a PR.

Keep temporary pilot, bootstrap, and migration artifacts out of Git. Run
one-time steps locally and keep their scripts, manifests, overrides, and
receipts outside the repository. Name lasting resources for their purpose,
not the rollout phase. Before removing existing artifacts, verify that
deployments, access controls, persistent state, and recovery no longer
depend on them.

## Expected ownership

- `IaC/` owns OpenTofu modules and Terragrunt stacks. Use explicit inputs, the
  shared Argo CD Application module, and the documented single-apply bootstrap.
- `clusters/homelab/` owns GitOps configuration and Talos patches. Use
  hyphenated resource names and track `main` for Git-backed sources in this repo.
- Traefik is deprecated for new routes. Give each new user-facing HTTP app
  its own Tailscale machine and use [Kubernetes Gateway API](openwiki/runbooks/tailnet-ingress.md#gateway-api-migration)
  for private HTTPS with tailnet split DNS. Keep internal services cluster-only.
  Document storage, backup, and restore for stateful workloads.
- Publish each new user-facing app in Compass through its canonical HTTPRoute
  or Ingress. Include `../../components/compass` in the app Kustomization or set
  `gethomepage.dev/enabled: "true"` in the chart's route annotations. In mixed
  overlays set it to `"false"` on internal, callback and secondary routes.
  Remove the matching static Homepage card at cutover and preserve its name,
  group, icon and HTTPS URL with `gethomepage.dev/*` annotations.
- Commit maintained configuration, reproducible generators, and deterministic
  test inputs. Keep generated output and operator receipts outside Git.

## Hexagonal Architecture and Contract-First Development

Use [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture)
and [Contract-First Development](https://openpracticelibrary.com/practice/contract-first-development/)
for new capabilities and substantial changes to maintained applications and
operator tools.

1. Define the contract before implementing the behavior. Describe the use
   case's inputs, outputs, and failure cases. For an API, event, or CLI with
   external consumers, update its schema or specification first and check
   compatibility with existing consumers.
2. Keep use-case logic in the application core. Let inbound adapters translate
   HTTP requests, CLI arguments, or events into use-case calls. Define outbound
   ports in terms of what the core needs. Implement calls to Kubernetes, the
   filesystem, or external services in adapters and wire them at the entry point.
3. Test use cases without starting infrastructure. Verify changed adapters
   against the contracts they expose or implement.

Follow the existing layout and introduce ports at actual boundaries. For
declarative infrastructure, define the contract in the existing native
interface, such as OpenTofu module inputs and outputs, Helm values schemas, or
Kubernetes CRD schemas. Keep the change scoped to the capability being changed.

## Repository OpenWiki Policy

Link new pages from wiki navigation and point source-tree guides to the
canonical page in `openwiki/`. Use the homelab workspace for searches.
Run `nix run .#openwiki-check` locally before committing and after integrating
changes from `main`. Reconcile flagged pages in the same PR with the
[OpenWiki skill](.agents/skills/openwiki/SKILL.md). Cite the smallest source
ranges that support each claim. Check actual behavior before confirming it.

For PRs changing tracked pages, evidence or generated wiki metadata, wait
for required checks before merging. If `main` advanced since the local check,
test the current PR merge ref in a detached worktree with
`nix run .#openwiki-check`. Confirm its parents match the latest base and PR
head. If it fails, integrate the base and reconcile the affected pages before
merging. Auto-merge can skip this final local check.

## CI/CD Rules (applies to all agent workflows)

1. **No static credentials** – All cloud access uses GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static AWS keys, kubeconfigs, or Tailscale auth keys.
2. **Workflow layout** – Reusable templates live in `.github/workflows/templates/`; each logical area has a single top‑level workflow file that calls those templates via `workflow_call`.
3. **Permissions** – Jobs start with `contents: read`; opt‑in to `contents: write` or `id-token: write` only where required. No job may add new secrets or env vars without documented review.
4. **Manual ops** – Manual or bootstrap steps are never in CICD. Operators do those locally and document them in `openwiki/guides/repo-rules.md`.
5. **Plan artifacts** – Public GitHub Actions artifacts may retain only OpenTofu binary plans encrypted with the custom AWS KMS key, for one day after Conftest and Checkov pass. Keep JSON, logs and state private. Apply only the checked files on the same runner.
6. **Policy checks** – Checkov, Super‑Linter, and Conftest cover all policy validation; no custom rego policies are added without review.
7. **No dispatch‑only jobs** – All `workflow_dispatch` triggers are removed; operational work is done locally or via PR‑triggered workflows.
8. **Merge to main** – Use a squash PR under the [active ruleset](https://github.com/Stuhlmuller/homelab/rules/14700233). Once the [required checks](openwiki/guides/ci-cd.md#security-model) pass and GitHub allows the merge, proceed without waiting for peer approval, including for workflow, template and policy changes.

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

## Workload images

When adding or changing a Kubernetes image, use its approved Harbor proxy for
upstream images or its Harbor publication repository for locally built
images. Pin a verified bootstrap digest and use the scoped pull credentials
for private projects. Cover every image in the rendered workload, including
init containers, sidecars, hooks, backup and restore jobs, and CronJobs.

Enroll each eligible image in Argo CD Image Updater in the same PR through
the app's shared Terragrunt registration. Give each image one update owner,
track a supported stable release channel, and preserve the existing
promotion and recovery checks. Document the reason and update owner for any
image that needs a fixed pin or another update path. Verify the updater
reconciliation and Harbor image IDs after deployment. Follow the
[image automation guide](openwiki/guides/image-automation.md).

## Service sign-in

Require [Pocket ID](openwiki/runbooks/pocket-id.md) for human sign-in to every
homelab service. Use native OIDC when supported. A gateway integration may
provide sign-in if it preserves authorization and completes sign-in without a
second password prompt. Escalate unsupported services for explicit user approval
before making an exception.

Disable local username and password sign-in. For existing services, verify a
fresh Pocket ID sign-in with the expected account and permissions before
disabling the old sign-in method. Use workload credentials for machine clients.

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
