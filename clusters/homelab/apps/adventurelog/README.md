# AdventureLog recovery and sign-in

Use a confidential Pocket ID client named `homelab-adventurelog` for
`infrastructure-admins`. Register only
`https://adventurelog.stinkyboi.com/accounts/oidc/homelab-adventurelog/login/callback/`.
Store the issued secret in `/homelab/adventurelog/oidc-client-secret` and
refresh the OnChange ExternalSecret. After migrations, use the Django
management shell to configure the [Pocket ID social application](https://github.com/seanmorley15/AdventureLog/blob/v0.14.0/documentation/docs/configuration/social_auth/pocket_id.md)
with that provider ID, issuer `https://id.stinkyboi.com` and the issued
secret. Verify a fresh login and denial of password login before use.

The retained QNAP claims hold PostgreSQL and uploaded media. Stop web and
worker writes together by scaling the Deployment to zero through GitOps.
Keep an encrypted off-NAS copy of a PostgreSQL custom-format dump of
`adventurelog` and the matching `adventurelog-media` contents. Preserve the
SSM secret key and database credentials separately. Never copy active PGDATA.
Restore into a fresh PostGIS database and separate media claim, retaining
the originals. Run migrations and verify a trip with its attachments and
Pocket ID sign-in before switching over. Image updates remain paused until
an independent backup and restore have been tested.
