---
type: runbook
title: "litellm-gateway"
description: "litellm-gateway in the homelab."
tags: [homelab, operations]
---

# litellm-gateway

LiteLLM launcher, caller attribution, and native service-key import.

The [deployment](../../clusters/homelab/apps/litellm/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

## Image rollout

The gateway uses the GHCR pull reader and PostgreSQL uses the Docker Hub
reader in `ai`. Registry changes retain the reviewed digest and must pass
the two-Pod capacity gate. If the gate fails, retain the deployed image
until the capacity check succeeds.

The native [Image Updater](../guides/argocd-image-updater.md) follows
`berriai/litellm-database:main-stable` through the GHCR proxy, including
major releases. Only the gateway Helm image moves. Keep the bootstrap digest
until the first override. Check database recovery, migration completion,
readiness and an authenticated inference request. For rollback, pause the
registration and hold sync before restoring the previous digest and any
required pre-migration database snapshot.

## PostgreSQL recovery rehearsal

The [operator manifests](../../clusters/homelab/apps/litellm/operator/)
are outside the application render. They provide temporary RAM scratch
for a database restore. They do not schedule backups or grant access to
the production database. The December 21, 2026 rehearsal used PostgreSQL
14.23 on a different worker from the live database. Its signed, encrypted
operator copy provides a recovery point independent of the NAS. It does
not establish daily coverage or validate an application upgrade.

1. Follow the [recovery controls](../guides/application-recovery.md#isolated-restore-and-acceptance-record).
   Verify the operator signing and decryption key and retain a private
   receipt outside Git. Record the Ready source Pod UID, restart count,
   database owner, image digest, claim binding and import markers before
   and after capture. Avoid DDL during capture. Use a write fence for an
   actual cutover. Keep credentials in their existing custody.
2. With shell pipeline failure handling enabled, stream
   `pg_dump -U postgres -Fc --lock-wait-timeout=5s -d litellm` from the
   database container directly into operator signing and encryption.
   Do not use a TTY. Keep the checkpoint private, verify the expected
   signature and ciphertext hash, and read the entire decrypted stream
   with matching `pg_restore --file=/dev/null` before publication.
   Listing the table of contents alone can stop reading early.
3. Check the [Unix-only profile](../guides/storage-nfs.md#media-postgresql-restore-isolation)
   on the selected worker, its cached Harbor digest and available memory.
   Require the same digest as the source. Size RAM for the database, WAL,
   comparison dumps and server overhead. The initial rehearsal peaked
   at 213 MiB sampled usage with 128 MiB in scratch. Recheck both the
   192 MiB scratch and 320 MiB container limits as the database grows.
   Never fall back to a disk volume.
   From the operator directory use `kubectl create -f namespace.yaml`,
   then `kubectl create -f guard.yaml`. Stop if the namespace exists or
   either guard is missing. Dry-run `scratch.yaml` against the server,
   then create it. Record both UIDs and verify them before every operation.
4. Prove [container isolation](../guides/kagent.md#contained-postgresql-18-restore)
   including denied IPv4 and IPv6 sockets, working Unix sockets, private
   descriptors and no production mounts. Run a synthetic restore and
   restart first. Use a socket-only cluster in `/scratch` with checksums,
   the source locale and an unrelated bootstrap role. Keep logs in RAM.
   Stream the verified archive to a private file in scratch and compare
   its SHA-256 to the decrypted stream before executing any SQL.
5. For this rehearsal create `postgres` and `litellm` as NOLOGIN roles.
   Use `pg_restore --exit-on-error --create -d postgres` with ownership
   intact. In the restored **litellm** database run
   `ALTER SCHEMA public OWNER TO litellm;` as in the
   [initializer](../../clusters/homelab/apps/litellm/postgres-initdb-configmap.yaml).
   The restore left this schema owned by the scratch bootstrap role even
   though the database and all application tables had the right owner.
   Compare the owner, grants and grantors with the source. Account for
   the bootstrap name in the public schema REVOKE only after that check.
6. Compare schema, complete COPY records by table including duplicates,
   sequences and [import markers](../guides/secrets-aws-ssm.md#litellm-native-key-and-provider-recovery).
   Repeat after an abrupt stop and WAL recovery in scratch only. On
   `pg_ctl start`, repeat the original `-o` options, including
   `-k /scratch/socket -c listen_addresses=''` and the scratch resource
   settings. A bare start tried to open TCP sockets and failed under
   seccomp. Keep the profile in place. Verify `SHOW listen_addresses`
   returns an empty value over the Unix socket. Run `pg_amcheck`, stop
   cleanly and run `pg_checksums --check`.
   Delete only the verified temporary Pod and namespace with UID
   preconditions. Retain the signed receipt and encrypted checkpoint.
   Before reopening traffic, separately verify role credentials, provider
   decryption, authorized inference and rejection of revoked callers.

### Testing a new PostgreSQL major

On December 21, 2026 the same signed 14.23 checkpoint passed a second
14.23 restore and a separate 18.6 restore, including crash recovery and
integrity checks. On December 24 a fresh signed, encrypted dump from 14.23
using the PostgreSQL 18.7 client passed the 18.6 restore, catalog, data,
crash recovery and integrity checks. Production stayed on 14.23. Application
startup and login against the new major still need testing. Repeat the
fresh dump rehearsal with the target major's tools before cutover, as
recommended in the [upgrade guide](https://www.postgresql.org/docs/18/upgrading.html).

1. Complete the source-version rehearsal first. For the second run only,
   substitute the verified Harbor candidate digest in a private copy of
   the Pod before the server dry run. From the operator directory, use
   `yq '.spec.containers[0].image = strenv(CANDIDATE)' scratch.yaml`
   with the full digest-pinned reference exported as `CANDIDATE`.
   Repeat all isolation, restore, restart and cleanup checks.
2. Compare logical catalogs before installing test extensions. Match
   columns by visible order and name, and defaults by column name.
   Dropped columns leave gaps in source attribute numbers. Compare
   nullability even when the target also records NOT NULL constraints.
   Check types, collations, owners, constraints, indexes, sequences,
   functions, triggers, extensions and effective grants with grantors.
3. Review every difference. In this trial only the relation owners
   gained [MAINTAIN](https://www.postgresql.org/docs/18/ddl-priv.html)
   on their own relations. Stop on any unexplained grant or schema
   change. Require the application checks above and a tested rollback
   before promoting a candidate.
