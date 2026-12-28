---
type: runbook
title: "Home Assistant"
description: "Home Assistant in the homelab."
tags: [homelab, operations]
sources:
  - id: openwiki-source-6fd08ff21f8e27f91bf5840f
    resource: repo://clusters/homelab/apps/home-assistant/kustomization.yaml
  - id: openwiki-source-67338dfd492481a17f2180d2
    resource: repo://clusters/homelab/apps/home-assistant/lan.yaml
  - id: openwiki-source-3965af3d6681953a71d72f73
    resource: repo://clusters/homelab/apps/home-assistant/values.yaml
  - id: openwiki-source-5c1dea0d739404e5d25de00c
    resource: repo://clusters/homelab/platform/multus/lan-dhcp.yaml
generated: { by: "codex", at: "2026-12-28T04:26:44.763Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-28T04:26:44.763Z
---

# Home Assistant

Home Assistant Container runs one instance on Talos. Use
<https://home.stinkyboi.com> over Tailscale with native Home Assistant
authentication behind the [dedicated Envoy gateway](../../clusters/homelab/apps/home-assistant/gateway.yaml).
The backend remains a ClusterIP on TCP 8123.

## Pocket ID

Use the [upstream integration](https://github.com/christiaangoossens/hass-oidc-auth/releases/tag/v1.4.0)
on the retained config volume. The chart mounts the [login settings](../../clusters/homelab/apps/home-assistant/kustomization.yaml)
and generated client secret read-only in the application container.
The issuer enforces `homelab-users`. Keep API tokens, Companion sessions,
webhooks and WebSocket authentication native.

1. On a replacement volume, restore the original owner and verify
   independent local access first. Install the unmodified contents of
   `hass-oidc-auth.zip` v1.4.0 under `/config/custom_components/auth_oidc`.
   Verify SHA-256
   `b0d27b8128ccc9bdca9f0962fd5fa44c5c790c34fa6c01851b73a8ac4b43a0fb`.
   The pinned container includes aiofiles and joserfc.
2. Preserve other settings in `/config/configuration.yaml` and add
   `auth_oidc: !include /run/home-login/login.yaml` once. Validate the
   configuration and restart. Verify discovery from the container and
   the exact S256 callback at `https://home.stinkyboi.com/auth/oidc/callback`.
3. The steady configuration requires an existing subject binding.
   For initial linking, independently verify the owner of both accounts,
   exact case-sensitive local username and exclusive client membership.
   Username linking can bypass local MFA. Enable it only for that
   supervised first login. Restore the managed settings, restart and
   verify the same owner ID, a single OIDC credential and a second login.
   Never enable username matching for a shared group. Adding an unlinked
   member alone cannot create a Home Assistant user.
4. Test the [local login](https://home.stinkyboi.com/?skip_oidc_redirect=true),
   dashboard and Companion app. Revoke Pocket ID group membership and
   the user's Home Assistant refresh tokens when removing access.
   Review local credentials separately.
5. For rollback, remove the auth_oidc include and restart before
   withdrawing mounts, client or network permissions. Keep the retained
   authentication store intact. Never restore a temporary linking option.

## First setup and recovery

Keep the route disabled until the owner account exists, including when
restoring onto an empty claim. Use the Kubernetes API tunnel for setup
and recovery.

```sh
kubectl -n home-assistant port-forward svc/home-assistant 8123:8123
kubectl get ciliumnodes -o custom-columns='NODE:.metadata.name,CIDR:.spec.ipam.podCIDRs'
```

Open <http://127.0.0.1:8123> and finish onboarding. In **Settings → System →
Network → HTTP server**, enable **Trust X-Forwarded-For** and set **Trusted
proxies** to `10.245.0.0/22`. This covers the four current Cilium pod subnets
across gateway replacements. Confirm the change within five minutes after
restart. Reconnect the tunnel if necessary.

Before restoring this range, verify the Cilium and Istio restrictions below.
Home Assistant accepts forwarded headers from any address in the range
that can reach it. If node subnets change, review the assigned Cilium ranges
and test a replacement gateway and an unrelated pod before expanding trust.
[Home Assistant stores HTTP settings](https://www.home-assistant.io/integrations/http/)
on the retained claim after YAML migration. Keep proxy settings in the UI.

## Verify private access

Cilium allows the dedicated gateway's service account over HBONE on TCP 15008 and the
rewritten kubelet probes. Strict mTLS and the Istio allow rule restrict
application traffic to the dedicated gateway's principal on TCP 8123. Mesh default deny
and the [egress policy](../../clusters/homelab/apps/home-assistant/egress-policy.yaml) protect the primary interface.

Check that tailnet DNS returns the private gateway address and public DNS
has no record. Verify the HTTPS frontend, a 401 from unauthenticated
`/api/`, and an `auth_required` message from `wss://home.stinkyboi.com/api/websocket`.
Sign in and verify the dashboard. Confirm an unrelated workload still
cannot connect. Revert the route, DNS entries and policy changes together
to restore tunnel-only access without replacing the claim.

## LAN discovery

Keep the gateway and default route on `eth0`. Under **Settings → System →
Network**, select only `lan0` for discovery after a fresh install or restore
and restart Home Assistant. The [Multus attachment](../../clusters/homelab/apps/home-assistant/lan.yaml)
gets a DHCP address on `enp2s0`. Check for a `10.1.0.0/24` address and
mDNS and SSDP memberships on `lan0` with `ip addr` and `cat /proc/net/igmp`.
Check **Settings → Devices & services** for discoveries. The secondary
interface bypasses Cilium. Verify that Istio rejects a direct LAN request
to port 8123 and the private gateway still works.

Check `kubectl -n kube-system logs ds/multus-lan-dhcp -c dhcp` for the
current lease. If the [DHCP daemon](../../clusters/homelab/platform/multus/lan-dhcp.yaml)
restarts independently, recreate the Home Assistant pod once the daemon
is ready so it acquires a managed lease again. Remove the attachment from
the workload before retiring the daemon so Multus can release the lease.
Local Bluetooth and USB radios still require hardware configuration.

## Local storage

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
