---
type: runbook
title: "Kubernetes images in Harbor"
description: "Kubernetes images in Harbor for the homelab."
tags: [homelab, guides]
sources:
  - id: openwiki-source-bd0dc1da2dcc48afa7a27301
    resource: repo://clusters/homelab/apps/adguard/deployment.yaml
  - id: openwiki-source-b6218d6203a80e0d2d32415d
    resource: repo://clusters/homelab/apps/external-secrets/isolated-readers.yaml
  - id: openwiki-source-dbbad0414524c1e2b9ef8a5b
    resource: repo://clusters/homelab/apps/harbor/maintenance-fence.values.yaml
  - id: openwiki-source-8de35b16bb86cac5683dc14a
    resource: repo://clusters/homelab/apps/harbor/maintenance-fence/kustomization.yaml
  - id: openwiki-source-93cb1122cf4864509263c603
    resource: repo://clusters/homelab/apps/harbor/pvc.yaml
  - id: openwiki-source-10ca720e1861e6c4951fb29b
    resource: repo://clusters/homelab/apps/harbor/runtime/postgres.yaml
  - id: openwiki-source-c0bc3ddad922389c4ed7d0f5
    resource: repo://clusters/homelab/apps/harbor/runtime/reconcile_registry.py
  - id: openwiki-source-738da32a5c98c5c0390c9a2f
    resource: repo://clusters/homelab/apps/harbor/values.yaml
  - id: openwiki-source-3a727494f93122c71dfaca09
    resource: repo://clusters/homelab/apps/mastodon/owner-job.yaml
  - id: openwiki-source-30d84870eadd1257533db780
    resource: repo://clusters/homelab/apps/mastodon/prepare-database-job.yaml
  - id: openwiki-source-fb0aeffb62ad809556385449
    resource: repo://clusters/homelab/apps/mastodon/redis.yaml
  - id: openwiki-source-b7405e9378d7ba0db53f8842
    resource: repo://clusters/homelab/apps/mastodon/workloads.yaml
  - id: openwiki-source-5cd0ad53b3666f8525ff1c75
    resource: repo://clusters/homelab/platform/envoy-gateway/values.yaml
  - id: openwiki-source-849d359e3ab38b880496cf00
    resource: repo://clusters/homelab/platform/image-policy/images.json
  - id: openwiki-source-328cec1e45e1e9c8afb2dc03
    resource: repo://clusters/homelab/platform/multus-dhi-staged/kustomization.yaml
  - id: openwiki-source-a9966080977199d451719c53
    resource: repo://clusters/homelab/platform/multus-on-delete/kustomization.yaml
  - id: openwiki-source-971338758b49abe187a243c6
    resource: repo://clusters/homelab/platform/multus/multus.yaml
  - id: openwiki-source-eea58e4b9989eb27b14064c2
    resource: repo://clusters/homelab/talos/patches/harbor-mirrors-rollback.yaml
  - id: openwiki-source-712e4bb08269365e0892eba9
    resource: repo://clusters/homelab/talos/patches/harbor-mirrors.yaml
  - id: openwiki-source-e92c96f4bbaf34c13dc8939e
    resource: repo://IaC/homelab/us-west-2/apps/harbor-runtime/stack.hcl
  - id: openwiki-source-d77fd51cfea5b4002c088f34
    resource: repo://IaC/homelab/us-west-2/apps/harbor/stack.hcl
  - id: openwiki-source-9c3fe2e8035c7eb9d09bfd26
    resource: repo://IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl
  - id: openwiki-source-7baa45c0aaed0e07ebc5a7ed
    resource: repo://IaC/homelab/us-west-2/apps/platform-multus/stack.hcl
generated: { by: "codex", at: "2027-01-01T00:41:58.782Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-01T00:41:58.782Z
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

External Secrets stages the Docker Hub reader for Envoy Gateway in `envoy-gateway-system`.
Verify its ownership and an authenticated pull in that namespace before
changing the controller, certificate Job or generated gateway images.

The Envoy Gateway chart sets the reader globally for the controller,
certificate Job, generated proxies and optional rate limiter. Image Updater
tracks the Gateway and Envoy images through the Docker Hub proxy. Keep
manual sync and check the chart and CRD versions together before adoption.
The platform maintainers review the inactive rate limiter pin against the
chart default with each chart upgrade. Verify pull events as well as digests
because the runtime may report a previous mirror name for identical content.

The AgentBox foundation owns the storage reader because only its pilot
project can deploy it. Sync that reader before updating the provisioner.

Public mirroring uses the [production-only Tailscale HTTPS path](harbor-tailscale-production.md).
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

The Python Alpine import is paused. AdGuard pulls the pinned Alpine image through
`proxy-dockerhub`. The disabled rule uses Harbor’s native Registry V2 adapter
with the exact `library/python` repository on `registry-1.docker.io`. The
Docker Hub adapter enumerates the whole library namespace and anonymous
pagination fails on page two. Core discovers the tag. Jobservice needs
separate HTTPS access to the registry, token service and blob CDN to copy it.
Keep the Docker Hub proxy project unchanged.

Robot credential refresh uses one PATCH request with a 30-second transport
timeout. Replication policy requests also allow 30 seconds because scheduled
imports can delay responses. The PostSync Job bounds all attempts together
at 20 minutes. Other bootstrap API calls, including readiness checks, keep their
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

A retained Harbor version uses the digest hex as both tag and pinned digest.
An upstream `python:latest@<old-digest>` request can still map to its immutable
mirror reference when the digest is retained. `python:latest` maps to the
current reviewed digest. A direct Harbor `:latest@<old-digest>` reference is
outside the admission allowlist after the alias moves. Use the retained
digest-tagged reference for that version. Only the current tagged Python and
curl rows select native imports.

Harbor pulls the enabled bootstrap images listed in `DHI_CHANNELS` in
`clusters/homelab/apps/harbor/runtime/reconcile_registry.py` hourly. The paused PostgreSQL rule
covers `17-debian13` and `18-debian13`. The paused pgvector rule covers
`pg16-debian13` and `pg17-debian13`. Argo CD stays on the 3.4 series for
chart compatibility.
Deployment digests stay pinned. After rotating the read-only Docker token
in SSM, allow up to one hour for `harbor-dhi-pull` to refresh and four more
for `harbor-dhi-sync` to update the registry credential and reconcile rules.
Removing an entry leaves the existing Harbor rule in place. Disable that
rule separately when retiring a channel.

Paused native Chainguard replication rules cover
`cgr.dev/chainguard/python:latest` and `cgr.dev/chainguard/curl:latest`, mapped
to private `homelab/chainguard/python:latest` and
`homelab/chainguard/curl:latest` repositories. Before resuming imports,
verify provenance against current `main`. Bind the receipt to the per-image import contract including the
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

Talos/containerd redirects upstream image pulls to the normal Harbor `mirror`
project. Repository and Pod image names retain upstream provenance; their bytes
come from `harbor.stinkyboi.com/mirror/<upstream-registry>/<repository>`.
This covers Helm defaults, init containers, hooks, injected sidecars,
operator-created Pods, Kubernetes static Pods, pause, kubelet and etcd without
adding an admission webhook or rewriting controller-generated resources.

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
deletion. It is separate from Harbor proxy caches.

**Publication hold.** [PR #2984](https://github.com/Stuhlmuller/homelab/pull/2984)
removed `harbor-mirror.yml` and the Talos apply helper. The workflow and
batch instructions below describe the former process. Do not use an old
run to authorize new mirrors. A protected replacement must verify the
current reviewed catalog against Harbor before activation.

Every digest-named tag and reviewed source alias must already
resolve to the catalog digest. The verifier uses the project reader to pull
every platform into a fresh temporary directory. Missing artifacts, tag
mismatches and incomplete reads stop verification. The runner cannot fetch
missing images from upstream or repair an alias. Supply missing content
through an approved Harbor project and verify its source and destination
digests before retrying. Leave the consumer unchanged if no approved
project supports the source.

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

1. Merge the bootstrap, inventory, publisher and unapplied Talos patches through
   normal signed-commit, review and CI gates. The reviewed Stage A saved plan has
   created and metadata-verified the independent mirror reader SSM parameter.
   This consumer revision advances `harbor-secrets` to `v4`; wait for External
   Secrets to reconcile it and Harbor's PostSync bootstrap to finish
   Synced/Healthy before publication. The parameter alone does not create a
   Harbor robot, enable authenticated receipts, or change Talos.
2. Review the catalog and verifier together. Inspect the protected workflow,
   revision and reported scope before relying on a receipt. Stop if the
   workflow or catalog is absent from the reviewed revision.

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
   /var/lib/postgresql/18/docker data directory. Harbor retains the 18.6-bookworm
   bootstrap digest and follows the `18-bookworm` channel for updates.
   Publish and inspect fresh scan results before changing the Mastodon consumer.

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

3. After a successful full-catalog publication, materialize the fixed mirror
   reader credential into an existing owner-only directory outside every Git
   checkout. Use a named AWS profile with only this parameter's declared read
   grant; never pass the password through an argument or environment variable.

   The command writes only
   `/path/to/private/harbor-mirror/harbor-mirror-registry-auth.json` at mode
   `0600`. It verifies exact current `main` before and after SSM read.

4. Hold activation. The former Talos mirror helper is absent. Require
   reviewed current main, full publication evidence, verified reader auth,
   the [private route](#private-talos-registry-route) and
   [independent recovery](#independent-talos-boot-qualification).
5. Require Talos 1.11.3 strict metal validation with an explicit private
   client file. Limit changes to owned mirrors and Harbor reader fields.
   Preserve additional documents and check active and persistent state as
   described below. Require no reboot, no drain, unchanged boot identity
   and Ready status after each node. Proceed in order .202, .201, .200,
   .199. Stop on the first failure.
6. Compare the [effective resolver](https://github.com/siderolabs/talos/blob/v1.11.3/pkg/machinery/resources/cri/registries_config.go)
   with the reviewed patch. Set `node` to one LAN address and `client` to
   the absolute Talos client path. Use the development shell's yq and jq.
   Run in a separate shell without tracing. Never dump the machine
   configuration for this check. Parser diagnostics can include the input,
   and the registry resource can contain credentials. The check emits only
   a boolean. Any nonzero exit or missing output fails the check.

   ```bash
   set -euo pipefail
   : "${client:?private Talos client path required}" "${node:?one LAN address required}"
   patch=clusters/homelab/talos/patches/harbor-mirrors.yaml
   want=$(yq -o=json '.mirrors' "$patch")
   /opt/homebrew/bin/talosctl --talosconfig "$client" -e "$node" -n "$node" \
     get registryconfigs.cri.talos.dev registries -o json 2>/dev/null |
     jq -se --argjson want "$want" '
     length == 1 and .[0].metadata.id == "registries" and
     ($want | type == "object" and length > 0) and
     all($want | to_entries[];
       .value.skipFallback == true and .value.overridePath == true and
       .value.endpoints == ["https://harbor.stinkyboi.com/v2/mirror/" + .key]) and
     .[0].spec.mirrors == ($want | with_entries(
       .value = {skipFallback: true,
         endpoints: [.value.endpoints[] | {endpoint: ., overridePath: true}]}))' 2>/dev/null
   ```

   This checks the exact static map. An extra cache endpoint or wildcard
   fails comparison. Qualify a local cache separately before changing
   this gate. A match cannot prove authentication or a fresh pull.

7. Verify separately that every node uses only the owned
   `robot$mirror+pull` reader. Keep credentials and raw diagnostics private.
   Require a native Talos system pull of `registry.k8s.io/pause:3.10` and
   unchanged node identity. Do not pull during dry runs or rollback.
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

### Read back the full catalog without publishing

From a clean checkout of current `main`, use the existing owner-only mirror
reader file from [the reader prerequisite](#mirror-reader-prerequisite).
Run from a workstation that can reach the Harbor TLS hostname using its
normal resolver. The command uses no Kubernetes API or Talos connection.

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

Talos nodes do not join the tailnet. The separate
[`harbor-registry-host.yaml`](../../clusters/homelab/talos/patches/harbor-registry-host.yaml)
maps only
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
**not** activate the strict mirror patch. Preserve unrelated host aliases,
reject a conflicting Harbor mapping and require the machine configuration
diff to contain only the owned `extraHostEntries` change. Require that
exact mapping before activation. Public DNS is never an accepted fallback.

Talos 1.11.3 can expose only the active `v1alpha1` machine-config resource after
loading configuration from STATE at boot; `persistent` is populated by later
configuration submissions. Preserve the complete active document stream.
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

Before changing the route, verify the fixed Service, TLS certificate,
registry challenge, token issuance and rejection of dashboard paths through
a bounded loopback port-forward. Verify the exact owned mapping in
`/etc/hosts` and require a native Harbor pull on each node. Check registry
logs to distinguish a new fetch from a cached result.

For a reviewed hostname rollback remove only the owned Harbor alias.
Preserve all other aliases and registry settings. Keep the replacement
route operational until rollback DNS is reachable. The mirror rollback
patch is separate and limited to authorized manual disaster recovery.
An empty node needs an independent image source to start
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

The helper requires both native Helm image overrides, the matching digest in
the Harbor ImageUpdater's last recorded update, and the same digest in every
running Core replica. It checks the selected reader, verification key reference
and digest strategy. A tag alone, a changed override or a missing updater
record blocks full sync recovery. Keep the private publisher receipt for
independent publication and signature evidence.

### Verify a historical ECR cold Core pull

**Production admission rejects direct ECR Pods.** A December 21 server
dry run with the bootstrap account confirmed that
[`harbor-only-images-enforced`](../../clusters/homelab/platform/image-policy/enforced-namespaces.yaml)
denies the Pod even when the Deployment digest check accepts the image.
Never weaken admission or issue a token to work around this denial.

For current production recovery, stage the exact approved Harbor Core
reference while Harbor is available. Use a private working directory and
a temporary Docker config scoped to the existing homelab pull reader.
Check that the reference matches the signed publication receipt and the
live Deployment. Include the tag and digest so the Talos cache contains
both the tag and digest paths. Remove the temporary credentials after use.

```sh
talosctl images cache-create --platform linux/amd64 --images=- \
  --image-cache-path=core-cache < core-ref
```

Verify the wrapper, both manifest paths, architecture, config and every
layer as described in [bootstrap and recovery](#bootstrap-and-recovery).
Include that reference in the combined cache when building independent
media. A single-image wrapper cannot recover a node. A successful
`Never` test on a running worker proves only warm-cache availability.

The historical direct pull below applies only in an isolated recovery
environment whose existing admission policy permits it. First require
a successful server dry run of the exact intended Pod and verify that
admission preserved its image reference. Stop before requesting a token
if that check fails.

Only an authorized operator may activate ECR for a retained, verified
publication digest during [manual recovery](repo-rules.md#harbor-core-bootstrap-and-disaster-recovery).
Normal operation keeps the dedicated bootstrap account and SSM reader
available but issues no ECR token. The operator manifests are excluded from
the Harbor Kustomization.

Confirm the context, reviewed revision, retained signature and publication
receipt. Check that no other recovery is active. Stop on any existing
operator resource or pull Secret. Check the reader is Ready, then create
the temporary API permission and request one token.

```sh
recovery=clusters/homelab/apps/harbor/operator
kubectl -n harbor wait --for=condition=Ready externalsecret/harbor-core-ecr-reader --timeout=60s
kubectl create --dry-run=server -f "$recovery"
kubectl create -f "$recovery/ecr-api.yaml"
kubectl create -f "$recovery/ecr-token.yaml"
kubectl -n harbor wait --for=condition=Ready externalsecret/harbor-core-ecr-pull --timeout=90s
kubectl delete -f "$recovery/ecr-api.yaml"
```

Remove the temporary policy even if creation or reconciliation fails.
Only remove resources created by this recovery. Check the token expiry
annotation without displaying Secret data. The API exception grants no
registry or layer traffic. Limit the independent emergency route to the
chosen worker and retained artifact. Never enable automatic fallback.

Compare the live Core image and Application spec with the receipt. For a
cold test use a Ready worker without the digest cached. Run a volume-free,
tokenless test Pod outside the Service selectors with the
`harbor-core-bootstrap` account, the verified ECR digest, pull policy
`Always` and a shell exit command. Require exit zero and a matching runtime
digest. Record the worker and digest privately. Remove the Pod and close
the emergency route. A token refresh alone proves no pull.

After returning Core to its Harbor digest and normal account, or on abort
with no recovery consumer, delete the temporary generator and ExternalSecret
with `kubectl delete -f "$recovery/ecr-token.yaml" --ignore-not-found`.
Verify the owned pull Secret disappears, the API exception is absent and
the registry authentication challenge and authenticated Harbor pull pass.

## Inactive workload images

Argo tracks the zero-replica [Bulldozer Deployment](../../clusters/homelab/apps/bulldozer/deployment.yaml).
It owns the Harbor Docker Hub proxy reference, digest and namespace pull reader.
The [inactive overlay](../../clusters/homelab/apps/bulldozer-staged/kustomization.yaml)
inherits them and stages only identity and network changes. Keep the base at
zero until the dedicated GitHub App and its credentials are ready.

Keep the
[Traefik canary](../../clusters/homelab/apps/traefik/canary/kustomization.yaml)
outside the live source. Rendering it is sufficient for this check.

Before separately authorized activation, verify the catalog entry and
hash both the mirrored tag and digest manifest bytes. Check a cold pull
on the eligible node and repeat the namespace inventory below. If either
reference differs, keep the workload inactive and revert its source change.
Do not start the canary for image validation.

## Read-only namespace admission preflight

Before adding a namespace to the Harbor-only admission binding, capture a
read-only namespaced inventory of current Pods and workload templates, retained
ReplicaSets and ControllerRevisions, and scheduled CronJobs. Replace
`home-assistant` in both commands with the target namespace.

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

The Harbor 2.15.4 catalog prerequisite covers nine component digests. Keep
the protected publication and fresh authenticated pull gates before a
consumer upgrade. Check the [deployed image settings](../../clusters/homelab/apps/harbor/values.yaml)
against the rendered candidate. Nginx has two replicas. Verify its rolling
update keeps Harbor reachable. The registry has one replica and uses
`Recreate`, so it cannot serve its own replacement image during the outage.

### Check node caches before Harbor maintenance

1. Record the reviewed full Git revision. For both the running and replacement
   registry and registryctl images, record the exact Harbor repository and
   digest. Include the dependencies needed to reach Harbor on a cold start.
2. Run `talosctl -n "$node" image list` with the private Talos client for
   each node. Match the full `repository@sha256:…` entry and digest column.
   A tag or another repository with the same digest is insufficient.
3. While Harbor is healthy, fill a missing entry using a temporary Pod on
   that node with the pinned image, the project's scoped pull secret and
   `IfNotPresent`. Override the entrypoint with a verified inert command
   such as `registry --version` for the registry image. Disable token
   mounting and omit production volumes, credentials and service selectors.
   Keep the probe outside Git and use a non-preempting priority.
4. Repeat with `imagePullPolicy: Never` and no pull secret. Check the
   scheduled node, image ID and successful exit. Remove only the probe Pods
   after checking their UIDs. If a safe command or either check is missing,
   defer maintenance.
5. Recheck **all** required digests together on every node immediately
   before the merge and again before stopping a writer. Kubelet image
   garbage collection can remove earlier entries while later pulls succeed.
   If the set cannot stay cached, postpone the change. Keep independent
   recovery media and verify Harbor health and authenticated reads after
   rollout.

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

The Multus Application uses the [upstream base](../../clusters/homelab/platform/multus/kustomization.yaml).
The [DaemonSet](../../clusters/homelab/platform/multus/multus.yaml) uses
`OnDelete` so a new image selection leaves existing Pods running.
[Argo CD Image Updater](../../IaC/homelab/us-west-2/apps/platform-multus/stack.hcl)
owns the Multus and LAN DHCP plugin selectors. The plugin uses the Docker
Hub proxy. The installer and daemon keep their upstream GHCR pull names
so the pod network can start independently of Harbor.

The staged [Harbor overlay](../../clusters/homelab/platform/multus-harbor-staged/kustomization.yaml)
inherits [OnDelete](../../clusters/homelab/platform/multus-on-delete/kustomization.yaml)
and changes only the installer and daemon repository. Render both paths
with `kubectl kustomize` and compare their pins against the live Application
overrides and the approved catalog before activation. Reject missing images,
unpinned references and unknown digests.

Harbor depends on the pod network and its ambient registry listener. Before
activation, require the [independent Talos boot qualification](#independent-talos-boot-qualification)
and the protected full-catalog receipt for these exact artifacts. Verify
independent recovery of the exact upstream and Harbor reference names and
content on the installed Talos version. Prove a complete Harbor pull with the
existing node reader while direct upstream access is blocked. Keep registry
TLS and admission checks in place.

The inactive [DHI overlay](../../clusters/homelab/platform/multus-dhi-staged/kustomization.yaml)
selects the same hardened image for both slots and uses the kube-system
Harbor proxy reader. Keep the upstream digest cached on every node for
rollback. The mirror catalog entry for the upstream image does not cover
the DHI digest. Verify the selected artifact separately before activation.


Before the first reviewed activation, hold Application sync and verify the
upstream `OnDelete` DaemonSet strategy with the existing images. Stage the
Harbor selection for one daemon at a time. Restart only its Pod on the
selected node and verify the expected image digest, fresh primary Pod
creation, a secondary Multus attachment, DNS, Kubernetes API and an
authenticated Harbor pull. For Istio CNI and ztunnel also check ambient
enrollment and a new HBONE connection. Verify each node before proceeding.

Keep each selected node cordoned during replacement. In the isolated
two-node recovery test, the worker and both networking DaemonSets reported
Ready before Multus wrote its configuration. Check for both
`/etc/cni/net.d/00-multus.conf` and `/etc/cni/net.d/05-cilium.conflist`
and run the fresh Pod checks above on the cordoned node. Restore scheduling
only after those checks pass, preserving any pre-existing cordon.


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

The [retained claims](../../clusters/homelab/apps/harbor/pvc.yaml)
use QNAP NFSv4.1. Preserve `harbor/talos-recovery-cache` and
`harbor/talos-recovery-cache-02` for rollback. Use the 16 GiB
`harbor/talos-recovery-cache-03` for new media. The storage class cannot
expand existing claims. Keep the boot and upgrade images together in one
ISO because the [Talos 1.11.3 controller](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/cri/image_cache_config.go#L330-L355)
selects one ISO volume alongside the optional disk cache.

Before copying, check the existing files, ISO, digest map
and one staging part fit within the claim and available NAS space.
Record the selected claim and its bound PV's NFS path privately so a
LAN operator can retrieve the archive when the
cluster is down. Keep the archive digest independently of the NAS. Store
only image cache files, requested names, digest map and checksums here.
Keep machine configurations, credentials and backup data separate.

Use a short-lived, tokenless Pod labeled
`app.kubernetes.io/name=talos-recovery-cache` with no Service. The
[network policy](../../clusters/homelab/apps/harbor/networkpolicy.yaml)
isolates this transfer in both directions. Mount only this claim and
transfer through the API. Use a new private directory and stage a partial
file. Use `split -b 64m` and `kubectl cp --no-preserve` for each part
in lexical order. Compare each part's SHA-256 on both ends, then append
once using `dd bs=1048576 oflag=append conv=notrunc,fsync`. Check the
assembled length before resuming an interrupted transfer. Start a new
partial file if the prefix cannot be verified. On December 21, redirected
stdin truncated the stream and a one-shot copy exhausted a 128 MiB
container. The bounded transfer used a 384 MiB request and 768 MiB limit.
Verify the complete SHA-256 against the operator copy before renaming it.
Remove the writer, mount read-only on another node and compare the full
archive hash again. Leave previous verified copies intact if a check fails.

Check the byte count on readback even if the copy command succeeds.
On December 26 a read-only API stream ended 6,866,944 bytes early.
Keep the NAS copy read-only. Verify the local prefix against the same
byte range on the NAS before resuming from its exact byte offset.
Assemble into a new local file and verify its full length and SHA-256.
Start over if the prefix differs or the source changes.

Compare the LAN copy with the independent digest before use. For a tar
archive, extract into an empty directory and check the contents there
with `shasum -a 256 -c SHA256SUMS`. For a cache ISO, compare the NAS
`SHA256SUMS` with the independent copy, then check both `full.iso` and
`expected.json` with the same command in the download directory. Attach
the ISO read-only as a data disk alongside the verified boot media.
Repeat the inventory checks below before booting. If a rollout has changed
any required digest, retain the tested version and qualify a new image.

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
   node. Record the node name, role and image references from each config
   and the live Pod specifications, including init containers. Keep the
   four inventories outside Git.

   Compare requests with `talosctl images list` and
   `talosctl images list --namespace system`. Resolve and verify the digests
   behind tag-only requests. On Talos 1.11.3 the client defaults include
   Kubernetes v1.34.1, while the installed Kubernetes components request
   v1.34.11. Resolve any discrepancy against the running version before
   building media. Check the installer separately and include the
   retained recovery Core image, any recovery-only aliases, matching
   configuration, and storage recovery material.

   For the stock v1.11.3 installer, request
   `harbor.stinkyboi.com/proxy-ghcr/siderolabs/installer:v1.11.3` with
   the GHCR proxy reader. Pin the resolved digest and follow
   [Sidero Labs' signature verification instructions](https://github.com/siderolabs/talos/blob/v1.11.3/website/content/v1.11/advanced/verifying-images.md)
   against the pinned Harbor copy. Require the signed source repository
   `ghcr.io/siderolabs/installer` and the exact digest. Confirm the installer
   matches the target machine before use. Preserve any factory schematic
   requirements. For each original name, copy only the corresponding
   verified manifest subtree under the original registry and repository
   path. Recheck both names against the same digest. The shared blob
   directory needs no duplication.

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

   Add every proposed Harbor reference from the reviewed render to the map
   alongside its original name. To stage just the Harbor aliases, put one
   `harbor.stinkyboi.com/<repository>:<tag>@sha256:<digest>` per line in
   `harbor-refs`. Use an empty private working directory for the output.

   ```sh
   talosctl images cache-create --platform linux/amd64 --images=- \
     --image-cache-path=harbor-cache < harbor-refs
   ```

   This produces an OCI wrapper for a partial cache. Before boot testing,
   check the complete read-only ISO or USB mount under `imagecache/`.
   Account for `acer`, all three `zimaboard` workers, the installer and
   recovery aliases together. The repository has no automated verifier for
   this step. Compare each tagged request's `manifests/<registry>/<repository>/reference/<tag>`
   and `manifests/<registry>/<repository>/digest/sha256-<hex>` against the
   same trusted top-level digest. Check the selected `linux/amd64` manifest
   under `digest/` and the size and SHA-256 of its config and every layer
   under `blob/sha256-<hex>`. An image index must identify one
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

#### Rehearse the cache without a production node

Build the data ISO from a directory containing only the verified
`imagecache/` tree. Keep the kernel, initramfs and machine configuration
separate. Use fresh output paths and retain the checksum off the NAS.

```sh
xorriso -as mkisofs -R -iso-level 3 -V TALOS_CACHE -o full.iso merged
xorriso -indev full.iso -compare_r merged /
shasum -a 256 full.iso >full.iso.sha256
shasum -a 256 -c full.iso.sha256
```

Attach the ISO read-only to an isolated amd64 VM with a blank virtual
disk. Use a verified Talos kernel and initramfs, disposable PKI and a
separate kubeconfig. Block external traffic before first boot. Expose
only loopback management ports. Never attach a host disk or production
volume. Keep the cache attached across installation and reboot.

On both emulated nodes, Talos v1.11.3 finished installing but stopped
at `kexec_core: Starting new kernel`. Check for a new boot and a
responding Talos API first. Only restart a disposable VM after its
console confirms successful installation and `sync done`. Verify the
VM's disk and read-only ISO in the QEMU monitor. Boot the same virtual
disk without the installer kernel or initramfs. Keep the ISO attached
and the network isolated. Bootstrap each new cluster only once.
If kubelet registration returns EOF on port 7445, check
`talosctl get kubeprismstatuses` and wait for the local proxy to become
healthy before diagnosing the node or changing its configuration.

1. Enable `machine.features.imageCache.localEnabled`. Check the ready
   cache root `/system/imagecache/iso/imagecache` and local registry
   requests before bootstrapping the new control plane once.
2. Match Cilium's device, API endpoint and IPAM pool to the VM. Verify
   the agent, operator and Envoy, both Multus image slots, a new Pod
   interface and ready CoreDNS endpoints. A Ready node alone missed
   endpoint creation timeouts during emulated BPF compilation.
3. Start a disposable PostgreSQL instance. Wait for SQL readiness and
   service DNS before starting Harbor with empty storage. Wait for Core
   before diagnosing Jobservice retries. Check every enabled component
   under `/api/v2.0/health` and require HTTP 401 with a Bearer challenge
   on `/v2/`. A proxy response alone can hide an unhealthy Jobservice.
4. From a disposable client, confirm both services are reachable. Allow
   only cluster DNS and verify both connections fail. Allow just Harbor
   NGINX on TCP 8080 and repeat through the Service on port 80. Require
   the challenge again and continued denial of PostgreSQL on TCP 5432.
5. Join a blank worker using the same read-only cache. Connect the VMs
   through an isolated virtual switch with no external uplink. Keep
   Harbor and PostgreSQL on the control plane. Verify the client runs on
   the worker and repeat the last check across nodes. Confirm policy
   drops on the worker so a broken route cannot pass as a denial.
   Match each running and completed init container's image digest to
   the independent inventory on both nodes.

The December 24 control-plane rehearsal matched all 22 container and
init-container image slots, passed the seven-component health check and
verified the client policy transitions. It used empty storage and no
Istio mesh. A second VM joined from a blank worker disk using the same
cache and matched all ten worker image slots. The ISO and its digest map
passed read-only verification on a second physical node over NFSv4.1.
On December 26 the repeat rehearsal passed the cross-node Harbor health
and authentication checks while PostgreSQL stayed blocked. Both nodes'
image digests matched the replacement cache inventory. A second physical
node verified the replacement ISO and inventory read-only from QNAP.
Production data restore, mesh enrollment and per-node mirror activation
remain separate checks.

Keep strict mirrors held until the independent bootstrap guard passes and the
reviewed publication bundle has its separate protected full-catalog receipt.
The deleted apply helper cannot enforce the bootstrap guard. Reject
Harbor-dependent bootstrap routes until a reviewed replacement binds
cold-boot and cache verification evidence to the selected node,
recovery medium, current inventory and proposed mirror configuration.
Do not bypass the guard, change `skipFallback`, or use the Harbor readback
summary as publication evidence.

For PostgreSQL maintenance, apply the
[Kustomize component](../../clusters/homelab/apps/harbor/maintenance-fence/kustomization.yaml)
to `harbor-runtime` first. It suspends all runtime CronJobs, including chart
mirroring and DHI sync, and skips the bootstrap and initial backup hooks.
Wait for existing Jobs to finish. Suspending a schedule leaves active Jobs running.

Apply the [maintenance values](../../clusters/homelab/apps/harbor/maintenance-fence.values.yaml)
after the normal Helm values in `harbor`. Verify both Applications reconciled,
Core, Registry, Jobservice and the database exporter have no running Pods,
and PostgreSQL is ready before capturing the matched database and blob set.
After verifying the pair, restore the normal Helm values and check registry
health before removing the runtime component. Check for missed schedules
when the CronJobs resume.

The system-node-critical Multus DaemonSet uses the same GHCR digest with
`IfNotPresent` for its installer and daemon. Include both image slots in the
cold exercise because Harbor Core needs pod networking. After recovery,
verify Multus readiness on every node and an HTTP 401 registry authentication
challenge.

During the November 30 recovery, Harbor Core ran on `zimaboard-0` using the
custom image already in its CRI cache. The historical ECR cold-pull proof
qualified a single Core image on one worker.

### Private Harbor Core publication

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

Use the [normal map](../../clusters/homelab/talos/patches/harbor-mirrors.yaml)
and the [manual emergency map](../../clusters/homelab/talos/patches/harbor-mirrors-rollback.yaml)
as data. [Talos strategic merge](https://github.com/siderolabs/talos/blob/v1.11.3/website/content/v1.11/talos-guides/configuration/patching.md)
appends endpoint lists. A merged list can retain direct upstream endpoints
even with `skipFallback` enabled. Replace the complete owned map.

From reviewed current main, set `source_config` to a fresh private machine
configuration in an owner-only directory and `client` to the absolute
Talos client path. Keep tracing off. Choose `mode=normal` for deployment
or return from recovery. Only during authorized manual recovery use
`mode=rollback`. This prepares a private candidate without contacting nodes.
An unknown mirror, validation failure or missing success message stops the
procedure. Preserve the original recovery copy.

```bash
set -euo pipefail
umask 077
: "${source_config:?private machine file}" "${client:?private Talos client file}"
base=clusters/homelab/talos/patches
normal=$base/harbor-mirrors.yaml
case "${mode:?choose normal or rollback}" in
  normal) target=$normal ;;
  rollback) target=$base/harbor-mirrors-rollback.yaml ;;
  *) exit 1 ;;
esac
candidate=$(mktemp "${source_config}.candidate.XXXXXXXX")
yq -o=json '.' "$source_config" 2>/dev/null |
  jq -se --argjson owned "$(yq -o=json '.mirrors | keys' "$normal")" '
    map(select(.version == "v1alpha1" and has("machine"))) |
    length == 1 and ((.[0].machine.registries.mirrors // {} | keys) - $owned == [])
  ' >/dev/null 2>&1
TARGET="$target" yq '
  (select(.version == "v1alpha1" and has("machine")) |
   .machine.registries.mirrors) = load(strenv(TARGET)).mirrors
' "$source_config" >"$candidate" 2>/dev/null
TALOSCONFIG="$client" talosctl validate --strict --mode metal -c "$candidate" >/dev/null 2>&1
yq -o=json '.' "$source_config" "$candidate" 2>/dev/null |
  jq -se --argjson want "$(yq -o=json '.mirrors' "$target")" '
    (length / 2) as $n |
    ($want | type == "object" and length > 0) and
    (.[0:$n] | map(if .version == "v1alpha1" and has("machine")
      then .machine.registries.mirrors = $want else . end)) == .[$n:]
  ' >/dev/null 2>&1
echo 'Mirror candidate validated'
```

Review the private candidate before applying any change. Normal mode sets
13 Harbor endpoints with automatic fallback disabled. Recovery restores
12 direct endpoints and removes the Factory override so Talos uses its
default route for that registry. Confirm the selected map on disk and in
the active registry resource before proceeding. Return to normal mode
after Harbor recovers and repeat the strict readback and native pull above.

Rollback uses the same explicit `--talosconfig` selection (default
`.talos/talosconfig`), authenticates directly to Talos and verifies its boot
identity; it does not require Kubernetes API availability or a Ready node. Exact-main
verification still requires GitHub access. Apply only through this validated
repository-owned path. Retain mirrored blobs;
rollback changes image transport, not workload versions or stored data.

Sources: [Talos 1.11 Harbor mirror configuration](https://docs.siderolabs.com/talos/v1.11/configure-your-talos-cluster/images-container-runtime/pull-through-cache),
[Harbor proxy-cache behavior and retention](https://goharbor.io/docs/2.14.0/administration/configure-proxy-cache/).

## Mastodon publication scope

The inventory gate compares the scope with the rendered Mastodon overlay once
that consumer exists. Before onboarding, it compares all four fixed version tags
against the full reviewed catalog. Runtime version changes must update the
publication scope in the prerequisite change before the consumer reaches main.
Existing shared platform dependencies keep their own publication ownership.
The 4.7.3 web and streaming manifests and database hooks specify the
digest-pinned GHCR proxy references and the namespace's pull secret. The
publication catalog retains the corresponding mirror copies for recovery.

Mastodon's Redis server and directory initialization container use the same
digest-pinned Redis image through the Docker Hub proxy. Both use the
Mastodon namespace's Docker Hub pull secret. Change the registry selector
through the [paused ImageUpdater handoff](argocd-image-updater.md#change-selectors-pause-and-edit-sources).

### Mastodon 4.7.4 security prerequisite

The full catalog additionally retains official 4.7.4 web and streaming index
pins before any runtime change. The owner authorized a one-time seven-day
image-age exception for this security release on October 29, 2026.
The fixed Mastodon scope remains bound to the configured 4.7.3 overlay, so verify
these staged pins through the automatic full-catalog run on protected `main`.
Require complete destination pulls and fresh child scan review before
merging the consuming patch. Catalog entries alone do not prove availability
or authorize deployment; require fresh database backup and recovery evidence.
Other image-age policy, routes and persistent data remain unchanged.

## Publication queue boundaries

The read-only mirror verifier uses `harbor-mirror-production` to serialize
full catalog checks. Custom images and Helm charts share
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

## Maintainerr publication scope

The full catalog includes the Maintainerr workload image and
its BusyBox init container. The publisher checks both pins against the full
inventory and verifies each image with an authenticated pull from Harbor.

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
