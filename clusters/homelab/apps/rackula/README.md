# Rackula recovery and sign-in

Restrict the confidential Pocket ID client `homelab-rackula` to
`infrastructure-admins`. Register only
`https://rackula.stinkyboi.com/auth/callback`. Store its secret in
`/homelab/rackula/oidc-client-secret`, refresh the OnChange ExternalSecret
and restart the Deployment after rotation. Verify unauthenticated layout
reads are denied and an administrator can save and reopen a layout.

The API stores layouts and assets under `/data` on the retained QNAP
`rackula-data` claim. Scale the Deployment to zero through GitOps before
copying the complete directory, including hidden files, to encrypted
off-NAS storage. Restore to a separate claim, preserving permissions.
Keep the original claim until the API can open and save a restored layout
with its assets after a restart. Image updates remain paused until this
restore has been tested.
