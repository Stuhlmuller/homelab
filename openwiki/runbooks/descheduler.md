---
type: runbook
title: "Portable workload balancing"
description: "Portable workload balancing in the homelab."
tags: [homelab, operations]
sources:
  - id: openwiki-source-b365e20c986837a0fe855cc6
    resource: repo://clusters/homelab/apps/argocd-image-updater/promotion.py
  - id: openwiki-source-f5ffccb6c858bfc4b1295b16
    resource: repo://clusters/homelab/apps/descheduler/priorityclass.yaml
  - id: openwiki-source-2a833e89d94ac47cee876dae
    resource: repo://clusters/homelab/apps/descheduler/values.yaml
  - id: openwiki-source-67006b7380b95bcd184a23b1
    resource: repo://IaC/homelab/us-west-2/apps/descheduler/stack.hcl
generated: { by: "codex", at: "2026-12-27T05:55:05.313Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-27T05:57:54.442Z
---

# Portable workload balancing

The [Application override](../../IaC/homelab/us-west-2/apps/descheduler/stack.hcl)
enables the 15-minute CronJob with `helm.valuesObject.suspend: false`.
Reserve `helm.parameters` for image overrides. The
[chart values](../../clusters/homelab/apps/descheduler/values.yaml) default to
suspended so a missing registration cannot start evictions. It uses the eviction API, respects Pod
disruption budgets and checks node fit. The total limit is one Pod per run.
The scheduler chooses the replacement node. A run need not move anything.

Allow a missed start for five minutes within the 15-minute interval.
During the December 21 restart the controller regained leadership at
03:03:02 UTC, after the 03:00 start had expired under the former two-minute
deadline. The 03:15 and 03:30 Jobs completed. The five-minute window
covers that observed delay and leaves ten minutes before the next tick.
Keep concurrency set to Forbid. After recovery compare the scheduled
timestamp, actual start and completion. Longer outages can still skip a
cycle. Wait for the next scheduled run instead of creating a second Job.

The third Argo source renders only the [runner policy](../../clusters/homelab/apps/descheduler/networkpolicy.yaml).
The Git values reference and chart overrides stay separate. Cilium matches
the Descheduler account and both chart labels. Allow the local kubelet to
check HTTPS on TCP 10258 and the runner to reach the API on TCP 6443.
No workload needs to connect to the runner.

Before updating the registration, check the plan adds only that source.
Check for pending changes and prune candidates in Argo CD. With other
rollouts held, reconcile the policy without starting an extra Job. Check
the next scheduled Job's identity and API access, the eviction count and
any replacement's readiness. An audit verdict alone cannot prove enforcement.
If the policy blocks normal work, restore the last verified audit setting
for the affected workload before reverting the registration. Confirm removal
of only the policy and recheck the regular schedule.

The CronJob requests 50m CPU and 96 MiB of memory. Keep the 256 MiB
memory limit in the physical capacity budget. Run it on a node labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` to leave room for replacement
Pods on the small worker. This selector applies to the Job Pod only.
All four nodes remain in the balancing policy and the capacity check.

The runner uses the [descheduler-runner PriorityClass](../../clusters/homelab/apps/descheduler/priorityclass.yaml)
at normal priority (0). With `preemptionPolicy: Never`, it waits for space
instead of preempting a lower-priority Job such as Renovate. This setting
applies to scheduling the runner. Its eviction policy is unchanged.
Required Pod anti-affinity shares the exclusive batch slot with backups
across namespaces on each hostname.
If every large host has an exclusive Job, the runner waits. Budget the
largest exclusive request and limit per host plus one incoming portable
Pod. A Pending Job blocks another run under `Forbid`. Inspect scheduling
events and wait for a slot before investigating a missed cycle.

Check placement before activation with
`kubectl get nodes -L homelab.stuhlmuller.dev/batch-memory`.
If no eligible host remains, keep the CronJob suspended and restore capacity.

## Request sizing

Before changing the runner request, compare the seven-day peak of
`container_memory_max_usage_bytes` for the Descheduler container with
the free memory requests on eligible nodes. Short Jobs can finish between
scrapes. Test the rendered Job with `--dry-run` on a constrained worker
between cycles. Verify the next scheduled run, including placement and
any replacement Pod. Restore the previous request if the reduced reservation
causes pressure or evictions of the runner.

On 2026-12-20 the preceding seven days of Prometheus data included over
39,800 working-set samples per container. The observed AFFiNE web maximum
was 247 MiB and the AdGuard maximum was 113 MiB. Peak two-minute CPU rates
sampled every two minutes were 96m and 42m respectively, rounded up.
The 512 MiB and 256 MiB requests leave more than twice those observed
working sets. AFFiNE requests 250m CPU, matching its unchanged init
container. AdGuard retains 100m CPU. Limits and eviction eligibility stay
unchanged. The smaller requests free 768 MiB and 250m of scheduling
capacity. They do not increase available physical memory.

After each Recreate rollout, check the actual requests, readiness, new
restarts and memory pressure. Exercise AFFiNE's /info and the workspace
route, then check AdGuard DNS over UDP and TCP and its admin route after
its own rollout. Keep the original claims and image digests. Restore the
previous requests for that workload if health or capacity degrades.
Recheck peak usage under regular load before lowering requests further.

## Enrollment

Set `homelab.stuhlmuller.dev/descheduler: portable` on the Pod template
only after a controlled restart proves recovery. The curl canary and
[Compass](homepage.md) are stateless candidates. Compass mounts only
configuration and a projected service account volume. Verify the runtime image
override, Ready Service endpoint and private health route after a move. A singleton can be unavailable during replacement.
Exclude database writers, system services, host devices and pinned workloads.
Do not add the forced eviction annotation, which bypasses native filters.

The [Harbor portal](../../clusters/homelab/apps/harbor/values.yaml)
serves static files and mounts only configuration. Keep two replicas on
different hosts with at least one available during voluntary disruptions.
Reserve a third host for rolling updates and 32 MiB requested and 128 MiB
physical headroom per Pod. Before enrollment, [compare the portal page
from Core and nginx](../operations/harbor-oci.md#harbor-mesh-boundaries)
on each destination. Check both ready endpoints, the disruption budget,
private HTTPS and registry authentication after a move. To stop balancing,
remove only the portable label under the hold below.

The [Policy Bot replicas](policy-bot.md#availability-during-moves) each
request 64 MiB and need 512 MiB physical headroom. Require two Ready
endpoints on distinct hosts, the expected image digest and a disruption
budget protecting one replica. Check the private UI, public callback and
a real delivery against its GitHub commit status. Withdraw the portable
label under the hold below before introducing writable storage.

The [Harbor nginx frontend](../operations/harbor-oci.md#harbor-mesh-boundaries)
mounts only its ConfigMap. Keep two replicas on distinct hosts and one
available during voluntary disruptions. Allow a third host for surge,
32 MiB requested and 128 MiB physical per Pod. Test the exact pinned
image from both Traefik replicas on each destination, then verify
registry authentication and pulls through the normal endpoint. To
withdraw enrollment under the hold below, remove only the portable label.
Keep both replicas and the disruption budget.

The [Harbor chart exporter](../../clusters/homelab/apps/harbor/values.yaml)
serves metrics only. It mounts a Secret and needs 64 MiB requested and
256 MiB physical headroom. Before enrollment, run its pinned Pod template
on another worker without the `release` label so the Service and ReplicaSet
ignore the trial. Compare the image ID, ambient enrollment, `harbor_health`
and metric names on loopback port 8001. Remove the trial and check the
replacement through Prometheus. A move can briefly interrupt collection.
Keep the separate vulnerability exporter out of this enrollment because
restarting it discards its in-memory inventory.

The [OpenWiki viewer](../operations/wiki-maintenance.md#public-viewer)
uses a separate `viewer-scratch` profile. Descheduler 0.37 treats both
[`emptyDir` and `hostPath`](https://github.com/kubernetes-sigs/descheduler/blob/v0.37.0/pkg/utils/pod.go#L71-L78)
as local storage. Only the viewer with both enrollment and application
labels may discard its 16 MiB NGINX temporary directory. Its namespace
enforces restricted Pod security, which forbids host paths. The profile
rejects PVCs. Both profiles share utilization thresholds and one eviction
budget. Keep the default local storage protection on the portable profile.

Before enrollment, start the same pinned viewer on another worker with an
unmet readiness gate. Verify the trial endpoint stays unready. From the
tokenless connector compare the Service and trial IP responses for `/` and
`/graph.json` byte for byte. Remove the trial and verify the regular
Service after rollout. Withdraw the label under the hold below if storage,
namespace enforcement or the recovery check changes.

The [Bazel cache](../guides/storage-nfs.md#bazel-build-cache) is a disposable
single-writer cache. Its recovery test covers a cold start, a cross-worker
read of retained content and the public route. Budget 32 MiB requested and
256 MiB physical on each possible destination. To withdraw it, use the hold
below and remove only its Pod template enrollment label. Retain the claim.

The two [Cloudflare connectors](public-tunnel.md#harbor-docker-hub-reader)
have no local state. Required hostname anti-affinity separates them and
their disruption budget protects the last available connector. Reserve a
third eligible node for the surge during rolling updates. Before releasing
the hold, require two distinct hosts, both connectors Ready with active
tunnel connections, and unchanged public route results. To stop automatic
moves, remove only the portable label and keep the disruption budget.

For PVC consumers, verify a restore, stop the old writer and exercise the
service on another node first. Check that each claim is bound to the expected
QNAP NFS volume, supports ReadWriteMany and has no node affinity. The label
is the runtime filter. The release check validates live bindings at activation,
so suspend before changing enrollment or storage and repeat the checks.

## Temporary enrollment hold

Use a trusted LAN operator session. Start between scheduled runs, outside
the five-minute missed-start window. Check the Application revision against
reviewed `main`, its Helm overrides, rendered policy, Pod disruption budgets
and current capacity. Keep private copies of the Application and CronJob
UIDs and specs. Stop if a Job is active or another operator owns the hold.

For an active installation with `suspend=false`, pause automated sync on
the Descheduler Application only. Set the CronJob's `spec.suspend` to
`true` and verify it. Use server dry runs and JSON Patch tests for the UID,
resource version and old field value before each change. Keep the Helm
parameters intact. Expect a temporary freshness alert.

After the enrollment sync, verify replacement readiness, image digest and
service health. Run the activation preflight below while the CronJob is
still suspended. Require the live one-eviction capacity result. Wait for
in-flight batch work to finish if there is insufficient headroom. Repeat
the check with fresh measurements. Leave balancing suspended on failure.

Restore the prior automated sync setting and check the live CronJob.

```sh
kubectl -n kube-system get cronjob descheduler --show-managed-fields -o json |
  jq '{suspend: .spec.suspend, active: .status.active,
       owners: [.metadata.managedFields[] |
         select(.fieldsV1."f:spec"."f:suspend" != null) | .manager]}'
```

The active chart can omit `spec.suspend`. Argo CD may report Synced while
the maintenance patch still owns a live `true`. If that happens, verify the
same object UIDs, the active override and the omitted field in the render.
Require the original patch manager to be the sole owner of that field.
Repeat the live capacity check. Use a conditional JSON Patch to remove
only `/spec/suspend` after testing the CronJob UID, current resource version
and `true` value. The server dry run must return the exact pre-hold spec,
including `suspend: false`. Stop on any mismatch or concurrent edit.
Apply that same patch and compare both live specs with the originals.
Check the freshness monitor and the next two scheduled runs.

## Validation and rollback

Image Updater discovers the `0.37-debian13` channel through the Harbor
DHI proxy and writes `image.repository` and `image.tag`. The Linux/amd64
manifest must be cached and have a successful Trivy scan before promotion.
After the [promotion delay](../guides/argocd-image-updater.md#seven-day-promotion),
compare the Application override, CronJob template and next Job's image.
Verify the runtime image ID matches the approved platform digest. To recover,
pause image updates and
restore the previous repository, tag and digest. Keep the activation setting
separate. Changing the runner channel also requires checking Kubernetes
compatibility and the chart command.

Run from the repository root in the development shell. The hardened image
uses `/usr/local/bin/descheduler`. Its binary omits the minor version, so
verify the pinned digest and run the rendered Job with `--dry-run` against
the live policy before upgrading.

A suspended override validates configuration only. With a proposed active
override, require the live capacity result before applying. Check readiness,
memory headroom for scheduled Jobs and one incoming Pod on each eligible
destination. Resolve missing or stale measurements before proceeding.
After activation inspect two consecutive Jobs, eviction events and any
replacement Pod. Exercise the affected service. The
[Uptime Kuma catalog](../../clusters/homelab/apps/uptime-kuma/monitors.json) requires an unsuspended
CronJob and a successful run in the past hour. Expect it to report down
until the first scheduled success. A successful Job can make zero evictions
when no destination falls below the low utilization thresholds.

To stop new cycles, set `helm.valuesObject.suspend` to boolean `true`, change
the catalog lifecycle to `suspended` and disable `descheduler-freshness`.
Keep both monitor records for history. Reconcile and confirm the CronJob
shows `spec.suspend: true`. An already running Job can still finish.
