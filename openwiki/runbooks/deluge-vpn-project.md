---
type: runbook
title: "Deluge VPN"
description: "Deluge VPN in the homelab."
tags: [homelab, operations]
---

# Deluge VPN

The Deluge WireGuard client and gateways use `network.py` to configure routes
and firewall rules and `health.py` to monitor tunnel health and provide DNS.

Run the health tests from the repository root.

```sh
python3 -B -m unittest discover -s projects/deluge-vpn -p 'test_*.py'
```

On a Linux Docker host with WireGuard and nftables support, build the image and
run the isolated network fixture.

```sh
bash builds/deluge-vpn/build.sh
bash projects/deluge-vpn/test-network.sh
```

See the [active-active VPN runbook](../guides/deluge-active-active-vpn.md)
for the staged deployment.
