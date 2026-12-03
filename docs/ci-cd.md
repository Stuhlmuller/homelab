<!-- markdownlint-disable MD013 -->

# CI/CD Pipeline

<!-- markdownlint-configure-file { "MD013": { "tables": false } } -->

This repository uses GitHub Actions for the review and rollout path:

Operational conditions live in executable checks and GitHub protections.
Documentation, including app READMEs, OpenWiki, specs, and agent skills, explains
those checks without creating additional approvals or deployment vetoes.
Missing credentials, failed validation, unavailable recovery evidence, and
unhealthy rollouts are pipeline failures, with the failing check as the owner.
Historical incident notes are observations rather than current policy.

| Condition | Executable owner |
| --- | --- |
| PR approval | `.policy.yml` and GitHub rulesets |
| Static, security, and manifest validation | `scripts/ci/offline-checks.sh`, `scripts/ci/static-checks.sh`, `scripts/ci/conftest-policies.sh` |
| Current-main and environment restrictions | Production workflows and `scripts/ci/terragrunt-current-main.sh` |
| Tailnet enrollment and scoped credentials | `harbor-mirror.yml` credential check and Tailscale enrollment |
| Image publication and complete pulls | `scripts/ci/harbor-publish.sh` |
| Mastodon database release readiness | `scripts/ci/mastodon-release-check.py` in the protected live-plan job |

Change the owning executable check when changing a condition. A new rule in
prose does not change pipeline behavior.

- Required pull request checks remain automatic: Policy Bot, Lint, repository
  validation, Python and Actions CodeQL, and Terragrunt Gate.
- NOFX image builds and OpenClaw native configuration checks run after matching
  changes land on `main` or through manual dispatch. The weekly CodeQL schedule
  remains active.

- `Lint` runs on pull requests and invokes Super-Linter against changed files.
  Its job conclusion is the shared lightweight lint signal; it cannot write
  commit statuses, so pull-request code cannot forge the protected native
  Chainguard receipt provenance status. Repository-specific blocking checks
  remain in `Terragrunt Gate` and `validate`.
- `Terragrunt Plan` runs on pull requests targeting `main`. Its unprivileged
  scope job detects whether the protected live plan is needed.
  Only trusted same-repository changes to the plan workflow,
  `IaC/**`, flake inputs, OpenTofu/Terragrunt policy inputs, or live-plan helper
  scripts enter the protected `homelab-plan` environment, connect through
  Octelium, and stream the live Terragrunt plan to the Actions log. Other
  changes skip the protected live job. The always-present `Terragrunt Gate`
  checks scope detection and the expected live job result. It records why
  the live job was skipped and rejects runtime changes from forks.
- The required `validate / repo` job verifies signed offline Nix outputs on
  pull requests and pushes to `main`. On pull requests it also runs static
  checks, including Checkov and rendered Conftest policies, in parallel with
  Terragrunt Plan.
- `validate` compares the PR merge tree with the event's base commit before
  scheduling the isolated image admission, network enforcement, and Harbor
  Core runtime checks. Each check runs for its own inputs and shared flake
  or workflow changes. All three run on `main` pushes and when PR scope is
  unavailable.
- `Terragrunt Apply Request` runs after every change lands on `main` and prints
  the exact dispatch command for that push.
  It has no production environment, stored secrets, or OIDC permission.
- `Terragrunt Apply` starts only through `workflow_dispatch` with the exact
  current `main` SHA. It runs [Deployment Checks](../.github/workflows/deployment-checks.yml)
  before it enters the
  main-only `homelab-production` environment, then
  verifies `main` again before referencing environment credentials and before
  each state import or apply. The root Terragrunt `before_hook` repeats the
  check for every unit in a multi-unit apply. Bootstrap's `after_hook` checks
  before each Argo CD self-management manifest write. Full applies run the Argo
  CD bootstrap, SSM parameter declarations, Entra application registrations,
  Argo CD Application registrations, and Kubernetes secret materialization.
  They compare against the latest successful historical push apply or full
  dispatch so failed or deferred changes remain in the next affected range;
  targeted Argo reconciliations never advance that checkpoint.
  A standard apply that targets an Argo CD Application can reuse successful
  offline Nix tests from a trusted push to the same main SHA. Full,
  retirement, existing-Application reconciliation, state repair, and backup
  storage applies run the full static suite. Standard targeted applies also
  run it if evidence is unavailable. The remaining static checks always run.
  Production jobs enter the environment automatically without reviewer approval;
  `github-iac` manages its exact `main` branch allowlist, excluding tags.
- `Octelium Private Kubernetes Apply` is a separate manual lane for the private
  Kubernetes and Talos Policies and Services. It uses the same Deployment Checks
  and production branch gates, rechecks current `main` immediately before both
  catalog writes, never prunes, and proves a second apply has no live diff.
  An unresolved or advanced `main` stops the next write.

Forked pull requests never receive AWS, Octelium, or Kubernetes secrets. They
run the static checks and Conftest only.

## Superseded pull request runs

Repository PR workflows run only when the PR targets `main`. Editing a PR
triggers eligible checks on `main`, including when a stacked PR is retargeted.
Existing path filters still apply. Push, scheduled and manual triggers keep
their own conditions.

PR checks use a concurrency group for each pull request. When an update
triggers the same check workflow, GitHub cancels its older queued or running
run because the results apply to an earlier revision. Workflows keep their
path filters and check pull requests across base branches. Push, scheduled and manually dispatched
runs use separate groups where they share a workflow with these PR checks.

Terragrunt and Release runs are exempt from supersession. Terragrunt static
checks can start for each PR revision while the preceding live plan runs.
Protected live plans still queue per PR. Terragrunt Apply and release
publication queue jobs behind their existing locks. GitHub allows up to 100
pending entries per concurrency group with `queue: max`. Terragrunt Apply Request runs
independently. GitHub manages scheduling for Code Quality scans.

## Release publication

Only pushes to `main` start Release. The release environment also restricts deployments to `main`. The publisher
takes a non-canceling lock for its ref, then checks out current `main`. Each publisher analyzes every commit since the
last tag, including intervening pushes. Repeated runs with no new releasable
commits create no tag. The publisher job times out after 15 minutes.

The flake pins Node/npm; `package-lock.json` pins semantic-release and plugins
with package integrity hashes. `npm ci --ignore-scripts` installs without a
step token. Only publication receives `GITHUB_TOKEN`. Renovate's npm manager
and lockfile maintenance propose updates through PRs. No npm package is published.

After `npm ci --ignore-scripts`, run
`nix develop --command python3 -I scripts/ci/release-test.py --runtime` to prove
preview isolation, inclusion of intervening commits, and repeat-publication behavior
against a disposable local remote. Confirm the first merged GitHub release run
separately. Roll back by reverting the workflow and toolchain together.

See [GitHub concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
and [semantic-release CI](https://semantic-release.org/recipes/ci-configurations/github-actions/).

## Monitoring

Grafana owns the repository dashboard for the GitHub review path. The
`GitHub PR Status` dashboard in `clusters/homelab/apps/grafana` uses the
provisioned `GitHub` Infinity datasource to query public GitHub REST API
endpoints for open pull requests, pull requests with failing or pending status
checks, and recent failed workflow runs.

The GitHub dashboard can show recent failed workflow runs through the public
GitHub REST API. Grafana-managed GitHub Actions alert rules are intentionally
not provisioned while the datasource is unauthenticated, because shared public
API rate limits can turn the alert rules into noisy datasource-error pages.
Re-enable those alerts only after adding a reviewed token-backed secret
contract for Grafana.

## Security Model

The development shell supplies `dig` from the locked `bind.dnsutils` package for
UDP/TCP DNS acceptance checks. Deliver this toolchain prerequisite before the
final AdGuard image publication so its receipt and consumer use the same flake.

The pinned development shell includes Ruby for Mastodon launch and owner-bootstrap
validation. Enroll shared toolchain dependencies before the final Harbor
publication receipt; receipt reuse requires byte-identical publication inputs,
including the Nix flake.

GitHub Actions static validation allows 60 seconds per OpenTofu registry metadata
request after repeated provider authentication-checksum download timeouts.
This transport setting changes no infrastructure inputs, provider pins or
checksum/signature verification. Existing retry and job limits still apply.

Offline fixtures and manifest policy checks use the [signed Nix cache](nix-cache.md).
Static jobs verify cache signatures or build on a miss; live plans and cluster
checks remain fresh.

- Workflows use `pull_request` and `push`, except the exact trusted-base native
  Chainguard receipt provenance workflow. Its pinned `pull_request_target`
  path reads PR state as bounded API data and owns only its receipt status.
- The lint workflow is a lightweight changed-file gate that preserves the
  required `Lint` status context without replacing the repository's stricter
  static and Terragrunt gates. It runs the upstream Super-Linter action with
  `VALIDATE_ALL_CODEBASE=false` and uses workflow concurrency to cancel stale
  lint runs for the same pull request.
- Policy Bot reads `.policy.yml` from the target branch and passes its
  status with `requires.count: 0`. GitHub branch rules enforce required checks.
- [Verify Codex Code Review](../.github/workflows/codex-review-gate.yml)
  publishes `Codex Code Review` for the exact PR head. It passes only when the
  Codex GitHub App reports a completed code review with zero findings for that
  SHA. Findings fail the status. Missing, stale, or incomplete reviews keep it
  pending. The publisher uses a lightweight runner and cancels older runs for
  the same PR because each invocation reads the current head and review receipt.
  Push fixes and request `@codex review` if automatic review has not
  run. Dispatch the verification workflow with the PR number to re-read an
  existing review. `github-iac` owns enforcement of the status on `main`.
  Remove the requirement there before retiring the publisher.
- External GitHub Actions are pinned to full commit SHAs, checked by Conftest,
  and rejected by the repository when a workflow references a mutable tag.
- The protected OpenClaw Enterprise startup and operations policies accept only
  `workflow_dispatch`. Their regression fixtures reject an added `workflow_call`
  trigger that could bypass manual invocation of credentialed jobs. The shared
  policy rejects unreviewed workflow and job run defaults or environment,
  per-step shell and working-directory overrides, and `BASH_ENV` or `ENV` on
  any step. The credentialed legacy stage requires its exact four-variable map.
- The Platform Maintenance policy pins both the static gate and protected job:
  only `workflow_dispatch`, explicit empty workflow permissions, exact check
  commands, action identities and inputs, job settings, and the private
  credential mapping. A reusable trigger, renamed or skipped static check,
  substituted action, or `continue-on-error` cannot satisfy the reviewed
  workflow contract. The same run-setting guard prevents shell or environment
  overrides from changing checked commands.
  This is a source gate; private recovery and capacity receipts still control
  whether a maintenance stage may run.
- The `main` ruleset requires pull requests and squash-only linear history,
  and blocks branch deletion and force pushes. The required checks in ruleset
  `14700233` are `policy-bot: main`, `Lint`, `repo`, `Analyze (python)`,
  `analyze-actions`, and `Terragrunt Gate`. `github-iac` owns this ruleset.
- The live Terragrunt plan and `validate` jobs reuse Nix dependencies from
  GitHub Actions caches. Offline validation uses the signed binary cache.
  The `validate` repository job on `main` populates the Actions cache after
  offline verification and successful validation.
  See [cache trust and freshness](nix-cache.md#ci-trust-and-freshness).
- GitHub token permissions default to none. Jobs opt in to `contents: read`,
  and live Terragrunt jobs request `id-token: write`. No credentialed plan job
  can write to pull requests or another public GitHub surface.
- AWS access uses GitHub OIDC and short-lived role sessions. Do not add static
  AWS access keys to this repository.
  The 90-minute apply job requests a 7,200-second session; the operator-owned
  role declares a 25,200-second maximum. Verify the live role allows at least
  7,200 seconds before dispatch. The offline duration regression rejects a
  missing or shorter request and requests above the declared maximum.
  Full #873 acceptance requires a same-session AWS call after 3,600 seconds;
  a short successful run does not prove that boundary. If an apply stops
  partway, inspect state read-only and prepare a fresh reviewed plan from
  current `main`; do not reuse expired credentials or manually undo resources.
- Octelium access uses an access-token credential for workload User `homelab-ci`
  and the public clientless `KUBERNETES` Service `kubernetes-api-ci`. Live
  Terragrunt and diagnostic jobs run on GitHub-hosted Ubuntu and use the
  existing Cloudflare Tunnel endpoint at `https://kubernetes-api-ci.stinkyboi.com`.
  This avoids the IPv6-only Gateway QUIC path, while the
  `homelab-ci-kubernetes-api-access` policy remains the hard access boundary.
  The dedicated User gives both its clientless session and access token a
  30-day lifetime; rotate the credential every 21 days.
  Trusted pull requests only open this live access path when the diff includes
  the plan workflow, IaC, flake, OpenTofu/Terragrunt policy, or live-plan helper
  inputs.
- The private cluster-access catalog lane uses a different, one-authentication
  `AUTH_TOKEN` Credential. Octelium auto-deletes it when the job logs in; the
  unused Credential expires after 30 minutes, the resulting client Session
  lasts at most 15 minutes, and the job logs it out. Its highest-priority inline
  policy explicitly denies everything except List/Create/Update for Policy and
  Service.
  Octelium v0.35 cannot restrict those methods by object name, so the fixed
  extraction script, reviewed workflow hash, exact `main` SHA, and production
  approval are the object-level boundary.
- The upstream kubeconfig for both `kubernetes-api-ci` and the private
  `kubernetes-api.homelab` Service is stored only as the Octelium Secret
  `homelab-ci-kubeconfig`, materialized with
  `scripts/octelium-ci-kubeconfig-secret.sh`; it is never committed or injected
  into GitHub. CI writes a token-only kubeconfig with mode `0600`, then verifies
  the Kubernetes API with authenticated `kubectl`. Recreating the shared Secret
  briefly affects CI, operator, and Cordium access, so validate both Services
  after rotation.
- Saved plans and JSON exports are not uploaded or copied into pull requests.
  Trusted same-repository jobs evaluate them with Conftest and delete them on
  exit. The PR plan streams Terraform's human-readable output, including
  failures, to the Actions log. Secret values in Terraform are marked sensitive
  so the human-readable plan redacts them. Terraform's sensitivity markers do
  not redact provider error messages; review new providers and resources before
  adding them to this public-log plan scope. Apply, diagnostic, and Cloudflare
  reconciliation output remains withheld from public Actions logs. Workflow
  policy permits only the reviewed PR plan command to stream live CLI output.
  Protected apply steps discard both CLI output streams. GitHub Actions uses
  each command's exit code as the step result. Diagnose apply failures from a
  private operator session.
  Live credentials exist only on the exact step that consumes them. Static
  checks reject any new environment-, secret-, token-, or write-permission job
  until its complete normalized definition is reviewed and hashed. The
  pre-commit scan rejects plan/state filenames plus binary plans or JSON
  plan/state exports hidden behind arbitrary names.
  Renovate action upgrades also need their exact test pins and normalized
  workflow security hashes updated in the same PR after review. PR #1233's
  artifact-action update failed the Terragrunt static gate because those
  companion updates were missing; rerunning an unchanged PR cannot fix it.
- Automatic PR plans intentionally skip `IaC/homelab/us-west-2/shared/aws-ssm-parameters` because
  that unit refreshes managed KMS, IAM, and SSM resources that require the
  protected production apply role. They also skip `IaC/homelab/us-west-2/shared/kubernetes-secrets`
  because that unit reads decrypted AWS SSM parameters.
- Validation and deployment workflows use Terragrunt commands as their repo
  entrypoints. Terragrunt logs may still show `tofu:` prefixes or a
  `Failed to execute "tofu ..."` line because Terragrunt shells out to
  OpenTofu internally; do not copy those cache-directory commands as the
  operator recovery path.
- Pull request plans and full production applies discover changed units with
  `--filter-affected`. Pull request plans compare against the merge base of the
  PR checkout and the target branch. Production applies use the latest successful historical push apply
  or dispatch whose run name starts with `Full @` as the checkpoint; targeted
  dispatches use `Targeted <app> @ <sha>` and never advance it. A targeted Argo
  dispatch instead plans and applies its exact named unit regardless of the
  affected range, then exits before unrelated phases. The Langfuse target first
  reconciles the entire shared SSM unit and Langfuse S3 through their existing
  policy-checked saved-plan path. It requires the existing platform to be ready
  before any state repair/import/apply; review the shared SSM plan for unrelated
  updates before production approval. See the
  [Langfuse dispatch contract](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#validation).
  When that exact unit is
  confirmed tainted, the same
  protected dispatch may set `repair_argocd_app_state=true`; the workflow
  requires `argocd_app`, untaints only `kubernetes_manifest.this`, then runs the
  unchanged policy-checked plan and saved-plan apply. Any other repair value,
  missing target, or non-dispatch use fails closed. When the apply checkpoint is
  absent, unavailable, or not an ancestor of the current `main`, the workflow
  fails closed because it cannot safely infer which removed units need
  retirement.
- For a layout-only reconciliation, `existing_argocd_only=true` selects only
  Argo CD Applications already registered live. The saved-plan gate rejects
  any creation in that selection; new registrations still require their
  separately reviewed targeted dispatch and prerequisites.
- Deleted-unit detection compares the last successful full apply SHA with the
  verified head. It covers the historical `IaC/bootstrap` and `IaC/live` state
  paths, including generated units, and excludes catalog templates and
  operator-owned units. PR plans use a temporary empty unit with the original
  backend key and OpenTofu encryption settings.
  Production apply uses `--filter-affected` with `--filter-allow-destroy`
  and runs the deleted unit from the base revision's configuration. For each
  retiree it saves the binary destroy plan and JSON, checks the JSON against
  current Conftest policy, verifies the current main commit, and replays the
  same saved plan. Missing plans or policy rejections stop the apply.
- For a single Application retirement, dispatch with `retire_argocd_app` set to
  the exact removed app name. The saved plan can delete only that Application.
  A live Application must already have the Argo CD cascading-deletion
  finalizer. This dispatch skips the other affected units and leaves the full
  apply checkpoint in place.
- The full apply reconciles affected units in order. It handles retirements
  first, then backup storage, Argo CD bootstrap, SSM and Langfuse storage,
  node labels, AzureAD, Argo CD registrations, and Kubernetes Secrets.
  When Langfuse blob storage is affected, the apply reconciles its SSM
  prerequisite first. Explicit manual dispatches can still reconcile their
  requested unit when the comparison range is empty.

## Terragrunt Gate Verification

Ruleset `14700233` requires both `repo` and `Terragrunt Gate`. A PR without
live inputs must pass both checks with the protected plan skipped. A trusted
PR with live inputs must pass the protected plan before its Terragrunt Gate
can succeed. Forks run repository validation and emit the gate without
receiving the protected environment or a write token.

References:

- [GitHub OIDC with AWS](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services)
- [GitHub Actions workflow runs REST API](https://docs.github.com/en/rest/actions/workflow-runs)
- [GitHub issue and pull request search filters](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/filtering-and-searching-issues-and-pull-requests)
- [nix-community/cache-nix-action](https://github.com/nix-community/cache-nix-action)
- [Conftest](https://www.conftest.dev/)
- [Checkov GitHub Actions integration](https://www.checkov.io/4.Integrations/GitHub%20Actions.html)

## GitHub Configuration

GitHub Actions uses these environments.

- `homelab-plan`: used by same-repository pull request plans targeting `main`. No required
  reviewers. PR code executes automatically with live write-capable identities;
  the job checks the base and head repository before credentials are issued.
- `homelab-production` protects post-merge applies, operational dispatches,
  and trusted status publishers. GitHub allows only the exact `main` branch,
  with no tag rules or required reviewers. Commit checks still reject stale
  deployments when a workflow requires the current reviewed commit.
- `release` allows the release publisher to run from the exact `main` branch.
  Provision its branch policy before enabling the publisher workflow.

The environment source of truth is `Stuhlmuller/repositories/terragrunt.hcl`
in [github-iac](https://github.com/Stuhlmuller/github-iac). Apply its documented
environment-only saved plan; the ruleset-only deployment workflow does not
reconcile environments. Restore reviewers through HCL and a saved plan to
roll back approval behavior, retaining the exact `main` production allowlist.

Add `OCTELIUM_CI_AUTH_TOKEN` to both environments. Entra uses separate
operator-managed GitHub OIDC identities, with no `AZUREAD_CLIENT_SECRET`.
Bootstrap and verify them through the [Entra provider runbook](entra-terraform-provider.md).
Keep live credentials environment-scoped so GitHub releases PR-plan credentials
automatically for same-repository PRs and production credentials only to
`main`; do not keep
duplicate repository-scoped copies:

| Secret | Environment | Purpose |
| --- | --- | --- |
| `OCTELIUM_CI_AUTH_TOKEN` | both | Octelium clientless access token for User `homelab-ci`, scoped to the public `kubernetes-api-ci` Service. |
| `OCTELIUM_CATALOG_AUTH_TOKEN` | `homelab-production`, temporary | One-authentication token created immediately before the private Kubernetes catalog dispatch and removed immediately afterward. |

The retired `/homelab/github-actions-runner/registration-token` SSM parameter
has no runtime consumer. Its declaration and preexisting-parameter adoption
guard remain temporarily because the production policy rejects SSM parameter
deletion; remove both only with a reviewed repository-owned state and
secret-retirement workflow.

Add these environment variables. The workflows read each non-sensitive value
from a GitHub variable first and fall back to a secret with the same name, so
storing them as environment secrets also works when that is how the repository
has been configured:

| Variable | Environment | Purpose |
| --- | --- | --- |
| `AWS_ROLE_TO_ASSUME_HOMELAB` | repository, `homelab-plan`, or `homelab-production` | AWS role used by trusted PR plans and protected post-merge applies. |
| `AZUREAD_CLIENT_ID` | both environments, distinct per environment | Entra OIDC application selector; published from Terraform outputs as an environment secret to mask its value. |
| `AZUREAD_TENANT_ID` | both environments | Existing Entra tenant selector, published with the client ID. |

## Octelium CI Access Setup

The normal plan and apply path must keep using `OCTELIUM_CI_AUTH_TOKEN` and the
clientless `kubernetes-api-ci` Service. Do not add kubeconfig material to the
normal plan or apply jobs.

GitHub-hosted runners have no independent route to the private Kubernetes API.
The targeted `Terragrunt Apply` dispatch also installs its kubeconfig through
Octelium, so it cannot repair an Octelium outage and does not consume a
repository kubeconfig secret.

Node label and annotation resources must use distinct server-side apply field
managers. Full apply
[37412936155](https://github.com/Stuhlmuller/homelab/actions/runs/37412936155)
removed `zimaboard-0`'s dataplane label when its annotation resource reused the
label manager; the gateway Pod was deleted at 2026-10-06 04:29:32 UTC. The
module now establishes annotation ownership before reconciling labels. For
recovery, verify the saved plan preserves the gateway address and restores the
dataplane label without replacing node metadata resources.

When recovery requires the committed `kubernetes-node-labels` state while
Octelium is unavailable, use a reviewed `main` checkout on a trusted LAN
machine whose operator kubeconfig points directly at the canonical API
endpoint. Apply only that unit through its normal Terragrunt state and provider
path:

```sh
nix develop --command aws sso login --profile default

nix develop --command bash <<'EOF'
set -euo pipefail

test "$(kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}')" = \
  "https://10.1.0.199:6443"
kubectl --request-timeout=15s version

(cd IaC && terragrunt stack generate)
cd IaC/homelab/us-west-2/shared/kubernetes-node-labels
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-node-labels.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
terragrunt --log-disable init -reconfigure -no-color
terragrunt plan -out="$plan_dir/plan.out" -no-color
terragrunt --log-disable show -json "$plan_dir/plan.out" >"$plan_dir/plan.json"
conftest test --policy ../../../policy --output github "$plan_dir/plan.json"
terragrunt apply -no-color "$plan_dir/plan.out"
EOF
```

The AWS CLI `default` profile needs access to the shared S3/KMS state backend.
The kubeconfig must remain only on the trusted LAN machine. After Octelium is
healthy, rerun the normal protected `Terragrunt Apply` workflow to reconcile
the complete affected range. For an exact NOFX reconciliation, dispatch that
same workflow with `expected_sha` set to the current `main` SHA and
`argocd_app` set to `nofx`; this avoids applying unrelated shared SSM state.

The Octelium service catalog at `docs/examples/octelium/homelab-services.yaml`
defines:

- workload User `homelab-ci` with matching 30-day clientless-session and
  access-token lifetimes;
- Policy `homelab-ci-kubernetes-api-access`, which allows only the public
  clientless Kubernetes Service;
- public `KUBERNETES` Service `kubernetes-api-ci -> https://10.1.0.199:6443`.

For initial bootstrap, apply that catalog after creating the upstream kubeconfig
Secret, then create the GitHub environment secret in both CI environments:

```sh
scripts/octelium-ci-kubeconfig-secret.sh --kubeconfig ~/.kube/config
scripts/octelium-ci-credential.sh --apply-catalog
```

The kubeconfig helper validates the selected context and authenticated TLS/API
access, then creates only a new Secret; it never overwrites the active one.
Upstream kubeconfig rotation requires a staged timestamped name and a separate
reviewed catalog/consumer cutover, preserving the previous Secret for rollback.
See [the rotation contract](octelium.md#private-kubernetes-access). This differs
from routine rotation of the downstream Octelium access token below.

The helper requires an authenticated Octelium admin session for `octeliumctl`
and GitHub CLI access to `Stuhlmuller/homelab`. The bootstrap command applies
the full catalog before creating the credential. Routine rotations omit
`--apply-catalog` and verify the existing dedicated User, Policy, Service, and
credential binding without changing the catalog. The helper pipes the token
directly into the `OCTELIUM_CI_AUTH_TOKEN` secret for `homelab-plan` and
`homelab-production`, and removes the temporary token file before exit.
For existing credentials, the helper verifies GitHub environment secret write
access by writing and deleting a temporary preflight secret. Routine rotation
fails if the credential binding differs from User `homelab-ci` and Policy
`homelab-ci-kubernetes-api-access`; explicit catalog application may reconcile
that binding. The helper deletes every Session for the dedicated User so
Octelium cannot reuse its old expiry, then rotates the token. It reads every
listing page first and stops before deletion if that inventory is incomplete.
It refuses to rotate an existing credential when GitHub secret updates are
disabled, because that would invalidate the old CI token without storing the
replacement.
Run rotation in a quiet window: deleting the old Session invalidates the
current bearer before the two GitHub environment secrets are updated. After
token generation, the helper retries each secret write five times. If either
environment still fails, or rotation is interrupted, rerun the helper to put a
fresh replacement in both environments.
When recovering through a temporary Octelium CLI session, pass the unique home
created by the recovery block below. If the public Octelium API path is not
carrying authenticated admin CLI calls reliably, point `--octelium-proxy` at a
local CONNECT proxy that forwards `octelium-api.stinkyboi.com:443` to the
in-cluster Istio gateway.

Avoid running raw `octeliumctl create cred` in shared terminals or CI logs
because it can print the generated token. If the helper cannot reach GitHub,
fix `gh auth status` or the target environment permissions, then rerun the
helper so the token is captured and stored without being displayed.

Rotate `OCTELIUM_CI_AUTH_TOKEN` every 21 days, on suspicious runs, after catalog
policy changes, and after runner image changes. Reconcile the
Octelium kubeconfig Secret when the upstream Kubernetes credential changes. If
CI receives Octelium `401` from authenticated `kubectl` against
`kubernetes-api-ci`, first try routine rotation with
`scripts/octelium-ci-credential.sh`. Apply the full catalog with
`--apply-catalog` only after reviewing a relevant catalog change or drift.
Treat `403` as a policy or User-state failure before rotating. Reconcile the
upstream kubeconfig Secret when its Kubernetes credential changes.
Recover the primary credential directly with the checked helper. Run this block
from the repository root; it uses a private, unique admin home and removes it
only after Octelium confirms logout:

```sh
(
  set -euo pipefail
  domain=stinkyboi.com
  octelium_tmp_root="${TMPDIR:-/tmp}"
  octelium_tmp_root="${octelium_tmp_root%/}"
  octelium_homedir="$(mktemp -d "${octelium_tmp_root}/octelium-admin.XXXXXX")"
  chmod 0700 "$octelium_homedir"

  # shellcheck disable=SC2329 # Invoked by the EXIT trap.
  close_admin_session() {
    exit_status=$?
    trap - EXIT
    if ! octeliumctl \
      --homedir "$octelium_homedir" \
      --domain "$domain" \
      --logout \
      get clusterconfig >/dev/null; then
      printf 'error: revocation failed; retained %s for retry\n' \
        "$octelium_homedir" >&2
      exit 1
    fi
    rm -rf -- "$octelium_homedir"
    exit "$exit_status"
  }
  trap close_admin_session EXIT

  octeliumctl --homedir "$octelium_homedir" login --domain "$domain" --web
  scripts/octelium-ci-credential.sh --homedir "$octelium_homedir"
)
```

The helper verifies the primary CI access resources, invalidates stale Sessions,
and writes the replacement token to both GitHub environments. Check Grafana
readiness from a private operator terminal using the
[private Kubernetes access path](octelium.md#private-kubernetes-access):

```sh
kubectl --request-timeout=15s version
kubectl -n monitoring rollout status deployment/grafana --timeout=120s
```

Keep terminal output local. Verify the new CI token through the declared
Terragrunt Apply at the exact `main` commit when that apply is authorized:

```sh
set -euo pipefail
github_repo=Stuhlmuller/homelab
main_sha="$(gh api "repos/${github_repo}/commits/main" --jq .sha)"

latest_run_id() {
  gh run list \
    --repo "$github_repo" \
    --workflow "$1" \
    --event workflow_dispatch \
    --limit 1 \
    --json databaseId \
    --jq '.[0].databaseId // 0'
}

find_new_run_id() {
  local workflow="$1"
  local before_id="$2"
  local run_id
  for _ in {1..30}; do
    run_id="$(
      gh run list \
        --repo "$github_repo" \
        --workflow "$workflow" \
        --event workflow_dispatch \
        --limit 20 \
        --json databaseId \
        --jq "[.[] | select(.databaseId > ${before_id})] |
          max_by(.databaseId).databaseId // empty"
    )"
    if test -n "$run_id"; then
      printf '%s\n' "$run_id"
      return 0
    fi
    sleep 2
  done
  echo "error: no new ${workflow} run appeared" >&2
  return 1
}

wait_for_success() {
  local all_complete
  local run_id
  local state
  for _ in {1..360}; do
    all_complete=true
    for run_id in "$@"; do
      state="$(
        gh run view "$run_id" \
          --repo "$github_repo" \
          --json conclusion,status \
          --jq '.status + " " + (.conclusion // "")'
      )"
      case "$state" in
        "completed success") ;;
        "completed "*)
          echo "error: run ${run_id} ended ${state}" >&2
          return 1 ;;
        *) all_complete=false ;;
      esac
    done
    test "$all_complete" = false || return 0
    sleep 30
  done
  echo "error: verification runs did not finish within three hours" >&2
  return 1
}

apply_before_id="$(latest_run_id terragrunt-apply.yml)"
gh workflow run terragrunt-apply.yml --repo "$github_repo" --ref main \
  -f expected_sha="$main_sha"

apply_run_id="$(find_new_run_id terragrunt-apply.yml "$apply_before_id")"
test "$(gh run view "$apply_run_id" --repo "$github_repo" \
  --json headSha --jq .headSha)" = "$main_sha"
wait_for_success "$apply_run_id"
```

If the exact-head apply fails because the token is unusable, rerun the same
credential recovery block.

## Private Cluster-Access Catalog Rollout

Use the focused workflow for the private Kubernetes, private Talos, and
protected Talos CI Policies and Services. Run it from a clean checkout at
the current `main` commit with an authenticated Octelium administrator session.

```sh
nix develop --command bash scripts/octelium-private-kubernetes-credential.sh rollout
```

The helper installs its cleanup trap before provisioning. It applies only the
dedicated WORKLOAD User plus the helper-only Credential template after replacing
its deliberately expired timestamp with a 30-minute expiry. It verifies the
complete live Credential spec, clears older Sessions, and rotates the token
directly into the `homelab-production` secret without printing it. It binds the
watch to the uniquely identified run it dispatched. The workflow extracts only
the six reviewed Policies and Services, applies without `--prune`, and
requires the second identical apply to report no changes. On success, failure, or interrupt,
cleanup removes any unused Credential, clears and verifies Sessions, and deletes
and verifies the GitHub secret. For an emergency cleanup retry, run:

```sh
nix develop --command bash scripts/octelium-private-kubernetes-credential.sh revoke
```

The protected catalog job joins the tailnet with the existing production
`TAILSCALE_AUTH_KEY` and verifies the `tag:homelab-ci-apply` identity. It
requires private DNS answers for the Octelium API that match a tailnet
ingress peer before login. The Platform Maintenance stages that use the
Octelium Talos tunnel share that check. Both jobs log out after use.

The reconciliation step keeps raw output private. Its fixed exit codes
identify the failed phase: 10 missing catalog credential, 11 catalog
selection or temporary setup, 12 pinned CLI preparation, 13 login, 14
current-main verification, 15 initial apply, 16 repeat apply, and 17
non-empty repeat diff. Octelium login returns 18 for unauthenticated,
19 for permission denied, 20 for unavailable or deadline exceeded, and 21
for invalid arguments. Other login failures keep code 13.

This lane does not run Terragrunt or advance its successful full-apply
checkpoint. Roll back through a PR that restores the prior Policies or Services,
then provision and dispatch this workflow again.

## AWS Setup

The workflows use `AWS_ROLE_TO_ASSUME_HOMELAB` for both trusted PR plans and
protected post-merge applies. The operator unit owns the role trust and permits
only the protected plan and production environments in `homelab` and
`github-iac`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<account-id>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": [
            "repo:Stuhlmuller/github-iac:environment:github-iac-plan",
            "repo:Stuhlmuller/github-iac:environment:github-iac-production",
            "repo:Stuhlmuller/homelab:environment:homelab-plan",
            "repo:Stuhlmuller/homelab:environment:homelab-production"
          ]
        }
      }
    }
  ]
}
```

Because the same role is used for apply, it must have write permissions for the
resources represented under `IaC/`, including S3 state lock writes and OpenTofu
state encryption access to `alias/homelab-opentofu` in the state region
(`us-east-1`). Required state-key permissions include `kms:Decrypt`,
`kms:DescribeKey`, `kms:Encrypt`, `kms:GenerateDataKey`, and
`kms:ReEncrypt*`.

The role trust and additive IAM grant required to manage the chunked SSM reader
policies are declared in `IaC/homelab/us-west-2/operator/github-actions-role-policy`. The unit is
deliberately outside the GitHub workflow traversal: an automation role must not
be able to widen its own trust or replace the policy attached to itself.

The same operator policy grants `GetPolicy`, `GetPolicyVersion`, and
`ListPolicyTags` on only `homelab-oce-recovery-publisher-boundary`, so the
application-backup-storage plan can refresh its existing boundary. The module's
boundary test rejects broader actions or resources; this grant adds no IAM writes.
It also grants `GetRole`, `GetRolePolicy`, `ListRolePolicies`, and
`ListAttachedRolePolicies` on only `homelab-oce-recovery-publisher` for the
[pinned provider's role refresh](https://github.com/hashicorp/terraform-provider-aws/blob/v6.56.0/internal/service/iam/role.go#L278-L325).
These reads grant no role assumption, pass-role, or role mutation.

For a trust-only change, use the targeted operator runbook in
`docs/operator-infrastructure.md`. It conditionally imports only the existing role,
saves a plan for `aws_iam_role.github_actions`, rejects non-trust role drift and
any subject outside the four environments, applies those exact reviewed plan
bytes, and verifies live IAM. Do not run an un-targeted operator apply to roll
out only this trust change.

Full-unit policy, boundary, attachment, or user changes still use an
administrator-authenticated un-targeted plan after backend-free validation:

```sh
aws sso login --profile <administrator-profile>
cd IaC/homelab/us-west-2/operator/github-actions-role-policy
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable init -reconfigure -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable state list
```

Before the first full-unit plan, import the existing GitHub Actions role and
External Secrets user when their state addresses are absent. Do not repeat an
import after its address is present:

```sh
AWS_PROFILE=<administrator-profile> terragrunt --log-disable import \
  'aws_iam_role.github_actions' Github-TF-State
AWS_PROFILE=<administrator-profile> terragrunt --log-disable import \
  'aws_iam_user.external_secrets' external-secrets_aws-ssm-auth
```

Then save, review, and apply the same plan from a private temporary directory:

```sh
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-operator.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
AWS_PROFILE=<administrator-profile> terragrunt --log-disable plan \
  -out="$plan_dir/plan.out" -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable show -no-color "$plan_dir/plan.out"
AWS_PROFILE=<administrator-profile> terragrunt --log-disable apply -no-color "$plan_dir/plan.out"
```

The resulting managed policy is limited to lifecycle operations on the ten
exact slots `homelab-ssm-parameter-reader-00` through `-09` and conditioned
attach/detach operations on the exact `homelab-ssm-parameter-readers` group;
attachment listing is read-only on that same group.
It also grants only `kms:DescribeKey` on the current runtime-secret key ARN
resolved from `runtime_kms_key_id`; it adds no encryption, decryption, or key
administration permission. The managed policy and attachment are reused.

The unit also adopts the existing `external-secrets_aws-ssm-auth` IAM user,
removes direct managed and inline user policies, and attaches an operator-owned
permissions boundary. That boundary caps effective access at
`ssm:GetParameter`/`ssm:GetParameters` under `/homelab/*` plus decrypt/describe
access on the regional runtime-secret KMS key and denies direct requests made
with temporary STS credentials. AWS forward access sessions are excluded from
that deny so SSM-to-KMS decryption still works within the existing allow rules.
The generated reader policies exclude the two
parameters that store this user's own access key. This keeps the existing group
management path from becoming an indirect route to unrelated AWS permissions
or a way for a compromised key to copy its replacement.

A production failure that reports
`AccessDenied` for `iam:CreatePolicy` means this operator prerequisite has not
been applied or has drifted; repair it through this unit, then rerun the failed
`Terragrunt Apply` workflow.

It also needs runtime-secret KMS access for `IaC/homelab/us-west-2/shared/aws-ssm-parameters`. That
unit manages SecureString parameters in `us-west-2` using the AWS-managed
`alias/aws/ssm` key. The
production apply role needs identity-based KMS permissions on the resolved
`us-west-2` key ARN as well as the state key in `us-east-1`. At minimum, an
existing-key refresh needs `kms:DescribeKey`; normal SSM declaration applies
also need the IAM and SSM write actions represented by
`IaC/homelab/us-west-2/shared/aws-ssm-parameters`, plus the AWS SSM writes generated by
`IaC/homelab/us-west-2/apps/grafana/azuread`.

If the production apply fails while reading a KMS key in `us-west-2` with an
error like `AccessDeniedException` for `kms:DescribeKey`, update the relevant
operator-owned identity policy through the reviewed
[`github-actions-role-policy` full-unit saved-plan path](operator-infrastructure.md#full-unit-reconciliation).
The September 29, 2026 Langfuse apply had exactly this failure: its identity
policy covered the former runtime key but omitted the current AWS-managed SSM
key. For that repair, accept only the single managed-policy update adding
`DescribeKey` on the resolved current key; stop on any unrelated drift. CI
does not gain access to apply the operator unit. Do not repair
this by editing SSM parameter values, changing External Secrets, or patching live
cluster resources; the failure prevents the SSM declaration plan from completing.
On September 30, 2026 PDT (October 1 UTC), the reviewed administrator saved
plan was applied and a fresh full-unit plan was a no-op. CI simulation allows
only `kms:DescribeKey` on the current SSM key; `kms:Decrypt` and
`kms:ScheduleKeyDeletion` remain implicitly denied.

On September 30, 2026 PDT (October 1 UTC), an administrator applied the
reviewed 12-resource `IaC/homelab/us-west-2/apps/langfuse/blob-storage` bootstrap through its
normal remote state; its fresh plan was a no-op. Live checks confirmed all four
bucket public-access blocks, versioning, and both exact S3 SSM parameters as
current SecureStrings under `alias/aws/ssm`. The unit keeps the bucket,
`/homelab/homelab-langfuse-s3` IAM user, access key, and resulting SSM
parameters in one lifecycle. After a reviewed operator apply adds the pending
grant, the protected workflow gets only `iam:GetUser`, `iam:ListAccessKeys`, and
`iam:GetUserPolicy` for that exact user so refresh can be a no-op. This
additional grant has no IAM mutation, tag, rotation, wildcard, or other-user
permission. Future Langfuse IAM changes remain operator-owned through the same
remote-state saved-plan path.

The Microsoft Entra providers use `ARM_CLIENT_ID`, `ARM_TENANT_ID` and
`ARM_USE_OIDC=true`, with Azure CLI and MSI fallback disabled in GitHub Actions.
They obtain short-lived assertions through the job's `id-token: write`
permission. The readiness check requires both identity selectors and both GitHub
OIDC request inputs; an incomplete OIDC setup cannot fall back to a client secret.
User and claims-policy lifecycle and application assignment changes retain the
reviewed operator Terraform path because the CI identity lacks those
tenant-wide write grants.

Plan and apply require AzureAD credentials when Terragrunt discovers an
affected AzureAD unit. The `homelab-plan` and `homelab-production` environments
use separate identities. Discovery errors stop the pipeline. For identity setup
and recovery, see the [Entra provider runbook](entra-terraform-provider.md).

The `Entra OIDC Verify` dispatch takes an exact current-main SHA and runs
refresh-enabled no-change plans for all four Entra units under both protected
identities. It applies nothing and cannot advance the full-apply checkpoint.
Use it after the [provider bootstrap](entra-terraform-provider.md), then retain
operator Terraform for changes beyond the CI permission boundary.

## Plan performance

Each run discovers affected units once with `terragrunt find --filter-affected`.
Terragrunt tracks generated inputs, shared HCL, and local module sources.
A changed catalog unit selects deployed instances with the same generated
configuration. An empty comparison skips regular unit plans and applies.
PR plans follow their existing allowlist, including exclusions for units that
read secret material. Workflow and Terraform policy edits still run static
checks.

Plan and apply phases use exact paths from discovery to run in the current
checkout, where Conftest can inspect saved plans. PR plans run up to two
Argo CD units and four AzureAD units concurrently. Terragrunt preserves
dependency ordering.

Terragrunt's automatic OpenTofu provider cache and partial-parse cache avoid
repeated downloads and include parsing. CI persists only provider binaries at
`~/.cache/terragrunt/providers`, keyed by runner platform, toolchain and IaC
provider declarations. Restored providers still go through normal OpenTofu
initialization/checksum verification. State, generated configuration and plans
are never stored in this cache. Local module edits are detected automatically;
normal plans no longer force `--source-update`. Delete the provider cache to
rebuild it, or revert the workflow/runner change to restore serial planning.

Validate selection with `python3 -I scripts/ci/terragrunt-affected-units-test.py` and
the existing plan-stage, stack, and apply fixtures. CI timings, including cold
versus warm cache runs, are the evidence for the actual wall-clock improvement.

## Local Equivalents

Exact provider versions live in module/template HCL. OpenTofu initialization
generates ignored local `.terraform.lock.hcl` files and checksums; CI does not
require committed provider locks.

Run the same checks locally through the Nix shell:

```sh
nix develop --command pre-commit install
nix develop --command pre-commit run --all-files
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/terragrunt-plan.sh
nix develop --command bash scripts/ci/conftest-policies.sh
```

The hooks run the PR lint checks on staged Bash, GitHub Actions, JSON,
Markdown, Python, OpenTofu, Terragrunt, and YAML files using the Nix shell.
Ruff and Yamllint share the rules under `.github/linters/` with Super-Linter.
GitHub Actions remains the source for the exact Super-Linter status contexts.

The PR plan script intentionally skips the privileged SSM declaration and
Kubernetes secret materialization stacks. To review those locally, assume the
production apply role, install the kubeconfig, and run a focused
`terragrunt plan` from the stack directory.

Automatic pull-request comparisons use the common ancestor of the fetched
base branch and the PR merge commit. This prevents newer main-only units from
appearing as PR deletions. Missing common ancestry, including truncated shallow
history, stops the plan.
Protected applies retain the exact last-successful `APPLY_BASE_SHA`, including
retirements across multiple unapplied commits. Local runs otherwise use the
current `main` ref. For a local comparison, use a worktree whose `HEAD` is the
requested head and whose local `main` points to the requested base. CI
prepares those refs from the resolved commits before running
`--filter-affected`.

Retirement checks both revisions' complete inventories against affected
discovery. Historical state identities distinguish a layout move from a
retirement. A failed read or undiscovered retirement stops plan or apply.
Verify changes with the stack-selection and plan/apply fixtures, then an actual
live PR plan. Recover missing history or invalid stack source through the normal
checkout or reviewed source repair; do not suppress the inventory failure.

The PR plan script emits only generic progress messages. Inspect detailed plans
only in the trusted local session; do not paste them into GitHub.

Only run apply after the same validation has passed and the change has been
reviewed:

```sh
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/conftest-policies.sh
nix develop --command bash scripts/ci/terragrunt-apply.sh
```

Every full production apply compares against the latest successful historical
push apply or full dispatch SHA. Rerunning after one or more failed applies
therefore keeps the full unapplied range instead of considering only the newest
commit. Targeted Argo dispatches do not move that checkpoint.

The protected `argocd_app=fleet` dispatch checks the existing AppProject,
External Secrets namespace allowlist, healthy platform/Traefik apps,
CRDs and storage before writing state. It applies the shared SSM/IAM saved plan
through Conftest, then only the Fleet Application saved plan. This provisions
Fleet's generated credentials without reconciling AzureAD, Langfuse storage,
bootstrap or unrelated Applications. Review shared SSM/IAM changes before
dispatch; that unit still owns other applications' secret contracts. Publish the
reviewed images with `harbor-mirror.yml` first and verify private DNS through
the tailnet resolver in the ordered cutover, following the
[Fleet rollout runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#rollout-and-validation).

### Harbor provider-plan blocker observed October 7, 2026 UTC

[PR #1219's live plan](https://github.com/Stuhlmuller/homelab/actions/runs/37571659846)
failed at the application stage. A private read-only reproduction at head
`0ee6cf1e` against base `b8b8b677` identified Harbor as the sole application
failure: provider `hashicorp/kubernetes` 3.2.1 reported
`Failed to update proposed state from prior state` for `spec.sources`, with
incompatible tuple arities. Stored manifest/object, rendered desired state,
and live Application each contained three sources. The resource was untainted;
the existing untaint-only recovery does not apply.

An operator-unit addition triggers all application plans through the shared
stack filter, so the failure also blocked the identity PR's aggregate gate.
The later [protected plan](https://github.com/Stuhlmuller/homelab/actions/runs/37580800923)
passed on head `861fb9d7` against base `427b01ad`, including the aggregate gate;
the Harbor error did not recur. This investigation applied no Harbor repair.
If it recurs, reproduce a focused Harbor plan and investigate the provider's computed-field
transformation against the saved state types. Keep state and logs private;
do not skip Harbor, widen computed fields, or mutate state without a verified
repository-owned repair.
The separately reviewed owner-mail operator plan later applied, but the old
SMTP alias remains reserved; see the
[migration outcome](../clusters/homelab/apps/fleet/FREE-ENTRA.md#owner-address-migration-alias-release-blocked).
