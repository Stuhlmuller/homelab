---
type: architecture
title: "Cluster Topology"
description: "Talos node roles, API endpoints, scheduling capacity, Octelium recovery placement, and control-plane maintenance constraints."
tags: ["architecture", "talos", "kubernetes"]
sources:
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://openwiki/runbooks/traefik-cutover.md
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-e84e79af70aa76ff1e5928ad
    resource: repo://openwiki/guides/argocd-node-pressure-2026-10-10.md
  - id: openwiki-source-95ccd2be90fc4c1345dfbda6
    resource: repo://openwiki/evidence/acer-cordium-capacity-2026-10-17.json
  - id: openwiki-source-b1ffa4114052aa5dfacab93d
    resource: repo://openwiki/guides/talos-control-plane-maintenance.md
  - id: openwiki-source-d15d8af567654cd0f94c3158
    resource: repo://IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl
generated: { by: "codex", at: "2026-10-19T05:01:55.414Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-29T05:33:11.026Z
---

<!-- markdownlint-disable MD013 -->

# Cluster Topology

## Current Shape

The homelab is a Talos Linux Kubernetes cluster with one active seed
control-plane node and three Zimaboard workers.

Verified on 2026-09-07 after the
[Kubernetes patch maintenance](../operations/kubernetes-patch-maintenance-2026-09.md):
all four nodes are Ready on Kubernetes `1.34.11` and Talos `1.11.3`. All four
boot IDs were preserved. The single control-plane topology is unchanged;
its API interruption caused temporary dependent-controller restarts.

| Node | Address | Role | Notes |
| --- | --- | --- | --- |
| `acer` | `10.1.0.199` | control-plane | Canonical Talos and Kubernetes API endpoint |
| `zimaboard-0` | `10.1.0.200` | worker | Hyphenated Kubernetes node name |
| `zimaboard-1` | `10.1.0.201` | worker | Former Cordium Workspace placement |
| `zimaboard-2` | `10.1.0.202` | worker | Hyphenated Kubernetes node name |

The [September 12 control-plane feasibility assessment](../operations/existing-node-control-plane-feasibility-2026-09-12.md)
identifies `zimaboard-0` and `zimaboard-1` as possible additional members.
It separates potential API/etcd quorum improvement from the unresolved workload
capacity, eMMC qualification, endpoint, and restore requirements; no roles changed.

## Small-disk Worker Image Headroom

All three Zimaboard workers use the same manual
[75/65 kubelet image GC overlay](../../clusters/homelab/talos/patches/worker-small-disk-image-gc.yaml).
The first two activations on `zimaboard-1` and `zimaboard-2` left
`zimaboard-0` at 85/80. That worker also has a 29 GB image filesystem.
At 79% usage, one more cold pull can bring usage past 80% while the
old 85% trigger still leaves unused images in place. Follow the
[render and maintenance gates](../guides/homelab-onboarding.md#small-disk-worker-image-headroom)
on each worker separately. Talos restarts kubelet without rebooting the
host. Keep eviction thresholds unchanged, preserve recovery access and
verify storage and services. Track live activation in #2467.

The supplied Cilium preparation observations were approximately 4.95 GB free
of 28.91 GB on `zimaboard-2` and 6.5 GB free of 29 GB on `zimaboard-1`, with
effective GC 85/80 and an imagefs eviction floor of 15%. That leaves only
approximately 0.61 GB and 2.15 GB above that floor before cold image expansion.
Refresh these measurements before use. GC 75/65 aims to reclaim unused images
earlier, but cannot guarantee enough reclaimable storage. Cilium admission
still requires measured compressed/expanded image headroom, inodes and growth
margin, with successful native GC and no pressure. Track activation and
acceptance in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

## Worker Recovery History

On December 1, 2026, `zimaboard-0` stopped posting kubelet heartbeats under
severe memory and local eMMC I/O pressure. Talos remained reachable and
Maintainerr returned HTTP 502 because its SQLite volume is local to the
worker. The trigger remains unconfirmed. The [degraded worker recovery
path](../guides/talos-control-plane-maintenance.md#degraded-zimaboard-0-recovery)
captures and checks a private SQLite copy before reboot, retains the original
volume, and verifies a new boot ID and private Maintainerr access.

Initial inspection on 2026-09-02 found `acer`, `zimaboard-0`, and
`zimaboard-1` Ready. `zimaboard-2` was NotReady; its last kubelet
heartbeat was `2026-08-26T16:56:41Z`. Istio was Degraded and Multus was
Progressing, with Octelium replacement Pods stranded on that worker.
Authenticated Talos access was restored from the current control-plane
configuration without resetting any node. The replacement local `os:admin`
certificate expires on 2027-09-02, and a fresh etcd snapshot was copied off
`acer`. The reviewed Octelium Talos DNS SAN was then applied without a reboot
and verified on the live server certificate. The reviewed worker preflight
passed, but an authenticated reboot of `zimaboard-2` stalled in
`stopAllPods` while gracefully stopping the unhealthy kubelet. A subsequent
power-cycle restarted the node: all four nodes, every non-terminal cluster Pod,
and all five Pods bound to `zimaboard-2` were Ready. Talos reported kubelet,
CRI, and containerd healthy; the worker retained no Octelium dataplane label.
No force-deletion was attempted. See
[Homelab Audit — 2026-08-30](../operations/audit-2026-08-30.md) and issue
[#775](https://github.com/Stuhlmuller/homelab/issues/775).

Read-only live inspection on 2026-08-28 found `zimaboard-1` and
`zimaboard-2` NotReady with stopped kubelet heartbeats; `acer` and
`zimaboard-0` remained Ready. Both failed workers still answered on the LAN and
Talos TCP/50000. Immediately before `zimaboard-1` stopped reporting, OpenClaw
grew from `530Mi` to `5.36Gi` and all user containers reached `6.51Gi` on its
`7.58Gi` physical memory. This strongly correlates the outage with memory
starvation, but authenticated Talos logs are required to distinguish kernel OOM
from severe thrashing. At that time, the available local Talos client
certificate had expired and did not match the current cluster CA; authenticated
access was restored on 2026-09-02.

Sync the OpenClaw `4Gi` containment limit before recovering `zimaboard-1`.
Recover these configured nodes with a current authenticated
`.talos/talosconfig` or physical console or power access. Do not use
`--insecure`, and do not force-delete their single-writer workloads without
first fencing the old node.

On 2026-09-02, `zimaboard-1` repeated the OpenClaw failure after seven leaked
hook relays remained blocked in page faults. Memory availability fell to about
`132Mi`, load exceeded `119`, I/O pressure exceeded 97%, and local eMMC reads
queued until kubelet stopped reporting. Talos and the NAS endpoint remained
reachable; no node-scoped evidence established an NFS outage. Eviction started
replacement PVC workloads on `acer`, so only a confirmed reset and new boot ID
fence the old writers. Restarting kubelet or networking is unsafe.

On 2026-09-26 at about 21:56 UTC, `kubectl get node zimaboard-1` again reported
`Ready=Unknown` with `NodeStatusUnknown: Kubelet stopped posting node status`.
The OpenClaw Pod still showed both containers running with zero restarts, but
its Pod `Ready` condition was false, the Deployment had `0/1` Ready replicas,
and kubelet-backed logs and exec requests timed out. This interrupted the final
live `openrouter/free` response probe after OpenRouter OAuth had completed and
stored its profile; it does not invalidate the merged configuration or prove
the model route can serve traffic. Preserve the node and single-writer PVC
state. With authenticated Talos access, inspect kubelet, kernel/OOM, memory,
I/O-pressure, and boot-ID evidence before any recovery. After the node is Ready,
require OpenClaw `1/1` Deployment readiness, exact Argo revision, an OAuth-ready
`openrouter/free` model status, and one successful response before closing the
rollout.

After its earlier recovery, the scheduler placed several zero-request Argo CD
controllers and Prometheus on the 1.28 GiB-allocatable `zimaboard-2`; it then
fell below 82 MiB available memory and stopped heartbeating. That worker later
recovered after evictions released memory. `zimaboard-1` also resumed healthy
heartbeats on its unchanged boot and kubelet reconciled the old Pods, so no
reboot or cordon was justified. Keep it schedulable until OpenClaw rolls
forward: current affinity excludes `acer` and the dataplane worker, while
`zimaboard-2` cannot meet the 2 GiB init request. Any later drain or reboot is
separate healthy maintenance.

On 2026-10-10, `zimaboard-2` twice lost kubelet heartbeats under memory and
I/O pressure. An Argo CD application controller used about 658 MiB during the
first stall; Talos later became unreachable and a physical power-cycle restored
the worker. After boot, a controller and Langfuse worker landed together there,
using about 634 MiB and 495 MiB. During that second stall, Kubernetes evicted
the controller and the node returned Ready without another manual mutation.
The [Argo reconciliation incident](../guides/argocd-node-pressure-2026-10-10.md)
records its timeline; neither observation proves an OOM kill.

## Monitoring Contract

Grafana alerting treats this four-node set as the expected hardware inventory
through `clusters/homelab/apps/grafana/values.yaml`. The node rules watch
`acer`, `zimaboard-0`, `zimaboard-1`, and `zimaboard-2` with kube-state-metrics
and kubelet/cAdvisor metrics for inventory count, Kubernetes readiness,
pressure conditions, and workload CPU/memory use against reported machine
capacity.

Kube-state-metrics availability has a dedicated critical alert. The expected
hardware inventory rule only evaluates while that scrape is healthy, so a
telemetry outage cannot be misreported as four missing machines. The dedicated
alert also makes it explicit that the kube-state-metrics-backed readiness and
pressure rules have no current data.

Update the Grafana alert regex and expected count in the same change that adds,
removes, or renames a node.

## Workload Scheduling

The [node-label unit](../../IaC/terragrunt-catalog/units/live/kubernetes-node-labels/terragrunt.hcl)
marks `acer`, `zimaboard-0` and `zimaboard-1` with
`homelab.stuhlmuller.dev/batch-memory=6gi-plus`. Use this selector for portable
batch jobs that could exhaust the smallest worker. Its 1.28 GiB allocatable
memory cannot cover even a single Fleet backup at its 2 GiB limit. The label
does not reserve free memory. Keep the live Descheduler headroom check.

The [kagent controller](../../clusters/homelab/apps/kagent/values.yaml) prefers
these larger nodes through native chart affinity with weight 100. This is a
preference, so `zimaboard-2` remains a fallback. Its memory request and limit
stay unchanged. The UI, generated agents and PostgreSQL keep their
existing placement. See the [rollout checks](../guides/kagent.md).

For recurring backups, include the [exclusive batch component](../../clusters/homelab/components/exclusive-batch/kustomization.yaml)
and label participating CronJobs `homelab.stuhlmuller.dev/batch: exclusive`.
It applies the label to each Pod and requires [Pod anti-affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#inter-pod-affinity-and-anti-affinity)
on `kubernetes.io/hostname` across all namespaces. The scheduler holds a
second member until another eligible node is available. Stagger schedules
and monitor Job deadlines because waiting for placement consumes runtime.
The [hourly Renovate job](../../clusters/homelab/apps/renovate/cronjob.yaml)
shares the exclusive slot on `acer` while its retained cache pins it there.
The [runner memory budget](../guides/renovate.md#check-memory-during-a-run)
is a 1 GiB request and a 3,328 MiB limit. The Descheduler check includes
the 64 MiB initializer in the limit and reserves the full exclusive slot
even during a run. Check pending Pods and the hourly completion alert
because waiting for placement consumes part of the 40-minute deadline.

Bazarr's [nightly backup](../../clusters/homelab/apps/bazarr/backup-cronjob.yaml)
and [PostSync backup](../../clusters/homelab/apps/bazarr/backup-job.yaml) also
join the group. Both remain pinned to `zimaboard-0`, where the local config
claim is bound. Their existing schedule and deadlines stay unchanged. The
required hostname anti-affinity serializes them with other group Pods on that
node.

Fleet labels both the [nightly CronJob](../../clusters/homelab/apps/fleet/backup-cronjob.yaml)
and the [PostSync Job](../../clusters/homelab/apps/fleet/backup-job.yaml).
The same rule keeps both off nodes already running a participating batch Pod.

The media PostgreSQL backup and isolated restore verifier share this component
so they cannot run on the same host at once. Only the backup selects
`batch-memory=6gi-plus`; the verifier remains pinned to `zimaboard-1` with its
existing seccomp profile. Both Pod templates carry the exclusive batch label.

The [Radarr backup](../../clusters/homelab/apps/radarr/backup-cronjob.yaml)
reads the QNAP claim on a node labeled `batch-memory=6gi-plus` and shares
the exclusive batch slot. This selector only affects backup Pods. Verify
the scheduled archive before changing application placement.

The [Deluge backup](../../clusters/homelab/apps/deluge/backup-cronjob.yaml)
stays pinned to `zimaboard-0`. Its 800 MiB restore verifier selects
`batch-memory=6gi-plus`. Both CronJobs join the exclusive group, so their Pods
cannot share a host with each other or another exclusive batch workload.

The [Sonarr config backup](../../clusters/homelab/apps/sonarr/backup-cronjob.yaml)
also joins the group and selects `batch-memory=6gi-plus`. This applies only to
the portable backup job. The Sonarr application keeps its existing placement.

CleanUpArr's [initial PostSync backup](../../clusters/homelab/apps/cleanuparr/backup-job.yaml)
and [daily backup](../../clusters/homelab/apps/cleanuparr/backup-cronjob.yaml)
also join the group and remain pinned to `zimaboard-0`. The daily run is at
05:22 Pacific, seven minutes after Bazarr's 04:45 start plus its 30-minute
deadline. This preserves a short buffer without changing either job's deadline.

Before applying the unit or replacing a node, run
`kubectl get nodes -L homelab.stuhlmuller.dev/batch-memory -o wide` and
`kubectl get nodes -o custom-columns=NODE:.metadata.name,MEMORY:.status.allocatable.memory`.
Require at least 6 GiB (6291456 KiB) allocatable on every selected node,
Ready and no memory pressure. Review the plan and apply serially. Verify
the labels before enrolling a job. Revert dependent selectors before
removing the labels to avoid stranding scheduled backups.

The Argo CD bootstrap Helm values exclude `zimaboard-2` for all Argo CD
components, and the Langfuse worker chart values exclude it as well. Both use
required node affinity; the other three nodes remain eligible. Argo CD requests
two controller replicas, but the committed values do not guarantee that they
land on separate nodes. These are repository desired-state constraints, not
evidence of a completed production rollout.
Talos on `zimaboard-1` does not expose AppArmor enforcement, so repo-owned
support Pods use RuntimeDefault seccomp and explicitly request an unconfined
AppArmor profile to clear stale server-side-applied defaults.

### Acer rollout capacity

The Acer request changes are based on 15 days of cumulative cgroup memory
peaks. They project 2,024 MiB of scheduler relief, including 176 MiB of
recurring backup reservations. Fleet's database preparation init request
still determines its effective Pod request. The Mastodon restore reservation
keeps its current request while the protected release preflight awaits a
fresh successful restore.

The affected movable serving Pods stay assigned to Acer. The request changes
do not lower memory limits. The shared ztunnel and Multus DaemonSets preserve
their non-surging rollout policies. Check the native Octelium endpoints before
rolling their single-replica fallbacks and verify backup execution and LiteLLM
rollout headroom after reconciliation. See the
[capacity measurements and trial budgets](https://github.com/Stuhlmuller/homelab/issues/793).

### October 17 Cordium capacity preparation (historical)

Acer's measured allocatable memory was 15,260.7 MiB against 14,483 MiB of
requests. The [capacity receipt](../evidence/acer-cordium-capacity-2026-10-17.json)
records seven-day Pod-specific working-set peaks and proposes reclaiming
1,664 MiB there: unused Crossplane core/RBAC controllers enter zero-replica
standby, Multica backend/frontend/PostgreSQL requests become 128/320/320 MiB,
and Langfuse PostgreSQL becomes 128 MiB. The stateless Langfuse web Pod moves
from `zimaboard-1` to Acer with a 1280 MiB request against a 920.6 MiB peak.
Its 2 GiB limit and all persistent storage stay unchanged. Acer's projected
request headroom after the move is 1,161.7 MiB. Restore both Crossplane
controllers before adding packages or compositions.

`zimaboard-1` is the Cordium-eligible node. Its observed request headroom was
710.5 MiB; removing the old 2 GiB Langfuse web reservation projects
2,758.5 MiB before one 2 GiB Workspace and 710.5 MiB afterward. The former
chart placement supported a rolling web replacement onto Acer. These were
desired-state projections, not live rollout proof; this paragraph records the
retired Cordium capacity plan. See the historical [standby and rollback
procedure](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/crossplane/README.md#standby-for-cordium-capacity).

Cordium has been retired. [Langfuse web](../../clusters/homelab/apps/langfuse/values.yaml)
prefers `acer` and can fall back to either larger worker. Only the undersized
`zimaboard-2` is excluded. On December 21, 2026 the kubelet reported 1,837 MiB
available on `zimaboard-0` with web running there. Fleet's exclusive backup
slot needs 2,048 MiB, Seerr and the QNAP writer need 288 MiB combined and
an incoming Bazel cache needs 256 MiB. Keep the backup limits intact.
Before moving web, check Acer can fit its 1,280 MiB request and 2 GiB limit
alongside the Renovate slot and one incoming Pod. Repeat the
[live capacity check](../runbooks/descheduler.md#validation-and-rollback)
after placement and before expanding eviction eligibility.

### Octelium dataplane capacity

Terragrunt assigns the Octelium dataplane label only to `zimaboard-0`.
It also owns `octelium.com/override-gw-ip=10.1.0.200` on that node so the
gateway advertises the LAN address reachable through the declared Tailscale
subnet route. The gateway agent reads this annotation at startup; run the
documented Octelium upgrade path after changing it, then verify the live
Gateway status before testing an off-LAN CLIENT session.

The node metadata module keeps label manager `terragrunt` and uses
`terragrunt-node-annotations` for annotations. Each resource sends a separate
server-side apply request, so sharing a manager makes an annotation update
remove that manager's omitted labels. Annotation ownership is established
before labels reconcile to preserve the gateway address during the handoff.
Full apply [37412936155](https://github.com/Stuhlmuller/homelab/actions/runs/37412936155)
exposed this on 2026-10-06 at 04:29:32 UTC: the annotation update removed
`zimaboard-0`'s dataplane label and the gateway DaemonSet deleted its only Pod.
Restore the reviewed module through the trusted LAN Terragrunt recovery path
in [CI/CD](../guides/ci-cd.md#octelium-ci-access-setup), then verify the
label, annotation, gateway readiness, and normal CI access together.

The reviewed Terragrunt plan removed the dataplane label from undersized `zimaboard-2` on
2026-08-30 before any reboot; live inspection confirmed the label absent, all
bound Octelium Pods terminating, and no PVC consumers on that node. The worker
remains in the cluster without native dataplane eligibility.
The August 2026 outage showed that the former two-worker pool was unsafe:
a failover can start 51 dataplane-selected Deployments plus the node-local
gateway agent at once. Seven-day measurements put the full fleet near 3.1 GiB
memory at p95, while its declared memory requests total only about 315 MiB.

Do not use the existing control-plane node or `zimaboard-1` as the steady-state
replacement dataplane target. The control-plane node has etcd and rollout pod-slot risk;
`zimaboard-1` already hosts the Octelium control plane and stateful workloads.
After the 16 stale `*.homelab` service proxies are removed, the retained
dataplane still uses about 2.7 GiB memory at p95 and creates 35 Deployment Pods
plus the gateway agent.

The [existing-node NetworkPolicy canary route](../guides/runtime-isolation.md#networkpolicy-canary-on-an-existing-node-2026-11-01)
uses `acer`'s already-running emergency fallback Pods during a bounded native
dataplane outage. It does not add native dataplane eligibility to `acer`:
70 existing active Pods plus 56 selector-bound Pods from `zimaboard-0` would
exceed its 110 allocatable Pod slots, even before Prowlarr or surge. Prove
fallback and protected CI access, list uncovered native paths, and accept their
outage before changing the `zimaboard-0` label. A November 1 15:34 UTC selector
check found 25 fallback-covered and 29 native-only Octelium Services. Its
protected node-label PR plan and exact-identity taint handoff are not yet
implemented. No placement change is admitted from scheduler requests alone.
A temporary `zimaboard-0` Node rename is not an admitted isolation shortcut:
the kubelet needs a matching Node credential, no reviewed Talos no-wipe rejoin
and old-Node retirement path exists, and four media `hostPath` PVs are pinned
to its current hostname. The canary remains blocked on a proven placement
fence for older Binding requests.
The single `acer` control plane permits a candidate full-reboot fence while a
fail-closed placement guard and `NoExecute` remain active. A successful
post-reboot Kubernetes API Node-annotation barrier write must precede a
complete Pod and runtime inventory;
reboot and PodList alone do not order older persisted writes. This path still
needs a reviewed source-owned operation, tested guard, etcd backup, outage
acceptance, and live proof before activation.

The [application egress policy overlay](../guides/runtime-isolation.md#application-egress-policy-overlays)
packages egress isolation and opt-in CoreDNS access for admitted namespaces.
Each application declares the other destinations it needs.

The durable recovery requirement is a dedicated third dataplane-capable worker
with enough real memory and pod capacity for that retained fleet plus startup
and rolling-update headroom. No hardware choice or sizing is declared yet.
Before assigning its label, remove the stale services, set representative proxy
requests, and validate the chosen node against measured use. The declarative
label path is `IaC/terragrunt-catalog/units/live/kubernetes-node-labels/terragrunt.hcl`.

### Temporary August 2026 recovery

For the outage of both labeled dataplane nodes,
`clusters/homelab/apps/octelium-enterprise/emergency-dataplane.yaml` runs 25
uniquely named temporary Deployments on `acer`: the Octelium ingress, shared
Octovigil authorization service, Portal, login, Auth API, admin API,
CI Kubernetes API, and 18 public WEB Service proxies. The
public set is AFFiNE, Argo CD, Homepage (at `compass.stinkyboi.com`), Cordium, the Enterprise
console, Deluge, Dispatcharr, Grafana, LiteLLM, Multica, n8n, NOFX,
OpenClaw, Policy Bot, Prowlarr, Radarr, and Sonarr. Existing Service selector
labels restore these paths without a new Service, ingress, port, node label, or
controller-owned Deployment patch. Cordium and the Enterprise console retain
their required digest-pinned managed sidecars; Cordium gets a bounded writable
`/tmp` for its bbolt cache. Temporary containers are capped at 256 MiB except
the measured Auth API and admin API managed containers, which request 384 MiB
and are capped at 512 MiB.

During retirement, the AFFiNE and Argo CD fallback proxies run on
`zimaboard-0` to free 128 MiB of requested memory on `acer` for LiteLLM
rollouts. Their native proxies stay on `zimaboard-1` and serve while each
fallback reschedules. Both Services keep their existing selectors. The canary inventory excludes
these two fallbacks when measuring evacuation of `zimaboard-0`.

The 24 temporary service-proxy Pods intentionally use only the primary
Kubernetes network. The ingress Envoy resolves their existing Kubernetes
Services, and Vigil listens on all Pod interfaces. Attaching Octelium's
secondary Multus network would require the privileged gateway agent that is
deliberately absent from the control-plane node. Each fallback embeds its
generated `octelium.com/svc-uid`; refresh that value if Octelium recreates the
corresponding Service.

Keep Multus `connectionLimit` at `4`; lowering it to `1` or `2` is not a safe
capacity fix. The [upstream option](https://github.com/k8snetworkplumbingwg/multus-cni/pull/1510)
limits simultaneous Unix-socket connections to the thick daemon so its
delegated CNI child processes stay within the daemon container's memory budget.
It does not limit scheduler placement or the final number of proxy Pods. During
the August 2026 failure, the limit was already
`4`: 51 dataplane-selected Pods were created in eight seconds, an unrelated
client Pod joined the same window, container starts continued for about 27
seconds, and `zimaboard-2` became NotReady 44 seconds later. Multus peaked near
`24Mi` memory and `162m` CPU, far below its `512Mi` memory limit, with no
observed container OOM event before telemetry stopped. The node exposes only
about `1.28Gi` allocatable memory, so even the retained fleet's `2.7Gi` p95
cannot reach steady state there. A lower connection limit would only queue CNI
work and can add head-of-line delay to every node-local CNI operation; it would
not remove the overcommit. Revisit the value only with a controlled startup
test on a correctly sized dedicated dataplane worker.

Retain Multus `v4.3.0` and `connectionLimit: 4`; a version rollback is rejected
for this outage. The [v4.3.0 release](https://github.com/k8snetworkplumbingwg/multus-cni/releases/tag/v4.3.0)
and [connection-limit implementation](https://github.com/k8snetworkplumbingwg/multus-cni/pull/1510)
show an opt-in Unix-listener cap, while Kubernetes v1.34.1
[GenericPLEG](https://github.com/kubernetes/kubernetes/blob/v1.34.1/pkg/kubelet/pleg/generic.go#L232-L258)
gets pod state through CRI sandbox and container lists, not CNI. No controlled
reproduction ties the limit to the worker hang, and rollback would remove its
burst-memory protection while restarting the thick daemon.

`kube-multus-ds` uses `system-node-critical` to prevent ordinary pods from
starving node CNI on a recovered or saturated worker. This follows Kubernetes
[critical DaemonSet guidance](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/#how-daemon-pods-are-scheduled),
matches [Talos v1.11.3 Flannel](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/internal/k8stemplates/testdata/flannel-daemonset.yaml#L82),
and addresses the version-independent condition in
[Multus issue #1531](https://github.com/k8snetworkplumbingwg/multus-cni/issues/1531).
It cannot revive an unreachable kubelet; the NotReady workers still require an
operator reboot or physical recovery before GitOps can roll out this hardening.

The Multus installer and daemon pull the same digest from upstream GHCR.
Harbor Core needs Multus to create a pod, so pulling the CNI from Harbor can
stall recovery even when the image layers are already cached. The Cilium
coexistence trial installs the declared Multus manifest and checks both
admitted image references before waiting for the DaemonSet. After a rollout,
verify four Ready Multus pods, the Harbor registry authentication challenge,
and ready Octelium service proxy endpoints.

Fleet and Immich backups can start before Istio ambient enrollment when
containerd selects the Multus-only configuration ahead of the chained
configuration. The [ambient CNI qualification runbook](../guides/runtime-isolation.md#qualify-ambient-cni-enrollment)
records the timing evidence, the rejected owned-chain configuration, and the
gates for an operator-controlled worker canary.

## Staged Cilium Migration

The [workload isolation and portability plan](../exec-plans/active/workload-isolation.md)
records the capacity prerequisites and acceptance checks for the cluster rollout.
The [capacity holds and recovery steps](../exec-plans/active/workload-isolation.md#capacity-holds-and-recovery)
cover six temporarily paused services on `zimaboard-0`. Recheck actual
headroom including restartable init containers and scheduled Jobs before
moving another Pod or resuming a service.

The [AgentBox qualification](../runbooks/cilium.md#agentbox-network-qualification)
exercises a separate container-only path on a disposable control-plane node.
It tests a Multus primary delegate with Flannel address allocation, Cilium
policy and Istio ambient enrollment. The [operator pilot](../guides/agentbox-pilot.md#container-only-pilot-on-acer)
remains paused at zero replicas during the Cilium primary-CNI transition. Its
post-steady pod templates omit Multus network annotations and use the ordinary
Cilium primary with namespace-default Istio ambient enrollment. The legacy
dedicated attachment remains only for rollback until retirement.
[Admission](../../clusters/homelab/apps/agentbox-foundation/admission.yaml)
caps direct StatefulSet writes and scale requests at one replica.
[Uptime Kuma](../../clusters/homelab/apps/uptime-kuma/monitors.json) checks
the supervisor, provisioner, Cilium agent and operator. Traffic tests still
verify isolation separately. Track live acceptance in
[#2451](https://github.com/Stuhlmuller/homelab/issues/2451).

The [inference endpoint](../../clusters/homelab/apps/agentbox-foundation/acer/inference.yaml)
is the paused AgentBox proxy on acer, in `ai`. The post-steady policy pairs
the exact pilot instance with the proxy's ambient listener and pairs the
proxy with the managed LiteLLM identity. The proxy fixes the upstream and
path to chat completions. Istio checks the service account and port.

The [acer StatefulSet](../../clusters/homelab/apps/agentbox-foundation/acer/box.yaml)
retains DNS capture and remains at zero replicas. The operator replaces the
historical public grant with a [CoreDNS-only rule](../../clusters/homelab/platform/cilium/agentbox-isolation.yaml)
for that exact pilot instance. The foundation closes the older DNS and
public HTTPS objects in both namespaces. Verify DNS over both transports,
the inference path and denied public and registry HTTPS before a reviewed
restart. The pinned Harbor image and the existing admission policy govern
the approved image source. Node pulls use their separate controls.

The [dedicated provisioner](../../clusters/homelab/apps/agentbox-foundation/local-path-application.yaml)
uses the AgentBox directory under the writable kubelet bind on acer.
The host-only directory used by the first claim did not expose the
initializer's account files to kubelet during `subPath` setup. Keep that
claim offline. The [pilot runbook](../guides/agentbox-pilot.md#container-only-pilot-on-acer)
identifies the active claim and the consumed quota.

The [platform-cilium Terragrunt stack](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl)
declares the Cilium 1.20.5 Argo CD Application in `kube-system`, after
`platform-dns`. Automatic sync is disabled. The coexistence values
preserve Flannel, Multus, and kube-proxy. The retained pilot overlay restricts
Cilium to acer and enforces policy on the opted-in veth. The staged registration
now selects a separate, manual [four-node coexistence overlay](../../clusters/homelab/platform/cilium/values-coexistence.yaml).
The operator first verifies the staged route receipt. A separate
`homelab.stuhlmuller.dev/cilium-coexistence` label admits agents and Envoy
on one node at a time while Flannel remains primary. The unchanged pilot
values support rollback. [Coexistence onboarding](../guides/argocd-app-onboarding.md#cilium-manual-coexistence-registration)
records chart side effects, resource reservations and the unresolved protected
acceptance, restore, hold and capacity gates. The standalone node migration manifest is outside the Application's
sources. Use the [Cilium rollout checkpoints](../runbooks/cilium.md#rollout-checkpoints)
to qualify live activation and node cutover separately. The protected route
preflight runs in the existing Cilium migration workflow. It uses the
scoped production Tailscale CI identity for Kubernetes and authenticates
directly to the Talos control plane over the verified Tailscale subnet route.
It keeps revision-bound route evidence in a private receipt.

The [Istio system overlay](../../clusters/homelab/apps/istio/kustomization.yaml)
selects istiod, the gateway, the CNI agent and ztunnel by service account
and workload. Each policy selects both directions. Keep Cilium in audit
until the control plane, monitoring and transport checks below pass.
The gateway needs the [tunnel origins](../../clusters/homelab/apps/public-tunnel/configmap.yaml)
and Traefik's [Mastodon route](../../clusters/homelab/apps/traefik/route-config/routes.yaml).
An old VirtualService alone does not authorize a new backend. Check current
clients and authorize the destination before reactivating a dormant route.

Hold automatic sync on the affected Applications before merging a batch.
Reconcile each policy individually from the signed revision with pruning
disabled. Verify endpoint identity, DNS, discovery, admission webhooks from
the control plane, probes, certificate renewal, Prometheus scrape health
and gateway responses. Check new ambient pod enrollment and cross-node
HBONE separately. The enrolled Pod owns its application traffic, so avoid
granting ztunnel unrestricted access to application backends. Check future
waypoints and sidecars before enrollment. If a path fails, stop, roll the
affected policy back through GitOps and retest before restoring automatic
sync. Record traffic evidence in
[#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

After every node is on steady Cilium, retire Talos-managed Flannel as a
separate, one-node-at-a-time stage. Talos owns the primary CNI selection and
generated Flannel resources. Multus remains separately managed. Steady
Cilium retains kube-proxy. Inventory active NAD plugin chains and Pod network
annotations first, including the AgentBox Flannel delegate. The detailed
acceptance and rollback gates are in the [Flannel retirement runbook](../runbooks/cilium.md#retire-talos-managed-flannel).

The [service replacement overlay](../../clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml)
uses direct API access and host-only socket load balancing to preserve
Istio interception. Only the `enp2s0+` LAN uplink is selected for service
traffic. Verify the match on each node before activation. Registration is manual. Verify the protected route
receipt, restart one node's agents at a time and test the Service datapath
before [withdrawing kube-proxy](../runbooks/cilium-retire-kube-proxy.md).
Talos manifest generation, the DaemonSet and each node's IPv4 and IPv6
nftables tables have independent lifetimes. Verify all three layers before
declaring Cilium the sole Service translator.

The [workload default-deny policy](../../clusters/homelab/platform/cilium/workload-policy/workload-default-deny.yaml)
extends both directions to namespaced Pod identities, including future Job
Pods. It does not select reserved host or health identities. Use the
[activation procedure](../runbooks/cilium.md#qualify-workload-default-deny)
to verify intermittent jobs and qualify one scope at a time. The
[manual Argo rollout](../runbooks/cilium.md#manual-argo-rollout) uses a
dedicated project restricted to one policy name. Parent reconciliation
registers the child without activating the policy. The final selector
uses the Kubernetes Pod namespace label, so new namespaces start with
both directions closed without an enrollment delay. Existing allow rules
remain additive. Host networking and secondary interfaces require separate
controls. Follow the [final transition](../runbooks/cilium.md#complete-the-workload-boundary)
before syncing the universal selector.
For [admission and backup traffic](../runbooks/cilium.md#verify-applications-with-scheduled-and-admission-traffic)
include Helm hooks in the workload inventory. Some Jobs exist only at
install time. Verify their service accounts and policy selectors from
the chart even when the live namespace has no Job.

[Storage and registry qualification](../runbooks/cilium.md#verify-storage-and-registry-traffic)
includes scheduled Jobs and the NFS provisioner. Keep the Sure client
paused. Verify operator validation and endpoint enforcement separately.
Operators that predate the node-selector ConfigMap change can report
invalid policy conditions until both replicas reload their configuration.

Cross-node webhook calls can carry the control plane's Cilium router
address. The [node identity transition](../runbooks/cilium.md#identify-control-plane-webhook-traffic)
uses the control-plane role to distinguish that host from workers.
Filter that label under the `node:` source. The first pilot accepted the
`k8s:` filter but assigned the same tunnel identity to the control plane and
workers. The operator restored the audit ConfigMap and restarted the affected
agent. Verify identity labels on the remote Cilium address before continuing.
Keep audit enabled until a server-side admission dry run also matches
the intended policy in the receiving agent.

Use the [pilot-to-worker gates](../runbooks/cilium.md#gates-from-active-pilot-to-first-worker)
to verify independent LAN recovery, the current installed-pilot receipt,
both volume restores and the manual coexistence overlay. A single Connector
can serve the hosted runners while an operator uses authenticated LAN access.
Protect the approved route, API proxy, private DNS and ingress before moving
their hosting node. Verify them again from a tailnet client after each move.

The same helper's local `--check` mode inspects `zimaboard-0` after the manual
four-node coexistence sync. It checks exact-main overlay ownership, AgentBox
holds, node and DaemonSet health, kube-proxy coverage, surviving Pods and Service
endpoints, and a server drain dry-run. It never changes live state or relaxes the
protected evacuation path. Prove direct authenticated LAN access to Kubernetes
and Talos and accept traffic, capacity, backups and rollback independently.

The [first-sync handoff](../runbooks/cilium.md#first-sync-on-acer)
used the [December 13 protected route check](https://github.com/Stuhlmuller/homelab/actions/runs/49180690162/job/151297958873).
The installed pilot needs its own [protected check](../runbooks/cilium.md#protected-route-preflight)
with both `[cilium-preflight]` and `[acer-pilot]` in the squash subject.
Verify the private receipt against the merged SHA and run attempt.
[Hold both pilot namespaces and the inference proxy](../runbooks/cilium.md#protect-agentbox-during-overlay-migration)
before changing to the overlay that disables enforcement. The operator-local
gate checks both effective quotas, reconciled zero replicas, the scoped
admission hold, and cluster-wide Pod and CiliumEndpoint snapshots. The protected
runner uses native Tailscale OIDC enrollment so subnet routes stay disabled
until the preflight verifies the publishing peer.
The runner reapplies the tailnet-only DNS suffix after it accepts the subnet
and checks the Kubernetes API name through the link and the host resolver.

The protected Cilium run on December 3 stopped at `tailnet-subnet-peer`.
The approved subnet router was online, but the CI runner received no primary
subnet route. The live Tailnet policy lacked the four declared Talos host
aliases and their CI grant. On December 13 the operator applied the four aliases and a
single `tag:homelab-ci-apply` grant for TCP 50000 on those nodes. Tailscale
validated the retrieved policy, including denial of SSH, direct Kubernetes
API access and access from the plan identity. The rest of the declared
policy drift is outside the Cilium change. The initial, installed-pilot and staged
[route checks](../runbooks/cilium.md#protected-route-preflight)
have distinct receipts. Only the staged mode accepts the new registration
over the last successful pilot sync. Verify
[both tunnel ports](../runbooks/cilium.md#check-both-tunnels-before-admission)
separately. The preflight checks the runner's allowed prefixes for the
reviewed router and rejects competing routes before enabling subnet
acceptance. It verifies that decision again before reading any Talos route
inventory. The [dedicated API Service](../runbooks/cilium.md#protected-route-preflight)
can publish virtual host routes in the same peer inventory. Only the
authenticated ProxyGroup host advertising exactly the service addresses
from MagicDNS qualifies. A second LAN route still stops the check.
[December 3 run](https://github.com/Stuhlmuller/homelab/actions/runs/47077371225)
and [preceding run](https://github.com/Stuhlmuller/homelab/actions/runs/47049200002).

## Resolver placement

The [DNS proxy classes](../guides/networking-tailnet-ingress.md#dns-proxy-placement)
separate each resolver pair across larger nodes. Both the init and serving
containers use Harbor. Installing the classes leaves current proxies and
tailnet DNS settings unchanged. A second Service only protects its own DNS
scope once it passes resolution checks and clients receive its address.

## Canonical Endpoints

- Operators connect to `https://10.1.0.199:6443` using a private
  `~/.kube/config`. See [operator Kubernetes access](../guides/homelab-onboarding.md#operator-kubernetes-access).
- Talos clients use `10.1.0.199:50000` with private `.talos/talosconfig`.
  The local machine configs are `.talos/controlplane.yaml` and
  `.talos/worker.yaml`.
- Protected Terragrunt plan and apply jobs use
  [the dedicated API proxy](../runbooks/tailscale-ci-api-proxy.md)
  with distinct GitHub runner identities.
- Private application ingress uses `homelab-ingress.tail67beb.ts.net`
  through Traefik. The separate `homelab-dns` proxy serves UDP and TCP 53 for
  tailnet application DNS. Its [Service annotation](../../clusters/homelab/platform/tailnet-dns/values.yaml)
  selects the same host separation rule as its secondary proxy.

The previous control-plane address `10.1.0.216` is stale. If it appears in
Talos config, kubeconfig, service-account issuer discovery, OIDC setup, or
troubleshooting notes, fix the repository-owned desired state to use
`https://10.1.0.199:6443`.

The control-plane patch sets the Kubernetes API SAN to `10.1.0.199`. Use the
LAN for bootstrap and recovery. Off-LAN direct access depends on the
Tailscale Connector advertising `10.1.0.0/24`, an approved route accepted by
the client, and a successful authenticated check for each endpoint. The
[Octelium retirement plan](https://github.com/Stuhlmuller/homelab/issues/2307)
records the old Kubernetes, Talos, and Cordium transport and its cutover.

Cluster DNS routes `harbor.stinkyboi.com` to
`traefik-private.traefik.svc.cluster.local`, retaining the canonical TLS name.
Talos host pulls use the separate registry-only Service `10.96.0.50`. Verify
the exact LAN, bridge, and overlay source policy and uncached pulls before
external Harbor DNS changes.

The separate `tailnet-dns` CoreDNS/k8s_gateway workload watches only Services
with `homelab.rst.io/private-dns=approved`. The reviewed Traefik private
Service supplies the approved hostnames and live ingress IPv4; Traefik still
terminates HTTPS and routes requests. Cluster `kube-dns` remains separate.
Approved A/AAAA answers are local; unmatched address queries and other record
types use public resolvers. The owner adds the DNS proxy's observed IP to
Tailscale only after direct UDP/TCP answers, device identity and client checks pass;
public app address records stay until a later guarded retirement.

AdGuard prefers larger nodes and retains its 256 MiB memory request. Its
NFS-backed work volume permits rescheduling to another eligible node.
Its [primary DNS proxy](../../clusters/homelab/apps/adguard/service.yaml)
uses the AdGuard proxy class to stay off the secondary proxy host. Verify
filtering and both DNS transports after rescheduling. Keep the Traefik and
tailnet DNS policies in place while [AdGuard](../../clusters/homelab/apps/adguard/access.yaml)
is enrolled. Only Traefik may reach the admin listener over
the mesh. AdGuard uses its own identity for private TCP resolution. Both
TCP paths require HBONE on 15008. Restore the direct TCP policies before
rolling back AdGuard enrollment. Keep
native DNS on port 53 for the two Tailscale proxies. Verify recovery from
the mounted configuration with an empty work directory and keep the test
out of ready Service endpoints. The [readiness probe](../../clusters/homelab/apps/adguard/deployment.yaml)
requires a local lookup of a blocked domain to return `0.0.0.0`. On a cold start DNS can
answer before the filter loads. If readiness fails, check the filter
download, blocking mode and image's `nslookup` output before changing the
probe. Test a public control and a private answer as well. Recovery from
configuration rebuilds filters but does not restore session or statistics
databases. Preserve the original claim through rollback.

The [secondary private resolver](../guides/networking-tailnet-ingress.md#secondary-private-resolver)
selects the same gateway Pods as the original through a distinct tailnet
proxy. The [Service](../../clusters/homelab/platform/tailnet-dns/secondary.yaml)
does not enroll its address in client DNS settings. Check both transports
and proxy placement before changing the restricted zone.

## Controller traffic and admission

[cert-manager](../../clusters/homelab/apps/cert-manager/controller-access.yaml)
and [External Secrets](../../clusters/homelab/apps/external-secrets/controller-access.yaml)
enroll their controllers by Pod label. The same setting covers the cert-manager
startup check on its next ordinary run. Strict mTLS and an inbound deny apply
only to enrolled Pods of each release. The Kubernetes API server calls the
admission webhooks using their serving certificates outside the mesh. Enroll
the webhooks by Pod label and keep both namespaces free of automatic enrollment.

On the control-plane node, ambient can rewrite API server calls to the same
`169.254.7.127/32` source as kubelet probes. Cilium cannot distinguish the
two callers by this address. Limit it to each webhook's probe and native TLS
ports (6080 and 10250 for cert-manager, 8081 and 10250 for External Secrets,
8081 and 9443 for Envoy Gateway). Verify local and remote endpoint verdicts
separately. A successful admission request can reuse a remote connection and
hide local drops. Cilium retains the separate API, DNS and HTTPS rules
for each service account. Neither change grants access to another application.

Before merging, hold automatic sync on both Applications and verify the holds.
Compare the pinned Harbor charts and check that the webhooks and CRDs are
unchanged. Apply the access policies first, then sync each controller Deployment
separately without pruning or running hooks. Check Pod readiness, the ambient
annotation, Cilium enforcement, leader renewal where applicable and a server
dry run through admission after each step. Check the existing issuer and
ExternalSecret refreshes without reading Secret data. Restore automatic sync
only after reviewing the remaining differences. If a controller fails, keep
the holds, revert that controller's enrollment through a protected change
and verify recovery before removing its probe rule. Leave webhook replicas,
credentials and certificates in place.

## Harbor Startup Dependencies

[CoreDNS](../../clusters/homelab/platform/dns/coredns-deployment.yaml)
and the cert-manager CA injector and webhook pull through Harbor. Their
images must be available before a node loses its local cache. DNS needs
a separate manual recovery path if Harbor cannot start. The webhook also needs
its same-digest upstream reference during manual Harbor-unavailable recovery;
mirror rollback alone does not rewrite a literal Harbor image. Run both webhook replicas
on distinct hosts with a disruption budget. Verify each handoff using the
[webhook rollout and recovery](../guides/rollback-argocd-apps.md#webhook-placement).
CoreDNS prefers
the larger nodes and requires distinct hosts across revisions. Check a third
eligible host before rollout, allow one surge Pod and require 30 seconds
of readiness. Confirm both DNS replicas serve on larger nodes before
counting recovered capacity. See the [DNS rollout gates](../operations/coredns-gitops-ownership.md#placement-and-node-maintenance).

All three [External Secrets components](../../clusters/homelab/apps/external-secrets/values.yaml)
use Harbor at their existing digest and prefer larger nodes. Verify the image
before moving a component. Certificate/webhook replacements preserve one
Ready admission backend and room for surge. The single main reconciler uses
`Recreate` plus native election, briefly pausing refreshes without overlapping
writers; existing Secrets remain intact. Follow the [component rollout and recovery checks](secrets-and-identity.md#boundary).

The cert-manager controller, CA injector, webhook and startup API check use
the Harbor Quay cache. The ACME solver uses the Harbor mirror. The [NFS provisioner](../../clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml)
pulls through Harbor. Existing bound NFS claims can mount while the provisioner
is offline. Provisioning new claims on a cold installation requires the
[manual provisioner recovery path](../guides/repo-rules.md#qnap-provisioner-bootstrap-and-disaster-recovery).

## Mesh and bootstrap exceptions

The [mesh default](../../clusters/homelab/apps/istio/mesh-mtls.yaml) requires
mTLS for enrolled workloads even before a namespace defines its own policy.
Keep it selectorless in the [Istio root namespace](https://istio.io/latest/docs/reference/config/security/peer_authentication/).
It does not enroll Pods or authorize peers. Keep namespace inbound denies,
service allowlists and narrow listener exceptions. Before changing the root
policy, check the live mesh root, all ztunnels and the ingress gateway.
Verify registry pulls, admission and private routes afterward. Revert only
the root policy if these checks regress.

The December 21 inventory compared running Pod redirection annotations with
PeerAuthentication selectors. An exception records work still to qualify.
It does not authorize unrestricted traffic. Keep Cilium ingress and egress
enforcement and the named peer rules during each transition.

| Workload | Boundary and next verification |
| --- | --- |
| Traefik | Ambient. Keep the explicit non-mesh ingress rules for proxies and node registry clients. Check the original ingress paths and cold image pulls before narrowing them. |
| Prometheus operator | Ambient. Its admission endpoint also accepts the API server outside the mesh. Verify webhook TLS and Prometheus scrapes before changing port 10250. |
| [cert-manager webhook](../../clusters/homelab/apps/cert-manager/webhook-access.yaml) | Ambient with strict mTLS except for the API server's native admission TLS on Pod port 10250. Allow for local source rewriting as described above. Require both endpoints and a server-side Certificate dry run with validation enabled after rollout. If admission fails, remove the webhook ambient label before reverting policy. |
| [External Secrets webhook](../../clusters/homelab/apps/external-secrets/webhook-access.yaml) | Two admission replicas on distinct hosts, with one available during voluntary eviction. Keep the reconciler single-writer. Account for local source rewriting on 10250 and readiness on 8081. Check server-side ExternalSecret admission, both webhook CA registrations and store readiness after a move. Remove webhook enrollment before reverting policy. |
| [Image rewrite](../runbooks/image-rewrite-project.md) | Pod-level ambient enrollment. The API server and kubelet use native HTTPS on 9443 behind Cilium source restrictions. |
| [metrics-server](../../clusters/homelab/apps/metrics-server/access.yaml) | Ambient with native aggregation TLS and kubelet HTTPS probes on 10250. The chart uses the existing self-signed ClusterIssuer. After rollout and renewal check the injected APIService CA, TLS verification, availability and fresh metrics for every node. If aggregation fails, revert chart values before removing mesh policy. Outbound connections verify the [kubelet serving certificate](#kubelet-serving-certificates) against the cluster CA and node IP. |
| [Tailnet DNS gateway](../../clusters/homelab/platform/tailnet-dns/access.yaml) | Ambient with DNS capture disabled to preserve upstream and Talos lookups. The two tailnet proxies use native TCP and UDP on 1053. AdGuard uses UDP and mesh TCP. Test both transports through all four resolvers. Two separate hosts serve DNS and a surge needs a third host. Roll back enrollment before removing probe access. |
| AdGuard | Ambient with DNS capture disabled. Native TCP and UDP on 53 are restricted to the two Tailscale proxies. If public lookups stall, compare the [Safe Browsing HTTPS allowlist](../../clusters/homelab/apps/adguard/networkpolicy.yaml) with the [published Family Protection addresses](https://adguard-dns.io/en/blog/adguard-dns-new-addresses.html). Restore the direct paths before reverting enrollment. |
| CoreDNS | DNS needs UDP as well as TCP. Verify both transports from cluster clients. |
| Tailscale proxies and operator | Preserve private ingress, API proxy, DNS and recovery routing. Qualify each proxy class independently. |
| [Envoy Gateway controller](../../clusters/homelab/platform/envoy-gateway/values.yaml) | Prefer larger workers with fallback placement. [Ambient policy](../../clusters/homelab/platform/envoy-gateway/controller-access.yaml) allows native admission TLS on 9443. Native xDS mutual TLS on 18000 also requires ambient mTLS from an approved proxy identity. Cilium permits the tunnel on 15008. Check lease ownership, GatewayClass acceptance and a new topology webhook HTTP 200 since binding fails open. Verify xDS on proxy activation. |
| Argo CD | Image Updater, ApplicationSet, notifications, both application controllers, the API server, Dex, the repository server and Redis use [workload-specific enrollment](../guides/argocd-bootstrap.md#controller-mesh-access). Verify GitOps sync and login after changes. |
| Harbor | [Mesh enrollment](../operations/harbor-oci.md#harbor-mesh-boundaries) covers nginx, Core, portal, registry, Jobservice, Trivy, Valkey, PostgreSQL, exporters, signing, bootstrap, scan backfill and PostgreSQL backup Jobs. Test both registry bootstrap and internal clients. |
| Istio CNI, ztunnel, istiod and ingress gateway | These provide the dataplane and control services. Verify mesh startup and gateway TLS independently. |
| Host network | Cilium, its Envoy and operators, Multus and the static Kubernetes control plane share node identities. See the [host firewall](../runbooks/cilium.md#enable-the-host-firewall). |

All 38 chart sources in the live Applications used Harbor, including
the tailnet resolver. Running Pods still referenced upstream images in
19 container slots across Multus, Istio CNI, ztunnel and three static
control-plane Pods. The ingress gateway template uses the injector's
`auto` placeholder. Check its realized image. Bulldozer and kagent PostgreSQL
use pinned Harbor images in Git. Keep both at zero. Verify the live templates
before resuming, especially kagent with automatic sync disabled. See the
[bootstrap checks](../guides/harbor-image-mirroring.md) for cold recovery.

### Kubelet serving certificates

Apply the [Talos patch](../../clusters/homelab/talos/patches/kubelet-serving-certificates.yaml)
to one node at a time, workers first. Use a timed trial and confirm the
verified configuration with a no-reboot apply before the deadline. Repeating
an identical patch can skip the apply. Check persistence after the deadline.

Kubelets request renewals automatically. **Approval is manual.** Check
`kubectl get csr` for pending requests before expiry. Follow the
[Kubernetes serving certificate checks](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/).
Require the kubelet-serving signer, matching node requester and subject,
server-only usages and only the DNS name and internal IP independently
verified through Talos. Inspect the decoded request and verify its signature.
Approve only that named request. Compare the issued certificate with the
live peer on TCP 10250 from the metrics-server network path. Verify the
cluster CA, IP, Ready condition and fresh resource metrics on every node.
If a trial fails, let it revert. For a confirmed change, restore metrics
compatibility before applying the [rollback](../../clusters/homelab/talos/patches/kubelet-serving-certificates-rollback.yaml)
to the affected node.

## Source Files

- `openwiki/guides/homelab-onboarding.md`
- `openwiki/guides/talos-control-plane-maintenance.md`
- `clusters/homelab/talos/patches/controlplane-kubernetes-api-san.yaml`
- `clusters/homelab/talos/patches/controlplane-octelium-talos-api.yaml`
- `clusters/homelab/talos/patches/controlplane-service-account-issuer.yaml`
- `clusters/homelab/talos/patches/worker-zimaboard-2.yaml`
- `clusters/homelab/platform/multus`
- [Cilium migration trial](../runbooks/cilium.md)

## Maintenance Notes

- The [second AdGuard endpoint](../../clusters/homelab/apps/adguard/secondary.yaml)
  shares the original DNS backend. Follow the [proxy checks](../guides/networking-tailnet-ingress.md#adguard-proxy-continuity)
  before moving a proxy. A backend restart still affects both endpoints.
- Use `--insecure` with `talosctl` only for nodes in Talos maintenance mode
  before machine config has been applied.
- After machine config is applied, use authenticated Talos access through
  `.talos/talosconfig`.
- Talos machine config changes should stay patch-oriented when only one node
  differs from the shared baseline.
