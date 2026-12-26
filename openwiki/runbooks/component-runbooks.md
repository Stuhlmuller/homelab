---
type: overview
title: Component runbooks
description: Operating procedures for workloads, platform services, and custom projects.
tags: [runbooks, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
sources:
  - id: openwiki-source-ff95f25900efd6e7c38f0c43
    resource: repo://clusters/homelab/apps/seerr/backup.mjs
  - id: openwiki-source-20ca58f0cc913d13d83f877a
    resource: repo://projects/deluge-metrics/daemon-metrics.py
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
---

# Component runbooks

For media incidents, choose the check that matches the failure. Seerr
validates the database snapshot before publication. Deluge exposes separate
daemon and VPN signals. A successful check of one dependency leaves the
others untested.

- [AgentBox runtime build](agentbox-build.md)
- [Cilium migration trial](cilium.md)
- [Cleanuparr queue monitoring and dry-run safeguards](cleanuparr.md)
- [codex-cloud-signer](codex-cloud-signer-project.md)
- [Dedicated CI Kubernetes API proxy](tailscale-ci-api-proxy.md)
- [Dedicated Renovate cache capacity drill](renovate-cache-capacity-drill.md)
- [Dedicated Renovate package-cache corruption drill](renovate-cache-corruption-drill.md)
- [Deluge daemon and VPN health metrics](deluge-metrics-project.md)
- [Deluge VPN failure testing](deluge-vpn-project.md)
- [Fleet Free and Microsoft Entra for family devices](fleet-free-entra.md)
- [Google Workspace login on Fleet-managed Macs](fleet-google-login.md)
- [harbor-vulnerability-exporter](harbor-vulnerability-exporter-project.md)
- [Home Assistant](home-assistant.md)
- [Homelab PR conflict resolver](kagent-pr-resolver-project.md)
- [Homepage](homepage.md)
- [Hosted Renovate private registry candidate](traefik-renovate-registry-candidate.md)
- [image-rewrite](image-rewrite-project.md)
- [Immich](immich.md)
- [Kagent logical capture](kagent-backup.md)
- [kagent-alert-adapter](kagent-alert-adapter-project.md)
- [Legacy OpenClaw volume jobs on Cilium](openclaw-cilium-offline.md)
- [litellm-gateway](litellm-gateway-project.md)
- [Maintainerr collection safeguards and SQLite recovery](../guides/maintainerr.md)
- [Media backup storage and workload identity](aws-media-backup.md)
- [Media sign-in and client compatibility](../guides/sso-media.md)
- [OpenClaw Enterprise reconciler](openclaw-enterprise-project.md)
- [OpenClaw gateway proxy](openclaw-proxy-project.md)
- [openwiki-viewer](openwiki-viewer-project.md)
- [Policy Bot runtime updates](policy-bot.md)
- [Portable workload balancing](descheduler.md)
- [QNAP playback and transcoding limits](../guides/arr-playback-policy.md)
- [Radarr and Sonarr configuration recovery](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery)
- [Retire Talos-managed kube-proxy](cilium-retire-kube-proxy.md)
- [Seerr gateway access and restore testing](seerr.md)
- [Shared public Cloudflare tunnel](public-tunnel.md)
- [Staged CI API proxy registration](tailscale-ci-api-proxy-registration.md)
- [Staged Immich Valkey backup](immich-valkey-backup.md)
- [Staged Tailscale cutover](traefik-cutover.md)
- [Sure](sure.md)
- [WireGuard and AirVPN on family Apple devices](fleet-wireguard-airvpn.md)
