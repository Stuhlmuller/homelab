---
type: runbook
title: "Policy Bot runtime updates"
description: "Policy Bot runtime updates in the homelab."
tags: [homelab, operations]
---

# Policy Bot runtime updates

The [Application registration](../../IaC/homelab/us-west-2/apps/policy-bot/stack.hcl)
assigns the Docker Hub proxy's `latest` release channel to Argo CD Image
Updater. Snapshot builds use a separate tag. The updater uses the project
reader in `argocd` and writes an immutable reference to the live Helm
parameter `image.ref`. Renovate excludes this dependency. The Pod uses
the reader in `automation` for proxy pulls.

Helm omits the Deployment until the first digest arrives. Before a source
change, follow the [guarded handoff](../guides/argocd-image-updater.md#kustomize-to-helm-handoff).
Losing the live parameter while pruning is enabled can delete the Deployment.

## Availability during moves

[Policy Bot supports multiple servers](https://github.com/palantir/policy-bot/tree/v1.43.1#deployment).
Keep two replicas on separate hosts and one available during voluntary
disruptions. Prefer the larger nodes and leave a third host available
for rolling updates. The only mounted volume is the read-only configuration
Secret. Verify a real delivery and its resulting check with the read-only
root filesystem before accepting a new version. If a release needs writable
storage, restore the last working digest and qualify that requirement first.

On December 21, 2026, the seven-day peak working set was 30.7 MiB across
39,854 samples. The 64 MiB request keeps twice that peak and leaves room
for an incoming portable Pod on the smallest worker. The limit remains
512 MiB. Recheck peak memory, restarts and per-node headroom after upgrades.

## Verify and recover

1. Check the updater status, the live Application's `image.ref` and the
   Deployment image. Compare the running Pod image ID with the node platform
   manifest selected from that Harbor index. Recheck after an Argo refresh.
2. Run `kubectl -n automation rollout status deployment/policy-bot` and
   open the private UI. Match a real GitHub App delivery to the commit and
   its [resulting policy check](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback).
3. If verification fails, pause the updater and automated sync. Record the
   current source, UIDs and digest privately. Protect the Deployment from
   pruning and restore the previous verified proxy or retained Harbor mirror
   reference through the same guarded Helm parameter. Sync only the Deployment
   with pruning disabled. Verify the UI, webhook and resulting check again.
   Remove the temporary protection after checking the rendered diff, resume
   automatic sync and release the updater once the release channel is safe.
