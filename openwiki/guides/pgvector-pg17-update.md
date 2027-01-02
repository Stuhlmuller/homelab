---
type: runbook
title: "PostgreSQL 17 pgvector update"
description: "PostgreSQL 17 pgvector update for the homelab."
tags: [homelab, guides]
generated: { by: "codex", at: "2027-01-02T01:27:45.949Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-02T01:27:45.949Z
sources:
  - id: openwiki-source-3a62d87075f123b82d7e0038
    resource: repo://clusters/homelab/apps/langfuse/identity-chart/templates/local-storage.tpl
  - id: openwiki-source-c58680b6e23205b700c46529
    resource: repo://clusters/homelab/apps/langfuse/kustomization.yaml
---

# PostgreSQL 17 pgvector update

[Renovate PR #1143](https://github.com/Stuhlmuller/homelab/pull/1143)
merged in October 2026. The historical comparison below describes that
release. Langfuse is retired. [Multica](storage-nfs.md#multica-retirement)
is retired and has no active database to upgrade.

## Immutable identities and compatibility

Repository: `docker.io/pgvector/pgvector`.

| Role | OCI index digest |
| --- | --- |
| Prior declared / rollback | `sha256:cf134a767f474095eeba57e0117be8e568e011a63f33fbf252f14c9b760f8e6f` |
| Candidate | `sha256:ac08538c6f8b9904c33c8224c5e5706dbe760aca29db1d096972b4052c22a75d` |

Anonymous Docker Registry API reads on 2026-10-04 verified SHA-256 over the
exact bytes of both indexes, all their Linux platform manifests, and configs.
Both indexes contain Linux amd64 and arm64 images. Both platform configs on
both versions declare `PG_MAJOR=17`, `PG_VERSION=17.11-1.pgdg12+2`,
`PGDATA=/var/lib/postgresql/data`, entrypoint `docker-entrypoint.sh`, command
`postgres`, and `LANG=en_US.utf8`. Build history uses Bookworm packages and
pgvector v0.8.6 for the prior image, v0.8.7 for the candidate.

| Candidate platform | Manifest digest |
| --- | --- |
| linux/amd64 | `sha256:cd4ccfdaf62cbfeb5c6ee19ef0dd663406d4ed740c320b324d016a90e85385b3` |
| linux/arm64 | `sha256:215ae4d47393a980e9ef7ff7760f7dad53ec3e84bceb9fbd45cef34e50b5ba0f` |

The [v0.8.7 changelog](https://github.com/pgvector/pgvector/blob/v0.8.7/CHANGELOG.md)
reports IVFFlat index-build buffer-overflow and empty-average fixes.
The [extension update script](https://github.com/pgvector/pgvector/blob/v0.8.7/sql/vector--0.8.6--0.8.7.sql)
exists, but changing an image does not execute it. Registry metadata is not
proof of installed binary behavior or the extension version in an existing
database. No PostgreSQL major migration or automatic extension migration is
part of this change.

## Publication before consumers

Use the [Harbor publication checks](harbor-image-mirroring.md) before
rolling a new database image. Verify the complete platform pull, package
identity, digest and scan receipt. Retain the previous artifact. Confirm
the updater owns this dependency and cannot start the upgrade before
a verified backup and isolated restore.

Check the running server version, data directory and installed extension
version from the database container with the local operator connection.

```sql
SHOW server_version;
SHOW data_directory;
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';
```

For an in-major update require PostgreSQL 17, the original data directory
and an explicit extension compatibility check. Rehearse any extension
change on the isolated copy before modifying the live database.

## Validation and rollback

Use protected delivery and stop conflicting writers. Verify exactly one
Ready PostgreSQL instance on the original retained volume, the expected
Harbor image ID, SQL readiness, web and worker health, and a fresh trace.
Recheck the installed extension version. Keep the previous artifact and
recovery set until the post-upgrade backup and restore succeed.

Roll back through the owning updater only if the previous binaries can
read the database and extension state. If compatibility is uncertain,
fence the current writer, preserve new writes and use the
[isolated recovery procedure](application-recovery.md). Never overwrite
the source PVC or assume an extension downgrade is safe.
