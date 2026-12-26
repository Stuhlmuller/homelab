---
type: runbook
title: "Deluge VPN"
description: "Deluge VPN in the homelab."
tags: [homelab, operations]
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
