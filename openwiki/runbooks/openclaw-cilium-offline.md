---
type: runbook
title: "Legacy OpenClaw volume jobs on Cilium"
description: "Legacy OpenClaw volume jobs on Cilium in the homelab."
tags: [homelab, operations]
---

# Legacy OpenClaw volume jobs on Cilium

The active OpenClaw Argo source points at the sibling `openclaw` directory. This staged
overlay renders the same objects with dedicated tokenless service accounts and
bidirectional Cilium denies for the suspended runtime backup and zero-replica
retirement reader. Both Pods stay outside Istio ambient.

The [legacy stack](../../IaC/homelab/us-west-2/apps/openclaw/stack.hcl)
keeps automatic sync disabled while the runtime is stopped. Review pending
retirement reader and backup changes before restoring automatic sync through
Git. Preserve the zero replicas, suspended backup and retained volumes.

The backup copies SQLite into the mounted NFS claim. A CI runner streams reader
files over Kubernetes exec and handles the S3 connection. The kubelet handles
NFS mounts. Neither Pod needs a Service, DNS, Kubernetes API or S3 access.

Render with `kubectl kustomize clusters/homelab/apps/openclaw-cilium-offline`.
Before changing the existing Argo source through a protected PR, confirm Cilium
manages the Pods on their assigned node, including local-host policy enforcement.
Keep the backup suspended and reader at zero during the source change. Verify
only the expected identity and policy changes and retain the existing PVCs.
