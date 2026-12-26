---
type: runbook
title: "Deluge metrics"
description: "Diagnose RPC failures, VPN failures and cached zero counts."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
sources:
  - id: openwiki-source-80a45e646dfda566d8b3ec96
    resource: repo://clusters/homelab/apps/prometheus/deluge-servicemonitor.yaml
  - id: openwiki-source-20ca58f0cc913d13d83f877a
    resource: repo://projects/deluge-metrics/daemon-metrics.py
---

# Deluge metrics

The [exporter](../../projects/deluge-metrics/daemon-metrics.py) checks two
dependencies independently. Read the health gauges before interpreting counts.
The cache starts with all zeros and waits 60 seconds between refreshes.
The ServiceMonitor scrapes every 45 seconds, so two samples can represent
one observation. Allow the first refresh to finish after a restart.

| Signal | What to check |
| --- | --- |
| `deluge_daemon_rpc_healthy` | A zero means the authenticated query failed. The exporter returns zero for both counts in that case. |
| `deluge_vpn_healthy` | A zero means the local Gluetun health check failed. A successful RPC query alone cannot establish VPN health. |
| `deluge_torrents_total` and `deluge_torrents_error` | With healthy RPC, compare the catalog size with the number of entries in the Error state. |

If the scrape itself is missing, check the
[ServiceMonitor](../../clusters/homelab/apps/prometheus/deluge-servicemonitor.yaml)
and target before diagnosing either dependency. For a daemon failure, follow
the [health checks](../operations/validation-gates.md#deluge-daemon-health).

When changing an exporter, update its matching pod checksum in the
[Helm values](../../clusters/homelab/apps/deluge/values.yaml).
