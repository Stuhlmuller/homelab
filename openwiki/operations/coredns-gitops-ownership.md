---
type: operation
title: "CoreDNS GitOps Ownership"
description: "Ordered CoreDNS handoff from Talos to Argo CD, preserving resolver and Octelium rewrite behavior during upgrades."
tags: ["homelab", "navigation"]
sources:
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-ac4e5166b14da067a9c57d03
    resource: repo://clusters/homelab/apps/traefik/networkpolicy.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://docs/evidence/openclaw-enterprise-policy-review.json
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
owns all six CoreDNS resources while preserving DNS behavior and pinning the
running image content. New clusters still require the ordered takeover below;
the declaration alone does not complete it. Source and DNS checks are in the
[platform DNS runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/dns/README.md).

## DNS policy peer dependency

Nine [repository-owned DNS egress policies](../../docs/evidence/openclaw-enterprise-policy-review.json)
allow TCP/UDP 53 only to `kube-system` Pods labeled `k8s-app=kube-dns`. Six
were narrowed in this review; `harbor/harbor-vulnerability-exporter`,
`harbor/harbor-image-signing`, and `nofx/nofx-frontend` already selected those
Pods. The `kube-dns` Service selector and CoreDNS Deployment Pod label use that
value. The static gate checks all nine policies, requires both selector maps to
contain only `k8s-app=kube-dns`, and checks the matching Pod label. A CoreDNS
selector or Pod-label change must update all nine policies in
the same review, or DNS can fail when kube-router enforces NetworkPolicy.
A read-only October 20 inventory matched the six narrowed policy specs to
current live resources. Before enforcement, prove both TCP and UDP Service DNS
on the isolated canary; render equality does not pass that traffic gate. See
[Runtime Isolation](../runbooks/runtime-isolation.md).

## Traefik Routing Change

Phase 2a preserves this ownership handoff and changes only the two internal
hostname rewrites: `octelium-api.stinkyboi.com` and `harbor.stinkyboi.com` now
point to `traefik-private.traefik.svc.cluster.local`. Clients retain the original
TLS name and SNI. Public forwarding remains `1.1.1.1` and `1.0.0.1`.

Converge Traefik, its certificate and upstream routes before this Corefile.
The retained ambient connector uses the authenticated principal
`cluster.local/ns/octelium-client/sa/octelium-client`. Traefik temporarily allows
only that identity on private TLS port 8443; an unauthenticated-source rule does
not admit it. The matching NetworkPolicy names its exact namespace and two Pod
labels, but Flannel does not enforce that policy. Remove these temporary rules
with the connector only after final retirement acceptance. Before and after DNS
reconciliation, require connector readiness and authenticated API access.
Require the expected Service IP plus working native Cordium API requests and
Harbor pulls; name resolution alone is insufficient. Talos hosts use the separate
registry-only Service through their guarded host mapping, not this Pod DNS
rewrite. External DNS and callbacks follow the
[ordered cutover](../../clusters/homelab/apps/traefik/CUTOVER.md).
This prepared source is not evidence of live DNS acceptance. The dated takeover
and upgrade checks below retain their original historical context.

## Why The Handoff Is Required

Talos `v1.11.3 upgrade-k8s` reconciles every bootstrap manifest after upgrading
Kubernetes. Its built-in CoreDNS ConfigMap differs from the repository's
Corefile: it removes the internal Octelium rewrite and replaces the explicit
Cloudflare resolvers with `/etc/resolv.conf`. Waiting for Argo self-healing would
permit a DNS interruption. Any cluster with both owners must complete this
handoff before upgrading. The homelab completed it on September 7.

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
   replacement starts; `maxSurge: 25%` permits one additional Pod. Before sync,
   verify a Ready, schedulable node matching the Pod constraints has at least
   `100m` CPU, `70Mi` memory, and one Pod slot beyond existing requests; also check
   current node pressure. The audit found this request headroom on all four nodes,
   but it must be rechecked at rollout. DNS Service addressing, Corefile, and all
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
   Pod UIDs change as expected. The
   [runbook lookups](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/dns/README.md) must resolve
   public names and the Octelium gateway address correctly through cluster DNS.
3. Only after these gates pass, render the current private control-plane config
   with the repository patch
   [controlplane-coredns-gitops-ownership.yaml](../../clusters/homelab/talos/patches/controlplane-coredns-gitops-ownership.yaml).
   Strictly validate the complete rendered config and review that the only
   semantic change is `cluster.coreDNS.disabled`; serialization can omit empty
   maps and lists. Preserve credentials, issuer, SANs, node configuration, and
   component versions. Follow the
   [private config rendering and validation workflow](../../docs/talos-control-plane-maintenance.md#render-and-validate-the-control-plane-changes),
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

Stage and verify the private Harbor and Octelium answers in DNS reachable from
the Talos nodes before enabling the stock Corefile. Verify Harbor resolution
from both Pod and node contexts. The current Pod rewrites and node host
mapping serve different paths.

Keep the six DNS objects in place during the ownership handoff. Verify the
stock bootstrap manifests, the existing Service IP, the CoreDNS rollout, and
both private lookups before retiring the Argo CD DNS source.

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
for the [Kubernetes maintenance](../../docs/kubernetes-1.34.11-maintenance-2026-09-07.md).

The 05:36:50 UTC post-upgrade gate again passed for all six resources, unchanged
DNS policy, and public/internal lookups. Both DNS Pods retained their identities
with zero container restarts and were Ready. Kubelet restarts reasserted their
readiness conditions; these checks do not prove continuous readiness during the
upgrade. Talos DNS ownership remained disabled with both manifest IDs absent.

Related: [GitOps Flow](../architecture/gitops-flow.md), [Workload Inventory](../workloads/inventory.md),
[Validation Gates](validation-gates.md).
