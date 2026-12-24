---
type: runbook
title: "Runtime Isolation"
description: "Current Pod Security and Istio boundaries, plus Cilium policy verification and historical canary findings."
tags: ["runbook", "security", "kubernetes"]
sources:
  - id: openwiki-source-3f6d0b26d6634f9dca554267
    resource: repo://clusters/homelab/apps/harbor/networkpolicy.yaml
  - id: openwiki-source-259f9ac5704d0293a7850944
    resource: repo://clusters/homelab/apps/mastodon/namespace.yaml
  - id: openwiki-source-a953c7d60cd7a8fdea7b14bd
    resource: repo://clusters/homelab/apps/mastodon/networkpolicy.yaml
  - id: openwiki-source-eb9ba8868bbd263b0cd40e71
    resource: repo://clusters/homelab/apps/octelium-public/configmap.yaml
  - id: openwiki-source-92921fc2790f07b9b1a48bd3
    resource: repo://clusters/homelab/apps/octelium-public/networkpolicy.yaml
  - id: openwiki-source-9cb199d7fd0a511b7c7d689f
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/namespace.yaml
  - id: openwiki-source-1765d2b8de68537c36f7221e
    resource: repo://clusters/homelab/platform/network-policy/canary/fixtures.yaml
  - id: openwiki-source-007543776318a4afbd5fc1b0
    resource: repo://clusters/homelab/platform/network-policy/daemonset.yaml
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://openwiki/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-e6fd9160ab2341143a5d45c8
    resource: repo://openwiki/guides/image-egress-hardening.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://openwiki/guides/runtime-isolation.md
  - id: openwiki-source-54e352b5d1969695ce29dabe
    resource: repo://scripts/ci/network-policy-peers-test.py
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-379810dcab1205ffb941d2cb
    resource: repo://scripts/ci/platform-maintenance-stage.sh
  - id: openwiki-source-79ade26d1f528d349dc08fed
    resource: repo://scripts/network-policy-canary-node.py
  - id: openwiki-source-bdb62680f3d94d9e85b85463d7547a1b
    resource: repo://scripts/network-policy-candidate-report.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-221eda5e9e283a2549066105
    resource: repo://scripts/network-policy-inventory.py
  - id: openwiki-source-ba849f5dbd0942cee0b0087d
    resource: repo://scripts/network-policy-ownership.py
  - id: openwiki-source-a347fb1739a2d297e214f41a
    resource: repo://scripts/network-policy-qualification.py
  - id: openwiki-source-aa83e90c74e65ee6187dbbb5
    resource: repo://specs/003-replace-openclaw-enterprise/research.md
generated: { by: "codex", at: "2026-10-24T03:50:35.181Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:18:24.858Z
---

# Runtime Isolation

Canonical runbook: [`openwiki/guides/runtime-isolation.md`](../guides/runtime-isolation.md)

Pod Security, service accounts, Istio authorization, and workload security
contexts are enforced desired state. Cilium replaced Flannel and kube-proxy.
Check the effective policy mode on every node. Audit verdicts alone do
not establish isolation.
Most existing non-privileged namespaces declare baseline Pod Security. The
unsynced Enterprise foundation declares restricted enforcement for both
`openclaw-system` and `openclaw-agents`; this is source intent, not live
namespace acceptance.

The repository-owned `kube-system/image-rewrite` admission webhook runs under its
own `image-rewrite` ServiceAccount with token automount disabled and no RBAC
bindings. Its handler reads only the reviewed image catalog and mounted TLS
files, so it needs no Kubernetes API permissions or outbound connectivity.
The [webhook policies](../../clusters/homelab/platform/image-policy/image-rewrite.yaml)
select both replicas. Verify TCP 9443 from the API server or control-plane
tunnel and local kubelet probes. Check that neither endpoint has egress
allows. Keep its fail-closed webhook
and canary namespace selector intact when changing this workload identity.
The API server posts to `/mutate?timeout=5s`. Match the exact path separately
from the query. Test a reviewed regular and init image and an unreviewed
image with server-side Pod dry runs in `image-rewrite-canary`. Require the
expected digest substitutions and an explicit policy rejection. A webhook
connection error or HTTP 404 fails the test even when Pod creation is blocked.

## Declared peer narrowing

Source policies select routed gateway and monitoring Pods instead of whole
namespaces. Cloudflared private egress selects the two Istio gateway Pod labels
on TCP/443 and the Octelium ingress dataplane labels on TCP/8080. Harbor
component and vulnerability-exporter metrics ingress selects Prometheus Pods
on TCP/8001 and TCP/8080. Harbor nginx and Mastodon gateway ingress select
`istio=ingressgateway` Pods in `istio-system`; Harbor nginx also retains labeled
Traefik Pods and same-namespace Harbor bootstrap Pods. Mastodon's ambient
namespace requires gateway-origin HBONE TCP/15008 before traffic reaches its
TCP/3000 and TCP/4000 application ports.

[Policy Bot](../../clusters/homelab/apps/policy-bot/networkpolicy.yaml)
allows the local kubelet probe on TCP 8080 from `169.254.7.127/32`.
[Ambient rewrites](https://istio.io/latest/docs/ambient/usage/networkpolicy/)
node probes before they enter the Pod. Verify a fresh ingress allow verdict
for this address and port, Pod readiness and the webhook path. Keep strict
mTLS and application principals unchanged. Recheck the probe source before
adding IPv6 or changing mesh mode.

The offline peer regression ties these selectors to declared Cloudflared
origins, gateway routes, ServiceMonitor settings, and the Mastodon namespace
label. No enforcing canary has tested the flows. Recheck live Service selectors,
EndpointSlices, and Pod labels, then prove allowed paths, Service translation,
ambient HBONE, kubelet probes, and denied peers before activation.

## Historical egress enforcement prerequisite

The following Flannel-era procedure is archived. The kube-router registrations
were retired after migration to Cilium. Do not run the legacy cleanup against
the current cluster.

The 2026-10-12 read-only audit found all Flannel and ztunnel instances Ready,
but readiness does not add egress enforcement. Gateway API CRDs and a
`GatewayClass` were absent; existing Istio Gateway objects use the legacy API.
Envoy Gateway and firewall-only kube-router are now staged in GitOps with
automatic sync disabled. The prior source-only NRI fragment is not the chosen
enforcement path.

Do not enable default-deny egress, `REGISTRY_ONLY`, an egress waypoint, or the
existing NetworkPolicies globally. Some policies are incomplete or deliberately
broad, and image pulls are node/containerd traffic rather than pod egress.
`zimaboard-2` is not a safe canary because it has no dedicated isolation/taint,
limited capacity, system DaemonSets, and a live backup workload.

The reviewed 214-image catalog passed protected publication and authenticated
Harbor pulls in [run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180).
Before activation, finish policy owner/render review, then admit an isolated
tainted canary with measured capacity and local-storage
placement. No existing worker currently qualifies without risking unrelated
stateful workloads. The [2026-10-20 13:07–13:15 UTC post-shutdown capacity recheck](../evidence/openclaw-enterprise-acceptance.md)
found about 3,398 MiB unreserved on the best worker against an initial
4,096 MiB Enterprise reservation, 6,308 MiB actual memory use, and 9.74 GB
root-filesystem space free. Every worker's `/var` uses eMMC and has less than
10.74 GB for a new 10 GiB local claim under the existing `/var/lib` pattern;
`acer` has only 1,802 MiB unreserved against the 2,304 MiB database and gateway
minimum. Unrelated Pods remain on every worker. A `NoSchedule` taint would
leave those Pods in place;
it is not an isolation proof.
The 2026-10-23 recheck still finds `acer` 503 MiB short of the minimum request
despite enough local disk, while the best worker has only 9.00 GiB filesystem
free. Relocating its 38 non-DaemonSet Pods needs about 3,342 MiB against
2,036 MiB combined free on the other nodes. Crossplane's separate 512 MiB
source/live replica drift does not create an isolated canary. Enforcement
remains disabled. The 08:18 UTC recheck on `main` `bcc08cb` separates this
2,304 MiB declared floor from the [initial 4,096 MiB planning reservation](../../specs/003-replace-openclaw-enterprise/research.md)
for API, worker, database, Envoy and gateway: if co-located on `acer`, that
budget exceeds unreserved requests by about 2,295 MiB before startup or peak
margin. `zimaboard-2` has four unrelated Pods, including single-replica
`Recreate` Langfuse PostgreSQL; moving them could leave only 428 MiB by
requests after the enforcer and fixtures, without measured peak or continuity
proof. T022 still has no admitted canary or storage placement.

The [dormant sidecar source](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/traefik/canary/README.md)
renders independently and is absent from the live Traefik Argo source. It has
distinct Pod and Service labels, route ConfigMap, and ServiceAccount. Its
first raw TCP Serve exposes only tailnet 443. The current broad grant reaches
every device regardless of tag; narrow it and prove the applied policy
permits only intended test clients before acceptance. Port 80 needs separate
review. The
Tailscale container alone receives its projected API token and file-backed auth
key. Tailscale creates its mutable state Secret; Argo does not reconcile it.
Backend Istio identity, device identity, capacity, and negative-path probes
remain activation gates. The November 1
read-only capacity recheck found only about 580 MiB sampled peak headroom on
`zimaboard-1`, below the canary's 768 MiB memory limit. `acer` had about
3,164 MiB before that limit and about 2,396 MiB after it; remeasure before
registration, preserve its control-plane reserve, and prove image pull and
admission there.

The November 1 existing-node recheck found `zimaboard-2` using 1,365 MiB of
1,792 MiB physical memory before the 576 MiB enforcer/client limit budget
and 128 MiB reserve. Evacuating only app Pods leaves CoreDNS and metrics-server
outside the allowed inventory; no peak or restart margin is proven.
`zimaboard-0` is only a conditional candidate. A 15:20 UTC PodList recheck
found 64 active app Pods (54 Octelium), an `octelium` gateway-agent DaemonSet,
19 completed backup Pods, and the `kube-system/image-rewrite` Deployment Pod.
The admission code rejects all 85 foreign assigned Pods, including that
DaemonSet, completed Jobs, and ordinary Pods in system namespaces. Deluge,
Radarr, Sonarr, and Bazarr config PVs are locally pinned.
Its 5,838 MiB sampled use against 7,766 MiB physical capacity leaves about
712 MiB after one enforcer, client, Traefik Pod, and reserve, or about 200 MiB
with the current Traefik surge. Neither proves peak or restart safety.
`acer` has 70 nonterminal Pods against 110 allocatable slots; moving all 56
native dataplane-selected Pods there would need 126 slots. Retiring 16 stale
proxies alone fills all 110, before Prowlarr or surge.
[The runbook](../guides/runtime-isolation.md#networkpolicy-canary-on-an-existing-node-2026-11-01)
records the conditional maintenance route: verify local-volume archives;
pause Prometheus and four media apps through GitOps, including Bazarr's
z0-pinned PostSync Jobs; make seven backup CronJobs discard successful Job
history and pause the four media schedules; move Prowlarr through its source
owner and validate `acer`'s 25 already-running emergency Octelium fallback
Pods, including protected CI access. Remove native z0 dataplane eligibility
for a bounded, explicitly accepted outage of the 29 native-only Services
found in the November 1 15:34 UTC selector check; then use a protected,
source-owned `NoExecute` evacuation and atomic handoff to the
canary `NoSchedule` taint before protected admission. This handoff is not
implemented. The current Terraform taint resource can replace the whole Node
taint list when removed, so it must not own the temporary taint. Restore the
missing `homelab-plan` required reviewer and add `shared/kubernetes-node-labels`
to its protected PR plan before any node-label change. The five paused workloads
remove about 2,640 MiB in scheduler-effective requests, closing a 1,315 MiB
destination deficit if all apps moved, but this is request-only math. Prove
actual memory
peaks, restart and Pod-slot headroom around etcd, and fallback path health.

The handoff remains blocked even after its taint implementation exists.
Kubernetes v1.34.11 accepts both `pods/binding` and `bindings`, and a timed
wait, admission denial probes, and a complete PodList cannot prove that an
older admitted Binding handler will not place a foreign Pod after the isolation
check. The API server may time out the response while that handler continues.
The [runbook](../guides/runtime-isolation.md#networkpolicy-canary-on-an-existing-node-2026-11-01)
requires a reviewed placement fence before activation. A temporary Node rename
has no validated Talos no-wipe credential and retirement path, and the four
media `hostPath` PVs remain pinned to the old hostname; it is not a fallback.
A candidate fence reboots the sole `acer` control plane under the fail-closed
guard, then requires a successful post-reboot Kubernetes API Node-annotation
barrier write before a complete PodList and runtime inventory. Reboot plus
PodList alone cannot order older
persisted writes. This source-owned operation and its backup, outage, and
live checks are not implemented; activation remains blocked.

[The read-only Octelium Service inventory](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/scripts/network-policy-octelium-service-inventory.py)
checks complete Service, Pod, and EndpointSlice lists against the 24 emergency
Deployment selectors. It records Service identities and Ready Pod target UIDs,
not endpoint addresses, and keeps admission unproven. The dated 25/29 counts
do not identify all 54 Services; a fresh private report and owner-reviewed
exact identity baseline are still required before outage acceptance.

A November 1 17:03 UTC read-only inventory found 64 Octelium namespace
Services: 25 Ready fallback-covered, 29 native-only, 9 independent of z0, and
1 unresolved Enterprise store Service with one selected unready Pod and no
Ready endpoint. The private full report stays
outside git; this observation does not qualify the outage.

Qualify allowed DNS/API/storage/mesh traffic and denied direct IP, alternate port,
IPv6, and gateway bypass on the canary. Prove enforcer restart, API loss,
IP reuse, rescheduling, cold reboot, and ownership-limited cleanup before
expanding to another node. Stock Enterprise's public TCP/443 requirement
remains broad egress; Kubernetes `NetworkPolicy` does not provide an FQDN
allowlist.

The protected `canary-admit` source path requires a fresh measured placement
receipt and exact Node and system Pod identities. It checks that the enforcer,
cleanup Pods, and fixture traffic are absent, then adds the dedicated
`NoSchedule` taint before the selector label. A complete cluster-wide label
inventory must exclude every other selected Node before mutation and just
before labeling; a conflicting post-patch read removes its own label and keeps
the taint. Admission requires a raw, unpaginated assigned-Pod `PodList` with a
resource version and rejects any `NoExecute` taint. The temporary evacuation
handoff is not implemented; it cannot be treated as an admitted canary. After
a qualifying traffic probe, exact reviewed GitOps commits
prune the fixtures and then the enforcer. Unrelated commits may land before,
between, or after these two dedicated commits. The protected stage walks full
first-parent history from the qualify SHA and rejects intervening policy
runtime-source changes under the guarded operational roots or Nix flake
inputs. The static gate accepts only five exact policy/canary source
phases; private receipts and live checks still gate protected operations.

Apply the fixture prune and verify
the live `network-policy-canary` namespace and all fixture workloads are absent
before ownership capture. The owner reviews the private full firewall snapshot
and freshly approves its digest before `owned-cleanup` can delete those
objects. Capture through release require a complete node Pod inventory
matching the reviewed system DaemonSet UIDs plus the validated cleanup Pod
while it runs. After cleanup Pod deletion, release rechecks that only reviewed
system Pods remain immediately before removing the taint. An incomplete list
or foreign, terminating or replaced Pod blocks the stage. A system Pod restart
changes its UID and blocks the immutable placement path pending separately
reviewed recovery. A partial deletion requires a new capture and approval.
Inventory checks and firewall deletion are not atomic: a taint-tolerating Pod
could arrive during deletion. Live activation remains blocked until isolated
placement rules that out or a reviewed repository-owned isolation path exists.
`canary-release` verifies the cleanup, ownership and original placement
receipts, the exact two dedicated commits in current `main` history, absent fixture
namespace and workloads, and an empty owned firewall. It removes the label
first and waits for cleanup DaemonSet Pods to disappear cluster-wide, then
rechecks the node Pod inventory before removing the taint. A survivor or
timeout retains isolation. These staged paths do not make a current worker
eligible.

The nine repository-owned DNS egress policies now select only CoreDNS Pods on
TCP/UDP 53. Static renders check their peer and the matching Service/Deployment
selectors; live DNS qualification on the isolated canary remains pending.

See [Validation Gates](../operations/validation-gates.md) and [Workload Inventory](../workloads/inventory.md).
