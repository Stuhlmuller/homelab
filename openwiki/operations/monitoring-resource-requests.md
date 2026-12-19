---
type: operation
title: "Monitoring Resource Requests"
description: "Prometheus and Grafana memory reservations, observed scheduling headroom, and the September memory-overcommit alert incident."
tags: ["operations", "monitoring", "capacity"]
---

# Monitoring Resource Requests

Status: rollout, initial acceptance, and sampled 24-hour follow-up passed.

Sources: `clusters/homelab/apps/prometheus/values.yaml`,
`clusters/homelab/apps/grafana/values.yaml`.

On 2026-09-07 at 03:02 UTC, authenticated Kubernetes inspection found no memory
requests on Prometheus, Grafana, Prometheus Operator, kube-state-metrics, or the
Prometheus and Alertmanager config reloaders. Prometheus alone used about
1 GiB. Scheduling these containers as if they needed zero memory permits
overpacking and leaves the affected Pods more exposed to memory-pressure
eviction, potentially removing alert evaluation during an incident.

Prometheus working-set observations informed these initial reservations:

| Container | 24-hour mean / maximum (MiB) | Retained seven-day maximum (MiB) | Memory request |
| --- | --- | --- | --- |
| Prometheus | 1034 / 1162 | 1183 | 1536Mi |
| Grafana | 311 / 425 | 760 | 768Mi |
| Prometheus Operator | 76 / 77 | 79 | 128Mi |
| kube-state-metrics | 82 / 86 | 86 | 128Mi |
| Prometheus config reloader | 15 / 18 | 19 | 32Mi |
| Alertmanager config reloader | 14 / 16 | 18 | 32Mi |

The seven-day query includes retained older Pods. Current Prometheus and
controller Pods had about 4.2 days of history; the current Grafana Pod had
about 1.6 days. Samples contain gaps, especially for reloaders, so maxima are
observed values, not proven bounds. Grafana's largest retained per-Pod p95
was about 485 MiB; its reservation leaves room above sustained usage while
preserving unrestricted bursts. No CPU setting or memory limit changes.
Alertmanager keeps its existing 200Mi request. PVCs, retention, and placement
rules remain unchanged.

The change adds 2624 MiB of scheduler reservations. Applying that delta to the
03:00 UTC placement gives about 11827 / 15261 MiB requested on `acer` and
4844 / 7282 MiB on `zimaboard-1`; the other workers receive no additional
reservation in this placement model. These are scheduling-fit calculations,
not a promise that the scheduler will retain those placements. The existing
`KubeMemoryOvercommit` calculation has a 3.30 GiB largest-node-loss shortfall;
honest requests increase that estimate to about 5.86 GiB. Additional capacity
and stateful recovery planning remain necessary; requests do not create RAM.

Before rollout, render the pinned charts and run the full static gate. After
Argo CD reconciles, verify both monitoring StatefulSets and the Grafana,
operator, and kube-state-metrics Deployments complete their rollouts, inspect
their admitted memory requests, and check for new Pending Pods or evictions.
Remeasure working sets after 24 hours and after any retention or scrape-volume
change. Reverting the values restores the prior reservations through GitOps;
it does not repair a real capacity deficit. The separate monitoring storage
migration proposal remains unchanged.

On 2026-09-07 at 03:34 UTC, both monitoring Applications were `Healthy` and
`Synced` at `05b9942f`. All five workloads were Ready with zero restarts on their
replacement Pods, and admitted requests matched the values above. Grafana and
Alertmanager ran on `acer`; Prometheus, its operator, and kube-state-metrics ran
on `zimaboard-1`. A 03:41 UTC query through the local Prometheus endpoint found
34 of 34 scrape targets up and all four nodes Ready.

The initial acceptance supplied placement evidence for the later CoreDNS
surge-capacity preflight. A read-only follow-up on 2026-09-12 at 01:08 UTC
completed the sampled 24-hour working-set observation:

| Container | 24-hour mean / maximum (MiB) | Admitted memory request |
| --- | --- | --- |
| Prometheus | 763.7 / 1009.3 | 1536Mi |
| Grafana | 288.2 / 290.8 | 768Mi |
| Prometheus Operator | 33.3 / 36.9 | 128Mi |
| kube-state-metrics | 38.3 / 43.5 | 128Mi |
| Prometheus config reloader | 18.7 / 24.3 | 32Mi |
| Alertmanager config reloader | 14.0 / 17.1 | 32Mi |

All 34 current scrape targets were up. The observed 24-hour series showed no
monitoring container restart, rule failure, or missed-evaluation increments,
and no node-pressure samples. Active Pods were Ready; no Warning events or
Evicted Pods remained in the current Kubernetes inventory. That inventory does
not prove the absence of historical evictions.

Container samples have gaps, with at least 4851 samples per observed series;
all four current cAdvisor targets use a 10-second interval. These maxima are
observed values, not hard bounds or proof of continuous collection. The
September 7 monitoring Pod identities and admitted requests were unchanged.
Keep the existing reservations; this observation does not resolve the
largest-node-loss capacity deficit or monitoring storage recovery work.
Queries and result receipts remain private.

## September 21 Memory Overcommit Incident

Status: workload reduction and non-HA alert policy prepared; rollout pending.

Authenticated read-only inspection at approximately `2026-09-21T03:13Z`
reproduced `KubeMemoryOvercommit` firing, active since September 7. Prometheus
was `Healthy` and `Synced` at `9716e9d9` with chart `85.2.0`; the rule evaluated
successfully. All four nodes were Ready, with no MemoryPressure or Pending Pods.

| Quantity | GiB |
| --- | ---: |
| Active ordinary-container memory requests | 22.862 |
| Total allocatable memory | 30.402 |
| Largest node, `acer` | 14.903 |
| Capacity after largest-node loss | 15.499 |
| Node-loss shortfall | 7.363 |

The recording-rule total matched deduplicated requests for Running/Pending
Pods. Each node had one allocatable-memory series. Thus stale terminal Pods
and duplicate scrapes did not explain the alert. The seven-day request maximum,
sampled every five minutes, was 22.894 GiB. This is a failover-capacity warning,
not evidence of current memory pressure.

The chart's expression combines a non-HA total-capacity branch with an ungated
largest-node-loss branch. The `HA clusters` comment does not establish that
single-control-plane clusters should be exempt: upstream
[largest-node-loss rationale](https://github.com/kubernetes-sigs/kubernetes-mixin/pull/646)
applies to heterogeneous clusters, and the current implementation retains that
branch. Rodman subsequently chose to adjust the alert so the current level no
longer notifies. `memory-prometheusrules.yaml` now warns only when requests
exceed total allocatable memory for 10 minutes, and the chart default is
disabled. This explicitly accepts the node-loss deficit without repairing it;
node pressure, actual-use, readiness, and unschedulable-Pod alerts remain active.

Rodman selected Dispatcharr and AFFiNE for suspension on September 21. Their
combined 3.500 GiB reduction projected requests of 19.362 GiB and a 3.863 GiB node-loss
shortfall. These suspensions alone would not clear the original rule. The
replacement total-capacity rule is quiet both before and after suspension.
Full node-loss headroom still requires further demand reduction or capacity,
but that is no longer this homelab's warning threshold.

Candidate savings below include running app containers and dedicated databases
at diagnosis, but exclude shared platform services and access proxies. Both
selected apps were configured for suspension then, with their PVCs retained.
The current Dispatcharr capacity pause stops only the app Deployment and keeps
one PostgreSQL replica. AFFiNE declares one replica each for the server,
PostgreSQL, and Redis.

The October 6, 2026 05:42 UTC pre-resume snapshot measured 25.163 GiB of
ordinary-container requests across 200 Running/Pending Pods, excluding init
containers and overhead. Total allocatable memory remains 30.402 GiB, with
15.499 GiB available after losing the largest node. Dispatcharr's 1.875 GiB
resumption projects 27.038 GiB requested, 3.364 GiB total-capacity headroom and
an 11.539 GiB node-loss shortfall. These replace the historical suspension
projection for current planning; peak usage and failover remain unproven.

| App | September 21 requests GiB |
| --- | ---: |
| OpenClaw | 2.063 |
| Dispatcharr and its PostgreSQL | 1.875 |
| AFFiNE, PostgreSQL, and Redis | 1.625 |
| Multica frontend, backend, and PostgreSQL | 1.500 |
| n8n and its PostgreSQL | 0.750 |
| NOFX frontend and backend | 0.313 |

Express selected suspensions in their repository-owned manifests/Helm values,
account for scheduled jobs and dependent services, and render before GitOps
rollout. Removing at least 7.363 GiB satisfies the original node-loss arithmetic;
init containers, placement constraints, rollout demand, and underrequested
workloads still require headroom. Seven-day observed working sets exceeded
requests for the API server, n8n and Deluge; reducing reservations
solely to clear the alert would conceal demand. Per-Pod observation windows
can be shorter than seven days and are not proven peak bounds.

For read-only verification, use the temporary local Prometheus port-forward
described in [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/prometheus/README.md), then query
`/api/v1/alerts` and `/api/v1/rules?type=alert`. Require exactly one healthy
`KubeMemoryOvercommit` rule in `homelab.memory`, with no duplicate chart rule
and no pending/firing instance at the measured or projected requests. The
historical node-loss shortfall was approximately 3.863 GiB after suspension;
the policy change must not be reported as restoring failover capacity.
Recheck the expression's request/capacity inputs, node readiness, pressure,
remaining workload health, and retained PVCs. No runtime changes were made
during diagnosis. Verify the selected suspension through Argo CD before marking
it applied; the remaining deficit must stay visible.

The custom rule uses the same namespace request recording metric and node
allocatable metric as the chart, preserving cluster labels, warning severity,
and the 10-minute hold. The static gate's `memory-overcommit-check.py` covers
current and projected load, exact capacity, true overcommit, the hold, recovery,
and cluster isolation. Restore the chart rule when accepting an N+1 objective
again; the Prometheus README documents the paired replacement rollback.
The revised expression evaluated empty against the live 22.862 GiB requests
and 30.402 GiB capacity while the original alert still fired. All seven
Promtool cases, pinned-chart single-rule rendering, the rule's server-side
dry-run diff, and the full static/Conftest gates passed before rollout.

Before rollout, the full static gate and rendered Conftest policies passed.
Pinned Dispatcharr and Grafana charts rendered successfully; checks confirmed
five zero-replica workloads, app-before-database sync waves, and unchanged claim
definitions. Server-side dry-run diffs passed for both selected apps. Offline
Prometheus fixtures confirmed that the narrowed Grafana expression omits AFFiNE
while detecting missing probes for the other three databases. The committed
AFFiNE suspension probe check covers zero, nonzero, omitted, and invalid replica
values while retaining other app checks; shell/YAML/whitespace checks passed.

### PostgreSQL readiness alert

The PostgreSQL rule watches kubelet readiness probes for
`affine/affine-postgres-0`, `automation/n8n-postgres-0`, and
`media/media-postgres-local-0`. The two-minute window returns `1` for a
stalled success counter or an expected probe series with no recent samples.
Healthy counters return `0`. The alert evaluates once per minute with a
three-minute hold. The retired Octelium database is outside the target list.
The [Promtool fixture](../../scripts/ci/grafana-postgres-alert-check.py) uses
the Grafana query and threshold to check normal, stalled and missing probes.

Start with the alert's `namespace` and `pod` labels. Inspect the Pod's state,
node placement, events, and PostgreSQL logs. In Prometheus, query
`up{job="kubelet",metrics_path="/metrics/probes"}` and check the target for that
node. If that scrape is down or absent, investigate the kubelet scrape path
before treating a missing success series as a database failure. If the scrape
is healthy and the Pod is unready, inspect its backing storage and follow the
[workload recovery procedure](../guides/application-recovery.md) if needed.
Fence the previous writer before lock-file recovery. Keep `postmaster.pid` in
place until you have confirmed that the previous writer cannot access the data
directory.

### Argo CD application metrics alert

When `argocd_app_info` is absent for ten minutes, the application health and
sync alerts lack their input. In Prometheus, check the controller target with
`up{namespace="argocd",service="argocd-application-controller-metrics"}`.

Use the [direct operator Kubernetes context](../guides/homelab-onboarding.md#operator-kubernetes-access)
to check the controller metrics Service, its endpoints, and the ServiceMonitor.

```sh
kubectl -n argocd get svc argocd-application-controller-metrics
kubectl -n argocd get endpointslice -l kubernetes.io/service-name=argocd-application-controller-metrics
kubectl -n monitoring get servicemonitor argocd-application-controller
```

If the target is absent, compare the Service labels and port with the
[ServiceMonitor selector](../../clusters/homelab/apps/prometheus/argocd-servicemonitors.yaml).
If the target is down, inspect its scrape error and controller endpoints. If
the target is up, check whether the controller's `/metrics` still exports
`argocd_app_info` and whether Prometheus is dropping that metric. Verify that
the series returns before relying on the application health and sync alerts.

### Scrape target and hardware node alerts

Grafana counts registered Prometheus scrape targets reporting `up=0`. A
positive count must persist for ten minutes. The node readiness rule reports a
positive value for each expected node whose observed `Ready=true` condition
has value `0`, with a five-minute hold.

The hardware inventory rule counts distinct expected nodes and alerts below
four after five minutes, including when the count falls to zero. It evaluates
only while Prometheus can scrape kube-state-metrics. The existing
kube-state-metrics availability rule covers a failed or missing scrape. The
[Promtool fixture](../../scripts/ci/grafana-target-node-alert-check.py) tests
these conditions against the provisioned Grafana queries and thresholds.
