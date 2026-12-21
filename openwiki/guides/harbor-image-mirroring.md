---
type: runbook
title: "Kubernetes images in Harbor"
description: "Kubernetes images in Harbor for the homelab."
tags: [homelab, guides]
---

# Kubernetes images in Harbor

<!-- markdownlint-configure-file { "MD013": false } -->

The [isolated readers](../../clusters/homelab/apps/external-secrets/isolated-readers.yaml)
copy one Docker configuration per project from `argocd` using the
[External Secrets Kubernetes provider](https://external-secrets.io/latest/provider/kubernetes/).
Each store lists destination namespaces. Its Role grants only `get` on
the matching Secret. Keep the source reader in Argo CD Image Updater
until all destination workloads are retired or moved. Verify both the
ClusterSecretStore and its ExternalSecrets are Ready before rollout.
Keep the API defaults explicit on the isolated ExternalSecrets. Omitting the
template engine, deletion policy or remote reference strategies caused Argo
to repeatedly reconcile Ready readers. After a change verify the Application
stays Synced across refreshes and the target names and ownership match.

The AgentBox foundation owns the storage reader because only its pilot
project can deploy it. Sync that reader before updating the provisioner.

Harbor fills the Docker Hub, GHCR, and Quay proxy caches on pull. The
[retired catalog verifier](harbor-tailscale-production.md) used a separate path.
Source publication does not authorize key installation or cluster changes.

## Pull-through cache projects

Fleet and Langfuse data services use the Docker Hub reader. Langfuse web
keeps the dedicated docker.langfuse.com copy. OpenClaw uses Docker Hub and
GHCR for declared workloads, including paused templates. Keep paused
clients inactive. The public tunnel cache uses the Quay reader.

Keep completed initial backup and restore Jobs on their original image
references. Kubernetes rejects changes to their Pod templates. Update
recurring CronJobs separately to avoid repeating one-time operations.
Fleet's initial backup is a PostSync hook with BeforeHookCreation.
Selectively sync the recurring CronJob and leave the completed hook
alone. Its new template applies at the next normal hook creation.

Grafana and Uptime Kuma use the Docker Hub reader. Prometheus uses Quay
and the monitoring namespace’s existing `homepage-harbor-pull` GHCR reader
for its webhook jobs. Keep that reader available when changing Homepage.
cert-manager uses Quay
through its service accounts. Keep the HTTP solver replicated because it
can run in namespaces without the Quay reader.

Harbor's PostSync bootstrap reconciles three private cache projects for public
upstream images. Authenticate to Harbor with a principal that has pull access to
the cache project, then use the project's repository prefix.

| Upstream | Example Harbor reference |
| --- | --- |
| Docker Hub | `harbor.stinkyboi.com/proxy-dockerhub/library/nginx:1.28` |
| GitHub Container Registry | `harbor.stinkyboi.com/proxy-ghcr/stefanprodan/podinfo:6.9.0` |
| Quay | `harbor.stinkyboi.com/proxy-quay/prometheus/prometheus:latest` |

Harbor fetches uncached references on the first pull without a catalog entry or
publication workflow. For Kubernetes, use the workload's approved digest and a
namespace-scoped pull secret. The caches connect to the upstreams anonymously
with TLS verification. New projects inherit Harbor's seven-day retention
policy. Automatic scanning is enabled. Check the scan and SBOM separately from
pull verification.

After Harbor syncs, verify each project's privacy and endpoint. Make a complete
authenticated pull of a digest absent from that cache, verify the manifest and
blobs, then confirm the artifact is listed in Harbor. Migrate workloads using
the current `mirror` prefix once the workload has pull authorization and the
cache path has been verified.

Harbor PostSync reconciles a separate pull-only robot for each proxy project
and reads back the native daily vulnerability scan schedule at midnight UTC.
The daily run revisits retained scannable images. Project auto-scan covers
fresh cached artifacts and the historical backfill continues to fill missing
reports and SBOMs for the private `homelab` project.

Robot credential refresh uses one PATCH request with a 30-second transport
timeout. Other bootstrap API calls, including readiness checks, keep their
10-second timeout. After a successful refresh, bootstrap reads back the
robot to verify its permissions. A timeout fails the attempt without replaying
the request.

The existing critical-CVE exporter includes all three proxy projects. The
Security Overview dashboard also shows scannable platform images without a
successful report. A stale or failed scrape is visible separately from an
empty project. [Harbor Configure Proxy Cache](https://goharbor.io/docs/main/administration/configure-proxy-cache/)

Homepage uses the GHCR proxy with the same approved digest. The kubelet
checks Harbor on each Pod start with `imagePullPolicy: Always`. The monitoring
namespace can reference only the exact GHCR reader parameter among proxy
credentials. Tests reject similar keys, sibling projects and unrelated namespaces.

Before merging the route, verify the reader and Harbor configuration. Use the
[pilot quickstart](../runbooks/feature-validation/scan-workload-caches-validation.md)
to confirm the tag and digest are absent from the cache. If already cached,
select another approved candidate. After rollout, match the authenticated pull
and running platform digest to the Trivy report. Findings feed monitoring.

To roll back, restore the mirror path at the same digest and remove the
Deployment’s pull Secret reference through GitOps. Once all old Pods are gone,
remove the ExternalSecret from Kustomize and verify its owned Secret is gone.
Retire the exact parameter allowance when no remaining consumer needs it.

## Helm charts

`scripts/config/harbor-helm-charts.json` pins the package SHA-256 for every
chart in `scripts/config/harbor-image-charts.json`, including local-path and
OpenClaw Enterprise charts packaged from pinned Git revisions. The protected
`harbor-helm-charts.yml` workflow accepts only the exact current `main` SHA,
fetches those upstream packages, checks their identity and bytes, and pushes
them to `harbor.stinkyboi.com/mirror/helm`. It then pulls each package with the
separate mirror reader robot and compares the package SHA-256. A retry checks
existing artifacts before pushing; a mismatched artifact stops publication.

Harbor bootstrap reconciles one immutable-tag rule for `helm/**` in the
`mirror` project. After Argo CD reports that the bootstrap hook succeeded at
the merged revision, inspect a published chart tag with Harbor's artifact
API and verify that Harbor reports it immutable. The publication workflow
verifies package bytes with the independent reader.

Publish and verify all chart packages before changing Argo CD sources. Argo CD
uses the repository Secret in `clusters/homelab/argocd/self-management` and its
read-only mirror credential. If Harbor cannot serve charts, restore its registry
and re-run the protected publication workflow before asking Argo CD to sync.

## Chainguard source provenance

`scripts/config/harbor-chainguard-images.json` is the reviewed, digest-pinned
public Chainguard source catalog. The full-catalog check reads the existing
artifacts in `mirror/cgr.dev/chainguard/<image>`, including retained digest-only
Python and curl versions. A successful pull establishes Harbor custody.
Consumers still pass their deployment admission
checks. Migration to the private native import requires a separate receipt.

A retained Harbor version uses the digest hex as both tag and pinned digest.
An upstream `python:latest@<old-digest>` request can still map to its immutable
mirror reference when the digest is retained. `python:latest` maps to the
current reviewed digest. A direct Harbor `:latest@<old-digest>` reference is
outside the admission allowlist after the alias moves. Use the retained
digest-tagged reference for that version. Only the current tagged Python and
curl rows select native imports.

Native Harbor replication is currently limited to
`cgr.dev/chainguard/python:latest` and `cgr.dev/chainguard/curl:latest`, which
it imports into private `homelab/chainguard/python:latest` and
`homelab/chainguard/curl:latest` repositories. After bootstrap has reconciled
those rules, the protected
`harbor-native-chainguard-receipt.yml` workflow must run from exact current
`main`. Its receipt is bound to the per-image native import contract: the
source and private destination mapping, catalog pin, required platforms and
fixed replication rule. If an upstream `latest` tag moves, refresh its
reviewed catalog digest and retain the previous digest-only row before
repeating public publication and private receipt verification. Unrelated
consumer or automation-state changes do not
invalidate that contract. The receipt proves that the source root index,
private destination root index, and a complete authenticated
`robot$homelab+pull` download have identical bytes; that the required
`linux/amd64` and `linux/arm64` child descriptors match; and that Harbor
reports `Success` with every reported finding count zero for those children.
Complete downloads use local OCI layouts to retain the multi-platform index.
Scan queries request Harbor's exact vulnerability-report media type.

Protected CI queries those child scans directly with the separate
`robot$homelab+scan` credential, limited to project-scoped `artifact:read`.
It does not create an in-cluster scanner Job or use the Harbor administrator
credential. Both receipt identities are read from exact SSM parameters into
private temporary files and are excluded from workflow output and artifacts.

The receipt is protected-workflow evidence only. It does not create a digest
tag or `verified-stable` alias, update Image Updater state, or change a
workload. A receipt-state-only pull request is checked by
`harbor-native-chainguard-receipt-provenance.yml`, which runs trusted base
code and reads the proposed state as data. It publishes the verified result as
`Native Chainguard Receipt Provenance` on the PR head commit, so a required
ruleset status can evaluate the exact proposal. A changed native receipt must match
the exact successful protected Actions run, workflow, `main` revision and
bounded artifact whose SHA-256 is recorded with its provenance in
`scripts/config/image-automation-state.json`; a copied receipt alone is
rejected. Artifact expiry does not invalidate unchanged historic imported
state, while every changed entry must be reverified from its available
artifact. This importer design does not deploy a workload or migrate a
consumer. A later reviewed migration must add namespace pull authorization,
compatibility evidence, imported protected receipt state, and a direct,
digest-pinned private reference such as
`harbor.stinkyboi.com/homelab/chainguard/python@sha256:<verified-index-digest>`.
The image gate requires that reference in the declared target of a migrated
consumer, with the exact receipt-backed digest.
The trusted workflow checks the exact head from a completed pull-request
`Terragrunt Plan` run while that SHA is still the head of an open PR targeting
`main`. On a `main` push, it compares the open heads' native receipt entries
against current `main` and rechecks changed, unreadable or missing receipt maps.
Unchanged heads keep their prior status on the push path.
Before any receipt-state import or migration, the provenance context must first
run successfully on `main` and be required by the production GitHub ruleset.
The bootstrap workflow alone does not unlock a consumer.

Talos/containerd redirects upstream image pulls to the normal Harbor `mirror`
project. Repository and Pod image names retain upstream provenance; their bytes
come from `harbor.stinkyboi.com/mirror/<upstream-registry>/<repository>`.
This covers Helm defaults, init containers, hooks, injected sidecars,
operator-created Pods, Kubernetes static Pods, pause, kubelet and etcd without
adding an admission webhook or rewriting controller-generated resources.

`scripts/config/harbor-images.json` is the reviewed, digest-pinned inventory.
It includes repository declarations, rendered Helm charts and the observed
cluster inventory. The initial inventory was captured on 2026-09-28 UTC.
The OpenClaw Enterprise prerequisite catalog also includes the selected Talos,
Kubernetes, Istio, kube-router and Envoy target digests. Talos 1.14's installer
comes from `factory.talos.dev/metal-installer/<schematic>`; that registry is
mirrored with the same exact-digest copy and private authenticated receipt as
other public sources. Do not use a target image for maintenance until the
protected mirror workflow has published and completely pulled its Harbor copy.
The coverage gate resolves direct `harbor.stinkyboi.com/mirror/...` references
back to the exact reviewed source digest and rejects digestless mirror tags;
`homelab` remains reserved for custom builds.
The protected `openclaw-enterprise-images.yml` workflow builds the stock
controller, runtime, and CLI from the checksum-verified Enterprise source
revision in `builds/openclaw-enterprise/source.json`. It also builds the
repository-owned journal operator from the exact clean `main` checkout, with
its source SHA embedded in the image. It verifies revision labels and the
operator's non-root offline startup before using Harbor credentials, then
publishes, signs and completely pulls all four images in the private `homelab`
project. Dispatch it only with the current `main` SHA; use its immutable digest
receipts for the Enterprise chart, CLI and later operator activation. The
operator remains disabled until placement, journal PV, bootstrap file ownership
and network-policy proofs pass. On failure, the job summary and public error
annotation report one allowlisted publisher phase, or `unclassified` when the
phase is absent or invalid. Private transport and registry output remains
encrypted, and no successful digest receipt is issued. A source revision change
requires a new reviewed archive hash.

Talos 1.14.4 [`upgrade-k8s`](https://github.com/siderolabs/talos/blob/v1.14.4/pkg/cluster/kubernetes/talos_managed.go#L170-L177)
appends `:v1.35.9` to the five component image bases,
so validating catalog digests before passing those bases does not pin the
upgrade pulls. Harbor bootstrap carries a disabled lock for only those five
`mirror` repository/tag pairs. After a protected full-catalog mirror receipt,
enable it in a reviewed change: bootstrap first checks all five aliases against
the reviewed digests, then creates exact
[tag-immutability rules](https://goharbor.io/docs/2.15.0/working-with-projects/working-with-images/create-tag-immutability-rules/)
and requires Harbor's immutable-tag readback. Keep mirror publication idle
during that sync. A wrong existing alias blocks activation and
requires a reviewed Harbor-side repair before enabling the lock.
The Kubernetes upgrade stage remains blocked until a protected pre-upgrade
readback, strict Talos mirror mapping on every node, and a Harbor restore test
prove these rules remain effective.

Private custom NOFX artifacts remain in the private `homelab` project.
Only anonymously readable public upstream artifacts enter `mirror`; its
stage-one read access remains public, including through the existing public
Harbor hostname. The separate `robot$mirror+publisher` is used only for writes
within `mirror`, while `robot$mirror+pull` independently reads publication receipts;
they use generated `/homelab/harbor/mirror-robot-push-password` and
`/homelab/harbor/mirror-robot-pull-password` credentials. The reviewed node-auth
step gives Talos the pull credential before project privacy changes; workloads
do not receive it.

The normal mirror retains artifacts independently of upstream tags and
deletion. It is separate from Harbor proxy caches. The retired
`harbor-mirror.yml` workflow formerly read the catalog from Git and the image bytes
from Harbor. Every digest-named tag and reviewed source alias must already
resolve to the catalog digest. The verifier uses the project reader to pull
every platform into a fresh temporary directory. Missing artifacts, tag
mismatches and incomplete reads stop verification. The runner cannot fetch
missing images from upstream or repair an alias. Supply missing content
through an approved Harbor project and verify its source and destination
digests before retrying. Leave the consumer unchanged if no approved
project supports the source.

The following details describe the retired verifier. The weekly Sunday
07:23 UTC run read the entire catalog. On a push,
the [selector](../../scripts/ci/harbor-mirror-scope.py) compares the
event commit with its direct parent. If the catalog is the only verification
input that changed, new or replaced entries including tag aliases get full
authenticated pulls. Unrelated application edits do not expand that set.
A missing base, unexpected history, ambiguous removal or reorder, empty
difference, verifier change or trust change selects the full catalog.
An invalid current catalog fails verification.

The [source check](../../scripts/ci/harbor-publication-source.sh) checks
the protected event before setup, before planning and before credentials.
Each batch checks again before accepting its results. The push filter and source guard
name the files used by this verification. An exporter change, its tests,
an unrelated deployment policy or a separate publisher's image list does
not restart pulls or expand the changed-image set. When adding a verifier
or trust dependency, update both lists and the source guard tests together.
Changes to the mirror workflow, toolchain, workflow security policy,
credential dependencies, verifier or catalog
invalidate an earlier run even if reverted. Publication and signing keep
their existing checks. Never use the read-only exception to authorize writes.

The planner records the scope, image count and batch count. Up to four
batches run together with at most seven images per batch. Compare completion
times, successful blob bytes per minute and the registry and node memory
headroom with the previous serial run. Check pressure, restarts, throttling,
timeouts and HTTP 5xx while watching ordinary pulls. If load threatens
service health, stop the run and reduce `max-parallel` through protected
review. Repeat the full check after changing the workflow. Do not count an
interrupted, skipped or failed matrix as verification.

Authenticated OCI-index pulls retry classified transport and Harbor HTTP 5xx
read failures up to five times, with 2/4/8/16-second delays. Other authenticated
reads have at most three attempts. Before each retry, the
verifier requires a fresh strict-TLS/401 registry challenge. The protected
public mirror uses direct Tailscale HTTPS and retries a failed connection
up to twice after one- and two-second delays. TLS errors and unexpected HTTP
responses still stop immediately. Private image publishers reach Kubernetes through the scoped Tailscale
apply identity. They keep the Kubernetes port-forward and the existing
signing Job.
The verifier retains completed content in one temporary OCI directory and
forces a recursive check of nested manifests and blobs on each attempt.
HTTP 4xx, auth, missing-content, and digest failures still stop immediately;
exhausted HTTP 5xx reads keep the public `server-error` category. The complete
pull and root digest checks remain mandatory.
If Skopeo cannot stage, upload, or alias an OCI index without changing its
digest, the mirror uses `regctl` for that exact copy error. It also retries an
OCI index with `regctl` when Harbor reports that the exact root artifact is
missing during upload, a [known Harbor index failure](https://github.com/goharbor/harbor/issues/19977).
Other upload errors and non-index images still fail closed. All OCI indexes,
including existing digest tags on retries, use an OCI directory for the complete
authenticated pull; the mirror checks the root digest and source-tag alias
before recording a receipt. A destination-upload fallback reads upstream again;
operators must allow that second transfer on retries.
Harbor retains the existing scan-on-push policy and NFS registry storage.
No retention/delete job is introduced. Size NFS for the additional images and
retain registry blobs together with Harbor database/encryption-key backups.

## Delivery

The catalog workflow has been retired. These steps describe the original
normal-project rollout. For proxy-backed workloads, verify a complete pull
by digest from the configured Harbor proxy project.

1. Merge the bootstrap, inventory, publisher and unapplied Talos patches through
   normal signed-commit, review and CI gates. The reviewed Stage A saved plan has
   created and metadata-verified the independent mirror reader SSM parameter.
   This consumer revision advances `harbor-secrets` to `v4`; wait for External
   Secrets to reconcile it and Harbor's PostSync bootstrap to finish
   Synced/Healthy before publication. The parameter alone does not create a
   Harbor robot, enable authenticated receipts, or change Talos.
2. Review the catalog and verifier together. Inspect the protected workflow,
   revision and reported scope before relying on a receipt.

   ```sh
   gh run list --workflow harbor-mirror.yml --branch main \
     --json headSha,displayTitle,event,conclusion,url
   ```

   The [source guard](../../scripts/ci/harbor-publication-source.sh) verifies
   the event, repository, workflow identity and checkout before credentials
   and again for each batch. If main advances, the event revision must be an
   ancestor with unchanged publication inputs. Pull requests, wrong branches,
   stale inputs and malformed revisions fail closed.

   Require every planned batch to finish in the protected production
   environment. A prior component receipt cannot establish full coverage.
   Keep dependent changes on hold until all catalog entries pass. The
   operator's separate Talos readback and offline recovery checks still apply.

   Compare rendered workloads with their reviewed inventories before
   enrollment. Include init containers and Jobs. For example, check all
   three Immich services, both AdGuard images and the Cilium agent, Envoy
   and operator. Keep the public source catalog separate from the private
   build and native replication receipts.

   Mastodon PostgreSQL candidate uses the separate upstream tag
   postgres:18-bookworm at index
   afc7e2d441324c0388fa80c3d24f733b4194a4eb7f47dd8ee2b08eb1a24a647c.
   Its amd64 configuration reports PostgreSQL 18.6-1.pgdg12+2 and the unchanged
   /var/lib/postgresql/18/docker data directory. The older 18.6-bookworm digest
   remains enrolled for Harbor; this preparation changes no live database.
   Publish and inspect fresh scan results before changing the Mastodon consumer.

   The Chainguard inventory covers the reviewed public sources in
   `scripts/config/harbor-chainguard-images.json`. Verify every platform
   in `mirror/cgr.dev/chainguard/<image>`. Renovate's eight references
   include digest-only entries so existing tag aliases keep their mapping.
   Check the n8n PostgreSQL index `bbf8359` and retain `afc7e2d` and
   `7d38526` for the existing consumers.

   See [migration gates and current findings](image-egress-hardening.md).
   Keep the public source copy distinct from the internal runtime reference.
   No application consumes these `mirror` copies. Python and curl need a
   successfully imported protected native receipt before a reviewed
   compatibility migration may reference a private direct digest such as
   `harbor.stinkyboi.com/homelab/chainguard/python@sha256:<verified-index-digest>`.

   After that public source copy and Harbor's native Python/curl replication
   have both completed, verify the private imports from exact reviewed current
   `main`:

   ```sh
   gh workflow run harbor-native-chainguard-receipt.yml --ref main -f expected_sha="$reviewed_sha"
   ```

   The receipt workflow accepts no image, registry, destination, or credential
   input. It verifies only the committed Python and curl plan and uploads the
   bounded receipt artifact. Every required child needs both a zero-finding
   vulnerability scan and a successful native SPDX SBOM containing real
   versioned libraries. The verifier binds the SBOM accessory to the child
   digest and checks accessory/document bytes against their SHA-256 digests;
   container-root or OS-only SBOMs cannot pass. Version 2 entries carry only
   digests and package counts, preserving private package details. Earlier
   version 1 entries require regeneration before they can prove coverage.
   Import it only through a receipt-state-only pull
   request. The trusted provenance workflow rechecks each changed entry against
   the exact protected Actions artifact and records its provenance; it does not
   migrate a consumer or deploy a workload. Its PR and main-push checks run
   serially so an older result cannot overwrite a newer base check. Unchanged
   historic entries remain valid if their artifacts later expire, but changing
   one requires a fresh
   verifiable artifact. First let the provenance context run on `main` and add
   it as a required production ruleset check; do not import receipt state or
   migrate a consumer before that enforcement is live.

   Select the successful native Chainguard receipt run for the reviewed SHA,
   then generate and verify a private candidate from its run ID:

   ```sh
   gh run list --workflow harbor-native-chainguard-receipt.yml --branch main \
     --limit 20 \
     --json databaseId,headSha,conclusion
   run_id='<matching-successful-databaseId>'
   (
     umask 077
     token_file=$(mktemp /path/to/private/harbor-receipt-token.XXXXXX)
     trap 'rm -f "$token_file"' EXIT
     gh auth token >"$token_file"
     python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py import \
       --run-id "$run_id" --expected-sha "$reviewed_sha" \
       --token-file "$token_file" --output /path/to/private/native-state.json
     python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py verify-state-change \
       --base-state scripts/config/image-automation-state.json \
       --state /path/to/private/native-state.json --expected-sha "$reviewed_sha" \
       --token-file "$token_file"
   )
   ```

   If either command fails, retain the committed state and check the run ID,
   exact main SHA, artifact availability and token access before retrying. Copy
   only the verified candidate into `scripts/config/image-automation-state.json`
   on a receipt-state-only branch and submit it through the protected PR path.

   Require a successful run, including complete authenticated Harbor downloads. A completed
   successful `main` push or scheduled run on an ancestor is reusable only when its publication
   bundle is byte-identical to current reviewed `main`. The
   [publication source check](../../scripts/ci/harbor-publication-source.sh) lists
   the bound workflow, CI toolchain, image catalog, and validation inputs.
   The Talos helper accepts a successful weekly `Mirror all @ <run head SHA>`
   or a successful `Mirror push @ <run head SHA>` with a unique successful
   `Verify All Publication Batches Completed (full)` job on that run attempt.
   A `(changed)` receipt covers only the selected images and cannot qualify
   a node. Unrelated protected deployments can continue during the run.
   Missing commit history or blobs cannot establish that evidence. Probe or docs
   changes alone therefore do not require another full image copy.
   A running Harbor UI or manifest request alone does not prove complete copies.
   Missing artifacts, incorrect tag aliases and mismatched bytes fail the
   batch. The job receives only the mirror reader. A failed check leaves the
   catalog and running consumers intact. Check the approved Harbor cache or
   native import for that source before scheduling any consumer change.
   Keep raw transport logs and credentials private. Only the fixed catalog
   source, operation phase, exit status and error category may be reported.
   Transient authenticated pull failures, including HTTP/2 peer stream resets,
   recheck the private Harbor TLS registry challenge before retrying Docker
   manifests or OCI indexes. The direct
   Tailscale mirror never starts a Kubernetes port-forward. Hard authentication, missing-content and digest errors stop.
   Operator-approved diagnostics encrypt mirror stderr, including setup errors, to
   the primary fingerprint `2E0AE9393F24306F26A9AEB5A86F8F76C83C03EC` and exact
   encryption subkey `4CF2875A21C967B08566F07D686CEA719DC4B96D` before cleanup.
   Readiness and port-forward details include at most 64 KiB from each log.
   GitHub Actions retains only `harbor-publication-error.gpg` for one day.
   Key download, fingerprint or encryption failure leaves no artifact; there is
   no plaintext fallback. Download and decrypt locally with `gpg --decrypt`
   into a private file, then remove it after diagnosis. Remove the workflow
   upload step and helper call to disable capture.
   Categories also distinguish bare HTTP 403, payload-size limits, 5xx server
   responses and quota exhaustion. A category is a diagnostic hint, not source
   or destination attribution, an absent-artifact proof, or permission to retry.
3. After a successful full-catalog publication, materialize the fixed mirror
   reader credential into an existing owner-only directory outside every Git
   checkout. Use a named AWS profile with only this parameter's declared read
   grant; never pass the password through an argument or environment variable.

   ```sh
   mkdir -p -m 700 /path/to/private/harbor-mirror
   python3 -I scripts/talos-harbor-mirror-credential.py \
     --profile <named-aws-profile> \
     --directory /path/to/private/harbor-mirror \
     --expected-sha "$reviewed_sha"
   ```

   The command writes only
   `/path/to/private/harbor-mirror/harbor-mirror-registry-auth.json` at mode
   `0600`. It verifies exact current `main` before and after SSM read.

4. From that clean checkout, render and strictly validate each existing machine
   configuration with that credential. The helper defaults to inspection; use Talos client 1.11.3.
   Restore the private client config at `.talos/talosconfig`, or pass an existing
   private file explicitly with `--talosconfig /path/to/private/talosconfig` on
   every command below. It never falls back to the user config or `TALOSCONFIG`;
   an absent selected file stops before any network call. Never commit this file.

   ```sh
   for node in 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199; do
     python3 -I scripts/talos-harbor-mirrors.py --node "$node" \
       --registry-auth-file /path/to/private/harbor-mirror/harbor-mirror-registry-auth.json
   done
   ```

   Before step 5, complete the [private Talos registry route](#private-talos-registry-route):
   validate and execute `--registry-host-only` on each node, workers first,
   then verify the owned `/etc/hosts` mapping. Keep strict mirrors unapplied
   until that route and its native pull check pass.

5. Apply one node at a time, workers first and the sole control plane last:

   ```sh
   python3 -I scripts/talos-harbor-mirrors.py --node 10.1.0.202 \
     --registry-auth-file /path/to/private/harbor-mirror/harbor-mirror-registry-auth.json \
     --execute --expected-sha "$reviewed_sha"
   ```

   Repeat for `.201`, `.200`, then `.199` only after the preceding node passes.
   The helper requires successful publication of the same bundle, verifies destination
   manifests with the dedicated mirror reader, preserves the full persistent machine
   configuration, allows only registry-mirror and owned Harbor-auth differences, validates with `--mode metal --strict`, and
   applies with `--mode no-reboot`. It checks configuration readback and node
   readiness/boot identity, then requests `registry.k8s.io/pause:3.10` through
   Talos's native `image pull --namespace system` using the selected client
   config. Execution without the reader credential proceeds only when the
   captured configuration already has valid `robot$mirror+pull` auth.
   Rollback and dry-run do not pull images. It never drains, restarts or deletes
   workloads.
6. Audit every active node after strict-mirror rollout. The audit requires the
   full reviewed SHA and Talos client 1.11.3, and exits nonzero unless the
   strict mirror declaration, private Harbor hostname mapping, and
   `robot$mirror+pull` credential shape all match. It prints no configuration
   values or credentials and does not prove Harbor availability or a fresh pull.
   `set -e` makes a failure on any node stop the fleet check.

   ```sh
   set -e
   for node in 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199; do
     python3 -I scripts/talos-harbor-mirrors.py --node "$node" --audit \
       --expected-sha "$reviewed_sha" \
       --talosconfig /path/to/private/talosconfig
   done
   ```

7. Verify every node's `registryconfigs` resource contains the committed
   endpoints, `skipFallback: true`, and only the owned Harbor reader auth.
   Keep `mirror` public until all node readbacks and native pulls pass. Then make
   its project metadata private through a separate reviewed bootstrap change;
   prove anonymous Harbor pulls fail and a previously uncached node pull still
   succeeds. Correlate each native pause pull with
   Harbor manifest access logs from that node before claiming live migration.
   Talos skips an already pulled and unpacked reference entirely. Before the
   first apply, inspect `talosctl ... image list --namespace system` on each node
   and confirm `registry.k8s.io/pause:3.10` is absent. Repeat runs can return from
   cache without a registry request; require correlated Harbor manifest logs
   before claiming a fresh fetch. Do not delete cached images to force this test.
   Unchanged Pod image strings are not evidence of an upstream pull.

Talos 1.11.3 [kubelet](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/system/services/kubelet.go#L64-L74)
and [etcd](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/system/services/etcd.go#L88-L104)
use the CRI daemon's `system` namespace and the same registry builder as the
native image API. Both therefore consume `machine.registries.mirrors`; there is
no separate kubelet/etcd mirror configuration. The [image pull cache check](https://github.com/siderolabs/talos/blob/v1.11.3/internal/pkg/containers/image/image.go#L85-L99)
explains why the probe uses the initially uncached system-namespace reference.

Run the operator helper from a workstation with private Harbor DNS. Both
the preflight and full catalog readback use the workstation resolver. Before
starting, run `curl --disable --noproxy '*' -sS -o /dev/null -w '%{http_code}' https://harbor.stinkyboi.com/v2/`.
Expect HTTP 401 from the registry challenge. If resolution or TLS fails, repair
private access before continuing. The helper keeps the canonical hostname,
verifies TLS and never retries through a public resolver. Registry authentication and Bearer token headers stay in private
temporary files and are removed on exit. Every digest-named tag and source-tag
alias must return the catalog's exact manifest bytes after a successful copy
workflow for the same publication bundle. The bundle includes the
[batch selection rules](../../scripts/ci/harbor-mirror-batches.jq). Changing
the partition requires a fresh complete run. Rollout still requires a clean
checkout of exact current `main`.

### Read back the full catalog without publishing

The helper requires a successful receipt for the same legacy publication
bundle and fails closed on current revisions after workflow retirement.

From a clean checkout of current `main`, use the existing owner-only mirror
reader file from [the reader prerequisite](#mirror-reader-prerequisite).
Run from a workstation that can reach the Harbor TLS hostname using its
normal resolver. The command uses no Kubernetes API or Talos connection.

```sh
python3 -I scripts/talos-harbor-mirrors.py --verify-catalog \
  --expected-sha "$(git rev-parse HEAD)" \
  --registry-auth-file /absolute/private/harbor-mirror-reader.json
```

This downloads the full catalog serially from `harbor.stinkyboi.com` using
HTTPS GET requests. It hashes every index, child manifest, config and layer
and checks both the digest-named tag and any reviewed source tag. Run one
readback at a time to limit full-image registry traffic. The command refuses
redirects, including blob redirects, so Harbor must serve the complete image
through its registry route.
Keep the success summary with private operator evidence. It includes only the
reviewed revision, catalog and verifier hashes, and image count. A failed or
interrupted run emits no summary. This readback does not publish images,
create a protected publication receipt, or authorize Talos changes.

## Private Talos registry route

Talos nodes do not join the tailnet. Before moving Harbor's public DNS to the
mesh, apply the separate
[`harbor-registry-host.yaml`](../../clusters/homelab/talos/patches/harbor-registry-host.yaml) through
the existing helper's `--registry-host-only` mode. This maps only
`harbor.stinkyboi.com` to the dedicated `traefik/traefik-registry` ClusterIP
`10.96.0.50:443`. That address is explicitly reserved in the `10.96.0.0/12`
Service CIDR; read-only inventory on 2026-10-10 found it unused. Cilium
now routes the connection to Traefik's registry entrypoint on port 9443.
Only `/v2`, `/v2/…`, and `/service/token` for the Harbor hostname are served;
dashboard and management API paths return 404. No LAN or public listener is added.
The URL, TLS certificate name, Authorization header and bearer-token realm remain
`harbor.stinkyboi.com`.

Do not infer mirror state from the DNS cutover. Run the active-node audit after
strict-mirror rollout. This DNS cutover does
**not** activate the strict mirror patch. The helper preserves unrelated host
aliases, refuses a conflicting existing Harbor mapping, and validates that
the complete machine configuration changes only `extraHostEntries`.
Normal strict-mirror execution refuses to run until that exact per-node mapping
is active; public DNS for the Harbor hostname is never an accepted fallback.

Talos 1.11.3 can expose only the active `v1alpha1` machine-config resource after
loading configuration from STATE at boot; `persistent` is populated by later
configuration submissions. The helper reads the complete active document stream.
When `persistent` exists, both streams must agree, including additional documents;
staged or try-mode differences fail closed. An absent persistent resource is
accepted only for initial active resource version 1. Changed active state without
that counterpart requires investigation, not a forced apply. Read errors, unknown
or duplicate resources, and missing active configuration remain fatal. Every
pre-apply and post-apply capture repeats these checks; unrelated configuration,
node identity, no-reboot and image-pull gates remain intact.
[Upstream boot acquisition](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/config/acquire.go#L195-L205),
[resource lifecycle](https://github.com/siderolabs/talos/blob/v1.11.3/pkg/machinery/resources/config/machine_config.go#L21-L31).
All four live configurations passed the hostname-only strict validation on
2026-10-10, workers first, without applying. An existing host-network Flannel
Pod on `zimaboard-0` also reached Harbor's existing ClusterIP and received the
expected `/v2/` HTTP 401. This proves current node-to-ClusterIP connectivity;
the new Traefik TLS route and uncached node pull still require live acceptance.

After the Traefik registry Service, TLS certificate and mirrored pause image
are ready, validate all nodes with the pinned Talos 1.11.3 executable and a
private client configuration:

```sh
for node in 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199; do
  python3 -I scripts/talos-harbor-mirrors.py --node "$node" \
    --registry-host-only \
    --talosctl /path/to/talosctl-1.11.3 \
    --talosconfig /path/to/private/talosconfig
done
```

From clean reviewed current `main`, repeat **one node at a time**, in that
order, adding `--execute --expected-sha '<reviewed-main-sha>'`. Execution first
checks the fixed Service and uses a bounded loopback port-forward to verify
TLS, the registry challenge, token issuance, and rejection of dashboard paths.
It applies with `--mode no-reboot`, checks configuration readback and node
identity, then pulls `harbor.stinkyboi.com/mirror/registry.k8s.io/pause:3.10`
through the node's native image API. Correlate a previously uncached pull with
Harbor access logs; cached success alone is not transport evidence. Verify
`talosctl ... read /etc/hosts` contains the exact mapping before moving DNS.

`--registry-host-only --rollback` removes only the owned Harbor alias while
preserving other aliases and every registry setting; execution still requires
the reviewed main SHA. Keep the replacement route operational until rollback
DNS is reachable. The ordinary `--rollback` mode remains the upstream mirror
recovery path. An empty node needs an independent image source to start
Kubernetes, Traefik and Harbor. Follow [bootstrap and recovery](#bootstrap-and-recovery)
before enabling any separately reviewed strict mirrors. Cached restarts do not
prove cold bootstrap. This change has no image-cache deletion or workload
restart path.

## Initial secret plan scope

The repository configures public-mirror publisher bootstrap with
`/homelab/harbor/mirror-robot-push-password`. The repository-owned
`harbor-secrets` ExternalSecret and protected publisher reference that
credential; this initial publisher plan does not provision the later reader
prerequisite below.

The 2026-09-28 shared SSM plan also contained pending AI secret creation. For
the initial publisher bootstrap, plan only its parameter and declared
dependencies:

```sh
(cd IaC && terragrunt stack generate)
cd IaC/homelab/us-west-2/shared/aws-ssm-parameters
terragrunt plan \
  -target='aws_ssm_parameter.generated["/homelab/harbor/mirror-robot-push-password"]' \
  -out /path/to/private/mirror-publisher-secret.plan
terragrunt --log-disable show -json /path/to/private/mirror-publisher-secret.plan \
  > /path/to/private/mirror-publisher-secret.json
conftest test --policy ../../../policy /path/to/private/mirror-publisher-secret.json
```

Keep both files private. Review the saved plan before applying that exact plan
from clean reviewed `main`. The inspected publisher plan creates the Harbor SSM
parameter with its independent password. Shared dependencies may also create 12
other pending random values in encrypted state and add 14 already-declared AI
secret paths to the reader policies; they do not create those SSM parameters,
rotate existing values, or delete resources. Those shared changes require
explicit operator approval; do not silently treat them as Harbor-only. Reject
any further change or replan/review if state advances. This is a one-time scope
limit, not the steady-state bootstrap command; normal full Terragrunt apply
still owns the whole declared stack.

## Mirror reader prerequisite

The `/homelab/harbor/mirror-robot-pull-password` catalog entry is a deliberate
first stage. It has a separate saved plan from the publisher bootstrap:

```sh
(cd IaC && terragrunt stack generate)
cd IaC/homelab/us-west-2/shared/aws-ssm-parameters
terragrunt plan \
  -target='aws_ssm_parameter.generated["/homelab/harbor/mirror-robot-pull-password"]' \
  -out /path/to/private/mirror-reader-secret.plan
terragrunt --log-disable show -json /path/to/private/mirror-reader-secret.plan \
  > /path/to/private/mirror-reader-secret.json
conftest test --policy ../../../policy /path/to/private/mirror-reader-secret.json
```

Keep both reader-plan files private. The reviewed plan has been applied from
clean `main` and its SSM metadata verified without reading its value. It created
only the reader parameter and the exact-ARN External Secrets reader-policy
changes identified in the plan, including deterministic policy chunk rebalancing.
Its wider shared dependency closure remains outside approved scope; reject
unexpected grants, rotations, deletes, or other actions.

This later consumer revision advances `harbor-secrets`' `OnChange` revision to
`v4`, after the parameter exists, so External Secrets reconciles the new key.
Until that reconciliation and the PostSync bootstrap succeed, it does not create
the Harbor reader robot, enable publication receipt/readback, or change nodes.
Keep that Secret `OnChange`: periodic reconciliation would regenerate its salted
bcrypt registry password hash.

## Historical scan backfill

Harbor PostSync verifies scan-on-push and automatic SBOM generation.
`harbor-scan-backfill` checks retained private `homelab` images once daily at
05:15 Pacific and submits missing scans and SBOMs. The ten-minute Job deadline
and `Forbid` concurrency apply to historical scans independently of app sync.

```sh
kubectl -n harbor get cronjob harbor-scan-backfill
kubectl -n harbor get jobs -l app.kubernetes.io/component=scan-backfill
kubectl -n harbor logs job/<backfill-job-name>
```

Verify the Job completed, then check that the submitted reports completed in
Harbor. Failed Jobs remain visible to the existing Job failure alert. Revert
the change through GitOps to restore the previous PostSync backfill path.

## Updates and coverage

AdGuard Home v0.107.80 is staged in the full catalog by its upstream multi-platform
index digest. Its protected-main push publishes it with the complete catalog;
retain that successful full-catalog receipt before merging its workload.
The inventory entry alone does not deploy AdGuard or change tailnet DNS.

Add new image digests to the catalog in a prerequisite PR, publish/verify them,
then merge the consuming image or chart upgrade. Never combine first publication
and a new consuming reference in one rollout: Argo follows `main` immediately.

### Recover a timed-out Core sync on the signed Harbor channel

For a Core declaration on the signed Harbor `stable` channel, preview a
full sync recovery against reviewed `main` before adding `--execute`.

```sh
nix develop --command python3 -I scripts/harbor-full-sync.py --expected-sha "$(git rev-parse HEAD)"
```

The helper requires both native Helm image overrides, the matching digest in
the Harbor ImageUpdater's last recorded update, and the same digest in every
running Core replica. It checks the selected reader, verification key reference
and digest strategy. A tag alone, a changed override or a missing updater
record blocks full sync recovery. Keep the private publisher receipt for
independent publication and signature evidence.

### Verify a historical ECR cold Core pull

Use this recovery check only with a retained ECR publication run and its
`harbor-core-ecr-*` ExternalSecrets. The normal Harbor publication workflow
does not publish to ECR. Existing ECR images and receipts remain available for
manual disaster recovery.

```sh
nix develop --command python3 -I scripts/harbor-full-sync.py \
  --expected-sha "$reviewed_sha" --bootstrap-pull-run "$publication_run" \
  --talosconfig /path/to/private/talosconfig
```

Repeat with `--execute` after the server dry run succeeds. The helper checks
the exact Git revision, the Harbor Application spec, and the live Core
Deployment image. The proof works during a Core outage or an incomplete Argo
sync. By default it uses the worker pinned by the current Deployment. Pass
`--bootstrap-worker <worker-name>` to prove the pull on another Ready, schedulable
amd64 worker, including when the current Deployment has no hostname selector.

The helper verifies the publication receipt, the worker's Talos identity and direct
ECR route, and the absence of the digest from that worker's cache. It runs a
short-lived Job with the dedicated Core ServiceAccount and verifies the exact
image the kubelet pulled. The Job name depends on the worker and digest, so
concurrent runs cannot create duplicate proof Jobs. The Job expires ten minutes
after it finishes.

Use the receipt's image in the cutover PR and verify direct ECR routes for
every worker eligible for Core placement. The receipt identifies the worker
that performed the cold pull. Keep existing caches intact and select an
eligible worker that lacks the digest if another cold proof is needed.
Run `scripts/harbor-image-inventory.py` and the coverage check when changing
charts, generated-image settings or Talos versions. Include live Pod images and
Talos system images; images created dynamically outside declared configuration
must be inventoried before use. Strict mirrors intentionally reject missing
artifacts instead of silently contacting upstream.

## Inactive workload images

The [Bulldozer overlay](../../clusters/homelab/apps/bulldozer-staged/kustomization.yaml)
rewrites the repository and inherits the base tag and digest. Argo still
tracks the zero-replica base. The [Kagent database](../../clusters/homelab/apps/kagent/postgres.yaml)
also stays at zero with automatic sync disabled. Keep the
[Traefik canary](../../clusters/homelab/apps/traefik/canary/kustomization.yaml)
outside the live source. Rendering it is sufficient for this check.

Before separately authorized activation, verify the catalog entry and
hash both the mirrored tag and digest manifest bytes. Check a cold pull
on the eligible node and repeat the namespace inventory below. If either
reference differs, keep the workload inactive and revert its source change.
Do not sync Kagent's pending changes or start the canary for image validation.

## Read-only namespace admission preflight

Before adding a namespace to the Harbor-only admission binding, capture a
read-only namespaced inventory of current Pods and workload templates, retained
ReplicaSets and ControllerRevisions, and scheduled CronJobs. Replace
`home-assistant` in both commands with the target namespace.

```sh
set -o pipefail
kubectl get pods,deployments,replicasets,daemonsets,statefulsets,controllerrevisions,jobs,cronjobs,replicationcontrollers \
  --namespace home-assistant -o json |
python3 -I scripts/harbor-image-inventory.py \
  --admission-namespace home-assistant \
  --admission-inventory -
```

The opt-in mode checks container, init-container, and ephemeral-container image
references without printing whole Kubernetes objects. It exits nonzero for
public/non-Harbor references, malformed or missing recognized templates, an
empty list, or objects outside the requested namespace. This is a point-in-time
inventory of the listed API objects. It does not prove that images can be pulled,
cover chart defaults not materialized in these objects, or guarantee the
namespace stays unchanged after capture.

Resolve source digests through the approved Harbor proxy project and hash
the exact manifest bytes. Pass Harbor `repo@sha256` addresses to Skopeo,
which rejects combined tag/digest addresses. Preserve historical pinned digests
when a mutable tag has moved. Each repository/tag has one catalog alias;
additional old digests use digest-only sources. Never import private artifacts
into the mirror project.

The Harbor 2.15.4 prerequisite adds all nine coupled component digests while
retaining the active 2.15.2 entries. The protected full-catalog publisher
requires fresh authenticated pulls of those digests before merging a Harbor
2.15.4 consumer. This catalog change does not alter running Pods. The consuming
upgrade must verify that the singleton nginx Deployment retains a rolling
update that keeps Harbor reachable during its replacement image pull.

The chart uses `Recreate` for the registry Deployment. Before merging the
consumer, pre-pull its 2.15.4 registry and registryctl images onto every Talos
node so replacement does not need the registry being stopped. Complete the
fixed Harbor publisher and fresh authenticated pulls first. On reviewed
`main`, use the repository-owned operator command with a private Talos client
config and the exact full `main` SHA:

```sh
for node in 10.1.0.199 10.1.0.200 10.1.0.201 10.1.0.202; do
  python3 -I scripts/talos-harbor-mirrors.py --node "$node" \
    --talosconfig ~/.talos/config --prepull-registry-runtime \
    --execute --expected-sha '<reviewed-main-sha>'
done
```

The command pulls only the two reviewed digest pins into each CRI cache and
checks the cache alias after each pull. Re-run it without `--execute` just
before the consumer merge; all four nodes must report both pins cached.
Re-pull a missing pin before proceeding. Cache verification does not establish
rollout health.

## Bootstrap and recovery

Harbor depends on Kubernetes networking and ingress. Use the approved manual
upstream exception only for first bootstrap or disaster recovery, limited to
the affected nodes and reviewed bootstrap image digests. Restore normal Harbor
pulls as soon as the registry serves verified copies. Routine pulls use Harbor.
If Harbor is unavailable before planned Registry or Jobservice maintenance,
postpone the maintenance. Never use the direct Docker Hub maintenance pre-pull
to work around the registry or strict mirror gates.

All three External Secrets components use the same pinned image through
Harbor. Follow the [manual ESO bootstrap and disaster
recovery procedure](repo-rules.md#external-secrets-bootstrap-and-disaster-recovery)
to render all three repositories upstream at the current main tag/digest
when Harbor cannot start. Retain TLS validation, CRDs and Secrets. The main
reconciler uses `Recreate` and native election with its existing RBAC; keep
admission online and verify a renewing replacement Lease and fresh secret
reconciliation before releasing the hold.
For offline recovery, the trusted chart archive and compatible independent
Talos cache must cover the exact GHCR recovery reference, its platform, config
and every layer; a cached Harbor reference alone does not prove that path.
First installation uses the full verified upstream render. Existing-cluster
recovery changes only failed components, one at a time, under the Argo hold.
Restore the selected components to their normal Harbor references after full
pull and admission checks, then verify exact GitOps reconciliation before
releasing the hold. Never disable admission to break the bootstrap cycle.

### Multus and Istio traffic bootstrap images

The Multus Application still uses the [upstream base](../../clusters/homelab/platform/multus/kustomization.yaml).
The [upstream OnDelete overlay](../../clusters/homelab/platform/multus-on-delete/kustomization.yaml)
holds automatic DaemonSet restarts. The [Harbor overlay](../../clusters/homelab/platform/multus-harbor-staged/kustomization.yaml)
inherits that hold and changes only the registry path for the installer and
daemon. Both use the tag and digest from the upstream base. Renovate
tracks that base and excludes the path-only overlay from version updates.
The catalog check renders the overlay to verify inherited image digests. A
missing image, an unpinned result or an unknown digest fails validation.

The [Istio stack](../../IaC/homelab/us-west-2/apps/istio/stack.hcl) still selects
`upstream` for CNI and ztunnel. Each has separate `upstream-on-delete` and
`harbor-on-delete` modes. The registry-only change retains the current
component tag and digest. Renovate tracks the Istio charts.
The version-matched [platform maintenance sequence](../../scripts/config/platform-maintenance.json)
owns promotion of each chart and image combination.

Harbor depends on the pod network and its ambient registry listener. Before
activation, require the [independent Talos boot qualification](#independent-talos-boot-qualification)
and the protected full-catalog receipt for these exact artifacts. Verify
independent recovery of the exact upstream and Harbor reference names and
content on the installed Talos version. Prove a complete Harbor pull with the
existing node reader while direct upstream access is blocked. Keep registry
TLS and admission checks in place.

The [strict mirror guard](../../scripts/talos-harbor-mirrors.py) currently rejects
Harbor routes for bootstrap images, including Multus, Istio CNI and ztunnel.
The cache verifier and isolated boot receipt cannot yet satisfy that guard.
Keep activation held until the guard can verify matching independent recovery
evidence. Apply the same hold to static control-plane images. Their current
Kubernetes tags need immutable Harbor artifacts, and the existing bootstrap
tag lock covers a later release.

Before the first reviewed activation, hold Application sync and verify the
upstream `OnDelete` DaemonSet strategy with the existing images. Stage the
Harbor selection for one daemon at a time. Restart only its Pod on the
selected node and verify the expected image digest, fresh primary Pod
creation, a secondary Multus attachment, DNS, Kubernetes API and an
authenticated Harbor pull. For Istio CNI and ztunnel also check ambient
enrollment and a new HBONE connection. Verify each node before proceeding.

On failure preserve the sync hold and revert to the upstream `OnDelete`
selection. Restore only the affected node through authenticated direct LAN
access and the independently verified cache or recovery media. Check Pod
creation, secondary attachments, ambient traffic and the Harbor auth
challenge before releasing the hold. Retain the upstream artifacts until
recovery passes.

### Static control-plane image pulls

The [Kubernetes 1.34.11 offline render](../../clusters/homelab/talos/patches/kubernetes-1.34.11.yaml)
records the registry.k8s.io references for the API server, controller manager
and scheduler. Talos generates these static Pods and kubelet pulls through
the node's registry configuration. Keep the existing references and
[node registry reader](#private-talos-registry-route). Static Pods cannot
use Kubernetes Secret references. [Kubernetes static Pods](https://v1-34.docs.kubernetes.io/docs/tasks/configure-pod-container/static-pod/).

For a strict mirror cutover, the full-catalog receipt and immutable Harbor
aliases must cover the three current tag-only requests at the digests in the
[mirror catalog](../../scripts/config/harbor-images.json). The existing
[bootstrap tag lock](../../clusters/homelab/apps/harbor/bootstrap.py) is held
and scoped to the later v1.35.9 release. Use the normal node route and
correlate fresh CRI fetches of each exact component with Harbor records.
The system-namespace pause probe covers the registry route only.

The [strict rollout guard](../../scripts/talos-harbor-mirrors.py) rejects any
bootstrap reference whose declared route includes Harbor. The offline
cache verifier reads image bytes, and the guard has no input for that proof
or the isolated boot receipt. Before enabling strict mirrors with the
Talos local cache, extend the existing guard through reviewed delivery to
require a matching per-node cold-boot and cache receipt. Keep strict
mirrors held while this verification path is absent.

### Independent Talos boot qualification

All four Talos `v1.11.3` nodes have provisioned `EPHEMERAL` volumes. The
[December 15 readback](https://github.com/Stuhlmuller/homelab/issues/2467)
found less than 3 MiB outside the reported partitions on each system disk.
The image cache was disabled with copy skipped, zero roots and no
`IMAGECACHE` volume. Leave the disks intact. Keep one verified recovery
archive on QNAP for the operator to retrieve over the LAN. Use existing
independently bootable Talos media for the rehearsal.
The Talos image cache controller discovers local
`TALOS_` ISO/vfat media or an `IMAGECACHE` partition. The QNAP share is the
archive location.

Repeat the read-only sizing check from an authenticated operator host.
Set `node` to the direct LAN address of one node at a time.

```sh
talosctl -e "$node" -n "$node" get imagecacheconfig
talosctl -e "$node" -n "$node" get volumestatus
talosctl -e "$node" -n "$node" get disks
talosctl -e "$node" -n "$node" get discoveredvolumes
```

Match the parent of `EPHEMERAL` to the disk. Use `-o json` for byte counts.
Subtract the sizes of its immediate partitions from the disk size, counting
each partition once. This upper bound includes partition metadata and gaps.
Space inside an existing filesystem cannot host another partition. Stop if
the parent or partition mapping is ambiguous.

1. From reviewed `main`, use the operator's Kubernetes context for this
   cluster and the privately retained active Talos machine config for each
   node. Run this read-only inventory for each config and keep the output
   outside Git.

   ```sh
   python3 -I scripts/talos-harbor-mirrors.py \
     --bootstrap-inventory /absolute/private/active-machine-config.yaml
   ```

   The report uses the same bootstrap inventory as the strict mirror guard.
   It derives worker identity from each active config's hostname. `acer` is
   accepted without a hostname only for the controlplane config whose
   `cluster.controlPlane.endpoint` exactly matches the canonical API endpoint
   from the [Talos node inventory](../../scripts/talos-harbor-mirrors.py).
   Wrong roles, endpoints, missing worker
   hostnames, and unknown names fail closed.
   In `kube-system`, require the full DaemonSet list to match Cilium,
   Envoy and Multus. Include the Cilium operator and CoreDNS Deployments.
   Stop on a missing or unexpected DaemonSet, including a restored Flannel
   or kube-proxy. Reconcile network ownership before retrying. After a
   network rollback, use the reviewed inventory for that earlier topology.
   Inventory success alone cannot qualify a cold start.
   It validates controller and hook identities and lists each regular and
   init container slot with its exact requested reference. It uses the
   supplied Talos config for configured system images and matching client
   defaults for omitted fields. Worker configs do not add unset control-plane
   images. Update the declared inventory and capture it again when the
   bootstrap dependency set changes, including a CNI migration.

   Compare requests with `talosctl images list` and
   `talosctl images list --namespace system`. Resolve and verify the digests
   behind tag-only requests. On Talos 1.11.3 the client defaults include
   Kubernetes v1.34.1, while the installed Kubernetes components request
   v1.34.11. Resolve any discrepancy against the running version before
   building media. Check the installer separately and include the
   retained recovery Core image, any recovery-only aliases, matching
   configuration, and storage recovery material.
2. Record a private reviewed JSON digest map from trusted image metadata
   independent of the cache. Set `installer` to the installer reference and
   include that reference under `images`. Verify the installer provenance
   and version separately. Its request must be distinct from any running
   workload or system image. Each `images` key is an exact
   requested reference and its value is the independently verified top-level
   `sha256:` digest. Include every reference from all four reports and every
   recovery-only alias, including the retained Core image. Keep each alias as
   its own key when requests use different repository names or tags.

   ```json
   {
     "installer": "factory.talos.dev/metal-installer/<schematic>:v1.11.3",
     "images": {
       "factory.talos.dev/metal-installer/<schematic>:v1.11.3": "sha256:<reviewed installer digest>",
       "registry.k8s.io/pause:3.10": "sha256:<reviewed pause digest>"
     }
   }
   ```

   Verify from the read-only ISO or USB mount using the unpacked
   `imagecache` directory that contains `manifests/` and `blob/`.
   `talosctl images cache-create` produces an OCI wrapper. The verifier
   reads the filesystem layout that the Talos registry actually serves.

   ```sh
   python3 -I scripts/talos-harbor-mirrors.py \
     --verify-bootstrap-cache /absolute/private/mounted-iso/imagecache \
     --inventory /absolute/private/acer-inventory.json \
     --inventory /absolute/private/zimaboard-0-inventory.json \
     --inventory /absolute/private/zimaboard-1-inventory.json \
     --inventory /absolute/private/zimaboard-2-inventory.json \
     --digest-map /absolute/private/reviewed-digests.json \
     --require-reference "$approved_harbor_ref"
   ```

   Set `approved_harbor_ref` to an exact reference from the proposed workload
   render. Repeat the option for each changed or recovery-only name that must
   be present. Keep earlier upstream names in the digest map. The option
   requires those reference keys even when the active inventories still
   request upstream names. It verifies their registry paths and bytes through
   the same checks. Omit the option when verifying only the supplied inventory
   and digest map.

   The verifier requires exactly one report for `acer` and each of the three
   `zimaboard` workers, with node identity and machine role matching. It takes
   the union of those inventories plus the installer and recovery aliases
   and verifies them against one cache. The command uses filesystem reads
   without a registry or cluster login. It hashes the top-level manifest and
   any tag alias, verifies the selected `linux/amd64` manifest, and checks the size
   and SHA-256 of the config and every layer. An image index must identify one
   compatible manifest. Each checked path must contain regular files under
   the cache root without symbolic links. Talos 1.11.3 prepends its loopback
   registry when the local image cache is ready and preserves `skipFallback`.
   See the [Talos 1.11 image cache guide](https://docs.siderolabs.com/talos/v1.11/configure-your-talos-cluster/images-container-runtime/image-cache),
   [cache layout](https://github.com/siderolabs/talos/blob/v1.11.3/pkg/imager/cache/cache.go#L110-L210),
   and [resolver configuration](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/cri/registries_config.go#L88-L114).
3. Rehearse on an isolated system with empty `system` and `cri` image stores,
   Harbor unavailable at startup, and upstream registry access blocked. Record
   cache readiness and the expected root with `talosctl get imagecacheconfig`,
   local pulls with `talosctl logs registryd`, and recovery through control
   plane, networking, and a healthy Harbor registry challenge. Use the same
   verified media for serial rehearsals and record the tested node role,
   Talos release, configuration revision and media digest. The byte check
   covers every node's requested images. Boot readiness still requires an
   isolated cold start with a Talos-readable local cache. Preserve live node
   caches and disks.

Keep strict mirrors held until the independent bootstrap guard passes and the
reviewed publication bundle has its separate protected full-catalog receipt.
The current apply guard rejects Harbor-dependent bootstrap routes. It has no
mechanism to consume the cold-boot evidence or the cache verification result.
A reviewed guard change must bind that evidence to the selected node,
recovery medium, current inventory and proposed mirror configuration.
Do not bypass the guard, change `skipFallback`, or use the Harbor readback
summary as publication evidence.

For PostgreSQL maintenance, the staged
[Helm values](../../clusters/homelab/apps/harbor/maintenance-fence.values.yaml)
stop Core, Registry, Jobservice and the database exporter. The
[Kustomize component](../../clusters/homelab/apps/harbor/maintenance-fence/kustomization.yaml)
suspends the database and scan CronJobs and skips the bootstrap and initial
backup hooks while PostgreSQL stays running. The maintenance revision selects
both inputs together in the Harbor Application. The repository's Harbor check
renders both modes and verifies the fenced workloads, schedules and hooks.
The live cutover must verify the reconciled fence before transferring data.
Restore both source inputs together after the database and registry blob pair
is ready for service.

The system-node-critical Multus DaemonSet uses the same GHCR digest with
`IfNotPresent` for its installer and daemon. Include both image slots in the
cold exercise because Harbor Core needs pod networking. After recovery,
verify Multus readiness on every node and an HTTP 401 registry authentication
challenge.

During the November 30 recovery, Harbor Core ran on `zimaboard-0` using the
custom image already in its CRI cache. The historical ECR cold-pull proof
qualified a single Core image on one worker.

### Private Harbor Core publication

Every protected `main` push checks the
[Core publication inputs](../../scripts/ci/harbor-core-scope.py) against earlier
successful runs. The check uses the job's short-lived GitHub token with
only `actions: read` to list runs and their jobs. Shared runners exhausted
the anonymous request quota. The comparison step alone receives `GH_TOKEN`.
Git commands and redirected requests do not inherit it. A missing token
stops the check before any HTTP request. There is no registry access.
The comparison requires a full checkout, an ancestor with matching inputs and
a completed scope check plus either both publication jobs successful or
both skipped. Core authenticates the run-history request with the existing
`actions: read` token. NOFX uses public run history without new token
permissions. Missing or unavailable history never supplies evidence to skip.
A completed attempt can establish that an identical artifact already exists
even when known control-only paths changed. Those paths still fence any new
publication. The shared classifier keeps unknown paths, signing inputs and the
publisher workflow in both comparisons.
The [workflow runs API](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)
can omit a recent success when filtered by status. Read up to 100 main pushes
and select the 20 most recent completed successes locally. If none supplies
matching evidence, build again. A metadata error fails the check.
The scope step retries transport failures and HTTP
502, 503 and 504 twice unless GitHub signals a retry delay or exhausted quota.
Check the reported failure category before rerunning the current revision.
For a rate limit, wait for the [GitHub API limit](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
to reset. For checkout or push context errors, verify the exact main commit
and workflow ref. Never use a missing response as evidence to skip a build.

Core and NOFX build the signed event commit. The publication source guard
checks every intervening commit on canonical `main`. Regular additions or
edits to the root README and authored OpenWiki documentation are independent. Core
also excludes the NOFX recipe, and NOFX excludes the Core recipe. The guard
treats all other paths as inputs, including shared tooling, signing, policy
and deployment. Deletions, renames, mode changes, missing history and
divergence block publication. Both push workflows run source selection on
every main push, so a newer change that invalidates a run can trigger its
replacement. The mutable mirror canary and existing dispatch paths still
require the exact current tip.

The pinned signer check and publisher fixtures run before Core joins the
writer queue. The protected job builds and audits the exact runtime before
credentials, then publishes, pulls, signs and verifies the digest. NOFX runs
patch checks and publisher fixtures before the lock and builds the image
pair once inside it. The repository is public. Private image archives stay
on their build runners.

After signature verification, Core rechecks source freshness before
promoting the digest to `harbor.stinkyboi.com/homelab/homelab-harbor-core:stable`.
An ancestor can promote only when the existing stable digest carries a
verified signature and an event revision that is an ancestor of the
publishing event. A legacy stable target without a revision label needs an
exact-tip publication to establish the first revision. The publisher verifies
alias readback and rechecks freshness before emitting the receipt. A Git ref
and Harbor registry write are separate operations. A merge during an
in-flight upload can leave an event-tagged digest without a successful
receipt. Use the replacement run for acceptance.

The publisher checks the digest-qualified reference against the exact
revision and encrypts it for the enrolled operator before it leaves the
publishing step. The public Actions artifact contains ciphertext only.
An operator with that key can verify a successful publication locally.

```sh
umask 077
receipt_dir="$(mktemp -d)"
gh run download "$publication_run" --repo Stuhlmuller/homelab \
  --name "harbor-core-published-image-$reviewed_sha" --dir "$receipt_dir"
gpg --decrypt "$receipt_dir/harbor-core-published-image.gpg" |
  grep -Ex "harbor[.]stinkyboi[.]com/homelab/homelab-harbor-core:homelab-$reviewed_sha@sha256:[0-9a-f]{64}"
```

Keep the decrypted reference private. Check the registry digest and signature
before consumption. Publication alone leaves running Core unchanged. If
promotion fails during the write or readback, the workflow withholds the
receipt. Verify the alias and signature before retrying because the registry
can commit a write even when the client reports a failure.

To stop alias updates after a regression, revert the promotion through a
protected PR and retain the commit-tagged signed images and receipts. An
authorized registry operator can restore the alias to the previous signed
digest after verifying a complete pull and its signature against the reviewed
key. Confirm the alias resolves to that digest. Apply the manual recovery path
below when Harbor itself is unavailable.

For a fresh recovery image follow the
[manual Core procedure](repo-rules.md#harbor-core-bootstrap-and-disaster-recovery).
The independent ECR repository and its runtime reader remain for manual
bootstrap and disaster recovery. Keep their existing images and publication
receipts. `scripts/harbor-full-sync.py --bootstrap-pull-run` continues to verify
those historical ECR receipts and can perform the scoped cold-pull proof. It
does not publish images. Do not use a Harbor publication artifact as an ECR
receipt.

For an unavailable Harbor, the reviewed rollback patch restores direct upstream
endpoints without requiring Harbor or a successful publication run:

```sh
python3 -I scripts/talos-harbor-mirrors.py --node 10.1.0.202 --rollback
python3 -I scripts/talos-harbor-mirrors.py --node 10.1.0.202 --rollback \
  --execute --expected-sha "$reviewed_sha"
```

Rollback uses the same explicit `--talosconfig` selection (default
`.talos/talosconfig`), authenticates directly to Talos and verifies its boot
identity; it does not require Kubernetes API availability or a Ready node. Exact-main
verification still requires GitHub access. Apply only through this validated
repository-owned path. Retain mirrored blobs;
rollback changes image transport, not workload versions or stored data.

Sources: [Talos 1.11 Harbor mirror configuration](https://docs.siderolabs.com/talos/v1.11/configure-your-talos-cluster/images-container-runtime/pull-through-cache),
[Harbor proxy-cache behavior and retention](https://goharbor.io/docs/2.14.0/administration/configure-proxy-cache/).

## Mastodon publication scope

The full catalog includes the four reviewed Mastodon runtime images in
`scripts/config/harbor-mastodon-images.json`: official web/Sidekiq, streaming,
PostgreSQL 18, and Redis 7.4. This is the entire new workload image set, including
migration/bootstrap/backup reuse. The full-catalog run checks every platform, source tag and digest
alias with an authenticated pull from Harbor. No caller-supplied repository, digest,
manifest, or destination is accepted.

The inventory gate compares the scope with the rendered Mastodon overlay once
that consumer exists. Before onboarding, it compares all four fixed version tags
against the full reviewed catalog. Runtime version changes must update the
publication scope in the prerequisite change before the consumer reaches main.
Existing shared platform dependencies keep their own publication ownership.

### Mastodon 4.7.4 security prerequisite

The full catalog additionally retains official 4.7.4 web and streaming index
pins before any runtime change. The owner authorized a one-time seven-day
image-age exception for this security release on October 29, 2026.
The fixed Mastodon scope remains bound to the running 4.7.3 overlay, so verify
these staged pins through the automatic full-catalog run on protected `main`.
Require complete destination pulls and fresh child scan review before
merging the consuming patch. Catalog entries alone do not prove availability
or authorize deployment; require fresh database backup and recovery evidence.
Other image-age policy, routes and persistent data remain unchanged.

## Publication queue boundaries

Custom images and Helm charts share
`harbor-packages-production` with GitHub Actions `queue: max` and cancellation
disabled. Up to 100 writers can wait. GitHub cancels new arrivals at that
limit. The queue orders by arrival, so the publisher also checks event
freshness under the lock. In-flight runs from older workflow revisions can
still have the previous single-pending behavior until they drain.
[GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)

The December 20 baseline had 108 queued and 26 pending runs. Across 12
successful main `repo` jobs, median runner wait was 67 seconds, median
runtime was 13m46s, and the offline step took a median 10m42s. The stale NOFX
run waited 7m32s between preflight and publication. It spent 75 seconds on the
duplicate build and 94 seconds on publication fixtures inside the lock.
Compare these steps, queue time, and total completion time separately on
successful post-change runs. [NOFX baseline run](https://github.com/Stuhlmuller/homelab/actions/runs/50583433977)

For a cancelled writer, inspect the newer runs for a replacement and verify
its digest receipt. If the reviewed event is still eligible and no replacement
exists, wait for capacity and rerun the original workflow with
`gh run rerun <run-id>`. If the event fails freshness, use the newer protected
push. Reverting the implementation requires a reviewed PR. Recheck the
shipping source and obtain a successful digest receipt after reverting.

A protected-main push or scheduled run divides the reviewed catalog into
serial production jobs with at most seven references each. The planner rounds
the catalog size divided by seven up to get the job count. The verifier assigns
entries by their zero-based index modulo that count, so each source appears
exactly once. Each job has a six-hour runner budget and repeats the source
checks before loading credentials and reading Harbor. Every job verifies its
ordered source list and finishes fresh authenticated pulls before recording
digests. The run earns a full receipt only when every planned job succeeds.
Use **Re-run failed jobs** to retry a failed part at the
same event revision. If publication inputs changed, a new protected-main push
or the scheduled run checks the new bundle. Mirror pushes use the existing
path filters. A change outside those filters can stop a stale verification,
with the weekly schedule supplying the replacement.

## Publication failure diagnostics

The mirror workflow keeps transport and registry logs private. On failure it
prints only the publisher's fixed source, phase, exit status, and category fields
when the publisher matches the reviewed checksum pinned in the workflow. Update
that pin with publisher changes; the offline publication test checks this
contract. A stale pin suppresses the safe summary as well as private logs, leaving
only a generic failure. Never print the private log to recover missing context.

Private multi-image jobs open a fresh Kubernetes port-forward before each
image after the first. A push that fails with a recognized connection or TLS
timeout can retry once on a new forward. The publisher verifies the Harbor
HTTPS registry challenge and checks that the run still matches current `main`
before repeating the same push. Authentication, registry and content failures
stop publication. Only fixed failure messages leave the Docker output buffer.
Completed registry layer uploads alone do not earn a receipt. Every image must
pass digest readback, a complete authenticated pull and signature verification.

## Duplicate-index publication failure

On October 11, 2026 UTC, full-catalog runs `38108370598` and `38117127796`
failed on the pinned LiteLLM database index
`sha256:3305291fc9fa1b53196e21567a97f4c51e3a38bdc4e19704e38a551ee7712cd8`.
Its eight descriptors reference four child digests twice. The second failure
correlates with Harbor PostgreSQL's `unique_reference` violation at
`08:53:38.389Z`; registry child writes succeeded but the parent was unavailable.
This matches [upstream Harbor issue #16718](https://github.com/goharbor/harbor/issues/16718).
A fresh full-catalog attempt on October 19 (`39190983355`) reached the same
pinned index and PostgreSQL constraint while its child writes succeeded.

The source index lists the same Linux amd64 child digest
`sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8`
twice. An anonymous GHCR GET verified the child manifest's bytes against that
digest; all four observed Kubernetes nodes were Linux amd64 on October 19.
The fixed `litellm` mirror scope copied and completely pulled that exact child
without changing the running LiteLLM workload. It passed on exact `main`
`0183db1cfb860609e665532aa5642341e890b429` in
[protected run `39210811031`](https://github.com/Stuhlmuller/homelab/actions/runs/39210811031),
including the source manifest digest and a fresh authenticated Harbor pull.

The separate consumer/catalog PR pins LiteLLM to the verified child and removes
the failing index from the full catalog. That pin retains the image these nodes
select but excludes arm64 and attestation descriptors; re-evaluate it before
adding arm64 nodes. The full-catalog receipt is required for strict Talos
mirrors. Wait for the protected-main run after the consumer/catalog PR merges,
and keep T004 pending until it passes.

Do not alter the live database schema to bypass this failure. Keep the
Traefik pause probe in the verified inventory.
Node hostname migration still requires successful native pulls from every node.
Cluster-wide `skipFallback` mirrors remain gated on successful full publication.

## Custom-image publication acceptance

The fixed custom-image publisher completely downloads each pushed private
Harbor digest into a fresh temporary directory using its project-scoped pull
permission, preserving all manifests and blobs. It verifies the downloaded root
manifest against the pushed digest before creating the signing Job or emitting
consumer references. A missing blob, failed download or digest mismatch stops
publication acceptance and withholds signing/output references. This verifies
transport completeness; private vulnerability review and original workload
behavior remain separate release gates.

## Homepage publication scope

Verify the pinned Homepage image in the full catalog on reviewed main.

The scope selects the exact Homepage v2.8.0 image from the full catalog.
Require the workflow's complete authenticated pull before merging the cutover.

## AFFiNE publication scope

Verify AFFiNE 0.27.4 in the full catalog on reviewed main.

The scope selects the exact digest used by the AFFiNE application and migration
container. Require the workflow's complete authenticated Harbor pull before
merging the rollout.

## Argo CD patch publication scope

Verify Argo CD v3.4.14 in the full catalog before upgrading the controller.

This artifact-specific check verifies the exact v3.4.14 manifest and
completes an authenticated Harbor pull. Keep v3.4.2 available for rollback.
[Issue #1948](https://github.com/Stuhlmuller/homelab/issues/1948) requires a
successful full-catalog protected-main publication before the reviewed
bootstrap apply. Confirm the patched components are ready after apply.

## Cleanuparr publication scope

Verify the Cleanuparr 2.11.3 multi-platform image in the full catalog before
registering the consuming workload. Require an authenticated Harbor pull.

The upstream index includes Linux amd64 and arm64. This prerequisite changes
no running workload or cleanup policy.

## Maintainerr publication scope

The full catalog includes the Maintainerr workload image and
its BusyBox init container. The publisher checks both pins against the full
inventory and verifies each image with an authenticated pull from Harbor.

## Sure

The full catalog includes the pinned Sure, PostgreSQL, and Redis
images. Require a fresh authenticated Harbor pull for all three entries.

## Namespace pull readers

The [External Secrets application](../../clusters/homelab/apps/external-secrets/kustomization.yaml)
assembles project readers per namespace under `readers/`. Each entry uses
one existing pull-only robot and scopes Docker credentials to its project.
Keep the name and SSM path paired in the Conftest reader allowlist.
Before changing a workload, check `kubectl get externalsecrets -A` for
`SecretSynced` and Ready. Reference only the required reader in the Pod.
Roll back workload image paths before dropping an unused reader.

## Signing job pulls

The signing Job pulls all three Cosign containers from `proxy-ghcr`.
Verify the Harbor namespace GHCR reader is Ready before publication.
Harbor Core publication keeps its dedicated Chainguard signer for bootstrap.
