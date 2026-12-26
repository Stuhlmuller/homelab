---
type: overview
title: "Homelab OpenWiki"
description: "Task routes to homelab architecture, workload owners, bug diagnosis, validation, and agent skills."
tags: [homelab, navigation, agents]
sources:
  - id: openwiki-source-0f2091252a9c3383cef44ad0
    resource: repo://.agents/skills/openwiki/SKILL.md
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
generated: { by: "codex", at: "2026-12-26T06:10:50.932Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T08:16:22.916Z
---

# Homelab OpenWiki

Start here for feature work and bug fixes. This wiki connects repository source,
operating decisions, and runbooks. Current code and read-only live evidence
settle discrepancies; dated incident notes are historical evidence.

Keep new pages reachable from this entrypoint through the wiki navigation.
Generated indexes: [root](index.md), [apps](apps/index.md),
[architecture](architecture/index.md), [operations](operations/index.md),
[patterns](patterns/index.md), [runbooks](runbooks/index.md), and
[workloads](workloads/index.md).

## Documentation

- [Full guides and runbooks](guides/index.md)
- [Component runbooks](runbooks/component-runbooks.md)
- [Feature validation and cutover guides](runbooks/feature-validation/index.md)
- [Operational evidence](evidence/index.md)
- [Active and completed execution plans](exec-plans/index.md)

Link new pages from the relevant overview. For evidence, follow
[repository ownership](../AGENTS.md) to `IaC/` for Terragrunt and OpenTofu
or `clusters/homelab/` for GitOps and Talos configuration. Use the
[move procedure](operations/wiki-maintenance.md#evidence-after-a-move)
when relocating guides. Let OpenWiki maintain Claims and indexes.

## Find Task Context

<!-- markdownlint-disable MD013 -->

| Task | Read first | Owning source or skill |
| --- | --- | --- |
| Add or change an app | [Inventory](workloads/inventory.md), [application pattern](patterns/new-application.md) | App manifests under `clusters/homelab/apps/` |
| Fix a bug or regression | [Application notes](workloads/application-notes.md), [runbooks](runbooks/overview.md), [validation gates](operations/validation-gates.md) | Search the app, symptom, or resource name; follow callers, manifests, tests, and relevant incident evidence |
| Change IaC or GitOps | [GitOps flow](architecture/gitops-flow.md), [unit pattern](patterns/new-terragrunt-unit.md) | `IaC/` and the shared Terragrunt catalog |
| Organize GitOps folders | [GitOps flow](architecture/gitops-flow.md) | `clusters/homelab/` |
| Add a platform dependency | [Platform pattern](patterns/new-platform-service.md), [topology](architecture/cluster-topology.md) | `clusters/homelab/platform/` |
| Change secrets or identity | [Secret boundaries](architecture/secrets-and-identity.md) | Secret declarations in `IaC/` and `clusters/homelab/` |
| Diagnose storage or recovery | [Storage and state](architecture/storage-and-state.md), [PVC metrics](operations/pvc-metrics-recovery.md), [etcd scheduling](operations/etcd-scheduler-diagnostics.md) | Workload backup/restore runbooks and [application recovery](guides/application-recovery.md) |
| Diagnose network or access | [Operator Kubernetes access](guides/homelab-onboarding.md#operator-kubernetes-access), [topology](architecture/cluster-topology.md), [ingress](runbooks/tailnet-ingress.md) | Verify the direct API, the protected CI proxy, or the application route used by the affected client |
| Change AI routing | [AI observability](architecture/ai-observability.md) | Caller configuration, LiteLLM/Langfuse contracts, and per-caller acceptance evidence |
| Publish or upgrade images | [Harbor](operations/harbor-oci.md), [chart organization](patterns/helm-chart-organization.md) | Image references in workload manifests |
| Design Harbor repository layout or image policies | [Harbor](operations/harbor-oci.md) | Harbor configuration and workload image references |
| Repair a PR or deliver a rollout | [Validation gates](operations/validation-gates.md) | [PR delivery](guides/pr-delivery.md) |
| Maintain documentation | [Source map](source-map.md), [wiki maintenance](operations/wiki-maintenance.md) | [OpenWiki](../.agents/skills/openwiki/SKILL.md) |
| Plan a larger feature | [Agent workflows](operations/agent-workflows.md) | Repository `speckit-*` skills and `.specify/` templates |
| Resume an authorized task | [Agent workflows](operations/agent-workflows.md) | [Task lifecycle](guides/autonomous-task-lifecycle.md), task evidence and existing delivery owner |

<!-- markdownlint-enable MD013 -->

## Gather Only Needed Context

1. Pick the task route, then locate the owner in inventory or the source map.
2. Search the wiki for the concrete uncertainty and read the matching sections.
   With OpenWiki MCP, use `openwiki_search` then `openwiki_read` with returned
   page and section references. Without it:

   ```sh
   rg -n -i 'tailnet|grpc|transport' openwiki
   rg -n '^## ' openwiki/architecture/cluster-topology.md
   ```

3. Follow source pointers and inspect current callers, configuration, tests,
   and relevant read-only runtime evidence before editing.
4. Update the affected wiki pages with the change. Keep local validation,
   merged source, deployment, and live acceptance distinct.

Do not preload the full wiki. Use [source map](source-map.md) for canonical
paths, [runbooks](runbooks/overview.md) for operations, and
[continuous improvement](operations/continuous-improvement.md) for findings.
Preserve public-repository boundaries: secret references and safe examples
only; no credentials, raw private outputs, or certificate material.
