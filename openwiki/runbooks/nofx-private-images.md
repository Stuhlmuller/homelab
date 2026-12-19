---
type: reference
title: "Private NOFX images"
description: "Keep both Harbor `homelab/homelab-nofx-*` repositories and their retained"
tags: ['runbook', 'operations']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Private NOFX images

Keep both Harbor `homelab/homelab-nofx-*` repositories and their retained
`ghcr.io/stuhlmuller/homelab-nofx-*` originals private. Anonymous HTTP 401 is
expected. The NOFX application login and registry authentication are separate:
the kubelet needs a registry credential before it can start either container.

New builds publish directly to Harbor.
[deployment.yaml](../clusters/homelab/apps/nofx/deployment.yaml) owns the desired
backend and frontend references.

Both deployments use `imagePullSecrets: [{name: harbor-pull}]`, rendered by the
existing ExternalSecret from `/homelab/nofx/harbor-pull-password`. The read-only
robot credential never enters NOFX containers. See the
[publication contract](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/builds/nofx/README.md#publish-update-and-revert).
Retain the GHCR originals and credential as a reviewed recovery path.

## GHCR recovery credential contract

Use a dedicated GitHub classic personal access token belonging to
`rstuhlmuller`, with only `read:packages` and a chosen expiry. The account must
have read access to both packages; authorize organization SSO if required.
GitHub documents this credential type for
[private Container Registry pulls](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-with-a-personal-access-token-classic).
Do not copy the broad GitHub CLI credential or a workflow's temporary
`GITHUB_TOKEN` into the cluster.

The GitHub Terraform provider cannot issue a personal access token. Its
[`github_app_token` data source](https://registry.terraform.io/providers/integrations/github/latest/docs/data-sources/app_token)
requires an already registered App, installation, and private key. Generating a
random string in OpenTofu would not create a GitHub credential. Token issuance
therefore remains an authenticated operator prerequisite; the homelab owns its
storage and deployment declaratively.

The data path is:

1. Protected `homelab-production` environment secret `NOFX_GHCR_READ_TOKEN`.
2. The reviewed `NOFX Registry Credential` workflow validates the account,
   scopes, and authenticated pulls of both fixed image digests.
3. It updates the existing SSM SecureString
   `/homelab/nofx/ghcr-read-token` in `us-west-2`, encrypted with `alias/aws/ssm`.
4. External Secrets refreshes `nofx/nofx-registry-auth` every five minutes.
   The target type is `kubernetes.io/dockerconfigjson`, scoped to `ghcr.io`.
5. A reviewed GHCR rollback attaches this Secret through `imagePullSecrets`
   together with both GHCR image references. NOFX containers receive neither
   a token environment variable nor a token volume mount.

The SSM parameter and exact reader permissions belong to
`IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl`. The registry
ExternalSecret belongs to `clusters/homelab/apps/nofx`. Parameter creation uses
the existing OpenTofu placeholder contract; the credential workflow cannot
create a missing slot or write another parameter.

## GHCR recovery credential provisioning

Provision the declared SSM slot and reader policy through a reviewed
Terragrunt apply, then require its ExternalSecret to reconcile through GitOps.

Create the dedicated classic PAT in GitHub's authenticated UI. Store it with the
CLI's interactive secret input so it is absent from shell history and command
arguments:

```sh
gh secret set NOFX_GHCR_READ_TOKEN \
  --repo Stuhlmuller/homelab --env homelab-production
```

Then dispatch the reviewed workflow using the actual current `main` SHA:

```sh
reviewed_sha="$(gh api repos/Stuhlmuller/homelab/git/ref/heads/main --jq .object.sha)"
gh workflow run nofx-registry-credential.yml \
  --repo Stuhlmuller/homelab --ref main -f expected_sha="$reviewed_sha"
gh run list --repo Stuhlmuller/homelab \
  --workflow nofx-registry-credential.yml --limit 1
```

Approve the protected environment only after reviewing the exact commit and
successful static/policy checks. The script requires both full image pulls to
succeed before writing the credential. It emits validation status without
tokens, authorization headers, registry configuration, or decrypted parameters.
The final AWS CLI write reads a mode `0600` JSON file inside a mode `0700`
temporary directory. The helper removes both on success or failure; they never
enter the checkout or uploaded artifacts. This uses AWS CLI's documented
[input-file mechanism](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html).
Do not substitute `/dev/stdin`: the reproduced CLI input parsing failure occurs
before AWS receives the write.

Before any GHCR rollback, require credential workflow success, ExternalSecret
`Ready=True`, and `status.refreshTime` later than credential injection. `Ready`
alone can describe the old placeholder; its transition timestamp need not change
when a healthy Secret refreshes. A failed credential run leaves the rollout gate
closed even when static checks pass.

## Harbor runtime acceptance

The gateway-only credential rollout targets source
`a4d5dc78247ddf3e5a6a540c38f7de019c8ed225`, published by
[run 37568856616](https://github.com/Stuhlmuller/homelab/actions/runs/37568856616).
Tests/build, private signed publication and digest reporting all succeeded.
The new deployment pair comes from its `nofx-published-images.txt` artifact;
patch `0020` removes provider-key forwarding and the provider-key prerequisite
from both routed chat paths. Patch `0019` retains the strict free-model timeout
and cancellation behavior. Live rollout and inference acceptance remain pending.
Keep traders stopped and apply the pre-merge checks below. Rollback to the
previous pair restores the rejected provider-key forwarding; do not claim
working gateway inference after such a rollback.

The cash-spot rollout targets reviewed source
`b78cc47ddd5bb9bdace4912b47886e799a9d5efd` from
[NOFX Images run 36461239505](https://github.com/Stuhlmuller/homelab/actions/runs/36461239505).
Its build, private publication, signature verification, and digest report all
passed. Both manifest references come from that report. Patches `0012` and
`0014` add owned cash-spot accounting and the matching allocation UI. Patch
`0013` is present but its LiteLLM route remains unmounted and inactive.
Patch `0015` adds the entry protection bounds included in this image pair.
Patches `0016` and `0017` pace shared account reads and wait for trader API
requests before refreshing state or closing forms. The revised `0017` also
separates successful saves from background list refreshes, addressing the
rollout review finding. Patch `0018` reuses strict
JSON decisions for live OKX `openrouter/free` calls and preserves invalid
responses as failures. The source archive SHA-256
is `760e88843ea40956ace7bfb12d97304678dcb089da842f9b2fd646d237e0e904`.
Runtime readiness and functional acceptance are still required below.

The previous cash-spot source `e7014c8b9644a6c13d909373eda3c572c1cdba00`,
published by [run 36368577201](https://github.com/Stuhlmuller/homelab/actions/runs/36368577201),
retains owned accounting and entry protection but lacks these pacing, UI
completion, and live JSON fixes. Keep traders stopped if reverting to that pair.

The earlier US connection and dashboard rollout used source revision
`689df14c755c43dfdfc744316f7a526081d7a2c6`, merged in
[PR #1066](https://github.com/Stuhlmuller/homelab/pull/1066).
[NOFX Images run 35558011393](https://github.com/Stuhlmuller/homelab/actions/runs/35558011393)
passed publication and private pull verification. Retain that pair as recovery
history.
Patch `0011` routes signed REST calls through `us.okx.com` for the confirmed US
account and distinguishes unavailable owned traders from missing/foreign IDs.
It preserves database-only equity history and shows safe dashboard guidance.
That earlier build changes no credential and adds neither spot execution nor
independent agent returns. Live authentication still requires read-only runtime
verification.

The prior startup-error build `9716e9d9121a062029c72dc5f03f0d266a166650` from
[run 35555807176](https://github.com/Stuhlmuller/homelab/actions/runs/35555807176)
passed publication and private pull verification. Retain it as recovery history.
Its patch `0010` rejects failed account-config reads even with a saved balance
and displays known `50119` guidance, but still uses the global OKX host.

The previous shared-account rollout used source
`05fcf60be529c063ae9f5fa16494466c3db0f400`, merged in
[PR #1054](https://github.com/Stuhlmuller/homelab/pull/1054).
[NOFX Images run 35551197231](https://github.com/Stuhlmuller/homelab/actions/runs/35551197231)
passed publication and private pull verification. That source preserves parsed
leverage caps and hidden trader creation, and stops OKX openings when leverage
verification or updates fail.
[deployment.yaml](../clusters/homelab/apps/nofx/deployment.yaml) owns desired
image references; publication alone establishes neither deployment nor returns.
The earlier `25bceceb` competition build was deployed by
[PR #1052](https://github.com/Stuhlmuller/homelab/pull/1052); retain that evidence
as history, not acceptance of these additional fixes.

Before merging the image-pin PR:

1. Require successful private Harbor publication of that exact build revision.
   Copy both verified digest references from the publication report into
   [deployment.yaml](../clusters/homelab/apps/nofx/deployment.yaml); never infer
   a digest from a tag or reuse evidence from another build.
   For builds with a successful `Report Published NOFX Digests` job, download
   the fixed `nofx-published-images-<source-sha>` artifact with `gh run download`
   and read its `nofx-published-images.txt`. Earlier builds expose these
   references only in the Actions summary, which the `gh` API does not return.
2. Verify `nofx/harbor-pull` ExternalSecret `Ready=True` and require a complete
   read-only pull of the new image.
3. Verify every live trader is stopped using a fresh authenticated UI check or
   the read-only database check below. Earlier screenshots do not satisfy this
   gate: running traders auto-resume when the backend restarts.
4. Finish or stop simulations before rollout. Cold resume does not restore the
   saved strategy object reliably; start a fresh matched round after restart.

With existing Kubernetes operator access, these queries return only counts,
without reading credentials, balances, or trade history. Require both counts
to be zero and the lock-file lookup to succeed with no results immediately
before merging the rollout. A command failure is not evidence of inactivity.

```sh
kubectl --request-timeout=10s -n nofx exec deployment/nofx-backend -- \
  sqlite3 -readonly /app/data/data.db \
  'SELECT COUNT(*) FROM traders WHERE COALESCE(is_running, 1) <> 0;'
kubectl --request-timeout=10s -n nofx exec deployment/nofx-backend -- \
  sqlite3 -readonly /app/data/data.db \
  "SELECT COUNT(*) FROM backtest_runs WHERE state IN ('running', 'paused');"
kubectl --request-timeout=10s -n nofx exec deployment/nofx-backend -- \
  find /app/data/backtests -type f -name lock -print
```

The pinned manager can persist `created` while a first decision is already
running, so the database simulation count alone is insufficient. Active runners
hold a heartbeat lock from construction through terminal cleanup. Investigate
any lock or unexplained state through read-only runtime/UI inspection; do not
delete locks to pass this check. Preserve known failed-start records.

These commands do not stop traders, change application state, or provide an
authenticated UI session. Use the UI for model configuration and new simulations.

After GitOps rollout, require Argo CD `Synced` and `Healthy`, both containers
ready at the declared Harbor digests, and the source download matching the build
revision. Then perform the functional checks in the
[NOFX README](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/nofx/README.md): verify patches `0007`–`0018`
in the source download and confirm all traders remain stopped and retain their
saved visibility settings after restart.
Reload the authenticated UI
only after a fresh persisted stopped-state check, because runtime loading can
auto-start saved running traders. Select **AI Traders → View** and inspect its
read-only account/positions requests. Without explicit capital and allocations,
cash-spot traders must remain unavailable and unscored; this state alone does
not establish an authentication failure. Verify **Spot allocations** has no
prefilled amounts and the OKX trader form has no margin or Initial Balance
controls. Do not invent allocations to obtain a successful dashboard response.
After operator-supplied allocations are saved while stopped, require HTTP 200
from successful exchange reads. A safe `503 TRADER_UNAVAILABLE` verifies error
handling but leaves that functional check unresolved. Missing/foreign IDs must
remain 404. Recheck all traders stopped afterward. Do not press Start or replace
failed reads with empty successes.
Reproduce parser, visibility-migration, startup, signed US transport, dashboard
ownership, public-history, and Axios regressions through the image test target.
These checks use mocks and place no live orders. Successful authentication alone
does not establish instrument eligibility or a valid competition result.
For a fresh
[simulation comparison](nofx-agent-competition.md), all expected decisions
must pass before scoring; publication and Pod readiness do not establish a valid
competition result. Live activation remains a user action.

## Temporary maintenance suspension for #2467

The temporary [NOFX maintenance revision](../clusters/homelab/apps/nofx/deployment.yaml)
sets both Deployments to zero and adds a namespaced `ResourceQuota` with
`pods: "0"`. It retains the `nofx-data` claim, application configuration,
Services, private route, identities and policies. The quota blocks replacement
Pods. The Kuma catalog pauses only the three NOFX monitors and retains their
history.

Do not merge until a fresh authenticated read shows every trader stopped, no
running or paused simulations/backtests, and no heartbeat/backtest lock. Keep
trading, exchange callbacks and external actions disabled. Stop cleanly if any
state is ambiguous. Confirm the existing `nofx-data` PVC and configuration are
present and record the PVC UID for the capture receipt.

Before merging, start a temporary idle capture Pod with a read-only mount of
the whole PVC. Disable token automount and drop all capabilities. It must not open SQLite, run NOFX,
or write to the claim. Once the revision syncs, wait until both Deployments
report zero desired and available replicas and their writer Pods have exited.
Then verify the quota is present with exactly `hard.pods: "0"` and that a
separate Pod-create admission probe is rejected by this quota. The pre-existing
idle reader is the only Pod allowed to remain; quota usage may therefore show
that one Pod. Do not read or copy the PVC before both Deployments are stopped
and the quota rejection is proven.

Capture the complete claim, including SQLite sidecars, with the existing
operator S3 backup path. Keep the source, S3 versions and local backup. Restore
into a separate namespace with its own quota, never mounting the production
claim there. Run the offline backup verifier and the isolated application,
SQLite integrity, ledger/order ownership and rollback checks before accepting
the capture. Keep trading, callbacks and exchange egress disabled throughout.
The existing
[`application-backup.py` NOFX procedure](application-recovery.md#stopped-configuration-captures)
publishes and retrieves a checksummed, create-only, versioned S3 set. Verify
the writer fence and isolated restore separately.

Resume after backup/restore acceptance passes and capacity is available for
NOFX; Cilium status alone does not require keeping NOFX paused. In one reviewed
source revision, remove `maintenance-quota.yaml`, restore both Deployment
replicas to one, and restore the NOFX monitor catalog lifecycle and enabled
monitors. Reconcile through Argo CD, verify both workloads and private HTTPS,
and verify all traders remain stopped. Never delete or replace the original
PVC.

## Verify a stopped-source backup and isolated restore

[`scripts/nofx-backup-verify.py`](../scripts/nofx-backup-verify.py) is an offline,
read-only acceptance check for an operator-managed copy of the stopped
`/app/data` volume and its independent isolated restore. It does not create or
publish a backup, restore files, access S3, or prove that live writers were
fenced. Stop the backend cleanly after the trader and simulation checks above and
keep callbacks and trading disabled during the capture and restore.

Run against the two read-only data roots.

```sh
python3 -I scripts/nofx-backup-verify.py SOURCE_TREE ISOLATED_RESTORE_TREE
```

Replace the uppercase arguments with operator-local paths. A verified result
requires byte-for-byte file equality, matching file and directory modes, a
read-only SQLite `integrity_check`, `DELETE` journal mode, no SQLite sidecars,
no backtest lock marker, and zero running traders or running/paused backtests
in both databases. It rejects symlinks, special files, hard links, missing or
extra files, and changes between the two reads of each tree. The verifier checks
[SQLite header bytes 18 and 19](https://www.sqlite.org/fileformat.html#file_format_version_numbers)
before opening either database so a rejected WAL copy stays untouched.
Output contains only aggregate results or a failure reason. Keep both
trees and the backup originals after the check. Verify offsite retention,
secret recovery and service recovery separately.

Run the synthetic checks locally.

```sh
python3 -I scripts/ci/nofx-backup-verify-test.py
```

## Recovery token rotation and failure modes

Before expiry, create a replacement dedicated token, update the same protected
environment secret, and dispatch the workflow at current reviewed `main`.
Retain the old token until the new workflow succeeds and External Secrets has
refreshed. Revoke the old token through GitHub's normal operator flow afterward.
Do not use token rotation to grant repository or package-write permissions.

An invalid token, unexpected owner or scopes, failed image pull, or missing SSM
slot prevents any credential write. Investigate the failed check; do not make
the packages public. A successful image publication job proves that CI can push
images, not that Kubernetes can pull them.

Credential workflow logs identify fixed stages such as `backend-pull` and
`ssm-write`, with allowlisted error categories. Command output stays private.
For a registry authorization failure, check package read access and organization
SSO authorization; for an SSM error, check the declared slot and workflow role.
An unknown error remains redacted. Do not enable shell tracing or print Docker
configuration, command responses, or parameter values to diagnose it.

If startup or functional acceptance fails, restore the prior reviewed Harbor
backend/frontend pair through a PR, retaining `harbor-pull`, the PVC, and the
working-directory configuration. Follow the
[cash-spot rollback limits](nofx-agent-competition.md#one-okx-account): retain the
ledger and keep all OKX traders stopped on earlier images. Pre-cash-spot images
cannot reconcile owned spot state. The prior `9716e9d9` pair retains the startup
error guidance but restores global-host routing and the old dashboard lookup.
The initial `f76c278` pair is recorded in
[PR #1036](https://github.com/Stuhlmuller/homelab/pull/1036); restoring it also
restores its structured-output and leverage limitations. A GHCR recovery must
switch both references and their pull Secret together using the gates above.
Retain credentials and application data during diagnosis; start fresh simulation
runs after rollback rather than cold-resuming a round.
