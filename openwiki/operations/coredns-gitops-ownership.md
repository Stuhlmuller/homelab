---
type: operation
title: "CoreDNS GitOps Ownership"
description: "Ordered CoreDNS handoff from Talos to Argo CD, with resolver and Harbor access checks for upgrades."
tags: ["homelab", "navigation"]
sources:
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-ac4e5166b14da067a9c57d03
    resource: repo://clusters/homelab/apps/traefik/networkpolicy.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://openwiki/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-c5bae48eacfc2b48af15ad5a
    resource: repo://scripts/ci/traefik-routes-test.py
generated: { by: "codex", at: "2026-10-20T18:25:19.174Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:18:24.858Z
---

# CoreDNS GitOps Ownership

The Talos-to-Argo ownership handoff completed on 2026-09-07. `platform-dns`
owns the six original resources and the CoreDNS policy while preserving DNS behavior and pinning the
running image content. New clusters still require the ordered takeover below;
the declaration alone does not complete it. Follow the [current DNS
checks](#traefik-routing-change). The [archived platform DNS runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/dns/README.md)
records the original handoff checks.

## Placement and node maintenance

The [Deployment](../../clusters/homelab/platform/dns/coredns-deployment.yaml)
prefers the existing `homelab.stuhlmuller.dev/batch-memory=6gi-plus` pool
(`acer`, `zimaboard-0`, `zimaboard-1`). This leaves memory on the smallest
worker for Cilium. Native required hostname anti-affinity matches every
`k8s-app=kube-dns` Pod in `kube-system`, including old rollout revisions.
It prevents two DNS replicas sharing a node. The node preference is soft:
another Linux node remains eligible when the larger pool is unavailable.

Two replicas, `maxSurge: 1`, `maxUnavailable: 0` and `minReadySeconds: 30`
allow one replacement to become steadily Ready before an available old
replica is removed. No new controller or Talos change is involved. This
[Deployment strategy](https://v1-34.docs.kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment)
needs a third distinct schedulable host: hard anti-affinity also excludes
nodes hosting old revisions. Terminating Pods can consume resources beyond
the surge count until their 30-second grace period ends. These settings
govern Deployment updates; they do not provide a PodDisruptionBudget for drains.

`platform-dns` automatically follows `main`. Before merge, refresh these gates
and coordinate one workload at a time; do not overlap the DNS rollout with
drains, Cilium changes or other capacity moves:

1. Verify both current DNS replicas and Service endpoints are Ready on distinct
   hosts. Verify the six resources still belong to `platform-dns` and Talos
   bootstrap DNS remains disabled. Preserve the image digest, Corefile, Service
   address, selectors, RBAC and namespace.
2. Inspect node labels, taints, scheduling state, pressure and current requests.
   Require three distinct usable hosts, including larger nodes able to host the
   surge. On a host without an existing DNS Pod, reserve at least the declared
   `100m` CPU, `70Mi` memory request and one Pod slot, with operational headroom
   for the `170Mi` memory limit and any terminating Pods. The pool label does
   not reserve capacity. A Pending surge is a stop condition, not a reason to
   delete an old DNS Pod or weaken anti-affinity.
3. Before sync, start continuous UDP and TCP DNS checks through `10.96.0.10`
   from existing cluster clients. Check the Kubernetes Service name, a public
   name and `harbor.stinkyboi.com`; retain the expected private Harbor answer.
   Observe the rollout, individual readiness and EndpointSlices:

   ```sh
   kubectl -n kube-system get deployment coredns --watch
   kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide --watch
   kubectl -n kube-system get endpointslices -l kubernetes.io/service-name=kube-dns --watch
   ```

   Run the watches in separate terminals. Require at least two available DNS
   replicas and two Ready Service endpoints on distinct hosts throughout the
   replacement. Stop further maintenance on any DNS, readiness or API failure;
   preserve healthy old Pods and repair capacity or revert the placement through
   reviewed GitOps. A rollout-status success alone does not prove uninterrupted DNS.
4. Accept only after two updated replicas are stably Ready on separate larger
   nodes, the old revision has terminated, `platform-dns` is Healthy/Synced at
   the reviewed revision, and DNS, canonical Harbor TLS and registry access
   checks pass. If the scheduler uses the small-node fallback, DNS availability
   can recover but the Cilium capacity gate remains unmet. During later node
   maintenance, operate on one host only and restore two independent Ready DNS
   replicas before changing another host.

Routine CoreDNS pulls use the Harbor mirror with the same digest as the
[upstream catalog entry](../../scripts/config/harbor-images.json). Pre-pull
the exact Harbor digest on every eligible node, one at a time, while both
existing replicas serve. Verify the CRI reference, digest and node registry
route before rollout. Retain the existing `IfNotPresent` policy. Cached
layers can disappear after garbage collection or node replacement.

For manual [bootstrap or disaster recovery](../guides/harbor-image-mirroring.md#bootstrap-and-recovery)
when Harbor itself needs DNS, recover DNS using the trusted offline image
and matching digest before restarting Harbor. Keep the exception local to
recovery. Reconcile the reviewed Harbor reference and verify fresh DNS and
registry requests before returning to normal operation. Never add a routine
upstream fallback or a bootstrap job to CI.

## DNS policy peer dependency

The [CoreDNS ingress allowlist](../../clusters/homelab/platform/dns/networkpolicy.yaml)
pairs each client namespace with named service accounts. DNS uses UDP and TCP
53. Only Prometheus scrapes TCP 9153. Local kubelet checks use TCP 8080 and
8181. CoreDNS watches the API on TCP 6443 and forwards only to the two
[configured resolvers](../../clusters/homelab/platform/dns/coredns-configmap.yaml)
on UDP and TCP 53. DNS stays outside the mesh to support bootstrap and UDP.

Home Assistant uses the dedicated account in its own namespace. Its
[DNS-only egress](../../clusters/homelab/apps/home-assistant/egress-policy.yaml)
requires the reciprocal query grant here. An HTTP 200 through the API
port-forward can coexist with DNS drops at both CoreDNS replicas.

When adding a DNS client, update both its egress policy and this list.
Check the [rendered contract](../../scripts/ci/coredns-placement-test.py).
A paused client's entry never starts a workload. Migrate clients that use
a default service account before enforcing. Keep temporary probe identities
out of the permanent list and grant their test access separately.

Hold automatic sync before merging changes to multiple DNS Applications.
Reconcile the private backends individually and the CoreDNS policy last.
Check both Ready replicas on separate nodes, the API watch, both forwarders,
Prometheus scrapes, service and external answers over UDP and TCP, and the
Harbor rewrite. Compare policy counters on both nodes. During audit, an
answer alone cannot prove an allowed flow. Stop on unexpected audit events.
For rollback, restore the previous policy through GitOps. On initial
adoption, revert the declaration and verify the exact policy UID before
removing only that policy manually because automatic pruning is disabled.
Repeat the same checks before restoring automatic sync. See
[Runtime Isolation](../runbooks/runtime-isolation.md).

## Traefik Routing Change

The earlier Phase 2a cutover routed the Octelium API and Harbor through
Traefik. The Octelium API rewrite and temporary bridge grant were later
removed. The current [Corefile](../../clusters/homelab/platform/dns/coredns-configmap.yaml)
rewrites only `harbor.stinkyboi.com` to
`traefik-private.traefik.svc.cluster.local`. Clients retain the canonical
Harbor TLS name and SNI. Public DNS forwarding uses `1.1.1.1` and `1.0.0.1`.

Converge Traefik, its certificate and the Harbor backend before applying a
Corefile change. Verify the expected private Service address, canonical TLS,
and an authenticated Harbor pull through the affected Pod path. Verify Talos
node pulls through their separately guarded registry-only host mapping. Use
the [current DNS and callback
checks](../guides/networking-tailnet-ingress.md#acceptance-and-rollback)
when a change affects those paths. The dated takeover and upgrade checks
below retain the historical configuration and observations.

## Why The Handoff Is Required

During September 2026 upgrade preparation, Talos `v1.11.3 upgrade-k8s`
reconciled bootstrap manifests after upgrading Kubernetes. For CoreDNS, its
built-in ConfigMap would drop the then-active internal Octelium rewrite and
replace the explicit Cloudflare resolvers with `/etc/resolv.conf`. Waiting
for Argo self-healing could interrupt DNS. A cluster with both owners still
needs a reviewed ownership handoff before an upgrade. The homelab completed
this handoff on September 7.

An inline ConfigMap cannot override the built-in manifest before reconciliation.
Talos gives [inline manifests priority `99`](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/control_plane.go#L406-L410),
while the default CoreDNS resources use
[`11-core-dns` and `11-core-dns-svc`](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/manifest.go#L191-L209).
The upgrade processes both objects rather than merging their desired content.

## Ordered Takeover

1. Keep Talos CoreDNS enabled. After rollout approval, merge and sync the
   six-resource overlay through the existing `platform-dns` Application.
   The image digest intentionally replaces the Pods while preserving the same
   image content. `maxUnavailable: 0` keeps two available replicas while one
   replacement starts; `maxSurge: 1` permits one additional non-terminating Pod
   and `minReadySeconds: 30` requires sustained readiness. Apply the
   [placement and capacity gates](#placement-and-node-maintenance), including
   a third distinct eligible host for required anti-affinity. DNS Service addressing, Corefile, and all
   other Pod-template fields must remain unchanged.
2. Require the Application to be `Healthy` and `Synced` at the reviewed commit.
   Check that all six actual resources carry their exact Argo tracking IDs:

   ```sh
   set -euo pipefail
   dns_destination_namespace="$(
     kubectl -n argocd get application platform-dns -o json |
       jq -er 'select(.status.health.status == "Healthy" and
         .status.sync.status == "Synced" and
         .spec.destination.namespace == "kube-system") |
         .spec.destination.namespace'
   )"
   kubectl -n kube-system get \
     serviceaccount/coredns clusterrole/system:coredns \
     clusterrolebinding/system:coredns configmap/coredns \
     deployment/coredns service/kube-dns -o json |
     jq --arg destinationNamespace "$dns_destination_namespace" -e '
       .items | length == 6 and all(.[];
         (.apiVersion | split("/") |
           if length == 1 then "" else .[0] end) as $group |
         (.metadata.namespace // "") as $namespace |
         .metadata.annotations["argocd.argoproj.io/tracking-id"] ==
         ("platform-dns:" + $group + "/" + .kind + ":" +
          (if $namespace == "" then $destinationNamespace else $namespace end) +
          "/" + .metadata.name))'
   ```

   Argo CD `v3.4.2` uses the Application destination namespace in tracking IDs
   when an object's namespace is absent or empty, as shown in its
   [tracking implementation](https://github.com/argoproj/argo-cd/blob/v3.4.2/util/argo/resource_tracking.go#L105-L120).
   The ClusterRole and ClusterRoleBinding remain cluster-scoped; their tracking
   annotations contain `kube-system` without adding a resource namespace.

   Also inspect the Application's recorded revision and resource inventory;
   health alone does not prove adoption. Watch the rollout and require at least
   two available replicas throughout. Finish with two updated, Ready replicas
   using the reviewed image digest, with no crash-looping or failed probes;
   Pod UIDs change as expected. From a Pod using cluster DNS, verify public
   name resolution and the current private Harbor answer. Require canonical
   Harbor TLS and authenticated registry access before transferring ownership.
3. Only after these gates pass, render the current private control-plane config
   with the repository patch
   [controlplane-coredns-gitops-ownership.yaml](../../clusters/homelab/talos/patches/controlplane-coredns-gitops-ownership.yaml).
   Strictly validate the complete rendered config and review that the only
   semantic change is `cluster.coreDNS.disabled`; serialization can omit empty
   maps and lists. Preserve credentials, issuer, SANs, node configuration, and
   component versions. Follow the
   [private config rendering and validation workflow](../guides/talos-control-plane-maintenance.md#render-and-validate-the-control-plane-changes),
   producing `/private/tmp/controlplane-coredns-gitops.yaml` for this patch.
   After the separate production approval, apply this candidate with the
   matching Talos `v1.11.3` client in `no-reboot` mode:

   ```sh
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     apply-config --mode=no-reboot \
     --file /private/tmp/controlplane-coredns-gitops.yaml
   ```

   This is the CoreDNS handoff command; the issuer runbook's reboot sequence
   does not apply. Merging this PR alone does not authorize the Talos change.
4. Verify the Talos bootstrap manifest inventory no longer contains
   `11-core-dns` or `11-core-dns-svc`. Talos removes those internal manifest
   resources; it does not delete the existing Kubernetes DNS resources. Verify
   all six remain present and Argo-owned, both replicas stay Ready, the Corefile
   is unchanged, and the DNS lookups still pass. Only then unblock the separately
   reviewed Kubernetes upgrade.

Talos 1.11.3's upgrade dry-run is not a read-only acceptance gate: it can pre-pull
images and reapply the unchanged control-plane configuration during the proxy
step. Use targeted read-only state checks for this handoff; upgrade planning
must account for the documented CLI side effects.

## Returning To Talos CoreDNS

Before enabling the stock Corefile, verify that its resolver path preserves
the private Harbor answer for Pods and supports canonical TLS and an
authenticated pull. Verify the distinct registry-only Talos host mapping and
a node pull separately.

Keep the six DNS objects in place during the ownership handoff. Verify the
stock bootstrap manifests, the existing DNS Service IP, the CoreDNS rollout,
and the Pod DNS and Harbor checks before retiring the Argo CD DNS source.

## Bootstrap And Rollback

Fresh clusters still require Talos-provided DNS before Argo can resolve and
fetch repositories. Omit the disable patch from initial machine configuration,
bootstrap Argo, adopt all six resources, then perform the gated handoff above.
Automating these verified phases in the repository bootstrap workflow remains
follow-up work. This change does not establish a single-apply bootstrap path
with Talos DNS disabled from the start.

Before the handoff, the new resource declarations can be reverted without
deleting the adopted DNS resources because prune and deletion are disabled.
After the handoff, keep all six declarations and the Application; revert only
the desired DNS policy when rolling back a policy change. Re-enabling Talos
ownership needs a separately reviewed plan preserving the required Corefile.
Do not remove GitOps ownership while Talos's default DNS manifests are disabled.

Validation must compare rendered manifests with the current public resource
specifications, including the complete Pod template, Service IPs, selectors,
ports, and RBAC. Local rendering does not prove the live ownership handoff or
DNS and upgrade acceptance gates.

On 2026-09-07, Talos `v1.11.3` strict metal validation and semantic comparison
confirmed the only configuration change was `cluster.coreDNS.disabled: true`.
After the approved six-resource adoption and DNS rollout passed, the candidate
applied in `no-reboot` mode at 05:21:39 UTC. The 05:23 UTC post-handoff gate
confirmed the disabled setting and absence of `11-core-dns` and
`11-core-dns-svc`. All six resource identities and tracking IDs remained intact,
both updated DNS replicas stayed Ready, and the Corefile, Service addresses,
RBAC, and public/internal lookups passed. This completed the DNS prerequisite
for the [Kubernetes maintenance](../guides/kubernetes-1.34.11-maintenance-2026-09-07.md).

The 05:36:50 UTC post-upgrade gate again passed for all six resources, unchanged
DNS policy, and public/internal lookups. Both DNS Pods retained their identities
with zero container restarts and were Ready. Kubelet restarts reasserted their
readiness conditions; these checks do not prove continuous readiness during the
upgrade. Talos DNS ownership remained disabled with both manifest IDs absent.

Related: [GitOps Flow](../architecture/gitops-flow.md), [Workload Inventory](../workloads/inventory.md),
[Validation Gates](validation-gates.md).
