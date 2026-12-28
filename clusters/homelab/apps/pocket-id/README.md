# Pocket ID access groups

Reuse the existing groups and set their display names as follows. Keep the machine names and IDs stable.

| Display name | Machine name | Client access |
| --- | --- | --- |
| Admin | `infrastructure-admins` | Argo CD, Harbor, Grafana, Langfuse, AdGuard Home, Uptime Kuma |
| Media Admin | `media-admins` | Radarr, Sonarr, Deluge, Prowlarr, Maintainerr, Seerr, Shelfmark and Calibre-Web |
| User | `homelab-users` | Seerr, Shelfmark, Calibre-Web, Immich, Home Assistant, AFFiNE, openGym and Dawarich |

Assign the existing administrator all three memberships and the non-admin only User.
Media Admin alone does not grant access to personal apps.
Keep Shelfmark administration restricted to Media Admin.
Pocket ID controls sign-in. Check application privileges separately, including Harbor's existing read-only account.

Plex and Homepage (Compass) are approved User apps pending integration.
Keep Compass disabled until its sign-in and per-user card filtering work.
Plex needs a compatible account and library authorization flow.
Pinchflat, Bazarr and Cleanuparr are reserved for Media Admin when integrated.

## New clients

Classify each service in `scripts/pocket-id-clients.py`. Supply `--approved-user UUID`
for each approved non-admin User when registering a User client.
The helper checks existing assignments and refuses drift. It does not change memberships.
