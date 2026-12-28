# AdventureLog recovery and sign-in

Use a confidential Pocket ID client named `homelab-adventurelog` for
`infrastructure-admins`. Register only
`https://adventurelog.stinkyboi.com/accounts/oidc/homelab-adventurelog/login/callback/`.
Register the generated `adventurelog-oidc` password with
`scripts/pocket-id-clients.py --app adventurelog`. After migrations, use the Django
management shell to configure the [Pocket ID social application](https://github.com/seanmorley15/AdventureLog/blob/v0.14.0/documentation/docs/configuration/social_auth/pocket_id.md)
with that provider ID, issuer `https://id.stinkyboi.com` and the issued
secret. Verify a fresh login and denial of password login before use.

## Country initialization

Argo CD orders the PostgreSQL Service and StatefulSet (wave -1), the
`adventurelog-countries-v1` Job (wave 0), then the web Deployment (wave 1).
The Job migrates first and imports into PostGIS and the retained media claim.
It imports 100 rows per batch and requests 150m CPU and 384 MiB for up to one hour. Keep the
completed Job. Its pod releases its reservation on completion. Web restarts
still run migrations but request 416 MiB and never run the import.
Supervisor starts directly, bypassing the bundled entrypoint and its
automatic import without creating a local admin account.

The [v0.14.0 importer](https://github.com/seanmorley15/AdventureLog/blob/v0.14.0/backend/server/worldtravel/management/commands/download_countries.py#L141-L198)
reuses a nonempty versioned dataset when all three tables have rows and no
country lacks a native name. That check can miss a partial batch. A failed
download or empty cache can also exit zero, so the Job checks the final
success messages. Missing flags can be logged separately. Review the logs
and verify country, region and city counts against a known-good import.

After an interruption, keep the web Deployment stopped. Preserve the database
and media together before investigating. Restore a verified pair or use fresh
claims for a new installation. Never force a retry over unverified data.
The importer can delete obsolete rows and remap cities. For a deliberate
reimport, verify the image's completion messages and dataset version, then
bump the Job name in the manifest, Kustomize replacements and Argo CD
ignore rule together. Keep web writes stopped until the new Job succeeds.

## Backup and restore

The retained QNAP claims hold PostgreSQL and uploaded media. Stop web and
worker writes together by scaling the Deployment to zero through GitOps.
Keep an encrypted off-NAS copy of a PostgreSQL custom-format dump of
`adventurelog` and the matching `adventurelog-media` contents. Preserve the
SSM secret key and database credentials separately. Never copy active PGDATA.
Restore into a fresh PostGIS database and separate media claim, retaining
the originals. Run migrations and verify a trip with its attachments and
Pocket ID sign-in before switching over. Image updates remain paused until
an independent backup and restore have been tested.
