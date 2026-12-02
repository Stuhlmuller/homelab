---
type: workload
title: "Workload Inventory"
description: "Application namespaces, GitOps paths, dependencies, state contracts and runtime readiness boundaries."
tags: [workloads, argocd, inventory]
sources:
  - id: openwiki-source-e82cbcffb5df1a3ee146efb1
    resource: repo://.cordium/runner-pool.json
  - id: openwiki-source-a1af3dbae268cb4278427934
    resource: repo://.github/workflows/harbor-native-chainguard-receipt.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-02c6601e3ee1ac6a7a26e042
    resource: repo://.github/workflows/openclaw-enterprise-operations.yml
  - id: openwiki-source-cd4f78e3208dc4d64a31699a
    resource: repo://builds/openclaw-enterprise/build-operator.sh
  - id: openwiki-source-53c124f58f39a2d917f17aaa
    resource: repo://clusters/homelab/apps/cert-manager/values-v1.20.3.yaml
  - id: openwiki-source-d9e93037542f56be8db8a431
    resource: repo://clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json
  - id: openwiki-source-89de10646bdbebfd3e1ed075
    resource: repo://clusters/homelab/apps/cordium/kustomization.yaml
  - id: openwiki-source-812216982d0b6a887bf09651
    resource: repo://clusters/homelab/apps/cordium/networkpolicy.yaml
  - id: openwiki-source-efd15335758af38c6e6af9ab
    resource: repo://clusters/homelab/apps/deluge/daemon-status.py
  - id: openwiki-source-653e94c230cb8a02b742f512
    resource: repo://clusters/homelab/apps/deluge/values.yaml
  - id: openwiki-source-58caddf8069d72479935ea1e
    resource: repo://clusters/homelab/apps/fleet/FREE-ENTRA.md
  - id: openwiki-source-3f6d0b26d6634f9dca554267
    resource: repo://clusters/homelab/apps/harbor/networkpolicy.yaml
  - id: openwiki-source-0f74d31324e8c8db68700f72
    resource: repo://clusters/homelab/apps/istio/upgrade-1.28.10.json
  - id: openwiki-source-18a0bbca47813e2e084aa71b
    resource: repo://clusters/homelab/apps/kiali/networkpolicy.yaml
  - id: openwiki-source-448cbe27130e9e3c4e8b10b3
    resource: repo://clusters/homelab/apps/kiali/values.yaml
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-bd06d6b0499111fbfe3b1e84
    resource: repo://clusters/homelab/apps/litellm/values.yaml
  - id: openwiki-source-bb71538b4bc75dd401bfc1ec
    resource: repo://clusters/homelab/apps/mastodon/backup-cronjob.yaml
  - id: openwiki-source-9909d58412f1a989bfab76c4
    resource: repo://clusters/homelab/apps/mastodon/bootstrap-job.yaml
  - id: openwiki-source-76c52b92a6019fb5db7199cb
    resource: repo://clusters/homelab/apps/mastodon/launch.rb
  - id: openwiki-source-dbeb78c2adb5040b8afe8540
    resource: repo://clusters/homelab/apps/mastodon/migration.yaml
  - id: openwiki-source-a953c7d60cd7a8fdea7b14bd
    resource: repo://clusters/homelab/apps/mastodon/networkpolicy.yaml
  - id: openwiki-source-4301bd0984ddefae9a3aa9e4
    resource: repo://clusters/homelab/apps/mastodon/storage.yaml
  - id: openwiki-source-f63af960991dc66477879fc8
    resource: repo://clusters/homelab/apps/mastodon/virtualservice.yaml
  - id: openwiki-source-b7405e9378d7ba0db53f8842
    resource: repo://clusters/homelab/apps/mastodon/workloads.yaml
  - id: openwiki-source-5eb041b69ecfffa36cf7ffbb
    resource: repo://clusters/homelab/apps/n8n/values.yaml
  - id: openwiki-source-06c51d450592da5906a7761d
    resource: repo://clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json
  - id: openwiki-source-eb9ba8868bbd263b0cd40e71
    resource: repo://clusters/homelab/apps/octelium-public/configmap.yaml
  - id: openwiki-source-92921fc2790f07b9b1a48bd3
    resource: repo://clusters/homelab/apps/octelium-public/networkpolicy.yaml
  - id: openwiki-source-f8f5d3b6cb788d6762c27993
    resource: repo://clusters/homelab/apps/octelium/generated-networkpolicies.json
  - id: openwiki-source-3cae87753a0e502a1e05c1f3
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/backup.sh
  - id: openwiki-source-584942349e9deaf323c58e09
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/externalsecret.yaml
  - id: openwiki-source-4aa900d84e01409d13d834a6
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/postgres.yaml
  - id: openwiki-source-4b551d11e16fb851a8676ce2
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/journal.yaml
  - id: openwiki-source-95b2d1c1392bd0daaa43df0e
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/networkpolicy.yaml
  - id: openwiki-source-0937bc5dca6b0bf79ccdb46a
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/rbac.yaml
  - id: openwiki-source-8918085c21c3a103803f7fbe
    resource: repo://clusters/homelab/apps/openclaw-enterprise/profile-input.json
  - id: openwiki-source-500c19e4044fe1088cd60c0d
    resource: repo://clusters/homelab/apps/openclaw-enterprise/values.yaml
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-69fb134c80ee4cb4ba2ed124
    resource: repo://clusters/homelab/apps/renovate/local-cache-pvc.yaml
  - id: openwiki-source-19486243ca5f1efdd808adf2
    resource: repo://clusters/homelab/apps/tailscale/values.yaml
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://clusters/homelab/apps/traefik/CUTOVER.md
  - id: openwiki-source-ac4e5166b14da067a9c57d03
    resource: repo://clusters/homelab/apps/traefik/networkpolicy.yaml
  - id: openwiki-source-e26a7307e86732ce7e6a34b6
    resource: repo://clusters/homelab/apps/traefik/routes.yaml
  - id: openwiki-source-cc574ebd8a3bf817cd4a4c4b
    resource: repo://clusters/homelab/apps/traefik/values.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-45967fd30b5845212c1a62be
    resource: repo://clusters/homelab/platform/image-policy/binding.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-cb44bee82f523806d88ae83a
    resource: repo://docs/argocd-app-onboarding.md
  - id: openwiki-source-e2bba4610c00d9825733d678
    resource: repo://docs/argocd-image-updater.md
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://docs/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://docs/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://docs/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://docs/harbor-image-mirroring.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://docs/openclaw-enterprise-rollout.md
  - id: openwiki-source-8a1a5b8d575c44deffc46d40
    resource: repo://docs/rollback-argocd-apps.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://docs/runtime-isolation.md
  - id: openwiki-source-e28ba5ce754d150bdc5cef65
    resource: repo://IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl
  - id: openwiki-source-b43e765897483cf6058c4a30
    resource: repo://IaC/homelab/us-west-2/apps/cert-manager/stack.hcl
  - id: openwiki-source-448b545e6f61d70638ce3d37
    resource: repo://IaC/homelab/us-west-2/apps/istio/stack.hcl
  - id: openwiki-source-81eb22463f7e995fa8bd3b58
    resource: repo://IaC/homelab/us-west-2/apps/mastodon/stack.hcl
  - id: openwiki-source-249f8996a9ec8263ee227cf0
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise-foundation/stack.hcl
  - id: openwiki-source-1ce4e7c935caaec6b4eb2529
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise/stack.hcl
  - id: openwiki-source-9c3fe2e8035c7eb9d09bfd26
    resource: repo://IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl
  - id: openwiki-source-ac7dd9ed8e0f490e7d421265
    resource: repo://IaC/homelab/us-west-2/apps/platform-image-policy/stack.hcl
  - id: openwiki-source-02770c9a37752e2674097606
    resource: repo://IaC/homelab/us-west-2/apps/platform-image-policy/terragrunt.stack.hcl
  - id: openwiki-source-03cba9ca7ae035a0dcbbccef
    resource: repo://IaC/homelab/us-west-2/apps/platform-network-policy/stack.hcl
  - id: openwiki-source-7caf2808e7e765d8ee6ecc56
    resource: repo://IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl
  - id: openwiki-source-6e612a8a6f7d729d059f3093
    resource: repo://IaC/homelab/us-west-2/apps/traefik/stack.hcl
  - id: openwiki-source-54e352b5d1969695ce29dabe
    resource: repo://scripts/ci/network-policy-peers-test.py
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-d070446e78bc2444fe729dec
    resource: repo://scripts/ci/openclaw-enterprise-active-test.py
  - id: openwiki-source-8047752c8d0bc59d19d7605b
    resource: repo://scripts/ci/openclaw-enterprise-bind-installation-test.py
  - id: openwiki-source-d0de55404aabd71445d94e5a
    resource: repo://scripts/ci/openclaw-enterprise-download.py
  - id: openwiki-source-fc079e0e542f990a412aa90f
    resource: repo://scripts/ci/openclaw-enterprise-journal-operator-test.py
  - id: openwiki-source-0f5131d44d4433656e1f24db
    resource: repo://scripts/ci/openclaw-enterprise-operator-image-test.py
  - id: openwiki-source-38f54948f5bf90d0cb9bddb7
    resource: repo://scripts/ci/openclaw-enterprise-stage.sh
  - id: openwiki-source-d2206c7f78c1ec59c3551c13
    resource: repo://scripts/config/openclaw-enterprise.json
  - id: openwiki-source-6a90d887ebbab5a858408f90
    resource: repo://scripts/fleet-free-setup.py
  - id: openwiki-source-87efd56c37d4fbd91671cd82
    resource: repo://scripts/mastodon-public-dns.py
  - id: openwiki-source-79ade26d1f528d349dc08fed
    resource: repo://scripts/network-policy-canary-node.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-ba849f5dbd0942cee0b0087d
    resource: repo://scripts/network-policy-ownership.py
  - id: openwiki-source-7941d9a35910fdb69c63e9c1
    resource: repo://scripts/openclaw-enterprise-bind-installation.py
  - id: openwiki-source-2eea896f325c470e4979019b
    resource: repo://scripts/openclaw-enterprise.py
  - id: openwiki-source-aa83e90c74e65ee6187dbbb5
    resource: repo://specs/003-replace-openclaw-enterprise/research.md
  - id: openwiki-source-4f1f492ff2ee386585deee86
    resource: repo://specs/003-replace-openclaw-enterprise/tasks.md
  - id: openwiki-source-ec40e0ee801281b6064f8319
    resource: repo://specs/004-run-renovate-in-cluster/reliability-receipt.md
  - id: openwiki-source-a44b67b396abfe9ddff04314
    resource: repo://specs/004-run-renovate-in-cluster/tasks.md
generated: { by: "codex", at: "2026-10-30T03:21:04.974Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Workload Inventory

<!-- markdownlint-disable MD013 MD060 -->

This inventory summarizes the current application and platform ownership map.
Treat `docs/argocd-app-onboarding.md`, the `clusters/` tree, and Terragrunt
units as the source of truth when they disagree with this note.

Runtime secret contract: declared SSM parameters use AWS-managed `alias/aws/ssm`.
Secret/state recovery copies and encryption ownership are recorded in
[State Encryption](../operations/state-encryption.md).

LiteLLM's UI-key migration prepares a dedicated `litellm-postgres` StatefulSet
inside its existing `ai` Application, with a 20 GiB NFS claim and separate
admin/app SSM credentials. This prerequisite is not live key migration;
database readiness and native-auth cutover remain pending. See
[AI observability](../architecture/ai-observability.md).

LiteLLM's image pin selects the Linux amd64 child of an upstream OCI index
that Harbor 2.15.2 rejects because it repeats child descriptors. The exact
child passed the [protected scoped mirror receipt](../operations/harbor-oci.md#october-11-duplicate-index-failure)
before the consumer source changed. All four observed nodes were amd64 on
October 19; re-evaluate this pin before adding arm64 nodes. The revised catalog
later passed protected `all` publication and authenticated Harbor pulls in
[run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180).

## Import Note

The staged migration foundation adds private Traefik ingress and the Tailscale
operator API proxy while retaining existing Octelium/Cloudflare routes until
live cutover passes. The new route inventory keeps Fleet mesh-only, exposes only
n8n, Policy Bot, and staged Bulldozer callbacks through Funnel, and retains
Octelium for Cordium and control services. Existing per-app access notes below describe the retained
source path; they are not proof that cutover has happened. See
[the staged ingress runbook](../runbooks/tailnet-ingress.md).

Bulldozer is registered from `IaC/homelab/us-west-2/apps/bulldozer/stack.hcl`
into `automation` using `clusters/homelab/apps/bulldozer`. Its Deployment starts
at zero replicas while the dedicated GitHub App credentials and generated
webhook secret are delivered. It has no persistent volume. See the
[workload runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/bulldozer/README.md) for activation
and all-repository merge behavior.

## Platform And Support Applications

Fleet Free adds family device management in namespace `fleet`, registered by
`IaC/homelab/us-west-2/apps/fleet/argocd` from `clusters/homelab/apps/fleet`. It depends on
SSM, External Secrets, Istio and retained NFS; registration retains the legacy
`octelium-public` dependency until staged retirement. The declared
`fleet.stinkyboi.com` route is private Tailscale-to-Traefik ingress, uses Fleet
authentication and denies setup paths. Fleet has no public or Funnel route. MySQL, Redis and nightly MySQL backups use
retained NFS; the APNs/provider setup and a real enrolled device remain separate
acceptance gates. See the [Fleet runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md).

Fleet's [Free Entra setup](../../clusters/homelab/apps/fleet/FREE-ENTRA.md)
keeps console SAML separate from the retired Fleet-only Company Portal/Platform
SSO pilot. Fleet remains the Mac MDM. A repository operator script delivers
Mac and iPhone/iPad baselines with host-scoped commands; Entra owner conversion
is a separate reviewed identity operation, currently blocked by the federated
target domain, not a workload rollout. The
desired state retires the global **Family Mac security baseline** assignment;
Fleet Free 4.92.2 sends global Apple profiles to phones as well as Macs, and
[`TargetDeviceType=5` only rejects installation](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#mac-only-baseline-through-individual-installs).
[Label scoping requires Premium](https://fleetdm.com/guides/custom-os-settings#target-hosts-with-labels).
`mac-baseline --host-id` verifies an enrolled Mac and installs the new
`.security-baseline.host` identity. Install and verify it on existing Macs
before `mac-baseline-catalog --remove` deletes the old global entry; distinct
identities prevent delayed catalog removals from erasing the replacement.
The catalog action is removal-only and preserves other entries. New Macs need
explicit installation; the baseline has no automatic assignment or drift repair.
`mac-pilot` uses the new baseline with the existing Entra SSO profile.
`ios-baseline --host-id` targets only one Fleet MDM-connected `ios`/`ipados`
host and validates its Apple device identifier before delivering the stable
iPhone/iPad passcode profile:
non-simple six-character minimum, numeric passcodes allowed, five-minute idle
lock, and immediate reauthentication. It has no global catalog assignment or
automatic drift repair. `ProfileList` confirms delivery; `SecurityInfo` fields
report passcode state but do not prove every setting took effect. A physical
passcode/lock test remains required. [Validation Gates](../operations/validation-gates.md)
owns live evidence.
The console enterprise app permits only an individually assigned, precreated
administrator. No Fleet Premium, Intune enrollment, Conditional Access, or paid
Entra device-compliance integration is enabled. iOS uses MDM inventory/security
evidence; Fleet 4.92.2 SQL policies support macOS/Linux, not iOS.

Fleet's [WireGuard/AirVPN catalog](../../clusters/homelab/apps/fleet/WIREGUARD-AIRVPN.md)
adds official app downloads for Mac and iPhone/iPad, a Mac installation-reporting
policy, and private per-device VPN provisioning. Fleet Free cannot automatically
deploy the apps. Owner-supplied AirVPN exports remain outside git; the operator
delivers each VPN profile through an explicit-device MDM command, avoiding
global distribution of one client key. VPN acceptance awaits the configurations
and device connection tests.

| App                     | Kind                      | Namespace               | GitOps path                                   | Terragrunt path                              | Depends on                                                  |
| ----------------------- | ------------------------- | ----------------------- | --------------------------------------------- | -------------------------------------------- | ----------------------------------------------------------- |
| `traefik` | ingress foundation | `traefik` | `clusters/homelab/apps/traefik` | `IaC/homelab/us-west-2/apps/traefik/argocd` | cert-manager, istio, tailscale; operator policy before proxy registration |
| `tailnet-dns` | tailnet application resolver | `tailnet-dns` | `clusters/homelab/platform/tailnet-dns` | `IaC/homelab/us-west-2/apps/tailnet-dns/argocd` | tailscale, traefik, published pinned Harbor DNS image |
| `adguard` | private tailnet ad-blocking DNS; acceptance pending | `automation` | `clusters/homelab/apps/adguard` | `IaC/homelab/us-west-2/apps/adguard/argocd` | external-secrets, tailscale, traefik, tailnet-dns, platform-storage |
| `platform-dns`          | support                   | `kube-system`           | `clusters/homelab/platform/dns`               | `IaC/homelab/us-west-2/apps/platform-dns/argocd`          | Argo CD bootstrap                                           |
| `platform-multus`       | support                   | `kube-system`           | `clusters/homelab/platform/multus`            | `IaC/homelab/us-west-2/apps/platform-multus/argocd`       | Octelium data-plane prerequisites                           |
| `platform-cilium` | staged networking | `kube-system` | [Cilium chart values](../../clusters/homelab/platform/cilium/README.md) | [platform-cilium stack](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl) | platform-dns; automatic sync disabled |
| `platform-storage`      | support                   | cluster-scoped          | `clusters/homelab/platform/storage`           | `IaC/homelab/us-west-2/apps/platform-storage/argocd`      | QNAP NFS export                                             |
| `metrics-server`        | support                   | `kube-system`           | official `metrics-server` Helm chart          | `IaC/homelab/us-west-2/apps/metrics-server/argocd`        | Kubernetes API and node kubelets                            |
| `platform-crossplane`   | support                   | `crossplane-system`     | `clusters/homelab/platform/crossplane`        | `IaC/homelab/us-west-2/apps/platform-crossplane/argocd`   | Argo CD bootstrap                                           |
| `octelium-storage`      | support                   | `octelium-storage`      | `clusters/homelab/apps/octelium-storage`      | `IaC/homelab/us-west-2/apps/octelium-storage/argocd`      | external-secrets, platform-storage                          |
| `harbor`                | private OCI registry      | `harbor`                | `clusters/homelab/apps/harbor`                | `IaC/homelab/us-west-2/apps/harbor/argocd`                | external-secrets, cert-manager, Istio, storage, Prometheus  |
| `media-postgres`        | support                   | `media`                 | `clusters/homelab/apps/media-postgres`        | `IaC/homelab/us-west-2/apps/media-postgres/argocd`        | external-secrets, platform-storage for retained NFS backups |
| `n8n-postgres`          | support                   | `automation`            | `clusters/homelab/apps/n8n-postgres`          | `IaC/homelab/us-west-2/apps/n8n-postgres/argocd`          | external-secrets, platform-storage                          |

`platform-dns` forwards public lookups to the unfiltered Cloudflare resolvers
`1.1.1.1` and `1.0.0.1`. This keeps explicit stable upstreams without
sinkholing Prowlarr indexer domains through Cloudflare Family category filters.
Phase 2a rewrites in-cluster `octelium-api.stinkyboi.com` and
`harbor.stinkyboi.com` to `traefik-private.traefik.svc.cluster.local`, preserving
a Service route for internal callers before external DNS moves to mesh addresses.
It now declares all six CoreDNS resources and pins the running image content,
with a controlled rolling replacement. The Talos bootstrap handoff remains a
separate, gated step; see [CoreDNS GitOps Ownership](../operations/coredns-gitops-ownership.md).
Nine repository-owned DNS egress policies select its Pods on TCP/UDP 53;
source checks pass, but isolated-canary traffic qualification remains open.

`tailnet-dns` is a separate, stateless CoreDNS/k8s_gateway resolver for tailnet
clients; it does not replace `platform-dns` or Traefik. Its Tailscale
LoadBalancer exposes UDP/TCP 53 through the distinct `homelab-dns` proxy.
The resolver watches the approved `traefik-private` Service's hostname
annotation and published ingress IP; reviewed HTTPS routes must match those
names. The first handoff checks all 27 migration names, while later paired
route/annotation changes update DNS without a zone-record edit. Its two Pods
need no PVC, DNS database, backup, or application secret. Direct proxy
and DNS checks precede the owner tailnet nameserver setting; public address
records remain until separate client acceptance and guarded retirement.

`platform-crossplane` retains the Crossplane core `2.3.3` chart with both
controllers scaled to zero. The November 21 read-only check found two terminal
Pods and no live controller requests to reclaim. The chart configures no
providers, ProviderConfigs, Compositions, managed resources, or cloud
credentials.

For retirement [#842](https://github.com/Stuhlmuller/homelab/issues/842), run
`python3 -I scripts/crossplane-retirement-check.py` against the authenticated
direct homelab API immediately before preparing the chart-prune stage. The check
requires the exact 23 tracked chart identities, the pinned 21 core CRDs, zero
active workloads and volume claims, and only three unchanged initializer
objects. These are the default DeploymentRuntimeConfig, the empty package
Lock, and the default ManagedResourceActivationPolicy. The
pinned [Crossplane initializers](https://github.com/crossplane/crossplane/tree/v2.3.3/internal/initializer)
define those objects.

Stage only chart-owned resource pruning first, keeping the Application and
runtime-created CRDs in place. After verifying the pruned Argo tree and
namespace, review the exact initializer objects separately. The subsequent CRD
cleanup needs a new zero-instance check per CRD. Application state and
AppProject permissions have their own reviewed retirement.

`octelium-storage` keeps its PostgreSQL resource store and Redis AOF state on
retained NFS. A daily CronJob writes a verified 14-day PostgreSQL logical
archive to a separate retained NFS claim. The archive supports logical recovery, but it shares the QNAP failure domain and has not passed a
restore drill. The daily isolated PostgreSQL drill has a repository-owned
candidate excluded from live GitOps and suspended; activation and scheduled
success remain required. Redis still lacks an independent
backup.

`media-postgres` keeps recovery-aware 30-minute startup and runtime liveness
windows plus a 120-second termination grace period, but active data now uses a
retained local volume pinned to `acer`. Readiness and liveness execute a real
SQL query.
The active StatefulSet has no NFS mount. A nightly CronJob writes verified
14-day logical backups to the retained NFS claim; the sibling recovery overlay
fences writers before restore.

`n8n-postgres` recovered one replica after a fenced, completion-marked hook
removed its 2026-08-03 stale lock. The one-shot hook is removed; its explicit
retained claim, 30-minute startup and liveness windows, and 120-second shutdown
grace remain.
AFFiNE, n8n, Dispatcharr, and media PostgreSQL readiness and liveness checks
execute `SELECT 1`; `pg_isready` remains only as the recovery-aware startup
gate.

The retained Istio API gateway serves legacy Tunnel traffic during cutover.
Phase 2a removes the old DNS writer and restoration workflow, and n8n advertises
its Funnel webhook URL. The tunnel Deployment, native catalog, credentials and
CI transport remain until replacement client, callback and CI paths pass
[staged acceptance](../../clusters/homelab/apps/traefik/CUTOVER.md).

## Requested Applications

The `istio` entry still uses 1.27.3 chart sources and automated self-heal.
Its [1.28.10 candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/istio/README.md) is
disabled and outside Argo. It pins the replacement chart repository and
archive hashes without changing the running mesh. The declared active 1.27.3
sources and chart inventories now use `https://blob.istio.io/istio-release/charts`
with unchanged versions and package hashes. Keep the old GCS AppProject entry
for rollback until the scoped Terragrunt apply and live Argo source checks
pass. The [offline gate](../operations/validation-gates.md#istio-ambient-recovery)
checks those source declarations; it does not prove rollout.

| App                    | Namespace          | GitOps path                                     | Terragrunt path                             | State                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Depends on                                                                                                          |
| ---------------------- | ------------------ | ----------------------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `affine`               | `affine`           | `clusters/homelab/apps/affine`                  | `IaC/homelab/us-west-2/apps/affine/argocd`               | One replica each for AFFiNE, PostgreSQL, and Redis; PVCs retained; AFFiNE `0.27.0` with the canary namespace for new read/write workspace MCP credentials; PostgreSQL 16 with pgvector, an explicit 20 Gi retained claim, NFS-aware checkpoint/WAL tuning, a 30-minute probe recovery window, and 120-second shutdown grace; the 2026-07-20 fenced stale-lock recovery is complete and its one-shot hook has been removed; ephemeral Redis, with persistence disabled; former AOF claim retained, now unmounted; migration init container with `Recreate` ordering; 50 Gi blob storage; retained config; generated ECDSA signing key; disabled public signup; disabled Copilot/BYOK; and `https://affine.stinkyboi.com` through anonymous Octelium transport with AFFiNE-owned authentication for web and native clients                                                       | external-secrets, cert-manager, istio, octelium, octelium-public, platform-storage                                  |
| `home-assistant` | `home-assistant` | `clusters/homelab/apps/home-assistant` | `IaC/homelab/us-west-2/apps/home-assistant/argocd` | Home Assistant Container with operator port-forward access and retained local SQLite on zimaboard-0 | Harbor image publication |
| `immich` | `immich` | [Immich overlay and runbook](../../clusters/homelab/apps/immich/README.md) | `IaC/homelab/us-west-2/apps/immich/argocd` | Private media library with retained NFS assets and local VectorChord PostgreSQL | external-secrets, istio, platform-storage, traefik, tailnet-dns |
| `uptime-kuma` | `monitoring` | `clusters/homelab/apps/uptime-kuma` | `IaC/homelab/us-west-2/apps/uptime-kuma/argocd` | Declared private native-authenticated availability UI; retained local SQLite on acer and NFS archives; [coverage and acceptance](#uptime-kuma-availability-monitoring) remain distinct from rollout proof | external-secrets, cert-manager, istio, platform-storage, prometheus, traefik; generated SSM |
| `openwiki` | `openwiki` | `clusters/homelab/apps/openwiki` | `IaC/homelab/us-west-2/apps/openwiki/argocd` | Public read-only [wiki viewer](../operations/wiki-maintenance.md#public-viewer); generated content, no persistent state | octelium-public |
| `argocd-image-updater` | `argocd` | `clusters/homelab/apps/argocd-image-updater` | `IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl` | The upstream Helm chart runs one controller replica. The native ImageUpdater canary uses Argo CD write-back for a digest from Harbor. | none |
| `external-secrets`     | `external-secrets` | `clusters/homelab/apps/external-secrets`        | `IaC/homelab/us-west-2/apps/external-secrets/argocd`     | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | platform-dns                                                                                                        |
| `cert-manager`         | `cert-manager`     | `clusters/homelab/apps/cert-manager`            | `IaC/homelab/us-west-2/apps/cert-manager/argocd`         | cert-manager `v1.20.3`; controller, webhook, CA injector, ACME solver, and startup API check images digest-pinned; controller-managed certificates                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | external-secrets                                                                                                    |
| `istio`                | `istio-system`     | `clusters/homelab/apps/istio`                   | `IaC/homelab/us-west-2/apps/istio/argocd`                | controller state with homelab-sized `512Mi` Istiod and `256Mi`-per-node ztunnel memory requests; ambient CNI and ztunnel are IPv4-only to match the cluster Pod/Service CIDRs, and the CNI pod template carries an explicit config rollout annotation; also owns the dedicated `octelium-api-ingressgateway` release, SNI-tolerant TLS `Gateway`, and API-only `VirtualService` on NodePort `30443`; the API gateway receives browser HTTPS and native TCP Tunnel traffic                                                                                                                                                                                                                                                                                                                                                     | cert-manager                                                                                                        |
| `tailscale`            | `tailscale`        | `clusters/homelab/apps/tailscale`               | `IaC/homelab/us-west-2/apps/tailscale/argocd`            | temporary Talos/LAN/egress fallback; operator plus exit-node proxy fixed at `1.102.3`; no persistent application state                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | external-secrets                                                                                                    |
| `octelium-cluster`     | `istio-system`     | `clusters/homelab/apps/octelium-cluster`        | `IaC/homelab/us-west-2/apps/octelium-cluster/argocd`     | Istio front-proxy route for the self-hosted Octelium Cluster domain, portal, API hostnames, and direct Enterprise console hostname, plus an HTTP/2 upstream `DestinationRule` so Octelium CLI gRPC calls keep response trailers, and a scoped console login-return EnvoyFilter; the Octelium runtime namespace and workloads are installed by `scripts/octelium-cluster-bootstrap.sh` through `octops`, and the wrapper labels that namespace for privileged data-plane pods                                                                                                                                                                                                                                                                                                                                                  | istio, platform-multus, octelium-storage                                                                            |
| `octelium-public`      | `octelium-public`  | `clusters/homelab/apps/octelium-public`         | `IaC/homelab/us-west-2/apps/octelium-public/argocd`      | stateless Cloudflare Tunnel connector for public Octelium browser control-plane and portal routes, app clientless access, the Enterprise console, and the policy-bound clientless CI Kubernetes hostname `kubernetes-api-ci.stinkyboi.com`; reads `/homelab/octelium/cloudflare-tunnel-credentials-json` and forwards public app hostnames such as `grafana.stinkyboi.com` directly to the Octelium ingress dataplane; browser gRPC-Web uses the HTTPS API Tunnel route; native TLS gRPC uses the separate TCP-over-WebSocket Tunnel carrier                                                                                                                                                                                                                                                                                  | external-secrets, istio, octelium-cluster                                                                           |
| `octelium`             | `octelium-client`  | `clusters/homelab/apps/octelium`                | `IaC/homelab/us-west-2/apps/octelium/argocd`             | stateless TUN-mode Octelium client bridge pinned to Octelium dataplane nodes; private `kubernetes-api.homelab` Service for operator and restricted read-only Cordium Kubernetes access; public `*.stinkyboi.com` WEB Services with Octelium login except reviewed AFFiNE anonymous transport with application-owned authentication; Podinfo demo; SSM-backed client auth; Entra portal login; cutover gated by `scripts/octelium-e2e-check.sh`                                                                                                                                                                                                                                                                                                                                                                                | external-secrets, istio                                                                                             |
| `octelium-enterprise`  | `octelium`         | `clusters/homelab/apps/octelium-enterprise`     | `IaC/homelab/us-west-2/apps/octelium-enterprise/argocd`  | Argo CD-owned Kubernetes steady state for Enterprise package `octeliumee` `0.22.0` after `scripts/octelium-enterprise-package.sh` install or upgrade; owns package Deployments, Services, ConfigMaps, ServiceAccounts, and PVC declarations for `octelium-rscstore`, `octelium-logstore`, and `octelium-metricstore`; ignores only controller-normalized generated service-proxy image fields; while both native dataplane nodes are NotReady, also owns 25 bounded emergency Deployments on `acer` for the control paths, CI API, and 18 added public WEB Services; a dormant two-stage rscstore whole-PVC capture candidate uses the existing versioned application backup bucket and remains inactive until separate inspector and fence reviews; generated Secrets and license material stay outside git                                                                                                                                                                                | octelium-cluster, octelium-storage, platform-storage                                                                |
| `cordium`              | `octelium`         | `clusters/homelab/apps/cordium`                 | `IaC/homelab/us-west-2/apps/cordium/argocd`              | Cordium `0.12.7`; the parent converges prerequisites, then creates the `cordium-bootstrap` child at Sync wave 1. The child gets a fresh 15-minute operation budget with retries disabled. Its one-use privileged identity is created at PostSync wave -1; genesis is bounded to 12 minutes at wave 0; resourceName-scoped PostSync/SyncFail cleanup deletes that identity. Workspaces use the repo-owned `cordium` namespace, documented privileged Pod Security, disposable `cordium-local` storage on `zimaboard-1`, the Talos user-namespace patch, and a DaemonSet-managed sysctl. Browser access uses `cordium.stinkyboi.com` through the dedicated user; workspace subdomains use `*.cordium.stinkyboi.com`; agent automation uses the separate workload identity and credential-policy-restricted `ManagementService`. | external-secrets, octelium-cluster, octelium-enterprise, platform-storage                                           |
| `prometheus`           | `monitoring`       | `clusters/homelab/apps/prometheus`              | `IaC/homelab/us-west-2/apps/prometheus/argocd`           | persistent metrics, Alertmanager state, Argo CD scrape config, Alertmanager Discord/OpenClaw notification secrets, hourly unresolved-alert reminders, and explicit recovery revisions for hung operator and kube-state-metrics pods                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, platform-storage                                                                                  |
| `grafana`              | `monitoring`       | `clusters/homelab/apps/grafana`                 | `IaC/homelab/us-west-2/apps/grafana/argocd`              | persistent config; Homelab, Argo CD, GitHub PR, and aggregate Harbor-CVE security dashboards; platform and workload alerts with hourly reminders; Kubernetes, backup, node, and public GitHub API health monitoring                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, cert-manager, istio, prometheus, platform-storage                                                 |
| `kiali`                | `monitoring`       | `clusters/homelab/apps/kiali`                   | `IaC/homelab/us-west-2/apps/kiali/argocd`                | controller state only; operator retained to finalize deletion of the server                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | istio, prometheus, grafana                                                                                          |
| Homepage (`compass`) | `monitoring` | `clusters/homelab/apps/homepage` | `IaC/homelab/us-west-2/apps/compass/argocd` | Stateless dashboard with opt-in Kubernetes Ingress discovery and the existing Octelium launch hostname. | istio |
| `descheduler`          | `kube-system`      | `clusters/homelab/apps/descheduler/values.yaml` | `IaC/homelab/us-west-2/apps/descheduler/argocd`          | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | prometheus                                                                                                          |
| `deluge`               | `media`            | `clusters/homelab/apps/deluge`                  | `IaC/homelab/us-west-2/apps/deluge/argocd`               | active config on a retained local volume pinned to `zimaboard-0`, with nightly verified NFS archives; shared downloads on QNAP `/media`; SSM-backed WireGuard profile via `deluge-vpn`; guarded recovery for libtorrent session state, the torrent catalog, and already-complete target files; readiness gated by both Gluetun health and the Deluge Web listener on `8112`; direct authenticated RPC for startup, liveness and cached metrics, with 30-minute recovery windows; `127.0.0.1` Web-to-daemon host compatibility for Sonarr; Prometheus health for the Gluetun VPN and Deluge daemon                                                                                                                                                                                                                                                                                 | cert-manager, istio, platform-storage                                                                               |
| `dispatcharr`          | `media`            | `clusters/homelab/apps/dispatcharr`             | `IaC/homelab/us-west-2/apps/dispatcharr/argocd`          | One app and PostgreSQL replica; both PVCs retained; modular IPTV/EPG manager with ephemeral Redis; IPTV-org USA daily refresh, 1,451 manual channels, Auto Channel Sync off; Sports profile has 65 channels and placeholder XMLTV; NAS-only NodePort 31991 with app pinned to acer; a4d5dc78 Synced/Healthy October 7 UTC; QNAP exports, access restrictions and CBS Sports Golazo (1168) playback through Plex verified; alternate Golazo (889) returns upstream 403; Jellyfin remains deliberately stopped pending operator choice; actual event guide data and other-feed playback unverified; credentials stay outside git                                                                                                                                                                                                | external-secrets, cert-manager, istio, platform-storage                                                             |
| `prowlarr`             | `media`            | `clusters/homelab/apps/prowlarr`                | `IaC/homelab/us-west-2/apps/prowlarr/argocd`             | persistent config on `nfs-default`; indexer state in local `media-postgres`; single-tag Postgres config normalization; `/initialize.json` readiness and 30-minute NFS-aware startup and liveness windows                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | cert-manager, istio, media-postgres, platform-storage                                                               |
| `cleanuparr` | `media` | `clusters/homelab/apps/cleanuparr` | `IaC/homelab/us-west-2/apps/cleanuparr/argocd` | Dry-run Sonarr/Radarr/Deluge queue observation, private Tailscale/Traefik UI, retained local SQLite state and daily NFS backups; no media mounts or automatic deletion | platform-storage, radarr, sonarr, deluge |
| `maintainerr` | `media` | `clusters/homelab/apps/maintainerr` | `IaC/homelab/us-west-2/apps/maintainerr/argocd` | Media review with DO_NOTHING actions; private Tailscale/Traefik access, retained local SQLite state and daily NFS backup. Authorized tailnet ingress principals can administer the app; no separate application login. Plex authentication is completed privately in the UI; no rules are created without library selection. | platform-storage, radarr, sonarr |
| `media-backup` | `media` | `clusters/homelab/apps/media-backup` | `IaC/homelab/us-west-2/apps/media-backup/argocd` | Daily read-only QNAP library backups to a Terraform-owned S3 bucket; certificate federation through IAM Roles Anywhere, data-only Intelligent-Tiering, no automatic expiry or pruning. Full protection requires completed backup and restore evidence. | cert-manager, platform-storage, radarr, sonarr |
| `bazarr`               | `media`            | `clusters/homelab/apps/bazarr`                  | `IaC/homelab/us-west-2/apps/bazarr/argocd`               | English subtitles for existing and new Sonarr/Radarr items; retained local SQLite/config on `zimaboard-0`, retained NFS backup claim, and shared `/tv` and `/movies` libraries; human-authenticated Octelium WEB Service at `bazarr.stinkyboi.com`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | platform-storage, radarr, sonarr                                                                                    |
| `radarr`               | `media`            | `clusters/homelab/apps/radarr`                  | `IaC/homelab/us-west-2/apps/radarr/argocd`               | active config on a retained local volume on `zimaboard-0`; the app pod no longer mounts the old NFS claim, which remains for nightly verified archives and rollback; database state in local `media-postgres`; movies and downloads on QNAP `/media`; live cutover and first backup validated                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `sonarr`               | `media`            | `clusters/homelab/apps/sonarr`                  | `IaC/homelab/us-west-2/apps/sonarr/argocd`               | active config on a retained local volume on `zimaboard-0`; the app's Pod no longer mounts the old NFS claim, which remains for nightly verified archives and rollback; database state in local `media-postgres`; TV and downloads on QNAP `/media`; live cutover and first backup validated                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `kagent` | `kagent` | [kagent](../../docs/kagent.md) | `IaC/homelab/us-west-2/apps/kagent/argocd` | Port-forward-only assistant with namespace-scoped controller permissions, no cluster tools, and disposable PostgreSQL sessions | external-secrets, LiteLLM, Harbor |
| `litellm`              | `ai`               | `clusters/homelab/apps/litellm`                 | `IaC/homelab/us-west-2/apps/litellm/argocd`              | internal OpenAI-compatible gateway with `openrouter/free` for app keys and administrator-only Bedrock chat; the existing SSM `openai-api-key` is mounted only as its OpenRouter upstream credential, while OpenClaw, Multica, NOFX and n8n receive dedicated caller keys; guarded pre-auth admission exports trusted attribution to Langfuse                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | external-secrets, cert-manager, istio, platform-storage                                                             |
| `langfuse`             | `langfuse`         | `clusters/homelab/apps/langfuse`                | `IaC/homelab/us-west-2/apps/langfuse/argocd`             | operator UI for LiteLLM's trusted caller-attributed traces. Octelium-protected UI: `https://langfuse.stinkyboi.com`. Retained NFS PVCs: PostgreSQL `20Gi`, Valkey `8Gi`, ClickHouse `100Gi`; S3 raw events retain 30 days. No database operator/automatic logical backup; restore unverified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | aws-ssm-parameters, external-secrets, cert-manager, istio, platform-storage, langfuse-blob-storage; Octelium for UI |
| `multica`              | `ai`               | `clusters/homelab/apps/multica`                 | `IaC/homelab/us-west-2/apps/multica/argocd`              | Multica `v0.4.29` self-host chart with frontend, backend API/WebSocket server, dedicated pgvector PostgreSQL, generated JWT, database, and private fixed sign-in code secrets; development-mode authentication behind Octelium without email delivery; Postgres and uploads PVCs on `nfs-default`; UI at `https://multica.stinkyboi.com`; persistent OpenCode daemon on acer uses LiteLLM with its dedicated caller key, max one task.                                                                                                                                                                                                                                                                                                                                                                                        | external-secrets, cert-manager, istio, platform-storage                                                             |
| `openclaw` | `ai` | `clusters/homelab/apps/openclaw` | `IaC/homelab/us-west-2/apps/openclaw/argocd` | Legacy gateway and backup writer stopped by GitOps; node-local SQLite, NAS workspace, snapshots, and four PVC/PV identities retained. Post-shutdown inventory, off-NAS archive publication, and separate multi-root restore verification passed; compatible old-image boot remains pending. No Discord or LiteLLM state moves to Enterprise. | platform-storage, external-secrets (retained recovery only) |
| `n8n`                  | `automation`       | `clusters/homelab/apps/n8n`                     | `IaC/homelab/us-west-2/apps/n8n/argocd`                  | persistent workflows, credential metadata, users, and execution history in n8n-postgres; instance settings and file-backed runtime data on PVC; SSM key bootstraps fresh PVCs only; a dedicated LiteLLM token supplies an internal OpenAI credential override without serializing it in workflows; phase 2a advertises `https://n8n-webhook.tail67beb.ts.net` through path-limited Funnel; existing registrations move through the guarded callback helper after public readiness; authenticated self-API calls use the plain-HTTP in-cluster Service and are limited to the n8n workload identity; database-aware readiness and liveness recycle n8n when a PostgreSQL interruption leaves its connection pool stale; restricted runtime uses app UID/GID 1000, init UID/GID 65534, RuntimeDefault seccomp, no escalation or capabilities                                            | external-secrets, cert-manager, istio, platform-storage, n8n-postgres, litellm                                      |
| `nofx`                 | `nofx`             | `clusters/homelab/apps/nofx`                    | `IaC/homelab/us-west-2/apps/nofx/argocd`                 | trading app at `https://nofx.stinkyboi.com` via Octelium `homelab-human-web-access` plus a second NOFX-owned login; backend SQLite data, backtest runs, and logs on the retained `nofx-data` NFS claim; absolute binary runs from `/app/data` so relative writes preserve the read-only image root; private maintained derivative in `builds/nofx` with published, signed OKX US cash-spot images and per-agent ledger ownership (runtime acceptance pending), declared by digest from Harbor with `harbor-pull` references; rollout requires authenticated pulls, fresh Secret readiness, stopped traders, and inactive simulations; allocations require explicit operator amounts; generated JWT, data-encryption, and RSA transport-encryption keys from `/homelab/nofx/*` SSM parameters                                  | external-secrets, harbor, istio, octelium, octelium-public, platform-storage, litellm (after gateway image rollout) |
| `renovate` | `automation` | `clusters/homelab/apps/renovate` | `IaC/homelab/us-west-2/apps/renovate/stack.hcl` | Hourly UTC full-dry-run CronJob; [repository discovery](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/renovate/README.md#homelab-dependency-discovery) covers authored Helm pins, SHA-pinned Actions and reviewed Nix toolchain updates; protected App-key transfer and temporary writer-grant retirement verified, with the legacy Action sole writer; retained local cache on `acer` with advisory 20 Gi capacity, old NFS claim preserved, and [reviewed recovery](../architecture/storage-and-state.md#renovate-cache); [local reliability verification](../../specs/004-run-renovate-in-cluster/reliability-receipt.md) passed the October 30 02:00/03:00 scheduled runs, each covering nine repositories without errors or mutex markers; dedicated no-token ServiceAccount, and Pod-local Harbor alias to the registry-only Traefik listener; [T017](../../specs/004-run-renovate-in-cluster/tasks.md) accepted the 18:00 scheduled scan after the 17:00 mutex timeout; [T022](../../specs/004-run-renovate-in-cluster/tasks.md) records 19:00/20:00 same-key hits and the 21:00 `v0.0.2` refresh; [T045](../../specs/004-run-renovate-in-cluster/tasks.md) records the 17:00 failure, 03:00 missed-slot alert, and successful 04:00 recovery; [Harbor transport/version discovery](../operations/harbor-oci.md#renovate-docker-lookup-gap-2026-10-19-utc), T024/T042 cache-fault/NAS-capacity recovery, full parity, and writer cutover remain open | aws-ssm-parameters, external-secrets, platform-storage, traefik, istio, harbor |
| `policy-bot`           | `automation`       | `clusters/homelab/apps/policy-bot`              | `IaC/homelab/us-west-2/apps/policy-bot/argocd`           | stateless GitHub App policy evaluator; one replica after SSM placeholders are replaced; declares `https://policy-bot-hook.tail67beb.ts.net/api/github/hook` through Funnel; the fixed helper moves the App registration after preflight and requires fresh signed-delivery acceptance                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | external-secrets, cert-manager, istio                                                                               |

Merged [PR #1436](https://github.com/Stuhlmuller/homelab/pull/1436) declares a
protected `prepare-restore` stage for stopped legacy OpenClaw. Its first
[run `39942297939`](https://github.com/Stuhlmuller/homelab/actions/runs/39942297939)
failed in the broad public `verification` phase with only an incomplete,
unverified scratch archive. [Retry `39951803625`](https://github.com/Stuhlmuller/homelab/actions/runs/39951803625)
failed in fixed `verification-archive-download`; neither reached receipt
download or the restore worker. [Retry `39966041305`](https://github.com/Stuhlmuller/homelab/actions/runs/39966041305)
also failed in that broad archive-download phase before receipt or worker;
the source, reader or finalization boundary was not identifiable. Guarded
[`resume-restore` run `40050057926`](https://github.com/Stuhlmuller/homelab/actions/runs/40050057926)
later verified the cached archive and receipt and prepared a separate private
NAS scratch recovery tree. It has not booted the old image. T013 archive
verification passed; T014 compatible
recovery remains open, and the original claims stay retained and read-only.
The source-only transfer repair uses bounded exact-version S3 ranges, 8 MiB
SHA-256-checked reader slices, append rollback and full-digest promotion, with
fixed public source-range, reader-transfer and finalization subphases for each
download. The protected resume passed the copy stage, while boot remains
unproven. Private restore diagnostics stay outside this
wiki.

Kiali's [source-owned ingress policy](../../clusters/homelab/apps/kiali/networkpolicy.yaml)
uses a distinct name at Argo CD wave 0 before the wave-1
[Kiali CR](../../clusters/homelab/apps/kiali/values.yaml) disables the
operator-generated `monitoring/kiali` policy. It preserves the observed
unrestricted-source TCP 20001/9090 contract. The [October 19 read-only recheck](../../docs/evidence/openclaw-enterprise-policy-review.json)
found the operator policy absent and `kiali-server-ingress` present with the
same complete spec as both the former rule and source manifest. Octelium and
Prometheus traffic checks, broad-source review, and the enforcement canary
remain open in [Runtime Isolation](../runbooks/runtime-isolation.md).

The [Cordium Genesis expected-spec fixture](../../clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json)
binds three complete source-reviewed policy shapes at pinned `v0.12.7`. The
[Octelium Genesis expected-spec fixture](../../clusters/homelab/apps/octelium/generated-networkpolicies.json)
binds four more at pinned `v0.35.0`. The
[Octelium Enterprise expected-spec fixture](../../clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json)
binds the remaining ten. All 17 complete generated policy specs are source-bound.
These fixtures are read-only inventory inputs, not deployed
policies or verified generator-binary renders. `ws-main` and Octelium
`svc-upstream` hardcode public IPv4/IPv6 all-port egress without a configuration
input; additive NetworkPolicies cannot narrow those rules. Patch the generators
upstream or build reviewed forks, publish and pin corrected images, then verify
actual renders and isolated-canary traffic before enforcement.

The OpenClaw Enterprise replacement is staged in source with
`activationEnabled: false`; no Enterprise controller, gateway, database or
agent has been deployed. The source-declared, unsynced
[foundation](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise-foundation/README.md)
declares restricted `openclaw-system` and external `openclaw-agents` namespaces,
scoped tenant RoleBindings, eight retained `OnChange` secret projections,
a system ingress deny, retained PostgreSQL CA, private server certificate,
and a dormant PostgreSQL 18.6 StatefulSet with a 10Gi local claim template.
Its source-only backup candidate requires exactly one stopped-writer marker
object with a nonempty claim UID. No scheduled backup, live UID proof or writer
fence exists yet.
It declares no running PostgreSQL, local volumes, or Installation
workload. A separate dormant [stock-chart candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise/README.md)
adds reviewed Installation bytes, versioned immutable startup Secret contract,
local Helm values and lifecycle hooks. Separate Terragrunt Applications now
declare foundation and chart registration under a scoped AppProject with
automatic sync, pruning, self-heal and retries disabled. Neither has been
applied or synced. The candidate's
placeholder administrator email, missing placement labels, and unfinished
database/storage gates prevent activation. The
[protected operations workflow](../../.github/workflows/openclaw-enterprise-operations.yml)
offers fixed `full-sync`, `reconcile`, `stop`, `verification`, `restore` and
`acceptance` stages. Its pinned stage helper calls the full-sync helper, but the
committed `unselected` installation phase blocks sync before Kubernetes access.
The staged [journal operator bundle](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise-operator/README.md)
declares a separate retained 1Gi local claim, scoped proof RBAC, and private
network intent. It is not registered in active GitOps and has no static PV or
admitted node. `reconcile`, `stop`, and `verification` have an exact-main
one-shot Job dispatcher but the committed disabled operator gate stops before
Job creation; `restore` and `acceptance` remain separately blocked. A
clean-source [operator image recipe](../../builds/openclaw-enterprise/build-operator.sh)
and offline fixture are staged; protected
[run `40056484158`](https://github.com/Stuhlmuller/homelab/actions/runs/40056484158)
signed and fully pulled all four images from source `fda0d68`. The selected
operator digest and source SHA are pinned in the disabled declaration.
The source-only [reconciler](../../scripts/openclaw-enterprise.py) journals
one logical Namespace, native Configuration and stopped unauthenticated
Embedded Agent; no live Agent or operator Job exists. Its staged dispatcher
still needs a bound journal PV, placed node and private bootstrap file proof
before activation.
Its active and stop paths have offline fixtures for model-key isolation,
exact Agent grants, runtime credential/deployment readback, and idempotent
stop. With a reviewed native origin, the source-only path guards the
Configuration update from generation 1 to 2 and one second deployment; it
verifies both revisions and blocks uncertain reposts. Recovery fixtures keep
unknown stop intent and the separate legacy archive intact. Stop and stopped
verification also require an independent, unfiltered raw PodList with a
resource version and no continuation page or Pods in the dedicated tenant
Namespace; an empty Enterprise runtime alone cannot
clear a stop intent. The tenant Role grants only the required `pods/list` read.
Committed `activationEnabled: false` and the missing dedicated OpenRouter
key still block activation; these fixtures are not live acceptance.
An offline-tested [Installation ID binder](../../scripts/openclaw-enterprise-bind-installation.py)
exists in source. A fixed protected binding lane is declared, but hosted
runner delivery of the owner-controlled 0600 bootstrap key and live Secret
binding remain absent.
Separate staged Traefik and Octelium declarations provide an
authenticated `console.oce.stinkyboi.com` path and exact opaque Agent hosts
through the private OCE API; the old URL still targets the suspended legacy
Service. No Enterprise access has passed live acceptance. Its fresh agent will use a separate owner
OpenRouter key after the archive, mirror, platform, isolation, and
recovery gates pass. No dedicated canary node is available.
The [2026-10-20 13:07–13:15 UTC post-shutdown capacity recheck](../../docs/evidence/openclaw-enterprise-acceptance.md)
still blocks placement: the best worker has about 3,398 MiB unreserved versus
the initial 4,096 MiB Enterprise planning reservation if co-located, before
transient and host headroom, and 9.74 GB root-filesystem space free. Every worker's `/var` uses
eMMC and has less than 10.74 GB for a new 10 GiB local claim under the existing
`/var/lib` pattern; `acer` lacks the 2,304 MiB database-plus-gateway minimum.
Unrelated Pods remain on each worker, so an added `NoSchedule` taint would not
provide isolation.
The 2026-10-23 read-only recheck still finds only `acer` with disk for a new
10 GiB local claim, but it is 503 MiB below the 2,304 MiB minimum request.
The best worker has 9.00 GiB filesystem free, and clearing its 38
non-DaemonSet Pods would need about 3,342 MiB against 2,036 MiB unreserved
elsewhere. Crossplane's two live 256 MiB controllers conflict with the
source-declared zero replicas; reconciling them cannot create an isolated
canary or transient margin. T022 and T035 remain blocked.
The 08:18 UTC recheck on `main` `bcc08cb` found `acer` with 383.07 GiB
filesystem free but only about 1,802 MiB unreserved RAM. The 503 MiB gap is
only the declared database-plus-gateway floor. Co-locating the [initial
4,096 MiB planning reservation](../../specs/003-replace-openclaw-enterprise/research.md)
for API, worker, database, Envoy and gateway on `acer` would exceed its
unreserved requests by about 2,295 MiB before startup, backup or peak margin.
The [pinned Embedded driver](../../docs/evidence/openclaw-enterprise-acceptance.md)
instead schedules one 1,792 MiB Gateway Pod through `oce-role: agents` with
its own 10 GiB local state claim. The 768 MiB Harness request is for Dedicated
mode only. At 09:32 UTC on `main` `111b58f`, every worker still had less than
10 GiB filesystem free. Both the Gateway and database local claims therefore
need `acer` under the proposed storage pattern, but their 2,304 MiB request
exceeds its 1,802 MiB unreserved RAM by 502 MiB. Splitting API, worker and
the full Envoy planning allowance to `zimaboard-1` would leave only 122 MiB
against its observed memory margin before peaks. `zimaboard-2` has four
unrelated Pods,
including single-replica `Recreate` Langfuse PostgreSQL; moving them to clear a
policy canary would disrupt service and still lacks peak proof. No existing
node has an admitted Enterprise placement or isolated tainted canary.
The platform source declares dormant `platform-network-policy`,
`platform-network-policy-canary`, `platform-network-policy-cleanup`, and
`platform-envoy-gateway` Argo Applications. Automatic sync is disabled;
kube-router selects no node and the canary fixtures deploy nothing until
placement, publication, policy review, and live qualification pass. Envoy's
shared CRD source is ordered before the controller but no private route is
accepted yet. The network-policy cleanup Application stays unsynced until the
reviewed fixture and enforcer removal commits reach current `main`. A live
fixture namespace or lingering fixture workload blocks ownership capture,
approval, cleanup and release; private owner approval of the exact firewall
snapshot gates deletion of remaining rules. Capture through release require a
complete live canary-node Pod inventory matching reviewed system DaemonSet
identities plus the validated cleanup Pod while it runs. After cleanup Pod
deletion, release rechecks that only the reviewed system Pods remain before
removing the taint. An incomplete or changed inventory blocks release. A
restarted system DaemonSet Pod changes its UID; immutable placement cannot be
refreshed after firewall removal in this workflow, so operators must stop for
a separately reviewed recovery path. Inventory checks and firewall deletion
are not atomic; live activation remains blocked until isolated placement
excludes arrival of a taint-tolerating Pod during deletion or a reviewed
isolation path is added.

The 2026-10-10 cleanup removed the empty `grafana-alert-cleanup` source after
read-only checks confirmed its Application and retired monitoring objects were
absent. cert-manager continues using `values-v1.20.3.yaml`; its unused v1.19.2
values were removed, with recovery from the pre-upgrade Git revision documented
in [rollback](../../docs/rollback-argocd-apps.md#cert-manager-v1203).
State tombstones, active migration helpers, and rollback assets remain; see the
[cleanup validation record](../../docs/validation-runbook.md#current-validation-record).

LiteLLM's native-key cutover uses its dedicated PostgreSQL database, imports the
four existing service keys once, and removes the custom-auth bypass. Native API
listing and revocation passed; each caller's fresh Langfuse generation remains
a rollout gate;
see [AI observability](../architecture/ai-observability.md).

Langfuse web allows ten minutes for database migrations before liveness checks
begin. Its stateless Pod is pinned to Acer with a `1280Mi` request and unchanged
`2Gi` limit, freeing its former 2 GiB reservation on Cordium-eligible
`zimaboard-1`; worker and CPU budgets are unchanged.
Web, worker and Valkey return to one replica after the October 10 offline AOF
repair. A credential-free inspector was used for capture and approved promotion;
Argo pruned it in a separate revision before this writer restart. The separate 1Gi
`langfuse-migration-recovery` NFS claim preserves private recovery artifacts.
Pod readiness does not establish UI or telemetry acceptance; see
[AI observability](../architecture/ai-observability.md).

Multica PostgreSQL uses SQL-query readiness, 30-minute recovery windows, and
120-second shutdown grace on its retained NFS PVC. This is a probe hardening
change; storage migration and restore verification remain separate work.

Before shutdown, legacy OpenClaw's managed `gh` and Git HTTPS helper renewed homelab-scoped GitHub App
tokens from the existing mounted key, using temporary private CLI config files.
It also mounted a repository-managed assistant bundle using OpenRouter's
`openrouter/free` router: owner Discord
briefings, daytime health checks, bounded daily improvements, and preserved
personal memory. Interactive turns allow one hour; heartbeats and managed
jobs keep their separate shorter budgets. Its personal-assistant extension installs the pinned Google
CLI and enables the Calendar skill, with scoped Marketplace outreach and private
task/deal tracking. Google OAuth and a private Facebook browser/login remain
unconfigured; see [OpenClaw personal assistant](../operations/openclaw-personal-assistant.md).
Monitoring depended on Grafana: the legacy OpenClaw mesh identity
could reach the internal Grafana service, where its dedicated login authorized
datasource queries. No default Kubernetes context is provided.
See [OpenClaw](application-notes.md#openclaw).

Deluge's disabled Gluetun profiling contract uses a chart-owned ConfigMap and
two read-only files, with a loopback address and private bounded capture helper.
Activation requires renewed high CPU and a successful latest config backup.
It introduces no persistent data or external service. See
[Deluge CPU Audit — 2026-09-05](../operations/deluge-cpu-audit-2026-09-05.md) for the open diagnosis, live verification,
and required disable rollout.

## GitOps Project Boundary

Dispatcharr, OpenClaw, Policy Bot, and Prowlarr use the namespace-limited
`homelab-workloads` AppProject. Their rendered sources need no cluster-scoped
resources. Other applications remain in `homelab` because they own or manage a
namespace, need other cluster-scoped resources, or belong to a later bounded
migration. `n8n-postgres` stays there while its managed namespace metadata
reconciles the cluster-scoped `automation` Namespace.

## Worker Resource Contracts

- Prometheus, Grafana, Prometheus Operator, kube-state-metrics, and config
  reloaders declare memory requests from the retained September 2026 usage
  sample. See [Monitoring Resource Requests](../operations/monitoring-resource-requests.md) for sizing,
  scheduling headroom, and the remaining failover-capacity deficit.
- OpenClaw requests `1` CPU and `2Gi` memory for the app and caps it at
  `1500m` and `4Gi`; its init containers have matching CPU limits, and required
  affinity keeps the workload off Octelium dataplane nodes.
- Deluge, its Gluetun and helper sidecars, Prowlarr, Radarr, and Sonarr all have
  explicit CPU and memory requests and limits derived from the 2026-08-26
  seven-day Prometheus sample. Deluge port reconciliation is low-frequency and
  its metrics endpoint serves a one-minute cache instead of spawning console
  commands per scrape.
- Keep the measured values and the post-rollout remeasurement rule in
  [Zimaboard-0 Resource Envelope](application-notes.md#zimaboard-0-resource-envelope).

## Mesh Policy Summary

Istio ambient is committed for the `affine`, `ai`, `automation`, and `monitoring`
namespaces. The source of truth is `docs/runtime-isolation.md` plus the
`authorizationpolicy.yaml` files in the affected app overlays.

- `affine` uses namespace default-deny, gateway-only server access, and
  service-account-only database/cache access.
- `ai` uses a namespace default-deny policy and explicit inbound allows for the
  Istio gateway path used by Octelium service proxies to LiteLLM, Multica, and
  OpenClaw, the Octelium connector principal reserved for future served
  upstreams, Alertmanager to reach OpenClaw `/hooks/agent`, and OpenClaw to
  reach LiteLLM.
- `automation` currently restricts `n8n` workload access to the Istio gateway,
  the Octelium client bridge, and n8n's own service account for authenticated
  self-API calls; the reviewed public n8n and Policy Bot callback hosts forward
  through the `octelium-public` tunnel into that gateway instead of directly
  to the workloads. `n8n-postgres` has a NetworkPolicy that documents n8n-only
  database access, but the current flannel CNI does not enforce NetworkPolicy
  yet. The namespace is not default-denied because callback traffic and
  database source-identity validation still need live validation after rollout.
- `monitoring` restricts Grafana, Prometheus, Alertmanager, and
  kube-state-metrics by service account. Homepage allows the Istio gateway,
  Traefik and the Octelium connector. Homepage reads opted-in Kubernetes
  Ingresses. Its configuration lists the Istio and Traefik file-provider apps
  so Argo CD can finish syncing without load-balancer status for catalog
  links. The Prometheus operator
  remains unselected until its webhook/control-plane paths are modeled.
- The `octelium-client` pod template is explicitly ambient-enrolled so future
  connector-served upstreams have a stable workload principal when they call
  protected `ai`, `automation`, and `monitoring` services. The e2e gate requires
  each active connector pod to report
  `ambient.istio.io/redirection=enabled`.
- `media` stays out of ambient while Deluge Gluetun/WireGuard and the media app
  ingress model need a repo-owned waypoint or equivalent policy design.

Phase 2a adds intended Traefik peers for Cordium genesis and cluster-config
bootstrap traffic on port 8443, with matching bootstrap egress declarations.
Flannel still does not enforce these NetworkPolicies. Require native API
acceptance after the CoreDNS rewrite; manifest presence is not connectivity proof.
The source-only T018 pass narrows Cloudflared egress to routed Istio gateway and
Octelium dataplane Pods, Harbor metrics ingress to Prometheus Pods, and Harbor
nginx and Mastodon ingress to labeled gateway Pods. Harbor nginx retains labeled
Traefik and same-namespace bootstrap peers. Mastodon also declares ambient
HBONE TCP/15008. Enforcement awaits endpoint, probe, and traffic proof on an
isolated canary.
The retained connector also has an explicit temporary Traefik authorization for
`cluster.local/ns/octelium-client/sa/octelium-client` only on port 8443, with an
intended peer matching its namespace and both pod labels. Retire this allowance
with the connector after acceptance.

The Traefik foundation adds `cluster.local/ns/traefik/sa/traefik` to the
application ingress allows above. Its namespace joins ambient; the private TLS,
callback and registry listeners remain separate. NetworkPolicy entries declare
intended peers but Flannel does not enforce them. No application PVC, database
or enrollment identity changes as part of this ingress foundation. The Tailscale
operator's authenticated API proxy and scoped CI RBAC are prepared before
workflow transport changes; see [identity ownership](../architecture/secrets-and-identity.md#tailscale-provider-foundation).

## Update Checklist

When a workload changes, update this note for:

- Namespace or path moves.
- New or removed dependencies.
- New ingress host or exposure type.
- New ExternalSecret or SSM parameter contract.
- Persistent storage, backup, restore, or rollback behavior changes.

The stopped legacy OpenClaw kept its UID-private identity coordinator on a shared Pod-local
16 MiB volume because the NAS reports anonymous ownership. Persistent identity,
configuration, sessions, and backups remain on NFS. Its single-replica
`Recreate` strategy and same-Pod writer restriction are required; see
[Storage And State](../architecture/storage-and-state.md).

### Cordium CI execution contract

The optional `cordium-check.yml` workflow uses a dedicated OIDC workload user
and `.cordium/workspace.yaml` to execute repository checks remotely. Workspace
data is disposable node-local state. Cluster limits allow four stored and one
active workspace per user, including interactive users. Live execution and
negative-policy acceptance remain pending; see [Cordium CI](../../docs/cordium-ci.md).

The Actions runner pool and controller are staged separately. The pool remains
disabled, no controller Deployment is registered, and no runner image has been
published for consumption. The proposed controller uses `cordium-runners`
credentials and per-Workspace UID isolation while verifying deletion of each
runner, Workspace, Pod, PVC, and NetworkPolicy after one job. Existing hosted
runner selectors remain in place until production enforcement, private image
pulls, canary modes, and cleanup pass. See the
[runner bootstrap](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/cordium-runner/README.md).

### OpenClaw runtime readiness

Bootstrap verifies the current offline backup, existing SQLite databases and
direct local mounts before configuration. Missing databases require a verified
restore. See [OpenClaw Runtime State](../operations/openclaw-runtime-state.md).

## Private OCI Packages

Harbor owns private `homelab` custom images and the public upstream-only
`mirror` project. Its in-cluster vulnerability collector exports aggregate
completed-scan critical-CVE counts per project for Grafana; it is read-only,
uses the existing file-mounted Harbor administrator credential, and emits no
artifact, digest, or CVE labels. The [Talos mirror rollout](../../docs/harbor-image-mirroring.md)
covers Helm/operator-generated workloads and system-image transport. Publish
and verify images before updating consumers. The Argo render check verifies
chart packages and workload image references. Its exact exceptions retain the
upstream images used by the registry bootstrap and recovery paths.
The [Argo image audit ledger](../../docs/harbor-argo-image-audit.md) records
current and historical Pod references separately for cutover verification.
The staged scoped rewrite handles newly created Octelium, monitoring and AI
Pods. The Octelium Enterprise Application also declares a suspended Job that can replace controller-owned service-proxy Pods
in sequence after its
server dry-run confirms admission rewrites the reviewed image. Live hook and
current-Pod acceptance remain pending.
New builds use a local signing Job and the cert-manager-owned
`harbor-image-signing` Secret; see the rollout status below.
Its database uses retained local storage on `acer`; registry blobs and logical
backups use retained NFS. See [Harbor Private OCI Registry](../operations/harbor-oci.md) for secret,
networking, publication and acceptance boundaries. Live readiness remains subject
to the evidence recorded there.
The staged native Chainguard receipt targets private Python and curl imports;
it neither publishes them nor moves consumers until protected receipt and
provenance gates pass.

The root Terragrunt stack declares a separate `platform-image-policy` Argo CD
Application. Its cluster-scoped admission policy starts with `Warn, Audit` for
Pod image references; it declares no storage or credentials. Live audit data
and any later `Deny` promotion require separate acceptance.

## Recovery inventory (HOME-2)

[Application recovery](../../docs/application-recovery.md) records per-workload durable
data, proposed loss/time budgets and remaining capture/secret gaps. Publication
adapters cover complete Octelium/media logical sets and fenced AFFiNE/Multica
DB/blob bundles, but only the existing Octelium/media jobs currently declare
automatic capture. The off-NAS publisher is a manual recovery tool.
No new recovery coverage is claimed for runtime OAuth/PAT state, Langfuse, Harbor,
n8n, NOFX or monitoring. Acceptance requires independent retrieval and isolated
application behavior, not only a checksum or successful backup Job.

## Mastodon

The [Mastodon stack](../../IaC/homelab/us-west-2/apps/mastodon/stack.hcl) registers namespace
`mastodon` from `clusters/homelab/apps/mastodon`, following `main`. Dependencies
are SSM, External Secrets, cert-manager, Istio, the retained public connector
and platform storage. This is prepared source, not evidence of a live server.
The instance and account domain are `mastodon.stinkyboi.com`; the private apex
portal is preserved. The owner bootstrap declares `rodman`, with the existing
repository owner email, and preserves an existing matching account.

```mermaid
flowchart TD
  Client[Tailnet Mastodon client] --> Traefik[Private Traefik]
  Traefik --> Gateway[Shared Istio gateway]
  Remote[Remote federation server] --> Edge[Cloudflare federation allowlist]
  Edge --> Gateway
  Gateway --> Web[Web on port 3000]
  Gateway --> Streaming[Streaming on port 4000]
  Web --> Database[Private PostgreSQL]
  Streaming --> Database
  Web --> Redis[Private Redis]
  Streaming --> Redis
  Worker[Sidekiq] --> Database
  Worker --> Redis
  Web --> Media[Retained NAS media]
  Worker --> Media
```

Private split DNS sends Mastodon clients through Traefik to the Istio HTTPS
gateway, which splits web and streaming traffic. Public transport admits only
federation/media paths and returns 404 for login, APIs and all other paths.
No Octelium Service or authentication is required for Mastodon clients.

PostgreSQL 18 uses a retained 3 GiB local claim on `zimaboard-1`; Redis uses a
separate retained 1 GiB local claim with AOF on the same worker. The backup Job
also uses that worker for its local database socket. These hostPath capacities
are not quotas. Media uses a retained 50 GiB NAS claim, while checked nightly database
dumps use a separate 30 GiB NAS claim with 14-day retention. NAS media and
backups share a failure domain; they are not independent disaster recovery.
Preserve the database, media and stable encryption/signing keys during rollback.

The [isolated verifier](../../clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml)
is declared at 03:35 America/Los_Angeles after the nightly backup window.
Kustomize copies its template into `mastodon-restore-verification-v2` for
immediate first verification. Both paths restore a checksum-verified dump into
disposable storage with a read-only backup mount and no production database
claim or credentials. This is declared automation, not a fresh live recovery
receipt. Its database checks do not establish media-file or stable-key recovery.

SSM generates internal credentials and the bootstrap-only owner password.
Google Workspace SMTP uses the protected fixed-slot injection workflow. Mounted
files, `OnChange` ExternalSecrets and subPath consumers require declared refresh
and runtime revisions after rotation. The launcher refuses SMTP placeholders.
A wave-0 local-socket hook provisions limited `mastodon_app`; PostgreSQL's
protected bootstrap administrator remains separate. Schema preparation precedes
owner bootstrap and application Deployments. Application containers use native
image UID/GID 991 with filesystem group 65534; datastores use UID/GID 65534.

The targeted Terragrunt saved-plan path checks upstream health, storage and
secret-store permissions before SSM declarations and registration. The separate
DNS workflow writes only the owned instance CNAME after Mastodon and the public
connector are Synced/Healthy at its reviewed revision. STRICT mTLS and
default-deny authorization/NetworkPolicy constrain the private backends.

See the [workload runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/mastodon/README.md),
[secret boundary](../architecture/secrets-and-identity.md#mastodon-credential-boundary),
[publication boundary](../operations/harbor-oci.md#mastodon-publication-boundary)
and [activation gates](../operations/validation-gates.md#mastodon-activation-gates).
Merge, actual rollout, loaded-library checks, owner login, SMTP receipt,
public website/media/streaming/federation and backup/isolated-restore acceptance
remain distinct milestones.

Web, Sidekiq, streaming and migration/owner Jobs select Acer for memory
headroom. Datastores and the local-socket backup Job remain on `zimaboard-1`.

## Uptime Kuma availability monitoring

The [Uptime Kuma overlay](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/uptime-kuma/README.md)
declares version 2.5.11 in `monitoring`, using pinned app-template 4.4.0 through
[its stack](../../IaC/homelab/us-west-2/apps/uptime-kuma/stack.hcl). Private
Traefik serves `uptime-kuma.stinkyboi.com` with native authentication; there is
no new public route. These are desired-state declarations, not a live rollout
receipt.

The [catalog](../../clusters/homelab/apps/uptime-kuma/monitors.json) classifies
62 source/live app entries and maps them to 55 app/service monitors. Active
entries require direct health or exact supporting workload signals; suspended,
staged, retired and configuration-only entries retain explicit evidence and
ownership. Prometheus predicates require actual readiness and fresh source
timestamps within two configured scrape periods. Authentication redirects,
missing data and zero desired replicas do not become healthy. Support signals
prove their stated workload condition, not an entire browser workflow.

Checks run every 60 seconds, reconciliation every 300 seconds and retention is
30 days. Stable ownership keys preserve IDs/history and leave unowned monitors
alone. Storage and recovery are documented in
[the state contract](../architecture/storage-and-state.md#uptime-kuma-state).
The protected apply lane supplies SSM before registration and checks existing
External Secrets, cert-manager, Istio, storage, Prometheus and Traefik.
[Validation](../operations/validation-gates.md#uptime-kuma-validation) separates
local executable proof from exact-revision live acceptance.


## AdGuard tailnet filtering
AdGuard requests 512 MiB of memory and can use up to 1 GiB. The request
reserves scheduler capacity for routine use, with extra room for filter
processing spikes that can interrupt DNS.

[AdGuard Home](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md) declares one
nonroot replica, a DNS-only `homelab-adguard` Tailscale proxy and private
`adguard.stinkyboi.com` administration through Traefik. Public upstreams are
Cloudflare malware resolvers; private `stinkyboi.com` queries use the existing
cluster-local tailnet resolver. MagicDNS and the existing split-DNS policy are
preserved. No automatic unfiltered fallback is configured. The authenticated Query Log holds at most 1,000 recent queries in memory with
full client IPs. Restart clears the query log, and file query logging
is disabled. Dashboard statistics use a one-day interval and are stored
alongside the filter cache on the retained 1 GiB NFS claim.

Source registration does not activate global tailnet DNS. After image publication,
GitOps rollout, verified peer identity and live direct/admin/recovery checks,
a separate reviewed change must use the observed proxy address. The guarded
saved-plan helper applies only that DNS policy change. Native macOS client checks
then verify normal resolver use; exit-node acceptance requires a selected,
supported exit node. The [targeted deployment](https://github.com/Stuhlmuller/homelab/actions/runs/44233104891)
succeeded. The owner reports passing Mac direct UDP/TCP/admin acceptance at
`a249d5a9f126349004f524087cc508a30697835d` and isolated replacement/restore
verification with a private receipt. The reviewed cutover source selects the
observed `100.79.255.15` proxy; actual saved-plan activation and normal-client
acceptance remain pending. Global DNS has not been switched. Explicit ExternalSecret remote-reference defaults prevent
admission defaulting from leaving Argo CD OutOfSync. Isolated recovery accepts
the direct API or the declared authenticated Tailscale operator proxy with TLS
verification enabled; it records and rechecks the selected endpoint. This does
not replace the owner Mac required for actual client acceptance.
[AdGuard acceptance](../../scripts/adguard-check.py) matches its current peer
to the Service-owned proxy using stable device ID, numeric NodeID, public key,
hostname, tag, published addresses, Pod ownership and online state. Missing,
inconsistent or changing identity observations fail closed. All direct DNS,
filtering and authenticated administration checks remain required.

AdGuard also has a Kuma workload-readiness monitor with exact Deployment metrics
and freshness checks. This does not prove DNS filtering or successful client
cutover; those remain separate acceptance checks.
