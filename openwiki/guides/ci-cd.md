---
type: runbook
title: "CI/CD Pipeline"
description: "CI/CD Pipeline for the homelab."
tags: [homelab, guides]
---

<!-- markdownlint-disable MD013 -->

# CI/CD Pipeline

See [Terragrunt pipelines and recovery](terragrunt-pipelines.md) for the staged CLI migration and operator skills.

<!-- markdownlint-configure-file { "MD013": { "tables": false } } -->

GitHub Actions validates pull requests and helps detect and reconcile drift
from `main`. Authorized operators can also bootstrap manually, run Terragrunt
locally, and perform maintenance or recovery. See the [Talos onboarding
guide](homelab-onboarding.md) and [Argo CD bootstrap runbook](argocd-bootstrap.md).

For a routine local deployment, use the current `main` revision, plan the
affected Terragrunt scope against the intended backend, and verify live state
after applying. Record lasting changes in a PR and reconcile temporary
changes when the operation ends.

The following checks and GitHub protections govern automated runs and merges.

| Condition | Executable owner |
| --- | --- |
| PR approval | `.policy.yml` and GitHub rulesets |
| CI toolchain | [Shared setup action](../../.github/actions/setup-ci/action.yml) |
| Static, security, and manifest validation | `scripts/ci/offline-validation.sh`, `scripts/ci/static-checks.sh`, `scripts/ci/conftest-policies.sh` |
| Current-main and environment restrictions | Production workflows and `scripts/ci/terragrunt-current-main.sh` |
| Tailnet enrollment and scoped credentials | [Kubernetes CI access](#kubernetes-ci-access) for hosted OIDC; [Harbor Mirror](harbor-tailscale-production.md) for its production read-only verifier identity |
| Image publication and complete pulls | `scripts/ci/harbor-publish.sh` |
| Mastodon database release readiness | `scripts/ci/mastodon-release-check.py` in the protected live-plan job |

Change the owning executable check when changing a condition. A new rule in
prose does not change pipeline behavior.

- Required pull request checks remain automatic: Policy Bot, Lint, repository
  validation, Python and Actions CodeQL, and Terragrunt Gate.
- Repository validation checks whitespace before installing tools and HCL
  formatting before the offline suite. The disposable gateway environment
  compiles Python modules on import and locates the Prisma schema without
  starting LiteLLM.
- The runtime scope job compares Git trees with only the scope script checked
  out. Each OpenClaw runtime test checks out its own inputs. When adding an
  input, update both the path filter in `scripts/ci/validate-runtime-scope.sh`
  and the matching checkout in `.github/workflows/validate.yml`.
- AgentBox and Deluge cancel superseded image tests for the same PR. Production
  publication retains its own queue. Their PR checkouts include only the
  build and test inputs. Add new dependencies to the corresponding checkout
  before using them in the build. Helm chart validation checks the requested
  revision before checkout and validates the inventory before installing Helm.
  NOFX needs full comparison history on
  pushes. Its receipt job and Harbor Core's keep the Git history but check out
  only the publication source verifier.
- Harbor computes mirror scope, batches and summary counts in one catalog
  pass after selecting the image indexes. The read-only pull job needs regctl.
  Keep signing tools in the jobs that publish and verify signatures.
- Langfuse checkpoint and restore jobs check out the setup action, CI scripts,
  Langfuse manifests and operator storage definitions. When adding a file
  dependency, update both sparse checkouts as needed and test the reduced
  trees. Static checks still use the full tree.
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
  `IaC/**`, CI toolchain inputs, OpenTofu/Terragrunt policy inputs, or live-plan helper
  scripts enter the protected `homelab-plan` environment, connect through
  Tailscale, and stream the live Terragrunt plan to the Actions log. Other
  changes skip the protected live job. The always-present `Terragrunt Gate`
  checks scope detection and the expected live job result. It records why
  the live job was skipped and rejects runtime changes from forks.
- The live plan and Nix shell share the Terragrunt and OpenTofu pins in
  [mise.toml](../../.github/actions/setup-ci/mise.toml). The Nix
  `opentofu-parity` check requires the locked nixpkgs OpenTofu version to
  match that pin.
- The required `validate / repo` job runs the offline fixture and manifest
  policy suites on pull requests and pushes to `main`. On pull requests it also runs static
  checks, including Checkov and rendered Conftest policies, in parallel with
  Terragrunt Plan.
- `validate` compares the PR merge tree with the event's base commit before
  scheduling the isolated image admission, network enforcement, and Harbor
  Core runtime checks. Each check runs for its own inputs and shared CI toolchain
  or workflow changes. All three run on `main` pushes and when PR scope is
  unavailable.
- The `Terragrunt Apply` workflow starts only through `workflow_dispatch` with the exact
  current `main` SHA. In the main-only `homelab-production` environment it
  compares the requested SHA with the dispatch commit and verifies current
  `main` before referencing environment credentials. It rechecks `main` before
  each state import or apply. The root Terragrunt `before_hook` repeats the
  check for every unit in a multi-unit apply. Bootstrap's `after_hook` checks
  before each Argo CD self-management manifest write. Full applies run the Argo
  CD bootstrap, SSM parameter declarations, Entra application registrations,
  Argo CD Application registrations, and Kubernetes secret materialization.
  They compare against the latest successful historical push apply or full
  dispatch so failed or deferred changes remain in the next affected range;
  scoped dispatches leave that checkpoint in place.
  The required [CI repository job](../../.github/workflows/validate.yml)
  runs offline and static security checks on PRs and pushes to `main`.
  No apply mode repeats that suite.
  Production jobs enter the environment automatically without reviewer approval;
  `github-iac` manages its exact `main` branch allowlist, excluding tags.

Forked pull requests run repository validation and Conftest without gaining
the protected AWS, Entra, or Kubernetes identities.

## Superseded pull request runs

Repository PR workflows run only when the PR targets `main`. Editing a PR
triggers eligible checks on `main`, including when a stacked PR is retargeted.
Existing path filters still apply. Push, scheduled and manual triggers keep
their own conditions.

PR checks use a concurrency group for each pull request. When an update
triggers the same check workflow, GitHub cancels its older queued or running
run because the results apply to an earlier revision. Most PR checks run
across base branches. CodeQL and the protected Terragrunt Plan check PRs
targeting `main`. Push, scheduled and manually dispatched runs use separate
groups where they share a workflow with these PR checks.

Terragrunt and Release runs are exempt from supersession. Terragrunt static
checks can start for each PR revision while the preceding live plan runs.
Protected live plans still queue per PR. Terragrunt Apply and release
publication queue jobs behind their existing locks. GitHub allows up to 100
pending entries per concurrency group with `queue: max`.
GitHub manages scheduling for Code Quality scans.

## Release publication

Only pushes to `main` start Release. The release environment also restricts deployments to `main`. The publisher
takes a non-canceling lock for its ref, then checks out current `main`. Each publisher analyzes every commit since the
last tag, including intervening pushes. Repeated runs with no new releasable
commits create no tag. The publisher job times out after 15 minutes.

The release workflow selects Node from the
[CI tool manifest](../../.github/actions/setup-ci/mise.toml) and verifies downloads
against the [Linux runner lockfile](../../.github/actions/setup-ci/mise.lock).
`package-lock.json` pins semantic-release and its plugins with integrity hashes. `npm ci --ignore-scripts` installs without a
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

Workflow jobs select tools from the shared setup action. Review tool version
changes in the [CI tool manifest](../../.github/actions/setup-ci/mise.toml) and
run the affected jobs. Harbor receipt reuse requires byte-identical
publication inputs, including the CI toolchain.

GitHub Actions static validation allows 60 seconds per OpenTofu registry metadata
request after repeated provider authentication-checksum download timeouts.
This transport setting changes no infrastructure inputs, provider pins or
checksum/signature verification. Existing retry and job limits still apply.

GitHub Actions runs the [offline checks](../../scripts/ci/offline-validation.sh)
directly on the runner. Provider initialization, live plans, and cluster
checks run separately with their existing access controls.
Public-image validation jobs use an isolated Docker client configuration for
anonymous pulls of pinned images.

- Pull-request validation runs without commit-status write permission. The
  [native Chainguard receipt verifier](../../.github/workflows/harbor-native-chainguard-receipt-provenance.yml)
  runs trusted `main` code on `main` pushes and on completed `Terragrunt Plan`
  runs triggered by pull requests. It reads proposed receipt state as API data
  and publishes only its provenance status for the exact eligible PR head.
  GitHub can append the PR number to the run name. The verifier matches
  workflow ID `282707870` and path `.github/workflows/terragrunt-plan.yml`
  instead. If the workflow is moved or recreated, verify both fields against
  the repository before updating the verifier, event tests and workflow pins.
- The lint workflow is a lightweight changed-file gate that preserves the
  required `Lint` status context without replacing the repository's stricter
  static and Terragrunt gates. It runs the upstream Super-Linter action with
  `VALIDATE_ALL_CODEBASE=false` and uses workflow concurrency to cancel stale
  lint runs for the same pull request.
- Policy Bot reads `.policy.yml` from the target branch and passes its
  status with `requires.count: 0`. GitHub branch rules enforce required checks.
- Codex review is optional on `main`. Check the live rules for the target
  branch. Unless they require `Codex Code Review`, do not request or wait for
  a Codex review to merge. Workflow changes still require peer review under
  [AGENTS.md](../../AGENTS.md#cicd-rules-applies-to-all-agent-workflows).
  [Verify Codex Code Review](../../.github/workflows/codex-review-gate.yml)
  publishes a status for the current PR head. A completed review with zero
  findings passes. Findings fail the status. A missing, stale, or incomplete
  review leaves it pending. `github-iac` manages branch rules separately.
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
- Terragrunt uses separate GitHub OIDC identities to reach the Tailscale
  Kubernetes API proxy. Each job verifies the Kubernetes identity and its
  access before OpenTofu runs. The plan job requires a successful Argo CD
  Application dry run and the expected admission denial for a live no-op
  patch. The apply job verifies its protected administration binding.
  The tailnet currently has Tailnet Lock disabled. If enabled, the runner
  must be signed before either job proceeds. Runners direct only the
  homelab MagicDNS suffix to Tailscale's local resolver and keep the system
  resolver for public endpoints.
  Trusted pull requests only open this live access path when the diff includes
  the plan workflow, IaC, CI toolchain, OpenTofu/Terragrunt policy, or live-plan helper
  inputs. The protected AFFiNE, Langfuse PostgreSQL, and n8n checkpoint
  workflows also use the apply identity and verify its Kubernetes binding.
  See [Kubernetes CI access](#kubernetes-ci-access) for enrollment and recovery.
- Saved plans and JSON exports are not uploaded or copied into pull requests.
  Trusted same-repository jobs evaluate them with Conftest and delete them on
  exit. The PR plan streams Terraform's human-readable output, including
  failures, to the Actions log. Secret values in Terraform are marked sensitive
  so the human-readable plan redacts them. Terraform's sensitivity markers do
  not redact provider error messages; review new providers and resources before
  adding them to this public-log plan scope. Apply, diagnostic, and Cloudflare
  reconciliation output remains withheld from public Actions logs. Workflow
  policy permits only the reviewed PR plan command to stream live CLI output.
  Terragrunt Apply captures both CLI streams in a private temporary file and
  removes it on exit. On failure it reports the last recognized phase from a
  fixed list. Use that phase to narrow diagnosis in a private operator session.
  Live credentials exist only on the exact step that consumes them. Static
  checks reject any new environment-, secret-, token-, or write-permission job
  until its complete normalized definition is reviewed and hashed. The
  pre-commit scan rejects plan/state filenames plus binary plans or JSON
  plan/state exports hidden behind arbitrary names.
  Renovate action upgrades also need their exact test pins and normalized
  workflow security hashes updated in the same PR after review. PR #1233's
  artifact-action update failed the Terragrunt static gate because those
  companion updates were missing; rerunning an unchanged PR cannot fix it.
- PR live planning runs only when the PR diff changes a path under `IaC/`.
  Terragrunt Gate still reports for PRs with no infrastructure changes.
- Separate PR plan policy jobs consume the same saved OpenTofu binaries.
  The plan job verifies the AWS KMS encryption envelope before uploading
  binaries for one day. Conftest and Checkov each render JSON on their own
  runner and delete it after scanning. A successful plan with no saved
  plans skips both jobs. The production apply workflow retains its existing
  check-before-upload and same-runner replay requirements.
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
  or `Full apply @ <sha>` dispatch as the checkpoint. A historical `Full @ <sha>`
  dispatch qualifies only when its workflow revision predates the
  `existing_argocd_only` option. A targeted Argo
  dispatch instead plans and applies its exact named unit regardless of the
  affected range, then exits before unrelated phases. The Langfuse target first
  reconciles the entire shared SSM unit and Langfuse S3 through their existing
  policy-checked saved-plan path. It requires the existing platform to be ready
  before any state repair/import/apply; review the shared SSM plan for unrelated
  updates before production approval. Follow the
  [Langfuse targeted apply procedure](#langfuse-targeted-apply).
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
  Argo CD Applications already registered live. GitHub names this run
  `Existing Argo CD @ <sha>`. Both this mode and a full apply reject plans
  that create an Application. Use a separately reviewed targeted dispatch
  after its prerequisites pass, then rerun the full apply for the current SHA.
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

### Langfuse targeted apply

Check that the `homelab` AppProject admits Langfuse’s sources and namespace,
workload CRDs are established, the `aws-ssm` ClusterSecretStore is Ready, and
the `nfs-default` StorageClass exists. Require `external-secrets`, `cert-manager`,
`istio`, and `platform-storage` to be Synced and Healthy before production
approval. The [protected runner](../../scripts/ci/terragrunt-apply.sh)
reconciles the full shared SSM unit and Langfuse blob storage before the named
Application. Both AWS units are excluded from automatic PR plans.

From the root of a clean checkout in the Nix development shell, use an
authorized operator AWS session to review both generated units. Substitute the
full reviewed main SHA.

```bash
(
  set -euo pipefail
  umask 077
  reviewed_sha='<full-reviewed-main-sha>'
  git fetch origin main
  test "$(git status --porcelain)" = ""
  test "$(git rev-parse HEAD)" = "$reviewed_sha"
  test "$(git rev-parse origin/main)" = "$reviewed_sha"

  plan_dir="$(mktemp -d /tmp/homelab-langfuse-review.XXXXXXXX)"
  printf 'Private plan directory %s\n' "$plan_dir"
  (cd IaC && terragrunt stack generate)
  for unit in IaC/homelab/us-west-2/shared/aws-ssm-parameters \
    IaC/homelab/us-west-2/apps/langfuse/blob-storage; do
    name="${unit##*/}"
    (
      cd "$unit"
      terragrunt run --download-dir "$plan_dir/cache/$name" -- init -no-color >"$plan_dir/$name.log" 2>&1
      terragrunt run --download-dir "$plan_dir/cache/$name" -- plan -out "$plan_dir/$name.plan" -no-color >>"$plan_dir/$name.log" 2>&1
      terragrunt --log-disable run --download-dir "$plan_dir/cache/$name" -- show -json "$plan_dir/$name.plan" >"$plan_dir/$name.json" 2>>"$plan_dir/$name.log"
    )
    conftest test --policy policy "$plan_dir/$name.json" >"$plan_dir/$name.policy.log" 2>&1
  done
)
```

Keep the plans, logs and cache private. Review shared SSM changes, including
reader IAM, generated parameters and any existing parameters requiring adoption.
After review and normal production authorization, dispatch `terragrunt-apply.yml`
from exact current `main` with that `expected_sha` and `argocd_app=langfuse`. CI
replans and checks its own saved plans before applying. Recheck the private
review if source or live state changes. After the protected run succeeds, use the
[Langfuse readiness checks](argocd-app-onboarding.md#langfuse-readiness).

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

Entra uses separate operator-managed GitHub OIDC identities.
Bootstrap and verify them through the [Entra provider runbook](entra-terraform-provider.md).
Keep live credentials environment-scoped so GitHub releases PR-plan credentials
automatically for same-repository PRs and production credentials only to
`main`. Store `TS_OIDC_CLIENT_ID` as an environment secret with a different
Tailscale federated identity selector in each environment. The workflows read
it from `secrets.TS_OIDC_CLIENT_ID`.

The retired `/homelab/github-actions-runner/registration-token` SSM parameter
has no runtime consumer. Its declaration and preexisting-parameter adoption
guard remain temporarily because the production policy rejects SSM parameter
deletion; remove both only with a reviewed repository-owned state and
secret-retirement workflow.

Set the remaining AWS and Entra selectors where their workflows read them.

| Variable | Environment | Purpose |
| --- | --- | --- |
| `AWS_ROLE_TO_ASSUME_HOMELAB` | repository, `homelab-plan`, or `homelab-production` | AWS role used by trusted PR plans and protected post-merge applies. The workflows prefer a GitHub variable and fall back to a secret. |
| `AZUREAD_CLIENT_ID` | both environments, distinct per environment | Entra OIDC application selector; published from Terraform outputs as an environment secret to mask its value. |
| `AZUREAD_TENANT_ID` | both environments | Existing Entra tenant selector, published with the client ID. |

## Kubernetes CI access

The [Tailscale operator unit](../../IaC/terragrunt-catalog/units/operator/tailscale-access/terragrunt.hcl)
and its [federated identity definitions](../../IaC/terragrunt-catalog/modules/tailscale-access/main.tf)
own the CI enrollment contract. The trusted Terragrunt Plan job uses the
`homelab-plan` identity with `tag:homelab-ci-plan`. Terragrunt Apply and the
protected AFFiNE, Langfuse PostgreSQL, and n8n checkpoints use the
`homelab-production` identity with `tag:homelab-ci-apply`. The plan and apply
identities use separate OIDC audiences. The protected Cilium route preflight
also enrolls with the production identity. A reviewed main merge requests
the check with a [short-lived Talos reader](repo-rules.md#cilium-route-preflight).

For the Kubernetes jobs, [the runner helper](../../scripts/ci/install-kubeconfig.sh)
writes a temporary runner kubeconfig for the dedicated Tailscale API proxy. The
proxy authenticates the runner's tailnet identity, and
[the access check](../../scripts/ci/tailscale-access-check.py) verifies its
Kubernetes group and authorization. Inspect the enrollment and identity
checks in the failing job before retrying an authorized workflow. Human
operators use the direct LAN kubeconfig from the
[control-plane onboarding guide](homelab-onboarding.md#control-plane-onboarding).

Before the December 2026 cutover, the clientless Octelium `kubernetes-api-ci`
Service used `OCTELIUM_CI_AUTH_TOKEN`. The private catalog dispatch had a
separate one-authentication `OCTELIUM_CATALOG_AUTH_TOKEN`. The
[Octelium retirement record](https://github.com/Stuhlmuller/homelab/issues/2307)
tracks that old transport and its credential cleanup. The current workflow
inputs are listed under [GitHub configuration](#github-configuration).

<a id="octelium-ci-access-setup"></a>

### Recover node labels from the LAN

Node label and annotation resources must use distinct server-side apply field
managers. Full apply
[37412936155](https://github.com/Stuhlmuller/homelab/actions/runs/37412936155)
removed `zimaboard-0`'s dataplane label when its annotation resource reused the
label manager. The gateway Pod was deleted at 2026-10-06 04:29:32 UTC. The
module now establishes annotation ownership before reconciling labels.

If the CI API proxy is unavailable and node labels need recovery, use a
reviewed `main` checkout on a trusted LAN machine. Confirm the default context
in `~/.kube/config` reaches the direct Kubernetes API. Apply only the
`kubernetes-node-labels` unit through its normal state and provider path.
Review the saved plan for the intended labels and annotation ownership before
applying it.

```sh
nix develop --command aws sso login --profile default

nix develop --command bash <<'EOF'
set -euo pipefail
repo_root="$(git rev-parse --show-toplevel)"

export KUBECONFIG="$HOME/.kube/config"
test "$(kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}')" = \
  "https://10.1.0.199:6443"
kubectl --request-timeout=15s version

(cd "$repo_root/IaC" && terragrunt stack generate)
cd "$repo_root/IaC/homelab/us-west-2/shared/kubernetes-node-labels"
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-node-labels.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
terragrunt --log-disable init -reconfigure -no-color
terragrunt plan -out="$plan_dir/plan.out" -no-color
terragrunt --log-disable show -json "$plan_dir/plan.out" >"$plan_dir/plan.json"
conftest test --policy "$repo_root/policy" --output github "$plan_dir/plan.json"
python3 -I "$repo_root/scripts/ci/octelium-dataplane-plan-check.py" "$plan_dir/plan.json"
terragrunt apply -no-color "$plan_dir/plan.out"
EOF
```

The AWS CLI `default` profile needs access to the shared S3/KMS state backend.
Keep the kubeconfig on the trusted LAN machine. When the CI proxy is healthy,
use the protected `Terragrunt Apply` workflow for an authorized reconciliation
at the current `main` SHA. Use `argocd_app=nofx` for an exact NOFX registration
reconciliation.

### Dedicated CI API ProxyGroup

The [standalone chart](../runbooks/tailscale-ci-api-proxy.md)
registers an authenticated `homelab-ci-api` ProxyGroup and ProxyClass. The
default render is empty. Argo CD holds the enable flag and image digest at
runtime. Kuma monitors the native StatefulSet
`tailscale/homelab-ci-api` independently of the operator Deployment. Missing
series report unhealthy before the StatefulSet exists. Zero desired replicas,
a shortfall in ready or updated replicas and stale samples also fail the check.

The group uses one replica, the larger-node pool, explicit CPU and memory
reservations and only `tag:homelab-ci-api`. Activation requires a verified
Harbor `k8s-proxy` digest supplied at runtime, a namespace pull reference,
AppProject admission and scoped tailnet policy. Verify the image and capacity
before enrolling. Keep the digest out of Git and Terraform.

Kuma measures Kubernetes readiness. Each runner also requires the fixed
dedicated server with TLS verification, the observed URL, auth mode, tag,
class and current readiness. The runner checks its impersonated group,
reads the Application and submits a server dry run. Plan must receive the
specific denial on a live empty patch. Apply must verify its declared
permissions. A failure stops the job without falling back to the operator.

Keep the original operator endpoint available during migration. To roll back,
verify its health over the LAN and restore the reviewed runner endpoint, DNS
checks, recovery allowlist and matching maintenance script checksum together.
Verify protected Plan and Apply before withdrawing a proxy. Never change a
checksum to accept an unreviewed script.

## Retired standalone deployments

Terragrunt Plan and Apply retain their validation checks. The standalone
Octelium private catalog, public DNS, platform maintenance, and OpenClaw
Enterprise startup and operations workflows have been retired. The
[Octelium retirement record](https://github.com/Stuhlmuller/homelab/issues/2307)
tracks the retired catalog identity and its cleanup.

## AWS Setup

### Separating PR access from production

The [plan role](../../IaC/terragrunt-catalog/modules/aws-github-actions-plan-role/main.tf)
trusts only the homelab plan environment. It reads the PR state paths and
backup configuration, uses the OpenTofu KMS key, and can write only S3
lock objects for those states. Production-only state, SSM values, IAM
administration and backup object contents are outside its grants.

Use the [plan role unit](../../IaC/terragrunt-catalog/units/operator/github-actions-plan-role/terragrunt.hcl)
locally on reviewed main. Check the encrypted plan with Conftest and Checkov
before applying. Verify the new role's trust, attachments and effective
permissions. Set the existing `AWS_ROLE_TO_ASSUME_HOMELAB` variable at the
`homelab-plan` environment only. Leave the repository and production settings
alone. Confirm a trusted PR actually plans with the new role before removing
the homelab plan subject from the old role. That change requires a separate
clean full plan of the [shared role unit](../../IaC/terragrunt-catalog/units/operator/github-actions-apply-role/terragrunt.hcl).
Verify both the successful
assumption and the effective denial of state writes. A green skipped job
cannot establish either. Keep the companion repository's identities intact.

If verification fails before trust removal, restore the previous environment
override or remove it if originally absent. After removal, repair the plan
role through review. Restoring shared write access requires separate review.

### Existing trust during transition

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

The `github-actions-apply-role` operator unit owns role trust and the
attachment to the SSM reader administration policy. The policy itself
belongs to `github-actions-role-policy`. Both stay outside workflow traversal
because an automation role must not widen its own trust or permissions.

The same operator policy grants `GetPolicy`, `GetPolicyVersion`, and
`ListPolicyTags` on only `homelab-oce-recovery-publisher-boundary`, so the
application-backup-storage plan can refresh its existing boundary. The module's
boundary test rejects broader actions or resources; this grant adds no IAM writes.
It also grants `GetRole`, `GetRolePolicy`, `ListRolePolicies`, and
`ListAttachedRolePolicies` on only `homelab-oce-recovery-publisher` for the
[pinned provider's role refresh](https://github.com/hashicorp/terraform-provider-aws/blob/v6.56.0/internal/service/iam/role.go#L278-L325).
These reads grant no role assumption, pass-role, or role mutation.

Use the [role state handoff and trust gate](operator-infrastructure.md#role-state-handoff)
for the shared role. For managed policy and boundary changes, validate the
separate policy unit and use a full plan with an administrator session.

```sh
aws sso login --profile <administrator-profile>
cd IaC/homelab/us-west-2/operator/github-actions-role-policy
terragrunt --log-disable init -backend=false -no-color
terragrunt --log-disable run --no-auto-init -- validate -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable init -reconfigure -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable state list
```

Confirm expected state ownership first. Do not import the role into the
policy unit. Hold apply on any scanner failure. Save the plan privately,
run the [saved plan checks](terragrunt-pipelines.md#saved-plan-policy),
and apply only approved plan bytes.

```sh
umask 077
plan_dir="$(mktemp -d "${TMPDIR:-/tmp}/homelab-operator.XXXXXX")"
trap 'rm -rf -- "$plan_dir"' EXIT
AWS_PROFILE=<administrator-profile> terragrunt --log-disable plan \
  -out="$plan_dir/plan.out" -no-color
AWS_PROFILE=<administrator-profile> terragrunt --log-disable show -no-color "$plan_dir/plan.out"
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

Run local validation through the Nix development shell:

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
[migration outcome](../runbooks/fleet-free-entra.md#owner-address-migration-alias-release-blocked).
