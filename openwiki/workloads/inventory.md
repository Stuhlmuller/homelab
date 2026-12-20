---
type: workload
title: "Workload Inventory"
description: "Application namespaces, GitOps paths, dependencies, state contracts and runtime readiness boundaries."
tags: [workloads, argocd, inventory]
sources:
  - id: openwiki-source-a1af3dbae268cb4278427934
    resource: repo://.github/workflows/harbor-native-chainguard-receipt.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-cd4f78e3208dc4d64a31699a
    resource: repo://builds/openclaw-enterprise/build-operator.sh
  - id: openwiki-source-53c124f58f39a2d917f17aaa
    resource: repo://clusters/homelab/apps/cert-manager/values-v1.20.3.yaml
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
  - id: openwiki-source-eb9ba8868bbd263b0cd40e71
    resource: repo://clusters/homelab/apps/octelium-public/configmap.yaml
  - id: openwiki-source-92921fc2790f07b9b1a48bd3
    resource: repo://clusters/homelab/apps/octelium-public/networkpolicy.yaml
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
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-cc574ebd8a3bf817cd4a4c4b
    resource: repo://clusters/homelab/apps/traefik/values.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-45967fd30b5845212c1a62be
    resource: repo://clusters/homelab/platform/image-policy/binding.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-cb44bee82f523806d88ae83a
    resource: repo://openwiki/guides/argocd-app-onboarding.md
  - id: openwiki-source-e2bba4610c00d9825733d678
    resource: repo://openwiki/guides/argocd-image-updater.md
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-d04edc1f961af1e5e8d6ef79
    resource: repo://openwiki/evidence/openclaw-enterprise-policy-review.json
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://openwiki/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://openwiki/guides/harbor-image-mirroring.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://openwiki/guides/openclaw-enterprise-rollout.md
  - id: openwiki-source-8a1a5b8d575c44deffc46d40
    resource: repo://openwiki/guides/rollback-argocd-apps.md
  - id: openwiki-source-556eb082b86343ef048df9f7
    resource: repo://openwiki/guides/runtime-isolation.md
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
    resource: repo://openwiki/exec-plans/active/renovate-in-cluster.md
generated: { by: "codex", at: "2026-10-30T03:21:04.974Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Workload Inventory

<!-- markdownlint-disable MD013 MD060 -->

This inventory summarizes the current application and platform ownership map.
Treat `openwiki/guides/argocd-app-onboarding.md`, the `clusters/` tree, and Terragrunt
units as the source of truth when they disagree with this note.

Runtime secret contract: declared SSM parameters use AWS-managed `alias/aws/ssm`.
Secret/state recovery copies and encryption ownership are recorded in
[State Encryption](../operations/state-encryption.md).

LiteLLM uses the dedicated `litellm-postgres` StatefulSet in namespace `ai`,
with a 20 GiB NFS claim and separate admin/app SSM credentials. Its database
uses a dedicated tokenless identity. The [database policies](../../clusters/homelab/apps/litellm/postgres-networkpolicy.yaml)
select the LiteLLM client identity for HBONE, require strict mTLS and authorize
only PostgreSQL on TCP 5432. They grant no egress. Exec probes run locally.
Verify Cilium enforcement separately while the cluster is in audit mode. The native
key cutover completed for the four original service identities. The declared
Kagent import and each caller's inference and trace acceptance have separate
rollout checks. See [AI observability](../architecture/ai-observability.md).

LiteLLM's image pin selects the Linux amd64 child of an upstream OCI index
that Harbor 2.15.2 rejects because it repeats child descriptors. The exact
child passed the [protected scoped mirror receipt](../operations/harbor-oci.md#october-11-duplicate-index-failure)
before the consumer source changed. All four observed nodes were amd64 on
October 19; re-evaluate this pin before adding arm64 nodes. The revised catalog
later passed protected `all` publication and authenticated Harbor pulls in
[run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180).

## Import Note

The Multica retirement removes its private DNS entry and Traefik router.
Check both the HTTPS root and WebSocket path against the private listener.
A DNS cache miss alone does not prove route removal. Keep shared gateways,
the wildcard certificate, archives and snapshots intact.

Private application ingress uses Tailscale and Traefik. The scoped public
Funnel callbacks and the shared `public-tunnel` Cloudflare connector have
separate route inventories. Protected GitHub Actions use GitHub OIDC to reach
Kubernetes through the dedicated authenticated Tailscale API ProxyGroup.
The [operator](../../clusters/homelab/apps/tailscale/values.yaml) pulls from
the Harbor Docker Hub cache and runs on the larger node pool to reserve
memory on the smallest worker for the Cilium agent and Envoy. A restart
temporarily pauses operator reconciliation. Verify the independent API proxy,
DNS, routes and existing proxy identities across the restart. The
Octelium cluster/API routes and Cordium runner were retired. For current
routes, access boundaries, and acceptance, see the
[Tailscale and Traefik ingress guide](../guides/networking-tailnet-ingress.md#route-inventory)
and [Kubernetes CI access](../guides/ci-cd.md#kubernetes-ci-access).

Bulldozer is registered from `IaC/homelab/us-west-2/apps/bulldozer/stack.hcl`
into `automation` using `clusters/homelab/apps/bulldozer`. Its Deployment starts
at zero replicas while the dedicated GitHub App credentials and generated
webhook secret are delivered. It has no persistent volume. The
[staged security overlay](../../clusters/homelab/apps/bulldozer-staged/kustomization.yaml)
adds its dedicated service account and Cilium and Istio policies.
See the
[workload runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/bulldozer/README.md) for activation
and all-repository merge behavior.

## Platform And Support Applications

The [AgentBox Kubernetes pilot](../guides/agentbox-pilot.md) and its
inference proxy stay at zero replicas during migration. Keep both local
claims. The foundation and provisioner require manual sync. Keep
`agentbox-pilot-b` closed. Both Pod templates use the normal Multus primary
with Cilium and namespace-level Istio ambient enrollment. The dedicated
Flannel attachment is reserved for rollback of the original pilot.
The Cilium policy requires enforcement before restart. It denies traffic across
the namespace, then grants DNS and dynamic public IPv4 TCP 443 only to
`agentbox-runtime`. The [inference proxy](../guides/agentbox-pilot.md#opencode-through-litellm)
adds one peer for that identity and accepts only LiteLLM chat completions.
The pilot stays operator-only. The four-node migration
remains gated on route, workspace and maintenance checks. Pod egress policy
does not control node-side containerd image pulls. Separate admission requires
the exact digest-pinned Harbor image, and a project-scoped credential supplies
its pull access; this does not establish node-level egress restriction.

Fleet Free adds family device management in namespace `fleet`, registered by
`IaC/homelab/us-west-2/apps/fleet/argocd` from `clusters/homelab/apps/fleet`. It depends on
SSM, External Secrets, Istio and retained NFS; registration retains the legacy
`octelium-public` Terragrunt dependency. Private `fleet.stinkyboi.com` access
uses Tailscale and Traefik. The `public-tunnel` connector separately declares
an Istio route for authenticated device check-in. Both paths deny setup and
neither uses Funnel. MySQL, Redis, and nightly MySQL backups use retained
NFS. Both backup Jobs require `6gi-plus` nodes and cross-namespace
[batch anti-affinity](../architecture/cluster-topology.md#workload-scheduling). APNs/provider setup and real device check-in remain
separate acceptance gates. See [Fleet ingress](../guides/networking-tailnet-ingress.md#fleet-and-future-public-routes)
and [Fleet storage and recovery](../architecture/storage-and-state.md#durable-storage).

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
| `platform-multus` | secondary network support | `kube-system` | `clusters/homelab/platform/multus` | `IaC/homelab/us-west-2/apps/platform-multus/argocd` | none declared |
| `platform-cilium` | staged networking | `kube-system` | [Cilium chart values](../../clusters/homelab/platform/cilium/README.md) | [platform-cilium stack](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl) | platform-dns; automatic sync disabled |
| `platform-storage`      | support                   | cluster-scoped          | `clusters/homelab/platform/storage`           | `IaC/homelab/us-west-2/apps/platform-storage/argocd`      | QNAP NFS export                                             |
| `metrics-server` | support | `kube-system` | official Helm chart and [Cilium policy](../../clusters/homelab/apps/metrics-server/networkpolicy.yaml) | `IaC/homelab/us-west-2/apps/metrics-server/argocd` | Kubernetes API and node kubelets |
| `platform-crossplane`   | support                   | `crossplane-system`     | `clusters/homelab/platform/crossplane`        | `IaC/homelab/us-west-2/apps/platform-crossplane/argocd`   | Argo CD bootstrap                                           |
| `harbor`                | private OCI registry      | `harbor`                | `clusters/homelab/apps/harbor`                | `IaC/homelab/us-west-2/apps/harbor/argocd`                | external-secrets, cert-manager, Istio, storage, Prometheus  |
| `media-postgres`        | support                   | `media`                 | `clusters/homelab/apps/media-postgres`        | `IaC/homelab/us-west-2/apps/media-postgres/argocd`        | external-secrets, platform-storage for retained NFS backups |
| `n8n-postgres`          | support                   | `automation`            | `clusters/homelab/apps/n8n-postgres`          | `IaC/homelab/us-west-2/apps/n8n-postgres/argocd`          | external-secrets, platform-storage                          |

The [Metrics Server application](../../IaC/homelab/us-west-2/apps/metrics-server/stack.hcl)
reconciles its Cilium policy when the Git source is registered. Stage that
registration during the Metrics Server maintenance step. The policy selects
its own service account and allows the API aggregator and node-local kubelet
probes to reach HTTPS on TCP 10250. It permits egress to the Kubernetes API on
TCP 6443 and to the four cluster kubelets on TCP 10250. Monitoring uses
kube-state-metrics for deployment health, so the policy admits no direct
Prometheus scrape. Confirm the control-plane tunnel identity, probe health,
node address and port coverage, and aggregated node and pod metrics before
moving on. If serving or collection regresses, revert the policy through GitOps
and confirm those same checks recover.

`platform-dns` forwards public lookups to the unfiltered Cloudflare resolvers
`1.1.1.1` and `1.0.0.1`. This keeps explicit stable upstreams without
sinkholing Prowlarr indexer domains through Cloudflare Family category filters.
Its current in-cluster rewrite sends only `harbor.stinkyboi.com` to
`traefik-private.traefik.svc.cluster.local`, keeping the private Service route
for internal registry clients. The former Octelium API rewrite was retired.
The application declares all six CoreDNS resources and pins the running image content,
with a controlled rolling replacement. The Talos bootstrap handoff remains a
separate, gated step; see [CoreDNS GitOps Ownership](../operations/coredns-gitops-ownership.md).
Nine repository-owned DNS egress policies select its Pods on TCP/UDP 53;
source checks pass, but isolated-canary traffic qualification remains open.

`tailnet-dns` is a separate, stateless CoreDNS/k8s_gateway resolver for tailnet
clients; it does not replace `platform-dns` or Traefik. Its Tailscale
LoadBalancer exposes UDP/TCP 53 through the distinct `homelab-dns` proxy.
The resolver watches the approved `traefik-private` Service's hostname
annotation and published ingress IP; reviewed HTTPS routes must match those
names. Paired route and annotation changes update private answers without
individual zone-record edits. The two resolver Pods need no PVC, DNS database,
backup, or application secret. Check the current declaration through the
[Tailnet DNS procedures](../guides/networking-tailnet-ingress.md#dns-model),
including UDP/TCP direct verification and the restricted nameserver used by
exit-node clients. The earlier fixed public-record retirement had a separate
inventory and acceptance.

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

The `octelium-storage` PostgreSQL and Redis workloads, backup CronJob and
isolated restore-drill candidate were retired. Any data and logical archives
retained on NFS are historical recovery sources that share the QNAP failure
domain. Verify a specific archive before relying on it. See
[retained Octelium archives](../guides/application-recovery.md#retained-octelium-archives)
for authorized historical access.

`media-postgres` keeps recovery-aware 30-minute startup and runtime liveness
windows plus a 120-second termination grace period, but active data now uses a
retained local volume pinned to `acer`. Readiness and liveness execute a real
SQL query.
The active StatefulSet has no NFS mount. A nightly CronJob writes verified
14-day logical backups to the retained NFS claim. The backup and daily restore
verifier use separate tokenless ServiceAccounts. The sibling recovery overlay
fences writers before restore.

`n8n-postgres` recovered one replica after a fenced, completion-marked hook
removed its 2026-08-03 stale lock. The one-shot hook is removed; its explicit
retained claim, 30-minute startup and liveness windows, and 120-second shutdown
grace remain.
AFFiNE, n8n, Dispatcharr, and media PostgreSQL readiness and liveness checks
execute `SELECT 1`; `pg_isready` remains only as the recovery-aware startup
gate.

The shared Istio ingress gateway still serves its declared application
VirtualServices, including the reviewed public origins forwarded by
`public-tunnel`. The dedicated `octelium-api-ingressgateway` release and API
VirtualService were removed. The [Octelium retirement record](../../clusters/homelab/apps/traefik/CUTOVER.md)
records the phased cutover and the associated acceptance boundaries.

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
| `affine`               | `affine`           | `clusters/homelab/apps/affine`                  | `IaC/homelab/us-west-2/apps/affine/argocd`               | One replica each for AFFiNE, PostgreSQL, and Redis; PVCs retained; AFFiNE `0.27.0` with the canary namespace for new read/write workspace MCP credentials; PostgreSQL 16 with pgvector, an explicit 20 Gi retained claim, NFS-aware checkpoint/WAL tuning, a 30-minute probe recovery window, and 120-second shutdown grace; the 2026-07-20 fenced stale-lock recovery is complete and its one-shot hook has been removed; ephemeral Redis, with persistence disabled; former AOF claim retained, now unmounted; migration init container with `Recreate` ordering; 50 Gi blob storage; retained config; generated ECDSA signing key; disabled public signup; disabled Copilot/BYOK; and `https://affine.stinkyboi.com` through private Tailscale and Traefik with AFFiNE-owned authentication for web and native clients                                                       | external-secrets, cert-manager, istio, platform-storage, `octelium-public` (retained Terragrunt dependency) |
| `home-assistant` | `home-assistant` | `clusters/homelab/apps/home-assistant` | `IaC/homelab/us-west-2/apps/home-assistant/argocd` | Home Assistant Container with operator port-forward access and retained local SQLite on zimaboard-0; native backup remains protected; source-only stopped `config.tar`/PVC-identity contract is available through `application-backup.py`, with isolated restore and rollback acceptance still required and no scheduled wiring | Harbor image publication |
| `immich` | `immich` | [Immich overlay and runbook](../../clusters/homelab/apps/immich/README.md) | `IaC/homelab/us-west-2/apps/immich/argocd` | [Cilium and strict ambient mTLS](../../clusters/homelab/apps/immich/access.yaml) limit server access to Traefik and health probes. Only the server and PostgreSQL backup can reach PostgreSQL. Valkey accepts only the server. Preserve the volatile Valkey queue through verified private capture, isolated restore and tested transfer. A retained 1Gi `qnap-nfs41-retain` Valkey claim remains unmounted; its Perl writer guard is offline-only and not in active Kustomize. Daily NFS RDB capture and isolated smoke-load are separately staged, disconnected and suspended; no offsite producer or recurring RPO is established. Keep the library and database claims. [Coordinate capacity pauses with monitoring](../../clusters/homelab/apps/immich/README.md#capacity-pause). | external-secrets, istio, platform-storage, traefik, tailnet-dns |
| `sure` | `sure` | [Sure overlay and runbook](../../clusters/homelab/apps/sure/README.md) | `IaC/homelab/us-west-2/apps/sure/argocd` | Rails and Sidekiq paused for worker maintenance. PostgreSQL, Redis and nightly backups remain active. PostgreSQL accepts only Sure and backup ServiceAccounts over Cilium HBONE, with STRICT mTLS and inner-port authorization. Backup egress is limited to CoreDNS and PostgreSQL HBONE. [Sure policies](../../clusters/homelab/apps/sure/access.yaml) isolate Redis and the paused application. Redis has no outbound grants. Only the Sure identity can connect to it over strict mTLS. Local database probes remain available. | external-secrets, istio, platform-storage, traefik, tailnet-dns |
| `uptime-kuma` | `monitoring` | `clusters/homelab/apps/uptime-kuma` | `IaC/homelab/us-west-2/apps/uptime-kuma/argocd` | Declared private native-authenticated availability UI; retained local SQLite on acer and NFS archives; [coverage and acceptance](#uptime-kuma-availability-monitoring) remain distinct from rollout proof | external-secrets, cert-manager, istio, platform-storage, prometheus, traefik; generated SSM |
| `bazel-cache` | `public-tunnel` | `clusters/homelab/apps/public-tunnel/bazel-cache/resources.yaml` | `IaC/homelab/us-west-2/apps/public-tunnel/argocd` | [Bazel HTTP cache](../guides/bazel-cache.md) with public reads, authenticated writes, 2 GiB of disposable storage, a dedicated tokenless ServiceAccount and strict mTLS from Cloudflared on inner TCP 8080 | Harbor image publication, External Secrets, Cloudflare Tunnel |
| `openwiki` | `openwiki` | `clusters/homelab/apps/openwiki` | `IaC/homelab/us-west-2/apps/openwiki/argocd` | Read-only [wiki viewer](../operations/wiki-maintenance.md#public-viewer) with strict mTLS from Cloudflared and unpublished public DNS; generated content, no persistent state | `octelium-public` (retained Terragrunt dependency) |
| `argocd-image-updater` | `argocd` | `clusters/homelab/apps/argocd-image-updater` | `IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl` | The upstream Helm chart runs one controller replica. The curl canary has its own kubelet reader. The controller has separate readers for three proxy projects and signed homelab releases. See [verification prerequisites](../guides/argocd-image-updater.md). | external-secrets |
| `image-updater-busybox-canary` | `automation` | `clusters/homelab/apps/image-updater-busybox-canary` | `IaC/homelab/us-west-2/apps/image-updater-busybox-canary/stack.hcl` | zero replicas and paused enrollment until Harbor publishes artifact A. [Staged security overlay](../runbooks/image-automation.md) | argocd-image-updater |
| `external-secrets`     | `external-secrets` | `clusters/homelab/apps/external-secrets`        | `IaC/homelab/us-west-2/apps/external-secrets/argocd`     | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | platform-dns                                                                                                        |
| `cert-manager`         | `cert-manager`     | `clusters/homelab/apps/cert-manager`            | `IaC/homelab/us-west-2/apps/cert-manager/argocd`         | cert-manager `v1.20.3`; controller, webhook, and CA injector use Harbor mirrors at their existing digests; ACME solver and startup API check remain upstream digest-pinned; controller-managed certificates                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | external-secrets                                                                                                    |
| `istio` | `istio-system` | `clusters/homelab/apps/istio` | `IaC/homelab/us-west-2/apps/istio/argocd` | Shared ingress gateway, IPv4-only ambient CNI and ztunnel, explicit CNI config rollout annotation, and homelab requests of `512Mi` for Istiod and `256Mi` per ztunnel Pod. Istiod alone softly prefers Acer, with [surge and rollback checks](../guides/runtime-isolation.md#istiod-placement-and-rollback) | cert-manager |
| `tailscale` | `tailscale` | `clusters/homelab/apps/tailscale` | `IaC/homelab/us-west-2/apps/tailscale/argocd` | Authenticated operator API proxy for scoped CI, application and DNS proxies, and exit-node/LAN routing. Operator and exit-node proxy use `1.102.3`; no persistent application state | external-secrets |
| `tailscale-ci-api-proxy` | `tailscale` | `clusters/homelab/apps/tailscale/ci-api-proxy` | `IaC/homelab/us-west-2/apps/tailscale-ci-api-proxy/argocd` | Authenticated Kubernetes API proxy. The chart renders nothing by default. Automated sync, pruning and retries stay disabled. Terraform omits runtime Helm parameters. Kuma checks the StatefulSet. Protected plan and apply checks verify endpoint access. | tailscale, prometheus |
| `octelium-public` | `octelium-public` | `clusters/homelab/apps/octelium-public` | `IaC/homelab/us-west-2/apps/octelium-public/argocd` | Retained Application with only the Namespace in its Kustomization. Former connector, API and client transport were retired. Remove the registration only after its remaining stack dependencies are migrated | external-secrets, istio |
| `public-tunnel` | `public-tunnel` | `clusters/homelab/apps/public-tunnel` | `IaC/homelab/us-west-2/apps/public-tunnel/argocd` | Shared `cloudflared` connector. Routes scoped Mastodon federation/media, Fleet device check-in, and retained n8n and Policy Bot callbacks through Istio. OpenWiki and Bazel cache use dedicated identities and strict ambient mTLS. The [ingress allowlist](../../clusters/homelab/apps/public-tunnel/configmap.yaml) ends in a 404 fallback | external-secrets, istio |
| `prometheus`           | `monitoring`       | `clusters/homelab/apps/prometheus`              | `IaC/homelab/us-west-2/apps/prometheus/argocd`           | persistent metrics, Alertmanager state, Argo CD scrape config, Alertmanager Discord/OpenClaw notification secrets, hourly unresolved-alert reminders, and explicit recovery revisions for hung operator and kube-state-metrics pods                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, platform-storage                                                                                  |
| `grafana`              | `monitoring`       | `clusters/homelab/apps/grafana`                 | `IaC/homelab/us-west-2/apps/grafana/argocd`              | persistent config; Homelab, Argo CD, GitHub PR, and aggregate Harbor-CVE security dashboards; platform and workload alerts with hourly reminders; Kubernetes, backup, node, and public GitHub API health monitoring                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, cert-manager, istio, prometheus, platform-storage                                                 |
| Homepage (`compass`) | `monitoring` | `clusters/homelab/apps/homepage` | `IaC/homelab/us-west-2/apps/compass/argocd` | Stateless dashboard with opt-in Kubernetes Ingress discovery at `compass.stinkyboi.com` through private Traefik. The chart pairs strict mTLS and gateway principals with Cilium rules for HBONE, probes, CoreDNS and the translated API endpoint. Uses the GHCR proxy project with a project-scoped pull Secret and native Image Updater digest write-back. | external-secrets, istio, traefik |
| `descheduler`          | `kube-system`      | `clusters/homelab/apps/descheduler/values.yaml` | `IaC/homelab/us-west-2/apps/descheduler/argocd`          | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | prometheus                                                                                                          |
| `deluge`               | `media`            | `clusters/homelab/apps/deluge`                  | `IaC/homelab/us-west-2/apps/deluge/argocd`               | active config on a retained local volume pinned to `zimaboard-0`, with nightly verified NFS archives; shared downloads on QNAP `/media`. The retained 5 GiB `deluge-config-nfs41` claim has no consumer; a separate retained 1 GiB NFSv4.1 scratch claim is reserved for an operator-run restore preview using the existing CronJob template and the helper's opt-in mount guard. The scheduled restore continues on NFSv3. The prior `deluge-config-qnap` target remains NFSv3. Backup, restore verification and directory setup each use a tokenless identity and a deny-all NetworkPolicy. SSM-backed WireGuard profile via `deluge-vpn`; guarded recovery for libtorrent session state, the torrent catalog, and already-complete target files; readiness gated by both Gluetun health and the Deluge Web listener on `8112`; direct authenticated RPC for startup, liveness and cached metrics, with 30-minute recovery windows; `127.0.0.1` Web-to-daemon host compatibility for Sonarr; Prometheus health for the Gluetun VPN and Deluge daemon                                                                                                  | cert-manager, istio, platform-storage                                                                               |
| `dispatcharr`          | `media`            | `clusters/homelab/apps/dispatcharr`             | `IaC/homelab/us-west-2/apps/dispatcharr/argocd`          | App Deployment paused at zero replicas for Acer capacity; one PostgreSQL replica and both PVCs retained; Kuma monitors PostgreSQL; restore the app replica and full workload monitor together; modular IPTV/EPG manager with ephemeral Redis; IPTV-org USA daily refresh, 1,451 manual channels, Auto Channel Sync off; Sports profile has 65 channels and placeholder XMLTV; NAS-only NodePort 31991 with app pinned to acer; a4d5dc78 Synced/Healthy October 7 UTC; QNAP exports, access restrictions and CBS Sports Golazo (1168) playback through Plex verified; alternate Golazo (889) returns upstream 403; Jellyfin remains deliberately stopped pending operator choice; actual event guide data and other-feed playback unverified; credentials stay outside git                                                                                                                                                                                                | external-secrets, cert-manager, istio, platform-storage                                                             |
| `prowlarr`             | `media`            | `clusters/homelab/apps/prowlarr`                | `IaC/homelab/us-west-2/apps/prowlarr/argocd`             | persistent config on `nfs-default`; indexer state in local `media-postgres`; single-tag Postgres config normalization; `/initialize.json` readiness and 30-minute NFS-aware startup and liveness windows                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | cert-manager, istio, media-postgres, platform-storage, [Prowlarr network policy](application-notes.md#prowlarr-network-policy) |
| `cleanuparr` | `media` | `clusters/homelab/apps/cleanuparr` | `IaC/homelab/us-west-2/apps/cleanuparr/argocd` | Dry-run Sonarr/Radarr/Deluge queue observation and private Tailscale/Traefik UI paused at zero replicas to free memory on `zimaboard-0` for [#2467](https://github.com/Stuhlmuller/homelab/issues/2467). Local SQLite and daily NFS backups at 05:22 Pacific are retained. The scheduled backup prunes archives older than 14 days. The PostSync backup leaves existing archives in place. Each backup uses a dedicated tokenless ServiceAccount and the shared deny-all network policy. To resume, restore one replica, re-add the HTTP reconciliation hook to Kustomize, and re-enable both Kuma monitors. Verify readiness, the dry-run integrations, and the next scheduled backup. | platform-storage, radarr, sonarr, deluge |
| `seerr` | `media` | [Seerr runbook](../runbooks/seerr.md) | `IaC/homelab/us-west-2/apps/seerr/argocd` | Media discovery and requests through private Tailscale HTTPS. Local SQLite on `zimaboard-0` and nightly settings and database backups on NFS. Image pulls use the private GHCR cache with an ExternalSecret. Plex setup requires owner authentication. Request delivery needs the corresponding Sonarr or Radarr service online and configured. | platform-storage, external-secrets, harbor, traefik, tailnet-dns |
| `maintainerr` | `media` | `clusters/homelab/apps/maintainerr` | `IaC/homelab/us-west-2/apps/maintainerr/argocd` | Paused at zero replicas for capacity on `zimaboard-0`. Local SQLite and backup claims, scheduled and initial backups, and Kuma monitor histories are retained. To resume, restore one replica, the `reconcile-job.yaml` Kustomize reference, and both Kuma monitors with the app lifecycle set to active. Verify readiness and the PostSync job. When active, Maintainerr provides media review with DO_NOTHING actions through private Tailscale/Traefik. Authorized ingress principals can administer the app. Authenticate Plex privately in the UI and select a library before creating rules. | platform-storage, radarr, sonarr |
| `bazarr` | `media` | `clusters/homelab/apps/bazarr` | `IaC/homelab/us-west-2/apps/bazarr/argocd` | Temporarily paused for worker capacity. Retained local SQLite/config on `zimaboard-0`, NFS backups, shared `/tv` and `/movies` libraries, and the private Traefik route. The PostSync hook keeps prior archives. The daily 04:45 Pacific backup prunes archives older than 14 days. Each uses its own tokenless service account and the shared backup network deny policy. To resume English subtitles for Sonarr/Radarr, restore one replica, restore `reconcile-job.yaml` to the Kustomization, and restore the active Kuma catalog entry and both monitors. Verify the HTTP ping, PostSync reconciliation, and the next scheduled backup. | platform-storage, radarr, sonarr |
| `radarr`               | `media`            | `clusters/homelab/apps/radarr`                  | `IaC/homelab/us-west-2/apps/radarr/argocd`               | Temporarily paused at zero replicas for worker capacity on `zimaboard-0` under [#2467](https://github.com/Stuhlmuller/homelab/issues/2467). Movie imports wait while Deluge continues existing downloads. Retains the `radarr-config-qnap` active config, nightly archives on the separate `radarr-config` claim, local recovery config, `media-postgres` databases and QNAP `/media`. The backup and directory Jobs each have a dedicated tokenless ServiceAccount and a workload-scoped NetworkPolicy with no ingress or egress allowances. To resume, restore one replica and the active Kuma catalog entry and both monitors. Verify Radarr readiness, the import queue and the next scheduled backup. [Config recovery](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery). | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `sonarr`               | `media`            | `clusters/homelab/apps/sonarr`                  | `IaC/homelab/us-west-2/apps/sonarr/argocd`               | Temporarily paused at zero replicas for worker capacity on `zimaboard-0` under [#2467](https://github.com/Stuhlmuller/homelab/issues/2467). TV imports wait while Deluge continues existing downloads. Retains the `sonarr-config-qnap` active config, nightly archives on the separate `sonarr-config` claim, local recovery config, `media-postgres` databases and QNAP `/media`. The backup and directory Jobs each have a dedicated tokenless ServiceAccount and a workload-scoped NetworkPolicy with no ingress or egress allowances. To resume, restore one replica and the active Kuma catalog entry and both monitors. Verify Sonarr readiness, the import queue and the next scheduled backup. [Config recovery](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery). | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `kagent` | `kagent` | [kagent](../guides/kagent.md) | `IaC/homelab/us-west-2/apps/kagent/argocd` | Private Tailscale UI, homelab assistant and unattended [PR conflict resolver](../../projects/kagent-pr-resolver/README.md) using Harbor mirrors, namespace-scoped controller preferring larger nodes, disposable PostgreSQL sessions and [operator recovery and inactive scheduled capture](../guides/kagent.md#inactive-scheduled-logical-capture) | external-secrets, LiteLLM, Harbor |
| `litellm`              | `ai`               | `clusters/homelab/apps/litellm`                 | `IaC/homelab/us-west-2/apps/litellm/argocd`              | internal OpenAI-compatible gateway with `openrouter/free` for app keys and administrator-only Bedrock chat; the SSM `openai-api-key` seeds the encrypted OpenRouter credential in native PostgreSQL once; requests read the database credential. Multica, NOFX, n8n and Kagent have separate inference-only caller identities, and the stopped legacy OpenClaw identity is retained. Trusted caller attribution uses native keys and Langfuse                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | external-secrets, cert-manager, istio, platform-storage                                                             |
| `langfuse`             | `langfuse`         | `clusters/homelab/apps/langfuse`                | `IaC/homelab/us-west-2/apps/langfuse/argocd`             | operator UI for LiteLLM's trusted caller-attributed traces. The UI at `https://langfuse.stinkyboi.com` uses private Traefik and app sign-in. Retained NFS PVCs: PostgreSQL `20Gi`, Valkey `8Gi`, ClickHouse `100Gi`; S3 raw events retain 30 days. No automatic logical backup. The October 25 protected checkpoint and isolated PostgreSQL restore passed. Whole-service recovery across PostgreSQL, ClickHouse, Valkey, raw objects and secrets remains unverified. [Recovery contract](../guides/application-recovery.md#inventory-and-recovery-contracts).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | aws-ssm-parameters, external-secrets, cert-manager, istio, platform-storage, langfuse-blob-storage, traefik |
| `openclaw` | `ai` | `clusters/homelab/apps/openclaw` | `IaC/homelab/us-west-2/apps/openclaw/argocd` | Legacy gateway and backup writer stopped by GitOps; node-local SQLite, NAS workspace, snapshots, and four PVC/PV identities retained. Post-shutdown inventory, off-NAS archive publication, and separate multi-root restore verification passed; compatible old-image boot remains pending. No Discord or LiteLLM state moves to Enterprise. | platform-storage, external-secrets (retained recovery only) |
| `n8n`                  | `automation`       | `clusters/homelab/apps/n8n`                     | `IaC/homelab/us-west-2/apps/n8n/argocd`                  | persistent workflows, credential metadata, users, and execution history in n8n-postgres; instance settings and file-backed runtime data on PVC; SSM key bootstraps fresh PVCs only; a dedicated LiteLLM token supplies an internal OpenAI credential override without serializing it in workflows; path-limited Funnel callbacks use `https://n8n-webhook.tail67beb.ts.net`; preserve existing registrations and keep the unsigned Emergency Bot path blocked pending its [signed replacement](../runbooks/tailnet-ingress.md#pending-n8n-signed-emergency-callback); authenticated self-API calls use the plain-HTTP in-cluster Service and are limited to the n8n workload identity; database-aware readiness and liveness recycle n8n when a PostgreSQL interruption leaves its connection pool stale; restricted runtime uses app UID/GID 1000, init UID/GID 65534, RuntimeDefault seccomp, no escalation or capabilities                                            | external-secrets, cert-manager, istio, platform-storage, n8n-postgres, litellm                                      |
| `nofx`                 | `nofx`             | `clusters/homelab/apps/nofx`                    | `IaC/homelab/us-west-2/apps/nofx/argocd`                 | source-declared temporary suspension for #2467: both Deployments are zero, a namespaced `pods: "0"` quota blocks replacements, and only NOFX monitors are paused with history retained; keeps `nofx-data`, configuration, private route, tokenless dedicated frontend identity, strict ambient mTLS, and port-scoped frontend/backend/Uptime Kuma grants; backend SQLite data, backtest runs, and logs on retained `nofx-data`; source-only stopped `data.tar`/PVC-identity contract is available through `application-backup.py`, but isolated restore and ledger/rollback acceptance remain required and no scheduled wiring exists; absolute binary runs from `/app/data` so relative writes preserve the read-only image root; private maintained derivative in `builds/nofx` with published, signed OKX US cash-spot images and per-agent ledger ownership (runtime acceptance pending), declared by digest from Harbor with `harbor-pull` references; rollout requires authenticated pulls, fresh Secret readiness, stopped traders, and inactive simulations; allocations require explicit operator amounts; generated JWT, data-encryption, and RSA transport-encryption keys from `/homelab/nofx/*` SSM parameters                                  | external-secrets, harbor, istio, traefik, platform-storage, litellm (after gateway image rollout) |
| `renovate` | `automation` | `clusters/homelab/apps/renovate` | `IaC/homelab/us-west-2/apps/renovate/stack.hcl` | Hourly full-dry-run CronJob with retained local cache. [Operate Renovate](../guides/renovate.md) · [Migration status](../exec-plans/active/renovate-in-cluster.md) | aws-ssm-parameters, external-secrets, platform-storage, traefik, istio, harbor |
| `policy-bot`           | `automation`       | `clusters/homelab/apps/policy-bot`              | `IaC/homelab/us-west-2/apps/policy-bot/argocd`           | stateless GitHub App policy evaluator under a dedicated tokenless ServiceAccount with STRICT ambient mTLS and Istio ingress limited to gateway/Traefik identities on TCP 8080; one replica after SSM placeholders are replaced; keeps the GitHub App webhook at `https://policy-bot-hook.tail67beb.ts.net/api/github/hook` through Funnel. Preserve the existing signing secret and delivery settings. Separately reviewed changes require a fresh naturally occurring [signed delivery](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | external-secrets, cert-manager, istio                                                                               |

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

The [Cordium Genesis expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json)
binds three complete source-reviewed policy shapes at pinned `v0.12.7`. The
[Octelium Genesis expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium/generated-networkpolicies.json)
binds four more at pinned `v0.35.0`. The
[Octelium Enterprise expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json)
binds the remaining ten. All 17 complete generated policy specs are source-bound.
These archived fixtures recorded source expectations, before any deployed
policy or generator-render verification. `ws-main` and Octelium `svc-upstream`
then hardcoded public IPv4/IPv6 all-port egress. Narrowing those additive rules
would have required revised generators and an isolated-canary qualification.
They do not describe current enforcement.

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
register the foundation and chart under a scoped AppProject with automatic
sync, pruning, self-heal and retries disabled. Both live Applications are
registered and unsynced, with no running Enterprise resources. The placeholder
administrator email, missing placement labels and unfinished database/storage
gates prevent activation. The former standalone operations workflow is retired;
a reviewed replacement protected sync path is still required.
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
The source-only [reconciler](../../projects/openclaw-enterprise/openclaw-enterprise.py) journals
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
The offline-tested [Installation ID binder](../../scripts/openclaw-enterprise-bind-installation.py)
remains in source. Its former hosted workflow is retired, and live binding
from the owner-controlled bootstrap credential remains unverified.
The staged private Traefik route forwards exact opaque Agent hosts to the
Enterprise API. The separate configured `console.oce.stinkyboi.com` auth URL
has no current console router or tailnet DNS declaration. The retired Octelium
declaration is historical. The legacy URL still targets the stopped service.
Enterprise access and activation remain pending. The new Agent requires a
separate owner OpenRouter key and the existing archive, mirror, platform,
isolation, and recovery gates. No dedicated canary node is available.
The [2026-10-20 13:07–13:15 UTC post-shutdown capacity recheck](../evidence/openclaw-enterprise-acceptance.md)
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
The [pinned Embedded driver](../evidence/openclaw-enterprise-acceptance.md)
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

The [CA injector](../../clusters/homelab/apps/cert-manager/values-v1.20.3.yaml)
pulls the same digest from Harbor. Its `100Mi` memory request includes room
above a measured `75Mi` peak over 24 hours. It prefers nodes labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` to leave room for Cilium on
`zimaboard-2`. Verify [placement and leadership](../guides/rollback-argocd-apps.md#ca-injector-placement)
before counting any capacity gain.

The [cert-manager policies](../../clusters/homelab/apps/cert-manager/networkpolicy.yaml)
deny both directions by default. All four service accounts can reach the
Kubernetes API, including the startup check. Only the controller uses CoreDNS
and HTTPS to the configured ACME directory and Cloudflare. Recursive-only
[DNS-01 self-checks](https://cert-manager.io/docs/configuration/acme/dns01/#setting-nameservers-for-dns01-self-check)
can take longer due to resolver caching. The admission webhook accepts API
traffic on TCP 10250 from the API entity and the control plane node identity.
The startup check and solver images use the Harbor mirror. Verify a successful
PostSync check, Ready issuers and certificate renewal after changes.

The 2026-10-10 cleanup removed the empty `grafana-alert-cleanup` source after
read-only checks confirmed its Application and retired monitoring objects were
absent. cert-manager continues using `values-v1.20.3.yaml`; its unused v1.19.2
values were removed, with recovery from the pre-upgrade Git revision documented
in [rollback](../guides/rollback-argocd-apps.md#cert-manager-v1203).
State tombstones, active migration helpers, and rollback assets remain; see the
[cleanup validation record](../guides/validation-runbook.md#current-validation-record).

The original LiteLLM native-key cutover imported four service keys into its
PostgreSQL database. Native API listing and revocation passed. Subsequent
caller rollouts still require fresh attributed Langfuse generations. See
[AI observability](../architecture/ai-observability.md).

Langfuse web allows ten minutes for database migrations before liveness checks
begin. Its stateless Pod is pinned to Acer with a `1280Mi` request and unchanged
`2Gi` limit, freeing its former 2 GiB reservation on Cordium-eligible
`zimaboard-1`; worker and CPU budgets are unchanged.
Web, worker and Valkey return to one replica after the October 10 offline AOF
repair. A credential-free inspector was used for capture and approved promotion;
Argo pruned it in a separate revision before this writer restart. The separate 1Gi
`langfuse-migration-recovery` NFS claim preserves private recovery artifacts.
Web and worker egress selects CoreDNS, the three datastores over HBONE
and the regional S3 bucket endpoint over HTTPS. The [DNS proxy rule](https://docs.cilium.io/en/stable/security/policy/layer3/)
lets CoreDNS answer service lookups and search suffixes. Only the configured
bucket name grants TCP 443 to its resolved IPs. Those IPs can be shared.
The AWS permission boundary still determines which objects can be read
or written. Check DNS proxy counters, FQDN cache entries and end-to-end
ingestion before enforcement.
Pod readiness does not establish UI or telemetry acceptance; see
[AI observability](../architecture/ai-observability.md).

[Multica](../guides/storage-nfs.md#multica-retirement) is retired. Keep its
historical monitoring disabled. Preserve archives and snapshots independently
from the former database, upload, workspace and runtime volumes.
The [recovery adapter](../guides/application-recovery.md) remains for
archive verification. The [pgvector update procedure](../guides/pgvector-pg17-update.md)
covers the remaining Langfuse consumer. Do not recreate retired workloads
to validate an upgrade.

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

Deluge's [staged active-active AirVPN profile](../guides/deluge-active-active-vpn.md)
keeps one Deluge daemon and uses two WireGuard gateways on separate workers.
A pod-local firewall blocks direct public egress, with connection-tracked
routing through healthy AirVPN paths. The existing Argo CD application
continues using Gluetun until canary verification and a cutover revision.

## GitOps Project Boundary

The [`homelab-workloads` AppProject](../../clusters/homelab/argocd/self-management/workloads-appproject.yaml)
limits destinations to `ai`, `automation` and `media` and excludes cluster-scoped
resources. Dispatcharr, OpenClaw, Policy Bot and Prowlarr are examples. Look up
the current declaration and live Application project before an apply. Apps that
need cluster-scoped resources use a project that grants them. For example,
`n8n-postgres` uses `homelab` because it manages the `automation` Namespace.

## Worker Resource Contracts

- Prometheus, Grafana, Prometheus Operator, kube-state-metrics, and config
  reloaders declare memory requests from the retained September 2026 usage
  sample. See [Monitoring Resource Requests](../operations/monitoring-resource-requests.md) for sizing,
  scheduling headroom, and the remaining failover-capacity deficit.
- The stopped legacy OpenClaw template requests `1` CPU and `2Gi` memory for
  the app, capped at `1500m` and `4Gi`. Its init containers have matching CPU
  limits. The retained affinity requires `zimaboard-1` and excludes nodes with
  the historical Octelium dataplane designation.
- Deluge, its Gluetun and helper sidecars, Prowlarr, Radarr, and Sonarr all have
  explicit CPU and memory requests and limits derived from the 2026-08-26
  seven-day Prometheus sample. Deluge port reconciliation is low-frequency and
  its metrics endpoint serves a one-minute cache instead of spawning console
  commands per scrape.
- Keep the measured values and the post-rollout remeasurement rule in
  [Zimaboard-0 Resource Envelope](application-notes.md#zimaboard-0-resource-envelope).

## Mesh Policy Summary

The [AFFiNE](../../clusters/homelab/apps/affine/cilium-networkpolicy.yaml)
and [Fleet](../../clusters/homelab/apps/fleet/cilium-networkpolicy.yaml)
server egress policies select each server and its migration container. They
allow CoreDNS and HBONE to each server's own database and Redis. AFFiNE uses
local blob storage and has Copilot disabled. Fleet also allows HTTPS to
`api.push.apple.com` for MDM pushes and `fleetdm.com` for APNs CSR signing.
Fleet's DNS proxy learns those FQDNs from CoreDNS answers.
[Server egress requirements](https://fleetdm.com/docs/deploy/reference-architectures#apple-mdm).

During the Cilium audit, verify cold-start datastore access, AFFiNE workspace
reads and writes, and a Fleet device command acknowledgement. Check Fleet's
DNS and HTTPS verdicts and separately verify the certificate renewal path
before enforcement.

Istio ambient is committed for the `affine`, `ai`, `automation`, and `monitoring`
namespaces. The source of truth is `openwiki/guides/runtime-isolation.md` plus the
`authorizationpolicy.yaml` files in the affected app overlays.

- `affine` uses namespace default-deny, allows Traefik and the shared Istio
  gateway to reach the server, and limits database/cache access to its own
  service account. The active browser and native route is private Traefik.
- `ai` uses a namespace default-deny policy and explicit inbound allows for the
  Istio gateway path to LiteLLM and OpenClaw, Alertmanager to reach
  OpenClaw `/hooks/agent`, and OpenClaw to reach LiteLLM.
- `automation` restricts `n8n` workload access to the Istio gateway, Traefik,
  and n8n's own service account for authenticated self-API calls. The retained
  Cloudflare n8n and Policy Bot callbacks use `public-tunnel` and the shared
  Istio gateway. The separately declared Funnel callbacks use Traefik's isolated
  listener. Policy Bot uses a dedicated tokenless ServiceAccount, STRICT
  ambient mTLS, and an Istio ALLOW rule for only the gateway and Traefik on TCP
  8080. `n8n-postgres` has a NetworkPolicy that documents n8n-only
  database access, but the current flannel CNI does not enforce NetworkPolicy
  yet. The namespace is not default-denied because callback traffic and
  database source-identity validation still need live validation after rollout.
- Kagent's alert adapter uses STRICT ambient mTLS and permits only the
  Alertmanager principal on TCP 8080. Its native policy declares Alertmanager
  HBONE and kubelet probe ingress, and egress to the Kagent controller over
  HBONE and to CoreDNS. See the [alert triage runbook](../guides/kagent.md#argo-cd-health-alert-triage).
- `monitoring` restricts Grafana, Prometheus, Alertmanager, and
  kube-state-metrics by service account.
  [Alertmanager](../../clusters/homelab/apps/prometheus/alertmanager-policy.yaml)
  runs as a singleton without peer gossip. Require strict ambient mTLS.
  Grafana can use TCP 9093. Prometheus also scrapes the reloader on TCP
  8080. The local reload request uses loopback. Outbound traffic is limited
  to CoreDNS, Discord HTTPS and the Kagent adapter over HBONE. Check both
  scrape targets and confirm a normal Discord delivery before enforcement.
  Revisit the peer rules before enabling clustering.
  [kube-state-metrics](../../clusters/homelab/apps/prometheus/kube-state-metrics-policy.yaml)
  requires strict ambient mTLS. Cilium permits the Prometheus identity on
  TCP 15008 and Istio limits the inner scrape to TCP 8080. The link-local
  probe source reaches TCP 8080 and 8081. Only the Kubernetes API needs
  outbound access. Verify the scrape and fresh node readiness metrics
  after a change. Homepage uses strict workload mTLS,
  permits the Istio gateway and Traefik principals on its application port,
  and restricts native network paths to the two gateway workloads on ambient
  HBONE, probes, CoreDNS, and the Kubernetes API. Homepage reads opted-in Kubernetes
  Ingresses. Its configuration lists the Istio and Traefik file-provider apps
  so Argo CD can finish syncing without load-balancer status for catalog
  links.
- The [Prometheus operator](../../clusters/homelab/apps/prometheus/operator-policy.yaml)
  serves admission and metrics on the same TLS listener. Only Prometheus
  may scrape through HBONE. The API server has no mesh principal, so
  retain native TLS on TCP 10250. Cilium limits direct traffic to the
  API server, control-plane tunnel and ambient health probes. This limit
  becomes effective once audit mode ends. The operator and certificate
  Jobs use separate identities and need only TCP 6443 to the API server.
  Check both hook Jobs, the HTTPS scrape and server dry runs with a valid
  and an invalid PromQL expression. A successful sync alone cannot prove
  admission ran because the webhook failure policy is Ignore.
- `kagent` requires strict ambient mTLS for its UI and PostgreSQL. Istio
  allows only the Traefik service account to reach the UI on TCP 8080 and
  only the controller service account to reach PostgreSQL on TCP 5432. The
  [workload NetworkPolicies](../../clusters/homelab/apps/kagent/network-policy.yaml)
  declare Traefik and controller HBONE paths, plus CoreDNS and kubelet probes
  for the UI. PostgreSQL has no workload-initiated egress. The
  [paused network policy staging](../guides/kagent.md#paused-network-policy-staging)
  keeps the [Argo registration](../../IaC/homelab/us-west-2/apps/kagent/stack.hcl)
  on manual sync while defining Cilium peers for the controller, both
  agents and the automation publisher. The assistant, resolver and original database use distinct
  ServiceAccounts with API token automount disabled. Kagent still projects
  a session token into generated agent Pods. CoreDNS includes the staged
  backup ServiceAccount. Keep capture suspended and the QNAP writer outside
  the active base.
- `media` stays out of ambient while Deluge Gluetun/WireGuard and the media app
  ingress model need a repo-owned waypoint or equivalent policy design.

The [connector policies](../../clusters/homelab/apps/public-tunnel/README.md#connector-and-cache-policy)
limit Cloudflare and DNS egress, retain the shared gateway over TLS and
allow HBONE to Bazel cache and OpenWiki. Each origin accepts only the
connector principal on TCP 8080. Neither origin initiates connections.
Harbor metrics ingress is scoped to Prometheus. Harbor nginx and Mastodon
retain declared Istio gateway peers, and Harbor nginx also declares Traefik
and same-namespace bootstrap peers. Mastodon declares ambient HBONE on
TCP/15008. Flannel does not enforce these NetworkPolicies. Require the existing
isolated canary and traffic checks before claiming packet-level enforcement.
The retired Cordium bootstrap peers and `octelium-client` bridge do not provide
current ingress.

Traefik uses the `cluster.local/ns/traefik/sa/traefik` principal in the
application ingress allows above. Its namespace joins ambient, and the private
TLS, callback and registry listeners remain separate. Protected Terragrunt
jobs enroll through distinct GitHub OIDC identities and reach Kubernetes
through the authenticated Tailscale operator API proxy with scoped RBAC.
See [Kubernetes CI access](../guides/ci-cd.md#kubernetes-ci-access).

## Update Checklist

When a workload changes, update this note for:

- Namespace or path moves.
- New or removed dependencies.
- New ingress host or exposure type.
- New ExternalSecret or SSM parameter contract.
- Persistent storage, backup, restore, or rollback behavior changes.

Legacy OpenClaw's gateway and backup writer remain stopped. Its retained NAS
claim holds configuration, workspace, archived transcripts and backups. Global
state, per-agent SQLite databases and native Codex state use the three retained
local claims on `zimaboard-1`. Its UID-private identity coordinator used a
shared Pod-local 16 MiB volume because the NAS reports anonymous ownership.
Preserve the single-writer and `Recreate` constraints for a reviewed recovery.
The retirement reader is temporarily held at zero replicas for Cilium
capacity; retain all five claims and the stopped writers. Follow the
[hold and resume checks](../operations/openclaw-runtime-state.md#temporary-retirement-reader-hold)
before running dependent archive or restore operations.
See [Storage And State](../architecture/storage-and-state.md#stateful-apps).

### Cordium CI execution contract

The remote Cordium CI workflows, runner build inputs, and `.cordium`
directory were retired. [Cordium CI](../guides/cordium-ci.md#rollback) records
the remaining native identity cleanup.

### OpenClaw runtime readiness

The compatible legacy boot rehearsal remains pending after the off-NAS archive
and verified private scratch copy passed. Keep the original claims fenced and
read-only. Before a separately approved rehearsal, verify archive provenance,
SQLite integrity and direct mount identity on isolated writable copies. The old
image must boot inside an enforced offline boundary. See
[OpenClaw Runtime State](../operations/openclaw-runtime-state.md) and the
[acceptance ledger](../evidence/openclaw-enterprise-acceptance.md).

## Private OCI Packages

Harbor owns private `homelab` custom images and the public upstream-only
`mirror` project. Core uses signed `stable` updates and automatic sync.
Native admission rejects a Core Deployment without an immutable image.
See [Core enrollment and recovery](../operations/harbor-oci.md#core-publication-and-retained-ecr-recovery).
Its in-cluster vulnerability collector exports aggregate
completed-scan critical-CVE counts per project for Grafana; it is read-only,
uses the existing file-mounted Harbor administrator credential, and emits no
artifact, digest, or CVE labels. Its dedicated tokenless ServiceAccount pulls
the pinned Python image through Harbor's Docker Hub proxy.
Prometheus also watches collector freshness, the five expected project metric
sets, persistent unscanned manifests, and Grafana rule-evaluation failures; see
the [scan observability notes](../operations/harbor-oci.md#scan-observability).
The [Talos mirror rollout](../guides/harbor-image-mirroring.md)
covers Helm/operator-generated workloads and system images; publication must
precede node cutover or new consumer versions.
New builds use a local signing Job and the cert-manager-owned
`harbor-image-signing` Secret; see the rollout status below.
Its active PostgreSQL, registry blobs and logical backups use
`harbor-postgres-qnap`, `harbor-registry` and `harbor-postgres-backup`, which
share the QNAP failure domain. The former `harbor-postgres-local` claim on
`acer` is retained. See [Harbor Private OCI Registry](../operations/harbor-oci.md)
for recovery, secret, networking, publication and acceptance boundaries.
The recurring PostgreSQL backup and scan-backfill jobs use the shared
exclusive-batch component and require `6gi-plus` nodes; their required
cross-namespace anti-affinity keeps them on separate hosts from other
participating batch jobs.
The staged native Chainguard receipt targets private Python and curl imports;
it neither publishes them nor moves consumers until protected receipt and
provenance gates pass.

The root Terragrunt stack declares a separate `platform-image-policy` Argo CD
Application. Its cluster-scoped admission policy starts with `Warn, Audit` for
Pod image references; it declares no storage or credentials. Live audit data
and any later `Deny` promotion require separate acceptance.

## Recovery inventory (HOME-2)

[Application recovery](../guides/application-recovery.md) records per-workload durable
data, proposed loss/time budgets and remaining capture/secret gaps. Publication
adapters cover media PostgreSQL logical sets and fenced AFFiNE and Multica
database and blob bundles. The media PostgreSQL job captures automatically.
The off-NAS publisher is a manual recovery tool. Retired Octelium workloads
have a separate [historical archive procedure](../guides/application-recovery.md#retained-octelium-archives).
Langfuse's October 25 isolated PostgreSQL restore covers that database only.
Whole-service Langfuse recovery and new coverage for runtime OAuth/PAT state,
Harbor, n8n, NOFX and monitoring remain outside this evidence. Acceptance
requires independent retrieval and isolated application behavior beyond a
checksum or successful backup Job.

## Crossplane standby

The [Crossplane stack](../../IaC/homelab/us-west-2/apps/platform-crossplane/stack.hcl)
owns the core chart in `crossplane-system`. Its core and RBAC manager replicas
are both set to zero. The chart retains its CRDs and RBAC in standby. Preserve
those resources when reconciling the Application.

Before adding packages, providers or compositions, review capacity and the
credential contract. Restore both controller replica counts in the owning
stack, then use the [protected Terragrunt apply](../guides/ci-cd.md#security-model)
with `argocd_app=platform-crossplane`. Verify the Application is
Synced/Healthy at the reviewed revision and both Deployments are Ready
before adding dependents. If Argo CD will own Crossplane-managed
resources, establish their tracking and health rules before rollout. To
return to standby, confirm no managed resources or packages still need
either controller, revert the replica settings through the same reviewed
path, and verify both are stopped with their CRDs and RBAC retained.

## Mastodon

The [Mastodon stack](../../IaC/homelab/us-west-2/apps/mastodon/stack.hcl)
registers namespace `mastodon` from `clusters/homelab/apps/mastodon`, following
`main`. The declared instance and account domain is
`mastodon.stinkyboi.com`. The owner bootstrap preserves an existing matching
account and the current instance domain.

The [client Deployments](../../clusters/homelab/apps/mastodon/workloads.yaml)
declare zero replicas for web, Sidekiq, and streaming. Keep the database
backup and isolated restore schedules active while the clients are paused.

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

The [Redis claims](../../clusters/homelab/apps/mastodon/storage.yaml)
reserve separate retained NFSv4.1 targets for data and isolated restore.
Only `mastodon-redis-local` is mounted by the writer. The isolated copy
replayed on all four nodes and recovered after a process crash. Keep the
1 GiB local claim until stale-writer fencing is proven after node loss.
Preserve the offline Redis archive and both targets. Keep the three clients
paused. See the [recovery checks](../guides/storage-nfs.md#mastodon-redis-recovery).

The [isolated verifier](../../clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml)
is declared at 03:35 America/Los_Angeles after the nightly backup window.
The dump and restore use separate tokenless accounts, `mastodon-dump` and
`mastodon-restore`. The dump, restore verification and database-role Job
use local Unix sockets. Keep their Pod networks closed.
Web, streaming and Sidekiq are scaled to zero during recovery. Resume them
through a reviewed replica change after recovery.

The [native policies](../../clusters/homelab/apps/mastodon/cilium-networkpolicy.yaml)
pair each workload label and tokenless ServiceAccount with its peer. The
shared Istio gateway reaches web and streaming over HBONE. Postgres and Redis
accept only the reviewed client and hook identities. Web and Sidekiq keep
public IPv4 TCP 80 and 443 for federation to independently hosted instances.
Only those two identities can use the configured SMTP hostname and port.

Verify the live manual sync hold before merging an identity change. The
Application registration enforces that hold after it reconciles. Preserve
the three zero-replica clients and confirm the retained claims and most
recent verified backup. Use selective sync without prune for the scopes
under review. Install the new ServiceAccounts and reconcile the CoreDNS
and gateway peer changes before admitting replacements. Confirm that the
old policy names now contain their empty rules. Wait for the active backup
and restore Jobs to finish, then reconcile Postgres and Redis one at a
time. Check Pod identity, local health, claim UIDs and the next scheduled
maintenance receipts. A full Application sync runs schema and owner hooks.
Use a separate reviewed maintenance window and verify Cilium verdicts and
Istio principals before resuming paused clients. On failure keep all clients
paused and restore the matching policy and account revision for the affected
workload. Do not reset the retained database or rerun a bootstrap hook to
repair a network failure.
Kustomize copies its template into `mastodon-restore-verification-v4` for
immediate first verification. Both verifiers select `batch-memory=6gi-plus`
and share the exclusive batch slot on each eligible node. They use the backup
Job's PostgreSQL digest from Harbor through the existing
[Talos mirror reader](../guides/harbor-image-mirroring.md#mirror-reader-prerequisite).
Verify a pull from each eligible node before rollout. Both paths restore a
checksum-verified dump into disposable storage with a read-only backup mount
and no production database claim or credentials. Verify media files and stable
keys separately from this database restore.

For an approved database rehearsal while all three clients are stopped and
Argo sync is idle and manual, the [paused restore
helper](../../scripts/mastodon-paused-restore.py) runs the reviewed verifier
as a separate Job with a read-only backup mount. It checks a clean checkout
of protected main, verifies the latest scheduled backup identity before and
after the restore, and leaves the Job receipt available for 24 hours. Keep
the clients paused until their desired state and live baseline are reconciled
through a reviewed change.

SSM generates internal credentials and the bootstrap-only owner password.
Google Workspace SMTP uses the protected fixed-slot injection workflow. Mounted
files, `OnChange` ExternalSecrets and subPath consumers require declared refresh
and runtime revisions after rotation. The launcher refuses SMTP placeholders.
A wave-0 local-socket hook provisions limited `mastodon_app`; PostgreSQL's
protected bootstrap administrator remains separate. Schema preparation precedes
owner bootstrap and application Deployments. Application containers use native
image UID/GID 991 with filesystem group 65534; datastores use UID/GID 65534.

The protected live plan checks the Mastodon Application baseline and recent
isolated database recovery before runtime changes can pass the required
Terragrunt Gate. Use the [activation
gates](../operations/validation-gates.md#mastodon-activation-gates) and
[publication boundary](../operations/harbor-oci.md#mastodon-publication-boundary)
for release and artifact evidence. Preserve the [secret
boundary](../architecture/secrets-and-identity.md#mastodon-credential-boundary).

The [current ingress contract](../guides/networking-tailnet-ingress.md#mastodon-declaration)
keeps the existing public CNAME and the path-limited federation/media rule
on the [shared connector](../../clusters/homelab/apps/public-tunnel/configmap.yaml).
Public route or DNS changes need their own reviewed procedure. The former
standalone DNS publication workflow was retired. Verify private owner login
and streaming, SMTP receipt, and external federation and media separately
from release and database recovery.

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
77 app entries and defines 73 monitors, with 54 enabled. Compass monitors the
`monitoring/homepage` Deployment. Argo CD Image Updater monitors the
`argocd/argocd-image-updater-controller` Deployment. Descheduler's former
Deployment monitor stays paused to preserve history. The
[half-hourly CronJob](../../clusters/homelab/apps/descheduler/README.md)
has a separate monitor that requires fresh schedule metrics, an unsuspended
CronJob and a successful run in the last hour. Zero evictions can be healthy.

Active entries require direct health or exact supporting workload signals.
Suspended, staged, retired and configuration-only entries retain explicit
evidence and ownership. Prometheus predicates require readiness and fresh
source timestamps within two configured scrape periods. Authentication
redirects, missing data and zero desired replicas fail health checks. Workload
signals cover the stated workload condition. Browser workflows require
separate checks.

The dedicated Tailscale CI API proxy has its own readiness monitor for
`StatefulSet/tailscale/homelab-ci-api`. The operator Deployment monitor remains
separate. Missing metrics before the StatefulSet exists intentionally report
unhealthy. Kuma checks desired, ready and updated counts.
Protected plan and apply identities must separately prove authenticated API
access, scoped identity and the plan-denial/apply-authorization boundaries
before the endpoint is used.

Checks run every 60 seconds, reconciliation every 300 seconds and retention is
30 days. Stable ownership keys preserve IDs/history and leave unowned monitors
alone. Storage and recovery are documented in
[the state contract](../architecture/storage-and-state.md#uptime-kuma-state).
The daily backup runs at 04:42 Pacific on its Acer-local source PVC and uses
the shared exclusive-batch placement rule; scheduling delay can still miss a
snapshot, so the documented RPO includes that delay.
The protected apply lane supplies SSM before registration and checks existing
External Secrets, cert-manager, Istio, storage, Prometheus and Traefik.
[Validation](../operations/validation-gates.md#uptime-kuma-validation) separates
local executable proof from exact-revision live acceptance.

## AdGuard tailnet filtering
AdGuard requests 512 MiB of memory and can use up to 1 GiB. The request
reserves scheduler capacity for routine use, with extra room for filter
processing spikes that can interrupt DNS.

[AdGuard Home](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md) declares one
nonroot replica, two DNS-only Tailscale proxies and private
`adguard.stinkyboi.com` administration through Traefik. Public upstreams are
Cloudflare malware resolvers; private `stinkyboi.com` queries use the existing
cluster-local tailnet resolver. MagicDNS and the existing split-DNS policy are
preserved. No automatic unfiltered fallback is configured. The authenticated Query Log holds at most 1,000 recent queries in memory with
full client IPs. Restart clears the query log, and file query logging
is disabled. Dashboard statistics use a one-day interval and are stored
alongside the filter cache on the retained 1 GiB NFS claim.

The [DNS policy](../../IaC/terragrunt-catalog/modules/tailscale-access/main.tf)
pairs `homelab-adguard` and `homelab-adguard-secondary` for global filtering.
The restricted private zone uses its own pair of gateway proxies. Both
AdGuard proxies share one backend and work volume. Run the
[membership checks](../guides/networking-tailnet-ingress.md#changing-dns-proxy-membership)
before moving a proxy. Device membership, live DNS policy, normal macOS
resolution and selected-exit-node behavior need separate evidence.

Explicit ExternalSecret remote-reference defaults prevent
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
