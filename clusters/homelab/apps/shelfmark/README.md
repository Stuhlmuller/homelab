# Shelfmark

Open [Shelfmark](https://shelfmark.stinkyboi.com) from the homelab tailnet.
Choose **Pocket ID** to sign in. The restricted `homelab-shelfmark` client
uses PKCE and returns to `https://shelfmark.stinkyboi.com/api/auth/oidc/callback`.
The client admits `media-admins` and the dedicated `shelfmark-requesters` group.
Shelfmark grants admin rights only to `media-admins` through the
`client_groups` claim. Verify a fresh session for each role.

For a rebuild, register with `python3 scripts/pocket-id-clients.py --app shelfmark`
during the [Pocket ID registration window](../../../openwiki/runbooks/pocket-id.md#additional-native-clients).
The generated `media/shelfmark-oidc` Secret must match the registered client.
To grant requester access to the designated non-admin account, run
`python3 scripts/pocket-id-clients.py --shelfmark-requester <user-id>`
during the same provisioning window. Retire the temporary provisioning key
after verification.

For manual fulfillment, look up the title and select an EPUB release from
Prowlarr. Shelfmark submits the release to Deluge and copies the completed
EPUB into its library. To read on Kindle, download the EPUB from Shelfmark
and upload it at [Amazon Send to Kindle](https://www.amazon.com/sendtokindle).

The app uses the existing Prowlarr and Deluge services. The Deluge API uses
the **Web UI password** on port 8112. Deluge retains its download paths and
continues seeding. Shelfmark mounts the `downloads` subdirectory of
`media-downloads` read-only at the same `/downloads` path.

## Activation and verification

Terragrunt registers the Argo CD Application. The namespace, shared
`media-downloads` claim, and Prowlarr and Deluge services must be healthy.
The UI uses a dedicated private Gateway and relies on tailnet access control.

Supply the existing Prowlarr API key and Deluge Web UI password through the
[SSM secret path](../../../../openwiki/guides/secrets-aws-ssm.md). The two
SecureString slots are `/homelab/shelfmark/prowlarr-api-key` and
`/homelab/shelfmark/deluge-web-password`. Shelfmark leaves the Prowlarr source
disabled until it starts with both credentials. After replacing placeholders or
rotating credentials, confirm that `media/shelfmark-integration` has refreshed,
then advance the Deployment's `integration-secret-revision` annotation in Git
so the init container loads the new values. Keep the values out of Git and logs.

Check that the HTTPRoute reports `Accepted=True` and `ResolvedRefs=True`.
Open the private URL, run the Prowlarr and Deluge connection tests in settings,
and choose an authorized EPUB on an ebook-capable Prowlarr indexer. Confirm the
torrent appears in Deluge and the EPUB is downloadable from Shelfmark after
completion. Upload that EPUB to Amazon and confirm it appears on the Kindle.

[Calibre-Web](../calibre-web/README.md) also imports a copy of completed EPUBs
from the Shelfmark library for browser reading and downloads.

## Hardcover requests

Once Hardcover is configured, search for the title, open the book and choose
**Add to requests**. Shelfmark checks pending Hardcover ebook requests every
five minutes and sends a matching EPUB release from Prowlarr to Deluge.
Requests without a confident match stay pending for admin review. Hardcover
shelf imports and automatic audiobook downloads are disabled.

Use a [Hardcover API token](https://hardcover.app/account/api) in the
`/homelab/shelfmark/hardcover-api-token` SecureString. Advance the
`shelfmark-hardcover` ExternalSecret's metadata through GitOps to refresh its
OnChange projection. Confirm the refresh succeeded before advancing the
Deployment's integration revision. Verify the Hardcover connection and a
request for an authorized EPUB. Until the token is loaded, Open Library
search and manual fulfillment are available.

## Storage and recovery

Shelfmark is a singleton. Its SQLite queue and settings live on the retained
local `shelfmark-config` claim on `zimaboard-1`. Completed EPUBs are copied to
the retained QNAP NFS claim `shelfmark-books`. Keep an independent backup of
that copy if the library needs to survive NAS loss. Credential-backed settings
are restored from SSM at startup. A backup of the config directory must be
protected as secret material.

The [daily database backup](backup.yaml) is suspended until the operator
has verified recovery. It targets `users.db` at 14:51 UTC. Provision the
[SSM parameters](externalsecret.yaml) with a dedicated PEM signing
certificate and key together in `backup-signer` and only the public
encryption certificate in `backup-recipient`. Keep the recipient key
offline with an independent trusted copy of the signing certificate.
Preserve older recovery material across rotations.

The job encrypts with OpenSSL CMS and signs the encrypted envelope.
On a separate recovery host, use private scratch space and the trusted
certificate for the snapshot date. Verify before decrypting.

```sh
umask 077
openssl cms -verify -binary -verify_retcode -nointern \
  -CAfile signer.pem -certfile signer.pem -inform DER \
  -in "$snapshot" -out envelope.der &&
openssl cms -decrypt -binary -inform DER -in envelope.der \
  -recip recipient.pem -inkey recipient.key -out users.db
```

Treat every snapshot on `shelfmark-config-backups` as private. Monitor free
space because the job preserves earlier snapshots. For database recovery,
stop the writer and test a copy on isolated local storage with no stale
SQLite journal files. Check integrity, foreign keys and the users table
before restoring as UID 1000. Keep full offline archives for other files.

Before moving the local volume, stop Shelfmark through GitOps and back up
`/var/lib/shelfmark` with the process stopped so SQLite and its journal are
consistent. Restore the directory onto retained local storage owned by UID
1000 before rebinding the PV and bringing the replica back. If the local state
is disposable, a fresh config volume recreates the settings and loses queue
history. The EPUB and Deluge volumes are independent of the local volume.
Revert the GitOps change to roll back the deployment, retaining the volumes.
