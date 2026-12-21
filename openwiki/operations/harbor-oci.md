---
type: operations
title: "Harbor OCI"
description: "Harbor ownership, immutable image publication, scanning, recovery and acceptance boundaries."
tags: [harbor, images, registry, security]
sources:
  - id: openwiki-source-5639384dcb82d59768eb1132
    resource: repo://.github/workflows/harbor-core-images.yml
  - id: openwiki-source-bb8a89652a59628537fcc9b2
    resource: repo://.github/workflows/harbor-mirror.yml
  - id: openwiki-source-ae9e276e4f1f0876814f04a2
    resource: repo://.github/workflows/harbor-native-chainguard-receipt-provenance.yml
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-7f1128611d8d832ea8e26c38
    resource: repo://.github/workflows/validate.yml
  - id: openwiki-source-1daf47fd9af9a465c8f39005
    resource: repo://clusters/homelab/talos/patches/harbor-registry-host.yaml
  - id: openwiki-source-d776ebf3a4d179a97fb3c239
    resource: repo://builds/harbor-core/build.sh
  - id: openwiki-source-5a4bc495baa769b6a5e9cae2
    resource: repo://builds/harbor-core/csrf-compat_test.go
  - id: openwiki-source-8ab7fab142e4f564e8f17f97
    resource: repo://builds/harbor-core/Dockerfile
  - id: openwiki-source-7f3d62c5274e4d54f118326a
    resource: repo://builds/harbor-core/patches/0006-proxy-manifest-digest.patch
  - id: openwiki-source-8867139a733ec283c1c15d63
    resource: repo://builds/harbor-core/patches/0002-identical-reference-relations.patch
  - id: openwiki-source-06f6e19e20cbeda12ce6f3b0
    resource: repo://builds/harbor-core/patches/0003-security-dependencies.patch
  - id: openwiki-source-e63f21a2fc45e0b39144df0d
    resource: repo://builds/harbor-core/prepare-source.py
  - id: openwiki-source-4809fcf6b821691d424ca089
    resource: repo://builds/harbor-core/registry-test.py
  - id: openwiki-source-edb4db7f4400ce88789df37e
    resource: repo://builds/harbor-core/scan.sh
  - id: openwiki-source-ce77d7835e45f7370160e6c6
    resource: repo://builds/harbor-core/signer-test.sh
  - id: openwiki-source-8747f81e985430015cf21baf
    resource: repo://builds/harbor-core/source.json
  - id: openwiki-source-db4fcfb731a7d9f94926969c
    resource: repo://builds/harbor-core/token-trust_test.go
  - id: openwiki-source-c9627a5536c3972ce48bf57a
    resource: repo://clusters/homelab/apps/harbor/bootstrap.py
  - id: openwiki-source-64bca48d4f10b0676e24742b
    resource: repo://clusters/homelab/apps/harbor/externalsecret.yaml
  - id: openwiki-source-caccd49b346c867666da5f50
    resource: repo://clusters/homelab/apps/harbor/harbor-pull-secret.yaml
  - id: openwiki-source-9749edd762a130f624e47007
    resource: repo://clusters/homelab/apps/harbor/kustomization.yaml
  - id: openwiki-source-3f6d0b26d6634f9dca554267
    resource: repo://clusters/homelab/apps/harbor/networkpolicy.yaml
  - id: openwiki-source-6d89464fbd512a9fe7a09d90
    resource: repo://clusters/homelab/apps/harbor/vulnerability-exporter.yaml
  - id: openwiki-source-bd06d6b0499111fbfe3b1e84
    resource: repo://clusters/homelab/apps/litellm/values.yaml
  - id: openwiki-source-d27624f754153b714543d8c4
    resource: repo://clusters/homelab/apps/openclaw-enterprise/envoyproxy.yaml
  - id: openwiki-source-500c19e4044fe1088cd60c0d
    resource: repo://clusters/homelab/apps/openclaw-enterprise/values.yaml
  - id: openwiki-source-52536621afbfff1f8abeed59
    resource: repo://clusters/homelab/apps/renovate/config.js
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-6bfa4cc9f18ca4484bfb2daf
    resource: repo://clusters/homelab/apps/renovate/serviceaccount.yaml
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://openwiki/runbooks/traefik-cutover.md
  - id: openwiki-source-ac4e5166b14da067a9c57d03
    resource: repo://clusters/homelab/apps/traefik/networkpolicy.yaml
  - id: openwiki-source-e26a7307e86732ce7e6a34b6
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-45967fd30b5845212c1a62be
    resource: repo://clusters/homelab/platform/image-policy/binding.yaml
  - id: openwiki-source-c14c7585bd2e583682b8b7f7
    resource: repo://clusters/homelab/platform/image-policy/policy.yaml
  - id: openwiki-source-92f06a045a917688e7fed07d
    resource: repo://openwiki/evidence/harbor-chainguard-signer-pull-2026-10-11.json
  - id: openwiki-source-2d23b8001d89196fa1eba48a
    resource: repo://openwiki/evidence/harbor-core-advisory-assessment-2026-10-11.json
  - id: openwiki-source-48227484d35c61f86c7d08ff
    resource: repo://openwiki/evidence/harbor-core-base-scan-2026-10-11.json
  - id: openwiki-source-648b2cb9046d6972d8b44428
    resource: repo://openwiki/evidence/harbor-core-binary-scan-2026-10-11.json
  - id: openwiki-source-ef838396d59512933660fb9b
    resource: repo://openwiki/evidence/harbor-core-full-runtime-audit-2026-10-11.json
  - id: openwiki-source-291f8c32edb318126465429b
    resource: repo://openwiki/evidence/harbor-core-registry-fixture-2026-10-11.json
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://openwiki/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://openwiki/guides/harbor-image-mirroring.md
  - id: openwiki-source-5ae720cb09fc62f57248e942
    resource: repo://openwiki/guides/harbor-tailscale-production.md
  - id: openwiki-source-e6fd9160ab2341143a5d45c8
    resource: repo://openwiki/guides/image-egress-hardening.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://openwiki/guides/runtime-isolation.md
  - id: openwiki-source-2170f836209310971c5e7b70
    resource: repo://openwiki/guides/secrets-aws-ssm.md
  - id: openwiki-source-03cba9ca7ae035a0dcbbccef
    resource: repo://IaC/homelab/us-west-2/apps/platform-network-policy/stack.hcl
  - id: openwiki-source-1c1681618c09a7f118cf4e67
    resource: repo://IaC/terragrunt-catalog/modules/aws-ssm-parameters/main.tf
  - id: openwiki-source-1f0ad12bbff1986d64be6620
    resource: repo://IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl
  - id: openwiki-source-2891520885ecf43be10fd7b5
    resource: repo://scripts/ci/harbor-core-audit-status.sh
  - id: openwiki-source-6bf00c52458ec78a0c3b6077
    resource: repo://scripts/ci/harbor-core-scan-check.py
  - id: openwiki-source-6044cd3de00b52da78c6cf44
    resource: repo://scripts/ci/harbor-native-chainguard-receipt-import.py
  - id: openwiki-source-a6cfce5073f9b7c35fd3c9dc
    resource: repo://scripts/ci/harbor-native-chainguard-receipt.py
  - id: openwiki-source-d88444044033fa951eb38e67
    resource: repo://scripts/ci/harbor-native-chainguard-receipt.sh
  - id: openwiki-source-0e4e3673c8be0ce1ef65beca
    resource: repo://scripts/ci/harbor-publish-test.py
  - id: openwiki-source-d9d387d4c8e269e62340179d
    resource: repo://scripts/ci/harbor-publish.sh
  - id: openwiki-source-b5db2a15b5e0f805364647e7
    resource: repo://scripts/ci/talos-harbor-mirrors-test.py
  - id: openwiki-source-8e156e6fb45ba3afd9795cd3
    resource: repo://scripts/config/harbor-chainguard-images.json
  - id: openwiki-source-e4e9ca360dcb635535118ee8
    resource: repo://scripts/config/harbor-dns-images.json
  - id: openwiki-source-d7eb11085c35d4a03ba4c1a2
    resource: repo://scripts/config/harbor-images.json
  - id: openwiki-source-f9b3281815e3adb0fb2d9b59
    resource: repo://scripts/config/harbor-litellm-images.json
  - id: openwiki-source-0a19fa5d8cf9ed1986095969
    resource: repo://scripts/config/harbor-mastodon-images.json
  - id: openwiki-source-d8592edfd3a777f41c6b1623
    resource: repo://scripts/config/harbor-prometheus-images.json
  - id: openwiki-source-85a2ae8a5ccc5550950c86b5
    resource: repo://scripts/config/harbor-renovate-images.json
  - id: openwiki-source-8a05c67bc78632e51f4366db
    resource: repo://scripts/config/harbor-runtime-images.json
  - id: openwiki-source-a97edf7d2cd70d6cb71d0cf2
    resource: repo://scripts/config/harbor-traefik-images.json
  - id: openwiki-source-d2206c7f78c1ec59c3551c13
    resource: repo://scripts/config/openclaw-enterprise.json
  - id: openwiki-source-b4d9581a96236cc288a1836f
    resource: repo://scripts/talos-harbor-mirrors.py
  - id: openwiki-source-a44b67b396abfe9ddff04314
    resource: repo://openwiki/exec-plans/active/renovate-in-cluster.md
generated: { by: "codex", at: "2026-10-31T22:40:48.699Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Harbor Private OCI Registry

[Multus and Istio bootstrap image staging](../guides/harbor-image-mirroring.md#multus-and-istio-traffic-bootstrap-images)
keeps the active upstream references. The staged OnDelete paths also hold
restarts during rollback. Activation requires independent recovery evidence
accepted by the strict mirror guard.

## Internal backend traffic

The [backend rules](../../clusters/homelab/apps/harbor/cilium-networkpolicy.yaml)
check workload labels and service accounts. Core, exporter, Jobservice and
the backup job call PostgreSQL. Jobservice reads scan reports on TCP 5432.
Core, exporter, Jobservice, registry and Trivy call
Valkey. Core and nginx call the portal. None of these three backends opens
outbound connections. The backup job needs PostgreSQL and CoreDNS only.
Its archive uses the mounted backup volume.

Nginx accepts Traefik, the Istio gateway and the bootstrap job on TCP 8080.
It resolves the portal and Core with CoreDNS and connects to both on TCP
8080 after Service translation. The chart exporter accepts only Prometheus
on TCP 8001 and calls Core, PostgreSQL, Valkey and CoreDNS. Neither needs
internet access. The separate scan collector accepts
only the Prometheus service account on TCP 8080. It calls Core on TCP 8080
and CoreDNS on UDP and TCP 53. Each peer must match its namespace,
workload labels and service account.

Core uses Docker Hub, GHCR, and Quay for proxy-cache misses, including their
token services and blob redirects. Docker Hub serves anonymous layers through
[CloudFront](https://docs.docker.com/desktop/enterprise/allow-list/).
Docker [removed its former Cloudflare and anonymous R2 origins](https://github.com/docker/docs/pull/25304)
in June 2026. Verify fresh redirects before changing the list. A cached
manifest alone cannot prove the current layer delivery path.

Core also discovers the configured
Chainguard replication source, and Jobservice transfers its images from
`cgr.dev` and its exact blob redirect host. Registry uses CoreDNS and Valkey.
The built-in Trivy adapter gets images from Core and uses Google Registry
Mirror and GHCR for vulnerability and Java database updates, with Maven
Central available for online Java dependency resolution. The external grants
are HTTPS to exact DNS names. Shared registry and CDN addresses cannot
enforce a repository or path boundary. Harbor sign-in uses its local
database. Before enforcing egress, verify a full uncached pull through each
proxy project, both scheduled Chainguard rules, a fresh vulnerability and
Java DB update, a scan, and a local push and pull.

Apply the grants before the [deny baselines](../../clusters/homelab/apps/harbor/networkpolicy.yaml).
Check both directions in the policy maps, fresh Prometheus scrapes, Harbor health, authenticated pulls
and a fresh successful backup. Restore the previous policies through Git
on regression. Preserve both storage and the runtime Core override.

## Image enrollment preparation

The [native updater runbook](../guides/argocd-image-updater.md#enroll-a-workload)
documents `scripts/harbor-image-inventory.py --enrollment-report APP --render FILE`.
It compares one supplied Application render with validated shared-unit ownership
inputs. Repository matches are candidates, not proof of ownership of rendered
slots. The report identifies declared persistent storage and leaves backup/restore
gates, stable-major compatibility, other writers, dynamic images and live state
unestablished. Keep reports outside Git and verify those gaps before enrollment.
This diagnostic does not change update or rollout policy.

Maintained-source ownership also proves supported Helm image aliases through
native Renovate update round trips. For direct local Kustomize resources, paired
native renders distinguish effective tag override owners from ineffective
bootstrap source writers. Runtime updater claims remain competing candidates;
unsupported graphs remain unestablished. See the
[ownership proof boundaries](../guides/argocd-image-updater.md#enroll-a-workload).
These are source diagnostics, not release adoption or active rollout evidence.

The retired Octelium and Cordium images were removed from the Harbor mirror
publication and admission rewrite catalogs. Historical registry artifacts
remain subject to the existing retention policy.

## Argo CD bootstrap image

The offline image coverage check requires a digest-pinned Quay catalog entry
for the bootstrap chart's literal `global.image.tag`. The full catalog keeps
v3.4.2 for rollback alongside v3.4.14. Use protected Harbor publication and
authenticated pull verification before applying a new bootstrap image tag.

The [Argo CD registration](../../IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl)
selects Harbor for Dex and its Argo CD init container. Dex inherits the chart
tag. The init container inherits the global Argo CD tag. Compare both mirror
digests with the reviewed catalog and test a pull on each eligible node.
Verify the OIDC discovery endpoint and private sign-in route after the
rollout. See [Dex recovery](../guides/repo-rules.md#argo-cd-dex-recovery).

Argo CD Redis inherits the chart tag from the same release. It uses the
Harbor mirror and a dedicated tokenless identity. Its pre-upgrade Job
uses the Argo CD mirror with the existing Job identity. Verify both image
digests, successful Job completion, Redis readiness and a fresh Argo CD
comparison after rollout.
See [Redis recovery](../guides/repo-rules.md#argo-cd-redis-recovery).

The [Argo CD bootstrap unit](../../IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl)
selects the Argo CD mirror independently for
[notifications](../guides/repo-rules.md#argo-cd-notifications-recovery)
and the [ApplicationSet controller](../guides/repo-rules.md#argo-cd-applicationset-recovery).
Both inherit the release tag. ApplicationSet uses `Recreate` to avoid
overlap without leader election. Verify digest equivalence and check
generated Application identities after the restart.

The [repository server](../guides/repo-rules.md#argo-cd-repository-server-recovery)
uses the same mirror for initialization and serving. Check both image IDs
and a fresh Git comparison. Its bootstrap Helm release remains independent
of Argo CD manifest generation.

The [API and UI server](../guides/repo-rules.md#argo-cd-api-server-recovery)
also uses the release tag from the Harbor mirror. Verify the Ready endpoint,
TLS and Dex redirect separately from the repository comparison. Direct
Kubernetes and Helm access remain the recovery path during server downtime.

The two [application controller replicas](../guides/repo-rules.md#argo-cd-application-controller-recovery)
use the same Harbor repository. Check the effective StatefulSet rollout order,
both ordinals and a fresh Git comparison. A healthy UI alone cannot establish
controller recovery.

## Historical pod image entries

Argo CD can list images from retained terminal pods. A one-time GitOps Job
removed 51 reviewed terminal ReplicaSet pods with upstream references after
their 30-day retention period. Argo CD reported the hook succeeded, and a
subsequent Kubernetes inventory found none of the reviewed pods. The cleanup
preserved active pods, recent failures, and Job history.

## Helm chart publication

The reviewed chart inventory in `scripts/config/harbor-helm-charts.json` pins
the package SHA-256 for every Argo CD chart source, including the dormant
OpenClaw Enterprise Git Helm chart. The required offline check validates that
each upstream repository and revision has a reviewed package before
publication. Multiple apps can upgrade the same chart at different times.
Each chart version has its own staging directory and verified Harbor tag. The
catalog, package and Helm pulls use the exact chart version. Helm replaces `+`
with `_` in OCI tags, so version `1.2.3-rc.1+build.4` has Harbor tag
`1.2.3-rc.1_build.4`. The publisher uses that tag for its existence check.
For charts from pinned Git revisions, Helm selects the package contents and
the publisher normalizes the archive timestamps before checking the reviewed hash.
The protected `harbor-helm-charts.yml` dispatch publishes the exact packages to
`harbor.stinkyboi.com/mirror/helm` and verifies each with the separate reader
robot. Run it on current `main` before moving any Argo CD chart source to
Harbor. The repository credential is owned by Argo CD self-management and
reads only the mirror pull robot password. Terraform's Argo CD bootstrap chart
remains upstream for a cold-cluster restore.

The [Istio sources](../../IaC/homelab/us-west-2/apps/istio/stack.hcl),
[cert-manager](../../IaC/homelab/us-west-2/apps/cert-manager/stack.hcl) and
[NFS provisioner](../../clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml)
use the same Harbor chart mirror. Keep upstream addresses in the publication
catalog. Check all five Istio packages as one release. The separate upgrade
proposal stays inactive.

Hold platform-storage sync before the Git change. Reconcile only the child
Application, with no prune. Verify its source, chart version, healthy
provisioner and unchanged storage classes and bindings before releasing
the hold. Replan cert-manager and Istio separately. Each plan should change
only chart repository addresses. Require identical rendered objects, an Argo
comparison at the merged revision, unchanged Pod identities and healthy
webhook, discovery and mesh checks. Stop on any unexpected rollout.
Use a reviewed source revert and repeat these checks on the affected
registration. Never roll back a chart source by replacing storage.

[Harbor itself](../../IaC/homelab/us-west-2/apps/harbor/stack.hcl)
uses the immutable chart mirror. The publisher retains the upstream
archive hash. The [operator recovery procedure](../guides/repo-rules.md#harbor-chart-recovery)
covers an unreachable registry and the maintenance fence. Keep an
independent chart copy and the current runtime overrides before maintenance.
A cached chart in Argo can expire while the registry is down.

For a source change, require an in-place plan that preserves both Core
image parameters and the ImageUpdater. Compare a fresh render and verify
the current workload, claim and schedule identities. Avoid running
installation hooks during a registration-only check. If the mirror fails,
hold reconciliation, restore the previous source through review and verify
the same identities before resuming. Use manual recovery for a cold start.

The manual [Cilium registration](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl)
uses Harbor for chart `1.20.5`. Keep the reviewed upstream package and
its [SHA-256](../../scripts/config/harbor-helm-charts.json) available off
cluster for manual bootstrap or recovery. Do not add a runtime fallback.
The original pilot and transition receipts describe the upstream source.
They cannot authorize another network migration.

For a repository-only change, verify authenticated LAN recovery and compare
both packages and their rendered resources using all five values files in
order. Require a plan with only the repository URL changed. Leave automatic
sync, pruning and retries disabled. Compare the new source at the merged
revision, then request a manual non-pruning sync with
`ApplyOutOfSyncOnly=true` only when every resource is already in sync.
Verify the operation recorded Harbor, unchanged agent and Envoy Pod UIDs,
unchanged Cilium configuration, endpoints, service routing and DNS. Stop
on drift. Revert the registration through review before retrying. For a
registry outage, use the saved package from the LAN operator host following
the [Cilium runbook](../runbooks/cilium.md).

The staged [Gateway API CRD](../../IaC/homelab/us-west-2/apps/platform-gateway-api-crds/stack.hcl)
and [Envoy Gateway](../../IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl)
registrations use the verified Harbor packages for `gateway-crds-helm` and
`gateway-helm` at `v1.9.2`. Verify both authenticated pulls against their
reviewed hashes before applying the source registration. Compare both renders
with the direct sources. Older clusters can have one combined Application.
Check the live ownership of each resource before splitting registrations.
Keep automatic sync and pruning disabled. Do not activate either component
as part of chart preparation.

The [Kagent](../../IaC/homelab/us-west-2/apps/kagent/stack.hcl) and
[Crossplane](../../IaC/homelab/us-west-2/apps/platform-crossplane/stack.hcl)
standby registrations stage the Harbor repository in Git. Keep their
controllers at zero and leave the live registrations untouched during
maintenance. Kagent's CRDs and runtime must use the same version. Verify
both packages, release names and values together. Crossplane has one chart.
Its [retirement preflight](../../scripts/crossplane-retirement-check.py)
checks the original live registration. If the standby source changes in
the cluster, update that exact check and its fixture in the same release.

Before an authorized registration change, check the immutable tags and
compare downloaded packages with the catalog. Review one encrypted plan per
application. Reject extra resource or replica changes. After each change,
require a fresh Argo render, identical resource inventory and unchanged
replica counts. To roll back, revert the registration through reviewed Git
and recheck the same inventory. Keep workload activation separate.

The main-only pilot workflow issues evidence for an authorized cache miss,
an authenticated pull and a completed scan for the running platform. The
required Lint check verifies the promotion against protected Actions
artifacts before enabling explicitly enrolled fleet proxies.
[Pull-through cache runbook](../guides/harbor-image-mirroring.md#pull-through-cache-projects)


## Ownership And Access

The Harbor bootstrap declares private pull-through projects for Docker Hub,
GitHub Container Registry, and Quay. An authenticated pull through a `proxy-*`
project fetches a missing image from that project's public upstream without
the publication catalog. Workload migration requires a scoped pull identity
and release verification. See the [pull-through cache runbook](../guides/harbor-image-mirroring.md#pull-through-cache-projects).

Harbor registration inputs are declared in `IaC/homelab/us-west-2/apps/harbor/stack.hcl`;
runtime state lives in
`clusters/homelab/apps/harbor`. The official chart is pinned to `1.19.2`
(Harbor `2.15.2`). Upstream component references remain digest-pinned; the
Talos mirror rollout redirects their pulls after all artifacts are copied. Fresh
bootstrap and registry recovery use the reviewed upstream rollback path.
Harbor-only application pulls are a target, not a live cluster-wide result:
the reviewed full catalog passed protected publication and authenticated Harbor
pulls in [run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180),
while consuming-reference cutover remains pending.

The [portal](../../clusters/homelab/apps/harbor/values.yaml) uses the Docker Hub
proxy through its [tokenless ServiceAccount](../../clusters/homelab/apps/harbor/proxy-pull.yaml).
Verify the running digest through Harbor before switching. Keep the same
digest and `IfNotPresent` during the registry move. Check the new endpoint,
portal HTTPS, and all eight Harbor components afterward. The portal still
needs a runtime update owner. The Core updater covers Core only.

Private Harbor HTTPS uses the canonical `harbor.stinkyboi.com` host and
Traefik. Traefik passes native Authorization headers so Harbor can
authenticate Docker, Helm, ORAS and containerd. Registration is disabled and
administrators manage project creation. The `homelab` project is private.
Harbor PostSync robot credential refresh uses one PATCH with a 30-second
transport timeout. Other API calls, including readiness checks, retain their
10-second timeout. A timeout fails the attempt without a second PATCH.
After a successful refresh the client reads back the permissions.

In-cluster DNS rewrites the canonical hostname to `traefik-private`. Talos
node pulls use the separate registry-only Service and host DNS mapping below.
The [operator mirror preflight](../../scripts/talos-harbor-mirrors.py) and
full catalog readback use the workstation resolver for the private TLS host.
Verify the registry challenge before rollout. Keep the node mapping independent
of the workstation DNS path.
[Public mirror jobs](../guides/harbor-tailscale-production.md) join Tailscale
with the production GitHub OIDC identity and reach Harbor directly over HTTPS.
The verifier uses the existing broad apply tag and does not call the Kubernetes
API.
[Private image and chart publishers](../guides/harbor-image-mirroring.md)
verify the Tailscale apply identity, reach Kubernetes through the operator
API proxy, and use a disposable loopback port-forward to `traefik-private`.
Both paths verify TLS and the registry challenge. Successful publication
requires separate live evidence.

The old Cloudflare and Octelium Harbor hop belonged to the prior ingress
design. Its catalog's upstream TLS exception does not apply to the current
private route.

## Repository and lifecycle audit

On November 21, 2026, the public registry listed 159 `mirror` repositories
and an empty default `library` project. The `homelab` project required
authentication. The existing project boundary preserves upstream paths in
`mirror` and keeps private builds and Chainguard verification imports in
`homelab`. Bootstrap uses separate project-scoped pull and publisher robots.
See [project bootstrap](../../clusters/homelab/apps/harbor/bootstrap.py).

The snapshot at `818a8442` found 13 of 234 catalog repository/digest pairs
missing from Harbor. Five were kagent runtime images referenced by the
workload. The remaining eight were entries in the image-policy catalog
without a direct workload pin. Keep publication evidence tied to exact
digests. The [kagent mirror scope](../../scripts/config/harbor-kagent-images.json)
includes its five runtime images and PostgreSQL. The
[protected publisher](../../.github/workflows/harbor-mirror.yml) verifies
the manifest digest and a complete download with the reader robot.

The audit also found that the chart publisher's preflight rejected the
inventory because Cilium `1.20.5` lacked a checksum. The package inventory
now includes the digest from the [official Cilium index](https://helm.cilium.io/index.yaml),
and offline PR checks exercise the same preflight. The publisher normalizes
timestamps only in packages built from the two pinned Git sources so the
reviewed checksums are reproducible. The protected
[chart publication](https://github.com/Stuhlmuller/homelab/actions/runs/45042781938)
succeeded before the Tailnet DNS chart switched to Harbor. The Helm
immutability rule is independent of the five Kubernetes `v1.35.9` upgrade aliases.
Those matched their expected digests during the audit and Harbor reported
them mutable. See the [Kubernetes activation prerequisites](../guides/harbor-image-mirroring.md#updates-and-coverage).

Check actual quota, storage growth, cleanup schedules, and the live and
rollback keep set before configuring retention or garbage collection. The
public API could not verify administrator-only policy or private artifacts.
Artifact presence alone does not measure a complete pull or live node state.
All public repository descriptions were empty in the snapshot. Use Harbor
descriptions or labels to expose upstream and ownership metadata without
changing the mirror manifests. See [Harbor retention](https://goharbor.io/docs/2.15.0/working-with-projects/working-with-images/create-tag-retention-rules/).

## Private node registry foundation

Before the October 10 rollout, read-only Talos inspection found no configured
registry mirrors or extra host entries on the four nodes. The strict mirror patches below remain
a separate rollout; the mesh migration must not activate them implicitly.

Argo CD Image Updater checks Harbor through the private HTTPS listener.
The [Cilium rule](../../clusters/homelab/apps/traefik/image-updater-ingress.yaml)
matches its namespace, ServiceAccount and release labels on TCP 8443.
The listener serves multiple hosts. This transport grant does not restrict
HTTP paths or grant Harbor project access. Keep the existing scoped readers.
After sync check each Traefik endpoint for an allow verdict from the updater,
then verify fresh reconciliation times and unchanged runtime overrides.
Reverting the grant can interrupt registry checks when enforcement is active.

The staged Traefik `traefik-registry` Service reserves `10.96.0.50:443`.
Its dedicated listener permits only Harbor `/v2` descendants and the token
endpoint, preserves Authorization, and excludes management/dashboard routes.
The host-only patch resolves `harbor.stinkyboi.com` there on Talos while retaining
hostname-valid TLS. Cold bootstrap needs an independent image source before
Kubernetes Service routing and Harbor are ready.

The December 15, 2026 readback found less than 3 MiB outside the existing
partitions on each Talos system disk. All four nodes reported a disabled cache,
zero roots and no `IMAGECACHE` volume. Keep the existing disks intact.
[Independent boot qualification](../guides/harbor-image-mirroring.md#independent-talos-boot-qualification)
uses one QNAP-retained archive and one reusable boot medium for serial
LAN recovery. The offline verifier checks all four node inventories and any
explicit prospective aliases against the same cache. Talos cold start requires
the cache on local boot media. Build the inventory from
the installed Kubernetes release and the actual workload references. Talos
defaults can lag the running release. Strict mirrors still require the
bootstrap guard and the protected full-catalog publication receipt.
The [inventory](../../scripts/talos-harbor-mirrors.py) now requires the
Cilium agent, Envoy, operator, Multus and CoreDNS, including init containers.
Reconcile a changed kube-system DaemonSet list before mirror activation.

On October 27, `ztunnel` on the Traefik node was in `ImagePullBackOff`:
its Harbor image depended on the registry listener served through that same
ambient destination. The unavailable registry path also blocked Renovate's
05:00 image pull; that Job reached its deadline without scanning any repository.
At 07:00, a new Renovate Pod on `acer` also failed to pull: events reported
`connect: connection refused` to `10.96.0.50:443`. The
[`traefik-registry` Service](../../clusters/homelab/apps/traefik/values.yaml)
had one ready EndpointSlice backend, the ambient Traefik Pod on `zimaboard-0`,
where ztunnel remained unready. This supports the bootstrap-loop diagnosis but
does not prove its cause or recovery; the successful 06:00 Job used
`IfNotPresent` on `zimaboard-1` and did not establish a fresh Harbor pull.
The [Istio stack](../../IaC/homelab/us-west-2/apps/istio/stack.hcl)
now declares the upstream Docker Hub ztunnel reference at the same digest as
the Harbor image. Read-only Talos inspection found no active `docker.io`
mirror, so the strict mirror rollout remains held; it would send this
bootstrap pull back through Harbor. This is reviewed desired state, not a
recovery receipt. After protected merge and targeted Terragrunt Apply, require
Istio Synced/Healthy, ztunnel Ready on all four nodes, and a later scheduled
Renovate dry run without Harbor token or image-pull errors. The
[Istio runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/istio/README.md#ztunnel-bootstrap-image)
keeps the reviewed rollback path.

The Istiod chart uses `pilot.image` for the discovery container. Only
this parameter selects the mirrored pilot image. Check the authenticated
pull on each node and compare the injected gateway and control plane
renders independently. After rolling Istiod, verify discovery endpoints,
proxy connections, webhook admission and live gateway routes. If discovery
fails, retain the serving replica and revert the parameter through review.
The existing discovery template also triggers a Restricted Pod Security
warning for missing seccomp. Qualify `RuntimeDefault` separately with
discovery, injection and connectivity checks before enforcing it.

The ingress gateway chart leaves the proxy image as `auto`. The
[Istio registration](../../IaC/homelab/us-west-2/apps/istio/stack.hcl)
sets `sidecar.istio.io/proxyImage` on the gateway Pod template. The injector
uses the Harbor mirror of the existing proxy digest. Test a strict Pod
server dry run after rendering and confirm the injected image and gateway
ServiceAccount. Before applying the registration, check a full pull on each
eligible node. Verify the Ready gateway endpoint, runtime digest and route
afterwards. Stop on a failed injection or pull. Preserve the serving replica
and revert the gateway parameter through review if needed.

The gateway chart also emits a Restricted Pod Security warning for missing
seccomp on both the existing and mirrored templates. In a separate gateway
change, set `RuntimeDefault` and preserve the chart's unprivileged port
sysctl. Recheck the injected Pod and exercise the listeners before rollout.
The gateway security context replaces the chart default when set.

[`talos-harbor-mirrors.py --registry-host-only`](../../scripts/talos-harbor-mirrors.py)
preserves the live registry configuration and unrelated hosts. It defaults to
strict validation, uses the matching Talos executable, and requires exact reviewed
main for execution. Preflight checks the dedicated Service, TLS, registry/token
paths and dashboard denial before any node change. Roll out workers first;
correlate an uncached native node pull with Traefik/Harbor logs afterward.

Talos 1.11.3 can expose active `v1alpha1` without `persistent` after a STATE-only
boot. Every helper capture reads the full resource stream and compares all
active/persistent configuration documents when both exist. Missing persistent
is accepted only at initial active resource version 1. A staged/try difference,
changed active version without a counterpart, duplicate/unknown resource, read
failure, or absent active config stops the operation. The same checks run before
and after apply; scope, identity, no-reboot and native-pull gates remain intact.
Offline regression covers these cases without proving a live node rollout.

Harbor PostgreSQL uses the same Docker Hub proxy digest as its backup
Job, with a separate tokenless `harbor-postgres` ServiceAccount. Before
stopping the database, verify a recent backup and its isolated restore.
Require the current image to start with `imagePullPolicy: Never` on every
eligible worker. Stop client writes, verify a clean database shutdown
and confirm the old mount is gone before accepting the new writer.
Check the retained claim, database identity, consistency, service health
and a new backup. Follow [database recovery](../guides/repo-rules.md#harbor-postgresql-recovery)
if the image is missing or startup fails.

The Harbor exporter uses the existing `proxy-dockerhub` cache. Its dedicated
`harbor-exporter` ServiceAccount disables API token mounting and references
only the Docker Hub proxy reader. Verify the same digest, a Ready endpoint
and a fresh Prometheus scrape. If startup fails, stop further changes and
restore the previously verified image from the node cache through a reviewed
revert. Keep direct upstream fallback disabled.

Jobservice pulls from the Docker Hub proxy with a dedicated tokenless
ServiceAccount. Its single writer uses Recreate. Keep the retained job
logs claim bound. Before replacement, check for active jobs, test the
registry and verify a cached-only start of the same image on each node.
If the cache is missing during cold recovery, restore the
[registry path](../guides/repo-rules.md#harbor-nginx-recovery) first.
Leave Jobservice stopped until the image can be pulled through Harbor.
After startup verify its endpoint, log volume, scan scheduling and backup
hook. Preserve the claim if rolling back to a verified cached image.

The Trivy adapter has its own tokenless ServiceAccount for the Docker Hub
proxy. Check the scan queue and verify the image on each eligible node.
Roll the singleton StatefulSet with the existing claim. Verify the previous
mount is gone, the new scanner is healthy and an image scan completes.
Keep the claim intact on rollback. If Harbor is down, restore the registry
path before starting a scanner without a cached image.

The registry and registryctl containers share a dedicated tokenless
`harbor-registry` ServiceAccount with only the Docker Hub proxy reader.
Their image cache must survive the Recreate gap. Test both cached starts
on every eligible node and keep the existing registry claim. Follow
[registry recovery](../guides/repo-rules.md#harbor-registry-recovery)
for an empty cache or failed start.

The Harbor nginx Deployment uses the Docker Hub proxy and its own
`harbor-nginx` ServiceAccount with API token mounting disabled. Both
`/v2/` and `/service/token` pass through nginx. Keep the rolling surge
and test a cached-only start on each eligible node before replacement.
Follow [manual nginx recovery](../guides/repo-rules.md#harbor-nginx-recovery)
if the registry cannot serve its own image.

Verify enforcement separately from policy presence. Harbor nginx's TCP/8080
ingress requires the named service accounts and labels for the Istio
gateway, Traefik and the local bootstrap job. Harbor component
and vulnerability-exporter metrics ingress selects the labeled Prometheus Pod
in `monitoring` on TCP/8001 and TCP/8080, respectively. Prove these paths on
the isolated enforcing canary before activation. Traefik's Istio policy
admits the four declared LAN node addresses and their four individual `cni0`
bridge plus four `flannel.1` overlay `/32`s as unauthenticated sources on port
9443. It also admits only `cluster.local/ns/automation/sa/renovate` as an
authenticated Pod source on that port, not on the shared private listener.
Host-to-Service SNAT can select a bridge locally or an overlay source across
nodes; whole Pod CIDRs remain excluded. Authenticated Talos reads confirmed
bridges `10.244.1.1` through
`10.244.4.1` and overlays `10.244.1.0` through `10.244.4.0` on nodes `.199`
through `.202`, respectively.
With Cilium, a remote node can arrive with its node identity. On a
Traefik node, the same pull can reach the local replica from the Istio
host address `169.254.7.127`. The [registry listener policy](../../clusters/homelab/apps/traefik/registry-node-ingress.yaml)
covers both paths on TCP 9443. Verify [both paths](../runbooks/traefik-cutover.md#node-pulls-during-cilium-migration)
before accepting a node. A local timeout can be hidden by a remote retry.
Trusted node-local traffic still has Istio's bypass behavior. The listener's
path boundary and Harbor's artifact authorization remain required.

The first host-only mapping on `zimaboard-1` (`10.1.0.201`) was applied with
`NoReboot` and read back on October 10. Its uncached pull failed before Traefik:
ztunnel rejected source `10.244.3.1` at registry port 9443. The repository-owned
rollback subsequently removed that Harbor hosts entry without reboot, verified
in `/etc/hosts`. No successful private node pull is claimed. Merge and converge
the source-policy correction before retrying; hold remaining nodes and Harbor
DNS until every node passes an uncached pull with correlated registry logs.

On October 11, the first `zimaboard-2` host-only attempt timed out because
cross-node SNAT used overlay source `10.244.4.0`, which the earlier eight-address
policy omitted. Destination ztunnel logged six denials; Traefik received none.
The exact overlay addresses are now declared for port 9443 only. This source
repair is not successful pull acceptance: converge it before retrying and require
successful manifest/blob requests from the corresponding node, alongside the
native pull result. See the [dated incident](../runbooks/traefik-cutover.md#observed-cross-node-registry-rejection).

Separately, `zimaboard-2` rebooted and returned Ready at 21:29:52 UTC after a
21:13:45 NotReady event. At 21:31–21:32, authenticated Talos reads and all eight
scheduled Pods were healthy. The helper had rejected preflight before changing
that node. Bounded current-boot logs did not identify the cause; prior-boot
logs were unavailable. Require fresh all-node readiness and current leases
before retrying. If it flaps, retain prior-boot and hardware power evidence
privately; do not bypass readiness or issue an ad hoc reboot. The
[cutover record](../runbooks/traefik-cutover.md#observed-node-readiness-interruption)
keeps this as an unresolved observation, not durable recovery proof.
See the [host-only runbook](../guides/harbor-image-mirroring.md) and
[ingress contract](../runbooks/tailnet-ingress.md).

### Renovate GHCR lookups

The hourly runner's [native Docker lookup rules](../../renovate.json) use
Harbor for the two NOFX build bases, Harbor's signing Cosign image and Multus.
The Docker Hub and GHCR readers use separate HTTPS origins on the same
registry-only ClusterIP, with ports 443 and 5443 feeding the same Traefik
listener. Each token challenge preserves its incoming origin. Verify fresh
GHCR tag and digest responses and continued Docker Hub lookups in the
scheduled dry run. The [runner](../../clusters/homelab/apps/renovate/config.js)
allows 210 seconds for each Cosign tag page. Check the last page and the
release digest before accepting the lookup.
See [Verify Harbor lookups](../guides/renovate.md#verify-harbor-lookups).

The [native extraction test](../../scripts/ci/renovate-repository-roundtrip-test.mjs)
checks four incomplete Helm image expressions that the Kubernetes manager
would query as `latest`. Exact file and package exclusions leave the Helm
inputs and other workload references unchanged. These exclusions do not
establish runtime update coverage.

### Renovate Docker lookup gap (2026-10-19 UTC)

Read-only inspection of a successful
[legacy GitHub Actions Renovate run](https://github.com/Stuhlmuller/renovate/actions/runs/39193708267) found
12 failed Harbor Docker lookups. Its token probes timed out; the overall run's
success did not prove Harbor version discovery worked. These hosted-runner
timeouts do not establish the cause of the separate cluster failure. Keep
detailed Job logs restricted because they can name private packages.

The [hosted Renovate relay candidate](../runbooks/traefik-renovate-registry-candidate.md)
is a standalone Kustomization at zero replicas outside the active Traefik
Application. It prepares a private TCP 443 route from the dedicated hosted
runner to the registry-only listener, with Harbor TLS, SNI, and the token
realm preserved. The [offline fixture](../../scripts/ci/renovate-registry-relay-test.py)
checks that the active overlay excludes it and verifies the route and its
identity boundary. A separate activation must verify signed Tailnet Lock
enrollment, persistent relay state, the protected companion workflow, and a
read-only OCI lookup plus access denials before using the route for hosted
Renovate runs.

The first manual in-cluster dry run used the default `automation` service
identity and resolved Harbor through the shared private Traefik listener on
8443. Destination ztunnel rejected its HBONE connections under the existing
[authorization policy](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml)
before they reached Traefik; Renovate reported TLS `ECANCELED`. The
[repository-owned repair](../guides/renovate.md)
gives the unsuspended full dry-run CronJob a dedicated no-token ServiceAccount
and a Pod-local alias for `harbor.stinkyboi.com` to the registry-only
`10.96.0.50:443` Service.
Istio admits that exact identity only on port 9443. The listener still routes
only OCI and token paths. Local route tests and rendering pass. The 18:00,
19:00, and 20:00 UTC scheduled scans completed repository coverage without
reported lookup errors, but none proved an eligible Harbor transport or version
discovery path. A post-convergence eligible lookup must show transport,
expected public or unauthorized responses, and actual version discovery
before writer cutover. If an eligible private source needs a Harbor credential,
add a reviewed secret contract before enabling writes.

### cert-manager v1.20.5 security prerequisite

The [Harbor image catalog](../../scripts/config/harbor-images.json) retains
the five deployed cert-manager v1.20.3 rollback digests and stages official
v1.20.5 indexes for the controller, CA injector, webhook, ACME solver and
startup API check. Anonymous scans of all ten Linux amd64 and arm64 images
found package inventories and zero fixable HIGH or CRITICAL findings with the
November 22, 2026 Trivy database. The latest v1.21.3 release still has fixable
findings.

The [Jetstack v1.20.5 chart package](https://charts.jetstack.io/charts/cert-manager-v1.20.5.tgz)
has SHA-256 `1cd093ea8b069bd136acfdc8d20002096e880ce0944854e78b4448cfb7aa8a15`.
The candidate render preserves the existing resource identities, webhook
settings, RBAC and the CRD served and storage versions. Verify all five indexes through authenticated
Harbor pulls in the protected full-catalog run. Then update the Argo chart, chart
inventory and five runtime digests together. Verify the exact GitOps revision,
webhook readiness and non-production certificate issuance and renewal.
See [issue #919](https://github.com/Stuhlmuller/homelab/issues/919).

## Identity And State

The SSM catalog declares Harbor SecureStrings. `harbor-secrets` renders
the administrator, internal-service, encryption, database, and project-robot
values. The bootstrap Job reconciles the private `homelab` project with `pull`
and `publisher` robots and the public upstream-only `mirror` project with
separate `publisher` and `pull` robots. The publisher has pull/push permissions
and no artifact deletion; the reader has pull only. Source-controlled bootstrap
credentials stay outside this public repository.

The bootstrap Job logs fixed phase names for API readiness, project and robot
policy, and registry policy. Use the last phase message to locate a timeout.
Verify Job completion separately from the Harbor health endpoint, which can
report healthy while bootstrap is still running.

The reviewed Stage A saved plan created and metadata-verified
`/homelab/harbor/mirror-robot-pull-password` without exposing its value. It made
only the reader parameter and identified exact-ARN reader-policy changes;
unexpected shared dependency changes remain outside scope. On clean reviewed
main, run `(cd IaC && terragrunt stack generate)` before entering the generated
`IaC/homelab/us-west-2/shared/aws-ssm-parameters` unit for reader-plan review. The plan may create
the reader parameter and change only identified exact-ARN reader-policy entries,
including deterministic chunk creation or rebalancing; its wider shared
closure needs separate approval.

The Stage B desired-state consumer advances `harbor-secrets`' `OnChange`
revision to `v4` and mounts the reader key in the bootstrap Job. After External
Secrets materializes the target Secret, a bootstrap execution can create or
patch the reader robot. Require ExternalSecret Ready and successful PostSync
completion before accepting reader-robot, authenticated-receipt, or Talos
prerequisites. The Stage A parameter alone creates no robot, receipt-read
behavior, workload registry access, or node change. Do not use periodic refresh:
it would regenerate Harbor's salted bcrypt registry password hash. The public
`mirror` project remains public until a separate reviewed Talos path validates
authenticated pulls on every node before a privacy flip.

The native receipt scan robot has a separate SSM parameter,
`/homelab/harbor/robot-scan-password`, with an exact-ARN External Secrets reader
grant. The version 1 `SecureString` and reader grant were verified read-only;
a targeted plan from `main` at `f6506136` found no changes on 2026-10-18.
The parameter alone does not create the robot or start a receipt workflow.
See the [SSM contract](../guides/secrets-aws-ssm.md).

The protected native receipt copies complete source and authenticated Harbor
indexes into local OCI layouts, then compares their root bytes and required
platform descriptors. Exact child scan queries request Harbor's vulnerability
report type before accepting complete zero-count scans. Version 2 receipts also
require successful native SBOM generation for every required child. The existing
pull robot reads the immutable SBOM accessory and document; the verifier checks
both SHA-256 hashes, the exact subject child, and reachable SPDX library packages
with supported versioned package identifiers. Container-root, OS-only and
file-only inventories fail. Version 1 receipts cannot prove this coverage. Pull-request lint lacks
commit-status write permission; the trusted base provenance workflow owns its
receipt status. It checks the event PR head against the current GitHub PR record
and requires its target to be `main`. Open PRs use current main as the comparison
base. A queued event whose exact head has already merged uses the PR's premerge
base, so receipt changes still undergo immutable artifact verification. Closed
unmerged PRs and superseded heads fail. It rechecks on `main` pushes only when exact
base/head native receipt entries differ. Unreadable state or a missing receipt
map is included and fails closed. Unrelated open PR heads keep
their earlier status, avoiding repeated writes to GitHub's per-head/context
status limit. See the [mirror runbook](../guides/harbor-image-mirroring.md).

Verify the staged n8n image in the [full catalog](../guides/harbor-image-mirroring.md#delivery)
before changing the consumer. Keep paused workloads inactive.

NOFX gets only the read-only robot through its namespace-specific SSM alias
`/homelab/nofx/harbor-pull-password` and `harbor-pull` Docker config Secret.
Retain the database, registry blobs, signing certificate and encryption key
as a recovery set. The active `harbor-postgres-qnap` database claim,
`harbor-registry` blob claim and `harbor-postgres-backup` dump claim share the
QNAP failure domain. `harbor-postgres-local` on `acer` is the retained former
database claim. Use a writer fence and matching database and blob recovery
points, with independent copies outside the NAS. See
[Harbor storage and recovery](../guides/storage-nfs.md#harbor-oci-registry).
The [isolated database rehearsal](../guides/application-recovery.md#harbor-database-rehearsal)
checks a logical backup before a same-digest PostgreSQL restart. Keep the
reader separate from the restore Pod. A successful rehearsal leaves the
paired registry recovery requirement open.

The rollout also exposed a static-check input mismatch: tracked gzip fixtures
were passed to the text-only Checkov wrapper. CI now uses the same pinned
pre-commit text selection; malformed selected text still fails closed.

## AgentBox credential rollout

The [AgentBox credential boundary](../architecture/secrets-and-identity.md#agentbox-registry-credential-prerequisite)
starts with independent SSM declarations and the intended targets in the
[secret matrix](../guides/secrets-aws-ssm.md). Source declarations do not prove
that the parameters, Harbor robots or pilot consumers are ready.

1. **Apply parameters.** Review the private saved plan for the shared SSM unit
   and its reader-policy changes, then apply reviewed `main` through the
   [declared apply path](../guides/ci-cd.md#local-equivalents). Verify both
   parameter names, types and versions without displaying values. Complete this
   prerequisite before landing their ExternalSecret consumers.
2. **Reconcile Harbor.** Add the AgentBox ExternalSecret mappings and bootstrap
   configuration for the private project and its separate reader/publisher
   robots. Advance the `OnChange` revision, require `harbor-secrets` Ready and
   successful PostSync bootstrap, then verify the project-only permissions.
3. **Enable pilot consumers.** Register the approved developer namespaces and
   their scoped External Secrets access. Materialize only the reader as
   `harbor-pull` in `agentbox-pilot-a` and `agentbox-pilot-b`; verify authenticated
   image pulls before running boxes. Keep publication/signing credentials out
   of developer namespaces.

The [Harbor Application](../../IaC/homelab/us-west-2/apps/harbor/stack.hcl)
inherits automated synchronization of `main` from the
[shared defaults](../../IaC/stack-defaults.hcl). Merging later consumer or
bootstrap changes can therefore change running Harbor even while pilot
enablement remains pending; complete the parameter prerequisite first.

## Image Scanning

The chart enables Trivy with a retained 5 Gi cache. The repository-owned
PostSync bootstrap sets and verifies `auto_scan: "true"` and
`auto_sbom_generation: "true"` for the `homelab` and `mirror` projects on
creation and subsequent syncs. New image pushes trigger scans and SBOM
generation. The [historical backfill CronJob](../../clusters/homelab/apps/harbor/scan-backfill-cronjob.yaml)
submits missing reports of each type for retained private `homelab` images at
05:15 Pacific daily. It verifies private project scan policy, leaves existing
reports and active scans alone, and excludes signatures and attestations.
On a dropped connection or HTTP 502–504, the [API client](../../clusters/homelab/apps/harbor/bootstrap.py)
retries only the interrupted list page after one and two seconds. Changed
totals, duplicate IDs and invalid responses still stop inventory. Writes are
never replayed by the page reader. Check the Job and completed reports separately.
See the
[backfill runbook](../guides/harbor-image-mirroring.md#historical-scan-backfill).

On December 6, 2026, both native Chainguard imports reached their reviewed
digests. The amd64 vulnerability and SBOM jobs failed with an internal registry
pull denial. The arm64 reports completed. The error matches the
[upstream scanner startup race report](https://github.com/goharbor/harbor/issues/23082#issuecomment-7038536125).

For this error, compare the affected child digest with the reviewed index and
retry only the failed scan or SBOM operation in Harbor. Wait for each retry to
finish before starting the next. Serial retries recovered all four reports on
December 6, and the [protected receipt](https://github.com/Stuhlmuller/homelab/actions/runs/47626390537)
verified the complete authenticated pulls, vulnerability reports, and SBOMs.
Keep the scan policy and receipt credential permissions in place.
The bootstrap also reconciles a midnight UTC native scan-all schedule for
retained artifacts. The vulnerability exporter includes the three proxy
projects alongside `homelab` and `mirror`. Its per-project coverage gauge
counts scannable platform manifests without a successful report, including
pending and failed scans. [Pull-through cache runbook](../guides/harbor-image-mirroring.md#pull-through-cache-projects)

Backfill traverses the complete repository/artifact inventory, including histories
over 1,000 artifacts, bounded at 1,000 repositories and 10,000 total artifacts
before submitting scans; duplicate IDs and inconsistent pagination fail closed.
Scan-summary requests use ten-artifact pages: a 100-artifact page exceeded the
ten-second request timeout during the Distribution v3 rollout. The recurring
Job has a ten-minute deadline, forbids overlapping runs, and reports failure
independently of Argo sync. Argo CD's 15-minute operation budget includes runtime
readiness: the cold exporter reached readiness and bootstrap succeeded, but
the initial backup was terminated at that limit. The reviewed
`scripts/harbor-full-sync.py` recovery path checks current main, exact sources,
healthy runtime and the specific prior controller timeout before one full sync.
Its fresh operation must complete bootstrap and backup; it does not relax the
shared timeout or skip readiness. The separate robot inventory retains its
1,000-object safety bound.
The recovery command uses a temporary loopback Argo API with explicit namespace
and Kubernetes context: CLI v3.3.6 ignores `--kube-context` during `--core`
startup. This transport does not edit kubeconfig and is stopped on exit.
See [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/README.md).
The sync request uses the Application's declared targets. For an automated
application, Argo CD checks those target strings before resolving revisions,
so requesting an explicit Git SHA for a `main` source fails. The helper's
preflight and postflight detect current-main drift and require the exact
resolved revision. These checks cannot lock the branch during the sync.
The postflight check requires the values-only source to omit both
`path` and `directory`. Only the companion source renders Git manifests.

Grafana receives `harbor_vulnerability_critical_total` from the repository-owned
Harbor vulnerability collector. It queries completed scan summaries for all
six expected projects (`homelab`, `mirror`, `agentbox`, `proxy-dockerhub`,
`proxy-ghcr`, `proxy-quay`) and emits aggregate counts per project, without artifact
names, digests, CVE IDs, or credentials in metrics. The Grafana rule alerts at
critical severity after five minutes for a nonzero count; absent data and
evaluation errors also alert. The collector attempts refreshes every five minutes
with one active inventory. Serial collection sometimes exceeded the
11-minute freshness limit. Two workers can now read different repositories
in parallel. Each has its own HTTP client and reads pages in order. Only
a complete inventory replaces the previous totals.

Core assembles these summaries. During the two-worker refresh, Core
used nearly its full CPU and was throttled in more than nine out of ten
scheduling periods in a five-minute sample. The first collection took
665 seconds. The [Core resources](../../clusters/homelab/apps/harbor/values.yaml)
reserve 750 millicores and allow bursts to 1,500. Check worker capacity
for a rolling update, including one extra Pod. Compare throttling, scrape
health and consecutive completion times after the rollout. Require fresh
totals for all six projects within the existing limit. If registry
health or worker capacity regresses, revert both CPU settings together.

When extending the project list, hold Harbor and Prometheus automatic
sync before merge. Sync the collector ConfigMap and its matching Deployment
revision first. Check both metrics for the new project and two successful
inventories. Then sync the missing-project alert, check rule health and
restore both saved sync settings. Roll back the alert first if the collector
needs to return to its previous list. Keep scan findings advisory.

The artifact query includes referenced children with `base=*`. Harbor
[assembles scan summaries per returned artifact](https://github.com/goharbor/harbor/blob/v2.15.4/src/server/v2.0/handler/artifact.go#L104-L122).
With a 100-item page limit, the first two inventories including children
failed with transport errors. The exporter now requests 20 at a time, filters for
Docker and OCI image configurations and omits tag and accessory details.
It rechecks empty repository results without the media filter.
Repository counts can omit untagged children. Only known platform images
contribute to the totals. Index aggregates and attestations are excluded.
Missing, pending or failed platform reports count as unscanned.

If backfill queues zero reports while unscanned counts persist, compare the
current task states with Jobservice connection errors. Backfill skips
existing reports, including failed attempts. Verify both Cilium grants for
the Jobservice and PostgreSQL identities. Sync receiver ingress first, then
sender egress. Confirm a successful new scan and a falling backlog before
claiming recovery. Use the scheduled scanner and keep the alert enabled.
For rollback, revert the two grants together through a protected PR and
remove sender egress first.

Retain the 30-second read timeout and three transport attempts per GET.
Check that two inventories complete, all six projects report both series and
the stale alert clears. Any changing total, repeated ID or incomplete
page invalidates the inventory. Cached metrics expire after 11 minutes.
Bump the script revision on every change to replace the subPath mount.
To roll back, revert the script and Pod annotation together. If the
previous query times out, treat coverage as unknown until a complete
inventory succeeds.
The exporter allows two minutes for Python startup and twelve minutes for rollout
progress. Startup, liveness, and readiness use `/livez` to check only the local
HTTP server. A cold inventory or unavailable Harbor API can leave the metrics
cache stale while the server is healthy. Requiring a fresh inventory for
readiness blocked Argo from advancing Harbor's sync. Prometheus still scrapes
`/metrics`, which returns HTTP 503 and omits project totals while the cache is
missing or expired. Probe responses allow five seconds, matching the other
Harbor workloads. The former one-second liveness timeout restarted the
exporter twice under load and discarded its metrics cache.
The raw Grafana query preserves healthy zero-valued project series while missing telemetry enters Alerting. A completed
Harbor scan that omits its zero-valued `Critical` severity bucket contributes
zero. Triage in
Harbor, then rebuild and roll out a
remediated image through GitOps. Source: `projects/harbor-vulnerability-exporter/vulnerability-exporter.py`,
`clusters/homelab/apps/harbor/vulnerability-exporter.yaml`, and
`clusters/homelab/apps/grafana/values.yaml`.

### Scan observability

The Prometheus `harbor-scan-health` rule group covers monitoring gaps without
duplicating Grafana's critical-CVE alert or affecting image pulls. It warns when
the collector is missing or its last successful inventory is older than the
11-minute cache, after a minute of persistent absence/staleness, when expected
critical/unscanned series are absent while the collector is fresh, or when
unscanned manifests persist for 25 minutes.
The unscanned hold allows the observed 545-second inventory plus a scan and
collector refresh window. A separate warning observes sustained increases in
`grafana_alerting_rule_evaluation_failures_total` for ten minutes, including the
SQLite-backed Grafana evaluation failures seen on QNAP.

For a collector alert, inspect the Prometheus target and exporter logs for
Harbor API, cache-expiry, or pagination errors. For missing project telemetry,
compare emitted series with the fixed `PROJECTS` list in the exporter. For an
unscanned alert, check Harbor scan status and the bounded historical backfill;
the metric includes pending/failed reports and is not a CVE count. For Grafana
evaluation failures, inspect Grafana's evaluator logs and SQLite lock errors;
this Prometheus warning remains independent of Grafana's own alert state.

Rollback is a reviewed revert of
`clusters/homelab/apps/prometheus/harbor-scan-health-prometheusrules.yaml` and
its Prometheus Kustomize entry. This removes only the new warning coverage; it
does not change Harbor, Grafana, retained data, existing CVE alerts, or pulls.

Grafana's `Security Overview` dashboard uses the same aggregate metric to show
critical-CVE totals and trend by project, affected-project count, collector
freshness, and scrape health. It intentionally remains aggregate; triage image
and CVE detail in Harbor. Missing telemetry shows an explicit orange warning
in the current-state stats; a successful zero count remains green. Source:
`clusters/homelab/apps/grafana/dashboards/security-overview.json`.

On 2026-10-04, Prometheus reported the collector target down because its
`/metrics` endpoint returned HTTP 503. The dashboard must show this as missing
scan data and one scrape target down; investigate collector-to-Harbor API
collection separately before treating a blank CVE total as healthy.

Read-only acceptance on 2026-09-28 found scan-on-push enabled in both projects
and Trivy v0.72.0 healthy. Both running NOFX images had successful reports:
backend `6dfec7dd502b` (5 critical, 65 high findings) and frontend `210a1bd9ca7e`
(2 critical, 58 high findings). Remediation requires reviewed dependency/base
image updates and rebuilt images; successful scanning does not imply no known
vulnerabilities. Six retained historical images had no report, motivating the
bootstrap backfill. On 2026-09-29, the automatic PostSync job applied
[PR #1101](https://github.com/Stuhlmuller/homelab/pull/1101) at `453e935c563d`.
All 26 retained private image manifests reported successful scans at 00:18 UTC,
with no missing, pending, running or failed reports. The last of the six
historical scans completed at 00:16:55 UTC; Harbor was Synced/Healthy.
The earlier in-progress
mirror copy had successful scans for all 62 uploaded runnable manifests and
16 indexes inspected; 15 unscanned objects were in-toto attestations. This
snapshot does not establish scan completion for images not yet uploaded.

The [local-path controller rebuild](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/local-path-provisioner/README.md)
produces a local, two-platform OCI candidate from pinned Rancher source. Its
scan records the complete linked Go package inventory, compiler and module
sums, and fresh fixable HIGH/CRITICAL results for each immutable child.
Protected private-image publication and non-destructive access to existing
Cordium volumes are later acceptance steps.

## Full-catalog application image publication

`harbor-mirror.yml` verifies every catalog image through Harbor on a
path-filtered push to protected `main` and weekly. Each serial batch verifies
at most seven catalog references with the mirror reader, checking digest aliases,
source tags and complete authenticated pulls. The full receipt requires every
batch to pass. Only an approved Harbor import can supply a missing artifact.
The [enrollment check](../guides/harbor-tailscale-production.md#identity-and-access)
disables the action's initial subnet routes and verifies tailnet DNS before
AWS access. Supplying a second route flag at join fails before any pull.
Smaller workload inventories describe subsets of the full catalog.

Fleet uses the fixed `scripts/config/harbor-fleet-images.json` subset, covering
exactly its rendered Fleet, MySQL, Redis and bootstrap Python images. CI rejects
missing, extra or non-inventoried sources. The full check validates the reviewed inputs
and reads only the fixed Harbor destination repositories.

The [Homepage inventory](../../scripts/config/harbor-homepage-images.json)
records the older mirror publication scope. The [Compass stack](../../IaC/homelab/us-west-2/apps/compass/stack.hcl)
assigns runtime digest updates to Argo CD Image Updater through the GHCR
proxy. The catalog check accepts a tagged proxy source only for an exact
owned file and selector with a project reader and matching Renovate
exclusion. Check [first sync and recovery](../guides/argocd-image-updater.md#compass-runtime-updates)
before enabling the controller on a new cluster.

The full catalog includes Bazarr from the fixed
`scripts/config/harbor-bazarr-images.json` subset: its Bazarr app image and
BusyBox init image. CI compares that subset with the Kustomize render and
app-template image declarations; the pinned app-template chart adds no default
containers. Missing, unused or non-inventoried sources fail validation. The
protected-main full-catalog run verifies these digests before registering the
Application. Talos mirrors keep `skipFallback: true`; an upstream digest pin
cannot make an uncopied image pullable. See the
[Bazarr rollout](../guides/argocd-app-onboarding.md#bazarr-rollout-and-recovery).

The full catalog includes Traefik from the fixed two-image
`scripts/config/harbor-traefik-images.json` subset of the reviewed full catalog.
It includes the ingress image and exact `pause:3.10` native node pull probe.
It preserves all-platform digest copying, the reviewed tag alias and fresh
complete authenticated Harbor pulls. No caller-supplied image, path or destination is
accepted. The successful full-catalog publication is required before the
consuming ingress rollout.

The full-catalog inventory includes the pinned Codeberg k8s_gateway image from
[`harbor-dns-images.json`](../../scripts/config/harbor-dns-images.json).
Protected run [39161113974](https://github.com/Stuhlmuller/homelab/actions/runs/39161113974)
completed at exact `main` `5558f8c1` with matching digest and a complete
authenticated Harbor pull. It does not prove full-catalog coverage or live
resolver health.

The [private DNS gateway](../../clusters/homelab/platform/tailnet-dns/values.yaml)
uses that Codeberg mirror at the same digest. Verify the exact image on each
eligible node with an authenticated pull before rollout. Keep the private
names, two replicas and both Tailscale Services intact. Check both endpoints
and test private A and AAAA answers over UDP and TCP plus public fallthrough.
If the new image cannot start, preserve the serving replica and restore the
previously verified cached image through reviewed rollback. Keep the DNS
route to Harbor working during recovery.

The catalog contains the pinned
`quay.io/prometheus/prometheus:v3.11.3-distroless` digest through
[`harbor-prometheus-images.json`](../../scripts/config/harbor-prometheus-images.json).
It preserves the normal source digest, destination digest, alias, and fresh
complete authenticated Harbor pull checks. Full run
[39906968373](https://github.com/Stuhlmuller/homelab/actions/runs/39906968373)
stopped at this image with public `destination-copy` / `command-failed` at item
196/214; that run produced no complete catalog receipt. The later protected
[`all` run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180)
passed all 214 reviewed images and authenticated Harbor pulls. The earlier
scoped success alone qualified only this image, not the full-catalog Talos gate
or the other Prometheus stack images. Destination-copy failures with private
Skopeo `writing blob` or `writing manifest` diagnostics now emit fixed `blob-upload-failed` or
`manifest-upload-failed` categories; unknown failures remain `command-failed`
and do not trigger another copy client or an automatic write retry.

The catalog contains eight update digests from
[`harbor-renovate-images.json`](../../scripts/config/harbor-renovate-images.json):
Fleet, Harbor PostgreSQL, Multica Python and Redis, Dispatcharr, Bazarr, n8n,
and the Renovate runner.
Each consuming Renovate PR still needs its own validation and live acceptance.

Run titles record the full catalog and full revision. Full-catalog Talos
mirror verification requires `Mirror all @ <run head SHA>` and the unchanged
publication bundle. Scoped, untitled and mismatched-revision receipts fail
before registry checks. Without eligible publication evidence, the cutover
stays blocked. See `scripts/talos-harbor-mirrors.py` and the
[publication runbook](../guides/harbor-image-mirroring.md).

The [operator readback](../guides/harbor-image-mirroring.md#read-back-the-full-catalog-without-publishing)
can independently check the full catalog through Harbor. It validates all
listed platforms and their blob bytes using the existing mirror reader and
reports a revision-bound summary after every image passes. The protected
publication receipt and independent bootstrap checks still gate Talos changes.

The full-inventory workflow has no verified successful run as of October 3.
Run `36511537440` failed after 75 minutes copying an unrelated Python image
with sanitized category `transport-failed`; that missing digest remained in the
148-image inventory. Fleet's initial rollout therefore uses the fixed scope to
avoid coupling deployment to the full historical mirror audit. This does not
establish full-inventory mirror completion.

## Image Publication

Path-filtered pushes to protected `main` and the weekly schedule verify the
full catalog automatically. The [source guard](../../scripts/ci/harbor-publication-source.sh)
checks the repository, event, branch, workflow identity, checkout SHA, and
unchanged publication inputs before credentials and again before reading Harbor. A
run can finish on an ancestor only when the workflow, publisher, validation
rules, and full catalog inputs are byte-identical to current `main`. A source
change requires a new protected-main push or scheduled run. The workflow never changes the mutable canary.

### October 11 duplicate-index failure

Full-catalog runs `38108370598` and `38117127796` failed at the pinned LiteLLM
database index. Its eight descriptors repeat four child digests twice. The
second run's parent-index write correlates with PostgreSQL `unique_reference`
failure at `08:53:38.389Z`, matching
[Harbor issue #16718](https://github.com/goharbor/harbor/issues/16718).
Child writes succeeded, but the parent was unavailable by digest and either tag.
Keep immutable source bytes and attestations intact; no live schema repair or
index normalization is part of the ingress cutover.

A fresh full-catalog attempt on October 19 (run `39190983355`)
hit the same index and PostgreSQL constraint. The upstream index repeats the
Linux amd64 child `sha256:2791e3241d7fa59ad942c54c237fb0d53a140b52fad2bd4b40c14a873dbc14a8`;
all four observed nodes use amd64. The fixed
[LiteLLM scope](../../scripts/config/harbor-litellm-images.json) published that
digest-only child while the original consumer remained intact. The exact-main
[protected run `39210811031`](https://github.com/Stuhlmuller/homelab/actions/runs/39210811031)
passed the source digest check and complete authenticated Harbor pull. The
[consumer source](../../clusters/homelab/apps/litellm/values.yaml) now pins this
child and the full catalog excludes the failing index. This retains the image
selected by the current amd64 nodes, but omits arm64 and attestation
descriptors; re-evaluate before adding arm64 nodes. The later protected
[`all` run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180)
passed the revised 214-image catalog. The earlier scoped receipt alone did not
prove full coverage or authorize strict Talos mirrors.

The two-image Traefik inventory covers only the selected images.
Native pulls on every node remain required before Harbor DNS
changes; global `skipFallback` mirrors still require full publication. See the
[recorded failure and repair boundary](../guides/harbor-image-mirroring.md#duplicate-index-publication-failure).

### Harbor 2.15.4 catalog prerequisite

The [full image catalog](../../scripts/config/harbor-images.json) stages all nine
Harbor 2.15.4 component digests beside the active 2.15.2 entries. This changes
no running Pod. Verify all nine images through the protected full-catalog workflow before
merging the separate consumer upgrade. Previously, the revised LiteLLM catalog passed protected `all` run `40011909180`.
That upgrade must verify singleton nginx retains a rolling update, so its existing
Pod serves Harbor while the replacement pulls.
See the [publication runbook](../guides/harbor-image-mirroring.md).

The registry Deployment uses `Recreate`, so its two 2.15.4 container images
must be cached before the old Pod stops. After protected publication, the
[Talos operator](../../scripts/talos-harbor-mirrors.py) can pre-pull exactly
the reviewed registry and registryctl pins into each node's CRI cache from
exact reviewed `main`; it verifies cache aliases after each pull. Audit all
four node caches again immediately before the consumer merge. This cache gate
does not establish rollout health. See the [operator steps](../guides/harbor-image-mirroring.md).

### Identical-reference core repair candidate

The [maintained core recipe](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/harbor-core/README.md) pins upstream
Harbor v2.15.4 source and its archive hash, the official amd64 runtime image and
a public Chainguard Go builder. Its source patch deduplicates only identical
database relations for the same child. Differing digest, platform, URL or
annotation metadata fails before any DAO write. The artifact digest and
descriptor list remain intact; this repair changes no registry index bytes or
database schema.

The recipe verifies the archive before safe extraction and applies all six
committed patches. Native tests reproduce the unpatched unique-reference
failure, then require the repaired manager suite, proxy-manifest digest
regressions and complete core compilation. A cold tagged manifest GET computes
the canonical digest from the exact payload bytes when upstream metadata has no
digest; digest-pinned requests retain their requested supported algorithm. Both
`Docker-Content-Digest` and ETag must match the response body. API bindings use
upstream's pinned Swagger v0.33.1 and templates. Image build tests run without
networking after dependency download; the runtime preserves the upstream
payload, user and entrypoint and declares its loopback health probe.

The [disposable registry fixture](../../builds/harbor-core/registry-test.py)
then prepares pinned v2.15.4 services with this candidate core. It publishes no
host ports; the service network denies external traffic. The test client shares
the proxy's network namespace and uses `127.0.0.1:8080`. Proxy and jobservice
startup waits for the candidate core's health check. Eight
identical OCI child descriptors must survive a push and complete pull unchanged,
including the child manifest and both blobs. The PostgreSQL query requires one
parent/child relation. Temporary credentials, containers, network and data are
fixture-owned and removed on exit. This gate uses no production inputs; passing
it remains separate from original full-catalog and live publication acceptance.

```mermaid
flowchart TD
    Source["Verify pinned source archive"] --> Baseline["Require original duplicate-reference failure"]
    Baseline --> Repair["Reject conflicts and deduplicate identical relations"]
    Repair --> Compile["Pass manager tests and compile core"]
    Compile --> Candidate["Build held runtime candidate"]
    Candidate --> Registry["Push and pull unchanged repeated index in disposable Harbor"]
    Registry --> Database["Require one PostgreSQL child relation"]
```

The candidate's build gate checks original failure and repaired behavior before
creating an image; it does not authorize rollout.

No active consuming image, credential producer or live database changes are included.
Linux image build, disposable Harbor/PostgreSQL index push/pull with unchanged
digests, complete private scans and protected publication remain gates. Couple
any v2.15.4 rollout with matching chart/components and verified database/blob/key
backups. Keep the upstream cold-bootstrap and rollback paths. Source-manager
tests alone do not establish real database, registry, CVE or workload acceptance.

On 2026-10-11, [candidate CI at `e3f58417`](https://github.com/Stuhlmuller/homelab/actions/runs/38164012314/job/114542676251)
passed Linux build and the isolated registry/PostgreSQL fixture: eight index
descriptors, child manifest and both blobs remained unchanged, with one database
relation. This is fixture acceptance, not full-catalog publication or deployment.
The [sanitized fixture receipt](../evidence/harbor-core-registry-fixture-2026-10-11.json)
retains the job/head/index identities and log hash without runtime credentials.

The same day's [sanitized base-scan receipt](../evidence/harbor-core-base-scan-2026-10-11.json)
records a separate local Grype 0.112.0 audit of the pinned upstream v2.15.4
runtime base. Original manifest/config/blob hashes were checked; the fresh
database was valid and no finding filters or exclusions were enabled. It found
32 Go package matches across 26 advisory IDs: three critical, 15 high, six
medium, two low and six unknown severity. Twenty-six matches report fixes;
four report no fix and two have unknown fix state. These are scanner matches,
not proven exploitability or results for the rebuilt candidate. Remediate the
compiler/dependency findings, inspect unresolved advisories against source and
reachability, then scan the exact rebuilt Linux image before publication.

The [dependency patch](../../builds/harbor-core/patches/0003-security-dependencies.patch)
requires Go 1.27.2 and pins resolved updates for NTLM, networking, crypto, Helm,
telemetry and compression. It replaces gorilla/csrf with the advisory-recommended
`filippo.io/csrf/gorilla` compatibility package. Browser protection now checks
origin/Fetch metadata; response token headers remain, but tokens are ignored and
nonbrowser requests remain allowed. The declared key contract and invalid-key
refusal stay intact. The complete middleware suite and ten
[browser/session compatibility cases](../../builds/harbor-core/csrf-compat_test.go)
passed locally against Harbor's actual middleware.

The subsequent container audit identified fixable JOSE and networking findings.
The source patch now selects `github.com/go-jose/go-jose/v4 v4.1.6` and
`golang.org/x/net v0.62.0`, with verified Go module checksums. The duplicate-index
repair and middleware protections remain intact. Rebuild and audit the exact
Linux container; these dependency updates alone do not establish CVE clearance.

The [rebuilt Linux binary receipt](../evidence/harbor-core-binary-scan-2026-10-11.json)
still records five matches: four Distribution v2 advisories and one x/crypto
advisory, all unfixed/unknown (two high, two medium, one unknown severity).
This binary-only audit is separate from the upstream base audit and final
container acceptance. Inspect and remediate these remaining findings; rerun
the Linux image/registry fixture after the dependency change and scan the exact
final container before protected publication. Do not filter away unresolved findings.

The [advisory assessment receipt](../evidence/harbor-core-advisory-assessment-2026-10-11.json)
adds precise evidence for this local core binary. Its package graph excludes
OpenPGP and the Distribution proxy/storage/handler server packages implicated
by the reported advisories. Go's binary analyzer reports only a module-level
OpenPGP advisory, without an affected package/symbol trace. A native JWK attack
test accepts a trusted key and rejects attacker key material with a forged
trusted key ID; the primary JWK advisory targets Distribution v3 prereleases.
The build now guards the package exclusions and reruns that trust test.
All five raw Grype matches remain recorded. These assessments cover this core
binary only: registry daemon/configuration, the final container, changed future
dependencies and deployed workloads still need independent verification.

The [full-runtime audit](../../builds/harbor-core/scan.sh) exports the
inspected Linux candidate by image ID after registry acceptance and scans its
complete Docker archive with lock-pinned Grype. Its [report checker](../../scripts/ci/harbor-core-scan-check.py)
accepts legacy JSON and current blob-path Docker-save config layouts. It
checks that the archive config path digest matches its bytes. For Docker's
classic image store, that config digest must equal the inspected ID. For the
containerd image store, the inspected ID must equal the saved OCI index's
single root descriptor; the checker verifies its blob hash, the unique Linux
amd64 manifest's blob hash, and the selected config descriptor against the
Docker-save config bytes. Grype's raw config hash and reported image ID must
equal that selected config digest. This preserves the immutable export binding
when Docker inspect reports an index or manifest digest instead of a config
digest. It also verifies platform/distro, a fresh report/database,
and absence of filtering, exclusions or VEX input. The same Grype invocation
also emits a mandatory CycloneDX 1.6 inventory. A nonempty OS/file list is not
package coverage: at least one library/application must have a name, version,
reference and native Syft `rpm` or `go-module` type, matching the Core runtime
and Go binary. Unknown types do not establish coverage. Missing/empty package
evidence fails, even with zero vulnerability matches. Each report is bounded to 64 MiB. The
inventory's scanner identity and timestamp are checked against the JSON report;
its container version identifies the manifest digest, whose verified bytes and
config descriptor bind it to the already checked image config. The public
receipt adds only supported package count and inventory hash. Available fixes
fail this audit. Unfixed/unknown matches remain counted; successful collection does not
mean CVE clearance or authorize publication. CI emits only an identity/report-
hash/database/severity-count receipt while raw metadata and transport logs stay
private and temporary inputs are removed. On failure, the [bounded diagnostic
helper](../../scripts/ci/harbor-core-audit-status.sh) prints only a fixed scan
stage or report-validation category from a separate temporary status file.
Malformed status becomes `unknown`; the private log and report remain withheld.
Failed Linux validation additionally retains both complete reports in a
compressed tar as ciphertext for one day, using the [fixed enrolled operator
recipient](../../scripts/ci/harbor-encrypt-diagnostic.py). The helper's 1 MiB
input bound applies to the combined archive after compression, with no
truncation or plaintext fallback. Partial scanner failures retain only the
report files that were produced.
Encryption failure keeps the audit failed and retains no report. The [operator
instructions](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/harbor-core/README.md) describe private decryption;
existing remediation and zero-match publication checks remain enforced.
The category narrows investigation but does not relax the audit or establish
vulnerability clearance. Identity failures distinguish archive structure,
archive path/byte hash mismatch, missing inspected root descriptor, invalid
descriptor graph, report config, reported image ID, platform and distro without
printing any of those values.

The [full-container receipt](../evidence/harbor-core-full-runtime-audit-2026-10-11.json)
records successful Linux audit CI at `279092e6`, with exact image/config identity
`06e82a8d...09ef9` and five retained matches (two high, two medium, one unknown).
The available-fix gate passed; CVE clearance remains explicitly false.

**Open finding (2026-11-01):** On 2026-10-29,
[main validation](https://github.com/Stuhlmuller/homelab/actions/runs/40828576192)
began failing `harbor-core-compatibility` with `validation:remediation`; the
[2026-10-30 main run](https://github.com/Stuhlmuller/homelab/actions/runs/40999168427)
failed the same check. The [2026-11-01 main run at `7114271`](https://github.com/Stuhlmuller/homelab/actions/runs/41318122367)
also failed with the same sanitized category. The [last passing main run](https://github.com/Stuhlmuller/homelab/actions/runs/40616761747)
on October 28 retained five unresolved matches. A
[commit comparison](https://github.com/Stuhlmuller/homelab/compare/fbc8a96a12d26eabf85fb88b8fb7d08149b6563e...eccdfbc16d423c424349d6baa2a25344522cb749)
shows no changes to the core recipe, scan/check scripts, Nix lock, or validation
workflow between the passing and failing main revisions. A November 22 rebuild
reproduced the available-fix finding with the current Grype database. The
[Core Dockerfile](../../builds/harbor-core/Dockerfile) pins the signed Photon
updates for cURL and Expat. The hosted
[Linux build and registry fixture](../../builds/harbor-core/build.sh) and the
[full-image scan](../../builds/harbor-core/scan.sh) verify the package update
before protected publication.

The [December 2 runtime audit](https://github.com/Stuhlmuller/homelab/actions/runs/46841087867/job/143332498268)
reported an available fix. The Core recipe now installs signed Photon
`zlib-1.3.2-2.ph5` alongside the other pinned security updates.

The [December 5 runtime audit](https://github.com/Stuhlmuller/homelab/actions/runs/47616342428/job/145977219323)
found available fixes for the base image's Kerberos and SQLite libraries.
The [candidate audit](https://github.com/Stuhlmuller/homelab/actions/runs/47619560635/job/145991146223)
found newer SQLite and glibc fixes. Core installs the signed Photon
`krb5-1.20.2-17.ph5`, `sqlite-libs-3.54.1-2.ph5`, `glibc-2.43-8.ph5`, and
`glibc-libs-2.43-8.ph5` RPMs through the same offline transaction.

The [December 13 audit](https://github.com/Stuhlmuller/homelab/actions/runs/49147973203/job/151188047410)
found available Go standard-library and networking fixes. The Core build uses
a digest-pinned Go 1.27.5 builder and upgrades the networking dependency to
`golang.org/x/net v0.64.0` with its verified transitive dependencies.
[Go release history](https://go.dev/doc/devel/release),
[x/net release](https://github.com/golang/net/releases/tag/v0.64.0).

Photon's rolling package index dropped OpenSSL 3.5.9-3 while its RPMs
remained available. [PR #2265](https://github.com/Stuhlmuller/homelab/pull/2265)
upgraded `openssl` and `openssl-libs` to signed 3.5.10-1.ph5 packages.
The [Core recipe](../../builds/harbor-core/Dockerfile) pins official x86-64
RPM URLs and SHA-256 digests. The repository has returned temporary 404s
even for all eleven indexed RPMs. The build retries only the idempotent
file downloads, up to eight retries per file with a 270-second retry
window and a 60-second limit per attempt. A transfer already started can
finish after the retry window. On persistent errors, verify availability
and hashes against the official Photon index before retrying the protected
build. Keep the last accepted Core in service. Checksum or signature
failures still stop the build.

BuildKit mounts the downloads read-only for the
network-disabled tdnf transaction. The transaction verifies signatures
with the Photon key shipped in the pinned Core base and fails if a
dependency cannot be satisfied by the base or the pinned RPMs. Update the
URLs and checksums together when a retained RPM disappears or the runtime
audit requires a security update.
[Build failure](https://github.com/Stuhlmuller/homelab/actions/runs/46915833266)

The active Harbor Kustomization renders a namespace-local Docker-config
ExternalSecret from the already-declared `/homelab/harbor/robot-pull-password`.
The [excluded private-core pull candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/private-core-candidate/README.md)
holds the ServiceAccount pull reference. Merge that reference
only with reviewed publication/scans, recovery clearance and ExternalSecret
readiness; preserve cold-bootstrap/rollback access.

The [vulnerability exporter](../../clusters/homelab/apps/harbor/vulnerability-exporter.yaml)
pulls its pinned Python digest through `proxy-dockerhub` with `IfNotPresent`.
Its tokenless ServiceAccount uses the namespace-local Docker Hub proxy reader.
Scrapes serve the cached inventory and start a background collector only when
the refresh interval has elapsed and no collection is in flight.

The dedicated Harbor Core publisher was retired. The following publication
contract describes historical runs and receipts. The shared registry mirror
continues to service its catalog.

The [Harbor Core Images workflow](https://github.com/Stuhlmuller/homelab/blob/5d57c8bd6bc55aa64d5b096990c0245db0bf889b/.github/workflows/harbor-core-images.yml)
checks every protected `main` push for unpublished inputs. Its
[scope check](../../scripts/ci/harbor-core-scope.py) reports the failure category
without response bodies and stops before publication if history is unavailable.
See [publication recovery](../guides/harbor-image-mirroring.md#private-harbor-core-publication).
It publishes one fixed
`homelab/homelab-harbor-core:homelab-<main-sha>` reference. It checks current
main before checkout/build and again before credentials, rebuilds/tests/audits
first, and uses `homelab-production` with the shared Harbor publication lock.
The publisher helper also requires that dedicated workflow reference. After
publication, a fresh complete private pull and digest comparison precede
in-cluster signing and destination verification against the enrolled public-key
fingerprint.
Successful publications upload only an encrypted digest receipt.
Core signing Pods use only the pinned Harbor Cosign mirror, whose publication
must be verified before the Core workflow runs. The publication artifact does
not deploy Core. NOFX's two-subject behavior remains intact.
The protected publisher additionally requires zero matches in the exact
full-container Grype report before registry credentials are available. The
ordinary audit retains unresolved counts for review; neither mode clears other
Harbor components or proves a live rollout.
Before registry credentials, the [Linux compatibility fixture](../../builds/harbor-core/signer-test.sh)
tests the pinned public Chainguard Cosign candidate for P-256 import/public-key
identity and signing flags. The protected publisher then replaces every core
signing-Pod container image with the same digest mirrored in Harbor.
The [2026-10-11 receipt](../evidence/harbor-chainguard-signer-pull-2026-10-11.json)
proves a complete read-only Harbor pull of that exact index, its two platform
manifests and 18 referenced config/layer blobs. It does not prove source-signature
transfer or Linux compatibility acceptance. This path does not authorize dispatch,
activate the held consumer, or clear shared recovery/advisory gates.
Current-main source staging also applies the fresh private pull prerequisite to
both retained NOFX subjects; its anonymous source download and alias checks
remain independent of this fixed core-only mode.

The Photon security rebuild updated curl, curl-libs and expat-libs. The
protected publisher recorded a zero-match runtime audit, a complete
authenticated pull and signature verification for the new image. The
Helm values for that rollout selected the exact tag and digest.
[Protected publication](https://github.com/Stuhlmuller/homelab/actions/runs/45104169857)

The Core recipe uses the signed Photon zlib `1.3.2-2.ph5` security update.
The Linux compatibility job audits the rebuilt runtime, and the protected
publisher checks for zero matches before uploading it.
[Photon package fix](https://github.com/vmware/photon/commit/8d38e8b1ad781b09da5fcbd4a73290cf62fcfd6c).

### Core publication and retained ECR recovery

A superseding push rechecks the
[full input set](../../scripts/ci/harbor-core-scope.py) against successful
ancestor runs, even when the last commit changed unrelated files. Select
completed successes locally from the latest main pushes. The status-filtered
history missed a completed publication in #2467 and triggered an unnecessary
Core rollout. Only the comparison step receives the temporary
`actions: read` token. This
avoids the shared anonymous request quota and grants no publish access. The
publisher verifies the current `main` commit, builds and tests the source,
checks signer compatibility, audits the exact image for zero matches, then
uses OIDC to publish, pull, sign, and verify the private Harbor reference. The
job uses the `homelab-production` environment restricted to `main`. After a
fresh main check, it promotes the verified digest to the fixed Core `:stable`
alias. Authenticated readback must match before it issues the commit-tagged
encrypted receipt. The [publication runbook](../guides/harbor-image-mirroring.md#private-harbor-core-publication)
covers recovery from a failed alias write or readback. Publishing the alias
leaves the running workload on its verified runtime digest until reconciliation.

The ECR repository and runtime reader remain for
[manual bootstrap and recovery](../guides/repo-rules.md#harbor-core-bootstrap-and-disaster-recovery).
No current workflow publishes Core to ECR. Preserve the historical signed
ECR images and publication receipts; `scripts/harbor-full-sync.py` still
validates their original workflow run and cold-pull evidence.
[Signed Core publication](https://github.com/Stuhlmuller/homelab/actions/runs/46864007892).

The December 13 Core image carries the Photon fixes from #2405 and the Go
fixes from #2398. The protected ECR publication passed the zero-match audit,
full image download, and signature verification. A cold pull on
`zimaboard-1` verified the published digest before the GitOps cutover.
[December 13 publication](https://github.com/Stuhlmuller/homelab/actions/runs/49155421579).

The [External Secrets controller policy](../../clusters/homelab/apps/external-secrets/networkpolicy.yaml)
permits the regional ECR API on TCP 443 for Harbor Core's hourly recovery
token refresh. The name covers the regional API. IAM restricts the reader's
actions. No registry or layer host is granted. The webhook and certificate
controller have no such access. Check that `harbor-core-ecr-pull` in
`harbor` reports Ready with a new refresh time after a policy change.
Check the controller's DNS and HTTPS verdicts before retrying. A fresh token
alone does not prove a recovery pull. Run recovery manually.

The [ECR reader](../../clusters/homelab/apps/harbor/core-bootstrap-pull.yaml)
declares the API's `Retain` deletion policy and its default conversion,
decoding, and metadata behavior on both SSM references. The Harbor render
check requires these fields so API defaulting keeps the live resource aligned
with Argo CD's desired state.
[Historical ECR cold-pull recovery](../guides/harbor-image-mirroring.md#verify-a-historical-ecr-cold-core-pull).

The chart selects the dedicated `harbor-core` ServiceAccount. It has no API
token and uses only the existing `harbor-pull` Secret for kubelet pulls. Argo
CD applies the Secret provider before the account and the account before the
Deployment. The independent ECR identity remains available for recovery.
[Core pull identity](../../clusters/homelab/apps/harbor/core-pull.yaml)

The [Harbor stack](../../IaC/homelab/us-west-2/apps/harbor/stack.hcl) enables
signed Core `stable` updates and automatic sync. The first immutable override
comes from the [manual bootstrap](../guides/repo-rules.md#first-signed-core-rollout).
Verify each signed write against the protected receipt, Application and
running Pod. The [native Core rule](../../clusters/homelab/platform/image-policy/harbor-core.yaml)
protects only the `harbor/harbor-core` Deployment. It requires an immutable
Core image when overrides are lost. Manual recovery with the bootstrap
account still requires a digest. Before removing the rule hold automatic
sync and confirm the immutable override remains present.
The [registration module](../../IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf)
accepts the values-only reference without a path or directory. This prevents
a conflict between clients that add or omit an empty Jsonnet object.
[Core enrollment](../guides/argocd-image-updater.md#enroll-a-workload)

### Cloudflared 2026.9.3 prerequisite (HOME-17)

[PR #1128](https://github.com/Stuhlmuller/homelab/pull/1128) at
`6e2cdd6ef586e6c312d4982cdbee966041489de9` changes only the consuming
cloudflared image. Its [static gate](https://github.com/Stuhlmuller/homelab/actions/runs/36666881786/job/109733342718)
rejects the missing catalog image and digest
`sha256:072c067d25ccbe61d46e18f0d0723255f2bb5304f7317caa95b27031520ff92c`.
This is catalog drift; no policy or workflow exception is needed. The two
September 30 scheduled findings observed the same failed execution.

The prerequisite catalog addition retains 2026.9.1 for rollback and leaves
the consuming Deployment unchanged. Anonymous Docker Hub manifest reads on
2026-09-30 verified that both the 2026.9.3 tag and digest hash to the proposed
743-byte multi-platform manifest (Linux amd64 and arm64). This proves upstream
manifest identity, not complete Harbor publication or live pull availability.

Require review and successful static/policy CI before the prerequisite merge.
The protected-main path-filtered push or weekly schedule runs the complete
`harbor-mirror.yml` catalog under the existing production environment. Require
complete authenticated Harbor pulls and digest/alias verification before
approving the consumer upgrade. An older publication run cannot cover this changed catalog.
Rebase the consumer onto the prerequisite and require current-head static
success; keep HOME-17 open until two consecutive scheduled observations also
report success. A green catalog check alone does not establish publication.

On publication failure, hold the consuming PR and retain 2026.9.1. Before the
consumer merges, a reviewed revert of only this catalog addition is sufficient
to withdraw the proposal; do not delete copied artifacts. After the upgrade,
rollback requires an approved declarative revert to the retained 2026.9.1
image, followed by tunnel/readiness and existing route checks. Do not relax
strict mirrors or change operator access as part of this fix. See
[the publication runbook](../guides/harbor-image-mirroring.md#updates-and-coverage).
Current-head CI success, publication, scheduled recovery and live health remain
unverified by this investigation.

New NOFX builds publish to Harbor after the existing build and reviewed-main
gates. The publisher emits only the two verified current-revision image references
as job outputs. A separate credential-free job validates them again and uploads
one fixed text file, retained for 30 days, for `gh run download`; private logs and
registry credentials remain outside artifacts. The live-job artifact upload ban
is unchanged. See the [NOFX build recipe](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/nofx/README.md#publish-update-and-revert)
for the artifact name and CLI retrieval command.

Private multi-image publication starts a fresh Kubernetes port-forward for
each later image. A recognized transport failure can retry once after a fresh
Harbor TLS challenge and current-main verification. Both NOFX images still need
digest readback, a complete authenticated pull and signature verification before
the publisher issues a receipt. [Publication diagnostics](../guides/harbor-image-mirroring.md#publication-failure-diagnostics)

At the pre-cutover inspection on 2026-09-19, NOFX still used upstream images.
The initial maintained Harbor rollout then merged in PR #1036 at `78ca869` and
was verified Synced/Healthy with both `f76c278` images ready. See
[NOFX](../apps/nofx.md).
for runtime evidence and `clusters/homelab/apps/nofx/deployment.yaml` for current
desired references. Later source builds require a separate functional rollout.
first verify copies and read-only pulls, then preserve that consumer's exact
digest while changing its registry through GitOps. The later cluster-wide
mirror rollout below extends this to third-party images.

## Rollout And Acceptance

1. Validate static checks, rendered chart/manifests and Terragrunt plan. Merge
   through the repository's signed-commit and review gates.
2. From a clean checkout of exact merged main, regenerate the Terragrunt stack
   and plan/apply only `IaC/homelab/us-west-2/shared/aws-ssm-parameters`, then
   `IaC/homelab/us-west-2/apps/harbor/argocd`. Review saved plans and run Conftest before
   applying; reject deletes, replacements, or unrelated changes. The shared
   SSM unit must be inspected for earlier drift before calling it Harbor-only.
   The earlier Azure credential gap is resolved; [full apply 37586972225](https://github.com/Stuhlmuller/homelab/actions/runs/37586972225)
   advanced the current checkpoint. Use the unit-level path for scoped Harbor
   changes, not to bypass a presumed Azure blocker. Require healthy external
   secrets, storage, PostgreSQL and the bootstrap Job.
3. Follow the [ordered private DNS cutover](../runbooks/traefik-cutover.md)
   from exact reviewed main after registry-node acceptance. The old public DNS
   writer and restoration workflow are removed. Retain the legacy Service and
   Tunnel only for remaining callers and reviewed rollback until acceptance.
4. Verify HTTPS, API health, `/v2/` authentication challenge, private project
   settings, denied anonymous artifact access and authenticated pull/push.
5. Publish the exact reviewed custom-image revision and require complete
   authenticated pulls plus denied anonymous access. Update consuming digests
   through GitOps and pass the application's functional acceptance checks.
6. Require a completed verified database backup, retained PVCs and documented
   restore limits before reporting operational readiness.

Retained legacy Service recovery only (review the exact SHA before running):

```sh
expected_sha='<reviewed-current-main-sha>'
test "$(git rev-parse HEAD)" = "$expected_sha"
test -z "$(git status --porcelain=v1 --untracked-files=all)"
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$expected_sha"
nix develop --command python3 -I scripts/octelium-harbor-reconcile.py \
  --execute --expected-sha "$expected_sha"
```

The helper defaults to read-only without `--execute`. Execution selects only
`harbor.default`, requires exact clean reviewed main, reuses the pinned native
TLS carrier, verifies a second apply has no change, and reads back its access
contract. It never creates operator credentials or applies the entire catalog.

## Current Evidence

Harbor rollout was independently verified on 2026-09-20 UTC at main
`7a59f266eb0c776c97dc9bc72132e91d2a4dc09d`, merged through
[PR #1046](https://github.com/Stuhlmuller/homelab/pull/1046).
[Repository validation](https://github.com/Stuhlmuller/homelab/actions/runs/35486057081)
and [static policy/security checks](https://github.com/Stuhlmuller/homelab/actions/runs/35486057091)
passed; the corrected VirtualService also passed a live server-side dry run.

- Argo CD was Synced/Healthy with a successful operation at that exact revision.
  All nine workload Pods were Ready, all six PVCs were Bound, and the
  ExternalSecret and token-signing certificate were Ready.
- Public HTTPS passed certificate verification; the native Harbor login page
  rendered, and authenticated administrator API reads succeeded. Registration
  is disabled, project creation is administrator-only, `homelab` is private,
  and both project robots have their exact declared permissions.
  Anonymous `/v2/` returned HTTP 401 with Harbor's native Bearer challenge.
- The bootstrap and initial database-backup PostSync hooks succeeded. The
  initial dump passed archive and checksum verification. Nightly backups are
  enabled at 03:35 America/Los_Angeles; the nightly schedule has not yet run.
  This proves a logical metadata backup, not an independent registry backup
  or a completed restore drill.
- All four Prometheus targets (core, exporter, jobservice and registry) were
  UP without scrape errors; live namespace selection includes Harbor.
- The protected [current-main publisher](https://github.com/Stuhlmuller/homelab/actions/runs/35486181588)
  built and pushed both custom images to Harbor and verified destination
  digests. Future custom builds use this same private OCI path.
Python's default urllib User-Agent received HTTP 403 from the public endpoint.
The same HTTPS request with the descriptive
`homelab-harbor-acceptance/1.0` User-Agent returned the expected Harbor response;
curl also succeeded. Acceptance uses that explicit User-Agent without relaxing
TLS verification. The public Skopeo full-pull checks above also passed. Local
Nix/macOS Skopeo needed a temporary trust policy for these unsigned images:
default reject, with acceptance limited to the two exact repositories; expected
digests remained mandatory. No system policy was changed.

Two rollout failures refined validation: ESO 2.0.1 requires an explicit
`bcrypt` argument to `htpasswd`, and the installed Istio CRD rejects
`timeout: 0s`. The VirtualService omits timeout (disabled by default) and sets
`retries.attempts: 0` to prevent replaying writes. See the
[Istio HTTPRoute reference](https://istio.io/latest/docs/reference/config/networking/virtual-service/#HTTPRoute).
Static rendering did not catch either runtime validation issue.

## Expanded publication and egress prerequisites

Both publication catalogs list thirteen tagged `cgr.dev/chainguard/*` sources
and retained digests for prior pins and the staged network-policy canary. Native
Python and curl receipts resolve the current reviewed `:latest` rows. When an
upstream tag moves, update its reviewed row and retain the old digest-only pin
before refreshing the public copies and private receipts. See the
[mirror alias and receipt contract](../guides/harbor-image-mirroring.md#chainguard-source-provenance).
Go, nginx, Node runtime, Node dev, static, and Wolfi base are the six
additions to the original seven-image scope. Earlier seven-image receipts exclude
those additions, so expanded publication requires protected approval and complete
authenticated Harbor-pull acceptance before a consuming change. Public sources belong
in the catalog; application runtime references must use Harbor.

The full catalog stages the reviewed Dispatcharr and n8n upgrade digests while retaining prior digest-only references for rollback.
The `latest` and `stable` aliases move only after protected publication verifies
complete Harbor pulls. Their consuming Renovate PRs remain held until that
publication and pull acceptance finish.

For a missing destination digest tag, the
[publisher](../../scripts/ci/harbor-publish.sh) downloads all upstream platforms
anonymously into a local directory image tree and checks the original manifest
digest before authenticated Harbor upload. If Skopeo cannot preserve an OCI
index digest during staging or upload, `regctl` copies the exact upstream digest;
an upload fallback reads upstream a second time. The exact OCI-index
root-artifact-missing upload error also permits this fallback; unrelated
upload errors remain fatal. Existing destination tags
resume only after exact hash verification. Aliases come from the verified
Harbor digest; if Skopeo cannot preserve the digest while copying an alias,
`regctl` retries that alias from Harbor. These exact conversion fallbacks use
`regctl` for the fresh complete authenticated pull. Other copy errors stop
publication, and every selected artifact still needs digest and alias checks.
The first digest lookup retries classified transport and server errors up to
twice, using the same authenticated read before deciding whether to copy.

Before copying an alias, the publisher retries a transient Harbor alias lookup
up to three times, including HTTP 5xx responses. An expected missing-alias
response proceeds to copy; an
authentication error or other hard lookup failure stops publication. A retry
does not replace the final digest, alias, and authenticated pull checks.
For an OCI index, the final authenticated Harbor pull retries classified
transport and Harbor HTTP 5xx failures up to five times with one temporary OCI
directory and 2,
4, 8, then 16 seconds of backoff. `regctl --force-recursive` rechecks nested
manifests and blobs while retaining completed content across attempts.
HTTP 4xx, authentication, content, and digest errors stop immediately; exhausted
HTTP 5xx reads retain the public `server-error` category. The pulled
index must still match the original digest. Full-catalog acceptance remains
pending a protected receipt.
The [native offline regression](../../scripts/ci/harbor-publish-test.py) checks
both architecture children and repeated index descriptors through directory
staging and a second copy. Its generated local OCI fixtures reject network
transports; this proves local transport behavior, not Harbor acceptance or
publisher signatures.

```mermaid
flowchart TD
    Missing["Missing Harbor digest tag"] --> Source["Anonymous all-platform download"]
    Source --> Staging["Local directory image tree"]
    Staging --> Identity{"Original digest matches"}
    Identity -->|yes|Upload["Authenticated Harbor upload"]
    Identity -->|no|Stopped["Stop publication"]
    Upload -->|Skopeo succeeds| Verify["Verify digest and tag alias"]
    Upload -->|Exact OCI conversion error| Regctl["Regctl copies original upstream digest"]
    Regctl --> Verify
    Verify --> Pull["Fresh authenticated Harbor pull"]
    Pull --> Receipt["Verify digest before receipt"]
```

Missing-artifact publication verifies source bytes before upload and independently
checks the complete destination download.

The pinned stock OpenClaw Enterprise controller and runtime pair has a signed
protected publication with complete Harbor pulls. Protected
[`all` run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180)
passed the 214-image platform catalog with complete authenticated pulls.
The source-declared four-image publisher builds the repository-owned journal
operator from an exact clean `main` checkout before registry credentials, then
signs and completely pulls the controller, runtime, CLI and operator images.
Protected [run `40056484158`](https://github.com/Stuhlmuller/homelab/actions/runs/40056484158)
passed all four authenticated pulls and signatures from source `fda0d68`; the
selected disabled operator is pinned at
`sha256:f0a2f2757218ebd1e09323cb360f787794bcbbd204d0179ebc1ed553ce8e1e08`.
The protected workflow reports one fixed failure phase, including preflight
and cleanup, in its job summary; private transport output stays withheld, and
a failed run supplies no acceptance receipt.
The [post-shutdown capacity receipt](../evidence/openclaw-enterprise-acceptance.md)
also leaves isolated canary placement blocked; a mirror receipt cannot clear
that independent gate.
The Enterprise foundation Application is declared with automatic sync disabled,
has not been applied, and deploys neither image.
The separate dormant [chart candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise/README.md)
references the published controller/runtime digests and overrides only the
stock `oce-private-gateway` EnvoyProxy image with a mirrored digest. The
catalog publication passed, but its local render comparison does not prove
that any Enterprise Pod has pulled from Harbor.
See the [acceptance ledger](../evidence/openclaw-enterprise-acceptance.md).

The [full catalog](../../scripts/config/harbor-images.json) contains digest-pinned
Image Updater v1.3.0 and the older Kubernetes SIG Network
`kube-network-policies` v1.1.2 source. The [Image Updater canary](../guides/argocd-image-updater.md)
uses direct Argo CD write-back. The [staged enforcer](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/network-policy/README.md)
instead uses pinned firewall-only kube-router; its Argo Application is dormant
and selects no node. Cilium now owns primary networking and Service translation.
Cataloging an image does not activate enforcement. Activation needs published
images, review of every rendered and generated policy, measured isolated-canary
placement, and live allowed/denied traffic plus restart, API-loss, IP-reuse and
reboot checks. Preserve DNS, API, HBONE, webhook, storage, and recovery paths and
prove direct-IP, alternate-port, IPv6, and gateway bypass denial before expansion. See
[image and egress gates](../guides/image-egress-hardening.md) and
[runtime isolation](../runbooks/runtime-isolation.md).
The pinned Cordium `ws-main` and Octelium `svc-upstream` generators still allow
public IPv4/IPv6 traffic on every port; another NetworkPolicy cannot narrow
those rules. Generator corrections and isolated-canary traffic remain open.

The native [Harbor policy](../../clusters/homelab/platform/image-policy/policy.yaml)
checks Pod create and update, including init and ephemeral containers.
Keep the cluster-wide [warning binding](../../clusters/homelab/platform/image-policy/binding.yaml).
The original [enforcement binding](../../clusters/homelab/platform/image-policy/enforced-namespaces.yaml)
adds Deny and Audit for `home-assistant`, `immich`, `nofx`, and `sure` using
immutable namespace names. Home Assistant is the only application in its
namespace; its app and init containers use Harbor images. Immich's current and
retained Pods and Jobs also use Harbor images. NOFX's current endpoints use
Harbor, but two retained zero-replica backend ReplicaSets (revisions 1 and 2)
still contain upstream images. Preserve these revisions as history; a direct
`kubectl rollout undo` would create Pods denied by admission. Roll back through
a protected Git revert to a revision verified by the Harbor-only namespace
inventory. The binding itself remains Pod-scoped; other resource kinds are
inventory inputs, not admission targets.
For Sure, compare the [published set](../../scripts/config/harbor-sure-images.json)
with the server, worker, PostgreSQL, Redis and backup images, including retained
revisions. The binding checks the registry in each Pod reference. Check node
pulls and network egress separately.

Before adding a namespace, inventory rendered and live Pod templates, including
Jobs, hooks, injected containers and rollback images. Require protected
publication or verified proxy coverage and a successful node pull with the
workload's credentials. Exercise both bindings with
`python3 -I scripts/ci/image-policy-check.py` in the development shell with Docker.
For a read-only namespace snapshot of Pods, current and retained controller
templates, and scheduled jobs, use `scripts/harbor-image-inventory.py` with
`--admission-namespace` and `--admission-inventory` as documented in the
[Harbor mirror runbook](../guides/harbor-image-mirroring.md). It fails on
non-Harbor images or an incomplete recognized template and prints only image
findings and object identity fields. The snapshot does not prove node pulls or
freeze the namespace while the operator reviews it.
After sync, server dry-run the current Pod template and an external image in
the selected namespace. Require admission and policy denial respectively.
Verify a namespace outside the list still receives a warning and exercise
the service. To roll back, revert the namespace addition through a protected PR.
Remove the enforcement binding if the last namespace leaves. An empty selector
matches every namespace.

### Connector and viewer admission

The separate `harbor-only-images-openwiki` and
`harbor-only-images-public-tunnel` bindings use the same native policy.
The [protected full catalog](https://github.com/Stuhlmuller/homelab/actions/runs/49819827324)
includes both the viewer nginx and Bazel cache manifests. The connector
uses the private Docker Hub proxy and the workload reader. Check its
runtime override separately from the chart's empty bootstrap render.

1. Repeat the namespace inventories and verify every current and retained
   image. Verify the exact deployed digests on nodes without those image
   records using the original pull settings and an Always pull. Use
   isolated tokenless test Pods with no application data or credentials.
2. Hold automated sync and retries for `platform-image-policy` before
   merge. Require only the two new bindings in the Argo diff. Selectively
   sync the viewer binding without pruning. Verify admission of the current
   template and denial of external regular, init and ephemeral images.
   Check viewer health and the out-of-scope warning before proceeding.
3. Repeat for the tunnel binding and check both connector replicas, Fleet
   health and the cache read and denial paths. Verify the original Pod UIDs,
   runtime override and existing bindings before restoring sync and retries.
4. If a check fails, keep sync held. Revert the affected binding through
   protected delivery, verify the binding UID and scope before removing
   only that binding, then repeat the admission and service checks. Leave
   cluster-wide warnings in place.

The Cordium runner publisher was retired with the optional CI workflows.

No consumer migration, zero-CVE result or live egress enforcement is
established by these prerequisites. The full catalog has a protected receipt;
image pulls remain node/containerd traffic, outside Istio pod interception.

## Proposed Chainguard automation

The [Chainguard image automation specification](../../specs/002-chainguard-image-automation/spec.md)
proposes migrating all compatible active workloads, recording exceptions,
automatically importing Chainguard releases into Harbor, and restoring Argo CD
Image Updater for digest-pinned updates committed directly to `main` by a GitHub
bot. The user requested this scoped exception to routine image-update PRs;
publication and exact-candidate validation must pass before the bot advances
`main`. Enrollment and permission changes retain normal review. Automatically
merged PRs are the fallback if a scoped direct-write path is not feasible.
Enrolled workloads would follow any stable release, including major upgrades,
subject to compatibility and recovery checks; prereleases and known incompatible
candidates remain excluded. It preserves publish-before-consume verification,
source provenance, restricted-image access, and rollback. Enrolled images would
transfer update ownership from Renovate; other dependency updates would remain
with Renovate. Failed updates would revert automatically only with verified
compatibility between the retained image and current data, blocking the failed
digest from reapplication. Unsafe or unknown compatibility and failed rollback
would pause affected-application updates and alert the operator; data restores
remain operator-led.

The [implementation plan](../../specs/002-chainguard-image-automation/plan.md)
uses exact-name native Harbor replication rules: Chainguard's anonymous catalog
API is unsupported, but known repository tag listing works. Harbor bootstrap
explicitly disables destination flattening so native imports retain their
`homelab/chainguard/` repository paths. A verifier advertises
only completely downloaded digests through a separate Harbor alias. Image
Updater proposes changes; a separate CI-only bot validates a signed candidate
before advancing main. Explicit Harbor references preserve source provenance
without adding a new Talos upstream-mirror rule.

Direct promotion requires a companion reviewed change in `Stuhlmuller/github-iac`,
the owner of repository rulesets and environment protections. The proposed bot
bypasses PR governance only; signatures and genuine checks remain required.
Existing protected environments retain reviewers. Fresh proposer credentials
and a separate CI-only promoter are activation prerequisites.

The [implementation tasks](../../specs/002-chainguard-image-automation/tasks.md)
separate an import-only MVP from workload migration and bot activation. Direct
updates stay paused until the independent checks and recovery readiness pass.
Routine updates, bound rollback and control-only pause/rejection have distinct
eligibility gates, so recording a failure cannot block its own safe recovery.
Release metadata verification ships in the import phase. Compatible non-Argo
images still migrate through their current reviewed owner; only updater
eligibility is exempt. Release-sample acceptance and recovery drills run
independently after activation, and both remain required for completion alongside
the full migration assessment beyond the stateless pilot.

The [initial inventory](../../specs/002-chainguard-image-automation/migration-inventory.md)
identifies the stateless Python Harbor vulnerability exporter as the first
candidate. It also records a parser finding: `scripts/harbor-image-inventory.py`
matches across the embedded Helm `image:`/`tag:` newline in
`clusters/homelab/platform/storage/cordium-local-path-provisioner-application.yaml`,
inventing `docker.io/library/tag:latest`. Fix the shared parser with a regression
case, then reconcile all pinned chart renders and read-only runtime images
before claiming complete migration coverage.

The implementation is staged in repository desired state: public Chainguard
replication is active, the Python enrollment is a candidate, the
updater remains paused, and deterministic contract checks plus the main-owned
verification workflow are present. Workload migration, bot promotion, and
live acceptance remain paused until their gates pass; existing images still use
the manual reviewed publication path.
Read-only planning verified selected public registry access and GitHub protection
constraints; it did not establish organization entitlements or runtime
compatibility. Preserve the failure context in
[the image automation runbook](../runbooks/image-automation.md) and
[the mirror runbook](../guides/harbor-image-mirroring.md) while implementing the plan.

## Sources

- [Official chart](https://github.com/goharbor/harbor-helm/releases/tag/v1.19.2)
- [Harbor OCI support](https://goharbor.io/blog/harbor-2.0/)
- [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/README.md)
- [Storage And State](../architecture/storage-and-state.md)
- [Secrets And Identity](../architecture/secrets-and-identity.md)
- [GitOps Flow](../architecture/gitops-flow.md)

## Private Signing Rollout

New publications use the local P-256 key in the cert-manager-owned
`harbor-image-signing` Secret. `rotationPolicy: Never` preserves signer identity
through certificate renewal. `scripts/ci/harbor-publish.sh` creates the fixed
`signing-job.yaml` template for its two verified image digests. The Job mounts
the key inside the cluster; CI reads only its public key from successful Pod
status, checks its SHA-256 against `scripts/config/harbor-signing.json`,
and verifies both signatures. The enrolled fingerprint pins the independently
retained public key; an unset (`null`) fingerprint still fails closed. No AWS
signing resource, public signing service or transparency-log submission is used.
Existing registry credentials still follow the SSM/ExternalSecret contract above.

The [signing Job](../../clusters/homelab/apps/harbor/signing-job.yaml)
uses Harbor's mirror of the pinned Cosign image for both initializers
and the public-key container. The Core publisher still selects its
separately verified Harbor Cosign build. Only Renovate's metadata
lookup uses the GHCR proxy. Keep the signing identity and Secret names
stable when rotating images.

The [dedicated signer](../../clusters/homelab/apps/harbor/signer-policy.yaml)
uses a separate Pod label and tokenless service account, both named
`harbor-image-signer`. Its Cilium policy permits only HBONE to Traefik.
The [receiver](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml)
admits that principal on port 9443. The registry listener serves Harbor
registry and token paths only. Map `harbor.stinkyboi.com` to the registry
Service at `10.96.0.50` in the Pod. The signer needs no DNS grant.

Before publication, verify the registry-only listener and mesh principal
using a disposable Pod without keys. Confirm the registry challenge,
denied dashboard and private listener, and a Cilium drop for an unrelated
service. Remove the probe. Changes to the Job trigger protected Core and
NOFX publication. Verify each signed receipt and the Core runtime override.
Keep NOFX at zero replicas. If signing fails, stop promotion, retain
the current verified runtime and restore the last working Job through
protected review before reverting its network permissions.

After verifying both publishers, retire the old signing grants. Hold
automatic sync and retries on Harbor, Traefik and platform DNS before
merge. Check for running Jobs using the old label or generic account.
Install the collector Cilium policy first. Verify fresh collection and
Prometheus scrapes before closing the label-only collector policy and
verify both again afterwards. Close the old signer policy, then remove
its private Traefik grant and finally remove the generic Harbor account
from CoreDNS. Sync one resource at a time without pruning or hooks.
Check DNS, Harbor health, the registry challenge and mesh signing path
before restoring the original sync settings. Keep the signing certificate
and dedicated signer intact.

For rollback, restore the previous grants through protected review
before switching back to a publisher that needs them. Restore the
collector's previous rules before removing its Cilium policy. Check
fresh metrics and the runtime Core override after each step.

Temporary imported keys live
in memory-backed storage; finished Jobs expire after ten minutes. Namespace
Pod creators and cluster administrators remain trusted. Protect the signing
Secret in encrypted off-node etcd backups, retain public keys independently,
and restore the Secret before cert-manager after a disaster. PostgreSQL backups
do not cover the signing key. See [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/nofx/README.md) for recovery and rollback.

Status: the retained signer's fingerprint is enrolled. Backup verification
receipts and the independently retained public key stay in private operator
storage. [NOFX Images run 36350207462](https://github.com/Stuhlmuller/homelab/actions/runs/36350207462)
completed the first signed publication and verified both stored signatures
against the enrolled fingerprint for source
`f0a60ec70b43e5e5b5a9691b4f59358d13089b7d`.
[NOFX Images run 36368577201](https://github.com/Stuhlmuller/homelab/actions/runs/36368577201)
published and verified the follow-up source
`e7014c8b9644a6c13d909373eda3c572c1cdba00`, including the `0015` protection fix.
Runtime rollout acceptance remains separate from publication; independent
operator signature verification remains pending.
Historical artifacts and pull/admission enforcement remain unchanged.

## Cluster-wide Image Mirror

The [mirror runbook](../guides/harbor-image-mirroring.md) owns copying, cutover and
recovery. `scripts/config/harbor-images.json` captures public upstream digests
from repository declarations, rendered charts and live Pods/system images. The
protected `harbor-mirror.yml` workflow copies all platforms into the normal
public-read `mirror` project and verifies complete authenticated Harbor pulls. A completed
ancestor publication is reusable only with the runbook's six publication files
unchanged; node rollout still requires exact reviewed `main` and live digest
checks. Its publisher uses a separate generated
`/homelab/harbor/mirror-robot-push-password` for writes and the reader parameter
for destination receipts; the
[initial publisher plan](../guides/harbor-image-mirroring.md#initial-secret-plan-scope)
is its prerequisite. The [reader prerequisite](../guides/harbor-image-mirroring.md#mirror-reader-prerequisite)
has created and metadata-verified the parameter, but it does not prove GitOps
reconciliation, publication, or node authentication. Private `homelab` artifacts
retain their existing authentication/signing contract.

The [first copy](https://github.com/Stuhlmuller/homelab/actions/runs/36382200622)
and [retry](https://github.com/Stuhlmuller/homelab/actions/runs/36388691071)
stopped during the second upstream copy used for PostgreSQL tag aliases (17.5,
then 14.23). Destination digest uploads and readback
had succeeded; Harbor showed no concurrent error or resource pressure. Deleted
private client logs prevented proving the underlying failure. The publisher now
creates aliases from the verified Harbor digest and resumes already-present
digest tags only after exact hash comparison. Complete authenticated Harbor pulls
still run for every entry. Failures expose fixed phase/status/category metadata
and the public catalog source, never raw transport output. This removes the
observed second external transfer.

[Recovery run 36506302738](https://github.com/Stuhlmuller/homelab/actions/runs/36506302738)
passed both PostgreSQL alias failures and completed the first 31 catalog entries,
then stopped at the missing PostgreSQL 18.4 digest tag. Live read-only probes
confirmed Harbor returns HTTP 404 with `NOT_FOUND` and an exact artifact or
repository `not found` message, rather than registry manifest/name-unknown.
The publisher now recognizes only those additional messages naming the expected
mirror repository and, for an artifact, its exact digest tag. Generic 404s and
messages naming other content still fail closed. Complete publication and node
cutover remain pending.

During the earlier mirror-publisher rollout, `harbor-secrets` reconciled before
its SSM parameter existed. The approved scoped plan applied 16 creations and
three IAM updates, with no deletions or existing-secret rotations. Its GitOps
`generated-secret-revision` advanced to `v2` to reconcile the publisher
credential. The reviewed reader parameter later existed as a separately scoped,
metadata-verified Stage A apply. The current desired-state consumer advances to
`v4`; it must report Ready and the PostSync bootstrap must finish before
accepting reader-robot, authenticated-receipt, or Talos prerequisites. Keep
`refreshPolicy: OnChange` to avoid periodically regenerating the salted bcrypt
registry password hash; an annotation change alone is not readiness evidence.

`clusters/homelab/talos/patches/harbor-mirrors.yaml` and the validated
`scripts/talos-harbor-mirrors.py` path redirect containerd for all inventoried
registries, covering controller-generated Pods and Talos system images.
After a successful full-catalog receipt, the credential materializer writes only
the reader robot JSON into an existing owner-only directory outside a Git
checkout. The Talos helper accepts that fixed `--registry-auth-file`, rejects
symlinks and unrelated existing Harbor auth, and removes only its owned auth on
rollback. Authenticated Talos calls explicitly select the private
`.talos/talosconfig` or the operator-provided `--talosconfig` path; absent files
fail before networking. Talos skips cached pull references. The cutover probes pause in the `system`
namespace, where it was absent on all four nodes during this rollout. System
images and CRI share the mirror configuration; correlate the pull with Harbor
access logs, since repeating an already-cached probe proves no new request.
`skipFallback: true` prevents silent upstream pulls. Apply only after publication;
new image/chart versions need a prerequisite catalog publication. The rollback
patch restores upstream access for cold bootstrap or Harbor recovery. Existing
public DNS transport remains; this does not establish network isolation.

An ordinary `--execute` requires the materialized reader credential unless the
captured configuration already has valid `robot$mirror+pull` auth. Any other or
absent auth stops before a candidate configuration or `apply-config`. This gate
does not itself change `mirror` project privacy.

Initial inspection on 2026-09-28 UTC: all four nodes Ready, Harbor Synced/Healthy;
OpenClaw had unready app/proxy containers before this change. The 145 catalog
entries passed anonymous upstream manifest/digest verification. All four current
Talos configurations passed strict mirror-patch validation. Harbor registry NFS
reported about 901 GiB available (shared filesystem capacity, not a PVC quota);
no storage expansion was needed for this preflight. The shared SSM plan includes
pending AI secrets; the
[publisher target plan](../guides/harbor-image-mirroring.md#initial-secret-plan-scope)
limits initial publication to `/homelab/harbor/mirror-robot-push-password` and
documents shared IAM/random state dependencies requiring explicit operator
approval. The later
[reader target plan](../guides/harbor-image-mirroring.md#mirror-reader-prerequisite)
is a separate Stage A prerequisite. Image transfer and node cutover remain
pending; source verification is not migration evidence.

## PostgreSQL 17 pgvector update (HOME-49)

PR #1143 requires the `ac08538` index in the catalog before its consumers
can advance. Keep the prior `cf134a7` index and `pg17` alias for recovery;
the new entry is digest-only. Publication must complete before the consumer
PR merges. See [compatibility, validation and rollback gates](../guides/pgvector-pg17-update.md).
Registry metadata verifies PostgreSQL 17.11 on both images and pgvector
0.8.6 → 0.8.7 in build history; runtime extension and restore acceptance
remain unverified. Catalog coverage is desired-state evidence only.

## Mastodon publication boundary

The fixed [Mastodon scope](../../scripts/config/harbor-mastodon-images.json)
selects PostgreSQL, Redis, web and streaming digests from the full catalog.
Publication verifies all-platform copies, aliases and complete authenticated
Harbor pulls before consuming manifests merge. The dedicated PostgreSQL
`18-bookworm` candidate preserves PostgreSQL 18 and its data directory; it does
not change Harbor's existing database image. The
[workload runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/mastodon/README.md#scan-acceptance-evidence)
retains scan findings and source-based applicability evidence. Publication and
scans do not prove runtime compatibility or live acceptance.

## AdGuard image prerequisite

The [full catalog](../../scripts/config/harbor-images.json) stages AdGuard Home
v0.107.80 by its upstream multi-platform index digest. Its matching admission
catalog adds the same reviewed mapping; no AdGuard workload is registered yet.
Publish through the fixed `adguard` scope at exact current `main` and retain
complete authenticated pull evidence before merging the consuming workload.
The [AdGuard inventory](../../scripts/config/harbor-adguard-images.json) also
includes its pinned Python init image. Both use the existing complete pull
verification; caller-supplied images, paths and destinations remain rejected.
The development shell supplies the locked DNS query tool before final publication;
[toolchain ordering](../guides/ci-cd.md#security-model) preserves the receipt bundle.
This prerequisite does not change tailnet DNS. See the
[publication runbook](../guides/harbor-image-mirroring.md#updates-and-coverage).

## Uptime Kuma image prerequisite

The [fixed Kuma inventory](../../scripts/config/harbor-uptime-kuma-images.json)
stages upstream Uptime Kuma 2.5.11 at its immutable multi-platform digest.
The protected mirror workflow accepts only the named `uptime-kuma` scope,
validates its exact catalog entry before credentials and preserves normal
digest/full authenticated pull verification. This adds no running workload.
Publication evidence is required before the app consumer reaches main; see the
[publication runbook](../guides/harbor-image-mirroring.md#updates-and-coverage).


### Distribution v3 core migration

The [fourth source patch](../../builds/harbor-core/patches/0004-distribution-v3.patch)
moves core to Distribution v3.1.2 and go-containerregistry v0.22.1. Its local
Apache-2.0 schema1 reader preserves existing artifact parsing. The build tests
registry authentication, health contexts and forged-JWK rejection, and rejects
legacy Distribution packages in the compiled core graph. Registryctl retains
its separate dependency contract. Publication still requires an unfiltered
zero-match runtime scan before a consuming digest can roll out.


The v3 core image passed protected publication in
[run 44243677226](https://github.com/Stuhlmuller/homelab/actions/runs/44243677226),
including the zero-match runtime audit and authenticated pull/signature checks.
Harbor values pin its private digest. The harbor ServiceAccount references the
existing harbor-pull Secret, and the core Deployment retains RollingUpdate.
The [app runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/README.md) records recovery.

## Cilium image prerequisite

The [Cilium migration inventory](../../scripts/config/harbor-cilium-images.json)
pins the agent, Envoy, and generic operator from chart 1.20.5. The protected
mirror workflow uses the fixed `cilium` scope and verifies the complete
authenticated Harbor pulls before the chart can be registered. Image publication
does not change the active CNI.

## Cleanuparr image prerequisite

The [Cleanuparr inventory](../../scripts/config/harbor-cleanuparr-images.json)
pins upstream 2.11.3 by its amd64/arm64 index digest. The protected mirror
workflow's fixed `cleanuparr` scope checks the exact catalog entry before
credentials and verifies the complete authenticated Harbor pull. Publish it
before the consuming application reaches main; this catalog preparation
changes no live workload or media. See the
[publication runbook](../guides/harbor-image-mirroring.md#cleanuparr-publication-scope).

## Valkey memory during scanning

Harbor's internal Redis service runs Valkey. The
[Trivy adapter](https://github.com/goharbor/harbor-scanner-trivy#configuration)
keeps scan jobs and reports for an hour by default. During the December 14
scan, database 5 held about 240 MiB of expiring entries and Valkey reached
282 MiB of allocated memory after the live limit was raised. The previous
256 MiB limit caused OOM restarts. The [chart values](../../clusters/homelab/apps/harbor/values.yaml)
reserve 256 MiB and allow 768 MiB for bursts, allocator overhead and
[snapshot copy-on-write](https://valkey.io/topics/admin/).

Check the live allocation and persistence before and after a rollout and
during the next scheduled scan. Confirm the retained claim stays bound.
Record container restarts, the last successful snapshot time and any new
scan errors. Keep reports, queue contents and credentials private.

```sh
kubectl -n harbor get pod harbor-redis-0 -o jsonpath='{.status.containerStatuses[0].resources}'
kubectl -n harbor exec harbor-redis-0 -- redis-cli INFO memory
kubectl -n harbor exec harbor-redis-0 -- redis-cli INFO persistence
kubectl -n harbor exec harbor-redis-0 -- redis-cli INFO keyspace
curl -fsS https://harbor.stinkyboi.com/api/v2.0/health | jq -e '.status == "healthy"'
```

Expect Ready, a stable restart count, a recent successful RDB save, and
healthy scanner, jobservice and registry components. Check a verified image
pull too. A previous RDB snapshot can omit writes since the save. If restarts
recur, hold publication, check node capacity and review scan backlog and
report expiry. Preserve the PVC and queued work. Avoid reducing memory until
the measured peak and snapshot overhead fit the proposed limit. Revert the
resource values through review only once that check passes.

The [Valkey ServiceAccount](../../clusters/homelab/apps/harbor/proxy-pull.yaml)
uses the Docker Hub proxy reader in `harbor` and mounts no API token. Its
OnChange ExternalSecret uses the existing pull-only project parameter.
Advance its revision when rotating that reader. Keep the image cached on
every eligible node because the registry depends on Redis. Verify the
[manual recovery procedure](../guides/repo-rules.md#harbor-valkey-recovery)
before restarting Redis.

## Core recovery placement

Use the [read-only bootstrap image inventory](../guides/harbor-image-mirroring.md#independent-talos-boot-qualification)
with each node's active Talos config to prepare recovery media. It shares exact
Kubernetes workload and Harbor hook identity checks with the strict mirror
guard and records each regular and init container reference. Use the offline
cache verifier with those reports and an independently reviewed digest map
that includes the installer and recovery aliases. Verify the mounted cache's
exact references, `linux/amd64` manifests, configs, and layer bytes before
rehearsing cold boot.

[Multus](../../clusters/homelab/platform/multus/multus.yaml) uses the same
GHCR digest with `IfNotPresent` in both containers. A retained CRI cache
covers warm reboots. Independent cold boot needs both image slots before
Harbor Core can use pod networking. The approved manual upstream exception
is limited to first bootstrap and disaster recovery. Routine pulls use
Harbor. A direct maintenance pull must never bypass the recovery gates.

[Harbor values](../../clusters/homelab/apps/harbor/values.yaml) pin the custom
core to `zimaboard-0` with the existing `IfNotPresent` policy. November 30
read-only inspection found the desired digest cached on that Ready node while
core on `zimaboard-1` could not pull it from the unavailable registry. This
placement preserves the image and state; verify core readiness and the registry
authentication response after reconciliation. A reset or cleared cache still
requires independent recovery material; this does not establish cold bootstrap.
See [bootstrap and recovery](../guides/harbor-image-mirroring.md#bootstrap-and-recovery).
The [historical ECR cold-pull check](../guides/harbor-image-mirroring.md#verify-a-historical-ecr-cold-core-pull)
uses its exact publication receipt and a Ready worker's kubelet with the
dedicated ServiceAccount. It verifies the live Application spec and Core image
while Core or Argo sync is unhealthy. The proof records the exact image digest
and tested worker. Verify a direct ECR route on every eligible Core worker
before manual recovery.


## Maintainerr image prerequisite

The [Maintainerr inventory](../../scripts/config/harbor-maintainerr-images.json)
pins the workload and its BusyBox init container. The protected
[`maintainerr` publication scope](../guides/harbor-image-mirroring.md#maintainerr-publication-scope)
checks both entries against the full inventory and verifies authenticated pulls.

## AgentBox pilot publication

The [AgentBox publication contract](../guides/agentbox-pilot.md#private-image-and-credentials)
uses a dedicated private `agentbox` project and separate project-scoped publisher
and reader robots. The [build](../../builds/agentbox/source.json) downloads the
pinned public provider archive anonymously; protected CI builds before obtaining
registry credentials. The shared publisher verifies the complete reader pull
and enrolled-key signature before issuing its digest receipt. Pilot namespaces
receive only the AgentBox reader, never the broad private `homelab` reader.

Generated SSM parameters are a separately applied prerequisite for merging the
Harbor consumers. The pilot remains unselected and no publication success or
live account/Kata acceptance is implied by these source declarations.

## Shared Cloudflare connector

The [Cloudflared deployment template](../../clusters/homelab/apps/public-tunnel/deployment.yaml)
pulls through `proxy-dockerhub` with the project reader in `public-tunnel`.
The native updater follows the vendor's `latest` channel through the proxy
and writes a pinned reference to the live Application. Helm emits the
Deployment only after the digest is present. Verify both connector sessions,
the public routes and the [rollback path](../guides/argocd-image-updater.md#cloudflared-runtime-updates)
after a release. Keep the cache outside this update mapping.

## Harbor job pulls

The [Docker Hub proxy reader](../../clusters/homelab/apps/harbor/proxy-pull.yaml)
uses the existing pull-only project parameter in an OnChange ExternalSecret.
Advance its revision when rotating the reader.
The post-sync configuration Job, scan backfill and PostgreSQL backups use
the same project reader with separate tokenless identities. The initial
and scheduled backups share the backup identity. Both require the
`6gi-plus` batch nodes and cross-namespace anti-affinity from the
[exclusive batch component](../../clusters/homelab/components/exclusive-batch/kustomization.yaml).
The smallest worker can have less available memory than the initial
backup's 512 MiB limit. If the hook stays Pending, check node labels and
other batch Jobs before retrying. Preserve the placement rules.
These jobs pull Python
and PostgreSQL through Harbor once it is healthy. If a hook fails to pull,
check the reader, project cache and registry health before retrying sync.
Keep direct registry access disabled.
On an empty installation the normal hook depends on the project it creates.
Use the [manual first-project procedure](../guides/repo-rules.md#harbor-first-project-and-reader)
to run the same reconciler once from a verified node-local Python digest
before enabling routine sync.

## Network policy ownership

The [Harbor ingress policies](../../clusters/homelab/apps/harbor/cilium-networkpolicy.yaml)
select namespace, workload and service account. Core and Jobservice use
Registry and its controller on TCP 5000 and 8080. They reach Trivy on
8080. Core also accepts callbacks, exporters and the two maintenance
identities. Prometheus scrapes Core, Registry and Jobservice on 8001.
Local kubelet probes rely on the existing Cilium host policy.

The normal Harbor source renders backfill and backup schedules and the
`harbor-bootstrap` PostSync configuration Job. Argo removes the Job after
success, and the maintenance fence sets the hook to `Skip`. The manual
first-project procedure preserves its tokenless Pod identity and uses the
same `harbor-bootstrap-egress` policy. The Job resolves names through
CoreDNS and reaches the Core Service on TCP 80, translated to Core's TCP
8080. The registry catalog URLs in the script populate Core's configuration.
Core and Jobservice own the registry connections.

Before qualifying workload default-deny for Harbor, check the rendered
policy-only diff and reconcile it without running hooks. Use a bounded
tokenless probe with the bootstrap identity to check CoreDNS and the
read-only Core ping. Correlate the allows with the Core peer and verify
an unrelated destination is denied. Use the normal PostSync receipt or
the authorized manual recovery procedure to verify a real Job run.

Hold Harbor auto-sync before merge. Sync only the new identity policies,
one component at a time. While held, exclude each verified component from
the old shared ingress selector separately. Check readiness, Core health,
authenticated pulls, scan completion and metrics between components.
Retire the overlapping bootstrap grant only after checking both hooks.
If a check fails, restore the prior selector, retain the sync hold and
revert through review. Confirm the remaining diff before resuming sync.
Audit observations alone do not prove isolation.
