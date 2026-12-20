---
type: runbook
title: "Argo CD App Rollback"
description: "Argo CD App Rollback for the homelab."
tags: [homelab, guides]
---

# Argo CD App Rollback

Rollback dependent services before shared foundations. For Terragrunt-driven
registration rollback, remove or disable the downstream Application first, run
`terragrunt run --all plan -no-color`, then apply only after persistent data
handling is clear.

## Order

1. AFFiNE
2. Policy Bot
3. OpenClaw
4. n8n
5. n8n-postgres
6. Radarr and Sonarr
7. Prowlarr
8. media-postgres
9. LiteLLM
10. Langfuse
11. Deluge
12. Grafana
13. Descheduler
14. Prometheus
15. platform-storage
16. Tailscale
17. Istio
18. cert-manager
19. external-secrets
20. platform-dns

## cert-manager v1.20.3

The `v1.19.2` to `v1.20.3` update is one supported minor-version step. In the
aggregate `cert-manager-edit` role, it removes `create` access to Challenges
and Orders plus `patch` and `update` access to Orders. External tooling that
uses those operations needs its own reviewed RBAC before rollout.

The Application uses `v1.20.3` with `values-v1.20.3.yaml`. The unused
v1.19.2 `values.yaml` has been removed. Back up cert-manager API resources before
a rollback. Restore the v1.19.2 chart revision and its matching `values.yaml`
from the pre-upgrade revision `1cbea323^` in a reviewed change, then apply through
the same Terragrunt workflow.
Do not reuse the v1.20.3 image digests with the older chart. Do not
delete cert-manager CRDs, Certificate, CertificateRequest, Issuer,
ClusterIssuer, Order, Challenge, or generated TLS Secret resources. Verify all
Issuers report Ready and existing Certificates remain Ready after either
direction.

### Webhook placement

The two webhook replicas must run on distinct hosts, including during
replacement. They prefer nodes labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus`. Allow a third eligible
host for surge. Reserve 25m CPU and 48Mi memory per Pod alongside scheduled
Jobs, Cilium and eviction headroom. Verify a full pull of the same digest from
Harbor on each destination before moving the webhook.

The rolling strategy permits one surge Pod and zero unavailable Pods. The
disruption budget keeps one replica available during voluntary eviction.
For the initial move from a singleton, check both replacement Pods reach
readiness before the original retires. Watch EndpointSlices and exercise
certificate-resource admission continuously using server dry runs. The old Pod
has no preStop delay, so check for transient failures during endpoint removal.
Stop other maintenance on admission errors, missing endpoints or TLS regression.
Never relax webhook failure policies. Verify unchanged CA bundles, Ready
Issuers and Certificates, two serving hosts and one allowed disruption.

If placement stalls, retain the healthy endpoints. Correct capacity first.
Revert the placement fields through protected GitOps if needed, preserving
the working Harbor digest, admission policies and serving configuration.
For an empty node during Harbor disaster recovery, use the
[manual recovery procedure](harbor-image-mirroring.md#bootstrap-and-recovery).
Only during that recovery, restore the equivalent upstream repository at
the same digest. Mirror rollback alone cannot rewrite a literal Harbor image.
Retain CRDs, all certificate resources and generated TLS Secrets throughout.

### CA injector placement

The injector pulls the same digest through Harbor and prefers nodes labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus`. Check that a preferred node
has room for one surge Pod requesting `25m` CPU and `100Mi` memory. Preserve
the single-replica RollingUpdate strategy with one surge Pod and zero
unavailable Pods. Wait for the replacement before counting recovered capacity.

```sh
kubectl -n cert-manager rollout status deployment/cert-manager-cainjector \
  --timeout=180s
kubectl -n cert-manager get pods \
  -l app.kubernetes.io/component=cainjector -o wide
kubectl -n kube-system get lease cert-manager-cainjector-leader-election \
  -o jsonpath='{.spec.holderIdentity}{" "}{.spec.renewTime}{"\n"}'
kubectl -n cert-manager logs deployment/cert-manager-cainjector --since=5m
kubectl -n cert-manager get deployments
kubectl get clusterissuers
kubectl get issuers,certificates -A
kubectl get clusterissuer letsencrypt-cloudflare -o json | \
  kubectl apply --server-side --dry-run=server \
    --field-manager=argocd-controller -f -
```

The chart has no injector readiness probe. Check that the old Pod is gone and
the new one runs off `zimaboard-2` with the reviewed Harbor digest. Check the
lease twice at least 10 seconds apart. Its holder must identify the replacement
and its renewal timestamp must advance. Verify the admission dry run, existing
issuer and certificate readiness, injected CA bundles and private HTTPS routes.
If Argo runs the unchanged startup API check hook, require success.

Stop on any health failure. Revert the injector placement and resource requests
through a protected PR and repeat the checks after sync. For an image failure,
restore the verified digest in Harbor before retrying. Keep the other chart
components and all certificate resources intact.

## Persistent Data

Never delete PVCs as part of rollback unless the operator explicitly chooses
data removal. For persistent apps, snapshot or verify NFS backup coverage before
removing Application registration.

For `media-postgres`, take PostgreSQL logical dumps before rollback whenever
Sonarr, Radarr, or Prowlarr have already written data to PostgreSQL. Preserve
the PostgreSQL PVC unless intentionally rebuilding the media apps from backups.

### Media PostgreSQL logical recovery

Preserve `media-postgres-data-nfs41`, `media-postgres-local`,
`media-postgres-qnap`, `data-media-postgres-0`, and both isolated restore
claims. An operator loads the new writer target manually after fencing
clients and stopping the old writer. GitOps and CI do not copy or initialize the
database. Keep Sonarr, Radarr, and Prowlarr paused until the writer startup
guard, PostgreSQL, backup, and integrations pass acceptance. After clients
resume, the local volume is a stale rollback copy. Do not point the writer at
it without reconciling any later QNAP writes.

Use the repository-owned
[logical recovery overlay](../../clusters/homelab/apps/media-postgres-recovery/kustomization.yaml)
to restore a verified backup set from the read-only `data-media-postgres-0`
claim into the fenced `media-postgres-data-nfs41` writer claim.
Keep all retained data, backup, and restore claims through recovery. The
restore Job checks the effective hard NFSv4.1 mount for the generated claim
subdirectory before writing.

1. Choose the exact `BACKUP_ID` from a successful backup Job and check that the
   writer claim can retain the previous data directory and build the
   restored one. Keep the selected published backup directory unchanged for
   the whole recovery. The Job checks the digests for exactly `globals.sql` and
   the six application dumps before restoring and again before promoting data.
2. Set both `BACKUP_ID` and `RESTORE_ID` in the [restore Job](../../clusters/homelab/apps/media-postgres-recovery/restore-job.yaml)
   in the reviewed recovery revision. Use the selected backup directory for
   `BACKUP_ID` and a fresh UTC ID in `YYYYMMDDTHHMMSSZ` format for `RESTORE_ID`.
   Use a unique Kubernetes Job name for the attempt. A retry of the same
   interrupted recovery keeps both IDs and uses a new Job name if required.
   A separately reviewed recovery uses a new `RESTORE_ID`, even when the same
   backup is selected again.
3. In the [Media PostgreSQL Terragrunt registration](../../IaC/homelab/us-west-2/apps/media-postgres/stack.hcl),
   set `inputs.spec.sources` to the existing repository and reviewed main
   revision with path `clusters/homelab/apps/media-postgres-recovery`. Before
   applying that registration change through the normal Terragrunt workflow,
   verify the rendered overlay fences PostgreSQL at zero replicas and suspends
   both backup and verification schedules before the restore Job. Confirm that
   no backup or restore Job is running.
4. Require the selected restore Job to be `Complete`. Keep the writer
   fenced while verifying the restored data. Create a fresh
   [transfer receipt and independent authorization](storage-nfs.md#media-postgresql-writer-transfer-receipt).
   Confirm the target PVC UID, PostgreSQL system identifier and absence of
   concurrent writers before returning to the writable base.
5. Remove the source override from the registration in a separate reviewed
   revision. Check the restored databases and each client after resuming.

The Job retains the previous directory under `pgdata.pre-restore-op-<RESTORE_ID>`.
Keep that directory until the restored data has been accepted. The completion
receipt records which operation applied the backup and stays on the target
`media-postgres-data-nfs41` claim. If the Job reports an incomplete operation, a marker mismatch, or an
occupied rollback directory, keep the writer fenced and inspect the journal,
restoring directory, and retained prior directory before proceeding. A
pre-existing backup-only journal or completion marker can be retried with
its original `BACKUP_ID` and `RESTORE_ID` unset. Use that path only to finish an
existing legacy attempt. The
[archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/media-postgres/README.md#backup-and-restore)
records the older placement and backup procedure.

### Other persistent workloads

For `n8n-postgres`, take a PostgreSQL logical dump before rollback whenever n8n
has already written workflows, users, credentials metadata, or execution
history to PostgreSQL. Preserve both the PostgreSQL PVC and the n8n
`/home/node/.n8n` PVC unless intentionally rebuilding from exports.

For AFFiNE, take a PostgreSQL logical dump and coordinated NFS backup before
rollback. Preserve the PostgreSQL, Redis, blob-storage, and config claims, and
do not rotate `/homelab/affine/private-key`; changing that ECDSA key invalidates
sessions and can make encrypted application data unreadable. AFFiNE `0.27.0`
removes legacy permission and subscription database structures during
migration. Do not run `0.26.x` against a database migrated by `0.27`; restore
the pre-upgrade PostgreSQL dump and coordinated blob/config backup before
restoring the older image.

For Langfuse, stop LiteLLM callbacks first, preserve the PostgreSQL, Valkey,
and ClickHouse claims, and retain the S3 bucket. Reverting the chart does not
roll back database migrations or recover raw event bodies already expired by
the 30-day lifecycle; restore the three stores from a coordinated NAS backup
before returning to an older Langfuse release.

For an app-only rollback of n8n or Policy Bot, revert the failed application
revision through GitOps and preserve the reviewed Funnel routes and external
registrations. Keep n8n's public `N8N_WEBHOOK_URL`, private editor URL, both
PVCs, and encryption key. Keep the unsigned Emergency Bot callback contained.
Policy Bot is stateless. Preserve its GitHub App settings and existing webhook
secret for HMAC verification.

To move a callback, review the transport and sender registration separately
from the application revision. Verify the approved replacement route, switch
only the intended sender registration, and preserve its events, TLS checks,
content type, and signing secret. Accept a fresh, naturally occurring signed
delivery for each moved GitHub callback before withdrawing its old route.
Verify other affected n8n deliveries using their existing workflow
authentication. The existing migration helpers target the documented Funnel
URLs. A different destination requires its own reviewed procedure.

To withdraw a single callback path, record the accepted delivery loss and
coordinate the affected workflow and any sender registration. Restrict only
the affected path at the router when removing public reachability. Keep the
hostname, Ingress and unrelated callbacks on that host in service. Verify the
withdrawal on each transport that served the path and preserve routing and
authentication for the remaining callbacks. Traefik contains the unsigned
Emergency Bot path at the Funnel edge. The retained n8n Istio route matches
webhook path families, so inspect its scope separately.

For whole-host withdrawal, inventory all callbacks on that host. Complete the
migration and delivery acceptance or coordinated shutdown with accepted loss
for each callback before retiring the host's ingress and routes. The
`traefik` Application owns the `n8n-webhook` and `policy-bot-hook` [Funnel
Ingresses](../../clusters/homelab/apps/traefik/funnel.yaml) and [matching
routers](../../clusters/homelab/apps/traefik/route-config/routes.yaml).
The `n8n-webhook-octelium` and `policy-bot-webhook-octelium` Istio routes serve
the separately retained Cloudflare hostnames through the [shared
`public-tunnel` connector](../../clusters/homelab/apps/public-tunnel/README.md).
If retiring one of those hostnames, review its exact Istio and tunnel routes
and DNS separately. Keep shared services and other approved origins in
service. Follow the [Policy Bot checks](networking-tailnet-ingress.md#policy-bot-webhook-callback)
and the [n8n checks](networking-tailnet-ingress.md#n8n-webhook-callback).

### Kiali retirement record

Kiali was stateless and its registration and workloads were retired in
[#2111](https://github.com/Stuhlmuller/homelab/pull/2111). The staged retirement
disabled `cr.create` so Argo CD could prune the custom resource while the
operator was running. The named Terragrunt retirement checked the cascading
finalizer and required the custom resource, server Deployment and Service to be
absent before deleting the Application. The current stack has no Kiali unit to
roll back. A future reinstall requires a reviewed registration and rollout.

## Emergency Recovery

Keep rollback code-first during incidents: revert or correct repository-owned
desired state, validate it, then apply through the documented Terragrunt or
GitOps path. Do not mutate live resources and backfill afterward. Add and review
a missing recovery code path before using it.
