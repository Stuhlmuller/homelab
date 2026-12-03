<!--
Sync Impact Report
- Version change: 1.2.0 → 2.0.0
- Version change: 2.0.0 → 3.0.0
- Modified principles: I. Repository-Owned Desired State, II. Public Repository and Secret Safety, V. Reproducible Bootstrap and Clear Ownership
- Added principles: none
- Added sections: none
- Removed sections: none
- Follow-up TODOs: none
-->
# Homelab Constitution

## Core Principles

### I. Repository-Owned Desired State

`main` MUST describe the intended state of repository-managed infrastructure and workloads.
Operators MAY bootstrap manually, deploy with local Terragrunt, and perform other
authorized maintenance and recovery. Lasting configuration changes MUST be recorded in Git,
and temporary changes MUST be reconciled after the operation. Document repeatable manual
prerequisites in the relevant runbook. CI/CD validates and helps reconcile drift from
`main`, and executable checks and protections govern their respective paths.

### II. Public Repository and Secret Safety

Secrets, private credentials, keys, raw certificates, and sensitive kubeconfigs MUST NOT
be committed. Desired-state inputs MUST be committed as non-secret code or data, rather
than supplied through process environment variables. Operators MAY use supported local
authentication. CI/CD MAY use environment variables for credentials and secret injection.
Git MUST contain only safe references, encrypted
material, templates, or contracts. Runtime secrets SHOULD be file-backed or
controller-managed. These boundaries let a public repository remain usable without
exposing operational credentials.

### III. Validation Before Production Change

Live Talos and Kubernetes operations MUST be treated as production changes. Relevant
validation MUST pass before live changes, or its unavailability MUST be recorded. Affected
Terragrunt/OpenTofu stacks require formatting and planning; Talos configuration requires
strict validation; Kubernetes changes require an appropriate render, diff, or dry run.
Read-only inspection SHOULD precede changes to bootstrap, networking, storage, and
upgrade assumptions. Validation reduces the chance of an unsafe rollout.

### IV. Reviewable and Teachable Changes

PRs SHOULD be the normal unit of cluster change. Architecture, workflow, and operational
changes MUST explain why and include the relevant source-linked documentation. Automation
MUST document what it changes, how to verify it, and how to roll it back. Stateful workloads
MUST document storage, backup, and restore implications; public ingress MUST be explicit
and reviewed. Examples MUST distinguish public teaching values from homelab-specific or
private values. This repository is both production infrastructure and a learning resource.

### V. Reproducible Bootstrap and Clear Ownership

The steady-state bootstrap MUST preserve one documented `terragrunt apply` path after
public prerequisites and external secret material are available. Temporary staged
bootstrap MUST explain the reason and path back to a single apply. Changes MUST follow
the ownership boundaries in [AGENTS.md](../../AGENTS.md). Published Talos patches go in
`clusters/homelab/talos/`. Kubernetes app and cluster directories own runtime resources, and `IaC/` owns infrastructure. Use `docs/` for guides, `openwiki/` for cross-cutting
knowledge, and `scripts/` for operator helpers. Clear ownership keeps setup repeatable and changes easy to locate.

### VI. Consistent Formatting

Every repository change MUST follow the applicable formatting skills and the repository's
configured style for the files it touches. Use the repository's declared formatter where
one exists and its linter configuration to verify the result. Use the Spec Kit Markdown
templates for structure and lint Markdown and YAML with the rules in
[`.github/linters/`](../../.github/linters/). Format OpenTofu with `tofu fmt` and Terragrunt
with `terragrunt hcl fmt`, as configured in [pre-commit](../../.pre-commit-config.yaml).
Run the applicable checks before submitting changes and keep formatting edits within the
scope of the change. The repository's required CI checks determine merge readiness.

### VII. Root-Cause Fixes and Reusable Design

Changes MUST address the underlying failure in the component that owns it. Solutions
MUST cover the supported use cases through reusable components and shared interfaces.
Prefer the upstream project's documented, supported patterns and extend existing
mechanisms where they fit. Agents MUST NOT apply symptom-only patches, pin a known-good
version or revision to sidestep a failure, substitute hand-picked file paths for the
declared workflow, or skip or weaken CI or deployment tests to get a passing result.

When an issue surfaces, agents MUST begin with read-only diagnosis and continue through
root-cause repair, validation, and delivery within the authorized scope. Agents MUST make
routine decisions independently, report material assumptions and risks, and follow the
escalation boundaries in [AGENTS.md](../../AGENTS.md#root-cause-fixes-and-reusable-design).
Executable checks and protections remain in force.

## Technology and Ownership

Talos Linux, Kubernetes, OpenTofu, Terragrunt, Argo CD, Helm/Kustomize-compatible sources,
AWS SSM Parameter Store, and external-secrets form the current declared stack. New
workloads and platform dependencies MUST use the existing repository patterns or explain
a deliberate change. Nomad, Ansible, and host-bootstrap assumptions MUST NOT be
reintroduced without an intentional codebase change and documentation of its reason.
Generated OpenWiki pages MUST NOT be hand-edited; follow the repository OpenWiki policy
when cross-cutting knowledge needs updating.

## Delivery and Review Gates

Before a substantive change, inspect the relevant source and task context; inspect live
state with read-only commands when reality matters. Run the repository validation gate
when available and the narrow checks specific to the affected stack or manifests. Update
affected documentation and knowledge notes in the same PR, then re-run relevant validation.
For live rollout, complete applicable cluster checks before applying through the selected
operator or automated path. Report changed behavior, validation evidence, and remaining
operational risk.

## Governance

Amendments MUST use the normal PR workflow, state the reason and affected rules, and keep
this constitution consistent with the detailed operational policy in
[AGENTS.md](../../AGENTS.md). Changes that affect existing deployed state MUST include
the required transition and rollback explanation. Each feature plan and change review
MUST check relevant principles; any exception MUST be justified and cannot bypass the
repository's safety rules.

Constitution versions follow semantic versioning: MAJOR for incompatible principle
removals or redefinitions, MINOR for new principles or materially expanded guidance, and
PATCH for non-semantic clarification.

**Version**: 3.0.0 | **Ratified**: 2026-10-18 | **Last Amended**: 2026-12-02
