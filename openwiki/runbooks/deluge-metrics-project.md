---
type: runbook
title: "Deluge metrics"
description: "Deluge metrics in the homelab."
tags: [homelab, operations]
---

# Deluge metrics

Exports Deluge daemon and VPN health metrics. The daemon exporter uses
`daemon-status.py` for Deluge RPC and renders the scrape response once per
refresh. The active-active VPN proxy forwards
the VPN health endpoint's metrics.

The [Deluge deployment](../../clusters/homelab/apps/deluge/) mounts both
exporters through Kustomize components. Run the RPC fixture with
`python3 -I projects/deluge-metrics/deluge-daemon-status-test.py`.

Update the matching pod checksum in the Helm values when changing an exporter.
