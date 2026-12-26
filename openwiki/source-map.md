---
type: overview
title: "Source Map"
description: "Maps wiki topics to canonical guides, operational runbooks, and source ownership."
tags: [knowledge-base, source-map]
sources:
  - id: openwiki-source-8547ae9691c6849e109e322b
    resource: repo://clusters/homelab/apps/mastodon/runtime-externalsecret.yaml
  - id: openwiki-source-bf69918d51d510f8b19906f1
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/kustomization.yaml
  - id: openwiki-source-4b551d11e16fb851a8676ce2
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/journal.yaml
  - id: openwiki-source-0937bc5dca6b0bf79ccdb46a
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/rbac.yaml
  - id: openwiki-source-7965c9b2bfe3b80fc14078ae
    resource: repo://clusters/homelab/apps/openclaw-enterprise/kustomization.yaml
  - id: openwiki-source-c958193eeb53c54a55498c5c
    resource: repo://clusters/homelab/apps/radarr/values.yaml
  - id: openwiki-source-8412fea3ae511bb478ea11c7
    resource: repo://clusters/homelab/apps/sonarr/values.yaml
  - id: openwiki-source-525dc48d8fcc6d9dc8800af0
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-81eb22463f7e995fa8bd3b58
    resource: repo://IaC/homelab/us-west-2/apps/mastodon/stack.hcl
  - id: openwiki-source-249f8996a9ec8263ee227cf0
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise-foundation/stack.hcl
  - id: openwiki-source-1ce4e7c935caaec6b4eb2529
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl
  - id: openwiki-source-7caf2808e7e765d8ee6ecc56
    resource: repo://IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl
  - id: openwiki-source-c0298bf2a9abe434d64356e2
    resource: repo://IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf
  - id: openwiki-source-f9b9c190e30dec01f9ffe9c9
    resource: repo://IaC/terragrunt-catalog/modules/entra-owner-mail/main.tf
  - id: openwiki-source-20ca58f0cc913d13d83f877a
    resource: repo://projects/deluge-metrics/daemon-metrics.py
  - id: openwiki-source-c930834bd7a98c0fced6f108
    resource: repo://projects/deluge-metrics/daemon-status.py
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:04:13.742Z
---

# Source Map

This wiki summarizes repository source files; it does not replace them. Use
this map to jump from wiki pages back to canonical files before changing
desired state.

## Top-Level Guidance

| Source | Wiki page | Purpose |
| --- | --- | --- |
| `README.md` | [Homelab Knowledge Base](quickstart.md) | Project overview, repository map, and first-read navigation |
| `AGENTS.md` | [Continuous Improvement](operations/continuous-improvement.md) | Agent workflow, safety boundaries, ownership, ongoing stewardship |
| `openwiki/guides/homelab-onboarding.md` | [Homelab Onboarding](runbooks/homelab-onboarding.md) | Talos and cluster onboarding |

## Runbooks

| Source | Wiki page |
| --- | --- |
| `openwiki/guides/argocd-bootstrap.md` | [Argo CD Bootstrap](runbooks/argocd-bootstrap.md) |
| `openwiki/guides/argocd-app-onboarding.md` | [Argo CD App Onboarding](runbooks/argocd-app-onboarding.md) |
| `openwiki/guides/image-automation.md` | [Image Automation](runbooks/image-automation.md) |
| `openwiki/guides/ci-cd.md` | [CI/CD](runbooks/ci-cd.md) |
| `clusters/homelab/apps/traefik/route-config/routes.yaml` | [Staged mesh ingress and callbacks](runbooks/tailnet-ingress.md) |
| `clusters/homelab/platform/tailnet-dns/values.yaml`, and `IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl` | [Separate tailnet resolver ownership](runbooks/tailnet-ingress.md#cutover-utilities), [topology](architecture/cluster-topology.md#canonical-endpoints) |
| `openwiki/runbooks/traefik-cutover.md` | [Ordered DNS, Mac, callback and CI acceptance](runbooks/tailnet-ingress.md#cutover-utilities) |
| `openwiki/guides/networking-tailnet-ingress.md` | [Tailnet And App Ingress](runbooks/tailnet-ingress.md) |
| `openwiki/guides/octelium.md` | [Octelium](runbooks/octelium.md) |
| `IaC/terragrunt-catalog/modules/entra-owner-mail/` | [Retired owner-mail PATCH](architecture/secrets-and-identity.md) |
| `openwiki/runbooks/fleet-free-entra.md` | [Retired Platform SSO boundary and historical identity evidence](architecture/secrets-and-identity.md#fleet-free-identity-boundaries) |
| `openwiki/guides/rollback-argocd-apps.md` | [Argo CD App Rollback](runbooks/rollback.md) |
| `openwiki/guides/runtime-isolation.md` | [Runtime Isolation](runbooks/runtime-isolation.md) |
| `openwiki/guides/secrets-aws-ssm.md` | [AWS SSM Secret References](runbooks/secrets-aws-ssm.md) |
| `openwiki/guides/storage-nfs.md` | [NFS Storage](runbooks/storage-nfs.md) |
| `openwiki/guides/talos-control-plane-maintenance.md` | [Talos Control-Plane Maintenance](runbooks/talos-control-plane-maintenance.md) |
| `openwiki/guides/validation-runbook.md` | [Validation](runbooks/validation.md) |

## App And Platform Notes

| Source | Wiki page |
| --- | --- |
| `clusters/homelab/apps/` | [Application Notes](workloads/application-notes.md) |
| `clusters/homelab/apps/openclaw-enterprise-foundation/` | [Namespace, database, secrets and TLS](architecture/secrets-and-identity.md#dormant-openclaw-enterprise-boundary) |
| `clusters/homelab/apps/openclaw-enterprise/` | [Chart, hooks and Envoy resources](patterns/helm-chart-organization.md) |
| `clusters/homelab/apps/openclaw-enterprise-operator/` | [Journal storage and reader permissions](runbooks/argocd-app-onboarding.md) |
| `clusters/homelab/apps/mastodon/runtime-externalsecret.yaml` | [Mastodon runtime credentials](architecture/secrets-and-identity.md#mastodon-credential-boundary) |
| `clusters/homelab/platform/` | [Application Notes](workloads/application-notes.md) |
| `IaC/homelab/us-west-2/apps/` | [Argo CD App Onboarding](runbooks/argocd-app-onboarding.md) |

Both Enterprise stack registrations disable automatic sync. Verify the
registered Applications before inferring live state from these directories.

## Task lifecycle

Start with [repository ownership](../AGENTS.md) and follow the
[delivery process](guides/pr-delivery.md) for signed changes.

## Media playback compatibility

For [playback diagnosis](guides/arr-playback-policy.md), compare the
[Sonarr](../clusters/homelab/apps/sonarr/values.yaml) and
[Radarr](../clusters/homelab/apps/radarr/values.yaml) mounts. They share
a downloads claim but use separate libraries. For queue issues, compare
[RPC results](../projects/deluge-metrics/daemon-status.py) with the
[VPN gauge](runbooks/deluge-metrics-project.md).

## Runtime image ownership

The [shared Application module](../IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf)
uses Argo CD write-back for managed images. Compare the Application override
with the image in Git and the running digest.
