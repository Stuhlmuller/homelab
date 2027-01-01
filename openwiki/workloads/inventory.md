---
type: workload
title: "Workload Inventory"
description: "Application namespaces, GitOps paths, dependencies, state contracts and runtime readiness boundaries."
tags: [workloads, argocd, inventory]
sources:
  - id: openwiki-source-f6d90292074ee837d918e89e
    resource: repo://clusters/homelab/apps/argocd-image-updater/values.yaml
  - id: openwiki-source-c4a0484fbefd67f0d553ab5a
    resource: repo://clusters/homelab/apps/dawarich/route.yaml
  - id: openwiki-source-07d7714a3f126f0d67b53320
    resource: repo://clusters/homelab/apps/dawarich/storage.yaml
  - id: openwiki-source-969f0a84e6e0bcff5b6354db
    resource: repo://clusters/homelab/apps/deluge/networkpolicy.yaml
  - id: openwiki-source-debc152465ad88e8bede1ff7
    resource: repo://clusters/homelab/apps/deluge/prepare-restore-rehearsal.py
  - id: openwiki-source-da0580e7105031c273de370a
    resource: repo://clusters/homelab/apps/deluge/restore-verification.yaml
  - id: openwiki-source-653e94c230cb8a02b742f512
    resource: repo://clusters/homelab/apps/deluge/values.yaml
  - id: openwiki-source-6aff74497734a370f2791b2e
    resource: repo://clusters/homelab/apps/freqtrade/backup.yaml
  - id: openwiki-source-7a1b116941a424d0bb379dad
    resource: repo://clusters/homelab/apps/freqtrade/config.json
  - id: openwiki-source-667f1a7ed310309a95a864e7
    resource: repo://clusters/homelab/apps/freqtrade/deployment.yaml
  - id: openwiki-source-ebde2c30b40fd102ae97f733
    resource: repo://clusters/homelab/apps/freqtrade/httproute.yaml
  - id: openwiki-source-2ffe007f0648303174c546dc
    resource: repo://clusters/homelab/apps/freqtrade/kustomization.yaml
  - id: openwiki-source-2a7f1c82654b087bfb261458
    resource: repo://clusters/homelab/apps/freqtrade/local-storage.yaml
  - id: openwiki-source-d478ff4b19953de13cdf1e96
    resource: repo://clusters/homelab/apps/freqtrade/networkpolicy.yaml
  - id: openwiki-source-13d75b4c3ee27ff22a7fc647
    resource: repo://clusters/homelab/apps/freqtrade/secret.yaml
  - id: openwiki-source-f0b75e440ad4e6ddafebe643
    resource: repo://clusters/homelab/apps/freqtrade/strategy.py
  - id: openwiki-source-ce8fae5b24fae8ec53861a34
    resource: repo://clusters/homelab/apps/grafana/backup.py
  - id: openwiki-source-9d23a603c8f15383cfa262cf
    resource: repo://clusters/homelab/apps/grafana/backup.yaml
  - id: openwiki-source-57ae8a9600db5322502dd569
    resource: repo://clusters/homelab/apps/langfuse/backup/backup.yaml
  - id: openwiki-source-4da0a25ed613def43a94626e
    resource: repo://clusters/homelab/apps/langfuse/httproute.yaml
  - id: openwiki-source-7d61bf12236892372d9894ad
    resource: repo://clusters/homelab/apps/langfuse/identity-chart/templates/datastores.yaml
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-bd06d6b0499111fbfe3b1e84
    resource: repo://clusters/homelab/apps/litellm/values.yaml
  - id: openwiki-source-7644a3926ea60bd8d6fb8efb
    resource: repo://clusters/homelab/apps/maintainerr/kustomization.yaml
  - id: openwiki-source-f5556484826ba58dc9603a8e
    resource: repo://clusters/homelab/apps/maintainerr/values.yaml
  - id: openwiki-source-c1fc23ecfe0cec3d1369ab12
    resource: repo://clusters/homelab/apps/mastodon/cilium-networkpolicy.yaml
  - id: openwiki-source-7feddb235372986893da9fc8
    resource: repo://clusters/homelab/apps/mastodon/kustomization.yaml
  - id: openwiki-source-3a727494f93122c71dfaca09
    resource: repo://clusters/homelab/apps/mastodon/owner-job.yaml
  - id: openwiki-source-1af5b1ebcc6be9245fa5d11a
    resource: repo://clusters/homelab/apps/mastodon/postgres.yaml
  - id: openwiki-source-30d84870eadd1257533db780
    resource: repo://clusters/homelab/apps/mastodon/prepare-database-job.yaml
  - id: openwiki-source-eb545be00036e7063faaa34a
    resource: repo://clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml
  - id: openwiki-source-4301bd0984ddefae9a3aa9e4
    resource: repo://clusters/homelab/apps/mastodon/storage.yaml
  - id: openwiki-source-b7405e9378d7ba0db53f8842
    resource: repo://clusters/homelab/apps/mastodon/workloads.yaml
  - id: openwiki-source-5d0a4d0100c5ee816f7e2425
    resource: repo://clusters/homelab/apps/openclaw/httproute.yaml
  - id: openwiki-source-cdd2c3f7d907288bec4257d4
    resource: repo://clusters/homelab/apps/openclaw/kustomization.yaml
  - id: openwiki-source-00d374aa17b82a33b8b28024
    resource: repo://clusters/homelab/apps/openclaw/runtime-backup.yaml
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-3fafe5a390b9821da7c07cd5
    resource: repo://clusters/homelab/apps/openwiki/authorizationpolicy.yaml
  - id: openwiki-source-ba1ffe2e104e5fc3f9693a02
    resource: repo://clusters/homelab/apps/pinchflat/backup.yaml
  - id: openwiki-source-0f57e78098b4d688438783a7
    resource: repo://clusters/homelab/apps/pinchflat/deployment.yaml
  - id: openwiki-source-58cd2c4d7638aec4695b569f
    resource: repo://clusters/homelab/apps/pinchflat/kustomization.yaml
  - id: openwiki-source-d8138bed91796d89be8e58fb
    resource: repo://clusters/homelab/apps/pinchflat/recovery.yaml
  - id: openwiki-source-62df7b0ab09141ec1d7b7bc7
    resource: repo://clusters/homelab/apps/pinchflat/storage.yaml
  - id: openwiki-source-c0344060fc035a0a61380bbf
    resource: repo://clusters/homelab/apps/prowlarr/config-storage.yaml
  - id: openwiki-source-92474bde813160a39df91250
    resource: repo://clusters/homelab/apps/prowlarr/values.yaml
  - id: openwiki-source-9d3a95306ee932add0032c36
    resource: repo://clusters/homelab/apps/public-tunnel/cilium-policy.yaml
  - id: openwiki-source-c958193eeb53c54a55498c5c
    resource: repo://clusters/homelab/apps/radarr/values.yaml
  - id: openwiki-source-52536621afbfff1f8abeed59
    resource: repo://clusters/homelab/apps/renovate/config.js
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-110352ff5d4b0f02cfa8b6d1
    resource: repo://clusters/homelab/apps/renovate/nfs41-cache-pvc.yaml
  - id: openwiki-source-694e02de5212071ec30b5e9f
    resource: repo://clusters/homelab/apps/seerr/networkpolicy.yaml
  - id: openwiki-source-9dd0dab78c183536d3dad5c2
    resource: repo://clusters/homelab/apps/seerr/values.yaml
  - id: openwiki-source-0dbbf5ac4c6d6ddb4fa05834
    resource: repo://clusters/homelab/apps/shelfmark/backup.yaml
  - id: openwiki-source-b5a8750644f7135346bba493
    resource: repo://clusters/homelab/apps/shelfmark/bootstrap.py
  - id: openwiki-source-1ba637325e6c503595c0264f
    resource: repo://clusters/homelab/apps/shelfmark/kustomization.yaml
  - id: openwiki-source-9d32b60de5963b62b25accdf
    resource: repo://clusters/homelab/apps/shelfmark/recovery.yaml
  - id: openwiki-source-8412fea3ae511bb478ea11c7
    resource: repo://clusters/homelab/apps/sonarr/values.yaml
  - id: openwiki-source-cc574ebd8a3bf817cd4a4c4b
    resource: repo://clusters/homelab/apps/traefik/values.yaml
  - id: openwiki-source-3e203a00323f8ed0fc26d26c
    resource: repo://clusters/homelab/argocd/self-management/renovate-priority.yaml
  - id: openwiki-source-30703fd1ee18fa73b9d07dc5
    resource: repo://clusters/homelab/components/publish-gateway/kustomization.yaml
  - id: openwiki-source-e09d04cd4efdc85eab781573
    resource: repo://clusters/homelab/components/sqlite-online-backup/kustomization.yaml
  - id: openwiki-source-e3dd3af3cf7d2b0a5e1438f6
    resource: repo://clusters/homelab/platform/crossplane/values.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-45967fd30b5845212c1a62be
    resource: repo://clusters/homelab/platform/image-policy/binding.yaml
  - id: openwiki-source-2b0219668b3ab6cf9fd456f5
    resource: repo://clusters/homelab/platform/image-policy/enforced-namespaces.yaml
  - id: openwiki-source-3da7bf28133d942adad8247a
    resource: repo://clusters/homelab/platform/tailnet-dns/harbor-reader.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-e28ba5ce754d150bdc5cef65
    resource: repo://IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl
  - id: openwiki-source-b43e765897483cf6058c4a30
    resource: repo://IaC/homelab/us-west-2/apps/cert-manager/stack.hcl
  - id: openwiki-source-d2a8c25814db16d378ccbdcf
    resource: repo://IaC/homelab/us-west-2/apps/freqtrade/stack.hcl
  - id: openwiki-source-4262ae3174f2db80918b72a0
    resource: repo://IaC/homelab/us-west-2/apps/istio-cni/stack.hcl
  - id: openwiki-source-511ea34b3cc9d26b564bf55d
    resource: repo://IaC/homelab/us-west-2/apps/istio-gateway/stack.hcl
  - id: openwiki-source-3ec09d0141936f596d24a1a5
    resource: repo://IaC/homelab/us-west-2/apps/istio-ztunnel/stack.hcl
  - id: openwiki-source-448b545e6f61d70638ce3d37
    resource: repo://IaC/homelab/us-west-2/apps/istio/stack.hcl
  - id: openwiki-source-7669f3e1c9e2bd464f924ad6
    resource: repo://IaC/homelab/us-west-2/apps/istiod/stack.hcl
  - id: openwiki-source-81eb22463f7e995fa8bd3b58
    resource: repo://IaC/homelab/us-west-2/apps/mastodon/stack.hcl
  - id: openwiki-source-5f22a4ce91ddcff5942b24e6
    resource: repo://IaC/homelab/us-west-2/apps/pinchflat/stack.hcl
  - id: openwiki-source-72555c70e201b6e7b6bdbbdb
    resource: repo://IaC/homelab/us-west-2/apps/platform-crossplane/stack.hcl
  - id: openwiki-source-9c3fe2e8035c7eb9d09bfd26
    resource: repo://IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl
  - id: openwiki-source-ac7dd9ed8e0f490e7d421265
    resource: repo://IaC/homelab/us-west-2/apps/platform-image-policy/stack.hcl
  - id: openwiki-source-7caf2808e7e765d8ee6ecc56
    resource: repo://IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl
  - id: openwiki-source-6e612a8a6f7d729d059f3093
    resource: repo://IaC/homelab/us-west-2/apps/traefik/stack.hcl
  - id: openwiki-source-c930834bd7a98c0fced6f108
    resource: repo://projects/deluge-metrics/daemon-status.py
generated: { by: "codex", at: "2027-01-01T00:27:53.507Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-01T00:27:53.507Z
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
Verify [Cilium enforcement](../runbooks/cilium.md#verify-the-effective-agent-policy-mode)
on the serving node before testing allowed and denied connections. The native
key cutover completed for the four original service identities.
Each caller's inference and trace acceptance have separate
rollout checks. See [AI observability](../architecture/ai-observability.md).

LiteLLM's image pin selects the Linux amd64 child of an upstream OCI index
that Harbor 2.15.2 rejects because it repeats child descriptors. The exact
child passed the [protected scoped mirror receipt](../operations/harbor-oci.md#october-11-duplicate-index-failure)
before the consumer source changed. All four observed nodes were amd64 on
October 19; re-evaluate this pin before adding arm64 nodes. The revised catalog
later passed protected `all` publication and authenticated Harbor pulls in
[run `40011909180`](https://github.com/Stuhlmuller/homelab/actions/runs/40011909180).

## Import Note

Private application ingress uses Tailscale. OpenClaw publishes its dedicated
Gateway in private DNS instead of the shared Traefik address. The scoped public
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

| App                     | Kind                      | Namespace               | GitOps path                                   | Terragrunt path                              | Depends on                                                  |
| ----------------------- | ------------------------- | ----------------------- | --------------------------------------------- | -------------------------------------------- | ----------------------------------------------------------- |
| `platform-envoy-gateway` | Gateway API controller | `envoy-gateway-system` | `clusters/homelab/platform/envoy-gateway` | `IaC/homelab/us-west-2/apps/platform-envoy-gateway/argocd` | argocd-image-updater, istio, cert-manager, platform-gateway-api-crds |
| `traefik` | ingress foundation | `traefik` | `clusters/homelab/apps/traefik` | `IaC/homelab/us-west-2/apps/traefik/argocd` | cert-manager, istio, tailscale, argocd-image-updater |
| `tailnet-dns` | tailnet application resolver | `tailnet-dns` | `clusters/homelab/platform/tailnet-dns` | `IaC/homelab/us-west-2/apps/tailnet-dns/argocd` | tailscale, traefik, published pinned Harbor DNS image |
| `adguard` | private tailnet ad-blocking DNS; acceptance pending | `automation` | `clusters/homelab/apps/adguard` | `IaC/homelab/us-west-2/apps/adguard/argocd` | external-secrets, tailscale, traefik, tailnet-dns, platform-storage |
| `platform-dns`          | support                   | `kube-system`           | `clusters/homelab/platform/dns`               | `IaC/homelab/us-west-2/apps/platform-dns/argocd`          | Argo CD bootstrap                                           |
| `platform-multus` | secondary network support | `kube-system` | `clusters/homelab/platform/multus` | `IaC/homelab/us-west-2/apps/platform-multus/argocd` | none declared |
| `platform-cilium` | staged networking | `kube-system` | [Cilium chart values](../runbooks/cilium.md) | [platform-cilium stack](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl) | platform-dns; automatic sync disabled |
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
backup, or application secret. The two replicas use the pinned Harbor Codeberg
proxy image and a namespace-scoped registry reader. Check
the current declaration through the
[Tailnet DNS procedures](../guides/networking-tailnet-ingress.md#dns-model),
including UDP/TCP direct verification and the restricted nameserver used by
exit-node clients. The earlier fixed public-record retirement had a separate
inventory and acceptance.

`platform-crossplane` retains the Crossplane core `2.5.0` chart with both
controllers scaled to zero. The November 21 read-only check found two terminal
Pods and no live controller requests to reclaim. The chart configures no
providers, ProviderConfigs, Compositions, managed resources, or cloud
credentials.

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
AFFiNE, n8n, and media PostgreSQL readiness and liveness checks
execute `SELECT 1`; `pg_isready` remains only as the recovery-aware startup
gate.

The shared Istio ingress gateway still serves its declared application
VirtualServices, including the reviewed public origins forwarded by
`public-tunnel`.

## Requested Applications

The `istio` entry still uses 1.27.3 chart sources and automated self-heal.
The disabled [upgrade inventory](https://github.com/Stuhlmuller/homelab/blob/dd6b6e5d134487a672e077e072d5826cd1dfc77b/clusters/homelab/apps/istio/upgrade-1.28.10.json) is archived.

| App                    | Namespace          | GitOps path                                     | Terragrunt path                             | State                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Depends on                                                                                                          |
| ---------------------- | ------------------ | ----------------------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `affine`               | `affine`           | `clusters/homelab/apps/affine`                  | `IaC/homelab/us-west-2/apps/affine/argocd`               | One replica each for AFFiNE, PostgreSQL, and Redis; PVCs retained; AFFiNE `0.27.0` with the canary namespace for new read/write workspace MCP credentials; PostgreSQL 16 with pgvector, an explicit 20 Gi retained claim, NFS-aware checkpoint/WAL tuning, a 30-minute probe recovery window, and 120-second shutdown grace; the 2026-07-20 fenced stale-lock recovery is complete and its one-shot hook has been removed; ephemeral Redis, with persistence disabled; former AOF claim retained, now unmounted; migration init container with `Recreate` ordering; 50 Gi blob storage; retained config; generated ECDSA signing key; disabled public signup; disabled Copilot/BYOK; and `https://affine.stinkyboi.com` through private Tailscale and Traefik with AFFiNE-owned authentication for web and native clients                                                       | external-secrets, cert-manager, istio, platform-storage |
| `opengym` | `opengym` | [openGym deployment](../../clusters/homelab/apps/opengym/README.md) | `IaC/homelab/us-west-2/apps/opengym/argocd` | Single writer with a retained 5 GiB NFS claim. Private HTTPS at `gym.stinkyboi.com` via a dedicated Tailscale proxy and Envoy Gateway. | external-secrets, cert-manager, platform-envoy-gateway, platform-storage, tailscale |
| `dawarich` | `dawarich` | [Dawarich overlay](../../clusters/homelab/apps/dawarich/) | `IaC/homelab/us-west-2/apps/dawarich/argocd` | [Private Gateway API ingress](https://map.stinkyboi.com). [Storage and recovery](#dawarich-storage-and-recovery). | external-secrets, istio, platform-envoy-gateway, platform-storage, tailscale |
| `immich` | `immich` | [Immich overlay and runbook](../runbooks/immich.md) | `IaC/homelab/us-west-2/apps/immich/argocd` | [Cilium and strict ambient mTLS](../../clusters/homelab/apps/immich/access.yaml) limit server access to the dedicated Envoy Gateway and health probes. Only the server and PostgreSQL backup can reach PostgreSQL. Valkey accepts only the server. Preserve the volatile Valkey queue through verified private capture, isolated restore and tested transfer. A retained 1Gi `qnap-nfs41-retain` Valkey claim remains unmounted; its Perl writer guard is offline-only and not in active Kustomize. Daily NFS RDB capture and isolated smoke-load are separately staged, disconnected and suspended; no offsite producer or recurring RPO is established. Keep the library and database claims. The server is paused for Mastodon maintenance. [Coordinate capacity pauses with monitoring](../runbooks/immich.md#capacity-pause). | external-secrets, istio, platform-storage, traefik, tailnet-dns |
| `uptime-kuma` | `monitoring` | `clusters/homelab/apps/uptime-kuma` | `IaC/homelab/us-west-2/apps/uptime-kuma/argocd` | Declared private native-authenticated availability UI; retained local SQLite on acer and NFS archives; [coverage and acceptance](#uptime-kuma-availability-monitoring) remain distinct from rollout proof | external-secrets, cert-manager, istio, platform-storage, prometheus, traefik; generated SSM |
| `openwiki` | `openwiki` | `clusters/homelab/apps/openwiki` | `IaC/homelab/us-west-2/apps/openwiki/argocd` | Read-only [wiki viewer](../operations/wiki-maintenance.md#private-viewer) with Tailscale, gateway OIDC and strict mTLS, generated content, no persistent state | platform-image-policy, argocd-image-updater |
| `argocd-image-updater` | `argocd` | `clusters/homelab/apps/argocd-image-updater` | `IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl` | The upstream Helm chart runs one controller replica. The curl canary has its own kubelet reader. The controller has separate readers for three proxy projects and signed homelab releases. See [verification prerequisites](../guides/argocd-image-updater.md). | external-secrets |
| `image-updater-busybox-canary` | `automation` | `clusters/homelab/apps/image-updater-busybox-canary` | `IaC/homelab/us-west-2/apps/image-updater-busybox-canary/stack.hcl` | zero replicas and paused enrollment until Harbor publishes artifact A. [Staged security overlay](../runbooks/image-automation.md) | argocd-image-updater |
| `external-secrets`     | `external-secrets` | `clusters/homelab/apps/external-secrets`        | `IaC/homelab/us-west-2/apps/external-secrets/argocd`     | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | platform-dns                                                                                                        |
| `cert-manager`         | `cert-manager`     | `clusters/homelab/apps/cert-manager`            | `IaC/homelab/us-west-2/apps/cert-manager/argocd`         | cert-manager `v1.20.3`; controller, webhook, and CA injector use Harbor mirrors at their existing digests; ACME solver and startup API check remain upstream digest-pinned; controller-managed certificates                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | external-secrets                                                                                                    |
| `istio` | `istio-system` | `clusters/homelab/apps/istio` | `IaC/homelab/us-west-2/apps/istio/argocd` | Shared ingress gateway, IPv4-only ambient CNI and ztunnel, explicit CNI config rollout annotation, and homelab requests of `512Mi` for Istiod and `256Mi` per ztunnel Pod. Istiod alone softly prefers Acer, with [surge and rollback checks](../guides/runtime-isolation.md#istiod-placement-and-rollback) | cert-manager |
| `tailscale` | `tailscale` | `clusters/homelab/apps/tailscale` | `IaC/homelab/us-west-2/apps/tailscale/argocd` | Authenticated operator API proxy for scoped CI, application and DNS proxies, and exit-node/LAN routing. Operator and exit-node proxy use `1.102.3`; no persistent application state | external-secrets |
| `tailscale-ci-api-proxy` | `tailscale` | `clusters/homelab/apps/tailscale/ci-api-proxy` | `IaC/homelab/us-west-2/apps/tailscale-ci-api-proxy/argocd` | Authenticated Kubernetes API proxy. The chart renders nothing by default. Automated sync, pruning and retries stay disabled. Terraform omits runtime Helm parameters. Kuma checks the StatefulSet. Protected plan and apply checks verify endpoint access. | tailscale, prometheus |
| `public-tunnel` | `public-tunnel` | `clusters/homelab/apps/public-tunnel` | `IaC/homelab/us-west-2/apps/public-tunnel/argocd` | Shared `cloudflared` connector. Routes scoped Mastodon federation/media and retained n8n and Policy Bot callbacks through Istio. The [ingress allowlist](../../clusters/homelab/apps/public-tunnel/configmap.yaml) ends in a 404 fallback | external-secrets, istio |
| `prometheus`           | `monitoring`       | `clusters/homelab/apps/prometheus`              | `IaC/homelab/us-west-2/apps/prometheus/argocd`           | persistent metrics, Alertmanager state, Argo CD scrape config, Alertmanager Discord/OpenClaw notification secrets, hourly unresolved-alert reminders, and explicit recovery revisions for hung operator and kube-state-metrics pods                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, platform-storage                                                                                  |
| `devlake` | `monitoring` | `clusters/homelab/apps/devlake` | `IaC/homelab/us-west-2/apps/devlake/argocd` | [Delivery metrics and recovery](#devlake-delivery-metrics) | external-secrets, istio, platform-storage |
| `grafana`              | `monitoring`       | `clusters/homelab/apps/grafana`                 | `IaC/homelab/us-west-2/apps/grafana/argocd`              | persistent config; Homelab, Argo CD, GitHub PR, and aggregate Harbor-CVE security dashboards; platform and workload alerts with hourly reminders; Kubernetes, backup, node, and public GitHub API health monitoring                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | external-secrets, cert-manager, istio, prometheus, platform-storage                                                 |
| Homepage (`compass`) | `monitoring` | `clusters/homelab/apps/homepage` | `IaC/homelab/us-west-2/apps/compass/argocd` | Stateless dashboard with opt-in Kubernetes Ingress discovery at `compass.stinkyboi.com` through private Traefik. The chart pairs strict mTLS and gateway principals with Cilium rules for HBONE, probes, CoreDNS and the translated API endpoint. Uses the GHCR proxy project with a project-scoped pull Secret and native Image Updater digest write-back. | external-secrets, istio, traefik |
| `descheduler`          | `kube-system`      | `clusters/homelab/apps/descheduler/values.yaml` | `IaC/homelab/us-west-2/apps/descheduler/argocd`          | controller state only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | prometheus                                                                                                          |
| `deluge`               | `media`            | `clusters/homelab/apps/deluge`                  | `IaC/homelab/us-west-2/apps/deluge/argocd`               | active config on a retained local volume pinned to `zimaboard-0`, with nightly verified NFS archives; shared downloads on QNAP `/media`. The retained 5 GiB `deluge-config-nfs41` claim has no consumer; a separate retained 1 GiB NFSv4.1 scratch claim is reserved for an operator-run restore preview using the existing CronJob template and the helper's empty-scratch guard. Scheduled restores use the separate 2 GiB `deluge-daily-restore-nfs41` claim. The helper checks both NFSv4.1 mounts. The prior `deluge-config-qnap` target remains NFSv3. Backup, restore verification and directory setup each use a tokenless identity and a deny-all NetworkPolicy. SSM-backed WireGuard profile via `deluge-vpn`; guarded recovery for libtorrent session state, the torrent catalog, and already-complete target files; readiness checks for Gluetun, machine Web on `8112` and browser Web on `8113`; direct authenticated RPC for startup, liveness and cached metrics, with 30-minute recovery windows; `127.0.0.1` Web-to-daemon host compatibility for Sonarr; Prometheus health for the Gluetun VPN and Deluge daemon                                                                                                  | cert-manager, istio, platform-storage                                                                               |
| `prowlarr`             | `media`            | `clusters/homelab/apps/prowlarr`                | `IaC/homelab/us-west-2/apps/prowlarr/argocd`             | One Recreate replica uses `prowlarr-config-nfs41` on QNAP. Placement prefers large workers without the Renovate capacity label. Indexer state remains in PostgreSQL. Readiness uses `/initialize.json`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | cert-manager, istio, media-postgres, platform-storage, [Prowlarr network policy](application-notes.md#prowlarr-network-policy) |
| `seerr` | `media` | [Seerr runbook](../runbooks/seerr.md) | `IaC/homelab/us-west-2/apps/seerr/argocd` | Dedicated Gateway, strict mTLS and local SQLite on `zimaboard-0`. Restore settings and database together from a verified NFS archive. Test Plex and each integration separately. | platform-storage, external-secrets, harbor, argocd-image-updater |
| `maintainerr` | `media` | [Maintainerr](../guides/maintainerr.md) | `IaC/homelab/us-west-2/apps/maintainerr/argocd` | One replica pinned to the node with the SQLite volume. Private Envoy route for Pocket ID media administrators, preservation checks and scheduled SQLite backup. | platform-storage, radarr, sonarr, argocd-image-updater |
| `pinchflat` | `media` | `clusters/homelab/apps/pinchflat` | `IaC/homelab/us-west-2/apps/pinchflat/argocd` | One writer with local SQLite and QNAP downloads. Stop it during [offline captures](#offline-media-configuration-backups). [Storage and recovery](#pinchflat-storage-and-recovery). | Argo CD Image Updater, cert-manager, external-secrets, Istio, Envoy Gateway, platform DNS, platform storage, Tailscale |
| `shelfmark` | `media` | `clusters/homelab/apps/shelfmark` | `IaC/homelab/us-west-2/apps/shelfmark/argocd` | EPUB search and delivery. See [Shelfmark operations](../../clusters/homelab/apps/shelfmark/README.md). | Prowlarr, Deluge, external-secrets, Envoy Gateway, platform DNS, platform storage, Tailscale |
| `bazarr` | `media` | `clusters/homelab/apps/bazarr` | `IaC/homelab/us-west-2/apps/bazarr/argocd` | One replica. Retained local SQLite/config on `zimaboard-0`, NFS backups, shared `/tv` and `/movies` libraries, and the private Traefik route. The PostSync hook keeps prior archives. The daily 04:45 Pacific backup prunes archives older than 14 days. Each uses its own tokenless service account and the shared backup network deny policy. Verify the HTTP ping, PostSync reconciliation, and the next scheduled backup. | platform-storage, radarr, sonarr |
| `radarr`               | `media`            | `clusters/homelab/apps/radarr`                  | `IaC/homelab/us-west-2/apps/radarr/argocd`               | One replica prefers large workers outside the Renovate slot. It serves Seerr over the internal Kubernetes Service and imports movies. Kuma checks workload and HTTP readiness. Active config is on `radarr-config-qnap`, nightly config archives are on `radarr-config`, and databases are on `media-postgres`. [Config recovery](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery). | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `sonarr`               | `media`            | `clusters/homelab/apps/sonarr`                  | `IaC/homelab/us-west-2/apps/sonarr/argocd`               | One replica prefers large workers outside the Renovate slot. It serves Seerr over the internal Kubernetes Service and imports TV. Kuma checks workload and HTTP readiness. Active config is on `sonarr-config-qnap`, nightly config archives are on `sonarr-config`, and databases are on `media-postgres`. [Config recovery](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery). | cert-manager, istio, deluge, media-postgres, prowlarr, platform-storage                                             |
| `litellm`              | `ai`               | `clusters/homelab/apps/litellm`                 | `IaC/homelab/us-west-2/apps/litellm/argocd`              | internal OpenAI-compatible gateway with `openrouter/free` for app keys and administrator-only Bedrock chat; the SSM `openai-api-key` seeds the encrypted OpenRouter credential in native PostgreSQL once; requests read the database credential. Multica, NOFX, n8n and Kagent have separate inference-only caller identities, and the stopped legacy OpenClaw identity is retained. Trusted caller attribution uses native keys and Langfuse                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | external-secrets, cert-manager, istio, platform-storage                                                             |
| `langfuse`             | `langfuse`         | `clusters/homelab/apps/langfuse`                | `IaC/homelab/us-west-2/apps/langfuse/argocd`             | operator UI for LiteLLM's trusted caller-attributed traces. The UI at `https://langfuse.stinkyboi.com` uses a private HTTPS Gateway and app sign-in. Active local PVCs: PostgreSQL `20Gi`, Valkey `8Gi`, ClickHouse `100Gi`; S3 raw events retain 30 days. The daily backup runs at 19:35 UTC and tests a ClickHouse restore. The October 25 protected checkpoint and isolated PostgreSQL restore passed. Whole-service recovery across PostgreSQL, ClickHouse, Valkey, raw objects and secrets remains unverified. [Recovery contract](../guides/application-recovery.md#inventory-and-recovery-contracts).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | aws-ssm-parameters, external-secrets, cert-manager, istio, platform-storage, langfuse-blob-storage, envoy-gateway |
| `openclaw` | `ai` | `clusters/homelab/apps/openclaw` | `IaC/homelab/us-west-2/apps/openclaw/stack.hcl` | GitOps requests one legacy gateway replica and schedules daily runtime backups. Earlier shutdown inventory covered node-local SQLite, NAS workspace, snapshots, and four PVC/PV identities. Post-shutdown inventory, off-NAS archive publication, and separate multi-root restore verification passed; compatible old-image boot remains pending. | platform-storage, external-secrets |
| `n8n`                  | `automation`       | `clusters/homelab/apps/n8n`                     | `IaC/homelab/us-west-2/apps/n8n/argocd`                  | persistent workflows, credential metadata, users, and execution history in n8n-postgres; instance settings and file-backed runtime data on PVC; SSM key bootstraps fresh PVCs only; a dedicated LiteLLM token supplies an internal OpenAI credential override without serializing it in workflows; path-limited Funnel callbacks use `https://n8n-webhook.tail67beb.ts.net`; preserve existing registrations and keep the unsigned Emergency Bot path blocked pending its [signed replacement](../runbooks/tailnet-ingress.md#pending-n8n-signed-emergency-callback); authenticated self-API calls use the plain-HTTP in-cluster Service and are limited to the n8n workload identity; database-aware readiness and liveness recycle n8n when a PostgreSQL interruption leaves its connection pool stale; restricted runtime uses app UID/GID 1000, init UID/GID 65534, RuntimeDefault seccomp, no escalation or capabilities                                            | external-secrets, cert-manager, istio, platform-storage, n8n-postgres, litellm                                      |
| `renovate` | `automation` | `clusters/homelab/apps/renovate` | `IaC/homelab/us-west-2/apps/renovate/stack.hcl` | Hourly full dry run using `renovate-cache-nfs41`. [Operate Renovate](../guides/renovate.md) · [Migration status](../exec-plans/active/renovate-in-cluster.md) | aws-ssm-parameters, external-secrets, platform-storage, argocd-image-updater |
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

Langfuse web delays liveness checks by ten minutes for migrations. It
requests `150m` CPU and `816Mi` memory with a `2Gi` memory limit. Required affinity excludes
`zimaboard-2`. Web prefers the two larger workers and can fall back to `acer`.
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

[Multica](../guides/storage-nfs.md#multica-retirement) is retired. Preserve archives and snapshots independently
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

### Freqtrade paper trading

[Freqtrade](../../clusters/homelab/apps/freqtrade/kustomization.yaml) runs in
`automation` on Acer. The
[Argo CD registration](../../IaC/homelab/us-west-2/apps/freqtrade/stack.hcl)
tracks the workload. The dry-run bot is paused at zero replicas for Mastodon maintenance. It uses public Kraken data for BTC/USD, ETH/USD, and
SOL/USD, with a simulated USD 1,000 wallet, stakes up to USD 450 and up to two
simultaneous spot positions. Both the runner and its config select dry-run
mode and use public market data without exchange keys.

[FreqUI](https://freqtrade.stinkyboi.com) uses the dedicated private Tailscale
Gateway. Sign in as `freqtrade` with the password in the `automation/freqtrade-ui`
Kubernetes Secret. External Secrets generates the password, token signing key,
and WebSocket token. Only the dedicated Envoy identity can reach the API Service.
Compass discovers the Freqtrade card under **AI and Automation** from the
HTTPRoute. Tailnet DNS publishes the canonical hostname to connected clients.

AdaptiveSizing keeps the DualMomentum signals and 12% stop. It enters above
the 200-day moving average with positive 90-day momentum and exits below
the average or when 30-day momentum turns negative. It measures volatility
as the standard deviation of the last 30 daily returns. Above 2% volatility
it scales the proposed stake by 2% divided by volatility. At 4%, a USD 450
proposal becomes USD 225. Empty history or a nonfinite estimate skips entry.
The strategy does not rotate positions by relative strength.

Use `kubectl -n automation logs deploy/freqtrade` to check exchange startup
and the running heartbeat. The retained `freqtrade-local` claim stores
`tradesv3.dryrun.sqlite` on Acer under `/var/lib/freqtrade`. The
[online backup](../../clusters/homelab/apps/freqtrade/backup.yaml) runs daily
at 10:45 UTC. It reads the live database without stopping the bot and keeps
seven weekday slots on the retained QNAP claim `freqtrade-backups`. Before
replacing a slot it compares the readback byte for byte and restores it in
memory to check integrity, foreign keys and the trades and orders tables.

The [ImageUpdater registration](../../IaC/homelab/us-west-2/apps/freqtrade/stack.hcl)
tracks Freqtrade's `stable` tag through Harbor. Verify that the initializer,
application and both backup containers use the same digest after promotion.
The initializer runs only the ownership and mode commands as root with
`CHOWN` and `FOWNER`. It sets `/state` to UID and GID 1000 and mode `0700`
before Freqtrade starts as UID 1000.

Before maintenance, check the last successful `automation/freqtrade-backup`
Job. For recovery, stop the single writer and preserve the original claim.
Copy the newest verified `history-<weekday>.sqlite` by modification time to
an empty replacement volume as `tradesv3.dryrun.sqlite` owned by UID 1000.
Check the copy with `freqtrade show-trades` using its explicit SQLite URL,
then resume the Deployment and verify the dry-run heartbeat.

### Offline media configuration backups

Use [Pinchflat recovery](../../clusters/homelab/apps/pinchflat/recovery.yaml)
or [Shelfmark recovery](../../clusters/homelab/apps/shelfmark/recovery.yaml)
in the media namespace. Each app has a retained 5 GiB QNAP claim named
`<app>-config-backups` and a tokenless `<app>-recovery` service account.
Cilium denies ingress and egress for these accounts. The claims hold
operator captures. Full configuration archives require an offline capture.
Shelfmark can fulfill Hardcover ebook requests automatically through Prowlarr
and Deluge. Until the Hardcover token is configured, Open Library search and
manual fulfillment are available. See [Shelfmark Hardcover requests](../../clusters/homelab/apps/shelfmark/README.md#hardcover-requests).

The [Shelfmark job](../../clusters/homelab/apps/shelfmark/backup.yaml)
is suspended pending [recovery verification](../../clusters/homelab/apps/shelfmark/README.md#storage-and-recovery).
Its 14:51 UTC schedule targets `users.db` and publishes only encrypted,
signed snapshots.

For temporary recovery Pods, set `priorityClassName: renovate-batch`.
Check the admitted Pod with a server dry run before starting it. Expect
[priority -1 and preemption policy Never](../../clusters/homelab/argocd/self-management/renovate-priority.yaml).
Wait for capacity if the Pod cannot fit. Default priority can evict a
running batch job.

Before an upgrade, verify an encryption and signature round trip. Stop
the writer through GitOps and record its exit status. Treat a forced exit
as crash recovery and verify SQLite integrity on a scratch copy with all
journals present. Confirm no Pod mounts the source. Use the
matching recovery account and a read-only source mount. Include hidden
files and SQLite sidecars. Publish only signed, encrypted archives under
new names. Verify the signature and checksum after reading the backup on
another worker. Restore to isolated scratch and compare file contents,
ownership and SQLite integrity before relying on the backup. Restore one
replica through GitOps and check the application's readiness endpoint.

### Pinchflat storage and recovery

The `media/pinchflat` Deployment uses the retained local config claim on
`zimaboard-1` for `/config`, including its SQLite database. The retained
QNAP NFSv4.1 claim holds `/downloads`. Back up those volumes separately.

The [daily backup](../../clusters/homelab/apps/pinchflat/backup.yaml)
publishes an online SQLite snapshot to `pinchflat-config-backups` at
14:11 UTC. Monitor claim capacity because the job retains earlier snapshots.
Restore to isolated local storage and verify the database before cutover.
Keep full configuration archives for files outside SQLite.

The [stack](../../IaC/homelab/us-west-2/apps/pinchflat/stack.hcl)
enrolls Pinchflat's `latest` channel and the shared Python
`3.14.10-alpine3.23` tag through Harbor. The Python mapping covers
the Deployment and backup CronJob. See the
[backup requirements](../guides/argocd-image-updater.md#application-backup-hold).

For a consistent config backup, stop the writer through a reviewed GitOps
scale-down, wait for the Pod to terminate, and archive the entire config
volume from a temporary read-only maintenance mount. Store the archive off
the node in access-controlled storage. Preserve the QNAP downloads through
the NAS backup process. To recover, restore the config archive into a
retained local volume with UID/GID 10001, reconnect the original downloads
claim, and reconcile one replica. Check `/healthcheck` and confirm the
existing profiles and sources load before resuming scheduled jobs.

## Dawarich storage and recovery

The [Dawarich PVCs](../../clusters/homelab/apps/dawarich/storage.yaml) retain
PostGIS data (10 GiB), Redis snapshots (1 GiB), and Rails Active Storage
attachments (5 GiB) on QNAP NFSv4.1. Keep the PostgreSQL password and Rails
key in SSM when recovering the deployment.

Before importing location history and before upgrades, use PostgreSQL 17
`pg_dump --format=custom` on the `dawarich` database. Save the dump and an
archive of the Rails storage claim to private storage outside the QNAP pool.
Quiesce imports and capture the Redis snapshot during the same maintenance
window if queued jobs need to be preserved. For a rehearsal, restore the dump
with `pg_restore --exit-on-error` into an isolated PostgreSQL 17 instance with
PostGIS 3.5. Verify the restored schema and point counts, then check attachment
access against the matching storage archive. This overlay provides retained
claims; the operator owns off-pool backup and restore verification.

## GitOps Project Boundary

The [`homelab-workloads` AppProject](../../clusters/homelab/argocd/self-management/workloads-appproject.yaml)
limits destinations to `ai`, `automation` and `media` and excludes cluster-scoped
resources. OpenClaw, Policy Bot and Prowlarr are examples. Look up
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
server egress policy selects its server and migration container. It allows
CoreDNS and HBONE to AFFiNE's own database and Redis. AFFiNE uses local blob
storage and has Copilot disabled. Fleet-specific policy and device-check-in
requirements were removed with the Fleet runtime.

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
  8080. The `n8n-postgres-ambient` Cilium policy admits the n8n workload
  and service account over HBONE on TCP 15008. Check the database's
  `n8n-postgres-allow-n8n` authorization policy and exercise a callback
  and a database query separately after rollout.
- `monitoring` restricts Grafana, Prometheus, Alertmanager, and
  kube-state-metrics by service account.
  [Alertmanager](../../clusters/homelab/apps/prometheus/alertmanager-policy.yaml)
  runs as a singleton without peer gossip. Require strict ambient mTLS.
  Grafana can use TCP 9093. Prometheus also scrapes the reloader on TCP
  8080. The local reload request uses loopback. Outbound traffic is limited
  to CoreDNS and Discord HTTPS. Check both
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
  API server, control-plane tunnel and ambient health probes. Check that
  the serving endpoint enforces ingress with audit disabled. The operator and certificate
  Jobs use separate identities and need only TCP 6443 to the API server.
  Check both hook Jobs, the HTTPS scrape and server dry runs with a valid
  and an invalid PromQL expression. A successful sync alone cannot prove
  admission ran because the webhook failure policy is Ignore.
- `media` opts individual Pods into ambient. Check redirection on Radarr,
  Sonarr, Prowlarr, Seerr and the media PostgreSQL Pods.
  The namespace has a STRICT default. Deluge stays outside ambient for
  Gluetun and WireGuard. Its [Cilium ingress rules](../../clusters/homelab/apps/deluge/networkpolicy.yaml)
  admit the dedicated Envoy proxy on TCP 8113, Sonarr, Radarr and Shelfmark on TCP
  8112 and Prometheus on TCP 9797. Verify the [original media routes](../runbooks/cilium.md#verify-private-media-and-gateway-traffic)
  and confirm an unlisted caller is denied before changing enrollment.
  Verify Seerr DNS over both TCP and UDP.

The [connector policies](../runbooks/public-tunnel.md#connector-policy)
limit Cloudflare and DNS egress and retain the shared gateway over TLS.
OpenWiki accepts its own Envoy principal on TCP 8080.
Harbor metrics ingress is scoped to Prometheus. Harbor nginx authorizes
Traefik and the dedicated Envoy proxy. Check Cilium enforcement in both
directions and verify allowed and denied traffic with an isolated canary.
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

Fence the OpenClaw gateway and daily backup writer before offline recovery. Its retained NAS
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

The `platform-image-policy` Application includes a general Warn/Audit
binding and [namespace bindings](../../clusters/homelab/platform/image-policy/enforced-namespaces.yaml)
with Deny/Audit actions. Inspect all matching bindings when checking a Pod.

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
are both set to zero. Image Updater checks the [shared image pin](../../clusters/homelab/platform/crossplane/values.yaml)
through the Harbor GHCR proxy with `forceUpdate` because there are no live
Pods. Match the image selector to the chart release when upgrading. Both
controllers and their init containers share the pin. The chart retains its
CRDs and RBAC in standby. Preserve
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
`main`. Image Updater tracks PostgreSQL and Redis. Automatic sync remains
disabled, so a digest override alone does not deploy a new Pod.
The declared instance and account domain is
`mastodon.stinkyboi.com`. The owner bootstrap preserves an existing matching
account and the current instance domain.

Migration, bootstrap and application resources use sync waves 1, 2 and 3.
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

Restore PostgreSQL 18 logically onto `mastodon-postgres-debian13-local` on
`zimaboard-1` before starting the hardened server. UID 65534 must own the
restored data directory. The server starts directly without initializing an
empty database. Keep `mastodon-postgres-local` intact for rollback.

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
Web, streaming and Sidekiq each request one replica. Pause all three during
Redis recovery. Resume through a reviewed replica change after recovery.

The [native policies](../../clusters/homelab/apps/mastodon/cilium-networkpolicy.yaml)
pair each workload label and tokenless ServiceAccount with its peer. The
shared Istio gateway reaches web and streaming over HBONE. Postgres and Redis
accept only the reviewed client and hook identities. Web and Sidekiq allow outbound
federation only to `mastodon.social` on TCP 443 with matching TLS SNI.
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
Kustomize copies its template into `mastodon-restore-verification-v6` for
immediate first verification. The verifier requests 10m CPU and 80Mi memory
with limits of 500m and 512Mi. A manual Job is not a scheduled receipt.
Both verifiers select `batch-memory=6gi-plus`
and share the exclusive batch slot on each eligible node. Keep the server, dump client and verifier on one hardened digest. An 18.6
dump client exported internal column settings from 18.7 that prevented restore.
Pull through the existing
[Talos mirror reader](../guides/harbor-image-mirroring.md#mirror-reader-prerequisite).
Verify a pull from each eligible node before rollout. Both paths restore a
checksum-verified dump into disposable storage with a read-only backup mount
and no production database claim or credentials. Verify media files and stable
keys separately from this database restore.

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

The [Uptime Kuma overlay](../../clusters/homelab/apps/uptime-kuma/kustomization.yaml)
uses a private [HTTPS route](../../clusters/homelab/apps/uptime-kuma/httproute.yaml)
in `monitoring`. Kuma requires sign-in for administration. Anyone who can
reach this host can view the following pages without signing in.

| Status page | Checks |
| --- | --- |
| [Media](https://uptime-kuma.stinkyboi.com/status/media) | Seerr requests, Radarr, Sonarr, Prowlarr, Deluge and VPN, and media database |
| [AI and Automation](https://uptime-kuma.stinkyboi.com/status/automation) | Agents, model routing, traces and workflows |
| [Personal Services](https://uptime-kuma.stinkyboi.com/status/apps) | Dashboard, knowledge, photos, social and finance |
| [Network and Access](https://uptime-kuma.stinkyboi.com/status/network) | DNS, remote access, routing, certificates and cluster networking |
| [Software Delivery](https://uptime-kuma.stinkyboi.com/status/delivery) | Updates, review, images, deployment and secrets |
| [Infrastructure and Monitoring](https://uptime-kuma.stinkyboi.com/status/operations) | Metrics, availability, devices, scheduling and storage |

Edit `statusPages` in the catalog to change group order and monitor keys.
Keep owned checks grouped on their public status pages, including checks that
are currently failing while an application is held. The reconciler
resolves native IDs, hides targets and tags, and owns only pages marked in
custom CSS. An existing unmarked slug stops reconciliation. AgentBox keeps
its independently managed page. Removing a slug stops management and leaves
the page visible. To roll back membership, revert the catalog change.
Run `node --test clusters/homelab/apps/uptime-kuma/status-pages.test.js`
and check that the reconciler reports `pagesSaved: 0` on the next pass.

The [catalog](../../clusters/homelab/apps/uptime-kuma/monitors.json) lists
each application's monitors and their enabled state. Compass monitors the
`monitoring/homepage` Deployment. Argo CD Image Updater monitors the
`argocd/argocd-image-updater-controller` Deployment. Descheduler's former
Deployment monitor stays paused to preserve history. The
[15-minute CronJob](../runbooks/descheduler.md)
has a separate monitor that requires fresh schedule metrics, an unsuspended
CronJob and a successful run in the last hour. Zero evictions can be healthy.

Active entries require direct health or exact supporting workload signals.
Suspended, staged, retired and configuration-only entries retain explicit
evidence and ownership. Prometheus predicates require readiness and fresh
source timestamps within two configured scrape periods. Authentication
redirects, missing data and zero desired replicas fail health checks. Workload
signals cover the stated workload condition. Browser workflows require
separate checks.

When a workload is deliberately declared at zero replicas, keep its catalog
entry `suspended` and its enabled monitor grouped on the public status page.
The workload check must continue to fail until the service is restored.
Radarr's local probes
and HTTP monitor use its lightweight `/ping` endpoint; `/initialize.json`
contains the Radarr API key and is not a health-check response to display.
Renovate remains active and must continue failing when no scheduled run
succeeds within two hours. On 2026-12-26 its latest job could not schedule on
the only node matching its verified capacity selector because that node had
insufficient unrequested memory; keep the check enabled until a reviewed
capacity or placement change restores successful hourly runs.
The capacity follow-up is tracked in
[#793](https://github.com/Stuhlmuller/homelab/issues/793).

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

AdGuard also has a Kuma workload-readiness monitor with exact Deployment metrics
and freshness checks. This does not prove DNS filtering or successful client
cutover; those remain separate acceptance checks.

## Grafana SQLite storage

Grafana runs on acer with the retained `grafana-local` claim. SQLite on NFS
repeatedly blocked datasource queries and readiness checks. The chart requires
an existing database so a missing mount cannot silently start a fresh instance.
The original `grafana` claim holds the offline cutover copy, including the
pre-v13 backup. It does not receive new writes. Keep it for rollback and
reconcile later writes offline before switching back.

At 11:12 UTC the [Grafana backup CronJob](../../clusters/homelab/apps/grafana/backup.yaml)
reads SQLite through the online backup API into a 256 MiB disk-backed
`emptyDir` on `acer`. A memory-backed copy previously required a 192 MiB
request that could prevent scheduling on the only node with the database.
Each sequential stage requests 24 MiB memory and 288 MiB ephemeral storage.
For a pending Pod, check allocatable capacity against requests including
restartable init containers, and check for another exclusive batch Pod.

Both containers require the Unix-only profile. Only the publisher mounts
the QNAP `grafana-backups` claim. The [backup program](../../clusters/homelab/apps/grafana/backup.py)
caps capture file size at 256 MiB and reuses the private scratch path for
readback. It checks SHA-256, SQLite integrity, both delivery dashboards and
the DevLake datasource before replacing that UTC weekday's archive. The
publisher removes the local snapshot on exit. A verification failure leaves
the previous archive in place. Check the last successful Job and archive
time before upgrades. If the database outgrows scratch space, review local
disk capacity, file size and ephemeral storage limits together.

For recovery, mount the backup claim read-only and extract `grafana.db`
from the newest verified `grafana-day-1.zip` through `grafana-day-7.zip`
(Monday through Sunday) into isolated scratch space. Compare its SHA-256
with the ZIP comment and run SQLite `PRAGMA integrity_check`. Stop the
writer, preserve the current database and its journal files separately,
then install the verified database as UID 472, mode 0600, without stale
journals. Restore the original Grafana encryption configuration, resync the
chart and check `/api/health`, both dashboards and the datasource.

## DevLake delivery metrics

Grafana provisions [code survival](https://grafana.stinkyboi.com/d/main-survival)
and [delivery](https://grafana.stinkyboi.com/d/delivery-syncs) in Homelab.
Deploy the DevLake reader Secret before Grafana starts. The reader is optional
to keep existing dashboards available during recovery. Restart Grafana after
restoring the reader and check both dashboards for fresh samples. Revert the
Grafana provisioning change before retiring DevLake.

DevLake records Argo CD sync completions through its webhook plugin. A collector
lists only Events in the Argo CD namespace every 30 seconds. Each completion UID
and occurrence count identifies an observation for replay. Aggregated events
between polls and outages longer than Event retention can lose observations.
Historical syncs before the first retained Event use observed positive increments
of the Prometheus argocd_app_sync_total counter, excluding dry runs. Scrape time
approximates completion. Counter resets and initial values are excluded. These
rows have unknown revisions and do not count toward lead time. Failed syncs proxy change failures.
Recovery ends at the next successful sync of that app. Lead time measures the
deployed first-parent revision from commit on main to sync completion.

Hourly Git analysis follows first-parent diffs, including squash PR numbers,
text configuration, docs and symlinks. Edits end the original line lifetime.
Git-detected renames preserve unchanged lines. Windows include only old enough
cohorts. Kaplan-Meier half-life accounts for lines still present. Explicit
Authorship trailers and known AI co-authors indicate attribution. Everything
else stays unknown. Recheck using `python3 -B -m unittest` in the app directory.

The MySQL driver initializer installs the hash-pinned PyMySQL wheel from
NORA over ambient mTLS. Reconcile the NORA reader before restarting DevLake.
If the install fails, verify the pinned wheel through NORA with a fresh pip
cache and check both network policies. Keep direct registry access closed.

The API stays inside one Pod. Only Grafana can query the reporting schema over
the mesh. Recreate strategy protects the single MySQL writer. The retained
`devlake-mysql-local` claim uses `/var/lib/devlake-mysql` on acer. Network storage
stalled during initial schema creation. Preserve the old `devlake-mysql` NFS
claim separately. It has no production history. Native sidecars gate the API on
MySQL startup and the collector on API readiness to avoid startup races.
Mount the full claim and set the MySQL data directory to
`/var/lib/mysql/store/db`. The earlier subPath exposed a root-owned 0755
directory. The verify-data initializer checks the shared mount as the database
UID before MySQL starts. Verify deployment
readiness, the collector revision log, and new sync records after a known sync.
Before upgrades, take a consistent mysqldump of lake and reporting with routines,
events and triggers using the mounted root credential. Keep the dump and matching
DevLake Secret encrypted together outside Git. Use the
[QNAP capture procedure](../guides/application-recovery.md#devlake-encrypted-checkpoint)
before upgrades. No scheduled backup is configured.

For the running v1.0.3 backend use `--single-transaction --quick --skip-lock-tables`
and `--ignore-table=lake._devlake_locking_stub`. Preserve the stub definition
separately with `--no-data`. A full row dump waits on the backend's exclusive
lock. The [locking service](https://github.com/apache/incubator-devlake/blob/v1.0.3/backend/server/services/locking.go)
recreates this [lock target](https://github.com/apache/incubator-devlake/blob/v1.0.3/backend/core/models/locking.go)
at startup. Include the locking history and all other tables. Never release
the backend lock for a dump. Recheck this behavior on version changes.

For a database-only rehearsal, use a fresh socket-only instance with events
disabled. Restore the stub definition and both schemas. The `reporting.syncs`
view requires its `lake@%` definer even when queried as root. In isolated
scratch, a locked account with SELECT on `lake.cicd_deployment_commits`
suffices. Compare sync and cohort counts and latest timestamps with the
source snapshot. This test does not recover application credentials.

To restore, suspend reconciliation, stop the writer, preserve the old retained
PVC, restore the matching Secret and import both schemas into a clean initialized
MySQL instance before starting the backend and collector. Verify the newest
sync and cohort dates before resuming. Git history rebuilds from main. Expired
events require the dump. Revert the registration to roll back, retaining the
PVC and orphaned Secret.

## Pocket ID

[Private identity service](../runbooks/pocket-id.md) in `pocket-id`.
PostgreSQL and verified logical archives use separate retained claims.
The first enrollment listener is isolated from Tailscale. Existing apps
keep their current authentication until recovery and pilot testing.

## Istio chart ownership

The istio Application owns the base and mesh resources. Separate Applications
istiod, istio-cni, istio-ztunnel and istio-gateway each render one chart.
Image Updater writes the image parameter for each chart. Renovate tracks chart
versions. The gateway injector reads the proxy image from the Pod annotation.
