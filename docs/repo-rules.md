# Repo CI/CD Rules

## 1. No static credentials
- **AWS** – Only GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static keys.
- **Entra** – Only OIDC; no client secrets.
- **Tailscale** – Only OIDC; no static keys.

## 2. Workflow file layout
- **Reusable templates** live in `.github/workflows/templates/`.
- Each logical area (validation, plan, deploy, release, Harbor, app image, maintenance) has **one top‑level workflow file** that calls reusable templates via `workflow_call`.
- Templates live in `.github/workflows/templates/` and are **pinned to a full commit SHA**.
- No workflow files are created ad‑hoc; any new file must follow naming conventions and be documented in `docs/repo-rules.md`.

## 3. Permissions
- All jobs start with `permissions: { contents: read }`.
- Jobs that need write access opt in to `contents: write` or `id-token: write` **only where required**.
- No job may add new secrets or environment variables without a documented review.

## 4. Manual / bootstrap operations
- **Never** place manual or bootstrap steps in CICD workflows.
- Operators perform bootstrap, local Terragrunt runs, and manual apply steps on a trusted LAN machine or via approved manual `terraform apply` commands.
- All operational dispatches must be documented in `docs/repo-rules.md` with owner, purpose, and authorization requirements.

### Fleet first administrator

Only the authorized Fleet operator runs this on a new, empty installation
from a trusted workstation at reviewed `main`. Confirm the Kubernetes context
and database identity first. Restore the original database and server key
during recovery. Never initialize a replacement database to work around a
failed restore. The public setup routes stay blocked.

From the repository root, run these commands in order and stop on any error.
The Job uses the private Fleet Service and a mounted generated credential.
Do not replace a pre-existing Job or ConfigMap. Inspect it first.

```sh
kubectl config current-context
kubectl -n fleet rollout status deployment/fleet --timeout=180s
kubectl -n fleet wait --for=condition=Ready externalsecret/fleet-admin --timeout=120s
kubectl -n fleet create configmap fleet-bootstrap \
  --from-file=clusters/homelab/apps/fleet/bootstrap.py --dry-run=client -o json |
  jq '.immutable = true' | kubectl -n fleet create -f -
kubectl -n fleet create -f clusters/homelab/apps/fleet/bootstrap-job.yaml
kubectl -n fleet wait --for=condition=complete job/fleet-bootstrap --timeout=660s
kubectl -n fleet logs job/fleet-bootstrap
```

Require successful administrator authentication and session revocation or
confirmation Fleet was already initialized. On failure, check the Job events,
service readiness and Secret synchronization before retrying. Preserve
accounts. After verification remove only the resources created above.

```sh
kubectl -n fleet delete job fleet-bootstrap --ignore-not-found --wait
kubectl -n fleet delete configmap fleet-bootstrap --ignore-not-found
```

Both the normal PostSync backup and nightly Fleet backup require the
[batch memory label](../openwiki/architecture/cluster-topology.md#workload-scheduling).
Verify eligible nodes before sync. If scheduling fails, restore the verified
label or revert both selectors together. Keep account setup manual.

## 5. Plan artifacts
- **Encrypted plan.out** files are stored as **private GitHub Actions artifacts** (not in PRs) using `opentofu` encryption with the custom AWS KMS key.
- Artifacts are **never** committed to the repository; they exist only for the lifetime of the workflow run.

## 6. Policy enforcement
- **Checkov** validates Terraform/Terragrunt HCL for security and best‑practice compliance.
- **Super‑Linter** validates YAML, Markdown, Dockerfiles, and other supported file types.
- **Conftest** (rego) policies remain for plan/apply validation but must be reviewed and approved.
- No custom rego policies are added without explicit review and documentation.

## 7. Documentation
- All workflow files must include a top‑level header with:
  - `name:`
  - `on:` (triggers)
  - `permissions:`
  - `inputs:` (if `workflow_dispatch`)
  - `description:` (short purpose)
- The header must be documented in `docs/repo-rules.md` and referenced in the `AGENTS.md` file.

## 8. CI checks
- `scripts/ci/static-checks.sh` runs **Super‑Linter** on all changed files.
- `scripts/ci/offline-checks.sh` runs **Checkov** on all Terragrunt/Tofu files.
- `scripts/ci/conftest-policies.sh` runs **Conftest** on plan/apply files.
- All CI jobs run in the **`homelab-plan`** or **`homelab-production`** environments as appropriate, using OIDC‑derived credentials.

## 9. No dispatch‑only jobs
- All `workflow_dispatch` triggers are **removed** from the repository.
- Any operation that previously used a dispatch must be performed locally or via a PR that targets `main`.

## 10. Review & approval
- All changes to workflows, templates, or policy files must be reviewed by at least one other authorized operator before merging.
- The `Terragrunt Gate` (ruleset `14700233`) must pass before any `Terragrunt Apply` job can succeed.

### Cilium route preflight

The [AgentBox maintenance hold](../clusters/homelab/platform/cilium/README.md#protect-agentbox-during-overlay-migration)
is a local operator action. Install and verify it before any change that
disables pilot policy. Retain it through coexistence and rollback until an
enforcing network is qualified. Keep it outside CI and preserve both claims.

The protected initial check requires an absent Cilium DaemonSet. Once the
acer pilot is installed, keep that check intact and inspect the live routes
locally from reviewed main with authenticated Kubernetes and Talos clients.

```bash
nix develop --command python3 -I scripts/cilium-route-preflight.py \
  --pool 10.245.0.0/16 --inspect-acer-pilot
```

Expect four inventories and exactly one overlapping address. The local
check verifies the sole acer agent, absence of migration selectors and
CiliumNodeConfigs, and the current Node UID owning the pilot CiliumNode.
The kernel's local host route on `cilium_host` must match that node's
internal Cilium address and assigned /24. A second overlap anywhere, a
missing route or different ownership stops the inspection. Preserve route
snapshots privately if diagnosing a mismatch.

For a protected check of the installed pilot, include both
`[cilium-preflight]` and `[acer-pilot]` in the reviewed squash subject.
The existing production job reads the push event for that SHA. It requires
the installed agent, manual Argo sync, healthy current-main comparison,
the pilot values in order and native routing with policy always enabled.
The same temporary reader and authenticated control-plane endpoint cover
all four Talos nodes. Expect phase `pilot-route-check`, exit zero,
`verified: true` and detail `verified-scoped-acer-pilot` in the private
receipt. A mismatch stops the check. Diagnose locally before retrying.
Never use the initial mode to qualify an installed pilot or vice versa.

The local result cannot replace the protected receipt. Neither check alone
qualifies the overlay. Verify LAN and tailnet routing, UDP 8473, workspace
recovery, policy holds and a reversible node change before proceeding.

For either mode, the operator requests a preflight on a reviewed Cilium
merge as described in the [migration runbook](../clusters/homelab/platform/cilium/README.md#protected-route-preflight).
After merging, from the clean merged revision on the trusted LAN, issue the
one-hour `os:reader` certificate before the production job starts. The
helper verifies route access and publishes only the new client. Keep one
operator responsible for the secret throughout the run.

Only the Tailscale join step receives the existing `TS_OIDC_CLIENT_ID`
as a step-local variable. The CLI uses GitHub OIDC for the apply audience
and requests an ephemeral node with subnet routes disabled.

```bash
nix develop --command bash scripts/platform-maintenance-credentials.sh \
  cilium-route-reader --operator-talosconfig "$HOME/.talos/config"
```

After success, failure or cancellation, remove the temporary environment
secret and confirm its name is absent. For a retry, verify the run still
targets current `main`. Publish the fresh reader before retrying the failed
jobs. Once `main` advances, request a new checked revision through another
reviewed Cilium merge with the marker in its squash commit.

```bash
gh secret delete CILIUM_TALOSCONFIG_B64 --repo Stuhlmuller/homelab --env homelab-production
gh secret list --repo Stuhlmuller/homelab --env homelab-production --json name |
  jq -e 'all(.[]; .name != "CILIUM_TALOSCONFIG_B64")'
```

---
*Last updated: 2026‑12‑06*

## Harbor Valkey recovery

Before replacing the Harbor Redis Pod, use the reviewed Valkey image from
[Harbor values](../clusters/homelab/apps/harbor/values.yaml). Confirm the
`harbor-proxy-dockerhub-pull` ExternalSecret is Ready, the `harbor-valkey`
ServiceAccount references only that pull Secret, and the retained Redis PVC
is Bound. Wait for outstanding scan jobs to drain and a successful snapshot
with no background save in progress. Keep the original PVC.

Warm each eligible node manually while Harbor is healthy. Run one disposable
Pod at a time with the exact Harbor image, `imagePullPolicy: Always`, a node
selector for that hostname, no volumes, no API token, denied network access
and only `/usr/bin/valkey-server --version`. Confirm the pull event and match
the runtime image ID to the chart digest. Delete the Pod before moving on.
Check the cached Harbor reference with `talosctl -n NODE image list`.

For a cold bootstrap or disaster with no reachable Harbor and no cached
copy, an operator may manually pre-pull the same verified upstream digest
on one recovery node using `talosctl -n NODE image pull` and temporarily use
that local image for Redis with `IfNotPresent`. Keep the recovery reference
and rollback evidence outside Git. Restore the declared Harbor image as
soon as the registry serves verified pulls. Confirm the PVC identity,
successful snapshot, registry health and scan queue before resuming work.
Never add this recovery exception to a pipeline or a default mirror.

## Harbor first project and reader

The regular PostSync Job pulls Python through the private Docker Hub proxy.
On a new database or after loss of the project or reader, an empty node
cannot run that Job. Use this manual procedure once, only for bootstrap or
disaster recovery. Never run it from CI or add an upstream mirror fallback.

- Work from reviewed main. Verify the Kubernetes and Talos targets and
   hold automated Harbor sync. Start the core services using the manual
   [cold-start path](harbor-image-mirroring.md) and Valkey procedure above.
   Use selective sync for prerequisites so no PostSync hooks run. Require
   a healthy Harbor API, the reviewed `harbor-bootstrap` ServiceAccount and
   ConfigMap, `harbor-chainguard-replication` ConfigMap and Ready ExternalSecrets
   for `harbor-secrets` and the proxy reader. These password parameters are
   seeded independently of robot creation. Preserve any existing database
   and verify its recovery point first. Ensure no other reconciler Job is
   active. Do not interrupt a running writer.
- Choose one healthy node with registry access for manual recovery. In Bash,
   replace the hostname below. Build an in-memory copy of the reviewed Job,
   preserving the script, tokenless identity, network labels and secret
   mounts. Remove the Argo hook annotations. Use the identical upstream
   digest from the node cache with pulls disabled. Stop on any failed check.

```bash
set -euo pipefail
node=REPLACE_WITH_READY_HOSTNAME
kubectl wait --for=condition=Ready "node/$node" --timeout=30s
job=$(kubectl kustomize clusters/homelab/apps/harbor |
  yq ea -o=json '[.]' - |
  jq -ce --arg node "$node" '
    map(select(.kind == "Job" and .metadata.name == "harbor-bootstrap")) |
    select(length == 1) | .[0] |
    select(.metadata.namespace == "harbor") |
    del(.metadata.annotations) |
    .metadata.name = "harbor-initial-projects" |
    .spec.template.spec |= (
      select(.serviceAccountName == "harbor-bootstrap" and
             .automountServiceAccountToken == false and
             (.containers | length) == 1 and
             .containers[0].name == "bootstrap") |
      .nodeSelector["kubernetes.io/hostname"] = $node |
      .containers[0] |= (
        .image |= (split("@") | select(length == 2 and
          (.[0] | startswith("harbor.stinkyboi.com/proxy-dockerhub/" +
            "library/python:")) and
          (.[1] | test("^sha256:[0-9a-f]{64}$"))) |
          "docker.io/library/python@" + .[1]) |
        .imagePullPolicy = "Never"
      )
    ) |
    select(.spec.template.spec.containers[0].image != null)')
image=$(jq -er '.spec.template.spec.containers[0].image' <<<"$job")
jq -e --arg image "$image" '
  any(.images[].source; startswith("docker.io/library/python:") and
    endswith("@" + ($image | split("@")[1])))' scripts/config/harbor-images.json
kubectl -n harbor create --dry-run=server -o json -f - <<<"$job" |
  jq -e --arg image "$image" '
    .spec.template.spec.containers[0] |
    .image == $image and .imagePullPolicy == "Never"'
```

- Confirm the digest against the reviewed image inventory. In the same
   shell, pre-pull it on that node only and check the exact CRI reference.
   Run the one-off Job to reconcile the projects and scoped robot accounts.

```bash
address=$(kubectl get node "$node" -o json |
  jq -er '[.status.addresses[] | select(.type=="InternalIP") | .address] |
    select(length==1) | first')
talosctl -n "$address" image pull "$image"
talosctl -n "$address" image list |
  awk -v ref="$image" 'BEGIN {split(ref,a,"@")}
    $2==ref && $3==a[2] {ok=1} END {exit !ok}'
kubectl -n harbor create -f - <<<"$job"
kubectl -n harbor wait --for=condition=complete --timeout=11m job/harbor-initial-projects
kubectl -n harbor delete job harbor-initial-projects --ignore-not-found --wait=true
```

- If the Job fails, keep sync on hold. Check admission, image identity,
   mounted prerequisites and sanitized Job status. Preserve private
   evidence. After the Job terminates, remove only that recovery Job before
   retrying. Do not delete projects or reset the database to retry.
- Verify authenticated pulls of the declared Python and PostgreSQL images
   through Harbor using the scoped robot. Warm the Valkey digest. Restore
   normal Argo sync and confirm both PostSync hooks succeed at the reviewed
   revision. Verify scheduled backups, scan coverage and registry health.
   No manual Job, alternate registry setting or recovery pin should remain.
