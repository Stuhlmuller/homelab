---
type: runbook
title: "Operate Renovate"
description: "Operate Renovate for the homelab."
tags: [homelab, guides]
---

# Operate Renovate

Renovate and its acceptance jobs pull the pinned Renovate image through
Harbor’s `proxy-ghcr` project using `harbor-proxy-ghcr-pull` in `automation`.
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

The ownership check reads the runner version from its Harbor GHCR proxy
reference. In the AdGuard Deployment, only the DNS image belongs to Argo CD
Image Updater. Keep the Python init image eligible for Renovate in the same
file. The native test checks both dependencies together.

For manager/config changes, install the runner version declared in the CronJob
into an isolated temporary npm prefix with `--ignore-scripts`, then run:

```sh
nix develop --command node --test scripts/ci/renovate-repository-test.js
nix develop --command node scripts/ci/renovate-repository-roundtrip-test.mjs /ABSOLUTE/TEMP/node_modules/renovate
```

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
network boundary. [Renovate host rules](https://docs.renovatebot.com/configuration-options/#hostrules)
can still return cached results. Treat uncached npm dependencies as
unavailable and report them separately.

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

Renovate groups the tools in `.github/actions/setup-ci/mise.toml` so mise
can refresh the shared lock in one invocation. Verify the proposed change
includes the matching lock update and no signature or checksum errors.
If verification fails, keep the lock intact and investigate the affected
release. Do not disable trust checks.

After a change, verify a scheduled release attachment lookup completes.
Check the GitHub API, all three Harbor registry ports and an expected Cilium
denial for direct GHCR access from the primary identity. Use the CronJob's
Harbor host alias when testing. Keep signed redirect URLs private. If the
scope is wrong, revert the hostname grant and its exact policy assertion
together through a protected PR. Leave the update owner unchanged.

## Verify Harbor lookups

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
For Kubernetes, Helm values and Kustomize inputs under `clusters/homelab`,
apply image ownership exclusions first. The last two rules route
`proxy-ghcr` and `proxy-quay` metadata requests to their respective ports. The image
reference used for pulls keeps its original host and repository. Check the
next scheduled dry run for authenticated tag and manifest responses and
confirm that disabled dependencies still have no Renovate updates.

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

Repeat the [live placement check](../../scripts/ci/descheduler-release-check.py)
before, during and after execution. Keep the full exclusive reservation,
including the initializer. A smaller limit constrains future growth. Measure
available memory independently. If the runner hits the limit or cannot finish
its normal work, keep further placements on hold and revert the resource
change and its test through a reviewed PR. Verify the next scheduled run
with the prior settings and the same retained cache.

## Validate a source change

From the repository root, run the [declared static checks](validation-runbook.md)
and render the affected workload. For cache placement changes, render both
the workload and platform storage. Check the generated Application and review
the affected Terragrunt plan when registration or infrastructure changes.

```sh
(
  umask 022
  nix develop --command node --test scripts/ci/renovate-config-test.js
)
nix develop --command kubectl kustomize clusters/homelab/apps/renovate
nix develop --command kubectl kustomize clusters/homelab/platform/storage
```

For changes to discovery or cache behavior, use the
[repository's pinned Renovate fixtures](../operations/validation-gates.md)
and record any live behavior separately using the scheduled-run checks above.

## Cache failure and recovery

The current Pod mounts the retained `renovate-cache-local` claim on `acer`.
The initializer sets only mount-root ownership and mode. Renovate runs as UID
12021. Local capacity is advisory and follows the node filesystem. Clones use
ephemeral storage. The cache is rebuildable, and its PVC contains neither
credentials nor durable repository state. The former NFS claim remains
declared for rollback.

- If cache entries are missing or corrupt, check whether the next scheduled
  Job rebuilds them successfully. If corruption persists, suspend and drain
  the CronJob. Use a reviewed GitOps operation that targets only the cache
  contents, then verify the next scheduled run. Preserve the PVC.
- If the claim is full or unavailable, confirm the bound claim and actual
  backing filesystem before reconciling storage and resuming. A larger
  PVC request alone cannot make space available. The staged
  [capacity](../runbooks/renovate-cache-capacity-drill.md) and
  [corruption drills](../runbooks/renovate-cache-corruption-drill.md)
  are for the dedicated QNAP claim. The active local filesystem is outside
  their scope.
- To roll back the local-cache placement, suspend and drain, restore the former
  claim and placement through GitOps, and remove the local-only initializer
  from that rollout. Verify the mounted claim and the next scheduled Job.

### Portable QNAP cache

The unused [`renovate-cache-nfs41` claim](../../clusters/homelab/apps/renovate/nfs41-cache-pvc.yaml)
provisions a fresh subdirectory on the existing `/homelab` export through
[`qnap-nfs41-retain`](../../clusters/homelab/platform/storage/qnap-nfs41-retain.yaml).
The 20 GiB request is advisory. Use the NAS's available capacity and keep
headroom for other workloads. Capacity-fill drills apply only to the separate
dedicated-export plan.

The [cache admission rules](../../clusters/homelab/platform/storage/renovate-cache-admission.yaml)
apply only to that claim in `automation`, including read-only use. The CronJob
controller must create the Job for `renovate`. The Job controller must create
the Pod for that Job. The Pod may run only the primary container as UID 12021,
without a service account token, initializer or debug container. Mount the
whole claim once at `/cache/renovate`. Keep write access to the CronJob
restricted. These checks cannot fence a failed node or prevent direct NFS
access, a second PV for the same directory or privileged host access.

Verify both policies report the current generation without type warnings
before syncing their bindings. Use server-side dry runs to verify rejection
of a read-only Pod and a manually submitted Job using the claim, even with
the Renovate service account. Verify a control Pod without the claim and the
next hourly run on the local volume. For rollback, keep the target unmounted,
revert the bindings through GitOps first, then remove the policies. Leave
both the local and retained NFS volumes intact.

Before a separate workload change, verify the exact bound PV and PVC UID,
the fresh subdirectory, the Retain policy, and a writable hard NFSv4.1
mount with `local_lock=none` on two eligible nodes. The QNAP export maps all
clients to guest, including the current local-only root initializer. Run the
mount check without that initializer. As UID 12021, verify the effective
ownership and mode and prove create, fsync, atomic rename, readback by a Pod
on the other node, and lock contention and recovery. Confirm that untrusted
workloads cannot mount or reach the cache. The claim contains rebuildable
private cache data after use. Guest mapping cannot isolate it by POSIX UID.

Keep the hourly local dry run during preparation. Before changing its mount,
suspend and drain all Renovate Jobs. Start with an empty cache, keep
`concurrencyPolicy: Forbid`, and exclude additional Jobs that could mount the
same claim. `ReadWriteOnce` does not fence writers. Verify a successful cold
run and a later warm run within the existing Job deadline, including
completion of cache cleanup and discovery. Earlier NFS runs took 1,679 and
1,566 seconds versus 304 and 267 seconds on local storage. Node placement
changed at the same time. Roll back through GitOps if permissions, locking,
shared capacity, or a completed run cannot be established. Retain all claims.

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

The conditional legacy fallback first needs a fresh GitHub-hosted runner
probe of DNS, TLS, and the Harbor datasource route. After the cluster writer
is suspended and drained, use the guarded companion
`scripts/restore-renovate-actions-key.py` on reviewed current `main` to restore
the repository Actions secret from its fixed SSM path. Verify the receipt
before restoring the workflow through a separate PR. Retire the key again
before cluster writes resume.
