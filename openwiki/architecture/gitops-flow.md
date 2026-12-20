---
type: architecture
title: "GitOps Flow"
description: "Terragrunt registration, Argo CD runtime ownership, operator exceptions, shared stack inputs, and private OCI publication."
tags: ["architecture", "argocd", "terragrunt"]
sources:
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://openwiki/runbooks/traefik-cutover.md
  - id: openwiki-source-e26a7307e86732ce7e6a34b6
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-9824f110ded8ce152ef180f9
    resource: repo://clusters/homelab/argocd/self-management/kustomization.yaml
  - id: openwiki-source-249f8996a9ec8263ee227cf0
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise-foundation/stack.hcl
  - id: openwiki-source-1ce4e7c935caaec6b4eb2529
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl
  - id: openwiki-source-7caf2808e7e765d8ee6ecc56
    resource: repo://IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl
  - id: openwiki-source-6e612a8a6f7d729d059f3093
    resource: repo://IaC/homelab/us-west-2/apps/traefik/stack.hcl
  - id: openwiki-source-bdda46b717c2e2415e19e8f3
    resource: repo://IaC/root.hcl
  - id: openwiki-source-5edf712b7916c34ad7d2c410
    resource: repo://IaC/terragrunt-catalog/modules/tailscale-access/main.tf
  - id: openwiki-source-d15d8af567654cd0f94c3158
    resource: repo://IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl
  - id: openwiki-source-a4ff1ea3fe1e8ea4c41d8c7e
    resource: repo://IaC/terragrunt-catalog/units/operator/tailscale-access/terragrunt.hcl
  - id: openwiki-source-8564baaf10e1673a998e5188
    resource: repo://scripts/ci/terragrunt-apply.sh
  - id: openwiki-source-181c84b7cc75d240ee7654cc
    resource: repo://scripts/ci/terragrunt-current-main.sh
  - id: openwiki-source-111e7fc5206f50a28e4daf9c
    resource: repo://openwiki/runbooks/feature-validation/retire-public-app-dns-cutover.md
  - id: openwiki-source-c7293ec8244333b0db0a401c
    resource: repo://specs/005-retire-public-app-dns/data-model.md
generated: { by: "codex", at: "2026-10-29T05:33:11.026Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-29T05:33:11.026Z
---

# GitOps Flow

## Flow

```mermaid
flowchart LR
    Git[Reviewed source] --> TG[Terragrunt registration]
    TG --> Argo[Argo CD Application]
    Argo --> Runtime[Helm and Kustomize runtime]
```

Reviewed source separates infrastructure registration from runtime reconciliation.
Operators can bootstrap or deploy with Terragrunt locally. CI/CD validates
changes and helps reconcile drift from `main`. For manual recovery, put
lasting configuration changes in Git and reconcile temporary changes
afterward. See the [operating policy](../../AGENTS.md#main-defines-desired-state).

The [monorepo layout review](../guides/kubernetes-monorepo-layout-review.md)
proposes folder boundaries and lists the paths a future move would affect.

The trusted pull-request Terragrunt plan streams its human-readable output in
Actions. Secret values are marked sensitive in Terraform, while saved plans and
JSON policy inputs remain temporary and are deleted after the run. See the
[CI/CD runbook](../guides/ci-cd.md) and [plan workflow](../../.github/workflows/terragrunt-plan.yml).

Infrastructure and application registration are modeled through Terragrunt and
OpenTofu. Runtime Kubernetes changes are delivered through Argo CD Applications
that point back at repository-owned manifests, Helm values, or Kustomize
overlays. Argo CD runs two application-controller replicas with parallel pod
management, so loss of one worker does not strand reconciliation. It globally
terminates sync operations after 15 minutes so one unhealthy
resource cannot hold an Application operation forever and block later reviewed
revisions.
The bootstrap chart carries a revision annotation on the application-controller
Pod so command-parameter changes restart the controller and take effect.

Bootstrap Helm declares `argocd-cmd-params-cm` with both command parameters.
It retains `Prune=false` and `IgnoreExtraneous` to protect the live ConfigMap
as the self-management Application stops declaring it. The static gate
checks the values and annotations in the pinned chart, verifies the controller
restart marker and rejects a second ConfigMap in the self-management render.
The handoff starts with a protected bootstrap apply of both source declarations.
Verify the live Helm ownership, parameters, annotations, and controller health
before removing the self-management copy.

The Terragrunt Apply workflow uses [Deployment Checks](../../.github/workflows/deployment-checks.yml)
to validate the exact current `main` checkout before production access.
Protected apply uses the existing deployment commands and their exit codes.
Both output streams are discarded on the public runner. Diagnose failures from
a private operator session. See the [CI/CD runbook](../guides/ci-cd.md#security-model).
A green skipped PR plan or targeted apply does not prove the full pipeline works;
retain actual live-plan and full-apply run evidence for the tested revisions.

The shared scope helper reads Git paths from the repository root even when
called inside an app directory. Unknown AzureAD inventory conservatively selects
its full scope, retaining credential checks. Deleted-unit reconciliation stops
if either inventory or the deletion diff cannot be read; neither plan nor apply
consumes a partial list. Valid empty inventories and historical unit identities
remain supported. The [scope comparison runbook](../guides/ci-cd.md)
describes validation and recovery through source or checkout repair.

The protected production apply checks the current `main` commit before each
state write. The root Terragrunt `before_hook` repeats the check for every unit
in a multi-unit apply. A later unit stops if `main` advances while the workflow
runs. The Argo CD install unit installs its root registration release after the
controller release becomes ready. The registration release rechecks `main`
before submitting the root resources. The
[bootstrap Helm module](../../IaC/terragrunt-catalog/modules/helm-release/main.tf)
exposes the settings used by the controller release and retains `helm_release.this`
as its state address. The bootstrap unit declares the root registration release
separately.

`IaC/homelab/us-west-2/operator` owns bootstrap permissions outside the
GitHub OIDC role's scope. An administrator applies those units using reviewed
Terragrunt/OpenTofu desired state and the shared remote backend.

It also owns state-bucket encryption configuration through
`state-bucket-encryption`, keeping backend administration outside workload
CI. See [State Encryption](../operations/state-encryption.md) for current configuration and recovery
requirements.

GitHub-hosted Terragrunt jobs reach Kubernetes through the Tailscale operator
API proxy. GitHub OIDC enrolls each runner with its plan or apply identity.
If the proxy is unavailable during recovery, a trusted LAN operator can use
the canonical private API with the same reviewed Terragrunt unit, saved plan,
policy check, and remote state.

Renovate owns unenrolled workload image updates through reviewed pull requests.
Use the [maintained-source ownership report](../guides/argocd-image-updater.md#enroll-a-workload)
to distinguish native runtime enrollment from Renovate dry runs, review-only
writers, held templates and unestablished owners before handing off image
updates. Automatic Renovate writing requires exact native slot extraction and
resolved `automerge: true`. The report retains
init/job references and keeps custom release/bundle adoption unproven; a
publication receipt or digest lookup does not establish an automatic owner.
Maintained Kustomize overrides include original `name` with `newTag`/`digest`,
including both staged Deluge active-active overlays. Harbor membership requires
the exact parsed registry, never a matching substring in another image ref.
For non-image Nix and HCL OCI Helm inputs, Renovate keeps version/lock ownership
with scoped rules that avoid unsupported digest insertion. Nix retains native
lock-file maintenance and revision/NAR integrity; Helm retains exact chart
versions and existing archive/provenance gates. Workload image digest pinning
and runtime enrollment ownership do not change. Verify the native
[manager round-trip checks](../guides/renovate.md#nix-and-oci-helm-update-ownership)
before changing those rules.
Explicit `image_update` enrollment instead keeps an operator-selected mutable tag
in Git and lets native ImageUpdater own only runtime image overrides. Exact
package/file Renovate exceptions and Harbor provenance checks enforce that
boundary. The shared Application module preserves enrolled runtime overrides
with provider computed fields. For a Helm-first Application with a root values
reference and a companion app source, Image Updater owns the first Helm source's
parameter collection for explicitly referenced values files. Source edits use
the paused `image_update_handoff` procedure. For a renderer change, retain the
old resources through first sync and verify the new renderer before enabling
write-back. The [Compass handoff](../guides/argocd-image-updater.md#kustomize-to-helm-handoff)
records the guarded recovery for duplicate overrides and the prune checks.
For private Harbor proxy images, its optional reader flag is restricted to
valid OCI paths in the `proxy-ghcr`, `proxy-quay`, or `proxy-dockerhub` project.
It derives the matching local Secret name in the controller's `argocd`
namespace. The secret must be delivered separately; module enrollment creates
no credential or ExternalSecret.

The [curl canary chart](../../clusters/homelab/apps/argocd-image-updater/canary/Chart.yaml)
tracks the Docker Hub stable release tag through Harbor and requires native
Image Updater digest write-back before Helm renders its Deployment. Until then,
bootstrap renders its dedicated service account and [strict ambient policy](../../clusters/homelab/apps/argocd-image-updater/canary/templates/networkpolicy.yaml)
without a workload. The chart rejects non-digest or unrelated image overrides.
Kustomize derives the updater's pull reference from the matching controller
ExternalSecret target name.
Check both the binary and mesh enrollment before scheduling maintenance.
CPU throttling can prevent exec probes
from finishing even after the controller successfully updates the digest.
See the [rolling migration gates](../exec-plans/active/workload-isolation.md).

Cordium's parent Application owns normal network, secret, and host
prerequisites. At Sync wave 1 it creates the `cordium-bootstrap` child
Application only after those resources are healthy. The child source is
isolated under `clusters/homelab/apps/cordium-bootstrap`, so creation starts a
fresh 15-minute Argo CD operation instead of spending the parent's timeout
budget. Its foreground resources finalizer cascades all tracked bootstrap
resources when the parent declaratively removes the child.
The child and every Terragrunt-owned Kustomize source use autodetection and omit
empty source options because
[Argo CD v3.4.2 normalizes them to absent fields](https://github.com/argoproj/argo-cd/blob/0dc6b1b57dd5bb925d5b03c3d09419ab9fb4225e/util/argo/argo.go).
Declaring `kustomize: {}` therefore leaves the parent OutOfSync after normalization.
Cordium's privileged genesis ServiceAccount, ClusterRole, and binding are
PostSync wave -1 hooks in that child, not steady-state identities. Genesis runs
at wave 0 with a 12-minute deadline, leaving three minutes for the
resourceName-scoped PostSync/SyncFail cleanup. An ordinary failed child sync
runs cleanup and removes the identity. In-operation retries are disabled
because they retain the original operation timeout; a new full child sync gets
a fresh budget and recreates the identity at wave -1. Selective sync is
unsupported for this lifecycle. The
tracked cleanup ServiceAccount carries the genesis revision annotation so a
hook-only upgrade makes the child Application OutOfSync and starts the full
lifecycle. The CLI-native
`ClusterConfig` is packaged into the child as a generated ConfigMap and applied
at PostSync wave 1 after genesis; its generator annotation starts a full child
sync when that native-API configuration changes.
The Cordium Application is allowed to deploy control resources to `octelium`
and workspace support resources to the dedicated `cordium` namespace.
The Cordium Application prunes removed repository-owned Kubernetes manifests;
Cordium and Octelium resources generated through their native APIs remain
outside Argo CD's tracking and are unaffected by that setting.

The retained Octelium catalog still contains a legacy Bazarr Service
declaration. Current [Bazarr rollout and recovery](../guides/argocd-app-onboarding.md#bazarr-rollout-and-recovery)
uses protected Terragrunt registration, Argo CD and private DNS/Traefik.

## Tailscale ingress foundation

The [platform project](../../clusters/homelab/argocd/self-management/appproject.yaml)
admits the named `homelab-ci-api` ProxyGroup so the CI API proxy can run
independently of operator restarts. The [project boundary check](../guides/argocd-app-onboarding.md#project-boundaries)
verifies the name restriction. Registration, Service approval and CI endpoint
migration remain separate changes.

The administrator-owned `operator/tailscale-access` unit manages the full
policy, DNS, settings and contacts in encrypted state. A private administrator
OAuth client authenticates the provider. The SSM-backed Kubernetes operator
client has separate runtime scopes.

Trusted Terragrunt plans and production jobs that use the Tailscale Action
enroll with their own environment's `TS_OIDC_CLIENT_ID`, audience and CI tag.
[Harbor Mirror](../guides/harbor-tailscale-production.md) uses the production
GitHub OIDC identity and shared apply tag. Its verifier does not configure a
kubeconfig or call the Kubernetes API. Terraform still declares plan, apply and
Cordium auth-key resources with a reviewed generation and 90-day expiry. The
plan and Cordium static keys have no current hosted workflow consumer. Follow the
[CI credential contract](../guides/secrets-aws-ssm.md#tailscale-ci-credentials)
and [CI access checks](../guides/ci-cd.md#kubernetes-ci-access).

Publish the pinned Traefik image before merging its consuming runtime source.
Apply the operator policy before registering Traefik, then use protected
Terragrunt Apply on exact current `main` and check Argo's observed revision.
Application registration order alone does not establish certificate, proxy,
Funnel, or application readiness. Verify the operator-owned proxy identity,
policy grants and actual traffic. Fleet has only a private mesh target route.

Phase 2a changes internal CoreDNS routes and n8n's advertised Funnel URL, and
removes the legacy public DNS helper and restoration workflow. External DNS
writes remain behind the guarded [feature 005 cutover](../runbooks/feature-validation/retire-public-app-dns-cutover.md)
for the 26 approved non-apex names from the original migration set. The
resolver serves all 29 current private names, including two later staged
Enterprise names. The cutover preserves the public apex, mail, certificate
validation, and unrelated public names. It follows the separate
`tailnet-dns` Application reaching Synced/Healthy, verifying its Tailscale DNS
proxy, and the owner setting its observed IP as a restricted tailnet nameserver.
The `tailnet-dns` Terragrunt unit depends on Tailscale and Traefik; Argo owns its
stateless CoreDNS/k8s_gateway chart and configuration. Keep the Cloudflare Tunnel Deployment,
old native catalog, credentials, and CI transport through their separate
[ingress acceptance gates](../runbooks/tailnet-ingress.md). The cutover runbook
records the October 25 public DNS retirement; that evidence does not retire
the retained native Services or their credentials.

## Important Paths

| Concern | Path |
| --- | --- |
| Root Terragrunt settings | `IaC/root.hcl` |
| Terragrunt unit index | `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` |
| Per-application stack inputs | `IaC/homelab/us-west-2/apps/<app>/stack.hcl` |
| Shared Application defaults | `IaC/stack-defaults.hcl` |
| Terragrunt unit templates | `IaC/terragrunt-catalog/units` |
| Generated Argo CD bootstrap unit | `IaC/homelab/us-west-2/bootstrap/argocd` |
| Operator AWS production trust and attachment | `IaC/homelab/us-west-2/operator/github-actions-apply-role` |
| Operator AWS PR plan identity | `IaC/homelab/us-west-2/operator/github-actions-plan-role` |
| Operator AWS apply-role policy | `IaC/homelab/us-west-2/operator/github-actions-role-policy` |
| Entra custom-domain pilot | `IaC/homelab/us-west-2/operator/entra-stuhlmuller-domain` + `IaC/homelab/us-west-2/operator/entra-stuhlmuller-pilot-user` |
| Generated Argo CD app registrations | `IaC/homelab/us-west-2/apps/<app>/argocd` |
| Argo CD Application module | `IaC/terragrunt-catalog/modules/argocd-application-kubernetes` |
| App desired state | `clusters/homelab/apps/<app>` |
| Platform desired state | `clusters/homelab/platform/<service>` |
| Self-management app source | `clusters/homelab/argocd/self-management` |

See [Argo CD Bootstrap](../runbooks/argocd-bootstrap.md), [Argo CD App Onboarding](../runbooks/argocd-app-onboarding.md), and
[Validation](../runbooks/validation.md) for the OpenWiki runbook summaries.

## Controller, cache and updater traffic

[Self-management policies](../../clusters/homelab/argocd/self-management/cilium-core-policy.yaml)
select the application, ApplicationSet and notifications controllers, Redis
and Image Updater, plus the API server, Dex and Repo Server. Install
Cilium and its CRDs before reconciling these rules. The identity grants
precede the deny baseline. The controller calls the Kubernetes API, Repo
Server and Redis. Prometheus reads its metrics. Redis accepts only the two
Argo servers and the application controller. Image Updater reads Harbor via
[private Traefik](../../clusters/homelab/apps/traefik/image-updater-ingress.yaml)
and writes runtime parameters through the Kubernetes API. It needs no
direct upstream registry or Git write access for these applications.

Only the updater Pods join ambient through this chart change. Their
[Istio policies](../../clusters/homelab/apps/argocd-image-updater/controller-access.yaml)
require strict mTLS and deny inbound calls. Cilium allows the rewritten
kubelet probe, DNS, the Kubernetes API and HBONE to Traefik on TCP 15008.
[Traefik](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml)
accepts the updater principal only on 8443. CoreDNS resolves Harbor to
the private Service. This shared HTTPS listener also serves other names.
Neither the port rule nor the service identity filters HTTP hosts or paths.

Before merging, pause automatic sync on Image Updater and Traefik. Confirm
self-management has no other applicable changes and the bootstrap ConfigMap
still has `Prune=false`. Let self-management install the updater's Cilium
rule. Registry reads may pause. Selectively sync Traefik's authorization
and updater ingress, both updater Istio policies, then its Deployment.
Keep pruning off. Check the rollout, kubelet probe, ambient enrollment,
Cilium directions and ports, an authenticated Traefik connection, and a
successful scheduled Harbor lookup. Check the existing canary override.
Restore automatic sync only at the expected revision with no pending changes.
For rollback, hold both apps, revert the batch through protected delivery,
restore the previous updater template and TCP 8443 grants, then remove
only unused mesh policies. Recheck Harbor reads and write-back.

The Argo CD chart runs a short-lived Redis secret initializer before install
and upgrade. Its dedicated Job identity can reach the Kubernetes API on TCP
6443. Verify the exact policy before bootstrap recovery or upgrade when
workload default-deny is active. For recovery with Argo CD unavailable,
restore the reviewed Cilium policy through the authenticated LAN API before
running Helm. Check the Helm hook result and Redis health during the planned
operation. Leave the existing Redis Secret in place during qualification.

The API server accepts the two ingress gateways and local health checks on
8080, and Prometheus on 8083. It uses DNS, the Kubernetes API, Redis, Repo
Server and the Dex HTTP endpoint. Dex can resolve names through CoreDNS
and reach only the Kubernetes API and the configured Entra issuer over HTTPS.
The DNS wildcard lets the Cilium proxy learn answers. It grants no separate
HTTPS access. Repo Server accepts rendering calls from the API server and
application controllers. Prometheus and local health checks use 8084.

Repo Server's egress rules cover CoreDNS, Argo CD Redis, HTTPS to the
declared Git host, and the private Traefik HTTPS endpoint used by Harbor.
Keep Cilium in audit mode while sources still use direct upstream chart
repositories. Before enforcement, migrate those sources to verified
[Harbor packages](../guides/harbor-image-mirroring.md#helm-charts) and
check the matching [Traefik ingress grant](../../clusters/homelab/apps/traefik/repo-server-ingress.yaml).
The grant matches the Repo Server service account and pod labels on TCP 8443.
It does not restrict HTTP paths or TLS hostnames on that shared listener.
Sync this grant before the Repo Server policy. Verify Harbor resolves to the
private Service, TLS validates, and the registry challenges anonymous requests. Confirm repository access and fresh
Git and chart renders over the new paths, including self-management and an
authenticated Harbor chart fetch. Confirm chart downloads stay on the private
registry route and check for residual audit verdicts.

Hold self-management sync before merging a grouped release. Sync one grant
at a time and check the private API version, Dex discovery, a fresh application
render and both metrics targets. Confirm the residual diff before resuming
automatic sync. If a check fails, keep the remaining resources held and
restore the previous grant through a reviewed revert using LAN access.

The [canary ApplicationSet](../../clusters/homelab/apps/argocd-image-updater/canary-enrollment.yaml)
uses a static list. Notifications has no delivery service or subscription.
Both controllers need only the Kubernetes API on TCP 6443. Allow the
specific new peers before adding a Git or SCM generator, a webhook,
a notification template that reads Repo Server, or a delivery service.
Verify the list still generates the canary and check both controllers for
failed watches after each change.

Check both controller replicas, cache connections, metrics scrapes, a fresh
comparison and a complete updater poll before enforcement. Keep LAN API
access for recovery. If reconciliation fails, revert this policy set through
Git. If Argo cannot apply the revert, restore the reviewed baseline locally
and check that automatic reconciliation resumes.

## Registration Pattern

Argo CD Applications are registered through the shared Terragrunt unit template
at `IaC/terragrunt-catalog/units/live/argocd-app` and per-app inputs in
`IaC/homelab/us-west-2/apps/<app>/stack.hcl`. Each `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` declares explicit
unit identities, template sources, and output paths, loading each app's inputs
as its unit `values`. The generated paths change; `IaC/root.hcl` maps them to their historical S3 backend keys. The template sources the
repository-local `IaC/terragrunt-catalog/modules/argocd-application-kubernetes` module and passes a
raw CRD-shaped `manifest`, so Application fields use their native names such as
`repoURL`, `targetRevision`, and `syncPolicy`. For Git-backed sources that point
at this repository, set `targetRevision` to `main` unless a temporary
non-default branch is explicitly documented for testing or recovery.

`IaC/stack-defaults.hcl` owns common metadata, project, destination, sync policy,
repository, and revision. Each active app file loads those locals and passes
`inputs.defaults = local.shared.argocd_defaults` plus only its `metadata`/`spec`
exceptions and dependencies. The template derives the
name, default namespace, and ordinary app source from the unit directory name.
Map merging preserves inherited sync settings; lists replace rather than append.
OpenClaw Enterprise has a scoped AppProject in the self-managed Argo CD source.
That project can reconcile after merge, but the two Terragrunt-declared
Applications are created only by a later protected apply. Both Applications
disable automatic sync, pruning, self-heal, and retries. Registration alone does
not establish foundation readiness; complete sync waits for storage, secret,
capacity, and network-policy checks.
See the [registration example](../guides/argocd-app-onboarding.md#register-with-shared-defaults)
and [Helm Chart Organization](../patterns/helm-chart-organization.md). Bootstrap, self-management,
and child-Application lifecycles keep their existing owners. The latter include
Cordium bootstrap and both storage provisioners under `platform-storage`.

The module delegates the CRD schema to `kubernetes_manifest` while retaining
repository policy for encrypted state, field-manager ownership, and the small
set of fields Argo CD or the API server normalizes. Repository-owned source
fields remain declarative. Production logs can include Terragrunt's internal
`tofu apply` subprocess even though the operator entrypoint remains the
Terragrunt workflow or `scripts/ci/terragrunt-apply.sh`.

Confirmed tainted Application state is repaired through the protected
`Terragrunt Apply` dispatch with one exact `argocd_app` and
`repair_argocd_app_state=true`. That path untaints only
`kubernetes_manifest.this`, then reuses the normal policy-checked exact-unit
plan and saved-plan apply; it does not expose a generic state mutation input.

Ordinary workloads use the `homelab-workloads` AppProject when their rendered
resources need no cluster scope. Its first tranche is Dispatcharr, OpenClaw,
Policy Bot, and Prowlarr. Platform controllers, namespace-owning applications,
and applications with audited cluster-resource requirements remain in the
`homelab` project. `n8n-postgres` remains there because its existing managed
namespace metadata requires access to the cluster-scoped `automation`
Namespace.

`platform-crossplane` currently installs only Crossplane core through the
upstream Helm chart. Before Argo CD owns Crossplane Provider, Composition, or
managed-resource manifests, add the Crossplane-recommended Argo CD tracking and
health settings to the repository-owned Argo CD configuration.

## Dependency Rule

Fleet's targeted protected `argocd_app=fleet` apply reconciles shared SSM
credentials/IAM before registering only Fleet. It requires the existing
AppProject, secret store and platform dependencies to permit Fleet first;
it does not advance the full-apply checkpoint. This avoids unrelated AzureAD
changes during a deliberately scoped rollout. The earlier Azure credential gap
is resolved; [full apply 37586972225](https://github.com/Stuhlmuller/homelab/actions/runs/37586972225)
advanced the current checkpoint. Mirror the reviewed Fleet/MySQL/Redis/bootstrap
digests to Harbor with the fixed `image_scope=fleet` dispatch before registering
the new app. The old public-DNS restoration workflow is removed; move Fleet's
existing hostname to private mesh addresses through the guarded
[DNS cutover](../runbooks/traefik-cutover.md). Fleet has no Funnel
route. The app's internal PostSync bootstrap creates its first administrator,
followed by a verified database backup; both setup API aliases remain blocked. See the
[Fleet rollout](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#rollout-and-validation).

Terragrunt `dependencies` blocks order Application registration. They do not
prove runtime readiness. A dependency is ready only when Argo CD reports the
upstream Application registered, synced, and healthy, or an exception is
recorded in `openwiki/guides/validation-runbook.md`.

Langfuse adds a secret-bearing sibling AWS unit,
`IaC/homelab/us-west-2/apps/langfuse/blob-storage`. Application-only filters do not execute it.
The protected full apply and targeted `argocd_app=langfuse` dispatch reuse the
same ordered shared-SSM and S3 plan/Conftest/saved-plan apply blocks before
registration. Both secret-bearing units remain excluded from PR plans. The
target reconciles the entire shared SSM unit, including existing parameter
adoption; review its private plan for unrelated updates before production
approval. It is not a Langfuse-only secret update.

The scoped path skips bootstrap and requires existing AppProject permissions,
Synced/Healthy platform dependencies, established CRDs, Ready secret store and
storage class before any repair/import/apply. It selects only the exact
Langfuse Application; it does not widen the Terragrunt filter or advance the
full-apply checkpoint. The full bootstrap sequence remains unchanged. Follow
the [Langfuse private plan and apply procedure](../guides/ci-cd.md#langfuse-targeted-apply)
and the [runtime readiness checks](../guides/argocd-app-onboarding.md#langfuse-readiness).

Pull request previews for deleted units use temporary configurations at the
original backend paths. They inherit AES-GCM state and saved-plan encryption
from [`IaC/root.hcl`](../../IaC/root.hcl) and preserve the original KMS
key-provider metadata identity with `encrypted_metadata_alias`.

For production retirement, the [apply runner](../../scripts/ci/terragrunt-apply.sh)
uses `--filter-affected` and `--filter-allow-destroy` to plan from the last successful full apply
revision. It checks the saved plan's JSON against current Conftest policy
before applying the same binary plan. Previously unencrypted records require
the adoption described in the [state encryption guide](../guides/state-encryption.md).
Existing policy gates protect retained secret and backup data. A
`retire_argocd_app` dispatch targets one removed Application. Its saved plan
may delete only that registration, and an existing Application must have the
Argo CD cascading-deletion finalizer. The dispatch leaves the full-apply
checkpoint in place.

### Retired units in a reused checkout

Terragrunt can leave a generated unit on disk after its declaration is
removed. A later plan can propose recreating the retired Application.
The [shared generation check](../../scripts/ci/terragrunt-filter-base.sh)
compares live unit paths against the current stack declarations before
plan or apply. It never removes files or changes state.

If the check reports an undeclared unit, compare its path with the
reviewed stack and the retirement record. Inspect for local work and
saved plans. Move only verified stale generated output to a private
directory outside the checkout. Leave the backend and application data
untouched. Use a clean checkout if ownership is unclear. Rerun the
[declared validation and plan](../guides/validation-runbook.md) and
confirm the retired Application is absent from proposed creates.

## CI unit selection

Both pipelines use [affected-unit discovery](../../scripts/ci/terragrunt-affected-units.py).
Terragrunt compares the PR merge base or the last successful full apply with
the checked-out revision. The pipelines run affected units at exact paths in
the checkout so Conftest can inspect their saved plans. PR plans exclude
secret-bearing units, and retirements keep their separate state checks.

The [plan runner](../../scripts/ci/terragrunt-plan.sh) preserves dependency order
with two concurrent Argo CD units and four AzureAD units, reuses local sources,
and enables partial-parse caching. The workflow persists only OpenTofu provider
binaries, never state or plans. See [plan performance](../guides/ci-cd.md#plan-performance)
for cache behavior, validation, and rollback.

## Provider Scope

`IaC/root.hcl` owns shared state and inputs, but it does not inject workload
providers into every unit. Kubernetes-backed units include
`IaC/kubernetes-provider.hcl`; the Argo CD bootstrap unit generates its Helm
provider locally. Keep new providers scoped to the units that use them so lock
files represent real module dependencies.

## Source Files

- `openwiki/guides/argocd-bootstrap.md`
- `openwiki/guides/argocd-app-onboarding.md`
- `openwiki/guides/rollback-argocd-apps.md`
- `.agents/skills/terragrunt-workflows/SKILL.md`

## Private OCI publication

[Harbor](../operations/harbor-oci.md) is registered through the explicit stack.
Its PostSync Job reconciles private projects and robot credentials through the
Harbor API. CI publishes custom NOFX images only after testing and exact-main
checks; runtime digest changes remain reviewed GitOps changes. Upstream image references preserve a registry-independent bootstrap path.
The [Talos mirror rollout](../guides/harbor-image-mirroring.md) redirects node pulls
after publication; its recovery patch restores upstream transport. Publish new
catalog digests before merging their consuming image or chart changes.

Before redirecting node pulls, collect a private bootstrap image report
from each active Talos configuration. The [offline cache verifier](../../scripts/talos-harbor-mirrors.py)
checks the cluster API endpoint and requires one report per node with the
expected role. Only the sole control plane can omit its hostname. Verify
the image bytes against independent digests and rehearse recovery with
Harbor unavailable before changing node registry routes.
