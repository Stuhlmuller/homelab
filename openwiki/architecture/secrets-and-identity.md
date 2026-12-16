---
type: architecture
title: "Secrets And Identity"
description: "SSM and External Secrets ownership, credential boundaries, Entra and Cordium identities, and application recovery access."
tags: [architecture, secrets, identity]
sources:
  - id: openwiki-source-23ac5bc03d1cee79a72b06af
    resource: repo://.github/workflows/mastodon-smtp-credential.yml
  - id: openwiki-source-664c834cf8c51093d63fbef4
    resource: repo://.github/workflows/openclaw-enterprise-model-credential.yml
  - id: openwiki-source-62b4804f94bc9a36375f5db0
    resource: repo://clusters/homelab/apps/external-secrets/cluster-secret-store.yaml
  - id: openwiki-source-58caddf8069d72479935ea1e
    resource: repo://clusters/homelab/apps/fleet/FREE-ENTRA.md
  - id: openwiki-source-1e65bc7abd9e63d10fcb87dc
    resource: repo://clusters/homelab/apps/fleet/GOOGLE-LOGIN.md
  - id: openwiki-source-c9627a5536c3972ce48bf57a
    resource: repo://clusters/homelab/apps/harbor/bootstrap.py
  - id: openwiki-source-64bca48d4f10b0676e24742b
    resource: repo://clusters/homelab/apps/harbor/externalsecret.yaml
  - id: openwiki-source-caccd49b346c867666da5f50
    resource: repo://clusters/homelab/apps/harbor/harbor-pull-secret.yaml
  - id: openwiki-source-9749edd762a130f624e47007
    resource: repo://clusters/homelab/apps/harbor/kustomization.yaml
  - id: openwiki-source-6d89464fbd512a9fe7a09d90
    resource: repo://clusters/homelab/apps/harbor/vulnerability-exporter.yaml
  - id: openwiki-source-8547ae9691c6849e109e322b
    resource: repo://clusters/homelab/apps/mastodon/runtime-externalsecret.yaml
  - id: openwiki-source-846efb58b681f5ac619edfd7
    resource: repo://clusters/homelab/apps/multica/runtime/bootstrap.py
  - id: openwiki-source-584942349e9deaf323c58e09
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/externalsecret.yaml
  - id: openwiki-source-9cb199d7fd0a511b7c7d689f
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/namespace.yaml
  - id: openwiki-source-489371bb6baef577dc131a87
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/postgres-tls.yaml
  - id: openwiki-source-0937bc5dca6b0bf79ccdb46a
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/rbac.yaml
  - id: openwiki-source-500c19e4044fe1088cd60c0d
    resource: repo://clusters/homelab/apps/openclaw-enterprise/values.yaml
  - id: openwiki-source-c0340a70f42e716d4daed12a
    resource: repo://clusters/homelab/apps/renovate/cache-init.cjs
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-6680389f3ee90f86c4c9a782
    resource: repo://clusters/homelab/apps/renovate/externalsecret.yaml
  - id: openwiki-source-ce0cca7cf82efeb87c709d2b
    resource: repo://clusters/homelab/apps/tailscale/ci-rbac.yaml
  - id: openwiki-source-e0d1dba87aa9213350b1234a
    resource: repo://docs/ci-cd.md
  - id: openwiki-source-0a6020a0918a65bec7f9d758
    resource: repo://docs/entra-terraform-provider.md
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://docs/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://docs/harbor-image-mirroring.md
  - id: openwiki-source-785c903805cb6f5a9ea9ae91
    resource: repo://docs/octelium.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://docs/openclaw-enterprise-rollout.md
  - id: openwiki-source-f19aa740c5d820d4dd28114e
    resource: repo://docs/operator-infrastructure.md
  - id: openwiki-source-2170f836209310971c5e7b70
    resource: repo://docs/secrets-aws-ssm.md
  - id: openwiki-source-b1ffa4114052aa5dfacab93d
    resource: repo://docs/talos-control-plane-maintenance.md
  - id: openwiki-source-c2916697314c2405c38ebc73
    resource: repo://IaC/terragrunt-catalog/modules/entra-google-workspace-federation/main.tf
  - id: openwiki-source-f9b9c190e30dec01f9ffe9c9
    resource: repo://IaC/terragrunt-catalog/modules/entra-owner-mail/main.tf
  - id: openwiki-source-5edf712b7916c34ad7d2c410
    resource: repo://IaC/terragrunt-catalog/modules/tailscale-access/main.tf
  - id: openwiki-source-9d870d4d05777e4847356500
    resource: repo://IaC/terragrunt-catalog/modules/tailscale-access/variables.tf
  - id: openwiki-source-1f0ad12bbff1986d64be6620
    resource: repo://IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl
  - id: openwiki-source-96fd4f3e569f8bc04da5259d
    resource: repo://IaC/terragrunt-catalog/units/operator/entra-stuhlmuller-pilot-user/terragrunt.hcl
  - id: openwiki-source-a4ff1ea3fe1e8ea4c41d8c7e
    resource: repo://IaC/terragrunt-catalog/units/operator/tailscale-access/terragrunt.hcl
  - id: openwiki-source-856035e595a8b9b128dcb0a8
    resource: repo://scripts/ci/openclaw-enterprise-journal-operator.py
  - id: openwiki-source-cfb569f646f8b7c98a134fdf
    resource: repo://scripts/ci/platform-maintenance-credentials-test.py
  - id: openwiki-source-379810dcab1205ffb941d2cb
    resource: repo://scripts/ci/platform-maintenance-stage.sh
  - id: openwiki-source-d2206c7f78c1ec59c3551c13
    resource: repo://scripts/config/openclaw-enterprise.json
  - id: openwiki-source-13711977c9ca794932b4c8ee
    resource: repo://scripts/config/platform-maintenance.json
  - id: openwiki-source-87a43c568d1aa897dc611cdf
    resource: repo://scripts/config/tailscale-policy.json
  - id: openwiki-source-45a27dbbec11da74be9f5497
    resource: repo://scripts/fleet-google-login.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-ba849f5dbd0942cee0b0087d
    resource: repo://scripts/network-policy-ownership.py
  - id: openwiki-source-7941d9a35910fdb69c63e9c1
    resource: repo://scripts/openclaw-enterprise-bind-installation.py
  - id: openwiki-source-fdfe98760ed73d2ac287a83c
    resource: repo://scripts/openclaw-enterprise-startup.py
  - id: openwiki-source-447d6bc69ac6883500089232
    resource: repo://scripts/platform-maintenance-credentials.sh
  - id: openwiki-source-43db0977cfa60875fd0350f6
    resource: repo://scripts/talos-harbor-mirror-credential.py
  - id: openwiki-source-b4d9581a96236cc288a1836f
    resource: repo://scripts/talos-harbor-mirrors.py
  - id: openwiki-source-a44b67b396abfe9ddff04314
    resource: repo://docs/exec-plans/active/renovate-in-cluster.md
  - id: openwiki-source-111e7fc5206f50a28e4daf9c
    resource: repo://specs/005-retire-public-app-dns/contracts/cutover.md
generated: { by: "codex", at: "2026-10-30T00:29:31.345Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# Secrets And Identity

[Media backups](../../docs/media-cloud-backup.md) use a dedicated IAM Roles
Anywhere trust anchor and exact certificate subject/issuer conditions. A
24-hour cert-manager leaf certificate obtains at most one-hour AWS sessions;
Restic refreshes them through the official signing helper. The root CA and
stable Restic encryption password live in enforced encrypted operator state
and named Kubernetes Secrets, not in Git or the backup container's environment.
The ordinary GitHub deployment role retains no authority to create these IAM
identities; an existing federated administrator applies the operator unit.

## Boundary

The retired Octelium client, native, and storage namespaces lost Argo CD
destination access and use of the shared SSM ClusterSecretStore. The legacy
public registration keeps its existing project destination while Mastodon
still declares it as a dependency. The `public-tunnel` and `cordium-runners`
namespaces remain on the shared-store allowlist. The Cordium runner workload
and its ExternalSecret are retired. The SSM parameters and backup objects
stay in their existing stores.

The SSM reader module reserves the previous policy positions of the four
retired Octelium and Cordium grants. Revocation removes their ARNs while
keeping active readers assigned to the same policies during apply. See the
[SSM reader policy notes](../../docs/secrets-aws-ssm.md).

This public repo may commit secret references, ExternalSecret names, SSM
parameter paths, non-secret defaults, encrypted material, and templates. It must
not commit secret values, kubeconfigs with private credentials, Talos secrets,
raw certificates, tokens, private SSH keys, or private keys.

Runtime app secrets are pulled from AWS SSM Parameter Store by External
Secrets. External Secrets itself uses a Kubernetes Secret created through the
`IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth` Terragrunt stack
after placeholder SSM parameters exist and real credential values are injected
outside git.

All three [External Secrets components](../../clusters/homelab/apps/external-secrets/values.yaml)
use their existing digest through Harbor and prefer the existing
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` nodes during Cilium staging.
Other nodes remain eligible. The credential contract and resource requests
are unchanged. All three components still request zero
memory, so only measured physical usage can be recovered on
`zimaboard-2`, not scheduler reservations. Verify the replacement's actual node
before counting any gain.

The [External Secrets traffic rules](../../clusters/homelab/apps/external-secrets/networkpolicy.yaml)
close both directions for the namespace. All three identities can reach the
Kubernetes API. Only the reconciler gets CoreDNS and HTTPS to the regional
[Parameter Store endpoint](../../clusters/homelab/apps/external-secrets/cluster-secret-store.yaml).
Only the webhook receives API server calls on TCP 10250. Cross-node calls
can arrive from the control plane tunnel address. The additional ingress
rule requires the [control plane node identity](../../clusters/homelab/platform/cilium/README.md#identify-control-plane-webhook-traffic).
Verify admission increases the corresponding policy counter and workers
do not match. Keep the chart accounts distinct. Before enforcement, verify fresh
ExternalSecret refresh times, a Ready shared store and Cilium DNS learning.
If a required path fails, revert the policy change through Git and confirm
that reconciliation resumes. Leave existing targets and credentials intact.

Cold bootstrap and registry outages use the [manual ESO recovery path](../../docs/repo-rules.md#external-secrets-bootstrap-and-disaster-recovery):
render the same verified chart and current tag/digest with all three repositories
overridden upstream, using independent trusted transport or verified offline
cache for the exact recovery reference. Hold Argo during recovery and change
only failed components on an existing cluster, keeping healthy ones intact.
Restore the selected components to Harbor and verify admission and
reconciliation before releasing the hold. Upstream GHCR provenance comes from
the catalog, retaining the current main tag even when normal values use Harbor.

The main reconciler runs one replica. The previous controller did not elect
a leader, so `Recreate` prevents overlap. [#2605](https://github.com/Stuhlmuller/homelab/pull/2605)
established Argo ownership of both rolling fields without replacing the Pod.
A direct switch previously failed because the API kept those defaults.
Verify the server dry run removes both fields before changing strategy. Native `leaderElect: true` uses the existing namespaced election
Role/RoleBinding without RBAC changes. Existing Secrets and the separate
admission backend stay available while refreshes briefly pause. Require a
freshly renewing Lease owned by the new Pod and a newer successful
ExternalSecret refresh to prove the controller is active.
Keep `Recreate` and election during image-source/placement rollback. Stop if
dependent credential lifetimes cannot tolerate replacement or leader acquisition.

Before rollout, verify the exact Harbor image is available and the destination
has measured headroom for overlap. The webhook explicitly keeps one surge Pod
and zero unavailable Pods with one replica; the certificate controller retains
the equivalent RollingUpdate defaults. Their existing `/readyz` probes gate
replacement. The webhook checks its TLS certificate, but readiness alone does
not prove admission continuity. Sample server-side SecretStore and
ExternalSecret validation through old-Pod termination; require a Ready webhook
endpoint throughout, current CA bundles, the certificate controller Ready and
continued ExternalSecret reconciliation. Stop on degradation; revert the
placement and image source through a protected PR, retaining the same digest
and all existing Secrets and CRDs.

During [#2602](https://github.com/Stuhlmuller/homelab/pull/2602), one
ClusterSecretStore dry run returned HTTP 503 while the previous webhook Pod
terminated. Both admission probes passed in 35 subsequent rounds. Keep the
webhook stable during reconciler maintenance. Before the next webhook change,
prove graceful shutdown through endpoint retirement and repeat both probes
through the transition. Preserve fail-closed admission.

SSM SecureStrings now use AWS-managed `alias/aws/ssm` in `us-west-2`, selected
by `runtime_kms_key_id` in `IaC/root.hcl`. The OpenTofu client-side state key
remains `alias/homelab-opentofu` in `us-east-1`. See
[State Encryption](../operations/state-encryption.md) for state-bucket ownership and confidential
recovery archive retention.

## Tailscale provider foundation

The operator-only [Tailscale access module](../../IaC/terragrunt-catalog/modules/tailscale-access/main.tf)
owns policy, DNS, settings, contacts, and scoped CI identities and auth keys
through provider 0.29.2. Review the complete policy so an apply preserves
unrelated access. Funnel permission is limited to `tag:homelab-funnel`.
CI tags receive explicit grants.

A private administrator OAuth client authenticates the local provider. The
Kubernetes operator's SSM-backed client remains separate and has no tailnet
administration scopes. Encrypted state and private saved plans retain their
existing KMS boundary. Personal devices and controller-generated Kubernetes
device IDs are not owned by this module.

Hosted Tailscale Action jobs use separate plan and production OIDC audiences,
tags, and environment values of `TS_OIDC_CLIENT_ID`. The operator module
declares their trust contract and retains the older plan, apply and Cordium
auth-key resources. No current hosted workflow consumes the signed production
`TAILSCALE_AUTH_KEY`. [Harbor Mirror](../../docs/harbor-tailscale-production.md)
uses the production GitHub OIDC identity and shared apply tag. The old plan and
Cordium auth keys also have no current hosted workflow consumer.
Use the [CI access runbook](../../docs/ci-cd.md#kubernetes-ci-access) to verify
enrollment and authenticated access on the intended job.

The Tailscale operator API proxy maps node tags to Kubernetes groups. Plan can
read resources, including Helm release Secrets, and submit Argo Application
dry-run writes. A fail-closed admission policy rejects its non-dry-run writes.
Apply retains cluster administration for bootstrap and RBAC ownership;
Cordium has no Kubernetes binding. Verify authenticated plan/apply and denial
checks over the declared operator proxy.

The [prepared API Service policy](../../docs/networking-tailnet-ingress.md#prepared-ci-api-service-policy)
adds plan/apply TCP 443 to `svc:homelab-ci-api`. The operator owns the
dedicated `tag:homelab-ci-api`, which auto-approves hosts for that exact Service
only. Explicit ProxyGroup tags must replace the general `tag:k8s` default.
There is no raw-device CI grant, route/exit-node approval or new proxy outbound
authority. Remove the three machine sources from the wildcard before
enrollment. Explicit member destinations preserve the existing LAN, exit
node, member devices and named tags while excluding the dedicated proxy
devices and Service. Verify both paths with private owner-specific tests. The broader apply grants and hosted
Renovate policy stay [inactive](../../scripts/config/tailscale-policy-staged.json).
The policy creates no Service and changes no current endpoint or
Kubernetes authorization. Protected policy acceptance precedes separately
reviewed enrollment, signing, authentication/denial checks and endpoint cutover.
Keep the old proxy online for rollback. Offline tests prove source boundaries,
not live policy acceptance or availability.

The tailnet resolver uses the declared `traefik-private` hostname annotation.
Routine verification follows the [current ingress runbook](../../docs/networking-tailnet-ingress.md#direct-resolver-verification).
The earlier public DNS retirement used the scoped cert-manager Cloudflare
token and the fixed 26-name non-apex inventory. The
[cutover contract](../../specs/005-retire-public-app-dns/contracts/cutover.md)
records that procedure and its preservation of public apex, mail and DNS-01.


## AWS SSM Pattern

- Public parameter prefix: `/homelab/<app>/<name>`
- Region: `us-west-2`
- Runtime secret values live outside git.
- ExternalSecret namespace access is constrained by the `aws-ssm`
  ClusterSecretStore namespace allow-list.
- Add a namespace to that allow-list in the same change that adds its first
  ExternalSecret.
- The External Secrets IAM reader keeps exact parameter ARNs in sorted,
  deterministic customer-managed policy chunks of at most 25 names; it does
  not use a `/homelab/*` wildcard.
- Reader policy preconditions enforce AWS IAM's 6,144-character limit per
  customer-managed policy and 10 managed policies per group. The expanding
  parameter list is not split into group inline policies because their combined
  aggregate limit is 5,120 characters; the existing fixed-size inline policy
  retains only exact KMS-key permissions and is updated after the managed
  policies are attached.

Renovate reuses its existing GitHub App. External Secrets projects the two
SSM SecureStrings as files every five minutes. The initial transfer's temporary
exact-scope OIDC role was retired after verification. Use the [credential
procedure](../../docs/operator-infrastructure.md#renovate-app-credential-transfer-and-role-retirement)
for rotation and the [Renovate runbook](../../docs/renovate.md) for current
recovery steps. The [migration plan](../../docs/exec-plans/active/renovate-in-cluster.md)
records the App permission exception, transfer evidence and writer cutover.

The dormant [hosted Renovate relay](../../clusters/homelab/apps/traefik/renovate-registry-candidate/README.md)
proposes separate Tailnet Lock-signed enrollment for an ephemeral hosted
runner and a persistent registry relay. The runner would receive its
credential through the companion repository's main-only `renovate-production`
environment and reach only the dedicated registry tag on TCP 443. The relay's
Kubernetes Role grants `get`, `update`, and `patch` on a single pre-created
state Secret. Only the Tailscale container mounts the projected token. A
separate activation must provision the signed credentials and state Secret,
bind the protected workflow, and verify the signed node survives a restart.

The operator-owned External Secrets permissions boundary denies direct
temporary-session requests using `aws:TokenIssueTime` only when
`aws:ViaAWSService` is false. SSM must still forward the caller's authorization
to KMS for SecureString decryption; excluding this AWS service hop from the
deny does not grant any new action or resource. Exact reader policy ARNs and
the existing boundary Allow statements still apply. On 2026-08-30, the broader
deny caused `cordium-agent-auth` refreshes to fail at `kms:Decrypt`. The
administrator applied the reviewed single-update plan from
`IaC/homelab/us-west-2/operator/github-actions-role-policy`; Cordium's scheduled refresh succeeded
at `2026-08-30T16:56:48Z`. The native policy regression checks all four direct
and forwarded request contexts, retaining direct temporary-credential denial.
The current repair procedure uses a new periodic refresh of
`public-tunnel/public-tunnel-cloudflared-credentials` through the same shared
store. Require a Ready condition and refresh time after the apply, as shown in
the [operator runbook](../../docs/operator-infrastructure.md#full-unit-reconciliation).
See [AWS forward access sessions](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_forward_access_sessions.html)
and [ViaAWSService](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html#condition-keys-viaawsservice).

### Dormant OpenClaw Enterprise boundary

The declared but unapplied [Enterprise foundation](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise-foundation/README.md)
prepares restricted `openclaw-system` and external `openclaw-agents` namespaces.
The `aws-ssm` store allow-list includes both; eight `OnChange` ExternalSecrets
project only exact `/homelab/openclaw-enterprise/` parameters and retain target
Secrets on deletion. The model key remains a placeholder until the protected
workflow supplies a distinct OpenRouter key. These declarations do not prove
materialization or authorize activation.

`occ-database` templates separate `application-url` and `migration-url` keys
from generated app and migrator passwords. Both URLs name the private
`occ-postgres` Service and require `sslmode=verify-full` with the retained
`occ-postgres-root` CA at `/etc/openclaw/database-ca/tls.crt`; the admin
password is a separate target. cert-manager declares that CA and a server
certificate for the Service DNS name. The dormant PostgreSQL StatefulSet and chart consumers are declared; storage
prebinding, recovery acceptance, and live TLS verification remain pending.

The separate dormant [application candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise/README.md)
uses a versioned immutable `occ-installation-startup-*` Secret for reviewed,
non-secret `installation.yaml` bytes. Its exact SHA-256 is bound in Helm values.
A protected exact-`main` workflow can create and reread only that fixed Secret
after the foundation namespace exists; this PR does not run it. The initial
Secret has no installation ID. The source-only
[`bind-installation.py`](../../scripts/openclaw-enterprise-bind-installation.py)
attests both Ready controller Pods and the returned `GET /installation` ID,
then patches only the Secret annotation with UID/resource-version guards and
readback. The standalone binding workflow has been retired.
SSM-backed model, database, auth, and gateway credentials remain separate from
these startup bytes.

The staged [journal operator](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw-enterprise-operator/README.md)
has a dedicated ServiceAccount with automatic token mounting disabled. Its
one-shot Job projects a short-lived token and CA for the fixed Kubernetes API;
read-only RBAC can GET only the exact reviewed Installation Secret and selected
workload proofs. Reconcile and stop require the chart's bootstrap service key
as a UID-1000-owned `0600` file on the retained bootstrap claim. The disabled
operator configuration retains UID 10001 until ownership proof permits its
reviewed switch to 1000. The bundle
is not registered in Argo CD, that file ownership is unproved, and the operator
gate remains disabled; these permissions are source intent, not live access.

## Identity Notes

- The public OpenWiki viewer uses its own `openwiki-viewer` ServiceAccount with
  token automount disabled on both the account and Pod. It has no dedicated RBAC binding.
  The public-tunnel Cloudflared connector serves its static content.
  The viewer denies egress.
  [Deployment identity](../../clusters/homelab/apps/openwiki/deployment.yaml)
  and [ServiceAccount](../../clusters/homelab/apps/openwiki/serviceaccount.yaml).
- Deluge uses separate tokenless ServiceAccounts without RBAC bindings for the
  configuration backup, restore verification, and downloads directory setup.
  [ServiceAccounts](../../clusters/homelab/apps/deluge/serviceaccounts.yaml).
- Radarr and Sonarr each give their configuration backup and directory hook
  separate ServiceAccounts with token automount disabled and no RBAC bindings.
  [Storage and recovery details](../../docs/storage-nfs.md#radarr-and-sonarr-configuration-recovery).
- Media PostgreSQL backup and restore verification use separate ServiceAccounts
  with token automount disabled on the accounts and Pods and no RBAC bindings.
  [Scheduled recovery isolation](../../docs/storage-nfs.md#media-postgresql-restore-isolation).
- The QNAP PVC canary reader and writer use separate tokenless ServiceAccounts
  without RBAC bindings. [QNAP PVC canary](storage-and-state.md#qnap-pvc-canary).
- Fleet uses five generated `/homelab/fleet/` SSM values: database user/root
  passwords, Redis password, a stable 32-byte server encryption key and initial
  administrator password. Namespace `fleet` has a scoped store/policy contract.
  Separate mounted Secrets keep the root password out of Fleet and the admin
  password in the [manual setup Job](../../clusters/homelab/apps/fleet/bootstrap-job.yaml).
  Follow the [operator procedure](../../docs/repo-rules.md#fleet-first-administrator)
  with the current [setup code](../../clusters/homelab/apps/fleet/bootstrap.py).
  Routine syncs run the backup hook without invoking account setup. APNs and
  platform signing identities still require their provider setup. Preserve them
  with the database and server key. See the [Fleet runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md).
  The repository-owned `scripts/fleet-download-apple-csr.py` prepares Apple's
  vendor-signed CSR using the initial administrator Secret without printing
  credentials. Its first request creates encrypted SCEP/APNs keys in MySQL;
  preserve that database with the server encryption key. The public CSR goes
  to Fleet's signing service; the operator must still issue the APNs certificate
  through their Apple account and upload it in Fleet before device enrollment.
  Its `--certificate` mode performs first activation through Fleet's APNs setup
  API, refuses to overwrite an enabled integration, verifies enabled state and
  certificate metadata, and revokes its session. Certificate renewal remains
  the documented Fleet UI flow using the same Apple account. APNs material
  stays encrypted in MySQL and outside git.

- Fleet-managed Mac Google login stages a separate operator-only
  `/homelab/fleet/google-oauth` SecureString. It is excluded from External
  Secrets: the [XCreds operator](../../scripts/fleet-google-login.py) reads the
  dedicated OAuth client privately and delivers a host-scoped MDM profile only
  after protected merge and deployment. The current Fleet administrator
  password comes from an owner-only file after bootstrap rotation. Email-claim
  username mapping, local login fallback, and FileVault acceptance are explicit
  pilot checks. Remote profile removal requires verified native login and an
  explicit operator attestation; see the
  [Google login runbook](../../clusters/homelab/apps/fleet/GOOGLE-LOGIN.md).

- Argo CD SSO uses the `argocd-oidc-sso` ExternalSecret for the upstream OIDC
  issuer compatibility copy, client ID, and client secret. Dex startup uses the
  literal Microsoft Entra issuer committed in
  `IaC/homelab/us-west-2/bootstrap/argocd/terragrunt.hcl` so a placeholder SSM value cannot stop
  provider discovery. Microsoft Entra group authorization is a token-claim
  behavior, not a requested OAuth scope: keep Dex scopes to `openid`,
  `profile`, and `email`, configure Entra to emit the `groups` claim for Argo
  CD RBAC, and keep `insecureSkipEmailVerified: true` because Entra may omit
  the `email_verified` claim. Dex maps the existing administrator's immutable
  Entra object ID using `userIDKey: oid`; Argo CD v3 binds that federated user
  ID directly to `role:admin`, then evaluates group claims. It does not use a
  mutable email value for authorization, so the exact-UPN Mac PSSO pilot cannot
  inherit Argo CD administration from a matching email address.
- Argo CD's `harbor-helm-repository` ExternalSecret uses the existing
  `/homelab/harbor/mirror-robot-pull-password` to authenticate OCI Helm pulls
  from `harbor.stinkyboi.com/mirror/helm`. Keep it Ready before switching chart
  sources; `OnChange` rotation requires a reviewed manifest change.
- [Argo CD Image Updater](../../docs/argocd-image-updater.md) runs one replica
  with native Argo CD write-back. The
  proposer/promoter GitHub App credential lane remains unprovisioned; no private
  key is committed and no runtime Secret is enabled. When provisioned, proposer
  access is limited to the proposal branch and promoter access is limited to the
  reviewed production workflow. Existing tombstone SSM paths remain separate
  until the fresh identities and reader grants are reviewed. Private Harbor
  proxy lookup derives the project-matched Secret name in `argocd` for the
  three exact proxy projects. The fourth reader, `harbor-homelab-pull`,
  uses the existing pull-only account for the homelab project. Signed
  enrollment also requires the [public verifier](../../docs/repo-rules.md#harbor-image-verification-key).
  The pinned chart grants the controller
  service account Secret reads through a namespace-scoped Role. These
  controller credentials do not enroll workloads or replace a workload's own
  pull Secret. See
  [Image Automation](../runbooks/image-automation.md) and
  [AWS SSM Secret References](../runbooks/secrets-aws-ssm.md).
- Grafana Microsoft Entra SSO is managed through
  `IaC/homelab/us-west-2/apps/grafana/azuread`. Before its one-year credential
  expires, follow the [Grafana rotation runbook](../../docs/secrets-aws-ssm.md#rotate-the-grafana-entra-client-secret).
  Keep both Entra credentials valid while a reviewed ExternalSecret metadata
  change refreshes the `OnChange` Secret and a subsequent chart Pod annotation
  change restarts Grafana. Verify a fresh Entra sign-in before credential
  retirement.
- Entra provider identities are operator-owned Terraform resources under
  `IaC/homelab/us-west-2/operator/azuread-ci-identities`. Separate plan/apply applications trust
  only their exact protected GitHub environments; no client secret, paid license
  or CI self-grant permission is configured. Stable application ownership
  preserves the human administrator when switching provider identities. GitHub
  environment protection remains owned by `Stuhlmuller/github-iac`. Follow the
  [provider runbook](../../docs/entra-terraform-provider.md) for the bootstrap,
  permission limits and independent CI OIDC acceptance gates.
- Alertmanager owns notification delivery credentials for Grafana-managed
  alerts. The Prometheus app materializes the
  `alertmanager-discord-webhook` ExternalSecret in `monitoring`, sourced from
  `/homelab/grafana/discord-webhook-url`. Grafana routes alerts to the
  in-cluster Alertmanager contact point. External Secrets renders the Discord
  URL into Alertmanager's runtime config Secret because the Operator schema has
  no Discord URL-file field. Both routing layers repeat unresolved alerts
  hourly before Alertmanager sends the resolved notification. Alertmanager
  groups by alert name and namespace so pod-level incident fan-out does not
  exhaust Discord's webhook rate limit. Its bounded Discord template reports
  only status, alert name, namespace, and counts, avoiding oversized grouped
  payloads. Grafana
  provisioning deletes
  the retired `homelab-discord` and `homelab-openclaw-alert-hook` receiver UIDs
  so persisted Grafana PVC state does not keep retrying removed integrations.
  OpenClaw separately receives its hook token through `openclaw-secrets` as
  `GRAFANA_ALERT_HOOK_TOKEN`; bootstrap
  expands and JSON-encodes that runtime value before writing `hooks.token`,
  because OpenClaw rejects SecretRef objects for that hook-token surface.
  Alertmanager does not call the hook because its standard webhook body lacks
  OpenClaw's required `message` field.
- Tailscale operator OAuth uses the `tailscale-oauth` ExternalSecret and the
  target Secret `operator-oauth`. A repo-owned one-shot helper creates an
  operator client through the Tailscale keys API using a separate Owner/Admin
  API key file, verifies its `devices:core`, `auth_keys`, `services` scopes and
  `tag:k8s-operator`, then stores the pair in the existing SSM SecureStrings.
  Its private receipt makes partial SSM writes resumable from current `main`
  when the original commit is an ancestor and the rotation helper, consumer
  manifests, tailnet policy, and SSM authority still match. Receipts from the
  original helper can also resume if the exact AWS and Tailscale operation
  is unchanged. Preserve the original receipt when a contract changed or the
  creation result is uncertain. Review the owning change and reconcile the
  incomplete credential pair before refreshing the
  Kubernetes Secret. This ExternalSecret uses `OnChange`, so a reviewed
  metadata revision must refresh the target Secret before a separate operator
  pod-annotation revision restarts the chart's mounted-Secret consumer.
  The staged ingress canary's `tag:homelab-ingress-canary` still needs a
  reviewed tailnet policy ownership delegation to `tag:k8s-operator` before
  activation. See
  [the rotation runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/tailscale/README.md).
- The former Cordium configuration hook read `/homelab/cordium/agent-auth-token`
  through `cordium-agent-auth`. The reader and hook are retired. Leave the
  retained token slot unseeded on fresh installs. The [historical Cordium runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/cordium/README.md)
  records the former genesis identity and UID-guarded cleanup.
- The retired GitHub Actions runner no longer consumes an SSM registration
  token. `/homelab/github-actions-runner/registration-token` remains declared
  and adoptable only as an OpenTofu state tombstone because the production
  policy rejects SSM parameter deletion. It is excluded from the External
  Secrets reader IAM policy. Remove it only with a reviewed
  repository-owned state and secret-retirement workflow.
- Bazarr's configure init container reads `config.xml` from the `active`
  directories of the `sonarr-config-qnap` and `radarr-config-qnap` claims.
  Both mounts are read-only and confined to that init container. The directory
  mounts preserve the earlier Talos workaround for individual file mounts.
  Bazarr retains the keys in its private local config volume, and its config
  backups contain the keys. Keep those backups private. The browser UI at
  `https://bazarr.stinkyboi.com` relies on the Tailscale private Traefik listener
  for access. See the [Bazarr mounts](../../clusters/homelab/apps/bazarr/values.yaml)
  and [configure script](../../clusters/homelab/apps/bazarr/bootstrap.py).
- Cleanuparr's PostSync init container uses QNAP guest UID 65534 to read the
  two active Arr config files through read-only mounts. A bounded read-only
  PostgreSQL query retrieves the single enabled Deluge client's password,
  which Sonarr's HTTP API masks. The UID/GID 1000 reconciler mounts only the
  two API keys and Deluge password from a memory-backed volume. Its generated
  administrator credentials persist in the private config claim and backups.
  The private Traefik route blocks first-account setup.
  See the [Cleanuparr runbook](../../clusters/homelab/apps/cleanuparr/README.md).
- Dispatcharr's dedicated PostgreSQL password is generated at
  `/homelab/media-postgres/dispatcharr-app-password` and rendered by
  `dispatcharr-postgres-env`; IPTV provider credentials and playlist URLs
  remain operator-configured and must not be committed.
- Multica uses generated `/homelab/multica/jwt-secret`,
  `/homelab/multica/postgres-password`, and six-digit
  `/homelab/multica/dev-verification-code` values. ExternalSecrets in `ai`
  render the database credentials into `multica-secrets` and backend credentials
  plus the fixed code into `multica-backend-secrets`, both with
  `refreshPolicy: OnChange` and `deletionPolicy: Retain`. The new backend Secret
  prevents starting before the fixed code is present; PostgreSQL retains its
  original Secret. Rotate generated JWT and PostgreSQL values through
  the committed `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl`
  catalog source and regenerated `IaC/homelab/us-west-2/shared/aws-ssm-parameters` OpenTofu stack;
  do not hand-edit
  `/homelab/multica/postgres-password`, because future applies restore the
  repository-owned generated value. PostgreSQL password rotation also requires
  the database-role procedure in [AWS SSM Secret References](../runbooks/secrets-aws-ssm.md) before rolling
  consumers, since changing SSM alone does not update the retained PostgreSQL
  role on an initialized PVC. Preserve the target Secret and PostgreSQL PVC
  during rollback unless intentionally rebuilding the instance. The backend
  uses `APP_ENV=development` to accept the private fixed code without email
  delivery. The browser and desktop use the canonical HTTPS host through
  [private Traefik](../../clusters/homelab/apps/traefik/route-config/routes.yaml).
  Anyone with route access and the fixed code can impersonate existing Multica
  users. Keep the route limited to trusted operators and restore production
  authentication before regular multi-user use.
  The server runtime uses only the fixed-code key in an init container to
  bootstrap a 90-day Rodman PAT, then retains that PAT privately on its own
  local PVC. The pinned daemon asks the backend to renew that token in place
  when seven days or less remain; revoked or expired tokens fail startup rather
  than silently creating a replacement. A Ready daemon starts the renewal loop
  but does not prove a successful renewal; verify expiry metadata during the
  eligible window without exposing token material. The main container retains
  its own profile and mounts the dedicated `multica-litellm` token as a read-only
  file for model access. The committed OpenCode configuration routes through
  LiteLLM; no ChatGPT/Codex OAuth runtime is configured. It does not mount the
  backend JWT, database password, fixed code, or upstream OpenRouter key.
  This remains a trusted operator runtime because tasks can read that profile.
  Its dedicated ServiceAccount has no Kubernetes token and receives explicit
  Istio access only to the Multica backend.
  The [PostgreSQL policies](../../clusters/homelab/apps/multica/postgres.yaml)
  close ingress and egress by default. Cilium selects the backend and database
  by namespace, component, instance, application and service account for
  HBONE on TCP 15008. [Istio](../../clusters/homelab/apps/multica/authorizationpolicy.yaml)
  requires strict mTLS and limits database access to TCP 5432. Both workloads
  still use `ai/default`, so Istio alone cannot distinguish the backend from
  other users of that account. Keep the component selectors when migrating to
  dedicated accounts. Update the matching Cilium selectors in the same release.
- NOFX uses generated `/homelab/nofx/jwt-secret`,
  `/homelab/nofx/data-encryption-key`, and
  `/homelab/nofx/rsa-private-key` values. The RSA key is a 2048-bit PEM key
  generated through the shared SSM parameter module and enables browser-side
  transport encryption without committing key material.
  Its private maintained images use the read-only Harbor robot through the
  namespace-scoped `harbor-pull` Secret, referenced only by `imagePullSecrets`.
  The retained GHCR recovery path uses a separate, externally issued
  `/homelab/nofx/ghcr-read-token`. The protected `NOFX Registry Credential`
  workflow validates a dedicated classic PAT with only `read:packages` before
  updating that exact SecureString. `nofx-registry-auth` refreshes every five
  minutes and renders a kubelet-only Docker config Secret. A GHCR rollback must
  switch image references and pull Secret together after authenticated pulls
  and a fresh successful Secret refresh. Bootstrap
  PR #1031 retained upstream images while establishing this credential path;
  see the [private-image runbook](../../docs/nofx-private-images.md).
- The former Octelium client bridge read `/homelab/octelium/client-auth-token`
  through `octelium-client-auth` and rendered a versioned target Secret. The
  bridge and reader are retired. Leave the retained token slot unseeded on
  fresh installs.
  Before the public connector handoff, Octelium access used the
  `octelium-public-cloudflared-credentials` ExternalSecret in
  `octelium-public`, sourced from
  `/homelab/octelium/cloudflare-tunnel-credentials-json` and
  `/homelab/octelium/cloudflare-tunnel-id`. The Cloudflare Tunnel credential
  and UUID were provisioned outside Git. The canonical mesh DNS helper uses the scoped
  cert-manager token. The n8n and Policy Bot Funnel registrations keep their
  existing credentials and require fresh delivery evidence when changed.
  Token values stay outside Git and workflow output.
  The [shared public connector](../../clusters/homelab/apps/public-tunnel/README.md)
  reads its credential pair through the `public-tunnel-cloudflared-credentials`
  ExternalSecret. The handoff copied the tunnel identity to write-only
  SecureStrings under `/homelab/public-tunnel/` before the legacy connector
  was removed. A fresh install creates the destination slots and provisions
  the matching credential and UUID directly. Existing installs preserve the
  stored values by keeping write-only version `1`.
  Octelium portal login previously used Microsoft Entra OIDC. Its existing
  `IaC/homelab/us-west-2/apps/octelium/azuread` unit retires the dedicated
  application and password after native retirement. Four SecureString
  parameters keep their state addresses and values for retention.
  Before December 2026, GitHub Actions used `OCTELIUM_CI_AUTH_TOKEN` for the
  clientless `homelab-ci` and `kubernetes-api-ci` binding. The
  `homelab-ci-kubeconfig` Secret also backed the former private
  `kubernetes-api.homelab` Service. The production Talos inspect job had a
  separate `OCE_OCTELIUM_CLIENT_AUTH_TOKEN` for `talos-api-ci.homelab`.
  Run `39362087271` stopped before Talos connection with missing inputs.
  These transports and the standalone upgrade workflow are retired. The old
  role-specific upgrade configs remain in historical script paths.

  The Cilium route preflight uses the production Tailscale identity for
  Kubernetes and a locally issued, one-hour Talos `os:reader` client over
  the verified subnet route. The operator provisions and removes
  `CILIUM_TALOSCONFIG_B64` for each [protected run](../../docs/repo-rules.md#cilium-route-preflight).
  Operator access remains in the [Talos runbook](../../docs/talos-control-plane-maintenance.md#operator-talos-access).
  The dormant firewall cleanup lane keeps capture, approval, attempt, and
  completion evidence in the private versioned maintenance bucket. The owner
  reviews the full capture outside public logs and supplies its exact digest
  to a fresh protected approval run. That run verifies the owner actor, live
  snapshot, absent fixture namespace and workloads, exact reviewed canary Pod
  inventory, and current `main` before writing an
  immutable receipt under the capture run ID. Partial deletion needs a new
  capture and approval, including when no owned objects remain.
- The retired private catalog dispatch used `OCTELIUM_CATALOG_AUTH_TOKEN`
  for the focused `homelab-catalog-ci` identity, with one authentication and
  explicit revocation. The [retirement record](https://github.com/Stuhlmuller/homelab/issues/2307)
  tracks the credential and legacy Service cleanup.
  The former `octelium-storage-auth` reader materialized the generated
  Octelium PostgreSQL and Redis passwords. The shared reader policy excludes
  both passwords, the Cordium agent token and the Octelium connector token.
  Retain the parameters and encrypted state for authorized recovery.
  Cloudflare Tunnel and Bazel cache keep separate active grants.
  Octelium Enterprise license material, if required for commercial or
  production use, also stays outside git; add only a safe SSM or
  ExternalSecret contract in a future change if the package needs one.
- The GitHub Actions AWS OIDC apply role is an operator-owned bootstrap
  identity. `IaC/homelab/us-west-2/operator/github-actions-role-policy` owns the existing
  `Github-TF-State` role's trust policy and additive SSM reader-policy lifecycle
  grant. Trust is limited to `homelab-plan`, `homelab-production`,
  `github-iac-plan`, and `github-iac-production`. Apply trust changes only with
  a reviewed administrator session and the single-role saved-plan gate in
  `docs/operator-infrastructure.md`; the first rollout must import the existing role
  before planning. CI must not traverse `IaC/homelab/us-west-2/operator` or gain permission to
  replace its own attachment. The
  grant is bounded to policy slots `00` through `09` and the exact
  `homelab-ssm-parameter-readers` group, plus metadata-only `kms:DescribeKey`
  on the resolved current runtime-secret key. The September 29, 2026 Langfuse
  apply reached SSM refresh but its identity policy still covered only the old
  runtime key. The correction reuses the operator-owned policy and attachment;
  it adds no cryptographic or key-administration permission. Apply only the
  reviewed single-policy saved-plan update through
  [the operator runbook](../../docs/operator-infrastructure.md#full-unit-reconciliation),
  never CI self-administration; stop on unrelated drift. On September 30, 2026
  PDT (October 1 UTC), the saved plan applied and a fresh full-unit plan was a
  no-op; CI simulation allows only `kms:DescribeKey` on the current SSM key,
  with `kms:Decrypt` and `kms:ScheduleKeyDeletion` implicitly denied. The unit also adopts
  `external-secrets_aws-ssm-auth`, removes direct user policies, and caps it
  with an operator-owned boundary that allows only homelab SSM reads and
  runtime-secret KMS decrypt/describe access. The boundary denies direct
  temporary STS requests while preserving SSM's AWS-managed KMS calls, and the
  reader policy excludes the two parameters that hold
  this user's own key so a compromised key cannot copy its replacement. The
  pending administrator rollout remains tracked in
  [Continuous Improvement](../operations/continuous-improvement.md).
- cert-manager DNS-01 uses the `cert-manager-cloudflare-api-token`
  ExternalSecret and target Secret `cloudflare-api-token`.
- AFFiNE uses generated `/homelab/affine/postgres-password`,
  `/homelab/affine/redis-password`, and `/homelab/affine/private-key` values.
  The private key is a P-256 ECDSA PEM generated by OpenTofu, encrypted in SSM,
  and materialized by `affine-secrets`; it must remain stable because AFFiNE
  uses it for token signing and application-data encryption.
- Langfuse keeps application, datastore, project and headless-init credentials
  under `/homelab/langfuse/`; its namespace consumes `langfuse-secrets`.
  `IaC/homelab/us-west-2/apps/langfuse/blob-storage` owns the distinct S3 runtime credential pair.
  On September 30, 2026 PDT (October 1 UTC), an administrator applied its
  reviewed 12-resource bootstrap through the normal remote state; a fresh plan
  was a no-op and live checks confirmed public-access blocks, versioning, and
  both exact S3 SSM parameters as current SecureStrings under `alias/aws/ssm`.
  After a reviewed operator apply adds the pending grant, CI can use only
  `iam:GetUser`, `iam:ListAccessKeys`, and
  `iam:GetUserPolicy` on
  `arn:aws:iam::716182248480:user/homelab/homelab-langfuse-s3` for Langfuse-user
  refresh. This additional grant has no IAM write, tag, wildcard, or other-user
  permission. Future Langfuse IAM lifecycle or credential-rotation changes
  remain operator-owned through the same saved-plan path.
- LiteLLM's dedicated PostgreSQL database uses separate generated admin and
  app passwords. The client Secret exposes only the nonsuperuser database-owner
  password. Initial caller values are imported into the native key database.
  Each import commits its own marker, so later starts preserve UI revocations,
  blocks and rotations. Coordinate native key rotation with the caller's SSM
  refresh. Existing caller paths use `/homelab/<app>/litellm-token`; the retained
  OpenClaw native caller key uses `/homelab/openclaw/litellm-app-token`. Its
  earlier `litellm-token` master-key alias has no workload consumer.
  LiteLLM alone receives the OpenRouter bootstrap credential and Langfuse
  project keys. The [SSM workflow](../../docs/secrets-aws-ssm.md#ai-gateway-contract)
  refreshes the bootstrap slot through scoped AWS OIDC and a separate GitOps
  `OnChange` update. Once the provider import marker exists, the active key is
  the encrypted native credential. Rotate it through LiteLLM's UI or API and
  preserve the [database and matching secrets](../../docs/secrets-aws-ssm.md#litellm-native-key-and-provider-recovery)
  for recovery. See [AI observability](ai-observability.md) for attribution.
- The [AgentBox operator key](../../docs/agentbox-pilot.md#opencode-through-litellm)
  is a revocable LiteLLM virtual key for free chat. The client file lives
  in the pilot account's private home. Revoke the key before claim reuse.
- LiteLLM's Bedrock IAM identity can invoke only the declared US profiles
  and Oregon's DeepSeek V3.2 foundation model.
  The operator Terragrunt unit writes its AWS credentials to
  `/homelab/litellm/bedrock-credentials`. External Secrets projects the profile
  into a read-only file mounted only by LiteLLM.
- Deluge uses the `deluge-vpn` ExternalSecret for AirVPN WireGuard profile
  material. It reads the full profile from
  `/homelab/deluge/vpn/wireguard-config` and publishes it as `wg0.conf`. It
  is the live Gluetun profile. Six retired split-profile parameters remain
  non-readable state tombstones. The active-active overlay declares six
  additional exact reader paths for the AirVPN and transit keys. See
  [Deluge VPN contracts](../../docs/secrets-aws-ssm.md#deluge-vpn). The live
  profile refreshes on ExternalSecret changes. After replacing its SSM value,
  bump `homelab.rst.io/wireguard-profile-ssm-version` on both the
  ExternalSecret and Deluge pod template so the Secret is rerendered and
  Gluetun starts with the new profile. Its startup wrapper extracts the private
  key, preshared key, and first IPv4 interface address, while Gluetun's native
  AirVPN provider selects the server. The profile's endpoint and server key are
  not used, avoiding custom-provider DNS resolution during sidecar recovery.
- The kagent PR publisher uses a separate GitHub App installed only on homelab.
  Its two SSM slots belong to the publisher in `automation`. Register and
  verify the App with the [operator helper](../../scripts/github-app-bootstrap.py)
  using `--app kagent-pr-resolver`. The App requests Contents write and Pull requests read.
- kagent reads a dedicated LiteLLM caller key and PostgreSQL password from
  ExternalSecrets in `kagent`. The controller reads its database URL from a
  mounted Secret file. See the [kagent runbook](../../docs/kagent.md).
- n8n uses `/homelab/n8n/encryption-key` as a first-boot bootstrap key only;
  existing PVCs keep using their persisted `/home/node/.n8n/config` key.
  Its dedicated `/homelab/n8n/litellm-token` is rendered only as an OpenAI
  credential overwrite for the internal LiteLLM endpoint; it is never stored
  in workflow JSON or the n8n credential database.
  The n8n database uses a dedicated tokenless
  [ServiceAccount](../../clusters/homelab/apps/n8n-postgres/serviceaccount.yaml)
  without application RBAC grants. Its
  [policies](../../clusters/homelab/apps/n8n-postgres/networkpolicy.yaml)
  admit the n8n identity on the ambient transport port and deny egress.
  [Istio](../../clusters/homelab/apps/n8n-postgres/authorizationpolicy.yaml)
  requires strict mTLS and the n8n principal on TCP 5432.
  It uses generated `/homelab/n8n/postgres-admin-password` and
  `/homelab/n8n/postgres-app-password` values; n8n receives only the app
  password through `n8n-postgres-client` and
  `DB_POSTGRESDB_PASSWORD_FILE`.
- The stopped legacy OpenClaw retains `/homelab/openclaw/app-secret` as
  `OPENCLAW_GATEWAY_TOKEN`; bootstrap configures gateway auth with an OpenClaw
  SecretRef to that environment value instead of a generated file under the
  container user's home directory. OpenClaw uses
  `/homelab/openclaw/discord-bot-token` as `DISCORD_BOT_TOKEN`; bootstrap
  installs the exact image-version official external Discord package from npm
  into pod-local storage before config validation without a floating fallback,
  then configures Discord with an OpenClaw SecretRef to that environment value
  instead of storing the token in config. The bootstrap and proxy containers
  do not receive the app-only LiteLLM or Grafana-login credentials,
  and the proxy does not mount persistent OpenClaw state. The deployed assistant
  does not configure ChatGPT Pro or Codex OAuth inference. The OpenClaw GitHub
  App SSM paths are retained state tombstones; the current Pod and ExternalSecret
  do not read them. The managed `assistant/gh`
  wrapper fails closed without the removed App identity. Rotate the old key
  after the App scope review in #859; sandboxing remains unresolved under #782.
- Fresh OpenClaw Enterprise has a separate `/homelab/openclaw-enterprise/*`
  contract. OpenTofu generates five internal values; the model key stays a
  placeholder until the owner supplies a distinct OpenRouter inference key to
  the protected [fixed-target workflow](../../.github/workflows/openclaw-enterprise-model-credential.yml).
  It verifies the key and writes only the new SSM path. The selected
  `openrouter/free` model uses OCE's OpenAI-compatible provider configuration.
  Activation remains disabled until the key, consumer refresh, and real model
  probe pass. No legacy OpenClaw or LiteLLM credential is an alias for this
  agent. See the [SSM contract](../../docs/secrets-aws-ssm.md#openclaw-enterprise-credential-contract).
- Policy Bot runs one replica after its GitHub-App-owned SSM placeholders are
  replaced. Its SSM contract is summarized in
  [AWS SSM Secret References](../runbooks/secrets-aws-ssm.md) and [Application Notes](../workloads/application-notes.md). Configure
  the GitHub App webhook URL to
  `https://policy-bot-hook.tail67beb.ts.net/api/github/hook` through the guarded
  callback helper after Funnel routing and negative-path preflights pass;
  require a fresh signed delivery before retiring the legacy route. Keep the webhook secret in
  `/homelab/policy-bot/github-app/webhook-secret`. The workload uses a
  dedicated tokenless ServiceAccount, STRICT ambient mTLS, and allows only the
  Istio ingress gateway and Traefik identities on TCP 8080.

## Source Files

- `docs/secrets-aws-ssm.md`
- `IaC/homelab/us-west-2/shared/aws-ssm-parameters`
- `IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth`
- `clusters/homelab/apps/external-secrets`

## Dedicated Cordium CI assertion

The Cordium CI workflows and their dedicated provider, workload user, and
execution policy declarations were removed. Native Octelium catalog apply
does not prune these three live objects. The
[Cordium CI retirement procedure](../../docs/cordium-ci.md#rollback) verifies
absence through the existing TLS carrier.

## NOFX access boundary

NOFX serves its existing HTTPS host through private Traefik and owns its own
sign-in. The [former native reconciliation runbook](../../docs/octelium-nofx-reconciliation.md)
records the old `nofx.default` Octelium policy change. Use the
[current application route](../../clusters/homelab/apps/traefik/route-config/routes.yaml)
and GitOps for routine reconciliation. The backend retains the tokenless `nofx`
ServiceAccount; the frontend uses a separate tokenless `nofx-frontend` identity.
Strict ambient mTLS covers both workloads. Istio allows only the frontend
identity to backend port 8080, ingressgateway/Traefik to frontend port 80, and
Uptime Kuma to those same respective ports.

## Fleet Free identity boundaries

The Fleet-only Company Portal/Platform SSO pilot is retired. Its registration
and owner-address details below are dated history, not a procedure to repeat
or authorization for ad hoc identity changes. The separate owner conversion
is currently blocked because `stuhlmuller.net` is federated with Google;
Microsoft requires a nonfederated target UPN domain for cloud-only conversion.
Its reviewed preparation, recovery administrator and attestation require a
separate federation or target-domain change first. See the current
[retirement boundary](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#retired-platform-sso-pilot).

The [WireGuard/AirVPN operator](../../clusters/homelab/apps/fleet/WIREGUARD-AIRVPN.md)
accepts private owner-supplied client exports from outside git, separately per
device. It builds the credential-bearing Apple profile in memory and sends it
only to the selected device. Fleet command data, database backups, and device
profiles/keychain can contain the VPN material and require credential-level
protection. The public catalog contains only app links and a reporting policy;
there is no global private-profile upload, Deluge secret reuse, or new SSM
contract. Removing a device profile does not revoke its AirVPN client key.

Its optional `--password-file` supplies the existing Fleet administrator's
current password after rotation, replacing the bootstrap-secret source without
fallback, login retries, or credential rotation. The owner-only `0600` UTF-8
file must be outside the repository and at most 4096 bytes, with one password
line; one final LF/CRLF is ignored and spaces are preserved. Dry runs read
neither credential source. Omitting the option uses the initial administrator
secret and works only while that password remains current.

See the [Free Entra runbook](../../clusters/homelab/apps/fleet/FREE-ENTRA.md).
Fleet-only Company Portal/Platform SSO is retired after the live pilot required
licensed Intune enrollment. The repository retains its profile only for scoped
removal. Mac and iPhone/iPad passcode baselines remain host-scoped Free MDM
operations; neither synchronizes a local password with Entra.

Console SAML is a separate `azuread-applications/fleet` Terragrunt unit. Its
single-tenant enterprise application requires individual assignment, selects a
Microsoft-generated signing certificate declaratively, and exposes only sensitive
runtime metadata outputs. The initial Fleet administrator remains a recovery
account; only the authorized Entra identity is precreated as an SSO administrator.
JIT/SCIM provisioning stays disabled. The public native-client route continues
without Octelium redirects; Fleet authenticates administrative requests.

Read-only inspection found Entra Free and enabled Security Defaults. The
owner remains the existing external Microsoft-account member. Fleet, Grafana
and Octelium bind its immutable object ID. The blocked one-off conversion
helper and manual portal exception have been removed; the federated
`stuhlmuller.net` target remains unresolved. A future identity change needs
fresh implementation and validation of federation, mappings and independent
recovery access. The cloud-only recovery Global Administrator unit remains
disabled by default.
The Fleet console SAML target is `rodman@stuhlmuller.net`; the existing
`rodman@stinkyboi.com` local administrator remains recovery-only. API topology
readback does not prove the browser SAML callback or recovery login.
The separate `rodman.mac@stuhlmuller.net` pilot remains without a role, group,
license, mailbox or Fleet console assignment and is not a Platform SSO route.

The separate `operator/entra-stuhlmuller-domain` unit now attests that
`stuhlmuller.net` is verified, federated, non-default, and non-initial. The
steady-state module forgets the completed verification action in the existing
backend with `destroy = false`. It reads Graph and cannot replay the action.
For a new managed domain, the separate bootstrap module reads the TXT record
and enables its bodyless verification POST only after the DNS record is in
place. This retains the Managed-only guard and the no-takeover default.

The companion `operator/entra-stuhlmuller-pilot-user` unit attests the retained
`rodman.mac@stuhlmuller.net` account by immutable object ID on the verified
Federated domain. The steady-state module has only directory reads and
non-destructive retirement of the former state bindings. It exports no
credential. The older bootstrap module retains its Managed-only verification
guard outside the active stack. The independent `stinkyboi.com` account stays
in its existing Fleet unit.

## Google Workspace federation boundary

The Fleet-only Company Portal/Platform SSO pilot is retired. Its registration
and owner-address details below are dated history, not a procedure to repeat
or authorization for ad hoc identity changes. The separate owner conversion
is blocked by the current Google federation until a reviewed federation or
target-domain change; preparation, recovery administrator and attestation
remain required. See the current
[retirement boundary](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#retired-platform-sso-pilot).

The [Google Workspace federation operator unit](../../IaC/terragrunt-catalog/units/operator/entra-google-workspace-federation/terragrunt.hcl)
uses read-only Graph data to verify the sole SAML configuration for the already
federated `stuhlmuller.net` domain. It compares Graph metadata with the
operator-only SSM SecureString and keeps plan evidence private. Its former
managed state address can be forgotten without deleting the Graph object.
The separate bootstrap module still requires a verified Managed domain.
Google Workspace auto-provisioning creates the matching Entra users. The
federation authenticates them. CI identities retain no domain-write access.

The [October 6 registration incident](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#registration-failure-and-historical-alias-release-evidence)
found a deployed pilot UPN mismatch: the Mac attempted personal-account device
registration while the cloud pilot still used `rodman.mac@stuhlmuller.net`.
Merged PR #1202 already declared `rodman@stuhlmuller.net`; that operator-only
change required a focused apply. The approved apply failed with
`DirectoryUniquenessException`; the pilot retained its old UPN, nickname and
password-change timestamp. The owner's existing mail/SMTP proxy uses the
requested address, making it the leading conflict candidate, but Entra's audit
did not name the conflicting property. The pilot-rename approval does not cover
clearing owner aliases or converting that administrator; a separate owner-address
migration was subsequently approved. The former registration failure and token-endpoint warning remain historical;
Fleet-only PSSO must not be retried. The separate pilot UPN remains unchanged.

The [owner-address migration](../../clusters/homelab/apps/fleet/FREE-ENTRA.md#owner-address-migration-alias-release-blocked)
applied on October 7, 2026 UTC, preserving the owner UPN, object ID and external
authentication. The owner was the only active Global Administrator found.
Octelium's previous email-based HUMAN mapping was affected by address reuse;
application assignment is not required and the OIDC scopes have tenant-wide consent.
The [bootstrap](../../scripts/octelium-entra-oidc.sh) now uses immutable Entra
`oid` with `disableEmailAsIdentity: true`, checks the complete live inventory
including implicit email-fallback users, and permits a guarded transition of
the sole selected legacy HUMAN mapping. Changing the claim alone does not
prevent fallback through the separate OIDC email claim. Existing user fields,
contact email, policies and other identity-provider bindings remain intact,
including partial retries. Complete-inventory preflight and the live migration
passed. New owner Octelium sessions through Entra callbacks matched the original
`oid` and rendered the Services page before and after the mail change; these
checks did not exercise a new password or MFA challenge. Test actual pilot login
denial after its initial password change and MFA setup; an interrupted
authentication flow is not proof of denial. Keep actual HUMAN identifiers private.

The [`operator/entra-owner-mail` unit](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/IaC/terragrunt-catalog/modules/entra-owner-mail/README.md)
retires the historical mail-only Graph PATCH. Its `removed` block forgets only
the retired Terraform state address after a separately reviewed plan; it does
not write Graph or release the old SMTP alias. The blocked one-off owner
conversion procedure has been removed; the federated target remains unresolved.
Neither source cleanup nor the older successful mail plan proves conversion or
any new Fleet login.

## Harbor registry identities

[Harbor](../operations/harbor-oci.md) uses generated SSM secrets under
`/homelab/harbor/`, file-mounted bootstrap credentials, a private project, and
separate project robots for pull and publication. NOFX receives only the pull
credential through `/homelab/nofx/harbor-pull-password`. Traefik passes native
Authorization headers and Harbor authenticates OCI clients. Registration is
disabled and project creation is admin-only. Public upstream copies remain in
the public-read `mirror` project until node authentication succeeds. Its
`robot$mirror+publisher` is scoped to writes and its separate
`robot$mirror+pull` to authenticated publication receipts and the later Talos
registry-auth candidate; workloads do not receive either credential. Bootstrap
and Harbor recovery use the reviewed upstream transport rollback; see [the image
mirror runbook](../../docs/harbor-image-mirroring.md).

The Harbor bootstrap takes distinct generated passwords for the Docker Hub,
GHCR and Quay proxy reader robots. The Image Updater has a Docker config Secret
in `argocd` for each project and uses its namespaced Role to read those
credentials. Homepage separately uses only the GHCR project's password through
its `monitoring/homepage-harbor-pull` ExternalSecret; Kubernetes uses that
namespace-local Secret for the Pod image pull. The curl canary has a separate
`automation/harbor-proxy-dockerhub-pull` kubelet reader. The hourly Renovate
container also mounts this project reader for [private tag and digest
lookups](../../docs/renovate.md#verify-harbor-lookups). Keep its
[rotation and removal](../../docs/secrets-aws-ssm.md#renovate-harbor-reader)
coordinated with the canary. The
[SSM allowlist](../../policy/kubernetes.rego) binds this access to the exact
ExternalSecret, target name, Docker config type and Docker Hub proxy key. See
[Harbor generated credentials](../../docs/secrets-aws-ssm.md).

The planned authenticated Tailscale ProxyGroup has a separate namespace-local
[Docker Hub reader projection](../../clusters/homelab/apps/tailscale/harbor-pull-secret.yaml):
`tailscale/harbor-proxy-dockerhub-pull`. It reuses only the existing Docker Hub
proxy robot password and the same exact scoped-reader policy as `automation`.
The Docker config contains only the Harbor `proxy-dockerhub` auth path.
Materialization does not configure a consumer or roll the operator; ProxyGroup
adoption and authenticated pull verification remain separate. Include this
`OnChange` projection in coordinated reader rotation; see the
[secret contract](../../docs/secrets-aws-ssm.md#harbor-private-registry).

The [public-tunnel projection](../../clusters/homelab/apps/public-tunnel/harbor-pull-secret.yaml)
materializes the same exact Docker Hub reader from the existing SSM parameter.
Its policy entry is bound to the `public-tunnel` namespace, ExternalSecret and
target name, Docker config type, single `password` mapping, and exact parameter.
It adds no connector or other workload consumer. Verify ExternalSecret
readiness and target metadata without reading Secret data. Verify an
authenticated pull with a short-lived Pod using `imagePullSecrets` and no Secret
volume mount. Migrate any separate consumer only after that probe succeeds.

The reviewed Stage A saved plan created and metadata-verified the generated
`/homelab/harbor/mirror-robot-pull-password` without reading its value. The
Stage B desired-state consumer advances `harbor-secrets`' `OnChange` annotation
to `v4` and mounts the reader key in the Harbor bootstrap Job. After External
Secrets materializes the target Secret, that Job can reconcile the separate
read-only robot during execution; require successful PostSync completion before
accepting reader-robot, authenticated-receipt, or Talos behavior. Parameter
creation alone does not create a Harbor robot, grant workload registry access,
enable receipt reads, or change a node. Do not substitute periodic refresh: it
would regenerate Harbor's salted bcrypt registry password hash. Shared Terraform
dependency changes remain separately reviewed and approved. The project stays
public until the separate reviewed Talos path has validated every node; the
later privacy flip must prove uncached authenticated pulls continue to work.

The operator materializer checks the reviewed `main` revision before and after
reading that one SSM value, then writes the fixed reader-auth JSON outside the
checkout in an owner-only `0700` directory with mode `0600`. An ordinary executable
Talos mirror rollout requires that file unless the captured configuration already
has valid `robot$mirror+pull` registry auth; otherwise it stops before it creates
a candidate or applies a machine configuration. Rollback and `--registry-host-only`
execution intentionally do not use reader auth. This rollout gate does not make
the `mirror` project private.

The active Harbor Kustomization stages `harbor/harbor-pull` from the existing
`/homelab/harbor/robot-pull-password`. The held
[private-core candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/private-core-candidate/README.md)
uses that Secret as a prerequisite.
Native-image activation waits for publication/scans, recovery clearance and
ExternalSecret readiness. An `OnChange` annotation advance is required after
credential rotation; upstream cold recovery remains.

The [vulnerability exporter](../../clusters/homelab/apps/harbor/vulnerability-exporter.yaml)
uses a dedicated tokenless ServiceAccount with the namespace-local
`harbor/harbor-proxy-dockerhub-pull` kubelet reader.

The native receipt scan robot separately needs
`/homelab/harbor/robot-scan-password` and its exact-ARN reader grant. The
parameter is present as a version 1 `SecureString`; read-only IAM inspection
verified the grant, and a targeted plan from `main` at `f6506136` found no
changes on 2026-10-18. The parameter alone creates no Harbor robot or receipt.
See the
[SSM contract](../../docs/secrets-aws-ssm.md).

Harbor OCI signing uses a separate cert-manager-generated P-256 key in the
`harbor-image-signing` Kubernetes Secret, with key rotation disabled during
certificate renewal. The protected in-cluster signing Job mounts that key;
CI receives only its public half through Pod status and verifies signatures.
No AWS signing resource or public transparency log is used. Namespace Pod
creators and cluster administrators can access the key: keep those permissions
restricted, back up etcd to encrypted off-node storage, and retain trusted public
keys independently. See [Harbor Private OCI Registry](../operations/harbor-oci.md) for rollout acceptance.

## AgentBox registry credential prerequisite

The [shared SSM declarations](../../IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl)
generate `/homelab/harbor/agentbox-robot-pull-password` and
`/homelab/harbor/agentbox-robot-push-password` independently. Their intended
Harbor robots are restricted to the private `agentbox` project: the reader
pulls images; the publisher provides registry access for publication and
signing. Neither identity grants access to other Harbor projects.

The [consumer contract](../../docs/secrets-aws-ssm.md) reserves both credentials
for Harbor bootstrap/signing, while `agentbox-pilot-a/harbor-pull` and
`agentbox-pilot-b/harbor-pull` receive only the reader Docker configuration.
Developers must not receive the publisher credential. These declarations are
prerequisites; parameter creation alone does not establish robot policies or
namespace access. Follow the separate
[apply, bootstrap and pilot stages](../operations/harbor-oci.md#agentbox-credential-rollout).

## Independent application recovery credentials

Use scoped file-backed AWS profiles for manual [application publication and
retrieval](../../docs/application-recovery.md#manual-publication-and-retrieval).
Preserve app encryption/signing
keys and password-free-dump role credentials through the existing private vault.
Archive restore has no cloud credentials or production access and remains gated
on enforced containment.

## Mastodon credential boundary

The [Mastodon declaration](../../IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl)
adds ten exact `/homelab/mastodon/` parameters and namespace-scoped External
Secrets access. PostgreSQL, Redis, Rails, encryption, VAPID and the initial
owner password are generated in encrypted state. The external SMTP slot starts
with a rejected placeholder; the protected
[SMTP workflow](../../.github/workflows/mastodon-smtp-credential.yml) injects
only that fixed SecureString from `MASTODON_SMTP_PASSWORD`.

PostgreSQL's protected bootstrap administrator stays separate from the limited
`mastodon_app` role. A local-socket hook provisions that role from the generated
`postgres-app-password`; the application template never receives the bootstrap
password. Redis projects only its own datastore Secret key.

The [runtime template](../../clusters/homelab/apps/mastodon/runtime-externalsecret.yaml)
mounts configuration, VAPID and SMTP as files. Only the owner-bootstrap Job
mounts the generated administrator password; repeat bootstrap preserves the
existing account. `OnChange` and subPath consumers need declared secret/runtime
revisions after rotation. Preserve stable keys with the database. Source
registration and credential storage do not prove deployment, owner login or
email delivery. See the [current application guidance](../workloads/inventory.md#mastodon)
and the [SMTP transfer procedure](../../docs/secrets-aws-ssm.md#mastodon-secret-contract).

## Uptime Kuma identities

[The SSM contract](../../docs/secrets-aws-ssm.md#uptime-kuma-owner-credential)
generates `/homelab/uptime-kuma/admin-password` and projects only that key into
`monitoring/uptime-kuma-admin`. Native owner `admin` is initialized only on an
unowned database; invalid existing credentials never trigger a reset. The main
server has no password-file mount. Bootstrap/reconciler consume it as a file,
with no Kubernetes API token or runtime package installation.

The monitoring identity receives exact backend-port grants for the catalog's
health checks. Private Traefik is the allowed ingress identity; native login
stays enabled. The separate `uptime-kuma-restore` ServiceAccount has no backend
grants, RBAC or token mount. Its password-file access is only for native login
to a verified, execution-fenced disposable copy, never setup or reconciliation.
NetworkPolicy declarations alone are not enforced isolation on this cluster.
See [the source runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/uptime-kuma/README.md) for
clone startup safeguards and the distinction from production recovery.


## Immich database credentials

[Immich](../../clusters/homelab/apps/immich/README.md) uses two generated SSM
parameters. External Secrets projects separate files for the PostgreSQL
administrator and the database owner. The web server mounts only the database
owner credential. The administrator credential is scoped to PostgreSQL
initialization and the logical backup job.

## Sure

[Sure](../../clusters/homelab/apps/sure/README.md) uses generated SSM credentials
for the Rails encryption key and for dedicated database owner and administrator
roles. External Secrets can read only the declared names for the Sure namespace.
The database administrator credential is mounted for PostgreSQL initialization
and logical backups. Rails and Sidekiq read their mounted credentials at startup.
