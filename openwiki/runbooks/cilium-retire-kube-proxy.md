---
type: runbook
title: "Retire Talos-managed kube-proxy"
description: "Retire Talos-managed kube-proxy in the homelab."
tags: [homelab, operations]
---

# Retire Talos-managed kube-proxy

Do this separately from [enabling Service translation](cilium.md#stage-service-replacement).
Require the revision-bound protected receipt, all four agents running full
replacement on the correct LAN devices, and all the Service and mesh checks
above. Keep manual LAN recovery, an off-node etcd snapshot and the original
proxy manifest, image and machine configuration available privately.
This runbook covers Talos v1.11.3 and Kubernetes v1.34.11 in nftables mode.
Stop if the generator, objects or mode differ.

## Disable generation before touching the DaemonSet

On acer compare the Talos manifest with its three live objects. Check for
additional bindings, consumers of the ServiceAccount or another owner.

```sh
talosctl -e "$control" -n "$control" get manifests
talosctl -e "$control" -n "$control" get bmc
kubectl -n kube-system get ds,sa kube-proxy
kubectl get clusterrolebinding kube-proxy
```

Talos [generates the proxy objects](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/manifest.go)
on the control plane. Follow the [local render and apply procedure](../guides/talos-control-plane-maintenance.md#render-and-validate-the-control-plane-changes)
using only the [proxy patch](../../clusters/homelab/talos/patches/controlplane-kube-proxy.yaml).
Require a private diff limited to `cluster.proxy.disabled: true`, strict metal
validation and a no-reboot preview before applying the same file in no-reboot
mode. Verify `10-kube-proxy` disappears and all three Kubernetes objects
and four Pod identities remain unchanged. Keep Flannel disabled. Do not run
a Kubernetes upgrade during this operation.

## Withdraw one translator at a time

Use server previews, UID and resource version preconditions and comparisons
with the saved spec throughout. Change only the DaemonSet strategy from
`RollingUpdate` to `OnDelete` first. Verify no Pods moved. Confirm the
original template has no node affinity and all hostname labels are unique.
Use a single required node affinity term with a `kubernetes.io/hostname`
`NotIn` expression. Add only the current node to the previous exclusions,
in order from zimaboard-0 to zimaboard-2, then acer.

1. Cordon the node. Save the proxy Pod identity and the following inventory
   privately before excluding the node. Confirm the live command selects
   nftables. Verify recovery images are cached and the operator can use the
   same verified `nft` binary independently after the Pod exits.

   ```sh
   kubectl -n kube-system exec "$proxy" -- nft -a -j list tables
   kubectl -n kube-system exec "$proxy" -- nft -a -j list table ip kube-proxy
   kubectl -n kube-system exec "$proxy" -- nft -a -j list table ip6 kube-proxy
   ```

2. Apply the exclusion. Wait for the intended Pod to exit. Verify the
   remaining Pod UIDs, desired count and no replacement on the excluded node.
   Require both saved table handles, contents and the
   [Kubernetes ownership comment](https://github.com/kubernetes/kubernetes/blob/v1.34.11/pkg/proxy/nftables/proxier.go#L429)
   to match on that host. Stop on foreign rules or a changed owner.
3. Use a short-lived, node-bound operator Pod with the verified Harbor
   image, host networking, only `NET_ADMIN`, no API token and no host mounts.
   In one [nft transaction](https://netfilter.org/projects/nftables/manpage.html)
   target only the two verified `kube-proxy` tables by family and handle.
   Validate with `nft --check`, recheck identity and apply the same batch.
   Never flush rulesets, shared chains, IPVS or connection tracking.
   Verify the other tables retain their handles, the two proxy tables
   stay absent and the operator Pod exits.
4. Verify direct LAN access, API, DNS, fresh Service traffic, private
   NodePort, ingress, ambient mTLS allow and deny, network controllers,
   QNAP mounts and writer ownership. Uncordon, verify new sandbox enrollment
   and repeat cross-node probes before continuing.

After zero desired and current Pods, confirm no generator, proxy tables or
consumers have returned. Remove only the verified DaemonSet, binding and
ServiceAccount, in that order, with the same identity and preview checks.
Keep the shared `system:node-proxier` role. Repeat the checks on all nodes
and record the result in #2467 before enabling policy.

## Restore the previous translator

Stop on any failed check. Keep Cilium replacement enabled. Restore the saved
DaemonSet with all four nodes excluded and `OnDelete` if absent. Restore
the account and binding before startup. Reverse exclusions one node
at a time and check both tables, ready backends and fresh traffic after each.
Restore the original strategy only after all four Pods are healthy. Apply
the [generator rollback](../../clusters/homelab/talos/patches/controlplane-kube-proxy-rollback.yaml)
with the same private validation and verify Talos generation and all three
objects. Roll back Cilium separately only after the prior path works.
