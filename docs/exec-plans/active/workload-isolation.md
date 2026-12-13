# Workload isolation and portability

Track delivery in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).
Use one live writer and change one workload or node at a time. After each merge,
verify the observed Git revision, exercise the service and recheck the revision.
Keep paused workloads inactive. Stop on loss of cluster connectivity, suspected
data damage or failed upgrade. Alert the operator for manual recovery.

## Sequence and acceptance

1. Check node headroom, scheduled jobs and Pod readiness. Resolve the
   [Image Updater canary](../../argocd-image-updater.md) probe failures before
   trusting placement checks. Test backup restores before each stateful move.
2. Use QNAP NFS. Prove cross-worker locking and recovery on disposable data
   before moving SQLite. Fence the writer, verify the copy, then test the
   service after rescheduling. Keep the original volume. After new writes,
   reconcile those writes before returning to an old copy. Record local
   exceptions with their filesystem requirement and removal condition.
3. Prove an authenticated cache miss, completed pull, scan and repeat pull for
   each [Harbor route](../../harbor-image-mirroring.md). Alert on findings.
   Use native Argo CD write-back where supported and a single Renovate or
   native owner elsewhere. Resolve the latest stable release including majors
   on recreation. Verify ordinary GitOps and infrastructure reconciliation
   preserve runtime overrides before removing source pins. Test admission,
   runtime pulls without fallback and direct registry denial separately.
4. Follow the [Cilium checkpoints](../../../clusters/homelab/platform/cilium/README.md).
   Prove the secondary range and capacity first. Preserve Multus attachments,
   migrate from Flannel one node at a time, then qualify kube-proxy replacement
   separately. Check DNS, API, ingress, NAS and cross-node traffic after each step.
5. Inventory required connections by service account, destination, protocol
   and port. Stage native Cilium and Istio policies before enforcing both
   directions. Require strict mTLS where supported. Test allowed traffic and
   denied same-namespace, cross-namespace, direct-IP, alternate-port and
   external traffic. Document each dynamic internet exception in Git and
   verify it cannot reach private destinations or bypass registry controls.
6. Require the [Descheduler capacity check](../../../scripts/ci/descheduler-release-check.py)
   before enabling one eviction per cycle. Respect disruption budgets,
   hardware, placement and destination headroom. Admit restart-tolerant
   singletons and portable PVC consumers only after qualification. Exclude
   critical infrastructure and active database writers. Check the replacement
   Pod, service behavior and the next scheduled cycle.

## Manual cold start and disaster recovery

From the operator LAN, follow [onboarding](../../../ONBOARDING.md) and the
[registry recovery procedure](../../harbor-image-mirroring.md). Inventory the
missing Kubernetes, network, storage, ingress and Harbor dependencies before
opening access. Permit only the required upstream image pulls for the affected
nodes during recovery. Do not enable general workload egress or run bootstrap
in CI. Restore Harbor and its data, test authenticated pulls, reapply the
reviewed no-fallback configuration one node at a time and revoke temporary
access. Prove a cold Harbor pull and failed direct pull before reopening other
workloads. Keep the receipt and any operator credentials outside Git.
