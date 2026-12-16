# Portable workload balancing

The [Application override](../../../../IaC/homelab/us-west-2/apps/descheduler/stack.hcl)
enables the 30-minute CronJob. The [chart values](values.yaml) default to
suspended so a missing registration cannot start evictions. It uses the eviction API, respects Pod
disruption budgets and checks node fit. The total limit is one Pod per run.
The scheduler chooses the replacement node. A run need not move anything.

The CronJob requests 256 MiB. Run it on a node labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` to leave room for replacement
Pods on the small worker. This selector applies to the Job Pod only.
All four nodes remain in the balancing policy and the capacity check.

The runner uses normal priority and shares the exclusive batch slot with
backups. Required Pod anti-affinity spans namespaces on each hostname.
If every large host has an exclusive Job, the runner waits. Budget the
largest exclusive request and limit per host plus one incoming portable
Pod. A Pending Job blocks another run under `Forbid`. Inspect scheduling
events and wait for a slot before investigating a missed cycle.

Check placement before activation with
`kubectl get nodes -L homelab.stuhlmuller.dev/batch-memory`.
If no eligible host remains, keep the CronJob suspended and restore capacity.

## Enrollment

Set `homelab.stuhlmuller.dev/descheduler: portable` on the Pod template
only after a controlled restart proves recovery. The curl canary and
[Compass](../homepage/README.md) are stateless candidates. Compass mounts only
configuration and a projected service account volume. Verify the runtime image
override, Ready Service endpoint and private health route after a move. A singleton can be unavailable during replacement.
Exclude database writers, system services, host devices and pinned workloads.
Do not add the forced eviction annotation, which bypasses native filters.

For PVC consumers, verify a restore, stop the old writer and exercise the
service on another node first. Check that each claim is bound to the expected
QNAP NFS volume, supports ReadWriteMany and has no node affinity. The label
is the runtime filter. The release check validates live bindings at activation,
so suspend before changing enrollment or storage and repeat the checks.

## Validation and rollback

Run from the repository root in the development shell.

```sh
bash scripts/ci/descheduler-cadence-check.sh
python3 -I scripts/ci/descheduler-release-check-test.py
kubectl get pods -A -l homelab.stuhlmuller.dev/descheduler=portable
kubectl get pdb -A
python3 -I scripts/ci/descheduler-release-check.py --activation-preflight
```

A suspended override validates configuration only. With a proposed active
override, require the live capacity result before applying. Check readiness,
memory headroom for scheduled Jobs and one incoming Pod on each eligible
destination. Resolve missing or stale measurements before proceeding.
After activation inspect two consecutive Jobs, eviction events and any
replacement Pod. Exercise the affected service. The
[Uptime Kuma catalog](../uptime-kuma/monitors.json) requires an unsuspended
CronJob and a successful run in the past hour. Expect it to report down
until the first scheduled success. A successful Job can make zero evictions
when no destination falls below the low utilization thresholds.

To stop new cycles, set the Application suspend override to `"true"`, change
the catalog lifecycle to `suspended` and disable `descheduler-freshness`.
Keep both monitor records for history. Reconcile and confirm the CronJob
shows `spec.suspend: true`. An already running Job can still finish.
