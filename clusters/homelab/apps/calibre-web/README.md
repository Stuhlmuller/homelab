# Calibre-Web

Open [Calibre-Web](https://calibre-web.stinkyboi.com) on the tailnet to
browse, read, or download EPUBs. The deployment runs Calibre-Web Automated,
which bundles Calibre's library tools and the browser interface in one
workload.

Sign in with Pocket ID using an account in `homelab-users` or `media-admins`. The private
Gateway verifies the issuer, client audience, and group, then passes the
Pocket ID subject to Calibre-Web. The first sign-in creates a library
account with reading and downloading permissions. Use the
[Pocket ID sign-out link](https://calibre-web.stinkyboi.com/oauth2/logout)
to end the browser session.

Use Amazon's [Send to Kindle website](https://www.amazon.com/sendtokindle)
to send an EPUB from this library to your Kindle.

## Local recovery

Use a private Kubernetes port forward and the local `admin` account to
manage the library. An operator with permission to read the Secret can
retrieve its initial password in a private terminal.

```sh
kubectl -n media port-forward deployment/calibre-web 18083:8083
kubectl -n media get secret calibre-web-admin -o jsonpath='{.data.password}' | base64 --decode
```

Open `http://127.0.0.1:18083/login` after starting the port forward. If
you changed the administrator password, use the current password.
To roll back Pocket ID, first deploy an initializer that sets
`config_allow_reverse_proxy_header_login` and
`config_reverse_proxy_auto_create_users` to `0` in `app.db`. These
settings persist across restarts. Verify both are disabled before removing
the Gateway SecurityPolicy through GitOps.

## Shelfmark imports

Shelfmark writes completed EPUBs to its QNAP-backed `shelfmark-books` claim.
The importer mounts that claim read-only, waits for a file to be stable
across two scans, then stages a separate copy for Calibre. Calibre can
remove its staged copy after processing while the Shelfmark original remains
available. The same unchanged source file is normally staged once.
Calibre-Web exposes the managed library after the import completes.

For verification, select an authorized completed EPUB and confirm it appears
in Calibre-Web. If a book fails to import, check the Calibre-Web processing
history and confirm that the original is still present in Shelfmark.

## Storage and recovery

The retained `calibre-web` volume on `acer` contains the local SQLite
databases, book files, and staging state. Calibre manages the library tree
and its database together. The Shelfmark input volume is independent.

Pause the Deployment through GitOps before taking an offline archive of
`/var/lib/calibre-web`. Keep a protected copy outside the node because the
archive includes user accounts and session data. To recover, restore the
complete directory onto the retained local volume while the app is stopped.
Bring up one replica and verify login, a known book in the catalog, and an
EPUB download. Reverting the app manifests keeps the retained volume.
