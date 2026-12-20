---
type: runbook
title: "Repo CI/CD Rules"
description: "Repo CI/CD Rules for the homelab."
tags: [homelab, guides]
---

# Repo CI/CD Rules

## 1. No static credentials
- **AWS** – Only GitHub OIDC role `AWS_ROLE_TO_ASSUME_HOMELAB`; no static keys.
- **Entra** – Only OIDC; no client secrets.
- **Tailscale** – Only OIDC; no static keys.

## 2. Workflow file layout
- **Reusable templates** live in `.github/workflows/templates/`.
- Each logical area (validation, plan, deploy, release, Harbor, app image, maintenance) has **one top‑level workflow file** that calls reusable templates via `workflow_call`.
- Templates live in `.github/workflows/templates/` and are **pinned to a full commit SHA**.
- No workflow files are created ad‑hoc; any new file must follow naming conventions and be documented in `openwiki/guides/repo-rules.md`.

## 3. Permissions
- All jobs start with `permissions: { contents: read }`.
- Jobs that need write access opt in to `contents: write` or `id-token: write` **only where required**.
- No job may add new secrets or environment variables without a documented review.

## 4. Manual / bootstrap operations
- **Never** place manual or bootstrap steps in CICD workflows.
- Operators perform bootstrap, local Terragrunt runs, and manual apply steps on a trusted LAN machine or via approved manual `terraform apply` commands.
- All operational dispatches must be documented in `openwiki/guides/repo-rules.md` with owner, purpose, and authorization requirements.
- Storage operators run the [dedicated QNAP rehearsal](storage-nfs.md#cross-node-rehearsal-on-the-dedicated-export) locally after authorizing the export. Keep the test mounts outside GitOps and CI.

### Descheduler enrollment maintenance

During authorized rolling maintenance the LAN operator may temporarily
suspend balancing for enrollment or storage changes. Follow the
[hold and recovery procedure](../runbooks/descheduler.md#temporary-enrollment-hold).
Preserve the reviewed Helm override and recheck capacity before restoring
the original schedule. Keep temporary patches and receipts outside CI/CD.

### Protect existing local workspace volumes

The storage operator can protect individual bound volumes during authorized
maintenance. Keep both AgentBox pilot claims and the two inactive Cordium
local claims under the [migration hold](https://github.com/Stuhlmuller/homelab/issues/2467).
Their StorageClasses still default to `Delete` for new volumes.

On the trusted LAN host, verify the cluster and owner handoff first. Work on
one stopped workspace at a time. Compare the claim UID, PV UID and node
against the private inventory. Require both objects to be Bound, with no
deletion in progress and no Pod referencing the claim. A same-name claim
with a different UID belongs to a different binding.

```sh
kubectl -n "$namespace" get pvc "$claim" -o json |
  jq '{uid:.metadata.uid, volume:.spec.volumeName, phase:.status.phase}'
kubectl get pv "$volume" -o json |
  jq '{uid:.metadata.uid, claim:.spec.claimRef, phase:.status.phase,
       policy:.spec.persistentVolumeReclaimPolicy}'
```

For each verified existing local volume still set to `Delete`, preview a
[Kubernetes reclaim policy change](https://kubernetes.io/docs/tasks/administer-cluster/change-pv-reclaim-policy/)
with `kubectl patch pv --type=json --dry-run=server`. Test the private PV UID,
resource version, claim UID and current policy in the patch before replacing
only `/spec/persistentVolumeReclaimPolicy` with `Retain`. Repeat the same
conditional patch without dry-run and verify the binding and all other spec
fields are identical. Stop on a mismatch. Keep receipts private.

Leave retention in place during rollback and after resumption. Never delete
these claims as part of migration or recovery. Retention cannot protect
against disk loss. Keep independent backups and require a separate approved
data disposition before any cleanup.

### Prometheus local directory preparation

Prepare the [dedicated TSDB leaf](storage-nfs.md#prometheus-local-storage-exception)
manually on `acer` after verifying the same XFS device from Talos and the
kubelet. Keep this operation outside CI. Expose only the empty leaf to the
test Pod, never its parent. Leave the live claim unchanged until the target
passes the remount checks and the offline backup passes isolated replay.

### Argo CD Dex recovery

During initial bootstrap or disaster recovery, use authenticated direct
Kubernetes access. If Harbor is unavailable, restore it first when possible.
If Dex must start before Harbor, use an operator-local Helm values override
for only `dex.image.repository` and `dex.initImage.repository` with the chart
defaults `ghcr.io/dexidp/dex` and `quay.io/argoproj/argocd`. Verify the resolved
digests against the catalog and keep the current chart, tags and identity
settings. Preview the release diff and stop on unrelated changes. Never add
the fallback to a workflow or leave a node registry fallback enabled.

Once Harbor recovers, check both mirrored pulls on each eligible node.
Remove the local override and reconcile the reviewed bootstrap release.
Check the Dex rollout, both image IDs, issuer discovery and sign-in. Retain
working operator access until these checks pass.

### Argo CD Redis recovery

Redis uses the chart tag and a dedicated ServiceAccount without an API
token. Its pre-upgrade secret initialization Job has a separate identity
and needs API access. Verify the Redis and Job image digests and caches
on every eligible node before replacing the singleton. Keep direct
LAN access. Do not roll other Argo CD components during this change.

During manual bootstrap or disaster recovery only, restore Harbor first
when possible. If no worker has the image and GitOps needs Redis to restore
Harbor, use a local Helm override only for the missing images. The chart
defaults are `ecr-public.aws.com/docker/library/redis` for
`redis.image.repository` and `quay.io/argoproj/argocd` for
`redisSecretInit.image.repository`. Keep the approved digests, identities
and chart. Stop on any unrelated release
change. Never enable node fallback or run bootstrap in CI.

Once Harbor is healthy, verify the mirror digest and pulls. Remove the
temporary override and reconcile the reviewed release. Check Redis readiness,
Argo CD health, sign-in and a fresh comparison against main.

### Argo CD notifications recovery

The notifications controller uses the same Harbor mirror as the Dex
init container. Change only `notifications.image.repository` for this
handoff. Check the resolved digest against the running controller, the
eligible node caches and a Harbor pull before upgrading the release.
Keep the shared release version unchanged. Verify the new controller
is Ready, its image ID matches and its reconciliation loop resumes.
Keep every other Argo CD controller on its previous Pod identity.

Notifications can wait for Harbor during manual recovery. Restore the
registry and confirm the mirror digest before restarting the controller.
Do not restore direct upstream access or enable a node fallback. If the
controller fails, preserve diagnostics and roll back the repository
selection through review after checking the previous image is cached.

### Argo CD ApplicationSet recovery

Use the same verified Argo CD mirror for `applicationSet.image.repository`.
Record the current ApplicationSet generations, conditions and generated
Application identities before a change. Keep the release version, generators,
templates, pruning policy and other controllers unchanged. Check the digest
and cached copies on eligible nodes before starting the rollout. Leader
election is disabled for this single replica. Use `Recreate` to stop the
old controller first. Verify one Ready controller, a fresh reconciliation
and unchanged generated Application identities afterward. If reconciliation fails, pause further upgrades. Restore the
registry, check the previous digest and revert only this repository change
through a reviewed update. Never recreate an ApplicationSet to force a retry.

### Argo CD repository server recovery

`repoServer.image.repository` selects the same Harbor mirror for `copyutil`
and `repo-server`. Before changing it, confirm a full pull, the same digest
in both slots and a cached copy on every eligible node. Preserve the release
tag. Check that no Argo operation is running. After the rollout, verify
the init container completed, the repository server is Ready and both image
IDs match. Force a hard refresh of an already healthy Git-backed Application
and check the comparison finished at the expected revision without errors.

If the server cannot start, stop further GitOps changes. Restore Harbor
independently and check the cached images before retrying. The bootstrap
Helm release can be reconciled by the operator without the repository server.
Revert only the reviewed repository override if rollback is necessary.

### Argo CD API server recovery

`server.image.repository` changes the API and UI server independently of
the application controllers. Before a rollout, compare the current image ID
against a verified Harbor pull on each eligible node. Keep direct Kubernetes
and Helm access. Record the Service endpoints, Deployment identity, release
revision and peer Pod identities. Check that no sync is running.

After the rollout check the new Pod digest and Ready endpoint. Verify private
HTTPS, `/healthz`, Dex discovery and the sign-in redirect to the advertised
authorization endpoint. Verify the peer Pods and release values. If the
server cannot start, restore Harbor first. Reconcile the reviewed bootstrap
release locally. Revert only the server override through review if needed.

### Argo CD application controller recovery

`controller.image.repository` selects the Harbor mirror for both StatefulSet
ordinals. Verify an independent recovery copy and a matching Harbor digest
on each eligible node before the change. Check the rendered StatefulSet
and live `podManagementPolicy`, update strategy and partition. Require
`OrderedReady`, `RollingUpdate` and partition zero. Preserve the replica
count and placement. Keep direct Kubernetes and Helm access.

Wait for outstanding syncs to finish and record peer identities, Application
health and existing holds. Watch ordinal 1 become Ready on the new revision
before ordinal 0 is replaced. Confirm both image IDs, rollout revision,
metrics endpoints, Application comparisons at main and unchanged holds.
If a replacement stalls, recover registry access and reconcile the release
from reviewed main. For a bad template revert the override through review,
then replace only the stalled ordinal once the old template is restored.
Verify its recovery before touching the other ordinal.

### QNAP provisioner bootstrap and disaster recovery

The [child Application](../../clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml)
pulls the provisioner through Harbor. Existing NFS mounts use the NAS directly.
Before replacement, require no pending claim, provisioning, deletion or backup
operations. Save the PV and PVC identities, bindings and reclaim policies
privately. Check the QNAP export and an authenticated pull of the exact image
on the destination. Keep the existing single-replica `Recreate` strategy.

If Harbor needs a new claim before it can serve that image, recover manually
from a verified independent cache or trusted bootstrap route. Use the same
chart and digest. Hold automated sync on the parent and child before a
temporary override. For an existing Deployment, dry-run then change only the
provisioner container image repository back to `registry.k8s.io/sig-storage/nfs-subdir-external-provisioner`.
For a first install use that repository override on the reviewed chart render.
Keep the tag and digest, provisioner identity, export, mount options and
retention unchanged. Never delete or reinitialize an existing claim.

After Harbor recovers, restore the exact Git image on the single Deployment,
verify readiness, mounted data, bindings and the next scheduled QNAP canary.
Resume child then parent reconciliation and verify both Applications. Stop on
binding drift or failed data checks. Keep this procedure outside CI/CD.

### External Secrets bootstrap and disaster recovery

All three ESO components (reconciler, certificate controller and validating
webhook) normally pull their pinned image through Harbor. Without admission
and the reconciler, ESO cannot create Harbor's required Secrets. An
authorized operator breaks this bootstrap
cycle locally with the **same chart archive and current image tag/digest**,
overriding only `image.repository`, `certController.image.repository` and
`webhook.image.repository` in the recovery render.
This is a manual maintenance path, never a pipeline or automatic fallback.

Use reviewed current `main`, the Nix toolchain and authenticated direct LAN
access. Verify target identity, capacity and absence of concurrent maintenance.
The target node must already have a trusted upstream route independent of Harbor,
or a verified, compatible [offline image cache](harbor-image-mirroring.md#independent-talos-boot-qualification).
For offline recovery, qualify the requested GHCR recovery reference in that
independent cache before using the upstream render. A warm Harbor cache alone
does not prove that recovery reference is available.
An explicit Harbor image is not redirected by the Talos mirror rollback patch.
Do not disable TLS, signature/admission checks, webhook validation or protections.
Stop if independent image transport is unavailable.

Prepare outside Git. Run these Bash commands from the repository root; for
offline operation, replace only `helm pull` with copying the trusted archive
to `$chart`, retaining the checksum check:

```bash
set -euo pipefail
umask 077
scratch="$(mktemp -d)"
chart="$scratch/external-secrets-2.0.1.tgz"
helm pull external-secrets --repo https://charts.external-secrets.io \
  --version 2.0.1 --destination "$scratch"
expected="$(jq -er '.charts[] | select(.chart == "external-secrets" and .version == "2.0.1") | .sha256' scripts/config/harbor-helm-charts.json)"
printf '%s  %s\n' "$expected" "$chart" | sha256sum --check --status
values=clusters/homelab/apps/external-secrets/values.yaml
upstream=ghcr.io/external-secrets/external-secrets
tag="$(yq -er '.image.tag' "$values")"
test "$tag" = "$(yq -er '.certController.image.tag' "$values")"
test "$tag" = "$(yq -er '.webhook.image.tag' "$values")"
mirror_image="$(yq -er '.image.repository' "$values"):$tag"
test "$mirror_image" = "$(yq -er '.certController.image.repository' "$values"):$tag"
test "$mirror_image" = "$(yq -er '.webhook.image.repository' "$values"):$tag"
upstream_image="$upstream:$tag"
jq -e --arg source "$upstream_image" 'any(.images[]; .source == $source)' scripts/config/harbor-images.json >/dev/null
helm template external-secrets "$chart" --namespace external-secrets \
  --kube-version 1.34.11 --include-crds -f "$values" \
  --set-string "image.repository=$upstream" \
  --set-string "certController.image.repository=$upstream" \
  --set-string "webhook.image.repository=$upstream" >"$scratch/upstream.yaml"
test -s "$scratch/upstream.yaml"
if grep -Fq 'harbor.stinkyboi.com/' "$scratch/upstream.yaml"; then exit 1; fi
helm template external-secrets "$chart" --namespace external-secrets \
  --kube-version 1.34.11 --include-crds -f "$values" >"$scratch/normal.yaml"
```

Inspect both full renders: the only differences must be the three component
image repositories, retaining the current main tag/digest read into `$tag`.
The catalog check retains upstream provenance even though normal values now
use Harbor; never substitute another tag or downgrade for recovery.
The upstream render must contain no Harbor image reference. Keep both renders
and recovery evidence private. Do not change the committed normal values.

Map the supported component names before either installation or recovery:

```bash
# Map supported ESO components; reject misspelled targets.
component_target() {
  case "$1" in
    reconciler) deployment=external-secrets; container=external-secrets ;;
    cert-controller|webhook) deployment="external-secrets-$1"; container="$1" ;;
    *) printf 'Unsupported ESO component\n' >&2; return 1 ;;
  esac
}
```

For the **Argo hold**, if `argocd/external-secrets` exists, save its spec and stop on
an active operation. Pause only automated sync with UID/resource-version
preconditions. Review and server-dry-run the patch before applying it; recheck
the hold before and after each mutation. Coordinate registration applies so
they cannot restore automation during recovery. If the Application is absent,
defer its registration until normal Harbor pulls work.

```bash
kubectl -n argocd get application external-secrets -o json >"$scratch/app.json"
jq -e '.operation == null and (.status.operationState.phase // "") != "Running" and .spec.syncPolicy.automated.enabled == true' "$scratch/app.json" >/dev/null
jq '[{"op":"test","path":"/metadata/uid","value":.metadata.uid},
     {"op":"test","path":"/metadata/resourceVersion","value":.metadata.resourceVersion},
     {"op":"replace","path":"/spec/syncPolicy/automated/enabled","value":false}]' \
  "$scratch/app.json" >"$scratch/hold.json"
kubectl -n argocd patch application external-secrets --type=json --patch-file="$scratch/hold.json" --dry-run=server
kubectl -n argocd patch application external-secrets --type=json --patch-file="$scratch/hold.json"
```

If already held, preserve the original hold and its owner; do not later enable
automation on their behalf. Keep any existing sync options and overrides.

**First installation** requires ESO to be absent. Create the namespace and apply
the full upstream render, retaining CRDs and webhook validation. This creates
Kubernetes resources directly, not a separate Helm-managed release:

```bash
kubectl create namespace external-secrets --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side --dry-run=server -f "$scratch/upstream.yaml"
kubectl apply --server-side -f "$scratch/upstream.yaml"
recovery_components=(cert-controller webhook reconciler)
for component in "${recovery_components[@]}"; do
  component_target "$component"
  kubectl -n external-secrets get deployment "$deployment" -o json >"$scratch/$component.before.json"
done
```

On an **existing cluster**, preserve the chart and healthy components.
Verify each failed component is blocked on its declared Harbor image. Select
only those components; keep healthy ones untouched. The example below recovers
only the webhook. If all failed, select `(cert-controller webhook reconciler)`
and finish each rollout in that order. Use `(reconciler)` for an isolated main
controller failure; it maps to Deployment/container `external-secrets`.
Preserve the saved component list and UIDs for return to normal operation. Patch only the selected container images:

```bash
# Recover selected failed components, one at a time.
recovery_components=(webhook)
for component in "${recovery_components[@]}"; do
  component_target "$component"
  kubectl -n external-secrets get deployment "$deployment" -o json >"$scratch/$component.before.json"
  jq -e --arg container "$container" --arg image "$mirror_image" '
    (.status.availableReplicas // 0) == 0 and
    (.spec.template.spec.containers | length == 1 and .[0].name == $container and .[0].image == $image)
  ' "$scratch/$component.before.json" >/dev/null
  jq --arg image "$upstream_image" '[
  {"op":"test","path":"/metadata/uid","value":.metadata.uid},
  {"op":"test","path":"/metadata/resourceVersion","value":.metadata.resourceVersion},
  {"op":"test","path":"/spec/template/spec/containers/0/image","value":.spec.template.spec.containers[0].image},
  {"op":"replace","path":"/spec/template/spec/containers/0/image","value":$image}]' \
    "$scratch/$component.before.json" >"$scratch/$component.recover.json"
  kubectl -n external-secrets patch deployment "$deployment" --type=json --patch-file="$scratch/$component.recover.json" --dry-run=server
  kubectl -n external-secrets patch deployment "$deployment" --type=json --patch-file="$scratch/$component.recover.json"
  kubectl -n external-secrets rollout status "deployment/$deployment" --timeout=180s
done
```

Require successful rollout of `external-secrets-cert-controller`,
`external-secrets-webhook` and `external-secrets`, matching running image digests,
current webhook CA bundles, and successful server-side validation through both
ESO webhooks. Continue the existing credential-materialization and Harbor
bootstrap procedure; retain all Secrets, CRDs and bindings. Require
`ClusterSecretStore/aws-ssm` Ready and `harbor/harbor-secrets` Ready without
printing Secret contents. For reconciler replacement, follow the leader and
refresh checks below. Stop on drift or degradation; retain the Argo hold.

**Restore normal operation** after Harbor health and a complete authenticated
pull of the exact mirror digest pass on each destination. Restore only the
saved selected component images, including all three after first installation.
Keep one Ready admission backend throughout webhook replacement, reserve room
for the surge and verify the saved UIDs and current upstream images.

```bash
# Restore the selected components, one at a time.
for component in "${recovery_components[@]}"; do
  component_target "$component"
  kubectl -n external-secrets get deployment "$deployment" -o json >"$scratch/$component.restore.json"
  jq -e --slurpfile old "$scratch/$component.before.json" --arg container "$container" --arg before "$upstream_image" \
    '.metadata.uid == $old[0].metadata.uid and (.spec.template.spec.containers | length == 1 and .[0].name == $container and .[0].image == $before)' "$scratch/$component.restore.json" >/dev/null
  jq --arg image "$mirror_image" '[
  {"op":"test","path":"/metadata/uid","value":.metadata.uid},
  {"op":"test","path":"/metadata/resourceVersion","value":.metadata.resourceVersion},
  {"op":"test","path":"/spec/template/spec/containers/0/image","value":.spec.template.spec.containers[0].image},
  {"op":"replace","path":"/spec/template/spec/containers/0/image","value":$image}]' \
    "$scratch/$component.restore.json" >"$scratch/$component.restore-image.json"
  kubectl -n external-secrets patch deployment "$deployment" --type=json --patch-file="$scratch/$component.restore-image.json" --dry-run=server
  kubectl -n external-secrets patch deployment "$deployment" --type=json --patch-file="$scratch/$component.restore-image.json"
  kubectl -n external-secrets rollout status "deployment/$deployment" --timeout=180s
done
kubectl -n external-secrets rollout status deployment/external-secrets-cert-controller --timeout=180s
kubectl -n external-secrets rollout status deployment/external-secrets-webhook --timeout=180s
kubectl -n external-secrets rollout status deployment/external-secrets --timeout=180s
kubectl apply --dry-run=server -f clusters/homelab/apps/external-secrets/cluster-secret-store.yaml
kubectl apply --dry-run=server -f clusters/homelab/apps/harbor/externalsecret.yaml
kubectl wait clustersecretstore/aws-ssm --for=condition=Ready --timeout=120s
kubectl -n harbor wait externalsecret/harbor-secrets --for=condition=Ready --timeout=120s
```

The reconciler remains one replica and uses native `Recreate`, stopping the
previous process before replacement. The previous configuration had leader
election disabled; a surge could otherwise overlap an unfenced old writer
with a new elected writer. Admission stays online in its separate unchanged
webhook Deployment. Existing Secrets stay intact, but refreshes pause during
replacement; stop if any dependent credential cannot tolerate that interval.
Native `leaderElect: true` uses the chart's existing namespaced election Role
and RoleBinding; no RBAC rules or service-account identity change.
Let the Deployment perform replacement. Kubernetes' [Recreate guarantee](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#recreate-deployment)
applies to upgrades; manually deleting a Pod can create a replacement while
the old Pod is still terminating. Do not delete or force-remove reconciler
Pods to advance this handoff; stop if the previous process cannot terminate.

Before replacing the reconciler, require both admission dry-runs above to
succeed and healthy certificate/webhook components. On an existing cluster,
record the UID and refresh time of a Ready periodic ExternalSecret such as
`automation/renovate` before replacement. Use the same object after rollout.
Harbor's `harbor-secrets` uses `OnChange`, so verify it stays Ready. Its
timestamp can remain unchanged. Do not edit a Secret to trigger this check.

```bash
kubectl -n external-secrets get pods -l app.kubernetes.io/name=external-secrets,app.kubernetes.io/instance=external-secrets -o wide
kubectl -n external-secrets get lease external-secrets-controller \
  -o jsonpath='{.spec.holderIdentity}{"\n"}{.spec.renewTime}{"\n"}'
kubectl -n automation get externalsecret renovate -o json | jq -e '
  select(.spec.refreshPolicy == "Periodic" and
         any(.status.conditions[]; .type == "Ready" and .status == "True"))
  | [.metadata.uid, .spec.refreshInterval, .status.refreshTime]'
```

Require the replacement Pod to hold the Lease and renew it. Require a
successful periodic refresh after that Pod takes leadership. On first install
verify the initial synchronization of the required Harbor references instead.
If the holder is stale or refresh fails, retain the hold and recover the selected
component
using the same current tag/digest. Do not delete the Lease, force two writers,
disable admission, or read Secret contents. Reverting image source or placement
retains `Recreate` and election; changes to that safety policy need their own
review and proof that every running reconciler participates in election.

For an Application paused here, restore only the automation flag after verifying
its saved UID, no operation and unchanged spec apart from the hold:

```bash
kubectl -n argocd get application external-secrets -o json >"$scratch/restore-app.json"
jq -e --slurpfile old "$scratch/app.json" '
  .metadata.uid == $old[0].metadata.uid and .operation == null and
  (.status.operationState.phase // "") != "Running" and
  .spec == ($old[0].spec | .syncPolicy.automated.enabled = false)' "$scratch/restore-app.json" >/dev/null
jq '[{"op":"test","path":"/metadata/uid","value":.metadata.uid},
     {"op":"test","path":"/metadata/resourceVersion","value":.metadata.resourceVersion},
     {"op":"replace","path":"/spec/syncPolicy/automated/enabled","value":true}]' \
  "$scratch/restore-app.json" >"$scratch/resume.json"
kubectl -n argocd patch application external-secrets --type=json --patch-file="$scratch/resume.json" --dry-run=server
kubectl -n argocd patch application external-secrets --type=json --patch-file="$scratch/resume.json"
```

Do not replay the saved Application object. Require Healthy/Synced at reviewed
`main`, all three normal Harbor component images, healthy webhooks and continuing
secret reconciliation. Otherwise keep the hold and record the exact blocker.
No CRD/Secret deletion or uninstallation is part of recovery.

The offline check runs the documented recovery and restore blocks against
local Kubernetes doubles, including isolated/all-component failures and
UID/resource-version drift:

```bash
nix develop --command python3 -I scripts/ci/external-secrets-recovery-test.py
```

### Harbor chart recovery

The running Application pulls its own chart through Harbor. Before
fencing it, save a verified chart and both live Core parameters outside
Git, off the cluster and independent of the NAS. Use an authenticated
operator Helm client and a new private recovery directory. Rerun after
chart or Core changes. Keep this manual procedure outside CI.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$(git ls-remote origin refs/heads/main | cut -f1)"
test -z "$(git status --porcelain)"
mkdir -m 700 "$recovery_dir"
catalog=scripts/config/harbor-helm-charts.json
version=$(jq -er '[.charts[] | select(.chart=="harbor")] | select(length==1) | .[0].version' "$catalog")
package="$recovery_dir/harbor-$version.tgz"
helm pull "oci://$(jq -er .destination "$catalog")/harbor" --version "$version" --destination "$recovery_dir"
chmod 600 "$package"
kubectl -n argocd get application harbor -o json |
  jq -e '.spec.sources[0].helm.parameters' > "$recovery_dir/core.json"
git rev-parse HEAD > "$recovery_dir/revision"
```

Before stopping any writer, rehearse this offline render. To reproduce
the normal Deployment templates without contacting a registry,
use the saved clean revision. Recheck the package against the catalog in
that checkout and validate the native overrides before rendering.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$(cat "$recovery_dir/revision")"
test -z "$(git status --porcelain)"
catalog=scripts/config/harbor-helm-charts.json
version=$(jq -er '[.charts[] | select(.chart=="harbor")] | select(length==1) | .[0].version' "$catalog")
package="$recovery_dir/harbor-$version.tgz"
hash=$(jq -er '.charts[] | select(.chart=="harbor") | .sha256' "$catalog")
test "$(shasum -a 256 "$package" | cut -d" " -f1)" = "$hash"
python3 -IB - "$recovery_dir/core.json" <<'CHECK'
import json, runpy, sys
from pathlib import Path
runpy.run_path("scripts/harbor-full-sync.py")["stable_core_image"](json.loads(Path(sys.argv[1]).read_text()))
CHECK
jq '{core:{image:(map({key:(.name | split(".") | last), value}) | from_entries)}}' "$recovery_dir/core.json" |
  helm template harbor "$package" -n harbor -f clusters/homelab/apps/harbor/values.yaml -f - > "$recovery_dir/render.yaml"
```

Check the saved overrides against the last accepted Core image and live
Deployment before use. Stop on any mismatch. During database maintenance,
keep the [paired fence](harbor-image-mirroring.md#bootstrap-and-recovery)
until the database and blobs have passed recovery checks. After the fence
is removed from desired state, keep auto-sync held. Verify the completed
restore, database and Valkey, bound claims, exact cached images on eligible
nodes and absence of competing writers. If images are unavailable, use
the component-specific manual recovery instructions below.

When only replicas were fenced, compare each live Deployment template with
the saved render. Restore only the replica count of each matching Deployment
with `kubectl -n harbor scale deployment/<name> --current-replicas=0 --replicas=1`.
Start Registry and Core in dependency order, verify both and check the
registry authentication challenge. Restore Jobservice and exporter one at
a time. Never apply the whole render over live Secrets or storage. Refresh
Argo against the current unfenced main revision, verify the mirror pull,
Core override, health, backups and scan schedules before releasing the
hold. Stop and restore the fence if writers or storage differ.

### Harbor Core bootstrap and disaster recovery

Only an authorized Harbor recovery operator may use this path for first
bootstrap or a registry outage. Prefer the
[retained ECR digest and historical cold-pull verification](harbor-image-mirroring.md#verify-a-historical-ecr-cold-core-pull).
The ECR publication identity was bound to the protected GitHub workflow.
Reserve ECR recovery for its retained images and receipts.

If no retained ECR image is usable, prepare a fresh Core image on a dedicated,
trusted amd64 Linux workstation. Use an isolated Docker daemon so no other
build can change the candidate tag. Start in a clean checkout of current `main`
with the repository Nix toolchain and Docker. Set `reviewed_sha` to the exact
revision approved for recovery.
The build runs the source and registry compatibility fixture. Local recovery
runs the same pinned Grype audit and requires zero matches. Run the following
in Bash from the repository root and stop on any failure. Keep the resulting
directory private and outside the checkout.

```bash
set -euo pipefail
umask 077
test -z "$(git status --porcelain=v1 --untracked-files=all --ignore-submodules=none)"
test "$(git rev-parse HEAD)" = "$reviewed_sha"
test "$(git ls-remote https://github.com/Stuhlmuller/homelab.git refs/heads/main)" = \
  "$(printf '%s\trefs/heads/main' "$reviewed_sha")"
scratch="$(mktemp -d)"
python3 -I scripts/ci/harbor-core-source-test.py
bash builds/harbor-core/build.sh
bash builds/harbor-core/signer-test.sh
build_id="$(docker image inspect --format '{{.Id}}' homelab-harbor-core:build)"
nix develop --command bash builds/harbor-core/scan.sh --local-recovery --require-zero-matches
test "$(docker image inspect --format '{{.Id}}' homelab-harbor-core:build)" = "$build_id"
docker save --output "$scratch/core.tar" "$build_id"
config_digest="$(python3 -I - "$scratch/core.tar" "$build_id" <<'PYTHON'
from pathlib import Path
import runpy
import sys
checker = runpy.run_path("scripts/ci/harbor-core-scan-check.py")
print(checker["verify_archive_config"](Path(sys.argv[1]), sys.argv[2]))
PYTHON
)"
skopeo --override-os linux --override-arch amd64 copy \
  "docker-archive:$scratch/core.tar" "oci:$scratch/core:recovery"
skopeo inspect --raw "oci:$scratch/core:recovery" >"$scratch/manifest.json"
test "$(jq -er .config.digest "$scratch/manifest.json")" = "$config_digest"
digest="sha256:$(sha256sum "$scratch/manifest.json" | cut -d ' ' -f 1)"
test "$(git ls-remote https://github.com/Stuhlmuller/homelab.git refs/heads/main)" = \
  "$(printf '%s\trefs/heads/main' "$reviewed_sha")"
printf '%s %s %s\n' "$reviewed_sha" "$digest" "$config_digest"
```

Use the verified OCI image only for the authorized recovery. If seeding a
worker, use an independently reachable, existing private HTTPS recovery
registry approved for this image and already trusted by the target worker.
Use the existing scoped operator access. Do not reuse the ECR publisher role,
create registry credentials, or relax TLS, admission or signature policies.
If no such recovery endpoint is available, retain the verified archive and
coordinate the transport before changing cluster state.

Set `recovery_repository` to the approved registry's dedicated Core repository.
Require a complete readback and exact digest match before requesting a pull.
Keep the temporary image private and use the digest-qualified reference. Set
`talosconfig` to the authenticated operator config and verify the Talos
identity of the intended Ready, schedulable amd64 `worker` before continuing.

```bash
skopeo copy --preserve-digests "oci:$scratch/core:recovery" \
  "docker://$recovery_repository:homelab-$reviewed_sha"
skopeo copy --all --preserve-digests "docker://$recovery_repository@$digest" \
  "dir:$scratch/verified"
skopeo inspect --raw "dir:$scratch/verified" >"$scratch/readback.json"
cmp "$scratch/manifest.json" "$scratch/readback.json"
talosctl --talosconfig "$talosconfig" --nodes "$worker" version
talosctl --talosconfig "$talosconfig" --nodes "$worker" image pull \
  --namespace cri "$recovery_repository@$digest"
talosctl --talosconfig "$talosconfig" --nodes "$worker" image list --namespace cri
```

Require the Talos CRI image list to contain the exact manifest digest. Activate
it only under the separately authorized Harbor recovery procedure, verifying
the Core Pod image ID, Harbor health and a complete authenticated pull.
Record source revision, manifest and config digests, worker, and recovery
evidence privately. Restore the normal signed Harbor reference when the
registry recovers and remove the temporary copy after verification. The
local archive and readback establish integrity for the recovery operation.
Only the protected publisher issues a signed Harbor release receipt. See the
[Talos image commands](https://docs.siderolabs.com/talos/v1.14/reference/cli#talosctl-image).

#### First signed Core rollout

The Harbor operator performs this locally on first enrollment or after loss
of the Application overrides. Before creating the Application, reconcile
`platform-image-policy` and verify that `harbor-core-immutable-image`
rejects the bare Core tag on a server dry run. This rule covers the Core
Deployment in the Harbor namespace. During manual recovery use the
`harbor-core-bootstrap` identity and a digest-qualified recovery image.
Keep receipts, rollback manifests and image digests private. The bare `stable` selector in Git cannot authorize a rollout.

1. Verify the Kubernetes context, reviewed revision, latest successful
   database backup and tested restore. Check registry health, maintenance
   fences, available worker capacity and absence of active hooks. Save the
   running Core image, pull identity and Application spec privately. For a
   cold start, recover registry access first using the procedure above.
2. Before merging the selector change, hold automated sync on the live
   `argocd/harbor` Application. Check that no operation is running. Use a
   server dry run then a JSON patch testing UID, resource version and the
   previous enabled value. Change only `spec.syncPolicy.automated.enabled`
   to `false`. Recheck the hold after every reconciliation. On recreation
   start with the hold and updater pause declared before registration.
3. Review the Harbor registration plan from merged `main`. Apply only the
   validated Harbor unit if needed. Confirm the same Application UID, sync
   disabled and `ImageUpdater/harbor` paused with `ignoreTags: ["*"]`.
   Verify the [public key](#harbor-image-verification-key), reader readiness
   and [protected publication](harbor-image-mirroring.md#private-harbor-core-publication).
   Require a successful signed release of the reviewed Core sources. Match
   the decrypted receipt to its run, commit and repository. Verify a pull
   by digest on each eligible worker with the `harbor-core` account in turn.
4. Save this Bash block outside Git. Run it from the repository root with
   the verified publication commit as its only argument. Pipe the decrypted
   receipt to standard input as one line. Keep terminal output private.
   Stop on drift or an existing override. Preserve any existing verified
   pair during recovery.

```bash
set -euo pipefail
set +x
umask 077
repo=harbor.stinkyboi.com/homelab/homelab-harbor-core
publisher_sha=${1:?missing publication commit}
[[ "$publisher_sha" =~ ^[0-9a-f]{40}$ ]]
read -r reference || test -n "${reference:-}"
digest=${reference##*@}
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
test "$reference" = "$repo:homelab-$publisher_sha@$digest"
app=(kubectl -n argocd)
"${app[@]}" get imageupdaters.argocd-image-updater.argoproj.io harbor -o json |
  jq -e '.spec.commonUpdateSettings.ignoreTags == ["*"]' >/dev/null
patch=$(
  "${app[@]}" get application harbor -o json |
    jq -e --arg repo "$repo" --rawfile digest <(printf '%s' "$digest") '
      select(.operation == null and .spec.syncPolicy.automated.enabled == false and
        .spec.sources[0].chart == "harbor" and .spec.sources[0].helm.parameters == null) |
      [{op:"test",path:"/metadata/uid",value:.metadata.uid},
       {op:"test",path:"/metadata/resourceVersion",value:.metadata.resourceVersion},
       {op:"test",path:"/spec/syncPolicy/automated/enabled",value:false},
       {op:"add",path:"/spec/sources/0/helm/parameters",value:[
         {name:"core.image.repository",value:$repo,forceString:true},
         {name:"core.image.tag",value:("stable@" + $digest),forceString:true}]}]'
)
for mode in server none; do
  printf '%s' "$patch" | "${app[@]}" patch application harbor --type=json \
    --patch-file /dev/stdin --dry-run="$mode" -o name
done
unset patch digest reference
```

5. Refresh Argo CD. Confirm both Git sources resolve to reviewed `main`.
   Inspect the rendered diff privately. Require the exact receipt digest,
   the dedicated account and only the intended Core change before syncing.
   Roll Core alone. Check rollout health, the running image ID, Harbor
   component health and a complete authenticated proxy pull.
6. Resume the updater by reviewed change with automated sync still held.
   Require a subsequent signed publication and a matching native update
   record, both runtime parameters and rendered image. Verify the pair
   survives registration reconciliation. Restore automated sync separately
   and check the live image and service again. Leave the hold in place if
   any check fails.

On failure pause the updater first and keep automated sync off. Restore the
last verified immutable pair and its matching pull identity, then verify
the same health and pull checks. Use the retained external image only for
manual disaster recovery. Stop before downgrading across an incompatible
database change. Follow the [storage runbook](storage-nfs.md) for recovery.

### Fleet first administrator

Only the authorized Fleet operator runs this on a new, empty installation
from a trusted workstation at reviewed `main`. Confirm the Kubernetes context
and database identity first. Restore the original database and server key
during recovery. Never initialize a replacement database to work around a
failed restore. The public setup routes stay blocked.

Confirm the reviewed
[Fleet bootstrap egress policy](../../clusters/homelab/apps/fleet/cilium-networkpolicy.yaml)
is live before creating the Job. It permits CoreDNS on TCP and UDP 53 and
Fleet's ambient transport on TCP 15008. When qualifying workload default-deny,
use a bounded tokenless probe with the Job's labels and ServiceAccount.
Verify DNS, the private Service's `/healthz` on port 8080, and the expected
receiving SPIFFE identity. Confirm an unrelated endpoint is denied. Run the
bootstrap Job itself only for the first-administrator procedure.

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
[batch memory label](../architecture/cluster-topology.md#workload-scheduling).
Verify eligible nodes before sync. If scheduling fails, restore the verified
label or revert both selectors together. Keep account setup manual.

## 5. Plan artifacts
- Public GitHub Actions artifacts may retain only OpenTofu binary plans encrypted with the custom AWS KMS key, for one day after Conftest and Checkov pass. Keep JSON, logs and state private. Apply only the checked files on the same runner.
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
- The header must be documented in `openwiki/guides/repo-rules.md` and referenced in the `AGENTS.md` file.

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

The [AgentBox maintenance hold](../runbooks/cilium.md#protect-agentbox-during-overlay-migration)
is a local operator action. Install and verify it before any change that
disables pilot policy. Retain it through coexistence and rollback until an
enforcing network is qualified. Keep it outside CI and preserve both claims.

The [downtime handoff](../runbooks/cilium.md#in-place-handoff)
is also operator-local. Run its read-only first-worker check on reviewed main.
Keep NodeConfig creation, node labels, installer restarts and rollback outside
CI. Verify direct LAN recovery and protect QNAP writers on every node.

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

For the manual coexistence registration, first retain the successful
installed-pilot receipt on its original revision. After registration and
before adding any coexistence labels, use a new reviewed squash subject
containing `[cilium-preflight] [staged-coexistence]`. Never combine the
stage markers. The protected job requires the exact current-main
coexistence comparison, a healthy manual Application with only the earlier
pilot sync completed, zero endpoints, the enforcing acer-only agent,
one operator, no Envoy DaemonSet and the same route checks. Confirm the
proposed diff locally. Expect phase `staged-route-check`, exit zero,
`verified: true` and detail `verified-staged-coexistence-routes`.
Any other receipt stops activation. Neither mode changes a node.

For the later steady CNI registration, first retain the accepted coexistence
receipt, then use a separate subject containing `[cilium-preflight] [steady-cni]`.
The protected check requires the exact `migration`, `homelab`, `steady` desired
source order and the last successful `migration`, `homelab`, `coexistence` sync.
It verifies all four primary Cilium labels, the retained `MTU=1500`
`CiliumNodeConfig`, current Cilium/Envoy/Flannel/kube-proxy/Multus/Istio
DaemonSets, and authenticated Talos reads on every node. The steady chart uses
manual Argo sync and `OnDelete` for Cilium and Envoy; it does not restart a
fleet. After syncing, retain both node labels and restart only one node's Cilium
and Envoy Pods at a time, verifying the replacement before advancing. Remove
the temporary NodeConfig and selectors only in a separately reviewed step
after chart-owned MTU and CNI configuration are effective on every node. Flannel,
policy enforcement, and kube-proxy replacement remain separate stages.
Expect detail `verified-staged-steady-cni` in the private receipt.

After Flannel retirement, register the manual service replacement overlay
on top of steady Cilium. Use a separate reviewed main change with subject
markers `[cilium-preflight] [service-replacement]` once Argo has compared
the new registration. Require phase `replacement-route-check`, exit zero,
`verified: true` and detail `verified-staged-service-replacement` for that
exact revision and run attempt. Check private receipt integrity and remove
the temporary reader. Verify the steady sync, no migration labels or overrides,
six ready network DaemonSets and the four route inventories. Then follow
[service replacement](../runbooks/cilium.md#stage-service-replacement)
locally. Keep kube-proxy running until the separate
[retirement checks](../runbooks/cilium-retire-kube-proxy.md)
pass. Disable the Talos generator locally and withdraw one node at a time.
Keep the saved proxy manifest and rollback configuration outside Git.

After kube-proxy retirement, register the five-file
[policy audit overlay](../runbooks/cilium.md#stage-policy-audit).
Once compared, use a separate reviewed main change with both
`[cilium-preflight] [policy-audit]` in its subject. Require phase
`audit-route-check`, exit zero, `verified: true` and detail
`verified-staged-policy-audit` for that exact revision and run attempt.
Verify the encrypted receipt and temporary reader removal before manual sync.
No bootstrap, restart or enforcement operation runs in the route job.

For an existing audit deployment, use `[cilium-preflight] [node-identities]`
in the reviewed subject for the
[control-plane identity transition](../runbooks/cilium.md#identify-control-plane-webhook-traffic).
Check the previous five-file audit sync and the exact new comparison.
Require `nodes-route-check`, zero exit, `verified: true`, detail
`verified-staged-node-identities`, matching revision and attempt, and
temporary reader removal. Keep activation manual.

After the protected transitions and the move to the Harbor chart, use
[the per-node inspection](../runbooks/cilium.md#qualify-enforcement-on-one-node)
locally on the authenticated LAN. It reads effective agent settings and
per-endpoint ingress and egress policy modes. Keep node overrides and test
identities temporary. Record the exact revision, expected node set, positive
and negative traffic evidence, rollback and cleanup in the tracking issue.

The local result cannot replace the protected receipt. No route check alone
qualifies the overlay. Verify LAN and tailnet routing, UDP 8473, workspace
recovery, policy holds and a reversible node change before proceeding.

For each mode, the operator requests a preflight on a reviewed Cilium
merge as described in the [migration runbook](../runbooks/cilium.md#protected-route-preflight).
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

## Harbor registry recovery

Harbor cannot serve its own registry images during a cold start. The
singleton uses Recreate and the retained `harbor-registry` claim. Before
stopping it, pause publication, confirm idle workers and verify the exact
`registry.registry.image` and `registry.controller.image` references in
[the chart values](../../clusters/homelab/apps/harbor/values.yaml) on every
eligible node. Use the tokenless pull checks in [nginx recovery](#harbor-nginx-recovery)
for both images. Require the cached-only checks again if GC ran. Keep
`IfNotPresent`. Do not start another writer while the old mount is active.

For manual bootstrap or disaster recovery, hold automated sync. Choose a
single node with both verified cache entries. If either is missing across
the available nodes, follow the same local disaster recovery procedure as
nginx for `docker.io/goharbor/registry-photon@sha256:DIGEST` and
`docker.io/goharbor/harbor-registryctl@sha256:DIGEST`, each with its own
reviewed digest. Verify the cache identities before temporarily selecting
the node and cached references. Never put these overrides in CI or enable
upstream fallback. Preserve the original volume and binding.

Check both containers, the registry endpoint, Harbor health and a full
authenticated pull. Warm both declared references, restore the reviewed
configuration and sync, then repeat those checks. On failure stop the
writer, verify mount release and restore the last verified pair on one
node. Never substitute an empty registry or delete its claim.

## Harbor nginx recovery

The registry needs nginx to serve its own image. Before an nginx change,
verify the single replica can surge by one with zero unavailable. Check the
proxy reader is Ready. On each eligible node, run a disposable Pod with the
exact [chart image](../../clusters/homelab/apps/harbor/values.yaml), no volumes,
no API token and only `/bin/sh -ec 'exit 0'`. Use the Docker Hub proxy reader
for an `Always` pull, then repeat with `Never`. Require exit zero and the
expected image digest for both. Remove each test Pod before proceeding.

If Harbor is down, hold automated sync. Check `talosctl -n NODE image list`
for the exact Harbor reference and digest. Temporarily place the singleton
on a verified node with `IfNotPresent`. Caches can be garbage-collected.
If every copy is missing, use the manual bootstrap or disaster recovery
path only. On one recovery node with an independent trusted upstream route,
run `talosctl -n NODE image pull docker.io/goharbor/nginx-photon@sha256:DIGEST`
using the reviewed digest. Verify it locally and temporarily use that cached
reference for nginx on that node. Stop on a mismatch. Keep the override
private and out of CI. Never enable upstream fallback.

Check the nginx endpoint, Harbor health and an authenticated full pull.
Warm the declared Harbor image again, remove temporary placement and image
overrides, restore sync to reviewed main and verify the new endpoint, image
ID, health and a second authenticated pull. If recovery stalls, retain the
last working replica and check registry and Core health before retrying.

## Harbor PostgreSQL recovery

Harbor needs its database to serve authenticated pulls. First check the
[declared database image](../../clusters/homelab/apps/harbor/postgres.yaml)
in each eligible worker cache using `talosctl -n NODE image list`. Keep
clients stopped and hold sync for recovery. Select one verified worker
and the original retained claim. Check that no earlier writer or mount
remains. Never start PostgreSQL on an empty replacement directory.

If all caches are cold, the manual disaster recovery exception permits
an operator to run
`talosctl -n NODE image pull docker.io/library/postgres@sha256:DIGEST`
on one eligible worker with an independent route. Substitute the reviewed
digest and verify it locally before temporarily using the cached reference
with `IfNotPresent`. Keep this outside CI and leave fallback disabled.

Verify database identity, schema and consistency before restoring clients.
Once Harbor serves pulls, warm the declared reference and verify an offline
start of that image without mounting data. Restore reviewed placement,
image and sync with one clean database restart. Check the same binding,
database health, authenticated pulls and backup completion. If database
identity or consistency differs, keep writers stopped and retain all copies.

## Harbor Valkey recovery

Before replacing the Harbor Redis Pod, use the reviewed Valkey image from
[Harbor values](../../clusters/homelab/apps/harbor/values.yaml). Confirm the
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
   a healthy Harbor API, the `harbor-bootstrap` ServiceAccount and ConfigMap,
   the `harbor-bootstrap-egress` CiliumNetworkPolicy, the
   `harbor-chainguard-replication` ConfigMap, and Ready ExternalSecrets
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

## Harbor image verification key

Before enrolling a signed homelab image, install its public verification
key once from reviewed main. Use Bash on the operator workstation after
checking the Kubernetes context. Keep this step outside CI. The Image
Updater API requires a Secret even for a public key. This reads only a
Certificate and its issued public certificate. The signing Secret stays in
Harbor. Stop on a missing or mismatched fingerprint.

```bash
set -euo pipefail
cert=$(kubectl -n harbor get certificate harbor-image-signing -o json |
  jq -er 'select(.spec.privateKey.algorithm == "ECDSA") |
    select(any(.status.conditions[]; .type == "Ready" and .status == "True")) |
    [.metadata.uid, (.status.revision | tostring)] | @tsv')
IFS=$'\t' read -r uid revision <<<"$cert"
pub=$(kubectl -n harbor get certificaterequests -o json |
  jq -er --arg uid "$uid" --arg revision "$revision" '
    [.items[] | select(any(.metadata.ownerReferences[]?; .uid == $uid)) |
     select(.metadata.annotations["cert-manager.io/certificate-revision"] == $revision) |
     select(any(.status.conditions[]; .type == "Ready" and .status == "True")) |
     select(any(.status.conditions[]; .type == "Approved" and .status == "True"))] |
    select(length == 1) | .[0].status.certificate' |
  openssl base64 -d -A | openssl x509 -noout -pubkey)
expected=$(jq -er .public_key_sha256 scripts/config/harbor-signing.json)
test "$(printf '%s\n' "$pub" | shasum -a 256 | cut -d ' ' -f 1)" = "$expected"
printf '%s\n' "$pub" |
  kubectl -n argocd create secret generic harbor-image-verifier \
    --from-file=cosign.pub=/dev/stdin --dry-run=client -o json |
  jq '.immutable = true' | kubectl -n argocd create -f - -o name
```

Expect `secret/harbor-image-verifier`. On a repeat run, check the
existing verifier against the reviewed fingerprint before proceeding.
Only the public key's checksum should appear on screen.

```bash
set -euo pipefail
kubectl -n argocd get secret harbor-image-verifier -o json |
  jq -er 'select(.immutable == true) | .data["cosign.pub"]' |
  openssl base64 -d -A | shasum -a 256
jq -er .public_key_sha256 scripts/config/harbor-signing.json
```

If they differ, pause signed enrollments and investigate the key history.
For a planned rotation retain the last verified image and old verifier
until the new key and release have been reviewed and independently tested.
Use a new Secret name during the transition. Revert the verifier reference
to roll back. Recreate a lost verifier with the same steps after recovery.

## Local credential rotation

Use a clean checkout of current main and the homelab default AWS SSO profile.
Run only the writer for the intended service. Redirect private input from
outside the checkout. Each writer fixes the SSM names and region in code.
Use a separate provider key for each service. Deluge accepts the corresponding
WireGuard bundle as JSON. Its two paths rotate independently. The Deluge
commands load the pinned WireGuard tools for public key verification.
Bulldozer needs OpenSSL and NOFX needs a running Docker engine.

```sh
aws sso login --profile default
python3 -I scripts/bulldozer-credential.py "$app_id" < /private/app.pem
nix shell --inputs-from . nixpkgs#wireguard-tools --command \
  python3 -I scripts/deluge-vpn-credentials.py a < /private/path-a.json
nix shell --inputs-from . nixpkgs#wireguard-tools --command \
  python3 -I scripts/deluge-vpn-credentials.py b < /private/path-b.json
python3 -I scripts/litellm-provider-credential.py < /private/litellm
python3 -I scripts/litellm-provider-credential.py --openclaw-enterprise < /private/enterprise
python3 -I scripts/mastodon-smtp-credential.py < /private/smtp
python3 -I scripts/nofx-registry-credential.py < /private/ghcr
```

Verify SSM versions and ExternalSecret readiness. For multi-parameter writes,
retry the complete same input after an interrupted write before refreshing
consumers. Advance OnChange revisions through GitOps and verify the service.
To roll back, repeat with the previous valid input and refresh the consumer.

## Staged Terragrunt entrypoints

The [native CLI migration](terragrunt-pipelines.md) stages
`terragrunt-plan.yml` and `terragrunt-apply.yml` under
`.github/workflows/templates/` as inactive replacement files. They require
no new secrets. The candidate uses the existing environment identities and
a job-scoped GitHub token for read-only revision checks. Local operators
handle stale locks, imports, bootstrap, retirement and state repair.
