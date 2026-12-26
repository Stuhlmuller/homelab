---
type: runbook
title: "AWS SSM Secret References"
description: "AWS SSM Secret References for the homelab."
tags: [homelab, guides]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:26:38.181Z
sources:
  - id: openwiki-source-62b4804f94bc9a36375f5db0
    resource: repo://clusters/homelab/apps/external-secrets/cluster-secret-store.yaml
  - id: openwiki-source-1f0ad12bbff1986d64be6620
    resource: repo://IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl
generated: { by: "codex", at: "2026-12-26T06:10:50.932Z" }
---

# AWS SSM Secret References

External Secrets uses AWS SSM Parameter Store for runtime secret material. This
repository may commit parameter names and Kubernetes Secret target names, but it
must not commit secret values.

All homelab runtime secret parameters live in AWS region `us-west-2`.
The Terragrunt stack at `IaC/homelab/us-west-2/shared/aws-ssm-parameters` manages those parameters
as SecureStrings using the AWS-managed `alias/aws/ssm` key. The root input
`runtime_kms_key_id` is separate from OpenTofu's client-side state key in
`us-east-1`. SSM IAM permissions remain the runtime access boundary; the
AWS-managed key does not have a customizable customer key policy.

Confidential historical recovery copies remain outside the repository. See
[state encryption and recovery](../operations/state-encryption.md).

## Manual synchronization

Use `refreshPolicy: OnChange` for static SSM credentials. ESO reads them at
initial reconciliation and when the ExternalSecret metadata or spec changes.
Updating a Standard SecureString in SSM does not trigger synchronization.

1. Follow the service's rotation procedure. Write and verify all replacement
   SSM parameter versions before refreshing any consumers. Keep the previous
   credential usable until the new one passes service verification.
2. Record `status.refreshTime` for every affected ExternalSecret. Advance its
   `homelab.stuhlmuller.dev/generated-secret-revision` annotation through GitOps,
   or annotate the live ExternalSecret once for an operator-led rotation.

   ```sh
   kubectl -n "$namespace" annotate externalsecret "$external_secret" \
     force-sync="$(date -u +%Y-%m-%dT%H:%M:%SZ)" --overwrite
   kubectl -n "$namespace" get externalsecret "$external_secret" \
     -o jsonpath='{.status.refreshTime}{"\n"}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
   ```

3. Wait for `Ready=True` and a refresh time later than the credential write
   and previous refresh. Repeat for every projection. Inspect ExternalSecret
   status and events if synchronization fails. Keep Secret data out of logs.
4. Restart only consumers that need a restart to load updated credentials and
   verify the service or authenticated pull before retiring the previous
   credential. For Harbor's ECR bootstrap, sync the IAM reader credentials
   first. Issue a token only when the [ECR recovery procedure](harbor-image-mirroring.md#verify-a-historical-ecr-cold-core-pull)
   calls for one.
   For rollback, restore the previous valid credential and synchronize again.

Keep `automation/renovate` on its hourly SSM refresh. The
[ESO recovery procedure](repo-rules.md#external-secrets-bootstrap-and-disaster-recovery)
checks that its refresh time advances without operator intervention.

### KMS request accounting

Use Cost Explorer for the AWS Key Management Service, grouped by usage type
and operation. Sum request units across regions and track recurring key fees
separately. For service attribution, sample KMS events in CloudTrail by
caller and encryption context. Include direct OpenTofu KMS data-key generation
and decryption, S3 SSE-KMS activity for state and backups, and other callers.
S3 Bucket Keys reduce calls, so S3 object request counts alone cannot estimate
KMS usage. Keep the OpenTofu encryption and backup configuration in place.

For ESO, estimate one KMS decrypt per Standard SecureString read. Multiply
the number of references per live ExternalSecret by its scheduled refreshes.
Count shared components per deployed instance and exclude dormant manifests
from the live estimate. The hourly Renovate canary accounts for about 1,440
decrypts per 30 days. Initial reconciliations, manual syncs and retries add
variable usage. Compare completed billing periods using the account-wide
20,000-request allowance. Check total AWS charges against the monthly budget
separately from the request count.

## Placeholder Rules

- Parameter paths use the copyable public prefix `/homelab/<app>/<name>`.
- Values live only in AWS SSM Parameter Store or another approved runtime
  secret injection path.
- Placeholder manifests must identify the expected runtime secret and purpose.
- Provider credentials for External Secrets itself are copied into Kubernetes by
  the Terragrunt stack at
  `IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth`. The stack reads
  encrypted SSM parameters and creates only the `external-secrets/aws-ssm-auth`
  Kubernetes Secret through the Kubernetes provider.

## Secret Reference Matrix

Most Parameter Store entries in this table are managed by Terragrunt at
`IaC/homelab/us-west-2/shared/aws-ssm-parameters`. Active external provider slots use
`SecureString` placeholders and ignore later value changes so operators can
replace `REPLACE_ME` directly in AWS without committing secret material.
Internal-only values are generated by OpenTofu, written to SSM, and kept in the
encrypted remote state instead of git.
Microsoft Entra SSO parameters are managed by the
`IaC/homelab/us-west-2/apps/*` units instead because the client IDs,
tenant URLs, and generated client secrets come from the managed application
registrations.

The `IaC/homelab/us-west-2/shared/aws-ssm-parameters` stack also attaches the existing
`external-secrets_aws-ssm-auth` user to the
`homelab-ssm-parameter-readers` IAM group. Deterministic customer-managed
policies named `homelab-ssm-parameter-reader-00`,
`homelab-ssm-parameter-reader-01`, and so on let External Secrets read the
exact repository-listed placeholder and Entra-managed SSO parameter ARNs. The
small existing `homelab-ssm-parameter-reader` inline policy grants decrypt and
describe access to the exact SSM KMS key. The module sorts the parameter names
and places at most 25 in each managed policy; it does not grant a
`/homelab/*` wildcard.

AWS limits each customer-managed policy to 6,144 non-whitespace characters and
each IAM group to 10 attached managed policies. Module preconditions guard both
limits. Splitting the same permissions across group inline policies is not a
valid workaround because AWS applies a 5,120-character aggregate limit across
all inline policies on one group. The fixed-size KMS-only inline policy stays
well below that aggregate limit and is updated only after all managed reader
policies are attached, preserving access during policy updates.

Operators applying `IaC/homelab/us-west-2/shared/aws-ssm-parameters` also need identity-based KMS
permissions on the resolved `us-west-2` SSM key ARN. An apply role that can
only use the `us-east-1` state key will still fail during provider refresh with
`AccessDeniedException` for `kms:DescribeKey` on the SSM key.

Fleet is retired. Its SSM values remain managed while its PVCs and MySQL
backups are retained; some are needed for database recovery, while first-login
and Google OAuth values have no active reader. The removed runtime no longer
reads these values through External Secrets. Remove the parameters only with a
separately reviewed cleanup of retained Fleet data and backup recovery needs.

The [aws-ssm ClusterSecretStore manifest](../../clusters/homelab/apps/external-secrets/cluster-secret-store.yaml)
defines eligible namespaces. It includes the active `public-tunnel` and
`cordium-runners`. Add a namespace in the same PR that adds its first
ExternalSecret.

## Tailscale CI credentials

Hosted jobs using the Tailscale Action read the environment secret
`TS_OIDC_CLIENT_ID`. Trusted Terragrunt plans use the plan audience and
`tag:homelab-ci-plan` in `homelab-plan`. Production applies, checkpoints,
private publishers, and the Cilium route preflight use the apply audience
and `tag:homelab-ci-apply` in `homelab-production`. The
[CI access runbook](ci-cd.md#kubernetes-ci-access) owns the workflow contract.

Public Harbor mirroring now uses the production GitHub OIDC identity and
`TS_OIDC_CLIENT_ID` environment secret through its
[read-only verifier path](harbor-tailscale-production.md). It no longer consumes
the signed production `TAILSCALE_AUTH_KEY`; the provider-owned key remains in
state pending a separate reviewed retirement. The previous plan and Cordium
auth-key paths also have no current hosted workflow consumer. Encrypted
Tailscale provider state retains these declared resources. The local provider
OAuth credential and the SSM-backed Kubernetes operator OAuth pair have
separate purposes and stay outside GitHub.

## Mastodon secret contract

Mastodon declares separate generated PostgreSQL bootstrap/application credentials, Redis, Rails,
Active Record encryption, and P-256 VAPID keys under `/homelab/mastodon/`.
`mastodon-datastores` contains bootstrap, application and Redis passwords with
per-container key projections. PostgreSQL retains its protected bootstrap role;
a local-socket hook creates limited `mastodon_app`. The bootstrap password is
excluded from application configuration and Redis mounts only its own key.
`mastodon-runtime`
templates mounted application configuration, the stable VAPID PEM, and the
initial owner password. `/homelab/mastodon/admin-password` is generated for
first bootstrap only; its file mounts only into the owner Job, not the web or
worker containers. Later syncs never overwrite an existing account password. The
namespace policy permits only its own SSM prefix. Keep generated encryption
and signing keys with encrypted-state backups; do not recreate them on restore.

Use the [local SMTP writer](repo-rules.md#local-credential-rotation). Then advance the ExternalSecret and Deployment
revisions. Verify actual email receipt before accepting the new credential.
The [runtime template](../../clusters/homelab/apps/mastodon/runtime-externalsecret.yaml)
owns the SMTP settings. The [current Mastodon guide](../workloads/inventory.md#mastodon)
covers release and recovery. Verify delivery separately from secret transfer.

## OpenClaw Enterprise credential contract

| SSM parameter suffix | Producer | Planned ExternalSecret target/key | Runtime consumer |
| --- | --- | --- | --- |
| `postgres-admin-password` | OpenTofu generated | `openclaw-system/occ-postgres-admin` `password` | PostgreSQL bootstrap and isolated recovery |
| `postgres-migrator-password` | OpenTofu generated | `openclaw-system/occ-postgres-migrator` `password` | Schema migration Job |
| `postgres-app-password` | OpenTofu generated | `openclaw-system/occ-postgres-app` `password` | API and worker via limited `occ-database` URL |
| `postgres-backup-password` | OpenTofu generated | `openclaw-system/occ-postgres-backup` `password` | Read-only logical backup job only |
| `session-auth-secret` | OpenTofu generated 32-byte hex | `openclaw-system/occ-auth` `secret` | API and initialization bootstrap session signing |
| `gateway-api-key` | OpenTofu generated | `openclaw-system/occ-private-gateway-key` `occ` | API/worker and private Envoy SecurityPolicy |
| `model-api-key` | Protected owner injection | `openclaw-agents/occ-model-api-key` `api-key` | Protected reconciler registers the key as the fresh Agent's OCC `harnessAuth` Secret; OCE projects `OPENAI_API_KEY` only to that agent |

The database container reads the three non-admin PostgreSQL passwords once to
bootstrap their roles; the scheduled backup job receives only `occ_backup`.
The dormant foundation declares exact TLS-verified application and migration
URLs in `openclaw-system/occ-database` without mounting the admin, migrator or backup
password in API/worker Pods. Its URL template relies on the committed
alphanumeric-only password generator; change the template if that contract
changes. All eight ExternalSecrets use `OnChange` and
retained targets. A credential rotation requires advancing a committed revision,
checking ExternalSecret readiness, then restarting only consumers that read the
value once. A changed SSM value alone is not a rollout. Add `openclaw-system`
and `openclaw-agents` to the `aws-ssm` ClusterSecretStore allow-list with their
first ExternalSecrets; do not broaden the reader to a prefix wildcard.

PostgreSQL roles read their generated passwords only during initial database
bootstrap. Rotating any of those four SSM values also needs a declared role
password update before affected clients restart. That update path is still
pending; hold PostgreSQL password revisions until it exists and is tested.

Bootstrap writes the initial administrator password and service key to the
retained private bootstrap volume. Cert-manager owns the private gateway CA and
listener certificate in separate Secrets; neither is an SSM password. Preserve
the bootstrap files, CA Secret, auth key, gateway key, database roles and new
agent state as one recovery set.

The local model writer reads its key from private stdin. For the protected Cilium route preflight, the operator
issues a one-hour `os:reader` client to `CILIUM_TALOSCONFIG_B64` in
`homelab-production` and removes it after the job. The runner checks its
role and expiration before reading Talos routes over the verified subnet.
See the [operator procedure](repo-rules.md#cilium-route-preflight).
Human operators use their private client through the
[LAN or approved subnet route](talos-control-plane-maintenance.md#operator-talos-access).

The retired platform maintenance workflow used the
`OCE_OCTELIUM_CLIENT_AUTH_TOKEN` TCP credential, the clientless Kubernetes
token and separate role-specific configs. Its inspection run `39362087271`
stopped before Talos connection with both inspection inputs empty. The
[retirement record](https://github.com/Stuhlmuller/homelab/issues/2307) tracks
the old transport. The hosted route preflight is read-only.

## AI gateway contract

Use the [local LiteLLM writer](repo-rules.md#local-credential-rotation) to verify the OpenRouter key and populate the recovery slot.

After the write succeeds, advance the committed `litellm-app-keys`
`generated-secret-revision` annotation and let Argo reconcile its `OnChange`
ExternalSecret. The native gateway imports that value only once into the
encrypted `openrouter` credential shown under **Models → LLM Credentials**.
After `homelab-provider-credential-import-v1` exists, rotate the active key in
LiteLLM's UI/API; neither SSM edits nor Pod restarts overwrite it or restore a
deleted credential. Enter a complete replacement key in the pinned UI edit
form, not its prefilled mask. Verify one gateway generation and the attributed
Langfuse trace. Restore the database for rollback; never revert to file-backed
inference, which would bypass UI changes. See the
[gateway recovery contract](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md#ui-managed-openrouter-credential).

`/homelab/litellm/openai-api-key` is an existing operator-supplied OpenRouter
provider credential. LiteLLM is its only Kubernetes consumer. Generated caller
keys at `/homelab/openclaw/litellm-app-token` and
`/homelab/{nofx,n8n}/litellm-token` identify individual gateway clients.
These keys grant no direct provider access. Multica is retired. Keep its
external recovery material separate from active client configuration. Do not read,
copy or place any of these values in Git, workflow exports or application
configuration.

The [AgentBox pilot](agentbox-pilot.md#opencode-through-litellm) uses a native
LiteLLM virtual key issued to the operator's sandbox. Its client copy lives
in the private OpenCode home on the pilot claim. It has no SSM import or
direct provider access. Block the key in LiteLLM to revoke it, including
after a workspace restore. Reissue through the native API and replace the
private file before testing the new caller.

The operator `litellm-bedrock` Terragrunt unit generates
`/homelab/litellm/bedrock-credentials` as a SecureString. External Secrets
projects it to `ai/litellm-bedrock`. Only LiteLLM mounts the file, and its AWS
identity can invoke the declared US Bedrock profiles and Oregon's DeepSeek V3.2.

### LiteLLM native key and provider recovery

LiteLLM's database-key migration adds generated
`/homelab/litellm/postgres-{admin,app}-password` parameters.
`ai/litellm-postgres-auth` supplies both only to PostgreSQL;
`ai/litellm-postgres-client` exposes only the file-mounted app password to the
gateway. Both use `OnChange`. Separate durable markers track the original
caller-key import, the Kagent import and the OpenRouter credential import.
After import, coordinate caller refresh with database key rotation. The import
markers preserve UI blocks, rotations and deletions across restarts.

Restore the full database with all recorded import markers and matching
initialized role passwords. The provider credential uses native encryption
with the original master key. Preserve that key and re-encrypt before rotating
it. On a historical snapshot, check which imports had already run before
reconciling under a later revision. Verify the recovered caller allowlist,
revoked keys and provider routing before restoring traffic.

## External Secrets AWS Auth Bootstrap

External Secrets cannot read Parameter Store until the cluster has the
`external-secrets/aws-ssm-auth` Kubernetes Secret. This repository creates that
Secret through the Kubernetes Terraform provider in
`IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth`.

Bootstrap order:

1. Apply `IaC/homelab/us-west-2/shared/aws-ssm-parameters` to create the SSM placeholders.
2. Replace `/homelab/external-secrets/aws-ssm/access-key-id` and
   `/homelab/external-secrets/aws-ssm/secret-access-key` with an IAM access key
   that can read the exact repository-listed `/homelab/...` Parameter Store
   values in `us-west-2` and decrypt the configured KMS key. The
   repository-managed `homelab-ssm-parameter-reader` IAM policy set grants
   those permissions through the `homelab-ssm-parameter-readers` IAM group. It
   excludes the two parameters that store this user's own key.
3. Apply `IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth`.

The Kubernetes Secret stack refuses to apply while either SSM value is empty or
still set to `REPLACE_ME`. OpenTofu opens both values through the AWS provider's
ephemeral SSM resource and passes them only to the Kubernetes provider's
write-only Secret field, so decrypted credentials are omitted from plan and
state files. Increment the committed `data_revision` in the stack whenever
either SSM value is rotated so the provider rewrites the write-only field.

The first apply of this write-only flow removes the old readable Secret data
and decrypted SSM data source from the current state. That apply does not erase
older S3 object versions. Before closing a credential-exposure finding, remove
the exact older versions of this stack's state object and rotate the IAM access
key; never print or copy an old state body while checking it.

After a reviewed `data_revision` bump reaches a clean `main`, rotate the key
with the repository helper:

First apply `IaC/homelab/us-west-2/operator/github-actions-role-policy` and
`IaC/homelab/us-west-2/shared/aws-ssm-parameters` so temporary-session use is denied and the reader
can no longer read its own credential parameters. The helper refuses to create
a key until both controls are live. It mints the minimum 15-minute STS test
session and proves that session is denied before continuing. It then creates the
replacement without printing it, proves the new key can decrypt an allowed
canary while remaining denied its own credential parameters, reads back the
complete new pair with the operator profile, applies the exact write-only
Kubernetes Secret plan, verifies both live credential fields and state
exclusion, then deactivates the old key.
It deletes the old key only after a fresh periodic ExternalSecret reconcile
succeeds while the old key is rejected. Rollback deletes the new key only after
the complete old SSM pair is restored and read back; later failures retain every
remaining key for safe recovery.

Run it with ambient AWS credential and profile variables unset; the profile
argument must be the only credential source. Before creating a key, the helper
binds that profile, the exact IAM user, decrypted SSM pair, working old key, and
live Kubernetes Secret to one AWS account. If key creation returns an uncertain
result, it repeatedly inventories the user and deletes or inactivates the one
newly observed key before exiting. A fail-closed SSM lock serializes rotation,
and configured AWS endpoint overrides are ignored so credentials only reach AWS.

Run it with `KUBECONFIG` unset. Before creating a key, the helper requires
`~/.kube/config` to use `https://10.1.0.199:6443`, match the committed homelab
cluster-CA SHA-256 identity, keep insecure TLS verification disabled, and answer
an authenticated API version request.
Update the expected fingerprint in the reviewed script only when the Talos
cluster CA is intentionally rotated.

### Recover an interrupted External Secrets key rotation

A failed plan can leave the prior credential mounted while SSM holds the
complete replacement pair. In this case both IAM keys remain active. A normal
rotation requires exactly one IAM key, which must be active. An extra inactive
key also occupies an IAM key slot.

1. Coordinate recovery with the IAM, SSM, and Kubernetes operator and pause
   concurrent rotations and Secret applies. Use the same named administrator
   profile and verified Kubernetes endpoint as the rotation helper. Record
   each key's initial IAM status. Compare both mounted Secret fields with the
   corresponding SSM fields in private files. Keep credential values out of
   command arguments, terminal output, and Git. Keep both keys until the
   recovery selects a verified pair.
2. If the original plan failed before any apply and the prior mounted key
   still passes the controller identity and canary checks, restore that exact
   pair to the two SecureStrings in `us-west-2` using `alias/aws/ssm`. Read both
   values back and verify that they match the existing Kubernetes Secret. The
   prior key stays mounted throughout this recovery.
3. If apply started or the state is uncertain, verify which complete pair the
   Kubernetes Secret uses and inspect the write-only revision. If the Secret
   differs from the selected and verified SSM pair, use the existing
   Terragrunt unit and [local secret plan review](ci-cd.md#local-equivalents).
   Review a new `data_revision` bump if a previous apply used the current
   revision. Require the same Conftest and plan checks as the rotation helper.
   The saved plan must update only `kubernetes_secret_v1.this` at the reviewed
   `data_wo_revision` and exclude readable `data` and both values of the
   selected credential. Apply that plan and verify that state excludes both
   values. Confirm both live fields match the selected SSM pair and the
   `aws-ssm` ClusterSecretStore is Ready before retiring a key.
4. Once both stores match and the selected credential passes the controller
   identity and canary checks, deactivate the identified unused key if it is
   active and record that change. Leave an already inactive key inactive.
   Verify that IAM rejects the unused key and a fresh periodic ExternalSecret
   reconcile succeeds with the retained credential. If identity, pair
   readback, or reconciliation is inconclusive, preserve both keys. For
   controlled rollback, reactivate only a key deactivated during this recovery.
   Delete the unused key after verification succeeds and confirm exactly one
   active key remains. A subsequent rotation can then use the normal helper
   with a reviewed revision that still needs to be applied.

| App | ExternalSecret | Target Secret | SSM parameters |
| --- | --- | --- | --- |
| Immich | `immich/immich-postgres-admin`, `immich/immich-postgres-app` | `admin-password`, `app-password` | `/homelab/immich/postgres-admin-password`, `/homelab/immich/postgres-app-password` (generated) |
| Retired Sure | No active ExternalSecrets | Retained for data recovery only | `/homelab/sure/postgres-admin-password`, `/homelab/sure/postgres-app-password`, `/homelab/sure/secret-key-base` (generated) |
| Uptime Kuma | `monitoring/uptime-kuma-admin` | `uptime-kuma-admin` / `admin-password` | `/homelab/uptime-kuma/admin-password` (generated) |
| argocd | `argocd-oidc-sso` | `argocd-oidc-sso` | `/homelab/argocd/oidc/issuer`, `/homelab/argocd/oidc/client-id`, `/homelab/argocd/oidc/client-secret` |
| argocd | `harbor-helm-repository` | `harbor-helm-repository` | `/homelab/harbor/mirror-robot-pull-password` |
| Signed homelab images | `argocd/harbor-homelab-pull` | `harbor-homelab-pull` / `.dockerconfigjson` | `/homelab/harbor/robot-pull-password` |
| Seerr | `seerr-harbor-pull` | `media/seerr-harbor-pull` Docker config Secret | `/homelab/harbor/proxy-ghcr-pull-password` |
| Argo CD Image Updater | `harbor-proxy-dockerhub-pull`, `harbor-proxy-ghcr-pull`, `harbor-proxy-quay-pull` | matching Docker config Secrets / `.dockerconfigjson` in `argocd` | `/homelab/harbor/proxy-dockerhub-pull-password`, `/homelab/harbor/proxy-ghcr-pull-password`, `/homelab/harbor/proxy-quay-pull-password` |
| Harbor AgentBox bootstrap and signing | `harbor/harbor-secrets` | `harbor-secrets` / `agentbox-robot-pull-password`, `agentbox-robot-push-password`, `agentbox-dockerconfigjson` | `/homelab/harbor/agentbox-robot-pull-password`, `/homelab/harbor/agentbox-robot-push-password` (independently generated) |
| AgentBox pilot developers | `agentbox-pilot-a/harbor-pull`, `agentbox-pilot-b/harbor-pull` | `harbor-pull` / `.dockerconfigjson` in each namespace | `/homelab/harbor/agentbox-robot-pull-password` (private `agentbox` project reader only) |
| Retired Image Updater GitHub App lane | no ExternalSecret consumer | none | `/homelab/argocd-image-updater/github-app/id`, `/homelab/argocd-image-updater/github-app/installation-id`, `/homelab/argocd-image-updater/github-app/private-key` state tombstones |
| affine | `affine-secrets` | `affine-secrets` | `/homelab/affine/postgres-password`, `/homelab/affine/redis-password`, `/homelab/affine/private-key` |
| cert-manager | `cert-manager-cloudflare-api-token` | `cloudflare-api-token` | `/homelab/cert-manager/cloudflare-api-token` |
| cordium | Retired cluster configuration reader | none | `/homelab/cordium/agent-auth-token` state tombstone |
| cordium-runners | Retired runner credential reader | none | `/homelab/cordium-runners/github-app-private-key`, `/homelab/cordium-runners/auth-token` retained with their existing grants |
| external-secrets | Terragrunt-managed Kubernetes provider Secret | `aws-ssm-auth` | `/homelab/external-secrets/aws-ssm/access-key-id`, `/homelab/external-secrets/aws-ssm/secret-access-key` |
| cert-manager | reserved for DNS-01 issuer | `cloudflare-api-token` | `/homelab/cert-manager/cloudflare-api-token` |
| tailscale | `tailscale-oauth` | `operator-oauth` | `/homelab/tailscale/oauth-client-id`, `/homelab/tailscale/oauth-client-secret` |
| Tailscale planned authenticated ProxyGroup | `tailscale/harbor-proxy-dockerhub-pull` | `harbor-proxy-dockerhub-pull` / `.dockerconfigjson` | `/homelab/harbor/proxy-dockerhub-pull-password` (existing pull-only robot) |
| public-tunnel staged Harbor reader | `public-tunnel/harbor-proxy-dockerhub-pull` | `harbor-proxy-dockerhub-pull` / `.dockerconfigjson` | `/homelab/harbor/proxy-dockerhub-pull-password` (existing pull-only robot) |
| octelium | Retired client connector reader | none | `/homelab/octelium/client-auth-token` state tombstone |
| octelium-storage | Retired datastore reader | none | `/homelab/octelium/postgres-password`, `/homelab/octelium/redis-password` retained for operator recovery |
| public-tunnel | `public-tunnel-cloudflared-credentials` | `public-tunnel-cloudflared-credentials` | `/homelab/public-tunnel/cloudflare-tunnel-credentials-json`, `/homelab/public-tunnel/cloudflare-tunnel-id` |
| octelium-public | retained legacy Cloudflare credential slots | none | `/homelab/octelium/cloudflare-tunnel-credentials-json`, `/homelab/octelium/cloudflare-tunnel-id` |
| public-tunnel | legacy Bazel writer generation source | none | `/homelab/octelium/bazel-cache-writer-password` (retained until the generator state moves) |
| public-tunnel | `bazel-cache-auth` | `bazel-cache-auth` (bcrypt htpasswd only) | `/homelab/public-tunnel/bazel-cache-writer-password` (same managed writer generator) |
| octelium-public | retired Cloudflare zone-setting token; no runtime consumer | none | `/homelab/octelium/cloudflare-zone-settings-token` |
| octelium | Retired Entra identity | none | `/homelab/octelium/entra/client-id`, `/homelab/octelium/entra/client-secret`, `/homelab/octelium/entra/issuer-url`, `/homelab/octelium/entra/tenant-id` |
| grafana | `grafana-admin` | `grafana-admin` | `/homelab/grafana/admin-user`, `/homelab/grafana/admin-password` |
| grafana | `grafana-azuread-sso` | `grafana-azuread-sso` | `/homelab/grafana/azuread/client-id`, `/homelab/grafana/azuread/client-secret`, `/homelab/grafana/azuread/auth-url`, `/homelab/grafana/azuread/token-url`, `/homelab/grafana/azuread/allowed-organizations` |
| prometheus | `alertmanager-discord-webhook` | `alertmanager-discord-webhook` | `/homelab/grafana/discord-webhook-url` |
| litellm | `litellm-provider-keys` | `litellm-provider-keys` | `/homelab/litellm/master-key`, `/homelab/litellm/openai-api-key` |
| litellm | `litellm-app-keys`, `litellm-telemetry` | mounted only by LiteLLM | `/homelab/litellm/master-key`, `/homelab/litellm/openai-api-key`, `/homelab/openclaw/litellm-app-token`, `/homelab/{nofx,multica,n8n}/litellm-token`, `/homelab/langfuse/project-{public,secret}-key` |
| deluge | `deluge-vpn` | `deluge-vpn` | `/homelab/deluge/vpn/wireguard-config` |
| deluge active-active | `deluge-vpn-harbor-pull` | `deluge-vpn-harbor-pull` | `/homelab/deluge/harbor-pull-password` (generated Harbor pull alias) |
| dispatcharr | `dispatcharr-postgres-env` | `dispatcharr-postgres-env` | `/homelab/media-postgres/dispatcharr-app-password` |
| mastodon | `mastodon-datastores` | `mastodon-datastores` | `/homelab/mastodon/postgres-password`, `/homelab/mastodon/postgres-app-password`, `/homelab/mastodon/redis-password` |
| mastodon | `mastodon-runtime` | `mastodon-runtime` | `/homelab/mastodon/postgres-app-password`, `/homelab/mastodon/redis-password`, `/homelab/mastodon/secret-key-base`, `/homelab/mastodon/encryption-primary-key`, `/homelab/mastodon/encryption-deterministic-key`, `/homelab/mastodon/encryption-salt`, `/homelab/mastodon/vapid-private-key`, `/homelab/mastodon/smtp-password` |
| mastodon owner | `mastodon-runtime` | `mastodon-runtime` (Job-only file mount) | `/homelab/mastodon/admin-password` |
| media-postgres | `media-postgres-auth`, `media-postgres-arr-env` | `media-postgres-auth`, `media-postgres-arr-env` | `/homelab/media-postgres/app-password` |
| langfuse | `langfuse-secrets` | `langfuse-secrets` | `/homelab/langfuse/*`, including app keys and S3 runtime credentials |
| n8n-postgres | `n8n-postgres-auth`, `n8n-postgres-client` | `n8n-postgres-auth`, `n8n-postgres-client` | `/homelab/n8n/postgres-admin-password`, `/homelab/n8n/postgres-app-password` |
| openclaw | `openclaw-secrets` | `openclaw-secrets` | `/homelab/openclaw/app-secret`, `/homelab/openclaw/litellm-app-token`, `/homelab/openclaw/discord-bot-token`, `/homelab/openclaw/grafana/username`, `/homelab/openclaw/grafana/password` |
| kagent PR publisher (automation) | `kagent-pr-publisher` | Mounted files | `/homelab/kagent-pr-resolver/github-app/issuer-id`, `/homelab/kagent-pr-resolver/github-app/private-key` |
| kagent | `kagent-litellm`, `kagent-postgres` | Same as ExternalSecrets | `/homelab/kagent/litellm-token`, `/homelab/kagent/postgres-password` |
| n8n | `n8n-secrets` | `n8n-secrets` | `/homelab/n8n/encryption-key`, `/homelab/n8n/litellm-token`, plus `n8n-postgres-client` from `n8n-postgres` |
| policy-bot | `policy-bot-config` | `policy-bot-config` | `/homelab/policy-bot/github-app/integration-id`, `/homelab/policy-bot/github-app/webhook-secret`, `/homelab/policy-bot/github-app/private-key`, `/homelab/policy-bot/oauth/client-id`, `/homelab/policy-bot/oauth/client-secret`, `/homelab/policy-bot/sessions-key` |
| bulldozer | `bulldozer-config` | `bulldozer-config` | `/homelab/bulldozer/github-app/integration-id`, `/homelab/bulldozer/github-app/webhook-secret`, `/homelab/bulldozer/github-app/private-key` |

| renovate | `renovate` | `renovate` | `/homelab/renovate/github-app/issuer-id`, `/homelab/renovate/github-app/private-key` |
| renovate acceptance (staged) | `renovate-acceptance` | `renovate-acceptance` | `/homelab/renovate/acceptance/github-app/issuer-id`, `/homelab/renovate/acceptance/github-app/private-key` |

The retired `/homelab/github-actions-runner/registration-token` parameter is
not an active secret contract and has no ExternalSecret consumer. It remains in
the OpenTofu declaration as a state tombstone because policy rejects SSM
parameter deletion; remove it only through a reviewed repository-owned state
and secret-retirement workflow.

The retired `/homelab/argocd-image-updater/github-app/*` parameters likewise
have no ExternalSecret, workload consumer, or reader IAM grant. They remain
declared only as OpenTofu state tombstones; remove their values and state
through a separate reviewed secret-retirement workflow.

The shared SSM unit excludes the retired Cordium agent token, Octelium
connector token, and Octelium datastore passwords from workload reader
policies. Keep the encrypted values and OpenTofu state for authorized
recovery. Leave the retired token placeholders as declared on fresh installs.
Cloudflare Tunnel and Bazel cache have separate readers.

Set `reserve_reader_slot` when revoking a parameter already assigned to one of
the managed reader policies. It retains the name's place in the sorted shard
assignment while `reader_access = false` removes its grant. Review the saved
plan per policy so active grants stay in their original shards during rollout.

For Argo CD, `/homelab/argocd/oidc/issuer` is a compatibility copy for the
generated Secret and should match the literal Microsoft Entra issuer committed
in `IaC/homelab/us-west-2/bootstrap/argocd/terragrunt.hcl`; do not reset it to `REPLACE_ME`.

Terragrunt-generated internal values:

- `/homelab/affine/postgres-password`
- `/homelab/affine/redis-password`
- `/homelab/affine/private-key` (P-256 ECDSA PEM)
- `/homelab/litellm/master-key`
- `/homelab/langfuse/salt`, `/homelab/langfuse/encryption-key`, `/homelab/langfuse/nextauth-secret`
- `/homelab/langfuse/postgres-password`, `/homelab/langfuse/redis-password`, `/homelab/langfuse/clickhouse-password`
- `/homelab/langfuse/project-public-key`, `/homelab/langfuse/project-secret-key`
- `/homelab/langfuse/init-user-password` is a retired state tombstone.
  Its replacement value has no consumer or reader grant. Use a fresh path
  for [emergency owner recovery](sso-apps.md#emergency-langfuse-owner-recovery).
- `/homelab/media-postgres/app-password`
- `/homelab/n8n/encryption-key`
- `/homelab/n8n/postgres-admin-password`
- `/homelab/n8n/postgres-app-password`
- `/homelab/openclaw/app-secret`
- `/homelab/openclaw/litellm-token` (retired master-key alias)
- `/homelab/openclaw/litellm-app-token` (active distinct app key)
- `/homelab/policy-bot/github-app/webhook-secret`
- `/homelab/policy-bot/sessions-key`

`/homelab/openclaw/litellm-token` remains a retired master-key alias and has no
workload consumer. OpenClaw uses only its distinct
`/homelab/openclaw/litellm-app-token` caller key.

See [manual synchronization](#manual-synchronization) for SSM credential
rotations and the periodic Renovate recovery check.

LiteLLM batches Langfuse spans for up to 15 seconds and limits individual
span attribute strings to 16,384 characters. Large tool schemas or prompts
can be truncated in traces. Model requests are unchanged. Allow for export
delay when checking attribution. An abrupt stop can lose queued spans.
Check a tagged generation after rollout and compare daily raw object counts
at similar request volume. Revert the two OTEL settings to restore SDK defaults.

LiteLLM consumes the Langfuse project keys through its dedicated
`litellm-telemetry` Secret and performs trusted app-attributed export. No caller
receives a direct OTLP credential. `IaC/homelab/us-west-2/apps/langfuse/blob-storage` creates the distinct S3
runtime credential pair under the same prefix; External Secrets receives exact
additional reader names instead of a wildcard IAM grant.

AFFiNE receives separate generated PostgreSQL and Redis passwords plus a
generated P-256 ECDSA private key. The signing key is stored as a KMS-encrypted
SSM SecureString and must remain stable across restarts because AFFiNE derives
token signatures and application-data encryption from it. Rotate it only with
a documented session invalidation and encrypted-data recovery plan.

OpenClaw reads `/homelab/openclaw/app-secret` as `APP_SECRET` and
`OPENCLAW_GATEWAY_TOKEN`. Bootstrap stores `gateway.auth.token` as an
environment-backed SecretRef to `OPENCLAW_GATEWAY_TOKEN`, which keeps gateway
auth out of plaintext config and prevents startup from depending on generated
token files under the container user's home directory.

OpenClaw reads `/homelab/openclaw/discord-bot-token` as
`DISCORD_BOT_TOKEN`. The pod bootstrap installs the official external Discord
package from npm at the exact running OpenClaw image version in pod-local
storage before config validation, with no floating or ClawHub fallback. It
fails startup if the exact package cannot install; when Discord channel config
is active, a runtime load failure also blocks startup.
Bootstrap then writes a SecretRef to the environment-backed token instead of
copying the token into OpenClaw config. Replace the placeholder directly in SSM
before relying on Discord, then bump
`homelab.rst.io/openclaw-discord-bot-token-ssm-version` in
`clusters/homelab/apps/openclaw/values.yaml` to the resulting SSM parameter
version so GitOps rolls OpenClaw. OpenClaw no longer uses ChatGPT Pro or Codex
OAuth credentials for inference.

OpenClaw reads `/homelab/openclaw/grafana/username` and
`/homelab/openclaw/grafana/password` as `GRAFANA_USERNAME` and
`GRAFANA_PASSWORD`. These credentials let Claw inspect Grafana dashboards and
alerts during homelab incident triage. Replace both placeholders directly in
SSM, then bump `homelab.rst.io/openclaw-grafana-login-ssm-version` in
`clusters/homelab/apps/openclaw/values.yaml` to the latest SSM parameter
version so GitOps rolls OpenClaw and reloads the environment variables.

The OpenClaw GitHub App SSM parameters remain as retained state tombstones.
No OpenClaw ExternalSecret reads them and the Pod receives no App key, IDs, or
mount. Rotate the previously mounted key after the App scope review in #859;
do not reintroduce the key while the application sandbox is disabled.

The Cordium runner and credential intake workflow are retired. The two
`/homelab/cordium-runners/` slots, their exact IAM grants and the namespace's
shared-store allowance remain declared pending separate credential retirement.
The runner ExternalSecret is retired. Leave these slots at their declared
placeholders on fresh installs and preserve existing values through ordinary
reconciliation.

Octelium portal login previously used Microsoft Entra OIDC. After native
teardown, the existing `IaC/homelab/us-west-2/apps/octelium/azuread` unit
retires the Octelium app and password. Its existing SecureString addresses
and values remain managed at `/homelab/octelium/entra/*`. External Secrets has
no reader grant for these parameters. The scoped retirement plan deletes the
dedicated Entra app and password while preserving the four parameters in place.

The shared Cloudflare connector reads the two `/homelab/public-tunnel/`
parameters through External Secrets. A fresh install creates the write-only
slots and supplies the matching tunnel credential and ID separately. See the
[connector runbook](../runbooks/public-tunnel.md). The
old `/homelab/octelium/` slots are retained for separate credential retirement.

The tailnet resolver reads the approved Traefik Service and requires no DNS
write token. The guarded public-record retirement helper reads the existing
scoped cert-manager Cloudflare DNS token from SSM. It removes only A/AAAA/CNAME
records for the 26 approved non-apex app subdomains after the owner tailnet DNS
handoff and client acceptance. The public apex, mail and certificate validation
records, Cloudflare zone, four legacy callback/CI/carrier names, unrelated
names, and other record types remain. API responses and token values stay out
of public logs. Follow the [current 26-name cutover](../runbooks/feature-validation/retire-public-app-dns-validation.md)
from a clean reviewed `main` checkout.

The cert-manager Cloudflare value should be a scoped API token with permission
to read the zone and edit DNS records for `stinkyboi.com`; do not store the
token itself in git. The cert-manager ExternalSecret uses `OnChange` refresh;
rotate its declared source through the reviewed secret workflow, without
hand-editing the Kubernetes Secret. Check its Ready condition, the Cloudflare
ClusterIssuer, and both Traefik and Istio Certificates before and after public
app subdomain retirement.

## Grafana Microsoft Entra SSO

The [Grafana identity stack](../../IaC/homelab/us-west-2/apps/grafana/terragrunt.stack.hcl)
generates its `azuread` unit using the repository's
[Entra OIDC module](../../IaC/terragrunt-catalog/modules/azuread-oidc-application/sso.tf).
For a fresh deployment:

1. Apply `IaC/homelab/us-west-2/shared/aws-ssm-parameters` so External Secrets can read the
   `/homelab/grafana/azuread/*` parameter names after the Entra unit creates
   them.
2. Apply the generated `IaC/homelab/us-west-2/apps/grafana/azuread` unit
   through the reviewed Terragrunt path with the approved Entra provider login.
3. Sync Grafana through Argo CD so `grafana-azuread-sso` is mounted into the
   Grafana pod and the `auth.azuread` provider can read the generated values.
   Verify a new Entra sign-in with the expected Grafana role.

The Entra application unit registers `https://grafana.stinkyboi.com/` and
`https://grafana.stinkyboi.com/login/azuread` as redirect URIs, writes the
client ID and generated one-year client secret to SSM, and derives the
tenant-specific authorization and token URLs from the active AzureAD client
configuration. The former Octelium Entra registration was retired through
[#2361](https://github.com/Stuhlmuller/homelab/pull/2361).

### Rotate the Grafana Entra client secret

The current Entra module manages one password and has no rotation trigger.
An unchanged apply leaves that password in place. Before expiry, confirm local
Grafana administrator sign-in and prepare a reviewed IaC change that declares
a second credential on the same Entra application, retains the original, and
points the existing SSM parameter to the new credential. Record the current
SSM version. Stop if the staging plan revokes the old credential or replaces
the app registration. Apply only the reviewed identity change and confirm
the SSM version and modification time advanced. Use an approved AWS profile
in place of `ROTATION_PROFILE`.

```sh
aws --profile ROTATION_PROFILE --region us-west-2 ssm describe-parameters \
  --parameter-filters \
  'Key=Name,Option=Equals,Values=/homelab/grafana/azuread/client-secret' \
  --query 'Parameters[0].[Version,LastModifiedDate]' --output text
```

1. Record the current ExternalSecret refresh timestamp. Change a non-secret
   `homelab.rst.io/azuread-sso-revision` annotation in the top-level `metadata`
   of `grafana-azuread-sso` in
   [externalsecret.yaml](../../clusters/homelab/apps/grafana/externalsecret.yaml).
   After that change reaches Grafana's Argo CD Application, require the live
   annotation to match the reviewed revision, `Ready=True`, and a refresh
   timestamp newer than the previous refresh and the SSM update.

   ```sh
   kubectl -n monitoring get externalsecret grafana-azuread-sso \
     -o jsonpath='{.metadata.annotations.homelab\.rst\.io/azuread-sso-revision}{"\n"}'
   kubectl -n monitoring get externalsecret grafana-azuread-sso \
     -o jsonpath='{.status.refreshTime}{"\n"}{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
   ```

   The ExternalSecret uses `OnChange`, so an SSM update alone leaves the
   Kubernetes Secret on the previous version. If refresh fails, keep the
   running Grafana Pod and the previous Entra credential while diagnosing it.

2. Once the refresh passes, set `homelab.rst.io/azuread-sso-revision` to the
   same revision under `podAnnotations` in
   [Grafana values.yaml](../../clusters/homelab/apps/grafana/values.yaml) through
   a separate reviewed change. Use a separate revision in Git so Argo CD
   reconciles the Secret before it can replace the Pod. Grafana resolves
   the mounted `$__file` settings at startup. The `Recreate` deployment
   strategy briefly interrupts Grafana during Pod replacement.

   ```sh
   kubectl -n monitoring get deployment grafana \
     -o jsonpath='{.spec.template.metadata.annotations.homelab\.rst\.io/azuread-sso-revision}{"\n"}'
   kubectl -n monitoring rollout status deployment/grafana --timeout=5m
   ```

   Verify the new revision and confirm Grafana is Synced and Healthy in Argo
   CD at the reviewed rollout revision. Sign in with Microsoft Entra from a
   fresh browser session and verify the expected role. Also confirm local
   administrator access before removing the old credential through a separate
   reviewed identity change.

If sign-in fails before retirement, use a reviewed identity change to point
the existing SSM parameter back to the original credential while both remain
valid. Confirm the SSM version advanced and repeat the ExternalSecret refresh
and Pod rollout with a fresh rollback revision. Record only credential
identities, versions, timestamps, and outcomes. Keep the SSM value, mounted
Secret data, and OAuth tokens private.

### Deluge VPN

The live `deluge-vpn` ExternalSecret reads
`/homelab/deluge/vpn/wireguard-config` as `wg0.conf`. Gluetun's native AirVPN
provider uses the profile's private key, preshared key, and IPv4 interface
address. Its bundled AirVPN metadata supplies the server. After updating SSM,
bump `homelab.rst.io/wireguard-profile-ssm-version` on both the ExternalSecret
and pod template so the Secret refreshes and Deluge rolls. Six retired
split-profile parameters remain non-readable state tombstones.

The staged active-active profile declares the following additional
SecureString contracts for each literal path name `a` and `b`.

| Parameter suffix under `/homelab/deluge/vpn/<path>/` | Content | Consumer |
| --- | --- | --- |
| `airvpn-profile` | AirVPN WireGuard export with numeric IPv4 endpoint | Gateway for that path |
| `gateway-transit` | JSON with `private` gateway key and `peer_public` Deluge key | Gateway for that path |
| `client-transit` | JSON with `private` Deluge key and `peer_public` gateway key | Deluge network init and health controller |

Each gateway uses a distinct AirVPN device and transit keypair. Deluge uses
a distinct transit keypair per path. The staged ExternalSecrets use
`refreshPolicy: OnChange`. Rotate a single gateway at a time and bump its
ExternalSecret and pod-template annotations together. Keep the original
`deluge-vpn` contract available during rollback. See the
[staging and acceptance procedure](deluge-active-active-vpn.md).

Sonarr, Radarr, and Prowlarr use the PostgreSQL password contract in
`media-postgres-arr-env`. Application passwords, API keys, and integrations
remain on the respective /config volumes.
The media PostgreSQL backup CronJob mounts the `POSTGRES_PASSWORD` key from
`media-postgres-auth` and creates a private libpq password file in memory for
the backup process.

n8n stores its Terragrunt-generated first-boot encryption key in SSM. The app
and workflow-migration init container receive that value as
`N8N_BOOTSTRAP_ENCRYPTION_KEY` and export it as `N8N_ENCRYPTION_KEY` only when
`/home/node/.n8n/config` does not exist. After first boot, the active instance
key persists on the `/home/node/.n8n` volume.

The dedicated `n8n-postgres` app uses two generated SSM passwords. The admin
password stays in `n8n-postgres-auth` for the PostgreSQL container, while the
application password is also rendered into `n8n-postgres-client` and mounted
into n8n as a file read through `DB_POSTGRESDB_PASSWORD_FILE`.

Alertmanager materializes the Discord webhook at
`/homelab/grafana/discord-webhook-url` through a Prometheus-owned External
Secret. Grafana-managed alerts route to the in-cluster Alertmanager contact
point, and Alertmanager sends them to Discord with the URL rendered into the
controller-managed `alertmanager-discord-webhook` config Secret. Grafana
provisioning deletes the retired
direct `homelab-discord` and `homelab-openclaw-alert-hook` receiver UIDs so
persisted Grafana state cannot keep retrying removed integrations. If the
Discord webhook is replaced in SSM, bump
`homelab.rst.io/discord-webhook-ssm-version` on
`alertmanager-discord-webhook` and Alertmanager pod metadata. The separate
OpenClaw hook token remains an OpenClaw-owned caller contract; Alertmanager's
standard webhook body is incompatible with its required `message` payload.

Policy Bot stores its GitHub App credentials in SSM and renders them into the
file-backed `policy-bot-config` Kubernetes Secret. Replace the GitHub App ID,
private key, OAuth client ID, and OAuth client secret placeholders with values
from the GitHub App. Policy Bot calls the app ID `integration_id`; store the
GitHub App ID in `/homelab/policy-bot/github-app/integration-id`, not the app
installation ID or OAuth client ID. A startup log containing
`failed to get configured GitHub app` and `404 Integration not found` from
`https://api.github.com/app` means GitHub rejected that app ID/private-key
pairing. The `policy-bot-config` ExternalSecret uses `refreshPolicy: OnChange`,
so after correcting SSM values, make a repo-owned metadata change to
`clusters/homelab/apps/policy-bot/externalsecret.yaml` and sync through Argo CD
so the Kubernetes Secret is rendered again. The webhook secret is generated by
Terragrunt; copy it from SSM into the GitHub App webhook settings so GitHub
deliveries to `/api/github/hook` validate. The Deployment runs one replica
after those GitHub-App-owned placeholders are replaced; scale it back to zero
in git before reintroducing placeholder config.

Renovate reuses the App credentials held by the separate
`Stuhlmuller/renovate` GitHub Actions runner. Protected transfer run
`39196912858` on 2026-10-19 wrote only the fixed issuer ID and private-key
parameters through the temporary OIDC role. Both SecureStrings reached version
2, and no key entered this repository or a workflow artifact.
The `renovate` ExternalSecret in `automation` projects them into the `renovate`
Secret as `issuer-id` and `private-key`, mounted read-only as files under
`/var/run/secrets/renovate`. It refreshes hourly. After transfer,
it refreshed at 03:56:19 UTC with `Ready=True` and a changed target Secret
resource version. At that check, the CronJob was suspended with no Job. The
temporary transfer role was later retired through the reviewed saved-plan path:
a read-only IAM lookup returned `NoSuchEntity`, and a fresh full-unit plan had
no changes. The [operator receipt](operator-infrastructure.md#renovate-app-credential-transfer-and-role-retirement)
records those checks. The [hourly CronJob](../../clusters/homelab/apps/renovate/cronjob.yaml)
is now declared unsuspended in [full dry-run mode](../../clusters/homelab/apps/renovate/config.js);
the legacy Action remains the only writer until cutover. Rotation requires a
reviewed reintroduction of the same limited role, a later ExternalSecret
refresh, and a Job using the same App identity before retiring the grant again.
See the [Renovate runbook](renovate.md).

### Renovate Harbor readers

The [hourly runner](../../clusters/homelab/apps/renovate/cronjob.yaml) also
consumes the existing [canary reader](../../clusters/homelab/apps/argocd-image-updater/proxy-readers-externalsecrets.yaml)
in `automation`. Only the main container mounts the
`harbor-proxy-dockerhub-pull` Secret's `.dockerconfigjson` key at
`/var/run/secrets/renovate-harbor/config.json` read-only. Its registry
robot can pull from the entire Docker Hub proxy project. The cache
initializer and acceptance observer do not receive this mount. The
[runner configuration](../../clusters/homelab/apps/renovate/config.js)
checks the project path and robot identity before requesting a GitHub
App token.

The hourly runner mounts the GHCR proxy reader separately from the
[typed Docker config projection](../../clusters/homelab/apps/renovate/harbor-ghcr-reader.yaml)
in `automation`. Only the main container mounts the `.dockerconfigjson` key at
`/var/run/secrets/renovate-harbor-ghcr/config.json`. The existing robot can pull
from the GHCR proxy project. The SSM policy binds the reader parameter to
this exact ExternalSecret and target.
Renovate selects this reader on port 5443. During rotation advance the
ExternalSecret revision after rotating the existing GHCR reader parameter,
then verify the next hourly dry run.

The [Quay reader](../../clusters/homelab/components/harbor-readers/quay/reader.yaml)
uses the typed `harbor-proxy-quay-pull` target in `automation`. The primary
container reads `/var/run/secrets/renovate-harbor-quay/config.json` for
Harbor port 5445. Rotate the existing Quay reader and advance the shared
component revision. Verify each consumer after reconciliation.

The shared Docker Hub ExternalSecret refreshes on change. During rotation advance its
revision alongside the other Docker Hub readers and verify the next hourly
[registry lookups](renovate.md#verify-harbor-lookups) and the canary pull.
Retain this projection while either consumer needs it.

### Renovate acceptance observer

The temporary acceptance observer uses a separate, read-only GitHub App. Its
two Standard SecureString placeholders must first be created by a reviewed
apply of `IaC/homelab/us-west-2/shared/aws-ssm-parameters`. From the exact
reviewed, clean remote
`main`, use an existing operator SSO profile and the repo-owned manifest flow:

Open the printed loopback URL on the same machine, create the App under the
`Stuhlmuller` organization, then use the printed installation URL to install
it on **all repositories**. The manifest requests repository read access for
Administration, Checks, Contents, Issues, Metadata, Pull requests, Commit
statuses, and Dependabot alerts, plus organization Members read access.
It subscribes to no events and disables webhook delivery. The script checks
the org ownership, exact read grants, no events, AWS account, SSO identity,
and both version-one placeholders. It exchanges GitHub's one-hour code in
memory and sends the PEM to SSM through AWS CLI stdin. It prints no key,
token, or SSM value. Verify
the completed installation from that same reviewed main:

If intake stops after GitHub creates the App, keep the public App ID printed
before either SSM write. If the private-key slot reached version 2 but the
issuer slot remains the version-one placeholder, resume that exact App from
the current reviewed main:

`resume` checks the stored key against that App's exact name, organization,
read grants, and event policy before writing only the acceptance issuer slot.
It rechecks both SSM slots immediately before that write. If the issuer write
succeeded but its CLI receipt was lost, the same command verifies the complete
version-two pair without another write. It refuses any other slot state; in
particular, a failed first key write leaves both placeholders and requires a
separately reviewed owner cleanup of the newly created App before starting a
fresh registration. Never paste the PEM or SSM values into a recovery command.

Only after verification should a reviewed GitOps change include
`clusters/homelab/apps/renovate/acceptance-externalsecret.yaml`, check its
`Ready=True` condition and target Secret metadata without reading values, and
later unsuspend the acceptance Jobs. All acceptance Pods mount the read-only
App Secret `renovate-acceptance` at `/var/run/secrets/renovate-acceptance`;
they cannot read the writer's `renovate` Secret. The inventory Job alone also
mounts the one-shot review Secret described below. The intake accepts initial
placeholders only. Rotation needs a separately reviewed path.

### Retire the temporary acceptance identity

After the seven-day report is reviewed, complete the T047 ledger cleanup and
remove all acceptance Jobs, CronJobs, the ledger claim, and the acceptance
ExternalSecret from Kustomize through reviewed GitOps. Confirm Argo CD is
synced, no acceptance Pod or Job remains, and both the
`renovate-acceptance` ExternalSecret and target Secret are absent in
`automation`. The target uses `creationPolicy: Owner`, so pruning the
ExternalSecret garbage-collects the Secret; `deletionPolicy: Delete` also
removes it if both SSM sources disappear first. Do not remove SSM values while
either Kubernetes object remains.

Before deleting the App, refresh `reviewed_main_sha` to the then-current clean
remote `main`, run the `verify` command above, and record its numeric App ID
and slug. An organization owner or App manager can delete the App registration
through [GitHub's Developer settings](https://docs.github.com/en/apps/maintaining-github-apps/deleting-a-github-app).
Its deletion also uninstalls every installation. **Obtain explicit owner
authorization for this exact provider UI deletion when T047 is ready.**
Confirm the recorded App ID is absent from the organization installation list
at `GET /orgs/Stuhlmuller/installations`; an unauthorized or failed query is
not an absence receipt. Do not delete or alter the production Renovate writer
App.

In a separate reviewed IaC change, remove only the two
`/homelab/renovate/acceptance/github-app/` parameter blocks from
`IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl`.
Generate the stack, inspect a saved plan for those two SecureString destroys
and the corresponding reader-policy contraction, then apply that exact plan
through the declared operator workflow. Verify both names are absent from
SSM metadata in account `716182248480`, region `us-west-2`, without reading
any value. Stop if the plan touches `/homelab/renovate/github-app/` or any
unrelated resource. Remove the staged ExternalSecret and one-time intake code
in the reviewed cleanup change once no longer needed.

At cutover, deleting the old workflow is insufficient: GitHub can rerun a
historical workflow revision while its repository Actions private-key secret
still exists. After the old workflow and all unfinished runs are gone, use the
reviewed fixed-target script in `Stuhlmuller/renovate` to retire only
`RENOVATE_PRIVATE_KEY`. Require its current-main receipt proving the SSM
SecureStrings are past placeholder versions, the ExternalSecret refreshed
after transfer, the Actions key is absent, and no old run remains. Only then
enable cluster writes through GitOps. For rollback, first suspend the cluster
CronJob through reviewed GitOps, verify exact Argo CD sync and all Renovate
Jobs and Pods drained, then repair or revert the same cluster runner through
reviewed desired state. Before its first proven write-enabled run, return to
full dry-run or suspension and record the no-writer gap. Keep the old Actions
key absent. Legacy restoration requires a fresh credential-free GitHub-hosted
probe of the Harbor Docker datasource route before key restore. If that route
is unavailable, repair the cluster path instead. Once the probe passes, the
guarded companion restore script can read the fixed SSM private-key path and
restore only the repository Actions secret, even if External Secrets is
unavailable; restore the old workflow through a separate reviewed PR while
the cluster remains stopped. Retire that key again before cluster writes resume.

## Harbor private registry

The independent Core registry operator unit generates a dedicated ECR reader
key in `/homelab/harbor/ecr-pull/access-key-id` and
`/homelab/harbor/ecr-pull/secret-access-key`. Both are encrypted SSM parameters.
The existing External Secrets reader selects those exact names. The ECR reader
can obtain a registry token and pull only from the private Core repository.
The GitOps cutover uses External Secrets to refresh the 12-hour ECR token in a
namespace-local image pull Secret. Core only uses that Secret for kubelet
pulls. See the [historical ECR cold-pull recovery](harbor-image-mirroring.md#verify-a-historical-ecr-cold-core-pull).

The Docker Hub, GHCR and Quay proxy readers use separate generated SSM
parameters. Harbor's ExternalSecret projects them into its bootstrap Secret;
the PostSync bootstrap maintains a pull-only robot scoped to each private proxy
project. These same approved parameters feed the Image Updater's distinct
controller-namespace pull Secrets below.

The generated `/homelab/harbor/` contract owns administrator, encryption,
internal-service, PostgreSQL and project-robot passwords. External Secrets
materializes `harbor-secrets`; repository-owned bootstrap uses mounted files.
The NOFX namespace reads only `/homelab/nofx/harbor-pull-password`, a generated
alias of the pull robot credential, into its Docker-config Secret. CI reads
`/homelab/harbor/mirror-robot-push-password` only for protected public-mirror
publication. The Stage A saved plan has created and metadata-verified
`/homelab/harbor/mirror-robot-pull-password`; it is used for authenticated Harbor
publication receipts and the later Talos registry-auth candidate. The Stage B
`harbor-secrets` revision advances its `OnChange` annotation to `v4` so External
Secrets can reconcile the new key. Parameter creation alone does not create a
Harbor robot, grant a workload registry access, or change a node; wait for the
Harbor PostSync bootstrap and the separately reviewed Talos path. See the
[reader prerequisite](harbor-image-mirroring.md#mirror-reader-prerequisite) and
[Harbor contract](../operations/harbor-oci.md).

The three private proxy projects have distinct generated
`/homelab/harbor/proxy-dockerhub-pull-password`,
`/homelab/harbor/proxy-ghcr-pull-password`, and
`/homelab/harbor/proxy-quay-pull-password` parameters. Apply and verify all
three parameters before merging the Harbor ExternalSecret and bootstrap changes.
After External Secrets refreshes `harbor-secrets`, the Harbor PostSync bootstrap
reconciles the project-scoped pull robots.
The Homepage pilot reads only the GHCR parameter through the
`monitoring/homepage-harbor-pull` ExternalSecret. Its Docker configuration
uses the Harbor GHCR project path as the auth key.

The curl canary uses the same project-scoped Docker Hub reader through
`automation/harbor-proxy-dockerhub-pull`. The [existing SSM allowlist](../../policy/kubernetes.rego)
matches the namespace, ExternalSecret name, target name, Docker config type
and exact parameter. This leaves other readers in `automation` denied.
Rotate the controller and kubelet Secrets together and verify an authenticated
pull from a worker without the candidate digest before enrollment.

The [Tailscale projection](../../clusters/homelab/apps/tailscale/harbor-pull-secret.yaml)
materializes the same reader as `tailscale/harbor-proxy-dockerhub-pull`, with
Docker authentication restricted to `harbor.stinkyboi.com/proxy-dockerhub`.
The existing scoped-reader policy binds its exact namespace, ExternalSecret and
target names, Docker config type, single `password` mapping and SSM key. It adds
no namespace-wide Harbor prefix or upstream parameter. Materialization is
separate from the planned authenticated ProxyGroup rollout: this declaration
does not attach the Secret to a Pod, ServiceAccount or operator configuration.
Before that separate rollout, verify ExternalSecret readiness and target type
without reading Secret data. Rotate this projection with the other Docker Hub
readers by advancing its generated Secret revision annotation; its `OnChange`
policy does not automatically refresh after an SSM-only rotation. Retain the
shared robot and upstream parameter if this projection is later removed.

The [public-tunnel projection](../../clusters/homelab/apps/public-tunnel/harbor-pull-secret.yaml)
uses the same existing project-only Docker Hub reader and exact scoped-reader
policy. It materializes independently and does not add a consumer to the shared
connector. After ExternalSecret readiness and target metadata checks, verify an
authenticated pull with a short-lived Pod using `imagePullSecrets`, without
mounting the Secret or printing its contents. Any consumer migration remains a
separate staged change.

For signed homelab images, the [controller reader](../../clusters/homelab/apps/argocd-image-updater/homelab-reader.yaml)
uses the existing homelab pull-only robot. Its Docker config matches the
homelab project path. On rotation advance the generated Secret revision
annotation with the other readers of that parameter. Verify ExternalSecret
readiness and an authenticated reconciliation. The [public verification
key](repo-rules.md#harbor-image-verification-key) is separate from SSM.

The Image Updater uses one `argocd`-namespace ExternalSecret per proxy project,
targeting `harbor-proxy-dockerhub-pull`, `harbor-proxy-ghcr-pull`, and
`harbor-proxy-quay-pull`. Each produces a Docker config Secret containing only
that project's pull-only Harbor robot. The controller's pinned chart grants its
service account Secret reads through a namespaced Role; these credentials are
not mounted into workload Pods. The separate `monitoring/homepage-harbor-pull`
Secret remains for kubelet image pulls by Homepage. OnChange rotation requires
advancing each ExternalSecret's generated-secret revision annotation after the
SSM parameter changes.

The protected native Chainguard receipt workflow has an inline AWS session
policy for only `/homelab/harbor/robot-pull-password` and
`/homelab/harbor/robot-scan-password`. It writes each value to a private
temporary file, passes the pull password only to `skopeo --password-stdin`, and
uses the scan password only for exact child-image scan queries through the
existing Harbor transport. The pull robot has only repository pull permission;
the separate `robot$homelab+scan` identity has only project-scoped
`artifact:read`. Neither credential reaches workflow environment, arguments,
JSON, logs, or artifacts. The receipt creates no in-cluster scanner Job and
does not mount or rely on the administrator password, a ConfigMap, or a
NetworkPolicy for its scan evidence.

The native Chainguard receipt scan robot needs
`/homelab/harbor/robot-scan-password` before its ExternalSecret consumer can
become Ready. This declaration generates the password and adds its exact ARN to the
existing External Secrets reader policy. The parameter is present as a version 1
`SecureString`, and read-only IAM inspection confirmed its exact reader grant.
A targeted saved plan from `main` at `f6506136` on 2026-10-18 found no changes.
This prerequisite
alone does not refresh `harbor-secrets`, create the Harbor robot, or start a
receipt workflow.

The active Harbor Kustomization renders `harbor/harbor-pull`, a Docker-config
Secret from the existing `/homelab/harbor/robot-pull-password` parameter. The held
[private-core candidate](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/private-core-candidate/README.md)
uses it as a prerequisite. Native-image activation waits for reviewed
publication, scans, recovery clearance and ExternalSecret readiness.
`OnChange` refresh requires a declared annotation revision after rotation.

The vulnerability exporter's tokenless ServiceAccount uses
`harbor/harbor-proxy-dockerhub-pull` for kubelet pulls. The shared ExternalSecret
uses the existing `/homelab/harbor/proxy-dockerhub-pull-password` parameter.

## Uptime Kuma owner credential

`/homelab/uptime-kuma/admin-password` is generated once by the
[shared SSM catalog](../../IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl)
with 48 random alphanumeric characters. It is not an external placeholder.
The existing exact-parameter reader policy supplies External Secrets;
[the projection](../../clusters/homelab/apps/uptime-kuma/externalsecret.yaml) creates
`monitoring/uptime-kuma-admin`, key `admin-password`, with OnChange refresh and
retained deletion behavior. Policy permits this exact key in `monitoring`, not
an unrestricted application prefix. The nonsecret native username is `admin`.

Only bootstrap, reconciliation and the isolated restore verifier mount the
password file. The main server has no credential mount or Kubernetes API token.
Bootstrap creates an owner only when none exists; existing-account login failure
stops initialization without resetting the database. Changing SSM alone is not
a native password rotation procedure. The verifier uses a separate
`uptime-kuma-restore` identity without production backend grants, and only logs
in after fencing a disposable copy; it cannot bootstrap or reconcile that copy.
Never log or archive the mounted password. Backup archives still contain native
account hashes and private monitoring data and must remain private.

## AdGuard administrator credential

The shared SSM unit generates `/homelab/adguard/admin-password` as a 32-character
alphanumeric SecureString. Its exact reader ARN is granted to External Secrets;
there is no new namespace-wide SSM prefix grant. `automation/adguard-config`
uses OnChange and an explicit revision marker. Its template emits only the
bcrypt hash into initialized JSON configuration; no plaintext password enters
Git or the AdGuard configuration. The username is `admin`.

## Retired media backup

The shared reader policy no longer includes the three media backup parameter names. See [media backup retirement](media-cloud-backup.md).
