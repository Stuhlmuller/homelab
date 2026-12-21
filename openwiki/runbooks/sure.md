---
type: runbook
title: "Sure"
description: "Sure in the homelab."
tags: [homelab, operations]
---

# Sure

[Sure](https://github.com/we-promise/sure) is a self-hosted personal finance app.
The web and Sidekiq containers share upload storage. The web entrypoint prepares
the database before serving traffic. Dedicated PostgreSQL 18 and Redis
instances serve this workload in the `sure` namespace.
The startup script gives Ruby a private directory on the temporary volume for
multipart form processing and other temporary files.

## Temporary worker maintenance

Rails and Sidekiq share one Deployment, currently scaled to zero to free
640 MiB of requested memory. The private URL is unavailable. PostgreSQL,
Redis, the nightly backup and all four retained claims stay in place.
Kuma checks both data services throughout the pause.

Before scaling down, verify the latest scheduled backup as described below.
Check that Redis AOF writes are healthy and that Sidekiq has no active,
queued, scheduled or retry jobs. Wait for a quiet web interval. Verify both
containers exit cleanly, the Service has no ready addresses and the data
services and claim bindings are unchanged. A scale-down alone does not
fence other writers for a storage migration.

To resume, check node capacity, backup freshness and the original image
and claim identities. Restore one replica in `server.yaml` and the Sure
Deployment in the `sure-workloads` query and signals in the same reviewed
change. Require a healthy rollout, worker registration, healthy Redis AOF
and the HTTPS checks below. If startup fails, restore the pause and
investigate before retrying. Keep all volumes and backup sets.

## Access and first account

Open <https://sure.stinkyboi.com> from the homelab tailnet. The canonical TLS
route excludes native web signup and mobile API signup. To create the first
account, use an authenticated Kubernetes context and forward the Service to
loopback.

```sh
kubectl -n sure port-forward svc/sure 3000:3000
```

Open <http://localhost:3000/registration/new>. The first account becomes a
super-admin. After signing in, set registration to Closed under the
self-hosting settings and sign in again using the canonical tailnet URL.
Email confirmation is disabled for this local bootstrap. AI and financial
provider integrations require their own configuration.

## Delivery and verification

Publish the reviewed `sure` Harbor scope and confirm complete authenticated
pulls before merging the workload. Argo CD uses the `homelab` AppProject.
Apply registration with `argocd_app=sure` in the Terragrunt Apply workflow.
The targeted apply checks the AppProject, secret store, NFS class, and the
external-secrets, cert-manager, Istio, storage, Traefik, and tailnet DNS
Applications before applying the three Sure SSM parameters and their IAM
reader dependencies, then registering Sure.

```sh
kubectl -n argocd get application sure
kubectl -n sure get externalsecret,pvc,pod
kubectl -n sure rollout status deployment/sure
curl -fsS https://sure.stinkyboi.com/up
curl -sS -o /dev/null -w '%{http_code}\n' https://sure.stinkyboi.com/registration/new
```

Check for Synced and Healthy at the reviewed Argo CD revision, Ready external
secrets, bound claims, two Ready Rails containers, HTTP 200 on `/up`, and HTTP
404 on the blocked signup route. After owner bootstrap, use the canonical URL
to confirm sign-in and queue a job from the UI.

## Storage and recovery

The retained PVCs store PostgreSQL, Redis AOF, uploads, and backups separately.
The nightly CronJob saves a PostgreSQL custom-format logical dump and the
upload archive, then rotates backups older than 14 days. It schedules only on
nodes labeled `homelab.stuhlmuller.dev/batch-memory=6gi-plus`. It shares the
[exclusive placement rule](../architecture/cluster-topology.md#workload-scheduling)
with Immich, whose backup runs at the same time. Check the two backup Pods
for different hostnames if their execution overlaps. The tokenless backup
account needs only DNS and Sure PostgreSQL. Cilium allows its egress to CoreDNS
on TCP/UDP 53 and the database over HBONE on TCP 15008.
The namespace requires STRICT mTLS, including for new backup Pods.
Check that `kubectl -n sure get peerauthentication` returns only the
STRICT `default` policy. A workload override can change that requirement.
The default authorization policy grants no inbound access to the backup
account's Pods. The database admits only `sure` and `sure-backup` identities over HBONE. STRICT
mTLS and Istio authorization verify the client principal and inner PostgreSQL
port 5432. PostgreSQL and backup probes are local or Job-driven, so they need no
other network exception.
The Job tries an authenticated query up to five times as networking starts.
Each attempt has a four-second timeout and a one-second kill grace period.
It checks the dump for table definitions and data entries for accounts,
families, users and migrations, then lists the compressed upload archive.
Failure before publication preserves the previous backups.

Verify the latest scheduled Job independently of Argo health.

```sh
kubectl -n sure get cronjob sure-postgres-backup \
  -o custom-columns='SCHEDULED:.status.lastScheduleTime,SUCCEEDED:.status.lastSuccessfulTime'
kubectl -n sure get jobs --sort-by=.metadata.creationTimestamp
```

Require a completed Job for the latest schedule. A missing success time
blocks upgrades. For a failed connection inspect mesh enrollment, the
backup service account, database endpoints and secret readiness. Keep the
allowlist in place. Revert a failing Job template through Git and verify a
fresh backup before continuing.

The backups share the
NAS with the primary volumes. Copy them to a protected off-NAS destination for
NAS failure recovery. Keep the original Rails `SECRET_KEY_BASE` in the secret
store, since it supplies the derived Active Record encryption keys.

Before an upgrade that changes the database schema, verify a current dump and
upload archive in the retained backup claim. To roll back state, stop Rails
and Sidekiq through reviewed GitOps, restore the database dump and matching
upload archive to isolated claims, and validate the restored version before
switching storage. Start with an empty Redis queue after a data restore
so jobs from the later database state are not replayed. Preserve the original
credentials and claims until verification is complete.

## Runtime image pulls

Workload Pods use the namespace’s `harbor-proxy-dockerhub-pull` or
`harbor-proxy-ghcr-pull` reader for each pinned image. Verify the matching
ExternalSecret is Ready before rolling out a replacement Pod.
