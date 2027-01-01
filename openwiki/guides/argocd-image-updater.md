---
type: runbook
title: "Argo CD Image Updater"
description: "Argo CD Image Updater for the homelab."
tags: [homelab, guides]
sources:
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-1cdf99cb4a2445c2beb7dd87
    resource: repo://clusters/homelab/apps/agentbox-foundation/local-path-application.yaml
  - id: openwiki-source-037a572fde66b6ff9ff5d273
    resource: repo://clusters/homelab/apps/agentbox-foundation/provisioner-reader.yaml
  - id: openwiki-source-60c2678a23538f32bd873cab
    resource: repo://clusters/homelab/apps/argocd-image-updater/agentbox-provisioner.yaml
  - id: openwiki-source-b365e20c986837a0fe855cc6
    resource: repo://clusters/homelab/apps/argocd-image-updater/promotion.py
  - id: openwiki-source-586287701f5fb195660044ae
    resource: repo://clusters/homelab/apps/bazarr/values.yaml
  - id: openwiki-source-69334fc3baea9e13c7cdaf21
    resource: repo://clusters/homelab/apps/prometheus/argocd-prometheusrules.yaml
  - id: openwiki-source-4e11a629721f65afcf8b2ee6
    resource: repo://clusters/homelab/apps/prowlarr/backup-cronjob.yaml
  - id: openwiki-source-19f143b9621f8f0455857166
    resource: repo://clusters/homelab/apps/prowlarr/kustomization.yaml
  - id: openwiki-source-65bb3eb5bf691d623e111cc4
    resource: repo://clusters/homelab/components/servarr-config-backup/kustomization.yaml
  - id: openwiki-source-ca369f54de8b861c5ed22bb3
    resource: repo://IaC/homelab/us-west-2/apps/affine/stack.hcl
  - id: openwiki-source-4fa9fe5ef958e7c5eeddafb1
    resource: repo://IaC/homelab/us-west-2/apps/deluge/stack.hcl
  - id: openwiki-source-e92c96f4bbaf34c13dc8939e
    resource: repo://IaC/homelab/us-west-2/apps/harbor-runtime/stack.hcl
  - id: openwiki-source-076f07059bdaafc176ca7b92
    resource: repo://IaC/homelab/us-west-2/apps/immich/stack.hcl
  - id: openwiki-source-08600e6429aff651b41d7bf1
    resource: repo://IaC/homelab/us-west-2/apps/maintainerr/stack.hcl
  - id: openwiki-source-81eb22463f7e995fa8bd3b58
    resource: repo://IaC/homelab/us-west-2/apps/mastodon/stack.hcl
  - id: openwiki-source-0c00f6db8dd49d62511a3f75
    resource: repo://IaC/homelab/us-west-2/apps/openclaw/stack.hcl
  - id: openwiki-source-8df2265491a3f90397184b9b
    resource: repo://IaC/homelab/us-west-2/apps/openwiki/stack.hcl
  - id: openwiki-source-5f22a4ce91ddcff5942b24e6
    resource: repo://IaC/homelab/us-west-2/apps/pinchflat/stack.hcl
  - id: openwiki-source-fab871e01e7dc0fd6eccdac7
    resource: repo://IaC/homelab/us-west-2/apps/pocket-id/stack.hcl
  - id: openwiki-source-70c38a9a956b63c7c378184b
    resource: repo://IaC/homelab/us-west-2/apps/public-tunnel/stack.hcl
  - id: openwiki-source-15c2f9890debd09f0fa081ee
    resource: repo://IaC/homelab/us-west-2/apps/seerr/stack.hcl
  - id: openwiki-source-27fad6074c5cf7e160adf7ba
    resource: repo://IaC/homelab/us-west-2/apps/shelfmark/stack.hcl
  - id: openwiki-source-73b3c077d4a4c0fc3502a973
    resource: repo://IaC/homelab/us-west-2/apps/syncstorage/stack.hcl
  - id: openwiki-source-f88e8ab2d40e4f7d4db4ac9a
    resource: repo://IaC/homelab/us-west-2/apps/uptime-kuma/stack.hcl
  - id: openwiki-source-c0298bf2a9abe434d64356e2
    resource: repo://IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf
generated: { by: "codex", at: "2026-12-31T04:36:47.635Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-01T00:45:15.565Z
---

# Argo CD Image Updater

The native ImageUpdater controller resolves an operator-selected mutable image
tag and writes its digest to the Application through Argo CD. It does not write
workload versions or hashes to Git. Git source branches remain ordinary
Application configuration; a Git branch is not an image tag.

The upstream Helm chart runs one controller replica in `argocd`. The controller
watches explicit `ImageUpdater` resources in that namespace. It checks each
registration every ten minutes to match Harbor's scheduled imports. Allow
one import and one check cycle plus transfer time after the
[seven-day wait](#seven-day-promotion). Check controller logs for tag-list failures even when
the registration reports Ready.
The [controller image](../../clusters/homelab/apps/argocd-image-updater/values.yaml)
uses the Quay proxy at its pinned digest. Before starting the controller,
verify that the [Quay reader](../../clusters/homelab/apps/argocd-image-updater/proxy-readers-externalsecrets.yaml)
has synced in `argocd`. Check the replacement Pod's image ID and pull events.
For rollback, restore the previous mirror repository at the same digest.

## Docker Hardened Images

Count distinct DHI channels by repository and tag across ImageUpdater
registrations. Shared PostgreSQL channels and the three External Secrets
components have multiple consumers. Include `proxy-dhi/`, `mirror/dhi.io/`
and `homelab/dhi/`. A paused registration does not promote a digest.

Keep monitoring targets tag-only where the chart joins the registry and
repository. The eight Harbor images use the same PostgreSQL backup check
on the private mirror and the DHI proxy. Proxy candidates also require
a successful scan of the Linux amd64 manifest and the seven-day wait.
Keep the signed Core build on its separate `stable` channel until the
replacement passes compatibility checks.

The bootstrap Helm release owns Argo CD, Dex and Redis. Its hosted pins
use the DHI proxy with the [recovery mirrors](../operations/harbor-oci.md#argo-cd-bootstrap-image).
Keep Renovate off channels owned by Image Updater.

## Cordium and Agentbox storage controllers

Agentbox shares Cordium’s stable release floor. Its manual-sync Application
can omit the image summary. The updater reads only the named Agentbox
Deployment in `agentbox-storage` and checks the single provisioner container
against the expected Harbor repository. Keep manual sync in place and
verify the pending image before syncing the child Application.

### Cordium

The Git-managed child Application uses a [native registration](../../clusters/homelab/platform/storage/cordium-image-updater.yaml)
in the parent storage kustomization. The parent respects overrides only for
`image.repository` and `image.tag` on this child. The stable release floor is
`v0.0.36`. The chart commit, helper image and storage settings stay in Git.
To roll back, remove the registration first, then clear both child parameters
to restore the pinned image from Helm values.

## Check the generated registration before planning

After changing an app's `stack.hcl` or switching revisions in a reused
checkout, run `terragrunt stack generate` in the app stack directory before
planning its generated `argocd` unit. For example, run the command from
`IaC/homelab/us-west-2/apps/policy-bot` and verify the updater mapping and
pause state in `argocd/terragrunt.values.hcl`. A stale generated unit can
propose deleting the updater. Stop on any unexpected delete or replacement.
A resume plan should update the existing registrations in place and preserve
the live Helm image parameter.

## Stable application channels

Immich remains paused on its Harbor proxy pins. Home Assistant
and Traefik retain their bootstrap digests until the first runtime override.
Follow publisher releases across majors. Hold automatic
sync before switching sources. Verify each resolved digest before resuming.

- [Bulldozer](https://github.com/palantir/bulldozer/blob/develop/.github/workflows/build.yml)
  publishes `latest` for version tags, including possible maintenance
  releases from an older major. Select the highest stable numeric version
  through [delayed promotion](#seven-day-promotion).
  Force discovery of the exact Kustomize target while replicas remain at
  zero. Keep the GitHub App and credential hold in place. Verify the
  Application override and Deployment template before starting replicas.
- [Apache DevLake](https://github.com/apache/devlake/blob/main/.github/workflows/build.yml)
  publishes `latest` for three-part release tags. Update only the `lake`
  sidecar across majors. Verify the collector and MySQL after the Recreate
  rollout. Their image pins remain independent.
- AFFiNE pins `proxy-ghcr/toeverything/affine:0.27.5` while updates are
  paused. PostgreSQL and Redis have separate Kustomize targets in the same
  [registration](../../IaC/homelab/us-west-2/apps/affine/stack.hcl).
  Verify the Harbor digest
  and restore PostgreSQL, blobs and configuration from the same checkpoint
  before enabling updates.
- [Immich](https://github.com/immich-app/immich/blob/main/.github/workflows/docker.yml)
  promotes the newest non-prerelease to `release`. The server, PostgreSQL
  and Valkey use separate Kustomize targets. The server and PostgreSQL
  require a successful scheduled
  `immich/immich-postgres-backup` within 30 hours. The dump check covers
  neither Valkey nor the media files. Keep updates paused until
  [library and database recovery](../runbooks/immich.md) is verified.
- [Home Assistant](https://github.com/home-assistant/core/blob/dev/.github/workflows/builder.yml)
  excludes beta and development builds from `stable`. The first override
  waits for [seven-day promotion](#seven-day-promotion). The chart’s
  `defaultContainerOptions.image` keeps the volume initializer and application
  on the same digest. The [tested whole-claim restore](../runbooks/home-assistant.md#encrypted-qnap-checkpoint)
  uses the operator’s GPG key. Keep the downloaded backup and emergency
  kit for the separate native restore path.
- [Sure](https://github.com/we-promise/sure/blob/main/.github/workflows/publish.yml)
  assigns `stable` to releases and uses `latest` for alpha builds. Keep the
  initializer and server on the same digest. Use the exact Kustomize repository
  for discovery while the server stays at zero replicas.
- [Traefik](https://github.com/docker-library/official-images/blob/master/library/traefik)
  follows the official `latest` tag. Verify the candidate on every eligible
  node before cutover because Harbor depends on this ingress. Check both
  replicas and the Harbor route after rollout.

The storage canary reader and writer follow the same
[Python Alpine](https://github.com/docker-library/official-images/blob/master/library/python)
release digest across majors. Check both hourly Jobs in `storage` after a
change. The provisioner Applications keep their own image versions.

For rollback, pause the registration and hold sync. Restore the previous
digest and any matching pre-migration data before resuming.

## Native write-back canary

The Helm chart renders a dedicated ServiceAccount and strict network policies
at bootstrap, but omits the Deployment until Image Updater writes a resolved
digest. Any non-empty `image.ref` must match the exact Docker Hub Harbor proxy
curl repository and a sha256 digest. A digest write-back therefore creates the
Deployment with a resolved image; a mutable or unrelated image fails rendering.
The `automation` ServiceAccount uses the project-scoped pull Secret. Verify the
ExternalSecret and a cold Harbor pull before changing the canary source or
allowing the Deployment to start. The root Kustomization derives the
ImageUpdater credential reference from the matching `argocd` ExternalSecret
target name, giving the reader Secret one name source. There is no mounted API
token and the sleeping workload has no allowed application connections,
including DNS.
Require Cilium policy verdicts before claiming network enforcement.

The canary remains a validation target, not proof by itself. Check the Pod's
ambient redirection annotation, its service account and the policy status. A
failed connection to a sleeping container proves nothing about ingress. Check a
listening target in the disposable network trial.

```sh
kubectl -n automation get pods -l app.kubernetes.io/name=image-updater-canary \
  -o jsonpath='{range .items[*]}{.metadata.annotations.ambient\.istio\.io/redirection}{" "}{.spec.serviceAccountName}{"\n"}{end}'
kubectl -n automation get authorizationpolicy image-updater-canary -o yaml
```

The exec probes share the container CPU quota. At 25m the canary hit its
quota in 663 of 698 measured periods and both probes exceeded their one-second
deadline. Allow 100m for bursts and five seconds per probe. Check the curl
binary and sleeping process every thirty seconds to limit exec overhead.
After rollout, require a Ready Pod with an unchanged restart count for at
least three liveness periods. Check Pod events and CPU throttling if the
controller reports success while the Deployment stays unready.

Verify the controller result, generated Application override and live image:

```sh
kubectl -n argocd get imageupdater image-updater-canary -o jsonpath='{.status}'
kubectl -n argocd get application image-updater-canary -o jsonpath='{.spec.source.helm.parameters}'
kubectl -n automation get pods -l app.kubernetes.io/name=image-updater-canary \
  -o custom-columns='READY:.status.containerStatuses[0].ready,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
```

Uptime Kuma monitors the declared controller Deployment in `argocd` using the
existing fresh Prometheus workload-health signals. This covers readiness and
observed generation, not registry access or successful image updates.

## Media update policy
Radarr, Sonarr, Prowlarr and Bazarr use the
[promotion adapter](../../clusters/homelab/apps/argocd-image-updater/promotion.py).
After seven days the adapter compares the installed digest with the candidate.
It checks digest-verified OCI manifests and image configuration labels through the GHCR proxy for Linux amd64 and arm64.
Both platforms must agree on a stable version. A newer release or rebuild
qualifies, including a new major. Equal and older versions stay blocked.

The controller reads only the named media Deployments and backup CronJobs
through the [media reader](../../clusters/homelab/apps/media-postgres/media-updater-reader.yaml).
Require a healthy, synced Application and ready Deployment. Bazarr can
update its template at zero replicas. Check config backups for Radarr,
Sonarr, Prowlarr and Bazarr, plus PostgreSQL backup and restore verification for
the three Servarr apps. Each required CronJob must be enabled and idle.
Its latest scheduled run must have succeeded within a 30-hour window
measured from the scheduled time. The PostgreSQL verifier must be
scheduled after the latest backup finished. A fresh dump therefore
holds updates until its verification succeeds. The adapter repeats
these checks before returning a pending digest. CronJob timestamps
establish ordering. Compare private backup IDs to prove which dump
was restored during a migration.

The [shared archive check](../../clusters/homelab/components/servarr-config-backup/kustomization.yaml)
compares the archived `config.xml` with the mounted file before publication.
The [Prowlarr backup](../../clusters/homelab/apps/prowlarr/backup-cronjob.yaml)
runs daily at 06:40 Pacific. For recovery, stop the writer and preserve
the current claim. Extract a verified archive from `local-backups/` on
`prowlarr-config-backups` into an empty configuration volume. Keep the
API key private. Restore the matching main and log databases from the
verified media PostgreSQL backup. Local SQLite files in the archive
are not the active databases. Before resuming upgrades, check the
PostgreSQL connection, indexers and Sonarr and Radarr integrations.

Each attempt records the last healthy digest and Deployment identity in
`/history/media-<app>-v1.json`. Only a failed sync with the same ready
Deployment UID, generation and previous image permits automatic write-back
of the previous digest. The adapter requires the original Application UID
and matching failed sync sources. It records quarantine before one conditional
write to the existing tag parameter. The [native comparison](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.5.1/pkg/argocd/update.go)
can skip a repair when the live digest already matches the recovery image.
The adapter checks the resource version, exact repository and failed digest.
A concurrent edit stops recovery. Check the override and the journal before
resuming even if the previous image is healthy.
A changed generation can mean a migration ran.
Degraded health, failed recovery or 30 minutes without convergence pauses
the channel. Check the promotion log and the app's ImageUpdatePaused alert
in Alertmanager, which routes to Discord. The adapter refreshes the alert
each poll. It expires after 30 minutes without a refresh.

For recovery, hold the registration and check the actual database schema,
config and image. Restore matching data if needed. After verifying the
healthy baseline, use a PR to select a new journal generation for that
app and exclude the failed release before resuming. Retain the old journal.
Bump the promotion revision Pod label whenever the adapter code changes.
Run `python3 -B -m unittest` in the updater directory before rollout.

## Radarr runtime updates

The [Radarr stack](../../IaC/homelab/us-west-2/apps/radarr/stack.hcl) tracks
[LinuxServer’s stable channel](https://docs.linuxserver.io/images/docker-radarr/)
through `proxy-ghcr/linuxserver/radarr:latest`.
The [chart values](../../clusters/homelab/apps/radarr/values.yaml) share the
Radarr digest between PostgreSQL setup and the app through controller defaults.
Directory preparation keeps its own pinned BusyBox image.
The [7.1.2.11103 upgrade](https://github.com/Stuhlmuller/homelab/pull/3386)
required a temporary mapping because Argo CD retained the previous Helm
override. After [reconciliation](https://github.com/Stuhlmuller/homelab/pull/3410),
the override and both containers matched the Git pin. Keep future automatic
releases on the shared controller default and verify both image references.

Before first sync, verify the latest Radarr config backup and media PostgreSQL
restore verification. Keep the verified bootstrap digest until the first
override. Check the ImageUpdater resource separately from Application
health. A successful sync can precede a failed registration apply. Verify
`controllers.radarr.defaultContainerOptions.image.tag` in the first Helm
source matches the resolved `latest@sha256:…` after a channel change.
Check both init exits, readiness on `/initialize.json` and
the running platform image ID. For rollback, pause updates and hold sync.
If migrations prevent downgrade, restore the matching config and Radarr
main and log databases before starting the previous image.

## Compass runtime updates

The [Compass stack](../../IaC/homelab/us-west-2/apps/compass/stack.hcl) follows
[Homepage’s documented release channel](https://gethomepage.dev/installation/docker/)
through `proxy-ghcr/gethomepage/homepage:latest`. The updater uses the GHCR
proxy reader in `argocd`. The dashboard uses its own pull Secret in `monitoring`.
Renovate excludes runtime images throughout the cluster tree.

The Helm chart omits the Deployment until `image.ref` contains a digest
from the exact repository. The updater uses `forceUpdate` to resolve the
first image even when Argo CD lists no running image. Verify cold and repeat
tagged responses, including the manifest digest header, and verify the
platform image with both readers. Keep the last working digest in private
rollout evidence.

### Kustomize-to-Helm handoff

Use a single-workload maintenance window. Review the scoped registration
plan and render. Keep the updater paused or defer enrollment until Argo CD
recognizes the intended Helm source and its stable channel is verified.
For an already enrolled Application, use the
[paused source handoff](#change-selectors-pause-and-edit-sources). Require
that the first updater write targets Helm only.

Before merging the renderer change, retain the current Deployment and the
hashed ConfigMap it consumes. Add `Prune=false` to each object's
`argocd.argoproj.io/sync-options` annotation, preserving other options.
Save the previous values privately. Test the object UID, resource version
and observed annotations in the patch, run a server dry run and verify the
live result. These two temporary exceptions keep the old service available
while the new chart waits for a digest.

In [Compass #2513](https://github.com/Stuhlmuller/homelab/pull/2513), the
first write left the same digest in `spec.sources[0].helm.parameters` and
`spec.sources[0].kustomize.images`. Argo CD reported
`multiple application sources defined`. If this recurs:

1. Pause competing writes and take a fresh Application readback. Verify its
   original UID, intended Helm renderer and enrolled channel. Compare the
   complete sources list with the reviewed registration and privately
   verified Harbor candidate. Proceed only if the sole Helm override is the
   intended `image.ref`, the stale Kustomize member contains only the single
   matching image override, and both resolve to that exact candidate.
2. Use a JSON Patch that tests the UID, current resource version and
   complete `spec.sources` list before removing only
   `/spec/sources/0/kustomize`. Run the patch as a server dry run first,
   then apply the guarded patch without forcing ownership. Stop and
   investigate any other settings, mismatched values or failed tests.
3. Verify Argo CD recognizes Helm, syncs the expected revision and uses the
   intended `image.ref`. Check readiness, the dashboard health endpoint and
   the running image ID against the verified index or its platform manifest.

```sh
kubectl -n argocd get imageupdater compass -o jsonpath='{.status}'
kubectl -n argocd get app compass -o jsonpath='{.spec.sources[0].helm.parameters}'
kubectl -n monitoring rollout status deployment/homepage
kubectl -n monitoring get pods -l app.kubernetes.io/name=homepage \
  -o custom-columns='IMAGE:.spec.containers[0].image,ID:.status.containerStatuses[0].imageID'
curl -fsS https://compass.stinkyboi.com/api/healthcheck
```

After the replacement is healthy at the expected digest and the old
ConfigMap has no live consumers, restore normal pruning with the same
annotation guards. Verify Argo CD prunes the obsolete ConfigMap, retains
the intended Deployment and keeps the dashboard healthy. Review the
follow-up Terragrunt plan for the single Compass unit. In #2513 the plan
proposed only restoration of the missing empty `ignoreTags` list. Apply
only the reviewed scoped correction, then require a no-change plan.
After a hard refresh and another updater cycle, verify the same Application,
a Helm-only override and the expected running image.

If validation fails, keep the prune protection and reconcile
`paused = true` before recovery. With Helm still intended, restore
`image.ref` to the last verified
`harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage@sha256:<previous-digest>`
through a scoped, guarded runtime patch. Keep the reference digest-only
for compatibility with the previous Kustomize source. If the renderer
itself fails, restore the previous registration and manifests through a
reviewed revert with pruning still protected. Verify the old service and
its config before restoring pruning and resuming updates.

## Deluge runtime updates

[LinuxServer](https://docs.linuxserver.io/images/docker-deluge/) publishes
stable Deluge releases, including majors, to `latest`. Track the release through the GHCR proxy
under `proxy-ghcr/linuxserver/deluge`. The chart's `defaultContainerOptions.image`
keeps the daemon, metrics and port configuration containers on one version.
BusyBox retains its pin. Gluetun follows stable three-part releases with a
`v` prefix, starting at `v3.41.3`. All three targets require
a successful scheduled `deluge-config-backup` followed by a successful
`deluge-config-restore-verification` scheduled after the backup finished.
Both must be current within 30 hours. Keep historical archives separate
from daily rotation. Check all three image IDs, VPN readiness, forwarded port and
daemon metrics. For rollback, hold sync and pause updates before restoring
the previous image and matching configuration.

## Cloudflared runtime updates

The [public-tunnel registration](../../IaC/homelab/us-west-2/apps/public-tunnel/stack.hcl)
gives the Docker Hub proxy `cloudflare/cloudflared:latest` channel to the
native digest updater. The chart rejects an unpinned or different image and
omits the connector Deployment until `image.ref` is supplied. Existing
ConfigMap, credential and network resources retain their names
and contents. The connector keeps two replicas and a zero-unavailability
rolling strategy.

At installation Argo CD creates the supporting resources. The updater
uses the scoped proxy reader and writes the digest to the live Helm
parameter `image.ref`. Automatic sync then rolls out the connector. Verify
the running image IDs, two Ready replicas and active sessions on each Pod
as described in the [connector runbook](../runbooks/public-tunnel.md#harbor-docker-hub-reader).
Check federation paths and both callback routes. Verify that a hard refresh
and registration plan preserve the connector override.

For recovery, hold automated sync and pause the updater. Record the existing
Application UID, resource version, complete sources and verified prior digest
privately. Protect the Deployment and ConfigMap with temporary `Prune=false`
annotations. Test their UIDs, resource versions and current annotations in a
server dry run before patching. Restore only the verified prior digest from
the same proxy repository in `spec.sources[0].helm.parameters` using a JSON
Patch that tests the UID, resource version and complete sources. A digest
without the tag is valid. Dry-run the exact patch, compare the render and
require only the expected connector change. Sync just that Deployment with
pruning disabled. If the chart cannot render, keep both protections and
revert the renderer through review. Confirm both connectors and all routes
before clearing holds. Resume the updater only after the channel is healthy.

## Media application channels

The Sonarr, Prowlarr, Seerr and Maintainerr stacks give Image Updater the
application image in app-template. All four track across majors. Use the
[GHCR proxy](../operations/harbor-oci.md) for Sonarr and
Prowlarr as well as Maintainerr. [Seerr](../runbooks/seerr.md)
tracks `preview-new-oidc` through Harbor’s Docker Hub proxy. Keep a verified
bootstrap digest until the first runtime override. Check the publisher before
changing a channel. [Sonarr](https://docs.linuxserver.io/images/docker-sonarr/)
and [Prowlarr](https://docs.linuxserver.io/images/docker-prowlarr/) distinguish
stable from development tags.
[Maintainerr](https://github.com/Maintainerr/Maintainerr/blob/main/.github/workflows/release_5_publish.yml)
publishes releases to `latest`. Sonarr and Prowlarr use
`defaultContainerOptions.image` for both XML setup and the application.
Maintainerr tracks `containers.app.image` and the BusyBox helper in
`initContainers.prepare-config.image`. Both wait for a successful scheduled
`media/maintainerr-config-backup`. Seerr also tracks a BusyBox helper.

Check the media PostgreSQL restore verification for Sonarr and Prowlarr,
plus current configuration backups. Hold automatic sync during the first
write. Verify the first Helm source has the expected repository and
`latest@sha256:…` before resuming. Check init exits, running image IDs and
readiness. Keep zero-replica deployments scaled down and check their Pod
templates instead. To recover, pause updates, hold sync and restore the
previous image. Restore matching data before restart if migrations prevent
a downgrade.

## AdGuard runtime updates

AdGuard follows the Docker Hub proxy's stable channel with Kustomize digest
write-back. Install the exact-repository admission guard before releasing
sync. See [AdGuard image updates](../runbooks/tailnet-ingress.md#adguard-image-updates)
for the first rollout, isolated recovery and rollback.

## Bazarr runtime updates

Follow the GHCR proxy’s `latest` tag for [Bazarr](https://docs.linuxserver.io/images/docker-bazarr/).
The configuration init and application share the default container image.
BusyBox setup and companion jobs retain separate pins. Verify the backup
before upgrading. For rollback, pause write-back and hold sync before
restoring the previous image and matching pre-migration data.

## OpenWiki runtime updates

The [viewer stack](../../IaC/homelab/us-west-2/apps/openwiki/stack.hcl)
tracks the NGINX `stable` channel through Harbor's Docker Hub proxy.
Only Image Updater writes the digest into the Application's first source.
The shared module leaves Kustomize images under runtime ownership.
The [admission policy](../../clusters/homelab/platform/image-policy/openwiki.yaml)
requires the exact NGINX repository and an immutable digest on the viewer
Deployment. Keep the namespace's existing Harbor-only Pod binding.

1. Save the current digest, Application specs and connector response hashes.
   Hold viewer and image-policy sync before merge. Preserve public DNS as
   unpublished. Inspect both diffs and keep pruning off.
2. Sync only the admission policy followed by its binding. Confirm server
   dry runs reject the bare channel and accept the working digest. Restore
   the image-policy sync settings. Apply only the signed OpenWiki unit.
   A missing override must fail admission and leave the previous Pod in place.
3. Check the updater's proxy lookup and the Application override. Verify
   the rendered image before releasing the viewer. Require a Ready rollout,
   a matching platform image and successful reads of `/` and `/graph.json`
   through the authenticated private gateway.
   Verify the override survives refresh and another targeted plan.
4. On failure hold sync, pause this enrollment, restore the saved immutable
   image override and verify the same routes. Revert via protected delivery.
   Retain admission checks and the saved override until the corrected
   runtime owner has reconciled. Keep resolved versions out of the overlay.

## Uptime Kuma runtime updates

The [registration](../../IaC/homelab/us-west-2/apps/uptime-kuma/stack.hcl)
tracks `proxy-dhi/uptime-kuma:2-debian13` through Harbor. This channel
stays on major version 2. Check the [backup hold](#application-backup-hold)
before diagnosing missing updates.

The chart's `controllers.uptime-kuma.defaultContainerOptions.image` updates
both init containers, the server and its reconciler together. The existing
digest bootstraps the Deployment. Backup and restore Jobs stay separately
pinned. Verify an isolated restore and native login before rollout. Check
that all four rendered images match, both init containers complete, the
server is ready and monitor reconciliation succeeds. To roll back, hold sync,
pause updates and restore the previous image and compatible database.

## Ebook application updates

Shelfmark Lite tracks stable versioned releases
through the Harbor GHCR proxy and the [seven-day promotion window](#seven-day-promotion).
Shelfmark uses one Kustomize image override so its app and helper containers
advance to the same digest. The Shelfmark backup CronJob template shares
Shelfmark's override. The declared bootstrap digests remain available until
Image Updater promotes a release.

Check that the `shelfmark` ImageUpdater resource in
`argocd` reports one application and one managed image. After a
promotion, compare the Application's Kustomize image override with the
running pods' image IDs and the Shelfmark backup template. All should use
`harbor.stinkyboi.com/proxy-ghcr/` and the expected digest for their app.
To pause promotion, set `paused = true` in the app's Terragrunt stack and
deliver it through the normal apply workflow.

## Enroll a workload

Use the [workload image defaults](image-automation.md#workload-images) when
adding or changing an image. Enrollment is declared per image in the app's
Terragrunt stack so each renderer and release channel has an explicit owner.

For maintained source coverage, use the existing inventory helper with the
installed Renovate package matching the version declared in its CronJob
(use the [isolated native test setup](renovate.md#nix-and-oci-helm-update-ownership)):

This diagnostic resolves the existing native enrollment policy and evaluates
the repository's actual Renovate managers, file matching and package rules.
It calls only the exported pure runner policy, never its credential-loading
callback. No Secrets, private acceptance caches, live state or registries are
read. It reports each maintained Harbor image slot, including init containers,
jobs and suspended templates, as `declared-automatic`, `dry-run`, `held`,
`review-only`, `unowned`, `unestablished` or `ambiguous`. Renovate must extract
the exact source slot: an in-memory scalar probe must change only that existing
native dependency's identity. Shared Helm values aliases can instead use a
native update round trip: the resolved image at that exact slot must change to
the probe version and re-extract successfully. Native update scratch files stay
in a temporary directory and are removed. A file/repository match alone never
covers an image variable or custom bundle field. Unsupported aliases and
embedded values stay unestablished, with no claimed owner.
Runtime enrollment is limited to its declared Helm parent
field or standard Kustomize container target. Multiple extraction managers still
count as one Renovate owner.

For a direct local Kustomize resource, a tag-only `images` override can own its
effective output. The report runs `kubectl kustomize` on a temporary copy of the
declared local resources, components and ConfigMap files. It requires changing
the bootstrap slot to leave its rendered image unchanged, then changing the
canonical override to change that exact rendered resource and container. Proven
bootstrap Renovate writers appear under `ineffective_writers`; the effective
owner names its override source and slot. Native runtime Image Updater claims
remain competing candidates because source rendering cannot prove runtime
overrides ineffective. Multiple proven build contexts remain ambiguous.
Unavailable tools, remote resources, Helm generation, secret generators,
unsupported graphs and digest overrides establish no override proof. This is
local rendering only; no Kubernetes context or API request is used.

Kustomize `images` entries retain the effective `newName` or original `name`
with `newTag` and/or `digest`; a separate digest takes precedence over a tag.
Native Renovate rejects separate `newTag` plus `digest`, so that shape never
establishes its owner. Only complete references whose parsed registry equals
`harbor.stinkyboi.com` enter the report; host lookalikes and Harbor text inside
another registry's path do not. Unrendered Helm expressions require renders.

The #2617 inventory fix against source baseline `fc669ac7207d` reports **213**
unique maintained slots: **2 declared automatic, 152 dry-run, 42 held,
6 unestablished and 11 unowned**, with no competing owners. Both staged Deluge
active-active Kustomize overrides are included in the dry-run count. This is
a source snapshot, including staged files; rerun the command for current counts.

Write-enabled Renovate is `declared-automatic` only when the matching native
dependency resolves `automerge: true`. Resolved `false` is `review-only`;
missing, conflicting or non-boolean evidence is `unestablished`. A full dry run
remains `dry-run` even when automerge resolves true. The report separates a
missing/competing owner from the absence of an enabled automatic writer.

The scope includes staged source files; source membership is not proof of
active Application membership. Chart defaults absent from maintained files
still require the rendered inventory below. Standalone native updaters outside
shared-unit enrollment and hosted writers are not established by this report.
Publication receipts and custom image/bundle matches never prove automatic
latest-stable adoption or paired-release safety. The explicit release-adoption
gap remains open until that publisher/consumer path has independent evidence.
Keep reports outside Git; they include public source identities and image refs.

Before preparing enrollment, compare the Application's normal combined render
(including chart hooks and companion manifests) with its resolved ownership
inputs. The existing inventory helper has a diagnostic mode:

Repeat `--render` for additional parts of that same Application. This mode uses
only the supplied renders and validates current shared-unit ownership inputs
through the normal policy checker. It does not enumerate the fleet or retrieve
live state. Keep generated reports outside Git. The output includes object and
container identifiers, image references, matching native updater aliases and
storage source types. It omits Secret data, environment values and volume paths.

`candidate-only` means the repository matches a declared native mapping for
that Application. It does **not** prove that the mapping's Helm/Kustomize field
owns this rendered slot. Multiple matches are ambiguous. `not-established`
does not assign the image to Renovate or another writer. Review the exact source
field and the existing ownership exclusion before changing either owner.
Standalone ImageUpdater resources outside shared-unit Application inputs are
outside this mode's scope.

Review claims, claim templates, host paths, NFS and other volume sources.
Check `emptyDir` separately for session data or queued work lost on restart. An empty storage list does not prove statelessness.
The report marks backup/restore gating as unestablished: renders and ownership
inputs cannot prove recent backups, isolated restore integrity, channel stability
or major-version compatibility. Obtain those component-specific prerequisites
before enabling stateful updates. This report neither enforces a promotion gate
nor authorizes enrollment. Dynamic operator images and render completeness still
require their existing inventory checks.

Use the shared `argocd-app` Terragrunt unit and add `image_update` to its stack
values. This example uses placeholders, not a recommended channel:

```hcl
image_update = {
  paused = false
  images = [{
    alias        = "app"
    image_name   = "harbor.stinkyboi.com/PROJECT/IMAGE:OPERATOR_TAG"
    source_paths = ["clusters/homelab/apps/APP/values.yaml"]
    helm         = { name = "image.repository", tag = "image.tag" }
  }]
}
```

Images from the Docker Hub, GHCR, and Quay Harbor proxy projects must set
`use_proxy_reader = true`. The shared module accepts it only for valid tagged
OCI repositories in those three exact projects. It derives the local Secret
name as `harbor-<project>-pull` in the controller's `argocd` namespace. Image
Updater cannot reference a workload namespace pull Secret. This flag selects
the project-matched Secret. The corresponding ExternalSecret and
project-scoped pull-only Harbor robot must be Ready before enrollment. The
Image Updater Application provisions all three controller Secrets; this does
not enroll a workload. The module emits the upstream v1.3.0
`commonUpdateSettings.pullSecret` field. Keep `updateStrategy: digest`
alongside each reader. Otherwise the API defaults that settings block to
`semver` and overrides the strategy on the parent.

When switching to a public mirror, check the live image entry after apply.
Removing the reader can leave a defaulted `commonUpdateSettings` block
with `updateStrategy: semver`. Compare the image entry with the checked
plan. For an image that inherits digest tracking, remove only the obsolete
block after a server dry run with a precondition on the current spec.
Verify the new generation and digest before resuming sync.

The updater Application owns three ExternalSecrets in `argocd`, each reading
one approved SSM parameter and creating the matching
`harbor-<project>-pull` Docker config Secret. The pinned chart's namespaced
Role grants its controller service account `get`, `list`, and `watch` on
Secrets in `argocd`; it does not need access to workload-namespace Secrets.
These controller credentials are separate from `monitoring/homepage-harbor-pull`,
which kubelet uses for Homepage's GHCR image pull. Neither ExternalSecret
enrolls a workload. Advance its `homelab.stuhlmuller.dev/generated-secret-revision`
annotation after changing the corresponding SSM value so `OnChange` refreshes
the target Secret.

The updater Application also stages a separate Docker Hub proxy pull Secret in
`automation` for the curl canary, using the same approved pull-only robot
parameter. Its ExternalSecret sync wave materializes the kubelet credential
before the canary ApplicationSet. Verify a cold Harbor pull with that Secret
before changing the canary source or enabling its Deployment.

For a signed image in the Harbor `homelab` project, use
`harbor.stinkyboi.com/homelab/REPOSITORY:stable` without `use_proxy_reader`.
The module selects `argocd/harbor-homelab-pull` and requires native Cosign
verification using `cosign.pub` in `argocd/harbor-image-verifier`.
Only enroll a repository whose publisher advances this channel after a
verified full pull and signature check. Require the [public key
bootstrap](repo-rules.md#harbor-image-verification-key) and a Ready reader
before enrollment. Neither prerequisite starts an update.

```sh
kubectl -n argocd wait externalsecret/harbor-homelab-pull --for=condition=Ready --timeout=120s
```

Verify a signed update by comparing the private publisher receipt with the
Application override and the running image ID. Repeat after an unrelated
Application reconciliation. On verification failure pause the enrollment,
keep the last verified override and check the publisher and public key.
Remove the reader only after all enrolled consumers have been retired.

Harbor uses signed updates and automatic sync for `core`. Its
[Deployment admission rule](../../clusters/homelab/platform/image-policy/harbor-core.yaml)
rejects a bare channel if the runtime overrides disappear. Install and verify
that rule first. For installation or recovery hold sync, pause the updater
and follow the [first signed Core rollout](repo-rules.md#first-signed-core-rollout).

Compare `ImageUpdater/harbor` status with the latest protected receipt in
private. Require the observed generation to match, one matched Application,
a Ready condition and a `recentUpdates` entry for `core` at the new digest.
Check that `core.image.repository` still names the Core repository and
`core.image.tag` contains `stable@sha256:<verified-digest>`. Require the live
Core image ID to match and the next registration plan to show no changes.
If verification fails, hold sync, pause the updater and recover the previous
verified pair. Before restoring sync, check the rendered Core diff and confirm
that the admission rule still rejects a bare tag.

For a chart with one combined image field use `helm = { spec = "image" }`.
If no Pod reports the image, opt into [native discovery](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/)
with `force_update = true` on that image. Use a public Harbor mirror or an
approved proxy reader. Helm accepts one spec or a repository/tag pair.
Kustomize requires the exact repository in `kustomize = { name = "ORIGINAL_IMAGE_NAME" }`.
This setting leaves replicas, sync holds, paused tags and the seven-day
promotion window unchanged.
Set the same mutable tag in the referenced workload file. Each source path must
contain exactly one occurrence of the selected repository with that tag; multiple
occurrences of the same package in one file are rejected. Paths must belong to
the Application source or its referenced values file. Existing Harbor publication
and provenance policy still applies; this does not create a new mirror channel.

The Application must have one Helm or Kustomize renderer at `spec.source` or
`spec.sources[0]`. Additional sources may supply references. The shared module
also accepts the Helm-first layout used by Harbor. Order the chart, the
[values-only reference](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository)
and the companion manifest source. Set only `repoURL`, `targetRevision` and
`ref` on the values source. The last two sources must use the same repository
and revision. Enrollment covers only chart-listed values files under the
companion path. Image Updater v1.3.0 selects the first supported renderer,
so this layout delegates `spec.sources[0].helm.parameters`.

Keep the Application's `helm.parameters` or `kustomize.images` collection
**absent** from Git, including empty arrays. Put ordinary chart settings in
values files. Existing configured override arrays must be removed through
reviewed reconciliation before enrollment.

[Renovate](../../renovate.json) disables Kubernetes and Helm values extraction
and excludes Docker dependencies under `clusters/**` across managers.
Enrollment needs no per-image exception. Unenrolled images stay at their
declared bootstrap versions until enrolled or changed through review.
Check the live Application override after sync. Git owns the selector and
Image Updater owns the resolved digest.

## Change selectors, pause and edit sources

Change both the workload bootstrap tag and `image_update.images[].image_name`
together. Do not commit the resolved digest. Set `paused = true` and let that
change reconcile to pause the native CR. Metadata and destination edits retain
ordinary Terraform ownership.

The shared module retains the `kubernetes_manifest.this` address. During
enrollment, provider `computed_fields` preserve runtime overrides and
`force_conflicts = false` protects the updater's field ownership. Other
Application fields remain managed. Kubernetes treats multi-source arrays
atomically, so concurrent source edits can require the declared handoff below.

1. Reconcile `image_update.paused = true` before editing the source.
2. Move the same mapping to `image_update_handoff` with `paused = true`, removing
   `image_update`. Keep override collections absent and make the intended source
   edit. Removing enrollment restores forced ownership for source edits and
   deletes the updater CR. The Application retains the current runtime digest.
   Keep the workload tag unchanged unless
   intentionally changing that selector. Handoff metadata keeps policy ownership.
3. Restore `image_update`, remove `image_update_handoff`, and reconcile before
   resuming. Reenrollment preserves the current digest. No hash is copied to code.

The saved-plan registration guard permits updater deletion only when both the
configured and refreshed observed CR are paused and the same plan retains the
same Application. Existing-only registration may create the native updater CR
beside a retained Application, but cannot create a new Application. Unknown state,
identity mismatches, replacements and proof borrowed from another unit fail before
apply. The actual-provider regression exercises this guard on both removal plans
and the reenrollment plan; it does not prove live controller reconciliation.

For a three-source chart, keep the values reference directory limited to
its placeholder include. The module leaves Jsonnet defaults and the primary
chart's image parameters computed during enrollment. Kubernetes compares the
source list atomically. Adding an empty Jsonnet object can conflict with a
different field manager even when the chart is unchanged. See the
[cert-manager apply](https://github.com/Stuhlmuller/homelab/actions/runs/51921687745).
Check the actual source list before handoff and preserve the existing
directory shape. Keep conflict forcing disabled for enrolled Applications.

The two inputs are mutually exclusive. The handoff is only supported after the
runtime collections were absent throughout enrolled desired configuration.

### Reconcile a reviewed chart repository change

Kubernetes may report a field conflict on `spec.sources` when Image
Updater wrote the current digest. First verify a checked, encrypted plan
that retains the same Application and updater. Use this procedure only
when the sole desired change is the repository URL for a byte-identical
chart. Confirm the saved package hash, chart version, sources, values,
override parameters and running digest. Keep the full handoff above for
selector or mapping changes.

1. Record the Application and updater UIDs, resource versions, specs and
   latest successful operation privately. Temporarily pause that updater
   with its native `ignoreTags: ["*"]` setting. Verify a later successful
   controller check. Disable automatic sync for that Application. Confirm
   there is no operation and no changed or prunable resource.
2. Use a JSON Patch with tests for the Application UID, resource version
   and complete spec. Replace only the reviewed source's `repoURL`. Use
   server dry run first and verify that all parameters survive. Stop on
   drift. Keep force disabled. Hard refresh and require an identical live
   resource comparison. If comparison fails, restore only the prior URL
   under the same guards while the holds remain in place.
3. Restore the original sync and updater settings. Confirm a new successful
   update check and matching running digest. Replan from reviewed main,
   validate the encrypted plan and reconcile the registration. A second
   plan must show no changes or drift. Verify the current source with a
   non-pruning, resource-scoped sync and repeat service checks.

## Remove ownership or recover

Permanent removal is different from temporary handoff: pause and reconcile,
remove both ownership inputs, explicitly clear or replace the override collection
through the shared module, and pin the desired bootstrap image in Git.
Renovate remains excluded. Omission alone preserves runtime data
and therefore is not permanent removal. Review the resulting plan for no
Application replacement. Recreation uses the declared bootstrap selector until
the controller resolves it again; observe that reconciliation before declaring
recovery complete.

The real provider regression uses a local API fixture to inspect refresh, plan,
apply payloads and conflict propagation. It is not evidence of live Kubernetes
managed-field behavior or successful controller reconciliation. Runtime acceptance
requires publishing two digests behind an operator-selected tag, observing the
second, and confirming an unrelated normal apply preserves it.

## Disposable BusyBox canary

Follow the [staged isolation runbook](../runbooks/image-automation.md)
before activating the canary. Require the successful alias and digest receipt
before scaling to one replica and unpausing enrollment through a protected
change. Once the baseline runs, advance the inventory to B
through a separate reviewed change, publish on current `main`, then verify the
same selector, new Application and running image digests, and retention after
a targeted unrelated Application metadata apply.

## Protected delivery and validation

Deliver configuration changes through ordinary protected pull requests. The
legacy Git proposal workflow has been removed. The offline CI suite still checks
native HCL, image ownership policy, and the legacy catalog.

The [validation quickstart](../runbooks/feature-validation/mutable-image-digests-validation.md)
contains the manual isolated provider test and pinned Helm chart render.

## Seven-day promotion

[Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/)
tracks a moving digest. [Harbor](https://goharbor.io/docs/main/administration/configure-proxy-cache/)
serves the current tag on a cache miss. Neither maintains an eligibility queue.
[Kargo soak time](https://docs.kargo.io/user-guide/how-to-guides/verification)
requires a separate upstream Stage and measures deployed time. The
[DevGuard OCI proxy](https://docs.devguard.org/how-to-guides/dependency-proxy/setup-proxy/setup-oci-proxy/)
does not support minimum release age for images. A loopback registry adapter
uses the upstream [registry configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/)
to keep existing pull identities, verification and Application write-back.

The controller's private registry view records the first verified Harbor
manifest for each change of a registered tag. Each poll exposes the newest
observation at least 168 hours old, even while later digests wait. The
controller reads that exact digest from Harbor. During initial warm-up the
tag list is empty and existing overrides stay in place. Direct pulls and
Git changes are outside this policy. Paused registrations remain paused.

### Stable releases without a publisher channel

For publishers with stable three-part version tags and an unsafe moving
tag, use the adapter-only selector `stable-semver-1.2.3` or
`stable-semver-v1.2.3` in the ImageUpdater. Set the suffix to the verified
bootstrap version. Keep the real version and digest in the workload.
The selector exists only on the loopback registry. The controller writes
it with a digest and Kubernetes pulls that digest from Harbor. Never use
the selector alone in a workload.

[Native semver and digest strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/)
are mutually exclusive. The adapter orders only canonical numeric triples
matching the selected prefix, excluding previews, builds and variants.
It verifies the highest release manifest and any numeric installed pin
through Harbor. A missing installed tag must still resolve directly to
the installed digest. A partial list, lower maximum, unknown override
digest or missing live image blocks promotion. An exact Kustomize target
with explicit force update may have an empty image summary at zero
replicas. Verify its template pin against the selector floor before activation.

SyncStorage tracks stable server and Restic releases independently. Between
backups, Argo CD can list the server without listing Restic. The promotion
service reads the scheduled CronJob and requires a single regular container
named `backup` with the expected Restic repository before promoting Restic.

Use an exact Application name, a Helm repository and tag mapping or an
exact Kustomize image name. The seven-day wait applies to each newly
selected release. History retains the release as a third field so live
and pending override digests remain identifiable. After history loss,
pause affected registrations and restore the history or reconcile to
verified numeric pins before starting another full wait. Before rolling
back the adapter, pause these registrations and restore their numeric
pins. Confirm ordinary digest channels continue polling.

### Application backup hold

Grafana tracks stable releases across majors. Pin the Harbor index in
the chart values. A platform-specific digest can run the same binary
but fails the adapter's comparison with the release tag.

If an eligible application image stays hidden, check its backup CronJob.
Grafana uses `monitoring/grafana-backup`, Uptime Kuma uses
`monitoring/uptime-kuma-backup` and Seerr uses `media/seerr-backup`.
[Pocket ID](../runbooks/pocket-id.md#backup-and-recovery) uses
`pocket-id/pocket-id-postgres-backup` for issuer upgrades.
[n8n](../architecture/storage-and-state.md#n8n-postgresql-18-migration)
uses `automation/n8n-postgres-backup`.
SyncStorage requires a successful scheduled `automation/syncstorage-postgres-backup`
within 30 hours for its server, Restic client, CloudNativePG tools and hardened
PostgreSQL database. The updater can read only that CronJob through the
SyncStorage backup reader. For a shared CloudNativePG
client tag, Image Updater checks each active consumer’s backup before promotion.
The supported jobs include n8n, Pocket ID, `harbor/harbor-postgres-backup` and the LiteLLM restore check below. When media uses the tag, its restore verification must follow its latest backup.
LiteLLM waits for the [database restore check](../../clusters/homelab/apps/litellm/database/backup/backup.yaml)
in `ai/litellm-postgres-backup`. A successful dump alone cannot release the image.
Langfuse web, worker, ClickHouse, pgvector (Docker Hub and DHI) and Valkey wait for the
[scheduled three-store restore](storage-nfs.md) in `langfuse/langfuse-backup`.
Before enabling another pgvector or Valkey consumer, register its own
recovery requirement. An unknown active consumer holds that tag.
Mastodon web, Sidekiq, streaming, the migration and owner hooks, and
PostgreSQL (Docker Hub and DHI 18-debian13) wait for `mastodon-backup` and
a successful `mastodon-restore-verification` started after that backup finished.
The [Mastodon stack](../../IaC/homelab/us-west-2/apps/mastodon/stack.hcl)
uses a single release for both application repositories. Forced discovery
covers the scaled-down Deployments and Sync hooks. Keep the bootstrap pins
until recovery checks pass. Before manual sync, verify both overrides match
the reviewed release, check both scans and review the database hooks.
[Mastodon 5](https://github.com/mastodon/mastodon/releases/tag/v5.0.0)
requires a separate database migration.
The DHI PostgreSQL 18 tag also checks each active Harbor, LiteLLM, n8n, SyncStorage and Pocket ID database backup and the media database backup and restore verification when active.
These checks exclude [Redis queues](storage-nfs.md#mastodon-redis-recovery).
OpenClaw follows stable numeric releases from `2026.11.4` onward.
The shared Python channel for OpenClaw, Harbor runtime and Pinchflat
is `3-alpine`. Harbor runtime and Pocket ID track PostgreSQL `18-bookworm`.
Mastodon tracks Redis `7-alpine`. Keep database major upgrades separate.
OpenClaw runtime, Nix and Python images require `ai/openclaw-runtime-backup`.
This covers the online SQLite copies. A Python tag shared with Harbor
also waits for Harbor's database backup. AdGuard, DevLake, Image Updater
and the storage canary add no separate backup requirement for Python.
Harbor Core and the eight Harbor DHI images depend on
`harbor/harbor-postgres-backup`. This check covers registry metadata.
Verify blob recovery separately before a registry migration.
The latest scheduled run must have succeeded within 30 hours. A suspended
or active job also holds promotion. Grant the updater read access only to
the named recovery jobs. Check the [archive recovery procedure](../workloads/inventory.md)
before reverting an image after a database migration.

For PostgreSQL, BusyBox and curl, check every active registration using
the requested tag. A shared tag waits for all its consumers. The
[native tag filters](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/)
cannot check CronJob results, so the existing registry adapter checks
helper images too. Grafana's curl and Uptime Kuma's BusyBox require their
application archives. The media BusyBox tag requires Seerr's archive and
each active media consumer's config backup, plus verified database recovery
for PostgreSQL clients. The curl canary uses a separate tag.
When registered, Freqtrade and its BusyBox helper require a successful
scheduled `automation/freqtrade-backup` within 30 hours. A manual restore
test leaves the scheduled backup requirement in place.
When registered, Pinchflat and its Python helper require a successful
scheduled `media/pinchflat-database-backup` within 30 hours. This checks
the SQLite snapshot only. Keep the [full config archive](../workloads/inventory.md#pinchflat-storage-and-recovery)
for offline recovery.
Shelfmark promotion requires a successful scheduled
`media/shelfmark-database-backup` within 30 hours. A suspended schedule
blocks promotion even if the previous backup is fresh.
The media database requires its scheduled restore after its latest dump.
n8n and Pocket ID each require their own successful restore. A missing or
unknown consumer blocks that tag. Keep the database major migration
and rollback procedure separate from digest updates.

### Diagnose an empty tag list

The promotion adapter reports each active application's image alias to
Prometheus. During warm-up its progress timestamp is the first observation
plus seven days. After that, a verified tag manifest read advances the
timestamp. A missing history file reports zero. `ImageUpdaterSkipped` fires
when progress is over 30 minutes old for another 10 minutes. A registry
channel shared by several applications shares its read timestamp. Check
individual overrides separately to verify write-back. Paused channels and
zero-managed registrations without forced discovery are excluded.
`ImageUpdaterPromotionMetricsMissing` covers a 15-minute loss of all series.

Check the registration's observed generation and last check time first.
`Ready=True` alone can describe a paused registration or an Application
with zero matching images. Check `ignoreTags` at registration and image
level and compare `status.imagesManaged` with the live Application images.
Count the **intersection** of matching images and unpaused channels. The
two exclusion groups overlap. On December 21, 32 Ready registrations
included seven paused and six with zero images, with three in both groups.
That left 22 distinct active channels.

For a matching digest channel, use the
[adapter's history key](../../clusters/homelab/apps/argocd-image-updater/promotion.py).
Hash the exact UTF-8 path `/v2/<repository>/manifests/<tag>` with SHA-256,
excluding the hostname and trailing newline. In the `promotion` container,
check `/history/<lowercase hex hash>` read-only. For ordinary channels the first retained pair
contains the observation time in Unix seconds and the digest. Add 604800
seconds to the timestamp to check eligibility. A missing record after
a successful poll needs investigation even during warm-up. After eligibility,
verify the Application override, running image ID and service recovery
before counting an upgrade as successful.

Check the controller Pod's `promotion` container logs for history entries
and successful tag requests. A missing or mismatched eligible manifest
blocks that update. Check upstream availability and Harbor retention before
retrying. Proxy projects must retain superseded digests through the wait.
A new private project needs an updater-only Docker auth entry for
`127.0.0.1:5080` alongside the Harbor entry in its Argo CD pull Secret.
The controller exchanges credentials directly with Harbor over HTTPS.
Check the controller's cycle results for skipped images and credential
errors even when the registration reports Ready. Confirm an observation
for each new channel in the promotion history before starting its wait.

Keep the single replica and Recreate strategy. The retained
`image-promotion-history` PVC contains disposable timing data. If lost,
start with an empty claim and wait seven days again. Never backdate entries.
Restart the Pod after adapter code changes. To stop promotions, pause the
affected registrations before reverting the registry settings. Removing
the adapter alone would resume immediate updates.

The PostgreSQL promotion gate checks the Harbor backup for `harbor-runtime` and the LiteLLM restore check for `litellm-postgres`. A stale backup blocks every consumer of the same tag.
