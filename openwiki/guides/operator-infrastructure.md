---
type: runbook
title: "Operator-owned infrastructure"
description: "Operator-owned infrastructure for the homelab."
tags: [homelab, guides]
generated: { by: "codex", at: "2027-01-02T07:48:04.280Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-02T07:48:04.280Z
sources:
  - id: openwiki-source-001f802d0fb7e135696b08da
    resource: repo://IaC/homelab/us-west-2/operator/terragrunt.stack.hcl
  - id: openwiki-source-da1c62ec7717f978964e0a11
    resource: repo://IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/main.tf
  - id: openwiki-source-a8c5002b151643dbdeffb174
    resource: repo://IaC/terragrunt-catalog/modules/openclaw-gcp/main.tf
---

# Operator-owned infrastructure

`IaC/homelab/us-west-2/operator` contains declarative prerequisites that require focused operator
review, including automation identity permissions and recovery storage. These
units use the shared remote state and repository modules, but the GitHub
plan/apply workflows do not traverse this directory.

Run an operator unit only with a reviewed administrator session, after its
format, validation, and plan checks pass. This separation prevents a compromised
workflow from widening the permissions of its own AWS role while keeping the
bootstrap policy reproducible and reviewable.

## OpenClaw Gmail

Generate the operator stack and plan only
`IaC/homelab/us-west-2/operator/openclaw-gcp` with local Google Application
Default Credentials and the usual AWS backend access. Review the saved plan
before applying from current `main`. Expect one protected OpenClaw project
in the Workspace organization and the Gmail API. Leave billing unlinked.
Verify the project parent and enabled service, then check for an empty plan.

In Google Auth Platform, configure an internal audience and a dedicated desktop
client. Keep operator credentials separate from mailbox authorization. Import
the client through stdin with `gog --client gmail auth credentials set -`
inside the app container. Limit consent to identity and `gmail.modify`.
The bundled CLI's default Gmail request includes extra settings scopes.
Verify the authorized account and list labels privately without sending mail.
Revoke the Google grant before retiring the client.

## LiteLLM Bedrock

Generate the operator stack, then plan and apply only
`IaC/homelab/us-west-2/operator/litellm-bedrock` from reviewed `main`. Review
the private saved plan. The unit owns one dedicated IAM user, its
inference-only policy and access key, and the encrypted SSM profile consumed by
LiteLLM. The plan and state can contain the AWS credential.

See [Terragrunt cutover status](terragrunt-pipelines.md) for live apply
availability. Verify shared SSM reader grants before Application registration.
Check the `ai/litellm-bedrock` ExternalSecret, then verify the changed chat routes
using the [gateway contract](../architecture/ai-observability.md#bedrock-chat).
The operator unit also manages the public account model agreement for GPT‑6.2
Sol. The gateway identity has inference permissions scoped to the declared
models. To roll back a route, retain the account agreement and remove just
the route and its inference permissions.

## Entra CI provider identities

`azuread-ci-identities` declares separate GitHub OIDC identities for protected
plans and production applies, including federation and Microsoft Graph grants.
Use the existing human Azure CLI operator to bootstrap this unit; CI must not
traverse it or own either provider application. No client secret or paid license
is needed. Follow the [provider runbook](entra-terraform-provider.md)
for encrypted plans, stable application ownership, environment protection,
credential-selector publication and real CI acceptance.

## Entra `stuhlmuller.net` pilot

`entra-owner-mail` is a state-only retirement unit for the failed mail-only
Graph PATCH. It accepts no private inputs and must not call Graph. The patch
cannot release the owner's SMTP alias, so it is not a route to the required
UPN and must not be restored.

`entra-stuhlmuller-domain` reads the existing Entra domain through Microsoft
Graph and requires a verified, federated, non-default, non-initial domain.
The one-shot verification already ran. The steady-state unit forgets only the
old action in OpenTofu state using `destroy = false`; it cannot write to Graph.
The separate `entra-domain-verification` catalog module remains available for
a new managed domain after its DNS owner publishes the TXT record.

`entra-emergency-global-admin` declares one cloud-only
`homelab-emergency-admin@<tenant>.onmicrosoft.com` recovery account and its
permanent Global Administrator assignment. Its source-controlled
`emergency_global_admin_enabled` literal defaults to false, so direct and
run --all apply/destroy commands exclude it. A separate signed, reviewed change
may set it true after explicit authorization; its reviewed plan must create only
the user, bootstrap password, and assignment. Test a fresh login, then restore
the literal to false without changing the protected resources before conversion.

Grafana retains immutable owner object-ID references. The
blocked one-off external-to-internal conversion helper and portal exception
have been removed. The federated target remains unresolved. No identity
or recovery-account state changes as part of that source cleanup.

## Media backup storage and certificate federation

The [retired media uploader](media-cloud-backup.md) has no operator unit.
The application and etcd backup units have separate storage and identities.

## Etcd Offsite Backup Storage

`etcd-backup-storage` owns a dedicated private, versioned S3 bucket in
`us-east-1` using the existing account and AWS-managed S3 encryption key. Its
only lifecycle cleanup removes incomplete multipart uploads after seven days;
completed backup versions have no automatic expiration. No CI permissions
change. Follow the [focused saved-plan workflow](etcd-offsite-storage.md)
with an existing administrator session. Generic CI validates this unit offline
but does not live-plan or apply it. Bucket creation does not publish snapshots
or prove offsite recovery; those verification steps remain separate.

## Octelium resource-store backup publisher

The `octelium-rscstore-backup` workflow and publisher are retired. The
operator unit keeps the IAM role and its permissions boundary in state.
The role denies the former GitHub OIDC environment subject, and the unit
no longer declares an inline publication policy. The boundary sets a
maximum on permissions and grants no access by itself.
[IAM declaration](../../IaC/terragrunt-catalog/modules/aws-octelium-rscstore-backup/main.tf)

The shared versioned backup bucket remains separate from publisher retirement.
For an approved historical recovery, use an existing authorized read-only AWS
profile with access to the selected S3 object versions and encrypted
checksums. Follow the [retained archive procedure](application-recovery.md#retained-octelium-archives)
to verify the recorded marker and payload versions.

## GitHub Actions apply-role policy

`github-actions-plan-role` owns only the plan identity, policy and attachment.
Generate the operator stack and run `terragrunt run -- test` in
`IaC/homelab/us-west-2/operator/github-actions-plan-role`. Its state key is
`IaC/homelab/operator/github-actions-plan-role/terraform.tfstate`. Follow
the [cutover sequence](ci-cd.md) and check both complete plans. There was
no plan identity in the shared state when the units were separated. If one
exists in either state, stop and reconcile ownership before any write.
Before provisioning, revert the split to roll back. After provisioning,
retain the dedicated state until a reviewed decommission.

`github-actions-apply-role` owns the existing `Github-TF-State` role trust and
attaches the managed policy from `github-actions-role-policy`. Trust is limited to the protected plan and
production environments in `Stuhlmuller/homelab` and
`Stuhlmuller/github-iac`.
The permission grant is limited to the ten exact managed-policy slots
`homelab-ssm-parameter-reader-00` through `-09` and attachments to the exact
`homelab-ssm-parameter-readers` group, plus `kms:DescribeKey` on the resolved
current runtime-secret key. It also allows read-only IAM metadata for the exact
`homelab/homelab-langfuse-s3` user.
The grant adds no cryptographic,
key-administration, or IAM write actions. The role cannot manage this bootstrap
policy, its own attachment, or another role.

The policy unit retains the existing `external-secrets_aws-ssm-auth` IAM user,
removes direct managed and inline user policies, and applies an operator-owned
permissions boundary. The boundary caps the user's effective permissions at
`GetParameter`/`GetParameters` under `/homelab/*` and decrypt/describe access
to the regional runtime-secret KMS key. An explicit deny blocks direct requests
made with temporary STS credentials, preventing a copied long-term key from
minting a session that survives rotation. AWS forward access sessions are exempt
from that deny so SSM can decrypt SecureStrings through KMS; the existing SSM
and exact KMS-key allow rules still constrain access. Group policy changes
therefore cannot turn the reader credential into unrelated AWS access.

Use an AWS administrator profile only as the credential selector. Before
changing trust, create and protect `github-iac-plan` and
`github-iac-production`, store the required secrets in those environments,
remove their repository-scoped copies, and merge the workflow jobs that name
the environments. Replacing the old pull-request and branch subjects before
that bootstrap temporarily disables the current `github-iac` plan and apply
jobs.

### Role state handoff

Freeze writes to both operator units before merging the split. Require a
locked no-change plan of the pre-split revision. Record the exact source
S3 version, serial and lineage. Back up that version privately, verify KMS
encryption and rehearse recovery. The destination key must be unused. Never
apply either intermediate plan or run a bulk operator apply.

From reviewed main, generate the stack and initialize both units with
`terragrunt init -reconfigure`. In `github-actions-apply-role`, use
[OpenTofu import](https://opentofu.org/docs/cli/commands/import/) with the
existing attachment policy ARN from the verified source state.

```sh
terragrunt run -- import -lock-timeout=5m aws_iam_role.github_actions Github-TF-State
terragrunt run -- import -lock-timeout=5m aws_iam_role_policy_attachment.parameter_reader_administration 'Github-TF-State/<policy-arn>'
```

Require a full encrypted zero-change destination plan, Conftest and Checkov.
Recheck the source version, serial and lineage before releasing ownership.
From `github-actions-role-policy`, preview the two exact addresses with
[OpenTofu state rm](https://opentofu.org/docs/cli/commands/state/rm/).

```sh
terragrunt run -- state rm -dry-run aws_iam_role.github_actions aws_iam_role_policy_attachment.parameter_reader_administration
terragrunt run -- state rm -lock-timeout=5m aws_iam_role.github_actions aws_iam_role_policy_attachment.parameter_reader_administration
```

Check both full plans for zero changes. Compare every retained managed
resource and ID against the backup, including the External Secrets user,
boundary and attachments. The existing user still triggers CKV_AWS_273 on
the policy unit. That finding blocks any apply during handoff. No apply is part
of the handoff. If import fails before release, remove only new destination
bindings after verifying original ownership. After release, keep the freeze
until verified imports restore the intended ownership. Never push an old
snapshot over a newer state or revert the code alone.

### Retired publisher metadata grants

Only for the local `github-actions-role-policy` cleanup after [#3526](https://github.com/Stuhlmuller/homelab/pull/3526),
verify the publisher role and boundary are absent. Use a full encrypted saved
plan from clean current `main` and its private `show -json` output. Confirm the
[existing controller identity](../../IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/main.tf#L169-L190)
has its expected boundary, no console login and no direct policies. Stop on
drift or any grant outside the two read-only statements for the deleted role
and boundary. Keep the role handoff and all other plans under their normal gates.

From the repository root, set `PLAN_JSON` to the private file. Require this
comparison to return true, Conftest to pass, and Checkov 3.2.529 to report
only the existing `CKV_AWS_273` exception on `aws_iam_user.external_secrets`
with zero failures. Never use a global skip or a targeted plan.

```sh
jq -e '
[.resource_changes[] | select(.change.actions != ["no-op"])] as $changes
| $changes[0] as $r
| ($r.change.before.policy | fromjson) as $old
| ($r.change.after.policy | fromjson) as $new
| ["ReadRecoveryPublisherBoundary", "ReadRecoveryPublisherRole"] as $ids
| ($old.Statement | map(select(.Sid as $s | $ids | index($s)))) as $removed
| ($changes | length) == 1
  and $r.address == "aws_iam_policy.parameter_reader_administration"
  and $r.change.actions == ["update"]
  and ($r.change.after_unknown == {})
  and (($r.change.before | del(.policy)) == ($r.change.after | del(.policy)))
  and ($removed | map(.Sid) | sort) == $ids
  and all($removed[]; .Effect == "Allow")
  and ($old | .Statement -= $removed) == $new
  and any(.resource_changes[]; .address == "aws_iam_user.external_secrets" and .change.actions == ["no-op"])
' "$PLAN_JSON"
conftest test --policy policy --namespace main "$PLAN_JSON"
checkov --framework terraform_plan --skip-download --repo-root-for-plan-enrichment IaC/terragrunt-catalog/modules/aws-github-actions-role-policy --file "$PLAN_JSON"
```

Apply only the exact scanned binary after protected merge. Verify the live
policy against its planned document and require a fresh no-change plan.
Once the grants are gone, the comparison fails closed.

### Trust-only rollout

Use a full saved plan in `github-actions-apply-role`. Review the trust
difference against live IAM and the exact environment subjects in the
[role module](../../IaC/terragrunt-catalog/modules/aws-github-actions-apply-role/main.tf).
Require only an in-place trust update. Preserve the attachment, provider,
audience, tags and session duration. Scan both the KMS envelope and plan
JSON as described in [Terragrunt pipelines](terragrunt-pipelines.md#saved-plan-policy).
Apply only the reviewed bytes. Verify live trust and a second no-change plan.
The companion repository must retain both environment subjects. Restoring
any removed trust requires separate review.

### Legacy archive session-duration rollout

The six-hour archive job needs a seven-hour role maximum. The
[session policy](../../policy/terragrunt_session.rego) checks both apply
workflows against that maximum and their configured timeouts. The
[role tests](../../IaC/terragrunt-catalog/modules/aws-github-actions-apply-role/boundary.tftest.hcl)
verify the role value, trust and policy attachment. For a duration
change follow the same full-plan procedure, allowing only the reviewed
duration difference. Verify `aws iam get-role --role-name Github-TF-State
--query Role.MaxSessionDuration` returns `25200` for the current contract.

### Full-unit reconciliation

Plan `github-actions-role-policy` separately for policy or boundary changes.
It retains the External Secrets identity. Keep the IAM user untouched during
role maintenance. On a fresh bootstrap provision the managed policy before
the dependent apply role and attachment.

### Renovate App credential transfer and role retirement

The one-time transfer uses the temporary
`homelab-renovate-credential-transfer` role. Its OIDC trust accepts only
`Stuhlmuller/renovate` on `refs/heads/main`; that repository's active main
ruleset and the transfer workflow's exact-current-SHA check guard dispatch.
The companion repository has no protected GitHub environment. The role can
describe SSM parameter metadata to confirm both placeholders before writing;
AWS does not resource-scope `DescribeParameters`, so the workflow filters the
two exact names. It can only write the two declared
`/homelab/renovate/github-app/` SecureStrings and encrypt their values through
the current SSM KMS key. It has no `GetParameter`, decrypt, or IAM grant. The
companion workflow carries the role ARN directly
in reviewed source. Do not grant that repository the existing
`Github-TF-State` apply role. This module removes the temporary role after
the credential transfer; later rotation requires a reviewed reintroduction
with the same scope.

For a later rotation, restore the exact role and policy in a reviewed PR.
After that change merges, generate the stack, run backend-free validation and
`boundary.tftest.hcl`, then use an administrator profile for a private,
un-targeted saved plan. It must show exactly the transfer role and inline
policy being created; stop on unrelated changes. Review the private plan
before applying the saved bytes. Do not attach it to a public PR.

```sh
cd IaC
terragrunt stack generate
cd operator/github-actions-role-policy
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
terragrunt --log-disable run --no-auto-init -- test -no-color
operator_profile="<administrator-profile>"
AWS_PROFILE="$operator_profile" terragrunt --log-disable init -reconfigure -no-color
umask 077
transfer_plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/renovate-role-plan.XXXXXX")"
AWS_PROFILE="$operator_profile" terragrunt --log-disable plan -input=false \
  -lock-timeout=5m -out="$transfer_plan_dir/role.tfplan" -no-color \
  >"$transfer_plan_dir/plan.log" 2>&1
AWS_PROFILE="$operator_profile" terragrunt --log-disable show -json \
  "$transfer_plan_dir/role.tfplan" >"$transfer_plan_dir/plan.json"
jq -e '
  [.resource_changes[] | select(.mode == "managed" and .change.actions != ["no-op"])
   | {address, actions: .change.actions}] | sort_by(.address) == [
    {address: "aws_iam_role.renovate_transfer", actions: ["create"]},
    {address: "aws_iam_role_policy.renovate_transfer", actions: ["create"]}
  ]
' "$transfer_plan_dir/plan.json"
AWS_PROFILE="$operator_profile" terragrunt --log-disable show -no-color \
  "$transfer_plan_dir/role.tfplan"
AWS_PROFILE="$operator_profile" terragrunt --log-disable apply -no-color \
  "$transfer_plan_dir/role.tfplan"
```

First verify the SSM unit created both placeholders as `SecureString` under
`alias/aws/ssm` through its own reviewed apply. Then merge the companion
transfer workflow, dispatch it with the exact current `main` SHA, and verify
only SSM parameter versions and ExternalSecret readiness; never print values.
Before merging this retirement change, require both parameter versions to
advance beyond the placeholders, a later ExternalSecret refresh, and no
active Renovate Job. Keep the CronJob suspended until both projected keys are
ready and the transfer grant is gone.

On 2026-10-19, companion transfer run `39196912858` succeeded at reviewed
`main` commit `9e2a9f98931022317c3ee8dc0cf9997fadb53201`. Both declared
SecureStrings reached version 2. The `automation/renovate` ExternalSecret
refreshed afterward at 03:56:19 UTC with `Ready=True`, and its target Secret
resource version changed. The CronJob remained suspended with no Renovate Job.
These metadata checks establish the transfer gate; removing the role still
requires the exact saved-plan apply below.

For retirement, repeat backend-free validation and the private, un-targeted
saved-plan sequence above with this reviewed source. Replace the create gate
with an exact deletion gate:

```sh
jq -e '
  [.resource_changes[] | select(.mode == "managed" and .change.actions != ["no-op"])
   | {address, actions: .change.actions}] | sort_by(.address) == [
    {address: "aws_iam_role.renovate_transfer", actions: ["delete"]},
    {address: "aws_iam_role_policy.renovate_transfer", actions: ["delete"]}
  ]
' "$transfer_plan_dir/plan.json"
```

Stop on unrelated changes. Apply only the reviewed saved bytes, verify a
fresh full-unit no-op plan, then delete the private plan directory.

On 2026-10-19, after [#1390](https://github.com/Stuhlmuller/homelab/pull/1390)
merged, the operator applied a private, un-targeted saved plan whose only
managed-resource changes deleted `aws_iam_role.renovate_transfer` and
`aws_iam_role_policy.renovate_transfer`. The apply succeeded; a read-only IAM
role lookup returned `NoSuchEntity`, and a fresh full-unit plan reported no
changes. The [hourly Renovate CronJob](../../clusters/homelab/apps/renovate/cronjob.yaml)
is now declared unsuspended in [full dry-run mode](../../clusters/homelab/apps/renovate/config.js);
the legacy Action remains the only writer pending parity and cutover.

The September 29, 2026 Langfuse apply reached SSM refresh but failed because
the workflow role's KMS grant still named the former runtime key, not the
current `alias/aws/ssm` target. Reconcile the existing managed policy through
this administrator-owned unit; CI must not widen its own permissions. For this
correction, require a saved plan whose only managed-resource change is the
additional exact-key `kms:DescribeKey` statement in
`aws_iam_policy.parameter_reader_administration`. Stop if trust, attachments,
the External Secrets user/boundary, or any other resource would change.
On September 30, 2026 PDT (October 1 UTC), the reviewed saved plan was applied
and a fresh full-unit plan was a no-op. The CI policy simulation allows
`kms:DescribeKey` on the current SSM key and leaves `kms:Decrypt` and
`kms:ScheduleKeyDeletion` implicitly denied.

### Langfuse blob-storage bootstrap

On September 30, 2026 PDT (October 1 UTC), an administrator applied the
reviewed 12-resource `IaC/homelab/us-west-2/apps/langfuse/blob-storage` bootstrap through that
unit's normal remote state. A fresh plan was a no-op; live checks confirmed all
four bucket public-access blocks, bucket versioning, and both exact S3 SSM
parameters as current SecureStrings under `alias/aws/ssm`. Future reconciliation
must use that same remote state and a reviewed saved plan. Do not hand-create a
partial identity or put it in a separate state: the secret-bearing access-key
resource and its SSM parameters must remain under the same unit's lifecycle.

After a reviewed operator apply adds the pending grant, CI can use only
`iam:GetUser`, `iam:ListAccessKeys`, and `iam:GetUserPolicy` on
`arn:aws:iam::716182248480:user/homelab/homelab-langfuse-s3` for normal
Langfuse-user refresh. This additional grant has no IAM create, write, tag,
delete, rotate, wildcard, or other-user access. Any future Langfuse IAM
lifecycle or credential-rotation change is operator-owned: review and apply it
through the same remote-state saved-plan path, rather than broadening CI.

After backend-disabled initialization, run the offline boundary regression with
`terragrunt --log-disable run --no-auto-init -- test -no-color`. It evaluates
the provider-generated policy with synthetic credentials and a plan only;
Terragrunt backend auto-initialization must stay disabled for this check.

After the full operator apply succeeds, rerun the protected `Terragrunt Apply`
workflow. Its short-lived OIDC role can then create, version, tag, attach, and
delete only the declared SSM reader policy family.

Record the successful boundary apply time in UTC. The public-tunnel reader
uses the shared `aws-ssm` ClusterSecretStore and refreshes every five minutes.
After its next reconcile, check its Ready condition and refresh time:

```sh
kubectl -n public-tunnel get externalsecret public-tunnel-cloudflared-credentials \
  -o 'jsonpath={.status.conditions[?(@.type=="Ready")].status}{"\t"}{.status.refreshTime}{"\n"}'
```

Require `True` and a refresh time later than the boundary apply. An unchanged
`OnChange` reader or a Ready store can retain older success without exercising
the current KMS permissions.

Do not destroy this unit while `IaC/homelab/us-west-2/shared/aws-ssm-parameters` still manages that
policy family or the cluster uses the External Secrets IAM user. The user has
`prevent_destroy`; removing the bootstrap grant or boundary first would prevent
safe reconciliation or restore the broader direct-policy risk.

## State bucket request costs

`state-bucket-encryption` adopts the existing state bucket's encryption
configuration and enables S3 Bucket Keys. It preserves the default KMS key,
explicit backend KMS key, and SSE-C block. It never owns the bucket or objects.
See [State encryption](../operations/state-encryption.md)
for the focused plan/apply path, verification, and declarative rollback.
