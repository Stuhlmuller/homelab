# Zen SyncStorage

Mozilla authenticates users under a SyncStorage-only Pocket ID exception.
Use the private HTTPS endpoint on Tailscale. Before signing in set
`identity.sync.tokenserver.uri` to `https://sync.stinkyboi.com/1.0/sync/1.5`.
Check that the legacy `services.sync.tokenServerURI` has no override. Keep real
profiles disconnected until two disposable profiles demonstrate local routing
through restart, sign-out, network loss and recovery. Never reset to a public
endpoint during rollback.

## Recovery

Keep the four SecureStrings under `/homelab/syncstorage/` separate from QNAP.
The database and encrypted backups use different retained NFS claims on the
same appliance. NAS loss can destroy both. Never initialize a replacement
over an existing database or Restic repository.

For first use only, initialize the empty PostgreSQL 18 claim with SCRAM and
the admin password, create the syncstorage login and database owned by it,
and allow the dedicated role from the Cilium pod subnets in pg_hba.conf.
The current rule is `host syncstorage syncstorage 10.245.0.0/22 scram-sha-256`.
Verify the pod ranges, reload PostgreSQL and confirm the role connects.
Run restic init once with the backup container's repository and password file. Let SyncStorage migrate both schemas. The daily 17:18 UTC job tests
a dump in temporary PostgreSQL before encryption, reads back the repository
and keeps seven snapshots. Investigate any backup older than 24 hours.

Suspend writes and the backup job before recovery. With the same Restic key
and a read-only copy of the backup volume, run restic snapshots and restic
check --read-data. Restore the selected snapshot into separate scratch storage.
Run pg_restore --exit-on-error --no-owner --no-privileges as syncstorage
against a fresh isolated database. Verify the private nodes URL, test records
and a disposable client with the original master secret before switching
claims. Keep the old claim for rollback. Do not downgrade across incompatible
schema migrations.
