---
type: runbook
title: "Operate Renovate"
description: "Operate Renovate for the homelab."
tags: [homelab, guides]
---

# Operate Renovate

The hourly runner and both rendered acceptance CronJobs use Harbor’s public
`mirror/renovatebot/renovate` repository. Standalone fixtures retain their GHCR proxy pins.
The report and proof jobs must agree on that exact image reference.

The [Renovate Application](../../IaC/homelab/us-west-2/apps/renovate/stack.hcl)
runs in the `automation` namespace. The [CronJob](../../clusters/homelab/apps/renovate/cronjob.yaml)
starts hourly in UTC, forbids overlap, allows a start up to 15 minutes late,
and caps each Job at 40 minutes. The [global config](../../clusters/homelab/apps/renovate/config.js)
currently runs full dry runs. The legacy [companion workflow](https://github.com/Stuhlmuller/renovate/actions/workflows/renovate.yml)
is still configured to write. Track activation and verification in the
[migration plan](../exec-plans/active/renovate-in-cluster.md).

Renovate discovers eligible owned repositories, including owned forks and
repositories without a local configuration. It skips archived repositories
and leaves onboarding disabled. The global presets and per-repository
overrides govern proposals and auto-merge through each repository's rules.
Homelab discovery covers authored Helm pins, SHA-pinned Actions, and the
reviewed Nix toolchain inputs. The Pod reaches Harbor through its registry-only
Traefik route.

## Docker Hardened Image pins

The separate `renovate-dhi` CronJob checks Harbor at minute 42 each hour.
It requests a GitHub App token for homelab only. Its
[repository configuration](../../clusters/homelab/apps/renovate/dhi.json) limits updates
to DHI digests and uses a separate `renovate-dhi/` branch prefix. Pull
requests use GitHub auto-merge subject to branch protection. The general
runner stays in dry-run mode.

Match each channel in Harbor’s `DHI_CHANNELS` to one pin in the included
files. When promoting a staged image, move its reference from
[dhi-candidates.txt](../../clusters/homelab/apps/harbor/dhi-candidates.txt)
to its workload and include that file in the DHI configuration. Give each pin one writer.
Argo CD Image Updater owns the Uptime Kuma app image through the seven-day
promotion queue. Renovate excludes that package and updates its BusyBox init image. To stop new DHI proposals, suspend
only `renovate-dhi` and check outstanding pull requests for auto-merge.

## Runner image updates

[Image Updater](argocd-image-updater.md) follows the Renovate GHCR
`latest` release digest across majors. Harbor imports only this tag so Image
Updater can list it within the registry timeout. Kustomize updates the runner and
both rendered acceptance CronJobs together. Keep their suspension settings
and the runner’s full dry run unchanged. Standalone test manifests retain
their own pins. Check the next scheduled run for successful cache startup,
configuration validation and completion. To recover, pause updates and
restore the last working digest before the next scheduled run.

## Nix and OCI Helm update ownership

Renovate remains the version owner for Nix and the authored HCL Helm chart
references. Their scoped `pinDigests: false` rules prevent image-style digest
insertion into formats that cannot round-trip it. They do not disable updates.
Native Nix lock-file maintenance still updates `flake.lock` through Nix,
retaining its immutable revision and NAR hash and the existing reviewed
toolchain gate. It follows the declared channel; changing channels is separate
from refreshing that lock.

The HCL custom manager tracks OCI Helm release versions through the Docker
datasource. Those `targetRevision` values remain chart versions. Existing
chart archive checksums, provenance, publication and consumer gates still
apply; these rules neither rewrite a chart to an unverified digest nor waive
its artifact checks. Workload images and GitHub Actions retain digest pinning.

Resolve the runner version from its pinned digest before testing. In the AdGuard Deployment, only the DNS image belongs to Argo CD
Image Updater. Keep the Python init image eligible for Renovate in the same
file. The [OpenWiki viewer](argocd-image-updater.md#openwiki-runtime-updates)
excludes NGINX only in that Deployment. The native test also checks the
same image remains eligible in another workload.

For manager/config changes, install the runner version declared in the CronJob
into an isolated temporary npm prefix with `--ignore-scripts`, then run:

The native round-trip fixture reproduces rejected digest insertion, updates
and re-extracts every authored OCI chart version, and verifies Nix lock
readback and its enabled native maintenance owner. It models the external Nix
command's output; it does not fetch dependencies, execute Nix, authenticate or
write a branch. Ownership fixtures also prove native review-only rules remain
nonautomatic and custom slots cannot borrow a container's owner in the same
file. Shared Helm aliases require an actual native update at the resolved
slot. Native Kustomize renders prove when a canonical image override controls
a bootstrap container and identify ineffective bootstrap source writers.
These additional fixtures require local `kubectl` for `kubectl kustomize`;
they never contact the cluster. The next scheduled dry run must separately prove complete
discovery and branch generation. Keep the writer boundary unchanged until
the activation gates pass.

## Prepare the offline Jobs

The ledger initializer and cleanup, schedule assembler, dedicated claim
probe and both capacity drill Jobs stay suspended outside the active
Kustomization. Each uses an existing Harbor mirror digest and its own
tokenless account. None needs network access or the hourly runner identity.

Before separately authorized use, reconcile
[the six accounts and their Cilium policy](../../clusters/homelab/apps/renovate/offline-job-isolation.yaml)
through reviewed GitOps without adding any Job. Confirm the policy is valid
and denies both directions for those accounts. Verify the selected image
through Harbor on the destination node. Keep existing storage and approval
checks. Stage only the authorized Job and confirm its Cilium identity before
accepting results. On rollback stop the Job, wait for its Pods to exit and
retain its claims before removing the accounts or policy.

## Check a scheduled run

```sh
kubectl -n argocd get application renovate
kubectl -n automation get externalsecret renovate
kubectl -n automation get cronjob renovate
kubectl -n automation get jobs -l app.kubernetes.io/name=renovate
kubectl -n automation describe job <completed-renovate-job>
kubectl -n automation logs job/<completed-renovate-job> --timestamps
```

Confirm Argo CD has synced the intended revision, the ExternalSecret is Ready,
and the expected hourly Job started and completed. Compare each eligible
repository's start and finish with its warnings and errors. Renovate can log a
`done` repository summary and still exit nonzero after a datasource error.
Keep repository identities, package names, and raw logs private. Report
aggregate outcomes with the Job and Pod identities as evidence.

Check `KubeJobFailed`, `RenovateHourlyCycleIncomplete`, and
`RenovateHourlyCycleMissing` when a cycle fails or a scheduled Job is absent.
Distinguish a suspended schedule, a missed start, and a Job that started but
failed. Check the next hourly slot after fixing the owning declaration.
[Alert rules](../../clusters/homelab/apps/prometheus/renovate-prometheusrules.yaml)

### Check the homelab result

The in-cluster runner cannot contact public npm. A denied npm request used
to abort this repository before image discovery finished, even when the
hourly Job succeeded. The [repository configuration](../../renovate.json)
disables that host for npm lookups before transport. Cilium remains the
network boundary. The primary runner uses [NORA](../../clusters/homelab/apps/nora/renovate-reader.yaml)
for default and explicit public npm and RubyGems metadata. Keep private registries
separate. The mesh reader can read other enabled formats on that port.
It has no publishing credentials. Renovate resolves npm through `.npmrc`
before checking `defaultRegistryUrls`. Keep `npmrcMerge` enabled to retain
repository settings. Test both a package manifest and a GitHub Actions
workflow that pins semantic-release without a package manifest.
Check package manager subprocesses separately. Containerbase installs npm
outside the checkout. Keep its [registry replacement](https://github.com/containerbase/base/blob/15.1.52/src/cli/tools/node/utils.ts)
in Renovate's [child environment](https://docs.renovatebot.com/self-hosted-configuration/#customenvvariables)
limited to the public npm URL. In a disposable runner with an empty tool cache,
install a missing npm version and verify the tarball came through NORA.

Sync the NORA reader and verify the cache before the primary egress policy
and runner config. Test cold and repeated npm and RubyGems lookups through
NORA with direct access denied. Check the compact index under
`/gems/info/<name>` after the initial RubyGems API lookup. Track the
[Ruby interpreter](https://docs.renovatebot.com/modules/datasource/ruby-version/)
separately because its datasource does not accept a custom registry.
For the personal website, compare the Gemfile range and setup-ruby pin
against stable [Ruby builder Git tags](https://github.com/ruby/ruby-builder/tags).
Only version metadata comes from Git. Keep RubyGems traffic on NORA.
[Renovate host rules](https://docs.renovatebot.com/configuration-options/#hostrules)
can return cached results. Check the NORA request and each repository's
finish result even when the Job succeeds. For rollback restore the runner
configuration and egress first, then remove its NORA reader.

Check the homelab repository's own finish result, lookup warnings and
proposed branches. An `external-host-error` means the repository was skipped.
Verify all three Harbor paths below before counting image discovery. Keep writes
paused until the [handoff checks](../exec-plans/active/renovate-in-cluster.md)
pass. To roll back, revert the repository host rule and its tests together.
Leave the network policy intact.

### Check GitHub release attachments

The [hourly policy](../../clusters/homelab/apps/renovate/egress-policy.yaml)
allows HTTPS to `api.github.com`, `github.com` and
`release-assets.githubusercontent.com`. GitHub redirects release attachment
lookups to the last host, including requests for detached signatures.
The same primary identity can reach
[Sigstore trust metadata](https://github.com/sigstore/root-signing)
at `tuf-repo-cdn.sigstore.dev` on TCP 443. The grants do not restrict
individual files. Other runners do not match the selector.

After a change, verify a scheduled release attachment lookup completes.
Check the GitHub API, all three Harbor registry ports and an expected Cilium
denial for direct GHCR access from the primary identity. Use the CronJob's
Harbor host alias when testing. Keep signed redirect URLs private. If the
scope is wrong, revert the hostname grant and its exact policy assertion
together through a protected PR. Leave the update owner unchanged.

## Verify Harbor lookups

Check Dockerfile lookups with an empty cache. The Python, Go, Node and
Harbor Core base images use the Docker Hub proxy. The Chainguard Go and
static inputs use the existing Harbor mirror. Verify mirror freshness
against the reviewed catalog separately. Lookup overrides are scoped to
the original source name and file. They leave the build input names intact.

The repository round-trip test resolves enabled Docker lookups across
tracked files with the pinned Renovate managers. The Bulldozer base owns
the digest and uses the Docker Hub proxy for lookups. Keep the source
name intact so the inactive Kustomize overlay still matches it.

Check the scheduled homelab repository result and the proxy tag and
manifest responses. A successful Job can still skip a repository after a
host error. On regression revert the affected rules and assertions together.
Keep public registry access blocked.

The hourly runner reads the existing Docker Hub proxy robot from a
[read-only mount](secrets-aws-ssm.md#renovate-harbor-readers). The
[Docker client](https://github.com/renovatebot/renovate/blob/44.167.4/lib/modules/datasource/docker/common.ts)
uses a repository path for tag challenges and the base `/v2/` for manifest
challenges. The Docker host rule therefore matches the HTTPS registry API
prefix. Harbor limits this robot to pull access in `proxy-dockerhub`.
The route uses the existing registry-only listener.

```sh
kubectl -n automation get externalsecret harbor-proxy-dockerhub-pull harbor-proxy-ghcr-pull
kubectl -n automation get cronjob renovate
```

Check for a Ready reader and a completed run after the reviewed revision
syncs. Correlate the runner's lookup warnings with Harbor access logs by
time, client and repository. An initial HTTP 401 can start a normal token
exchange. Require subsequent 200 responses on the private tag lists and
manifests and continued mirror discovery. Check a known upstream stable tag
and digest, since a cached-only tag list can also return 200. A successful
Job alone does not prove discovery. Keep logs and package names private.

For the two NOFX build bases, the Harbor signing Job's Cosign image and
Multus, disambiguate an OCI registry warning by extracting the dependency
with the runner's pinned Renovate version. The repository package rules
scope the lookup override to those exact files and packages. They keep
the authored reference, version and digest update owner intact.

The Kubernetes manager reads part of a Helm expression as an untagged
image in four templates. That triggers a lookup for `latest`. The exact
file and package rules skip only those prefixes in Homepage, Kagent
PostgreSQL and Immich Valkey. Check the actual `image.ref` owner before
changing a template. If it gains a literal image, remove its exclusion and
run the native repository round trip. Verify the next scheduled Job no
longer requests those synthetic tags and still resolves real dependencies.

The hourly runner selects the project reader from the HTTPS origin.
Docker Hub uses `harbor.stinkyboi.com:443`, GHCR uses
`harbor.stinkyboi.com:5443` and Quay uses `harbor.stinkyboi.com:5445`. All three ports on the registry ClusterIP reach the
same registry-only Traefik listener on 9443 with the same TLS host.
Harbor uses the request host and port in its [token challenge](https://github.com/goharbor/harbor/blob/0a6bf30d54e779962ad5b862fc67e3e9f6b010d8/src/server/middleware/v2auth/auth.go#L118-L138).
The GHCR challenge stays on port 5443 for `/service/token`.
Renovate sends the reader selected by the originating `/v2/` URL.
The Quay challenge stays on port 5445. Neither added port has a public or tailnet route.

Test each challenge with a fresh connection (`Connection: close` on the
initial request). Connection reuse can hide a blocked token lookup.
Keep `internalHostAccess` set to `block`. The Docker rules permit the
[`/service/token?scope=` query](https://github.com/renovatebot/renovate/blob/45.44.5/lib/modules/datasource/docker/common.ts#L215-L246)
on each registry origin without adding credentials to those rules.
Verify a bearer token, a nonempty tag list and a manifest on each port.
Recheck the query prefix when upgrading Renovate.

For Kubernetes, Helm values and Kustomize inputs under `clusters/homelab`,
apply image ownership exclusions first. The last two rules route
`proxy-ghcr` and `proxy-quay` metadata requests to their respective ports. The image
reference used for pulls keeps its original host and repository. Check the
next scheduled dry run for authenticated tag and manifest responses and
confirm that disabled dependencies still have no Renovate updates.

The in-cluster runner also sends the personal website's
Terraform and AWS CLI Dev Container feature lookups to the existing GHCR
reader on port 5443. Only the two exact feature names match. The manager
retains the original feature keys. Confirm authenticated tag and manifest
reads and check the next scheduled run for token warnings. This rule
changes no registry permissions, writer mode or application image.

Harbor lists upstream tags before returning each requested page. Cosign's
large tag set exceeded the default 60 seconds per request. The runner allows
210 seconds per page only on that repository's GHCR proxy tag-list path.
Check each page for HTTP 200 after authentication and verify that a known
stable release resolves to the expected digest. Repeated 499 responses can
indicate the client disconnected early. Check the total run against the
40-minute Job deadline. Revert the timeout rule alone if it exhausts the
schedule budget. Manifest requests and other repositories keep their defaults.

Hold both apps before merge. Drain the active slot, suspend the schedule,
sync only the Traefik registry Service and verify the endpoints and unchanged
ingress. Next sync the Quay reader and require both reader ExternalSecrets
to report Ready. Sync the runner configuration and primary CronJob together,
then resume the schedule and release the holds after checking for drift. Verify each project's tag and
manifest challenge in the next full dry run. Harbor can return cached tags
when its upstream lookup fails. Verify a known GHCR release absent from the
cache and confirm its digest. Confirm the existing Docker Hub lookups still
work, and verify that direct upstream requests are denied. See the
[pinned Harbor tag handler](https://github.com/goharbor/harbor/blob/0a6bf30d54e779962ad5b862fc67e3e9f6b010d8/src/server/middleware/repoproxy/tag.go#L33-L86).

On failure keep the writer disabled. Revert the affected project lookup rule,
reader mount and host rule together by reviewed PR. After the next scheduled
dry run confirms the Docker Hub path, remove the unused service port.
Preserve the shared reader and all cache claims. Reverting restores the prior anonymous lookup
gap for private images.

## Check memory during a run

The hourly dry run requests 1 GiB and has a 3,328 MiB memory limit. The old
512 MiB request understated typical use. In the 15 days ending December 15,
2026 at 00:12 UTC, the median of the per-Pod mean working sets was 1,139 MiB
across the observed runs. The largest recorded container high-water mark
was 2,548 MiB across 284 Pods. The new limit leaves 780 MiB above that
observation. Coverage included all 168 runs in the last seven days. Verify
coverage again after a cache rebuild or repository changes and before writer
activation. Dry runs do not establish the memory needs of write operations.

Check that the scheduled Job starts on time, completes discovery and has no
restarts, OOM events or new failures. Compare its peak with the limit using
Prometheus. Grouping by Pod avoids counting multiple scrapes as separate runs.

```promql
max by (pod) (
  max_over_time(container_memory_max_usage_bytes{
    namespace="automation", container="renovate", pod=~"renovate-[0-9]+-.+"
  }[7d])
) / 1048576
```

## Validate a source change

From the repository root, run the [declared static checks](validation-runbook.md)
and render the affected workload. For cache placement changes, render both
the workload and platform storage. Check the generated Application and review
the affected Terragrunt plan when registration or infrastructure changes.

For changes to discovery or cache behavior, use the
[repository's pinned Renovate fixtures](../operations/validation-gates.md)
and record any live behavior separately using the scheduled-run checks above.

## Cache failure and recovery

The hourly dry run mounts only the retained
[`renovate-cache-nfs41` claim](../../clusters/homelab/apps/renovate/nfs41-cache-pvc.yaml)
as UID 12021. It uses the vendor entrypoint under a nonblocking exclusive
lock on the shared filesystem. The staged reporter replaces the arguments
and keeps that same lock. The full claim mounts at `/cache/renovate`.
Repository clones remain ephemeral. Keep credentials outside the cache.

### Portable QNAP cache

The [storage class](../../clusters/homelab/platform/storage/qnap-nfs41-retain.yaml)
requests a hard NFSv4.1 mount with remote locks. The 20 GiB request is
advisory on the shared export. Only use the dedicated test export for
[capacity](../runbooks/renovate-cache-capacity-drill.md) and
[corruption drills](../runbooks/renovate-cache-corruption-drill.md).
Keep both previous claims and the local initialization script for rollback.
The active runner has no root initializer or fixed node. Check destination
capacity for the full batch and keep the exclusive placement rules.

Only nodes labeled `homelab.stuhlmuller.dev/renovate-capacity=verified`
may run the primary Job. This is independent of the smaller backup batch
class. Start with `acer`. The three workers lacked either request or physical
headroom for the full 3,328 MiB slot and one incoming portable Pod in the
December 20 placement check. The cache can move without copying data.

Before cutover verify the exact PVC and PV identities, retained path, empty
target, available space and export allowlist. The NAS maps clients to guest
and acknowledges writes asynchronously. Only rebuildable cache data belongs
here. Treat the contents as private. Verify the
[claim guards](../../clusters/homelab/platform/storage/renovate-cache-admission.yaml),
inline mount rejection, PV publishers and direct NFS isolation. Restrict edit
access to the CronJob. Recheck UID 12021 create, fsync, rename, cross-node
readback, effective `local_lock=none`, contention and lock recovery on
eligible nodes after storage changes.

Hold Argo sync and drain active Jobs before switching claims. Suspend the
schedule during maintenance. Verify the rendered change affects only the
primary CronJob. Resume with one scheduled cold run, then verify a warm run
and cleanup within 2,400 seconds. Earlier NFS cycles took 1,679 and 1,566
seconds versus 304 and 267 seconds locally, with a simultaneous placement
change. Check repository outcomes separately from Job success.

- A failed lock must stop the run before GitHub access. Never unlink the lock
  file to clear contention. For an unreachable worker, suspend new runs until
  the original process has exited or the worker has been fenced. Neither
  `Forbid`, delayed replacement nor the file lock proves node-loss safety.
- Check actual NAS space on write failures. For missing or corrupt entries,
  verify the next scheduled run rebuilds them. If it cannot, suspend and drain
  before a reviewed switch to a fresh claim. Preserve all existing claims.
- On permission, locking or deadline failure, hold sync and suspend the
  schedule. Verify no writer remains. Revert the placement change through
  GitOps to restore the local claim, initializer and `acer` placement together.
  Verify the next scheduled dry run before releasing the hold.

## Rotate the GitHub App credentials

SSM owns the App issuer and private key. External Secrets projects both as
read-only files. The config mints an installation token in memory per Job,
and the Pod disables Kubernetes service-account token mounting. Verify secret
readiness and parameter metadata without reading values into logs.

Use the [operator credential-transfer procedure](operator-infrastructure.md#renovate-app-credential-transfer-and-role-retirement)
to restore the temporary exact-scope transfer role, rotate the two parameters,
verify a later Ready projection and App-token exchange, and retire the grant.

## Writer recovery

After writer cutover, suspend the CronJob through reviewed GitOps and verify
exact Argo CD sync and no active or pending Jobs or Pods before rollback.
Repair or revert through the same declaration and verify the first scheduled
Job's App identity, proposal or deferral, and absence of overlap. If there is
no proven write-enabled revision, return to full dry-run or stay suspended and
record the gap in write coverage.
