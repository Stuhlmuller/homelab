---
type: runbook
title: "Argo CD App Onboarding"
description: "Argo CD App Onboarding for the homelab."
tags: [homelab, guides]
---

<!-- markdownlint-disable MD013 -->

# Argo CD App Onboarding

This feature registers requested homelab applications plus supporting
Applications for shared platform dependencies. `platform-dns` owns CoreDNS
resolver policy, `platform-storage` owns the QNAP-backed NFS provisioner and
default StorageClass desired state, and `media-postgres` owns the shared
PostgreSQL instance for Sonarr, Radarr, and Prowlarr. `n8n-postgres` owns the
dedicated PostgreSQL instance for n8n. These support apps are not counted as
requested workloads.

## Project Boundaries

The [`homelab-workloads` AppProject](../../clusters/homelab/argocd/self-management/workloads-appproject.yaml)
allows this repository and the declared app-template chart
repository in `ai`, `automation` and `media`, with no cluster-scoped
resources. Inspect the per-app stack for
the intended project and check the registered Application before relying on
those permissions.

The [`homelab` AppProject](../../clusters/homelab/argocd/self-management/appproject.yaml)
supports platform controllers and workloads that manage cluster-scoped resources.
For example, `n8n-postgres` uses it to manage the `automation` Namespace.
Choose the most restrictive project that covers the application's rendered
sources, destination and resources.

The platform project permits one cluster-scoped Tailscale `ProxyGroup` named
`homelab-ci-api`. A dedicated authenticated API proxy lets protected runners
keep their Kubernetes connection when the singleton operator moves. Project
admission alone creates no proxy and changes no CI endpoint. Preserve the
existing operator proxy until the new Service passes the protected plan and
apply identity checks.

Verify the effective name restriction after self-management sync.

```sh
kubectl -n argocd get appproject homelab -o json |
  jq -e '[.spec.clusterResourceWhitelist[] |
    select(.group == "tailscale.com" and .kind == "ProxyGroup")] ==
    [{"group":"tailscale.com","kind":"ProxyGroup","name":"homelab-ci-api"}]'
```

Stop if the installed CRD or controller drops the name. For rollback, keep
the existing endpoint operational, move clients back and verify them before
retiring any replacement. Revert the project entry only once no Application
depends on it.

The staged OpenClaw Enterprise Applications use `openclaw-enterprise`, which
allows only this repository, the pinned upstream Git chart repository, the
`openclaw-system`, `openclaw-agents` and `envoy-gateway-system` namespaces, and
the rendered installation resource kinds. Enterprise itself owns agent
Deployments, policies, Secrets and claims in `openclaw-agents`; the foundation
Application owns only the namespace, exact credential projection and three
cross-namespace RoleBindings there.

## Applications

- Requested workloads use the [app stacks](../../IaC/homelab/us-west-2/apps) for
  registration and the rendered sources under [workload manifests](../../clusters/homelab/apps)
  for their runtime configuration. For example, the `compass` stack sources
  the [Homepage overlay](../../clusters/homelab/apps/homepage).
- Shared support includes [CoreDNS](../../clusters/homelab/platform/dns),
  [platform storage](../../clusters/homelab/platform/storage),
  [media PostgreSQL](../../clusters/homelab/apps/media-postgres) and
  [n8n PostgreSQL](../../clusters/homelab/apps/n8n-postgres). An Application's
  destination namespace and the scope of its rendered resources are independent.
  For example, `platform-image-policy` and `platform-storage` target
  `kube-system` and manage cluster-scoped resources.
- Follow [dependency readiness](#dependency-readiness) before activating staged
  platform or Enterprise applications. The rendered sync policy identifies
  which Applications can reconcile automatically.
- The former `octelium` and `octelium-enterprise` Argo CD registrations are
  retired. The separate `octelium-public` Application retains its namespace
  during staged dependency rewiring. The current public connector is
  [`public-tunnel`](../../clusters/homelab/apps/public-tunnel/README.md).

For a specific Application, find its wrapper at
`IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` and its registration
inputs in the sibling `stack.hcl`. The wrapper generates the
`IaC/homelab/us-west-2/apps/<app>/argocd` unit locally. Use
[Inspect an application](#inspect-an-application) to read its effective chart
and Git sources, project, namespace, dependencies and desired sync policy.

## Dependency Readiness

`dependencies` blocks in Terragrunt order Argo CD Application registration.
They do not prove runtime readiness by themselves. An app is considered
available for a dependent app only after:

1. The upstream Argo CD Application is registered by Terragrunt.
2. Argo CD reports the upstream app `Synced`.
3. Argo CD reports the upstream app `Healthy`, or an exception is recorded in
   `openwiki/guides/validation-runbook.md`.

The Enterprise declarations keep automatic sync, pruning, self-heal and sync
retries disabled. Before release, verify the foundation is `Synced`/`Healthy`
and check PostgreSQL TLS/roles and ExternalSecret readiness separately. The
shared Argo controller bounds each sync operation to 15 minutes; Enterprise
preflight adds a 180-second dependency check before migration. Registration
order alone does not satisfy these gates. The repository still tests the fixed
`full-sync` contract offline. Its standalone hosted operations workflow was
retired, and the committed installation phase is `unselected`. Keep both
Applications staged until a reviewed release path restores protected sync and
passes the [Enterprise rollout prerequisites](openclaw-enterprise-rollout.md).
Selective sync and `ApplyOutOfSyncOnly` are outside the declared release path.

The legacy `openclaw` Application remains registered for retained recovery,
with its gateway at zero replicas and backup CronJob suspended. The separate
Enterprise journal-operator bundle is source-only and has no Argo or Terragrunt
registration; its reconciliation stages remain disabled pending placement,
image and private bootstrap-key proof.

Stateful apps auto-sync by default, but they are not considered operationally
ready until `platform-storage` is synced, the `nfs-default` StorageClass is
verified, and `openwiki/guides/storage-nfs.md` records backup coverage.

Sonarr and Radarr keep active config in the `active/` directories of their
retained QNAP claims and archive it nightly to separate retained NFS claims.
Deluge uses its retained local config volume on `zimaboard-0` and a separate
nightly NFS archive. All three mount static claims from the QNAP `/media`
export for shared downloads. Sonarr and Radarr also mount their media
libraries there. Read-only `showmount -e 10.1.0.2` verifies the required
`/media` export before rollout. See [config recovery](storage-nfs.md#radarr-and-sonarr-configuration-recovery).

Bazarr keeps its SQLite database and config on a retained local volume on
`zimaboard-0`, with a separate retained NFS backup claim. It reuses
`media-tv` at `/tv` and `media-movies` at `/movies`; Sonarr and Radarr retain
ownership of those claims. Acceptance requires both library synchronizations,
an English subtitle beside an existing media file, and a verified backup.
Follow [Bazarr rollout and recovery](#bazarr-rollout-and-recovery).

Sonarr, Radarr, and Prowlarr are also not considered ready until
`media-postgres` is synced, the `media-postgres-auth` and
`media-postgres-arr-env` ExternalSecrets are ready, the six logical databases
exist, the retained `media-postgres-data-nfs41` claim is Bound, and
`media-postgres-local-0` passes the existing-data startup guard. The Service
EndpointSlice must contain only that writer Pod. Require the manual stopped-
writer NFSv4.1 load to have passed its separate backup, isolated restore,
capacity, fencing, integrity, and rollback gates before reconciling this writer
target. Require a verified scheduled backup and successful indexer searches in
Prowlarr, Sonarr, and Radarr. Each app's `config.xml` must also contain the
official Servarr PostgreSQL fields, and any required SQLite-to-PostgreSQL data
migration must be complete.

n8n is not considered ready until `n8n-postgres` is synced and healthy, the
`n8n-postgres-auth` and `n8n-postgres-client` ExternalSecrets are ready, the
`n8n` database exists, and any required SQLite export/import migration has been
completed.

Renovate registration initially creates a suspended, full dry-run CronJob.
Readiness requires its App ExternalSecret, retained cache claim, and a successful
dry-run parity check. The separate GitHub Actions runner remains the only writer
until its complete workflow is removed, every unfinished run drains, and its
repository Actions private key is retired through the guarded receipt. See the
[Renovate runbook](renovate.md) for cutover and
rollback.

AFFiNE is not considered ready until its ExternalSecret, PostgreSQL 16 with the
pgvector extension, authenticated Redis, migration init container, four
retained NFS claims, and the current private Traefik route and private DNS
have reconciled successfully. Verify the app's own authentication at that route.

### Cilium manual coexistence registration

The [platform-cilium stack](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl)
now stages [policy audit](../../clusters/homelab/platform/cilium/README.md#stage-policy-audit)
over the verified service replacement. Keep it manual through the protected preflight. The
earlier four-node coexistence stage used `values-migration.yaml`,
`values-homelab.yaml`, then `values-coexistence.yaml`. Registration does not
sync the chart: automation, pruning, self-heal and retries are disabled.
The [accepted pilot overlay](../../clusters/homelab/platform/cilium/values-agentbox.yaml)
remains unchanged for its qualification and rollback. Do not sync coexistence
over an active pilot: the overlay changes policy enforcement from `always` to
`never` and replaces the pilot's native chained network with a second tunnel.

The coexistence chart retains Flannel, Multus and kube-proxy. Cilium installs its binary
but writes no primary CNI configuration (`customConf: true`, `exclusive: false`,
`uninstall: false`); no node migration labels or CiliumNodeConfig are included.
The unmanaged-Pod restarter, node taint changes and node network-status updates
are disabled. Two operator replicas retain required hostname anti-affinity and
the homelab exclusion of `zimaboard-2`. The Service watcher returns from the
pilot's `agentbox-cilium` selector to the chart's cluster-wide default. This
matches the disposable migration trial; `kubeProxyReplacement: false` leaves
Service translation with kube-proxy. Prove ordinary Pod/Service and DNS traffic
before any primary-CNI change.

Hubble stays disabled, so rendering generates no Hubble TLS Secrets. TLS Secret
replication is disabled and the agent's Secret reads remain namespace-scoped.
The separate Envoy DaemonSet is enabled, as in the migration trial. Initial
requests reserve `100m`/`384Mi` per agent, `100m`/`128Mi` per Envoy, and
`100m`/`128Mi` per operator. Agent and Envoy together require `200m`/`512Mi`
on every node; each operator adds `100m`/`128Mi` on its chosen node. These are
reservations, not limits or acceptance evidence. Account for chart init
containers, rollout overlap, scheduler constraints and eviction headroom.
The agent's CNI installer requests `100m`/`10Mi` with a `1` CPU/`1Gi` limit;
other rendered init containers have no explicit requests. Agent/Envoy Pods
have `system-node-critical` priority and may preempt ordinary Pods. Admit their
full reservations without relying on preemption to create headroom.
The observed acer agent peaked at approximately 321 MiB in its cgroup; live
Envoy and coexistence CPU demand remain unqualified. The preparation snapshot
showed approximately 235 MiB of scheduler memory headroom on the smallest
worker, insufficient to admit this stage.
Recheck current capacity and measure live working sets before sync.

Before merge, require passing repository gates and the updated disposable
coexistence, policy and rollback trials. The trial consumes the same
coexistence overlay before its explicit Kind mounting overrides. The held
transition uses the live values order and substitutes the corresponding
upstream repositories inside Kind. It exercises admission holds, continued
traffic and keyed node selection through rollback. The pilot inherits no
coexistence reservations. The trials cannot establish live Harbor access,
production storage, Talos CNI or service acceptance.

Before sync, require the [AgentBox maintenance hold](../../clusters/homelab/platform/cilium/README.md#protect-agentbox-during-overlay-migration),
zero pilot-network Pods and zero cluster-wide CiliumEndpoints, retained bound
PVCs, backups and an integrity-verified isolated restore, fresh route/port
evidence, authenticated independent LAN access, available DNS/private ingress,
capacity on all four nodes and a tested rollback. Keep holds throughout
coexistence. No second Tailscale router is a blanket operator-access prerequisite;
preserve actual tailnet-dependent services and protected CI checks.

The protected acer-pilot preflight accepts only the original pilot source
triple and live enforcing configuration. Its receipt does not authorize this
overlay. Source-only registration can merge through normal repository gates;
fresh protected route acceptance remains a pre-sync blocker. Do not weaken or
reinterpret the pilot check. Track acceptance and blockers in
[#2467](https://github.com/Stuhlmuller/homelab/issues/2467). Flannel retirement,
kube-proxy replacement, node cutover and AgentBox resumption remain later stages.
Record the last accepted pilot-shaped `main` revision and exact ordered source
triple (`migration`, `homelab`, `agentbox`) with its live receipt. The candidate
uses (`migration`, `homelab`, `coexistence`); re-run its disposable trials and
obtain fresh stage-specific acceptance rather than carrying that receipt forward.

Both DaemonSets require the temporary label
`homelab.stuhlmuller.dev/cilium-coexistence=enabled`. This label admits the
secondary overlay only. Keep the primary selector
`io.cilium.migration/cilium-default` absent. Registration and preflight
must see no coexistence labels. After the staged receipt and all gates pass,
label only acer to preserve the pilot's scheduling target during the manual
sync. Verify both operators, the single agent and Envoy, the original
Flannel and Multus configuration, kube-proxy and ordinary traffic. Do not
drain acer. Recheck AgentBox holds and confirm no endpoint appeared.

Then admit one worker at a time, beginning with `zimaboard-0`. Substitute
only the current approved node after checking its identity and capacity.

```sh
kubectl label node "$node" homelab.stuhlmuller.dev/cilium-coexistence=enabled
kubectl -n kube-system rollout status daemonset/cilium --timeout=240s
kubectl -n kube-system rollout status daemonset/cilium-envoy --timeout=240s
kubectl -n kube-system get daemonsets -o wide
```

Require the exact admitted node set for both DaemonSets, Ready and current,
with no preemption, restarts or pressure. Check direct API access, routes,
DNS, cross-node Pod and Service traffic, private ingress, Harbor and critical
service health after each admission. Stop on drift or degradation. A label
lost during a node replacement requires fresh checks before readmission.
Keep these labels until a reviewed rollout removes both selectors.

For rollback before primary cutover, keep both maintenance holds. Remove the
last worker's label with `kubectl label node "$node" homelab.stuhlmuller.dev/cilium-coexistence-`
and verify connectivity, old CNI ownership and both DaemonSet counts. Repeat
in reverse order. Restore the reviewed manual pilot registration and sync
only its resources with pruning disabled. Remove acer's coexistence label
after the enforcing pilot is Ready. Require zero Envoy Pods and verify the
remaining Envoy resources before separately reviewing cleanup. Verify that
the original CNI chain, routing and enforcement work before lifting any hold.
Do not use this rollback once primary Pod networking has changed.

### Langfuse readiness

After the [protected Langfuse apply](ci-cd.md#langfuse-targeted-apply), verify
that its ExternalSecret is Ready, the three retained `nfs-default` claims are
Bound, PostgreSQL, Valkey and ClickHouse are healthy, and S3-backed ingestion is
ready. Check Argo CD and Kubernetes through the
[operator Kubernetes context](homelab-onboarding.md#operator-kubernetes-access).

```sh
kubectl -n argocd get application langfuse
kubectl -n langfuse get externalsecret,pvc,deploy,statefulset
```

Verify native login through the
[private Traefik route](networking-tailnet-ingress.md#route-inventory),
`https://langfuse.stinkyboi.com`. The existing LiteLLM gateway
[projects the Langfuse credential pair](../../clusters/homelab/apps/litellm/externalsecret.yaml)
and [sends traces through the in-cluster endpoint](../../projects/litellm-gateway/gateway.py).
Check current gateway readiness and verify that an approved request produces
its expected trace. Keep credential material and trace contents private.
Application registration order and a successful UI login cover different
parts of the check.

## Registration Provider

Terragrunt registers Applications through the repository-local
`IaC/terragrunt-catalog/modules/argocd-application-kubernetes` module. The module writes Argo CD
`Application` CRDs through the Kubernetes provider, so routine registration does
not require an exposed Argo CD API endpoint, an auth token in operator
environment variables, or a manual local `argocd login`. The shared unit
generates a raw CRD-shaped `manifest`; app overrides use Argo CD field names.

## Register With Shared Defaults

Register the unit in `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` and keep its settings in
`IaC/homelab/us-west-2/apps/<app>/stack.hcl`. Use the shared
`IaC/terragrunt-catalog/units/live/argocd-app` template. Do not edit ignored generated files under
`IaC/homelab/us-west-2/apps`.

Add the unit to the app stack:

```hcl
unit "argocd_apps_example" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/argocd-app"
  path                    = "argocd"
  no_dot_terragrunt_stack = true

  values = read_terragrunt_config("${get_terragrunt_dir()}/stack.hcl").inputs
}
```

Create `IaC/homelab/us-west-2/apps/example/stack.hcl`:

```hcl
locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd"]
  spec = {
    project = "homelab-workloads"
    destination = {
      namespace = "automation"
    }
  }
}
```

Keep settings in the app's `stack.hcl` and generated unit declarations in its
`terragrunt.stack.hcl`.

This example targets the existing `automation` namespace. Verify that the
selected AppProject permits your app's sources, namespace and resources. The
directory basename supplies the Application name, default destination
namespace and default
`clusters/homelab/apps/<name>` source. `IaC/stack-defaults.hcl` owns shared
repository/revision, metadata labels, destination server, project, automated
sync, retry, and sync options. Add `spec.destination.namespace` or `spec.sources` for exceptions.
Keep existing unit paths stable: they determine remote-state keys.

The app file's `inputs.metadata` and `inputs.spec` become sparse CRD overrides
in the generated unit's `values`. The template merges
metadata labels, destination, sync policy, automated sync, retry, and backoff
maps. Other fields replace their defaults; lists always replace, including
`sources`, `syncOptions`, `info`, and `ignoreDifferences`. Use
`syncPolicy.automated.enabled = false` to disable automatic sync. Do not use
`null` to remove the required merge maps.

Helm applications keep explicit chart repository, chart, pinned revision,
release name, and values files in `spec.sources`; see
[Helm chart organization](../patterns/helm-chart-organization.md).
Dependency paths are relative to the generated `argocd` unit. Use
`../../external-secrets/argocd` for the External Secrets Application and
`../../../shared/aws-ssm-parameters` for the shared AWS unit when required.
Bootstrap installs Argo CD before its CRDs exist and retains Argo's
self-management lifecycle. The `platform-storage` Application owns the
`nfs-subdir-external-provisioner` and `cordium-local-path-provisioner` child
Applications. The former Cordium bootstrap Application was retired.

### Inspect an application

From the repository root in the Nix development shell, choose an app directory.
This generates the ignored local units and renders the requested definition
without initializing a provider or connecting to the cluster.

```sh
app=compass
terragrunt --working-dir IaC stack generate &&
terragrunt --log-disable --working-dir "IaC/homelab/us-west-2/apps/${app}/argocd" \
  render --json --write=false --no-color |
  jq -e '{
    application: .inputs.manifest.metadata.name,
    project: .inputs.manifest.spec.project,
    destination: .inputs.manifest.spec.destination,
    sources: ((.inputs.manifest.spec.sources // [.inputs.manifest.spec.source]) |
      map({repoURL, chart, path, targetRevision})),
    automated: .inputs.manifest.spec.syncPolicy.automated,
    dependencies: .dependencies.paths
  }'
```

With the authorized [operator context](homelab-onboarding.md#operator-kubernetes-access),
read the registered Application separately. Review desired and deployed
differences before requesting a rollout.

```sh
kubectl -n argocd get application compass -o json |
  jq -e '{
    application: .metadata.name,
    project: .spec.project,
    destination: .spec.destination,
    sources: ((.spec.sources // [.spec.source]) |
      map({repoURL, chart, path, targetRevision})),
    automated: .spec.syncPolicy.automated,
    sync: .status.sync.status,
    health: .status.health.status
  }'
```

Use the rendered Application name in place of `compass` for another app.
Before submitting a registration change, run the repository gates.

```sh
terragrunt hcl fmt --check
terragrunt hcl validate
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/conftest-policies.sh
```

OpenTofu initialization generates local `.terraform.lock.hcl` files, which are
ignored; do not copy or commit them. Exact provider versions live in
module/template HCL; CI regenerates locks and checksums during init. The protected
pipeline still plans and applies those units. Roll back a registration refactor
by reverting the stack/template changes together and regenerating; no backend
migration is needed when the unit paths remain unchanged.

## Image Updates

Renovate manages repo-declared workload image tags and digests through reviewed
pull requests against `main`. All committed images must be pinned as
`tag@sha256:digest`; do not add live-only Argo CD parameter overrides for image
drift. See `openwiki/guides/image-automation.md` for update policy.

## Sync And Health Exception Record

Use this format for every exception:

```text
App:
Observed status:
Blocking dependency:
Operator action:
Rollback decision:
Follow-up issue or PR:
```

## Bazarr rollout and recovery

Render the [Bazarr Kustomization](../../clusters/homelab/apps/bazarr/kustomization.yaml)
and the app-template chart pinned in the
[registration](../../IaC/homelab/us-west-2/apps/bazarr/stack.hcl). Before registering
Bazarr, publish and verify the exact app and BusyBox init digests with the
protected `harbor-mirror.yml` scope `bazarr`. Use exact reviewed main for the
approved `terragrunt-apply.yml` dispatch with `argocd_app=bazarr`.

Verify the synced, healthy Application, bound claims and configuration hook.
From an allowed tailnet client, open `https://bazarr.stinkyboi.com` through
[private Traefik](networking-tailnet-ingress.md#route-inventory). Finish subtitle
setup after Argo CD sync and application readiness, outside the sync timeout.

```sh
kubectl -n media exec deployment/bazarr -c app -- \
  /lsiopy/bin/python3 /bootstrap/bootstrap.py finish-setup --timeout 1800
```

Confirm both Arr library synchronizations, the English profile, and an actual
subtitle sidecar beside an item that lacked English. Inspect the
[initial backup Job](../../clusters/homelab/apps/bazarr/backup-job.yaml)
and the first [scheduled backup](../../clusters/homelab/apps/bazarr/backup-cronjob.yaml)
for successful verification on the separate backup claim.

For recovery, fence the Bazarr writer through reviewed GitOps before restoring
local configuration and SQLite from a verified backup. Preserve previous state
until the restored application passes library and subtitle checks. Keep the NAS
media backup separately because the configuration archive excludes captions
stored beside the media.

## Uptime Kuma onboarding

The [Kuma stack](../../IaC/homelab/us-west-2/apps/uptime-kuma/stack.hcl) declares
app-template 4.4.0 plus its overlay in `monitoring`. It uses `homelab` because
its retained local PV and StorageClass need cluster-scoped resources. The
targeted apply lane validates the project, monitoring secret-store permission,
healthy prerequisites, NFS class and schedulable `acer`, then applies the
generated SSM owner password before Application registration.

The route is `https://uptime-kuma.stinkyboi.com` on private Traefik `websecure`,
with native Kuma authentication. The owning
[route file](../../clusters/homelab/apps/traefik/route-config/routes.yaml) and private DNS
declarations govern browser access; older Octelium-default instructions do not
add an Octelium Service requirement to these routes. This adds no public or
Funnel endpoint. Image publication uses the fixed `uptime-kuma` Harbor scope
before consumer delivery.

The [runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/uptime-kuma/README.md) describes catalog
coverage, stable native reconciliation, retained storage and fenced restore
verification. Source declarations and local tests are not deployment evidence:
exact-revision private login, three observations per active monitor, failure/
recovery, repeated reconciliation and actual backup/restore remain live acceptance.

When retiring an app, retain its Kuma catalog entry and stable monitor records.
Set lifecycle `retired`, record the reason, and retain owning source with
`<!-- uptime-kuma-retired: app-id -->` matching the app ID. Exclusively retired
monitors become `enabled: false`; keep reciprocal ownership links so native
reconciliation pauses them without deleting history. Shared monitors with active
owners remain enabled, and every active app must retain meaningful enabled
coverage. The catalog validator checks this transition, including historical IDs
whose original stack has been removed. See the runbook's retirement procedure
and run `python3 scripts/ci/uptime-kuma-check.py` before normal GitOps delivery.
