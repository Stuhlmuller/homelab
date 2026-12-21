---
type: runbook
title: "Home Assistant"
description: "Home Assistant in the homelab."
tags: [homelab, operations]
---

# Home Assistant

Home Assistant Container runs one instance on Talos. Use
<https://home.stinkyboi.com> over Tailscale with native Home Assistant
authentication. The private DNS view points to Traefik's private Service.
Only the websecure listener serves this host using the existing wildcard
certificate. The backend remains a ClusterIP on TCP 8123.

## First setup and recovery

Keep the route disabled until the owner account exists, including when
restoring onto an empty claim. Use the Kubernetes API tunnel for setup
and recovery.

```sh
kubectl -n home-assistant port-forward svc/home-assistant 8123:8123
kubectl -n traefik get pods -l app.kubernetes.io/name=traefik -o wide
```

Open <http://127.0.0.1:8123> and finish onboarding. In **Settings → System →
Network → HTTP server**, enable **Trust X-Forwarded-For** and enter only the
current Traefik Pod IPs under **Trusted proxies**. Confirm the change within
five minutes after restart. Reconnect the tunnel if necessary. Repeat after
a proxy IP changes and remove retired IPs. A stale list can cause HTTP 400.
[Home Assistant stores HTTP settings](https://www.home-assistant.io/integrations/http/)
on the retained claim after YAML migration. Leave configuration.yaml intact.

## Verify private access

Cilium allows Traefik's service account over HBONE on TCP 15008 and the
rewritten kubelet probes. Strict mTLS and the Istio allow rule restrict
application traffic to Traefik's principal on TCP 8123. Mesh default deny
and DNS-only egress remain in force.

Check that tailnet DNS returns the private Traefik address and public DNS
has no record. Verify the HTTPS frontend, a 401 from unauthenticated
`/api/`, and an `auth_required` message from `wss://home.stinkyboi.com/api/websocket`.
Sign in and verify the dashboard. Confirm an unrelated workload still
cannot connect. Revert the route, DNS entries and policy changes together
to restore tunnel-only access without replacing the claim.

The workload uses standard pod networking. Integrations that require
LAN multicast discovery, a local Bluetooth adapter, or USB radios need
additional networking or hardware configuration. Integrations that
support direct device addresses can be configured in Home Assistant.

The retained `home-assistant-config` claim stores `/config`, including
the SQLite recorder and authentication state, on `zimaboard-0`. A single
replica and Recreate updates keep one writer on the local filesystem.
The claim survives application pruning or deletion. In Home Assistant,
create and download backups under **Settings → System → Backups**. Store
the backup and its emergency kit away from the node. Restore a downloaded
backup during onboarding on a replacement installation if the disk is lost.

## Encrypted QNAP checkpoint

The [retained backup claim](../../clusters/homelab/apps/home-assistant/recovery.yaml)
stores operator-created, signed and encrypted whole-claim archives. Keep the
native backup and emergency kit. The QNAP copy has no scheduled refresh.
Before a change, test signing and decryption outside the cluster. Use a
private workspace and record the exact release, claim UID and capture time.

1. Hold automatic sync on this Application. Confirm a single writer and no
   autoscaler. Scale it to zero and wait for clean termination. Verify no
   other Pod mounts the claim. Use the [stopped capture procedure](../guides/application-recovery.md#stopped-configuration-captures).
2. Use a tokenless operator Pod labeled
   `app.kubernetes.io/name=home-assistant-recovery` outside Service selectors.
   Verify Cilium isolation in both directions. Mount the source read-only
   as UID 10001. Stream the complete tree, including hidden files and
   SQLite sidecars, through the API into operator-side GPG signing and
   encryption. Check the signature and archive contents before resuming.
   No private key or plaintext configuration belongs on the backup volume.
3. Remove the source reader, restore the original replica count, check
   readiness and the HTTP route, then restore automatic sync. Use a
   separate isolated Pod mounting only `home-assistant-backups`. Copy
   ciphertext to a private staging directory, flush, verify SHA-256 and
   link under a new digest-derived name without overwriting earlier copies.
4. Mount the backup read-only on a different worker. Verify the hash and
   signature again. Restore into bounded, network-isolated scratch with no
   production mounts. Compare recorder counts and latest timestamps, check
   SQLite integrity and start the matching build without external access.
   Remove scratch and transfer Pods. Preserve original state on failure.
   This test does not qualify SQLite WAL on network storage.

On December 21 the local writer exited cleanly. The signed capture matched
a second read, and a different worker retrieved identical ciphertext from
QNAP. The restricted restore matched 33 files, the recorder's state, event
and statistics counts and their latest timestamps. Both the restored UI
and the unauthenticated API returned the expected 200 and 401 responses.
The alerts coordinator timed out on DNS under isolation. SQLite passed
integrity checks before startup and after shutdown. This exercise did
not test the native emergency kit, integrations or NAS loss.

## Application rollback

Roll back application changes with a reviewed Git revert. Check compatibility
before starting an older version against upgraded configuration or recorder
state. Use a pre-upgrade backup if a downgrade needs older data.

Publish the pinned image through Harbor before activating the Application.
The registration uses the targeted Terragrunt apply workflow.
Verify that Argo CD has reconciled the new namespace in the live
`homelab` AppProject before registering the workload.
