---
type: runbook
title: "Deluge VPN"
description: "Default Gluetun egress and isolation checks for the staged dual-gateway design."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
sources:
  - id: openwiki-source-e563eb1e40a7ed46cbb0edc7
    resource: repo://clusters/homelab/apps/deluge/active-active/gateways.yaml
  - id: openwiki-source-da6cabb06e22dbb34540a0f7
    resource: repo://clusters/homelab/apps/deluge/active-active/kustomization.yaml
  - id: openwiki-source-653e94c230cb8a02b742f512
    resource: repo://clusters/homelab/apps/deluge/values.yaml
---

# Deluge VPN

The [default deployment](../../clusters/homelab/apps/deluge/values.yaml)
uses Gluetun alongside a single Deluge daemon. Check
[VPN and daemon health](deluge-metrics-project.md) separately.

The [staged profile](../../clusters/homelab/apps/deluge/active-active/kustomization.yaml)
moves WireGuard egress onto two gateways. Only the network path is redundant.
The daemon still owns a single catalog, and both paths share the WAN.
The profile's image tag is a placeholder.

Before cutover, follow the [gateway test plan](../guides/deluge-active-active-vpn.md)
with a pinned image and an isolated synthetic client. Verify that traffic
stays inside the tunnel during failure and recovery. Keep the production
catalog out of these tests.
