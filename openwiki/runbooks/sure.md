---
type: runbook
title: "Sure retirement and retained data"
description: "Retirement status and retained data for the Sure finance app."
tags: [homelab, operations]
---

# Sure retirement and retained data

Sure's Rails/Sidekiq, PostgreSQL, Redis, backup, secret-reader, and ingress
workloads are being removed through GitOps. The Sure Argo application remains
until it has synced the storage-only source and pruned those workloads. Its
namespace and four NFS-backed PVCs are protected from pruning; the associated
PV reclaim policy is `Retain`. The latest scheduled database/upload backup was
Complete during the 2026-12-26 read-only inspection. It shares the QNAP failure
domain with the primary claims, so it is not an off-NAS recovery copy.

Do not use the old setup and rollout commands: they described the retired
runtime. Recovery requires a new reviewed GitOps change, the retained claims,
and the preserved Rails encryption key. This retirement does not delete Sure's
data.
