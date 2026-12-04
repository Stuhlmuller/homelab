---
type: runbook
title: "AgentBox Kata Pilot"
description: "Dormant Kata declaration, Talos extension preservation, read-only host and box inspection, and unpassed live acceptance gates."
tags: ["runbook", "agentbox", "kata", "talos", "isolation"]
---

# AgentBox Kata Pilot

Canonical runbook: [AgentBox Kata pilot](../../docs/agentbox-kata.md).
The [foundation](../../docs/agentbox-pilot.md) owns developer namespaces, RBAC,
admission, quotas, storage and the local CLI box workflow.

The [image publication contract](../../docs/agentbox-pilot.md#private-image-and-credentials)
pins public provider source and publishes through protected homelab CI into the
private `agentbox` Harbor project. Separate publisher and reader robots keep the
pilot's `harbor-pull` Secrets out of other private projects. Generated SSM
parameters must be applied before the Harbor consumers merge. Publication
requires a signed, completely pulled digest receipt; the pilot's `runtimeImage`
remains unset until that evidence and worker selections are reviewed. This
registry integration changes live Harbor desired state when merged; the
disabled pilot Applications do not make that integration dormant.

The staged [RuntimeClass](../../clusters/homelab/platform/agentbox-kata/runtimeclass.yaml)
selects only `agentbox.dev/kata-pilot=qualified` workers and uses the official
`kata` handler with 250m CPU / 130Mi memory overhead. Its
[Application](../../IaC/homelab/us-west-2/apps/platform-agentbox-kata/stack.hcl)
has automated synchronization, pruning and self-healing disabled. No worker is
selected, upgraded or labeled by this source.

The [selection](../../scripts/config/agentbox-kata.json) is intentionally null.
The maintained [read-only checker](../../scripts/agentbox-kata-check.py) rejects
that state before API access. Once the owner reviews an actual worker, it can
check installed Talos/extensions, virtualization prerequisites, and an existing
box's placement, guest kernel and current PVC/subPath ownership. The
[offline fixtures](../../scripts/ci/agentbox-kata-check-test.py) test parser and
guard behavior; they do not establish runtime isolation.

Activation requires a complete preserved Talos schematic and real installer
digest, available worker capacity, private runtime-image publication, controlled
Kata guest and PVC restart tests, actual network-denial probes and developer
RBAC checks. Claude and Codex each need a real native-login/hosted-connector
acceptance and normal token-renewal check. These gates are unpassed. A node
label or NetworkPolicy manifest is not evidence of their success.

On failure, keep developer access closed and preserve PVCs. Stopping a box and
destroying it have different data consequences. Follow the canonical rollback
section before changing the node image or removing the RuntimeClass.
