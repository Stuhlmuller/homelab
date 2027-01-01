---
type: runbook
title: "Cilium networking and policy"
description: "Cilium networking and policy in the homelab."
tags: [homelab, operations]
sources:
  - id: openwiki-source-899dfb66ff59445f4f999317
    resource: repo://clusters/homelab/apps/bazarr/reconcile-access.yaml
  - id: openwiki-source-ad3afa64bb7c2940c7e027a0
    resource: repo://clusters/homelab/apps/deluge/backup-cronjob.yaml
  - id: openwiki-source-da0580e7105031c273de370a
    resource: repo://clusters/homelab/apps/deluge/restore-verification.yaml
  - id: openwiki-source-c38d6b6d9288085ef86d87be
    resource: repo://clusters/homelab/apps/openwiki/cilium-policy.yaml
generated: { by: "codex", at: "2027-01-01T00:27:53.507Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-01T00:27:53.507Z
---

# Cilium networking and policy

## AgentBox network qualification

The historical fixtures and node override are available in the
[offline archive](#overlay-migration). The mixed-overlay trial loads its
[pilot fixture](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/fixtures/agentbox/agentbox-isolation.yaml)
in Kind. The fixture keeps the original namespace deny and the runtime
service account's historical DNS and public IPv4 TCP 443 allowance for the
test. The trial also loads the original strict mTLS and deny-inbound rules.
The separate egress trial applies the operator Cilium policies to two Pods
sharing a service account. Only the approved instance can resolve the
Kubernetes Service. Both must lose access to an unlisted cross-node peer.

Pod policy does not control containerd image downloads, which use the node
network before a Pod endpoint exists. The pilot uses a project-scoped Harbor
pull credential and a digest-pinned image. Its separate admission policy
requires that exact Harbor image, so it currently denies direct-registry image
references. Keep that admission check enabled; Cilium egress policy does not
provide the image-source guarantee.

The disposable trial applies
[identity-policy fixture](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/fixtures/agentbox/agentbox-policy-trial.yaml) in a second namespace.
It retains namespace-wide default deny, proves DNS-only access for
`agentbox-client`, public DNS and certificate-verified HTTPS for
`agentbox-runtime`, and denial of public TLS for both the default and
DNS-only identities. It checks ingress denial for each identity and Cilium
policy-drop counters. Before creating Kind, the trial checks that both CI
fixtures agree on the historical default-deny, runtime and client DNS rules.
Keep both fixtures outside the operator and GitOps paths.

Multus can regenerate `00-multus.conf` ahead of the Istio chain. The
[pilot delegate](../../clusters/homelab/platform/cilium/agentbox-primary.yaml) runs Istio directly after Cilium,
preserves Flannel's `cbr0` leases and attaches Cilium to the primary veth.
The trial checks containerd's loaded plugins before and after Multus
restarts. It requires both blocked HTTP exchanges and Cilium policy drops. [Cilium](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/values-agentbox.yaml)
uses a separate pool for its host address and leaves Service translation to
kube-proxy. The CI pilot fixture controls these endpoints.

The current AgentBox and inference manifests stay at zero replicas through the
primary-CNI transition. Their pod templates omit both Multus network
annotations, so a later resume uses the ordinary Cilium primary selected by
Multus and Istio ambient enrollment. The legacy NAD and scoped Cilium overlay
remain available for rollback until retirement. Restore their
matching admission and workload manifests from the prior reviewed revision.
Use the separate [steady operator policy](../../clusters/homelab/platform/cilium/agentbox-isolation.yaml)
to replace the old public grant in place. The steady policy and inference
companion bind the exact acer identity to CoreDNS and the inference path.
Keep both workloads paused until the operator runbook's post-steady checks
pass.

Before activation, verify enrollment across both installers' restarts,
mesh identity from the first connection, and Cilium policy verdicts.
Check ordinary traffic on both nodes and exercise rollback on an isolated
cluster. A dummy client in Kind cannot establish acceptance of the live runtime.

## Overlay migration

The current [registration](../../IaC/homelab/us-west-2/apps/platform-cilium/stack.hcl)
loads shared networking settings from `values-homelab.yaml` before the
primary CNI, Service and policy settings. Never sync the historical
coexistence configuration on the primary CNI. It disables policy enforcement.

For offline reproduction of the earlier pilot or coexistence stage, extract
the reviewed values into a private directory outside the checkout. Use a
clone with the pinned commit available. Keep this archive with the recovery
materials before any work that could interrupt repository access.

```sh
set -eu
historical=$(mktemp -d)
base=clusters/homelab/platform/cilium
git archive b530301e2cf735cb6c01a3f481a2ff0b3d11a53d -- "$base" | tar -x -C "$historical"
base="$historical/$base"
helm template cilium cilium --repo https://helm.cilium.io --version 1.20.5 \
  --namespace kube-system --kube-version 1.34.11 \
  -f "$base/values-migration.yaml" \
  -f "$base/values-homelab.yaml" \
  -f "$base/values-coexistence.yaml"
```

The trial uses `10.245.0.0/16` as a second Pod CIDR and UDP 8473 for its VXLAN
overlay. Verify that the CIDR is unused by cluster, LAN and tailnet routes and
that the port is available across nodes before activating the chart.
The Homelab values keep operator replicas off the smallest worker,
`zimaboard-2`. The hosted lab measured 170 MiB for its worker agent and
12 MiB for Envoy. Measure host headroom and Cilium working sets under live
load before advancing node cutover.
The [coexistence registration gates](../guides/argocd-app-onboarding.md#cilium-manual-coexistence-registration)
record the explicit requests, chart side effects and outstanding live acceptance.

### Check both tunnels before admission

Run these read-only checks from the authenticated operator LAN connection.
Keep the output private. Compare the Flannel backend with the actual sockets,
including kernel sockets without an owning process.

```sh
kubectl -n kube-system get configmap kube-flannel-cfg -o json |
  jq -e '.data["net-conf.json"] | fromjson | .Backend'
for ip in 10.1.0.199 10.1.0.200 10.1.0.201 10.1.0.202; do
  talosctl -e "$ip" -n "$ip" netstat --udp --all --extend
  talosctl -e "$ip" -n "$ip" get links -o yaml
  talosctl -e "$ip" -n "$ip" get nftableschains.net.talos.dev -o yaml
done
```

Expect Flannel VXLAN on UDP 4789 and no local IPv4 or IPv6 bind on UDP 8473
before the first admission. Inspect host ports, host-network workloads and
inter-node firewall rules. Stop on a conflict. Socket inventory and the
protected route receipt cannot establish packet delivery. Verify UDP 8473
in both directions between each pair of node addresses with an isolated
operator test before sync. Stop the test and recheck that the port is free.

After each admission, check the new tunnel and agent health on that node.
Compare Flannel links, MTUs, routes and sockets with the baseline. Keep
testing the existing Pod and Service paths. Once two agents are available,
verify cross-node Cilium health traffic as well. On rollback, compare against
the saved baseline and investigate residual devices before readmission.

## Protected route preflight

For initial installation, include `[cilium-preflight]` in the squash title or
body. That mode requires an absent Cilium DaemonSet. For an installed acer
pilot, put both `[cilium-preflight]` and `[acer-pilot]` on the first line of
the squash commit. A pilot marker only elsewhere in the message fails validation.
The pilot mode requires the live Application's sources to match the generated
current-main sources, manual sync, Healthy/Synced status at that revision,
no active operation and a successful last operation. It also requires the sole Ready acer agent,
policy enforcement, no migration selectors or CiliumNodeConfigs, and exactly
one permitted kernel-local pilot route across all four node inventories.
It does not qualify the four-node overlay.
These pilot checks require the last reviewed pilot-shaped `main` sources
(`migration`, `homelab`, `agentbox`). The staged coexistence source triple
(`migration`, `homelab`, `coexistence`) intentionally fails that pilot contract.
Retain the installed-pilot receipt with its matching revision. After the
manual registration changes, require a new protected receipt using
`[cilium-preflight] [staged-coexistence]` on the first line. Argo must be
Healthy and OutOfSync because the comparison now includes Envoy while the
last successful sync still describes the original pilot. Reject unrelated
drift, active operations, migration labels, coexistence labels and endpoints.
Check the exact [receipt fields](../guides/repo-rules.md#cilium-route-preflight)
and keep both receipts private.

After merge, while Deployment Checks run, use the
[operator procedure](../guides/repo-rules.md#cilium-route-preflight)
to provision the one-hour reader certificate. Remove it after success, failure
or cancellation. The protected job requires successful Deployment Checks and
uses the `homelab-production` environment. If `main` advances, use another
reviewed matching merge and fresh reader.

Deployment Checks run before the protected job. The job rechecks `main`
after preparing its tools. The pinned Tailscale CLI uses GitHub OIDC to join
as an ephemeral apply runner with subnet routes and DNS disabled. The GitHub
action adds `--accept-routes` during enrollment, which conflicts with this
preflight's initial routing requirement. See the
[action's enrollment arguments](https://github.com/tailscale/github-action/blob/d1b6cd204f8dceda5b3eaad7f1f767be390056cd/src/main.ts#L870-L879).
It verifies that the scoped CI identity sees only the approved router offering
the exact subnet, using the prefixes Tailscale uses for routing. It checks the
same router and the host routes after enabling subnet acceptance.

The dedicated Kubernetes API [Tailscale Service](https://tailscale.com/docs/features/tailscale-services)
can also publish host routes. The preflight binds its one online host to
the authenticated ProxyGroup device addresses, DNS name and dedicated tag.
Require both exact MagicDNS host routes, IPv4 /32 and IPv6 /128.
The preflight rejects any other route owner, extra prefix or changed host
identity. A private receipt records `verifiedApiHostCount` after both
snapshots agree. If the count of LAN owners exceeds one, reconcile the
advertisements with their owners before retrying. Never accept a second
router based on its tag alone.

Tailscale
[reapplies DNS on a route change](https://github.com/tailscale/tailscale/blob/v1.102.3/wgengine/userspace.go#L904-L926),
so the runner restores its per-link MagicDNS settings and verifies that the
Kubernetes API name resolves before reading the inventories. Talos route
reads use mTLS. The trial CIDR must avoid all observed
networks. Expect a successful
**Protected Cilium Route Preflight** job and a matching versioned private
receipt with a verified SHA-256 checksum before continuing the rollout.
The receipt is under
`openclaw-enterprise/platform/<sha>/<run-id>/cilium-route-preflight-<attempt>.json`
in the application backup bucket. Match `sourceSha`, `runId` and `runAttempt`
to the job, and verify the exact object's version, KMS encryption and SHA-256
checksum. Initial success requires `phase=route-check`. Installed-pilot success
requires `phase=pilot-route-check` and `detail=verified-scoped-acer-pilot`
with a trailing newline. Staged success requires `phase=staged-route-check`
and `detail=verified-staged-coexistence-routes` with a trailing newline.
The later steady stage uses `phase=steady-route-check` and
`detail=verified-staged-steady-cni` with a trailing newline. All modes require
`format=1`, `stage=cilium-route-preflight`, `exitCode=0` and `verified=true`.
Keep receipts and route inventories private. Record the job URL, revision,
attempt and gate outcome in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

### Protected steady CNI transition

After all four nodes use Cilium as primary CNI, retain the successful
coexistence receipt and request a separate protected check with
`[cilium-preflight] [steady-cni]` on the reviewed squash subject. This mode
requires the exact `migration`, `homelab`, `steady` desired source order, the
last successful `migration`, `homelab`, `coexistence` sync, current Cilium and
Envoy coverage on all nodes, the retained `MTU=1500` CiliumNodeConfig, and
healthy Flannel, kube-proxy, Multus and Istio DaemonSets. It also performs
authenticated Talos reads for all four LAN addresses.

The steady overlay keeps manual Argo sync, Cilium MTU 1500, nonexclusive
Multus-compatible CNI writes, and kube-proxy replacement disabled. Cilium and
Envoy use `OnDelete` so syncing the changed chart does not restart every node.
After the receipt, sync manually, retain migration and coexistence labels, then
restart one Cilium agent at a time. Verify Ready, effective MTU, generated CNI
config, Multus primary and secondary networks, Istio identity, and Pod/Service/DNS
traffic before advancing. Restart Envoy one node at a time only when its Pod
template changes. Keep the NodeConfig until chart-owned settings are proven on
all four nodes; remove it and its labels in a separate reviewed step. Flannel
retirement, policy activation and kube-proxy replacement remain separate.

#### Final comparison and rollback

Check the old Pod IPs and current endpoint owners before the manual sync.
Keep the protected job on the reviewed main revision until its receipt and
temporary reader cleanup have been verified. Repeat the comparison if main
changes before activation. Capture both resource lists in a private operator
directory outside Git with the direct LAN context selected.

If a held workload has no running Pods, record its retained state and
recovery point separately. Do not start a paused workload to satisfy this
check. A green endpoint comparison covers neither host-network Pods nor
secondary attachments. Verify direct authenticated Kubernetes and Talos
access and check a real secondary interface before changing the next node.

If an agent fails, stop the rollout and keep the other nodes unchanged.
The old coexistence values alone select automatic rolling updates.
Preserve both `OnDelete` strategies throughout recovery. Use the [archived values](#overlay-migration) to reproduce the historical
rollback offline. Keep automated sync disabled. Any live recovery needs a
separate review against the installed CNI and current policy requirements.

Use the private directory above and set `chart` to the verified 1.20.5
archive. Check the rendered strategies before considering recovery.

```sh
set -eu
cat >"$evidence/manual-restarts.yaml" <<'ROLLBACK'
rollOutCiliumPods: false
updateStrategy:
  type: OnDelete
  rollingUpdate: null
envoy:
  rollOutPods: false
  updateStrategy:
    type: OnDelete
    rollingUpdate: null
ROLLBACK
# Use the checksum-verified trial chart and the extracted directory above.
base="${historical:?Extract archived values first}/clusters/homelab/platform/cilium"
helm template cilium "$chart" --namespace kube-system \
  -f "$base/values-migration.yaml" -f "$base/values-homelab.yaml" \
  -f "$base/values-coexistence.yaml" -f "$evidence/manual-restarts.yaml" \
  >"$evidence/rollback.yaml"
yq ea -o=json '[select(.kind == "DaemonSet")]' "$evidence/rollback.yaml" |
  jq -e '
    (map(.metadata.name) | sort) == ["cilium","cilium-envoy"] and
    all(.[]; .spec.updateStrategy == {"type":"OnDelete"} and
      .spec.template.spec.nodeSelector["homelab.stuhlmuller.dev/cilium-coexistence"] == "enabled")
  '
yq ea 'select(.kind == "DaemonSet")' "$evidence/rollback.yaml" |
  kubectl -n kube-system apply --server-side --dry-run=server \
    --field-manager=argocd-controller -f -
```

Stop if the check fails, a node lacks either retained migration label,
or the Argo CD diff differs from this preview. Verify the MTU NodeConfig
and record current Pod UIDs. After review and protected delivery, sync
manually. Verify both live DaemonSets still use `OnDelete`, no Pod has
been replaced automatically and the retained NodeConfig still selects
all four nodes. Restart only the affected node's agent. Check its routes,
new Pod sandbox, DNS and cross-node traffic before any further change.
Keep Flannel, Multus and kube-proxy throughout recovery.

#### Remove the temporary node override

This is a separate reviewed maintenance step after the steady sync and
all four agent and Envoy handoffs. Keep the
[override manifest](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/node-migration.yaml) for recovery. The operator owns
the live object and both labels. Argo CD owns the chart settings.

Use the direct LAN context. Verify the protected steady receipt against
the last successful sync revision, reader removal and no subsequent changes
to the chart or its registration. Require a Healthy, Synced
`platform-cilium` Application with the steady values last, automatic sync
disabled and no operation pending. Compare its last sync sources with the
desired sources. Check all seven network DaemonSets on all four nodes,
including ownership and readiness of each current Pod.

```sh
set -eu
umask 077
evidence="$(mktemp -d)"
check_network_controllers() {
  kubectl get daemonsets -A -o json | jq -e '
    [.items[] | select(
      (.metadata.namespace == "kube-system" and
       (.metadata.name | IN("cilium","cilium-envoy","kube-flannel","kube-proxy","kube-multus-ds"))) or
      (.metadata.namespace == "istio-system" and
       (.metadata.name | IN("istio-cni-node","ztunnel"))))] |
    length == 7 and all(.[];
      .status.observedGeneration == .metadata.generation and
      .status.desiredNumberScheduled == 4 and .status.numberAvailable == 4 and
      .status.numberReady == 4 and .status.updatedNumberScheduled == 4)'
}
check_network_controllers
kubectl -n kube-system get ds cilium cilium-envoy -o json | jq -e '
  (.items | length == 2) and all(.items[];
    .spec.updateStrategy.type == "OnDelete" and
    .spec.template.spec.nodeSelector == {"kubernetes.io/os":"linux"})'
kubectl -n kube-system get cm cilium-config -o json | jq -e '
  .data | .mtu == "1500" and .["custom-cni-conf"] == "false" and
  .["cni-exclusive"] == "false" and .["enable-policy"] == "never" and
  .["kube-proxy-replacement"] == "false" and
  .["write-cni-conf-when-ready"] == "/host/etc/cni/net.d/05-cilium.conflist"'
```

Confirm the effective MTU, non-chained primary CNI, Multus delegation,
Istio enrollment, routes and DNS on each node. Verify the four expected
nodes are Ready with both labels. Keep Flannel and kube-proxy. Stop on
unrelated changes, abnormal traffic or missing recovery access.

Remove only the exact override. Do the server preview and live request
with the same preconditions. Do not remove labels while the object exists.

```sh
manifest="$evidence/node-migration.yaml"
git show b530301e2cf735cb6c01a3f481a2ff0b3d11a53d:clusters/homelab/platform/cilium/node-migration.yaml >"$manifest" || exit 1
kubectl create --dry-run=client -f "$manifest" -o json >"$evidence/want.json"
kubectl get ciliumnodeconfigs -A -o json |
  jq -e --slurpfile want "$evidence/want.json" '
    select((.items | length) == 1) | .items[0] |
    select(.metadata.name == $want[0].metadata.name and
      .metadata.namespace == $want[0].metadata.namespace and
      .spec == $want[0].spec and .metadata.deletionTimestamp == null) |
    {apiVersion:"v1",kind:"DeleteOptions",
     preconditions:{uid:.metadata.uid,resourceVersion:.metadata.resourceVersion}}' \
  >"$evidence/remove.json"
uri=/apis/cilium.io/v2/namespaces/kube-system/ciliumnodeconfigs/homelab-primary-cni-cutover
jq '.dryRun=["All"]' "$evidence/remove.json" |
  kubectl delete --raw "$uri" -f - >/dev/null
kubectl delete --raw "$uri" -f "$evidence/remove.json" >/dev/null
kubectl get ciliumnodeconfigs -A -o json | jq -e '.items | length == 0'
check_network_controllers
```

Start with `zimaboard-0`. Repeat the following block manually for
`zimaboard-1`, `zimaboard-2` and `acer`, only after verifying the previous
node. Require the same node identity recorded at handoff.

```sh
node=zimaboard-0
kubectl get node "$node" -o json |
  jq -e '[
    {op:"test",path:"/metadata/uid",value:.metadata.uid},
    {op:"test",path:"/metadata/resourceVersion",value:.metadata.resourceVersion},
    {op:"test",path:"/metadata/labels/io.cilium.migration~1cilium-default",value:"true"},
    {op:"test",path:"/metadata/labels/homelab.stuhlmuller.dev~1cilium-coexistence",value:"enabled"},
    {op:"remove",path:"/metadata/labels/io.cilium.migration~1cilium-default"},
    {op:"remove",path:"/metadata/labels/homelab.stuhlmuller.dev~1cilium-coexistence"}
  ]' >"$evidence/$node.json"
kubectl patch node "$node" --type=json --patch-file "$evidence/$node.json" --dry-run=server
kubectl patch node "$node" --type=json --patch-file "$evidence/$node.json"
kubectl get node "$node" -o json | jq -e '
  .metadata.labels["io.cilium.migration/cilium-default"] == null and
  .metadata.labels["homelab.stuhlmuller.dev/cilium-coexistence"] == null and
  any(.status.conditions[]; .type == "Ready" and .status == "True")'
check_network_controllers
```

After each change, compare Pod UIDs, routes, new sandbox creation,
Pod and Service traffic, DNS, mTLS and the endpoint inventory against
the previous checkpoint. On failure stop. Restore missing labels only
on changed nodes using fresh UID and resource version tests and JSON
Patch `add` with the original values. Confirm the four original selectors,
then preview and recreate the exact manifest if absent. Verify recovery
before any agent restart. Follow the [rollback procedure](#final-comparison-and-rollback)
if the chart must also revert. Record results in
[#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

### First sync on acer

The [AgentBox pilot](https://github.com/Stuhlmuller/homelab/issues/2451)
owned the first manual sync of `platform-cilium`, using the acer-only values.
The following is the retained first-sync procedure, not permission to activate
the staged coexistence source. Hold the four-node coexistence sync and all node
migration labels until the [handoff gates](#gates-from-active-pilot-to-first-worker)
pass. A future pilot restoration must reselect its reviewed acer-only sources
with automatic sync disabled and pass current qualification.

Give the pilot operator the protected job URL, merged SHA and run attempt.
Match them to the checksum-verified private receipt. A successful route
check has `stage=cilium-route-preflight`, `phase=route-check`,
`exitCode=0` and `verified=true`. Keep node route inventories private.
Track the actual first sync and its live acceptance in the pilot issue.

## Gates from active pilot to first worker

```sh
networksetup -listallhardwareports
for address in 10.1.0.199 10.1.0.200 10.1.0.201 10.1.0.202; do
  route -n get "$address"
  talosctl --endpoints "$address" --nodes "$address" get machinestatus
done
kubectl --request-timeout=15s --server=https://10.1.0.199:6443 auth whoami
kubectl --request-timeout=15s --server=https://10.1.0.199:6443 get --raw=/readyz
kubectl --request-timeout=15s --server=https://10.1.0.199:6443 get nodes
```

Require physical LAN routes, an authenticated Kubernetes identity, a ready
API and four Ready nodes in both inventories. Keep detailed output private.
Follow [operator access](../guides/homelab-onboarding.md#operator-kubernetes-access)
if authentication needs repair. Keep TLS verification enabled.

The operator can recover over the LAN with a single Tailscale router.
Hosted runners still depend on the approved Connector and API proxy.

1. Verify the protected installed-pilot receipt on current main before changing
   the Application registration. Coordinate with the pilot owner. Check both claims, their PV
   bindings and scale retention. Quiesce the box and follow the
   [maintenance hold](#protect-agentbox-during-overlay-migration) below.
2. Back up the two volumes separately to the application backup bucket. The
   runtime mounts only the workspace claim. Include the historical data claim.
   Retrieve each encrypted version by ID and verify its checksum. Restore into
   separate empty volumes in an isolated namespace with its own quota. Compare
   file hashes, ownership, permissions and links against the stopped sources.
   Retain both original claims and backups. Record the handoff in #2467.
3. Verify the hold again, including the inference proxy. Review the exact
   coexistence values, images, route inventory, UDP 8473, capacity and rollback.
   Follow the [dual-overlay guide](https://docs.cilium.io/en/stable/installation/k8s-install-migration/).
   Migration from chained Cilium needs separate qualification. Keep automatic
   sync off and primary migration selectors absent. Verify the staged route
   receipt against current main. Follow the [node admission procedure](../guides/argocd-app-onboarding.md#cilium-manual-coexistence-registration).
   After all four admissions, require Healthy/Synced at the reviewed revision
   and four Ready instances each of Cilium, Envoy, Flannel, Multus and kube-proxy.
4. Prefer `zimaboard-0`, `zimaboard-1`, `zimaboard-2`, then `acer` if safe.
   For planned downtime, follow the [in-place handoff](#in-place-handoff).
   For an evacuation, verify replacement capacity and surviving dependencies
   before draining. Treat the sole control plane separately. Confirm API and
   hosted runner access before and after touching the Connector node.

## Protect AgentBox during overlay migration

[The pilot](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/values-agentbox.yaml) enforces Cilium policy on a Multus delegate.
[The migration overlay](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/values-migration.yaml) disables policy during
[coexistence](https://docs.cilium.io/en/stable/installation/k8s-install-migration/).
Changing overlays with the pilot running would remove its egress controls.
Keep the four-node sync manual and on hold until the pilot owner records
acceptance, a recoverable workspace checkpoint and a maintenance handoff.
Never apply the overlay as a way to troubleshoot the pilot.

Operate from reviewed main with accepted overlay-specific route evidence,
independent API access, no other maintenance and a verified rollback. Keep both
workspace claims bound to their original PVs. Record both sets of UIDs privately.
Stop on drift.

1. Verify the only running box is the accepted acer StatefulSet. Check the
   [network owner](../../clusters/homelab/platform/cilium/agentbox-network-owner.yaml) admission rule is enforced.
   Inventory all users of the pilot agent, including the optional
   [inference Deployment](../../clusters/homelab/apps/agentbox-foundation/acer/inference.yaml)
   in `ai`. Save the original replica counts and admitted Pod specs privately.
   Quiesce the box and checkpoint its workspace.
2. In each pilot namespace add a separate temporary
   [ResourceQuota](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
   named `cilium-maintenance` with a Pod limit of zero. Record the created
   UIDs. Leave the [normal quotas](../../clusters/homelab/apps/agentbox-foundation/limits.yaml)
   in place. These commands only validate the proposed objects.

   ```sh
   for ns in agentbox-pilot-a agentbox-pilot-b; do
     kubectl -n "$ns" create quota cilium-maintenance --hard=pods=0 --dry-run=server -o yaml
   done
   ```

   For the maintenance window, run each validated create locally without
   `--dry-run=server`. Stop if either name is already in use. Require both
   quotas to report `status.hard.pods` equal to `"0"`. A quota blocks new
   Pods but leaves existing Pods running.
3. Scale the operator-managed StatefulSet
   `agentbox-pilot-a/abx-acer-653a2b45` from one to zero with the current
   replica count as a precondition. Wait for the Pod and its CiliumEndpoint to
   disappear. In pilot A, server dry-run a replacement with the original Pod
   name and reviewed spec. Remove server-assigned fields, node assignment and
   the Istio redirection annotation. Require a quota denial naming
   `cilium-maintenance`. In pilot B, verify the quota status and the
   pilot-workloads admission denial.
4. If installed, scale `ai/agentbox-inference` to zero with its observed
   replica count as a precondition. Wait for termination. Append a temporary
   denial to the [network owner policy](../../clusters/homelab/platform/cilium/agentbox-network-owner.yaml). Verify
   the live policy and binding match the reviewed source first. The policy
   selects Pods requesting the pilot network and the inference identity in
   `ai` on create and update. Pod deletion remains enabled. Record the policy
   UID and review the patch with server dry-run.

   ```sh
   policy=validatingadmissionpolicy/agentbox-network-owner
   patch="$(kubectl get "$policy" -o json | jq -ce '
     select(.spec.validations | length == 1) |
     [{"op":"test","path":"/metadata/resourceVersion","value":.metadata.resourceVersion},
      {"op":"add","path":"/spec/validations/-","value":
       {"expression":"false","message":"AgentBox overlay maintenance hold"}}]')"
   kubectl patch "$policy" --type=json --patch "$patch" --dry-run=server
   ```

   Apply the validated patch without `--dry-run=server`. If the resource
   version changes, inspect the policy and regenerate the patch. Server
   dry-run a Pod built from the inference Deployment template. If the inference
   service account was never installed, reuse the pilot A dry-run Pod.
   Require a denial by `agentbox-network-owner` with the temporary hold message.
   Keep unrelated workloads in `ai` active.
5. Capture fresh all-namespace snapshots before the overlay sync and again
   before the first primary-CNI switch, while zero CiliumEndpoints is expected.
   Run the read-only check from reviewed main and verify the saved quota, PVC
   and PV UIDs. Keep snapshots and command output private.

   Require zero CiliumEndpoints, zero pilot-network Pods, reconciled zero pilot
   replicas, the admission hold and both effective Pod quotas. The optional
   inference Deployment can be absent while the admission hold stays enforced.
   After the first primary-CNI switch, check the holds and pilot inactivity
   separately and verify each remaining endpoint belongs to an accepted
   migrated Pod before changing another node.
6. Keep the admission hold and both quotas throughout coexistence. Stop on
   loss of API, DNS, mesh, storage or Multus connectivity. Roll back the
   affected node before changing another one. If returning to the pilot,
   restore the original Flannel network, Multus delegate, scoped agent and
   policy first.
7. Resume only on a qualified primary network with active policy enforcement.
   Use a JSON Patch that tests the recorded policy UID, current resource version
   and exact validation before removing the temporary denial. Verify the two
   saved quota UIDs before removing the temporary quotas. Leave pilot B inactive.
   Restore only the saved accepted replica counts and repeat the
   [initializer checks](../guides/agentbox-pilot.md#bring-up-the-operator-pilot)
   before releasing the supervisor. Verify the retained workspace. On
   failure, keep the supervisor stopped and restore the admission hold.

Treat kube-proxy replacement as a later change. Qualify
[Istio integration](https://docs.cilium.io/en/stable/network/servicemesh/istio/)
with `socketLB.hostNamespaceOnly: true` and `cni.exclusive: false` before
disabling kube-proxy. Repeat ambient enrollment and traffic checks after
both installers restart.

## Verify the physical MTU

The [node configuration](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/node-migration.yaml) specifies the measured 1500-byte
LAN MTU. Cilium subtracts 50 bytes for IPv4 VXLAN. During coexistence, automatic
selection also considered Flannel and a residual 1280-byte WireGuard device.
The resulting 1230-byte route rejected 1252-byte UDP payloads with
`EMSGSIZE` while TCP health checks still passed.

Before changing this value verify all LAN interfaces and direct, unfragmented
1500-byte IPv4 traffic. For example, on the operator Mac run
`ping -D -c 2 -s 1472 <node-ip>` for each node. Stop on a smaller underlay.
Server dry-run and apply only the reviewed NodeConfig. Recreate one agent
at a time while its node is cordoned. Check
`cilium-dbg shell -- db/show mtu` in that agent. Expect device MTU 1500 and
route MTU 1450. Verify a fresh Pod's route and a 1350-byte UDP payload with
fragmentation disabled. Recheck live tunnels, DNS, mesh and storage before
reopening scheduling. Existing sandboxes can retain their old route.
Check them individually and recreate affected workloads one at a time.

If traffic regresses, stop and restore the reviewed prior NodeConfig and
restart only the affected agents sequentially. Retest fresh sandboxes and
preserve the original overlay. Carry the explicit underlay MTU into the
steady-state chart before removing the migration selector.

## In-place handoff

1. Verify authenticated Kubernetes and Talos access over the direct LAN,
   the protected receipt for coexistence, the hosted round trip, cached
   installers and working cross-node traffic. Record boot IDs, CNI file
   hashes, Pod UIDs, volume bindings and QNAP writers. Include shared
   exports and backup jobs. Preserve existing writers in place. If a writer
   must stop, wait for clean exit and unmount before starting another one.
   Preserve claims, source data and backups. Pause on uncertain ownership.
2. Create the reviewed [NodeConfig](https://github.com/Stuhlmuller/homelab/blob/b530301e2cf735cb6c01a3f481a2ff0b3d11a53d/clusters/homelab/platform/cilium/node-migration.yaml) once with no matching
   nodes. Verify the selector and defaults. Cordon only the target. Leave
   Flannel, kube-proxy, Multus and the AgentBox hold in place. No drain,
   reboot, replacement capacity or surviving application endpoints required.
   Do not force-delete Pods. Start with `zimaboard-0`.
3. Label only the target `io.cilium.migration/cilium-default=true`.
   Recreate only its Cilium agent and verify the nonexclusive
   `05-cilium.conflist` writer. Record the generated file hash. Then
   recreate that node's Multus Pod and finally its Istio CNI Pod. Check
   controller and Pod UIDs before each restart and wait for each replacement
   to be Ready. Check the first effective Multus configuration points at
   Cilium. A stale `.conflist` alongside a newer `.conf` can mislead.
4. While cordoned, place disposable probes directly on the target. Require
   a new Cilium address and matching Ready endpoint, cross-overlay traffic
   both ways, Service DNS, ambient enrollment and identity allow/deny
   evidence. Check secondary attachments where used. Recheck LAN access,
   writer identities, backups and application health before uncordoning.
   Repeat the live checks for each following node, accounting for already
   migrated endpoints. Recycle old sandboxes separately one workload at a
   time. A delegate change alone leaves existing sandboxes on Flannel.

On failure stop progression. Keep the node cordoned and preserve both
overlays. Remove only its migration label, restart its Cilium agent and
verify the primary writer is off. If the generated file remains, match its
saved hash and move only that file outside CNI discovery using the local
maintenance path. Stop on unexpected content. Restart the node's Multus and
Istio CNI Pods in order. Verify original Flannel delegation, fresh allocation,
DNS, mesh, cross-node traffic and QNAP ownership before reopening scheduling.
Recreate any affected Cilium sandboxes individually. Keep the selector object
while other nodes use it. Record evidence and any exceptions in #2467.

## Rollout checkpoints

For evacuation with service continuity, inspect first-worker readiness:

Run from exact current `main` after the manual four-node coexistence sync.
This mode targets `zimaboard-0`, requires migration, homelab and coexistence
values in order, and refuses any NodeConfig or migration
label. It rejects local drift in the owning IaC, values, inventory, tool pins
and three Cilium helper scripts. It checks AgentBox holds, node health, current
DaemonSets with owner-bound Pod coverage, and explicitly requires surviving
CoreDNS, AdGuard, Harbor Core and the approved Connector. For Services depending
on the worker, each declared address family and port must retain current Ready
EndpointSlices elsewhere, including portless headless Services. It then server
dry-runs drain. Stage reported workload relocations one at a time.
Keep raw output private. A successful snapshot is not proof of replacement
capacity, functional traffic, backup integrity, rollback or direct LAN recovery.
Accept those separately before maintenance. The protected evacuation mode and
its fixed `zimaboard-2` target are unchanged. The local check never performs a live drain.

2. Publish and admit the exact chart images through the Harbor image pipeline.
   Register the suspended Application through GitOps, then implement the protected
   node-by-node cutover and rollback. For drains check eviction feasibility. Retain
   a working route to the Talos and Kubernetes APIs throughout the cutover.
   The standalone `node-migration.yaml` selector is for the cutover stage
   after the chart installs its CRD. It allows Cilium to write its primary
   CNI configuration on a selected node while retaining the Multus and
   Flannel configuration files. The staged Helm Application does not include
   this manifest. Before introducing the first selector label in the live
   cluster, qualify Multus primary delegation, Istio ambient enrollment, and
   any approved secondary attachments in a trial that reflects production.
   Rehearse rollback and verify Pod, Service, and DNS connectivity on the
   restored network. The disposable trial uses a bridge fixture. Verify the
   real secondary interfaces and Talos host CNI state separately.

   Before evacuating `zimaboard-2`, establish independent operator access to
   the Talos and Kubernetes APIs. Stage any required workload relocations one
   at a time and verify each replacement before moving the next workload. If
   the `homelab-exit-node` Tailscale Connector proxy runs on `zimaboard-2`,
   relocate it first and verify the advertised subnet route and authenticated
   Talos access from a tailnet client. Keep evacuation on hold until these
   checks pass. A full worker drain would evict the proxy before its
   replacement is ready.

3. Inventory effective egress and install explicit workload grants for DNS,
   API access, internal peers and approved external destinations. Verify
   host-network and Multus traffic on their actual interfaces. Account for
   node and host-network services before enabling any Cilium host firewall.
4. Enable Cilium policy after all workload endpoints have migrated. Start
   default-deny qualification on an isolated scope and verify allowed and
   denied traffic, including direct IP and alternate ports, before widening
   enforcement. Use Cilium endpoint coverage, policy status and live traffic
   results to verify the cluster-wide rollout.

See the [Cilium migration guide](https://docs.cilium.io/en/stable/installation/k8s-install-migration/)
and the [Talos Cilium guide](https://docs.siderolabs.com/kubernetes-guides/cni/deploying-cilium).

## Retire Talos-managed Flannel

Keep Multus, Istio and kube-proxy throughout this stage. The
[cutover patch](../../clusters/homelab/talos/patches/cilium-cni.yaml)
sets `cluster.network.cni.name` to `none`. Multus still selects Cilium.
Talos v1.11.3 [renders the Flannel manifest](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/manifest.go)
on the control plane. Its [apply controller](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/manifest_apply.go#L257-L271)
creates missing objects and leaves existing ones alone. Verify both the
Talos manifest and the Kubernetes resources independently.

### Verify the last consumer

Require the steady handoffs on all four nodes, removal of the temporary
CiliumNodeConfig and both labels, authenticated direct LAN recovery, a
verified etcd backup and healthy controllers. Verify all Pod templates,
including suspended jobs, AgentBox and inference, no longer request a
Flannel attachment. Retain the inactive `agentbox-primary` definition for
rollback only. Check each NAD plugin chain, Multus default and secondary
selections and live network status. Inspect host-local leases and host
routes. Stop on any unexplained legacy address, attachment or lease.

Keep snapshots on the private operator host. Repeat the Pod checks before
and after each change. Do not publish raw manifests or machine configurations.

Save the Talos manifest before disabling generation. Afterward expect
`05-flannel` to be absent. Compare the saved objects with their live
counterparts, including their managers, UIDs, selectors, images and RBAC.
Require exactly the `flannel` ClusterRole and ClusterRoleBinding, and
`kube-system` ServiceAccount `flannel`, ConfigMap `kube-flannel-cfg` and
DaemonSet `kube-flannel`. Stop on shared ownership or extra consumers.

### Stop generation and withdraw agents

Use the [validated local render and apply procedure](../guides/talos-control-plane-maintenance.md#render-and-validate-the-control-plane-changes)
with the current private input for each node and only the CNI patch.
Do not replay the issuer changes. Work through zimaboard-0, -1, -2,
then acer. Compare the rendered documents to the current machine
configuration without printing secret values. Skip a worker if the
setting is absent and unmanaged there. Require the only effective change
to be the CNI name. Validate with `talosctl validate --mode metal --strict`,
preview with `apply-config --dry-run --mode=no-reboot` and apply the same
validated file to that node with `--mode=no-reboot`. Stop if a reboot or
an unrelated change is required. Verify each node before continuing.

On acer check `get bmc` for Flannel disabled and proxy enabled, the absence
of `05-flannel` and presence of `10-kube-proxy`. Keep a private copy of the
original DaemonSet. Switch only its update strategy to `OnDelete` with a
server preview and UID and resource version tests. Verify no Pod changed.
Add a cumulative `kubernetes.io/hostname` `NotIn` expression to the
existing Linux node affinity term, excluding one more verified hostname
at a time in the same order. Preserve the original expressions. Recheck
the complete previous affinity and identity in each JSON patch. Require
exactly the intended Pod to exit and all remaining Pod UIDs to match.

After each step, recheck the API, Talos, node readiness, routes, MTU,
new sandbox allocation, endpoint coverage, DNS, cross-node Pod and
Service traffic, mTLS allow and deny, storage and the remaining network
controllers. Stop on unexpected changes. After zero desired and current
Flannel agents, remove only the five verified, unshared Flannel objects,
DaemonSet first and RBAC last, using server previews and UID and resource
version preconditions. Check for reappearance and stale CNI files or
routes. Never remove a shared CNI directory or flush host routes.
Record retained inactive files and cleanup needs before kube-proxy work.

### Recover the previous overlay

Stop the rollout. Use the [rollback patch](../../clusters/homelab/talos/patches/cilium-cni-rollback.yaml)
through the same validation path on changed nodes, one at a time.
Confirm Talos generates the original five objects again. Check their
contents and restore the original DaemonSet affinity progressively if
it still exists. Restore its original strategy only after all four agents
are healthy with the intended template. Confirm Flannel routing and
lease state before any separate rollback of Multus delegation. Recheck
the saved connectivity matrix and record the outcome in #2467.

## Stage service replacement

Use the [replacement overlay](../../clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml) after
retiring Flannel. It points Cilium at the authenticated LAN API to avoid
depending on Service translation at startup. Keep the
[Istio settings](https://docs.cilium.io/en/stable/network/servicemesh/istio/)
for host-only socket load balancing and non-exclusive CNI. Policy enforcement
has a separate activation gate. Keep the AgentBox holds in place.

1. Render both chart states. Verify that the diff changes only service
   translation settings, LAN device selection and the API address on
   Cilium components. Apply
   only the reviewed manual Application registration. Require an idle,
   healthy, OutOfSync Application over the successful steady sync. Run the
   [protected preflight](../guides/repo-rules.md#cilium-route-preflight)
   on that registration before syncing. Preserve the exact previous values,
   rollback images and an off-node control-plane snapshot.
2. Check direct authenticated Kubernetes and Talos access over LAN,
   route ownership, API readiness, DNS, ingress, mesh and a cross-node
   Service. Record any dormant host artifacts and verify no active network
   uses them. On each host, check `talosctl get links` and `talosctl get routes`.
   Require exactly one `enp2s0+` match, up, carrying the node's InternalIP
   and the default LAN route. Auto-detection also picked retired tunnel
   interfaces here. Stop if the prefix matches multiple devices or none.
   Do not clear CNI or IPAM directories. Recheck the same
   controllers, Pod identities and coverage immediately before manual sync.
3. Expect [existing connections to break](https://docs.cilium.io/en/stable/network/kubernetes/kubeproxy-free/)
   when the service translator changes. Coordinate writes and preserve QNAP
   mounts and backups. Sync the reviewed revision only. Verify two operator
   replicas recover and both DaemonSets retain their original Pods and
   `OnDelete` strategies. Keep kube-proxy running on all nodes. A spontaneous
   agent restart can load the new ConfigMap. Stop on unexpected Pod changes.
4. Work on one node at a time, workers 0, 1, 2 then acer. Cordon the node,
   replace its agent, verify readiness and then replace its Envoy Pod.
   Check the agent by Pod name on that node. Inspect the following output
   privately.

   ```sh
   kubectl -n kube-system exec "$agent" -c cilium-agent -- cilium-dbg status --verbose
   kubectl -n kube-system exec "$agent" -c cilium-agent -- cilium-dbg service list
   ```

   Require full replacement, the expected LAN device, host-only socket
   translation and matching frontend and backend addresses. Compare the
   Kubernetes Service, DNS and a test NodePort with their ready endpoints.
   Verify the Multus delegate, ambient redirection, strict identity allow
   and deny, fresh TCP and UDP, API, DNS, private ingress and bidirectional
   cross-node traffic. Check new Pod enrollment after uncordoning. Repeat
   the controls before moving on. Keep QNAP writers exclusive.
5. On failure, stop. Keep kube-proxy and LAN access. Restore the reviewed
   steady registration without the replacement overlay, sync the previous
   values and restart only changed agents and Envoy Pods, one at a time in
   reverse order. Prove the prior routes and Service paths before reopening.
   After success, qualify kube-proxy retirement separately. A working
   Service during coexistence cannot by itself prove exclusive ownership.

### Verify the Service backends on each node

Run these checks before and after each agent restart. From the operator
host, set `node` to the Kubernetes node name. Keep the output private.

```sh
set -eu
umask 077
proof="$(mktemp -d)"
lan="$(kubectl get node "$node" -o json | jq -er '
  [.status.addresses[] | select(.type == "InternalIP").address] |
  select(length == 1) | .[0]')"
agent="$(kubectl -n kube-system get pods -l k8s-app=cilium \
  --field-selector "spec.nodeName=$node" -o json | jq -er '
  .items | select(length == 1 and .[0].metadata.deletionTimestamp == null) |
  .[0].metadata.name')"
kubectl -n kube-system exec "$agent" -c cilium-agent -- \
  cilium-dbg status -o json >"$proof/status.json"
kubectl -n kube-system exec "$agent" -c cilium-agent -- \
  cilium-dbg service list -o json >"$proof/services.json"
kubectl get services -A -o json >"$proof/frontends.json"
kubectl get endpointslices -A -o json >"$proof/backends.json"
port="$(kubectl -n traefik get service traefik-private -o json | jq -er '
  .spec | select(.externalTrafficPolicy == "Cluster") |
  [.ports[] | select(.name == "https" and .protocol == "TCP" and .port == 443)
    | .nodePort] | select(length == 1) | .[0] | numbers')"
curl --noproxy '*' --max-time 10 --fail --silent --show-error \
  --connect-to "harbor.stinkyboi.com:443:$lan:$port" \
  https://harbor.stinkyboi.com/api/v2.0/health |
  jq -e '.status == "healthy"' >/dev/null
```

Match each ClusterIP, protocol and port against the agent's Service list.
Check `default/kubernetes`, `kube-system/kube-dns`, both AdGuard DNS Services,
private Traefik and both live test Services. For each port, compare the
active backend IP and port set against Ready, non-terminating EndpointSlice
addresses for the same namespace, Service UID, port name and protocol.
The API's built-in slice has no owner reference. Require its exact name,
Service label and single approved LAN endpoint instead.

Before the first restart, all agents should show replacement disabled.
During the rollout, require the new mode only on completed agents and
the prior mode on the rest. On each converted node, require the HTTPS
NodePort frontend on its LAN address with the matching Traefik backends.
The Service list can display a wildcard frontend. Check
`cilium-dbg bpf lb list -o json` on that agent for the exact LAN address,
protocol, NodePort and backend slots. A wildcard alone is insufficient.
The direct request preserves TLS hostname validation and must return a
healthy Harbor response. Confirm ordinary ingress separately through DNS.
Stop on drift, an unexpected interface, a missing backend or a failed
connection. Refresh the snapshots if an endpoint changed during capture.

## Stage policy audit

Keep Cilium as the sole Service translator. Register
[policy audit](../../clusters/homelab/platform/cilium/values-policy-audit.yaml) last, after the four replacement
files. Keep sync manual. The original audit transition set `enable-policy`
to `default` and `policy-audit-mode` to `true` in `cilium-config`. The
current overlay also enables control-plane labels. For a new installation
verify all four settings before sync. For an existing audit deployment use
the [node identity check](#identify-control-plane-webhook-traffic).
[Audit mode](https://docs.cilium.io/en/stable/security/policy-creation/)
logs L3/L4 policy decisions while forwarding traffic. Existing Istio
authorization remains independent.

1. Verify authenticated LAN recovery, current backups and the Service
   checks above. Require the successful four-file sync, no Flannel or
   kube-proxy, and a Healthy, OutOfSync comparison at current main.
   Manually inventory NetworkPolicies, CNPs and CCNPs. Preserve the
   results privately and repeat immediately before sync. The route job
   checks the prior live config and candidate registration only for this
   transition. Stop for L7 redirects,
   DNS proxy rules or an unreviewed change in the selected workloads.
2. Obtain the [protected audit receipt](../guides/repo-rules.md)
   for that main revision. Verify temporary reader cleanup. Recheck
   the comparison and rendered diff before manually syncing that revision.
   Do not sync the cluster-wide deny manifest.
3. Restart only one Cilium agent at a time. Start on `zimaboard-0`, then
   `zimaboard-1`, `zimaboard-2` and finally `acer`. Confirm the new
   effective settings on each agent. Verify endpoint regeneration, fresh
   cross-node TCP and UDP, identity, API, DNS, Service translation, private
   ingress and storage before advancing. Leave Envoy running.
4. In an isolated test namespace select only test identities. Observe
   `cilium-dbg monitor --type policy-verdict` on the relevant node while
   opening fresh allowed and disallowed connections. Require the intended
   disallowed connection to complete with an audit verdict. Record the
   identity, direction, port and policy in private evidence. Investigate
   unexpected verdicts before adding explicit grants. Include scheduled jobs,
   backup, DNS and control paths. Silence alone cannot establish coverage.
5. Keep enforcement separate. First prove actual denial in isolation
   alongside a successful control, including direct IP and alternate port
   checks. Review each allowlist before expanding the selected scope.

On drift or loss of connectivity, stop. Via LAN, restore the saved
four-file replacement configuration and restart affected agents one at
a time, verifying `enable-policy=never`, the prior Service checks and
storage on each. Reconcile the registration through a reviewed revert.
Do not reintroduce kube-proxy or Flannel for an audit rollback.

### Identify control-plane webhook traffic

On this VXLAN cluster the API server can reach a remote admission webhook
from the control plane's Cilium router address. The receiving agent saw
`remote-node` on TCP 10250. An API server entity rule alone missed that
connection. A blanket remote-node grant would include every worker.

Use [Cilium node selectors](https://docs.cilium.io/en/stable/security/policy/layer3/#node-based)
for this host-network boundary. Keep the filter limited to the control-plane
role. Cilium 1.20.5 [maps remote labels](https://github.com/cilium/cilium/blob/150121410c147fad575ac5dcbce6de923be69042/pkg/node/manager/manager.go#L642-L648)
to the [node source](https://github.com/cilium/cilium/blob/150121410c147fad575ac5dcbce6de923be69042/pkg/labels/labels.go#L172-L176).
A `k8s:` filter dropped the role during the first pilot. The anchored
expression selects the exact key. Check the tunnel identity in both
directions in the Kind trial and on each live agent. A role identifies a node,
not a process. Keep webhook grants limited
to their own service account, port and control-plane caller. Keep ordinary
workload traffic on service account identities.

1. Confirm only `acer` has the empty-valued control-plane role label.
   Require healthy agents, current backups, direct authenticated LAN
   access and the successful five-file audit sync. Save the current
   ConfigMap and agent identities privately. The reviewed diff changes
   only `enable-node-selector-labels` to `true` and `node-labels` to
   `node:^node-role[.]kubernetes[.]io/control-plane$`. Stop for any other delta.
2. Require the [protected route check](../guides/repo-rules.md#cilium-route-preflight)
   for the exact revision and verify temporary reader removal. Sync only
   the compared manual Cilium application. Leave audit enabled.
3. Restart one agent at a time in the audit order above. Leave Envoy
   running. Repeat the connectivity and storage checks after each restart.
   Check the control plane's Cilium address on each worker with
   `cilium-dbg bpf ipcache list`. Inspect its identity labels and ensure
   no worker matches the control-plane selector.
4. Check both operator startup logs for the same node selector settings.
   The [shared ConfigMap](https://docs.cilium.io/en/stable/configuration/)
   can be newer than a running operator. An old leader can report invalid
   node selectors even when the agents already enforce the rules. Identify
   the holder of the `cilium-operator-resource-lock` Lease in `kube-system`.
   If a restart is needed, evict the standby first with a server preview
   and Pod UID and resource version preconditions. Require two Ready
   replicas, a fresh leader lease, correct replacement flags, unchanged
   agents, working DNS and admission before rotating the old leader.
   Stop on failure and keep the healthy controller. Check every Cilium
   policy for `Valid=True` after leadership changes. Final local active
   inspection compares policy UIDs and generations across the check.
5. Before enforcement verify the webhook policy map, then run a server-side
   dry run against the store and observe fresh admission traffic to TCP
   10250. Require a matched allow rule, a Ready store and a scheduled
   refresh. A successful request under audit alone is insufficient.

On failure stop the rollout. Restore the previous audited ConfigMap via
the authenticated LAN, restart only affected agents one at a time, and
repeat the checks. Reconcile a reviewed revert. Preserve the primary CNI,
Service translation and data volumes.

### Verify the effective agent policy mode

Check the agent on each node. A successful ConfigMap sync alone says
nothing about a running process. Set `node` to the node under test.

```sh
set -eu
agent=$(kubectl -n kube-system get pods -l k8s-app=cilium \
  --field-selector "spec.nodeName=$node" -o json |
  jq -er '[.items[] | select(.metadata.deletionTimestamp == null)] |
    select(length == 1) | .[0].metadata.name')
kubectl -n kube-system exec "$agent" -c cilium-agent -- \
  cilium-dbg config --all |
  grep -E '^(EnablePolicy|PolicyEnforcement|PolicyAuditMode)[[:space:]]*:'
kubectl -n kube-system exec "$agent" -c cilium-agent -- \
  cilium-dbg endpoint list -o json |
  jq -e '[.[] | select(.status["external-identifiers"]["cni-attachment-id"])] |
    length > 0 and all(.[]; .status.state == "ready")'
```

On Cilium 1.20.5 require both enforcement fields to read `never` before
restart and `default` after. The two audit entries must agree, changing
from `false` and `Disabled` to `true` and `Enabled`. Verify the pre-restart
values on every remaining node. Check each workload Pod UID and address
against its Ready CiliumEndpoint. Match the observed agent and endpoint
IDs again after any Pod replacement. Stop on partial adoption or missing
endpoints. During rollback require the original values on every node.

Use the isolated workload's current node and endpoint ID to filter
`cilium-dbg monitor --type policy-verdict --related-to "$endpoint"`.
Keep this stream private. Require an audit verdict for the test flow
with the expected direction and destination port, then repeat the
same test during enforcement and require a policy denial. An HTTP error,
DNS failure or unreachable server alone cannot prove a policy decision.

## Qualify enforcement on one node

Cilium 1.20.5 [per-node configuration](https://docs.cilium.io/en/stable/configuration/per-node-config/)
lets the agent read a `CiliumNodeConfig` at startup. The chart's
[`build-config` defaults](https://github.com/cilium/cilium/blob/v1.20.5/cilium-dbg/cmd/build-config.go#L69-L79)
read the shared ConfigMap before the node overrides. Keep
[the audit overlay](../../clusters/homelab/platform/cilium/values-policy-audit.yaml) as the shared baseline during
qualification. Cilium still uses `enable-policy=default`, so enforcement affects
every selected endpoint on the canary, including workloads with existing
NetworkPolicies. Cluster-scoped policy selectors can select its endpoints too.

Run it before the first override and after each agent replacement. Pass
`--enforcing-node zimaboard-0` after the first restart, then repeat the flag
for every enforcing node as the rollout progresses. After rollback remove the
rolled back node from the list. The verifier checks the Harbor registration and
last successful sync, exact live overrides, and the effective agent mode and
realized workload endpoint modes on all four nodes. Results describe the
observed state. Fresh traffic and verdicts establish enforcement.

Keep even temporary test Pods under policy. In a bounded test namespace,
use distinct tokenless ServiceAccounts, a short deadline, memory-only
storage and a verified Harbor image. Select each fixture by namespace,
ServiceAccount and Pod label. For ambient checks, allow only the peer,
its service port and HBONE, and allow the redirected kubelet probe from
`169.254.7.127/32` on the readiness port. For DNS, match CoreDNS and the
exact client in both directions on TCP and UDP 53. Use a separate additive
CoreDNS grant scoped to the test identities. Remove that grant when the
probes finish. Verify the expected SPIFFE identities in the receiving
ztunnel and an explicit refusal for plaintext at the same destination.

Test native policy with two non-mesh fixtures on different nodes serving
the same response on two TCP ports. Allow only one port between the pair
in each direction. In audit mode require both responses, matched allows
on one port and audit verdicts on the other. Under enforcement require
the same allowed responses and explicit denials in both directions on
the other port. Correlate the source and destination addresses, port,
endpoint and peer identity. Remove each fixture and its policy after use.
Check UIDs before cleanup and confirm its endpoint disappeared.

1. From the authenticated LAN, confirm Kubernetes and Talos recovery access,
   the exact current main comparison and latest successful audit sync, QNAP
   backup and recovery readiness, and no pending Cilium operation. Compare
   the live agent DaemonSet with the Harbor chart render. Require `OnDelete`,
   the `config` init container running `cilium-dbg build-config`, and effective
   `default` and audit enabled on every agent. Stop if overrides are already
   present, the audit key cannot be overridden, or another rollout is active.
2. Start on `zimaboard-0` only if its current workload inventory is ready for
   the test. Save the shared ConfigMap, agent and Envoy Pod UIDs, and endpoint
   and workload inventories privately. Review the effective policies in both
   directions and the audit evidence for fresh DNS, API, webhook, ingress,
   mesh, registry and QNAP traffic involving that node. Resolve unexpected
   verdicts for required flows before activation. Leave
   [staged workload default-deny](../../clusters/homelab/platform/cilium/workload-policy/workload-default-deny.yaml) out of this step.
3. Save the following temporary object outside Git. First confirm that
   `kubectl get nodes -l kubernetes.io/hostname=zimaboard-0` returns only the
   current `zimaboard-0` Node. Use `kubectl create --dry-run=server -f` on the
   file, then `kubectl create -f`. Read back the exact selector and defaults.
   An existing object or a wider selector stops the change.

   ```yaml
   apiVersion: cilium.io/v2
   kind: CiliumNodeConfig
   metadata:
     name: homelab-policy-enforcement-zimaboard-0
     namespace: kube-system
   spec:
     nodeSelector:
       matchLabels:
         kubernetes.io/hostname: zimaboard-0
     defaults:
       policy-audit-mode: "false"
   ```

4. Restart only the existing `cilium` DaemonSet Pod on this node by its exact
   name. Resolve it using the node field selector from the
   [effective mode check](#verify-the-effective-agent-policy-mode) and confirm
   its owner UID before deleting it. Leave Envoy and the workload Pods in
   place. Wait for a different Ready agent UID. Confirm its effective
   `default` and audit disabled, with audit enabled and the saved agent and
   Envoy UIDs on all other nodes. Cilium 1.20.5 restores saved endpoint
   options, then resets defaults when `keep-config` is false.
   [Endpoint restore options](https://github.com/cilium/cilium/blob/v1.20.5/pkg/endpoint/endpoint.go#L2676-L2694)
   Require the verifier to pass for restored and new endpoints. Investigate a
   mismatch or roll back the node before proceeding. Observe fresh allowed
   and denied connections. Place the source endpoint
   on the canary for egress and the destination on it for ingress. Repeat
   the denied probe on an audited node and require it to complete with an
   audit verdict. Confirm required flows and record evidence in
   [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

On unexpected denial, regeneration failure or loss of required access, use LAN
recovery to remove only `kube-system/homelab-policy-enforcement-zimaboard-0`.
Restart only the canary's Cilium agent, including a failed replacement if
necessary. Require the shared audit setting on the new process, endpoint
recovery, the comparison probe back in audit, and restored required flows.
Confirm the other agents and the shared ConfigMap against the saved baseline.
One successful node qualifies that node. Keep shared audit enabled while other
nodes remain unqualified.

### Verify registry denials in ambient mode

Start `cilium-dbg monitor --related-to "$endpoint" --type drop --type policy-verdict`
in the Cilium agent on the client node before testing. Use the client's
current Cilium endpoint ID. In the December 24 NORA check, a TCP
connection succeeded locally even
when Cilium dropped the outbound SYN. Require a failed TLS handshake and
an egress deny verdict for the same destination address and port. Check
the resolved addresses for each attempt. For an ambient service, look for
the backend Pod address on TCP 15008. From the same client, verify a
package response through NORA to rule out a general connectivity failure.

## Enable the host firewall

The [enforcement values](../../clusters/homelab/platform/cilium/values-policy-enforcement.yaml)
enable the [Cilium host firewall](https://docs.cilium.io/en/stable/security/host-firewall/).
This loads the host datapath. Host-network Pods share the host identity.
The workload policy does not isolate them. Verify host rules separately.
The current agent handles IPv4 only. Check host IPv6 independently before
claiming registry isolation.

1. Check authenticated LAN access to Kubernetes and each Talos API, recent
   backup and restore Jobs, QNAP canaries and all required service routes.
   Require no active host policies, encryption or unrelated overrides.
   Render all six chart inputs against the pinned Harbor chart. Only
   `enable-host-firewall` in `cilium-config` may change. Keep both DaemonSets
   on `OnDelete` and the Application on manual sync.
2. First qualify one worker with a [per-node override](https://docs.cilium.io/en/stable/configuration/per-node-config/)
   in `kube-system` matching only its hostname. Set only
   `enable-host-firewall: "true"`. Preview the eviction and require the
   current agent UID. Keep Envoy running. On December 21 the first worker
   needed another 44 seconds after readiness to restore the host endpoint.
3. Sync only the reviewed ConfigMap. Verify the shared setting before
   removing the matching temporary override. The running canary already
   has the desired setting. Replace remaining agents serially, control
   plane last. Confirm the host firewall on the LAN uplink, all endpoints
   Ready, workload enforcement in both directions, four reachable nodes,
   service routes, QNAP and direct LAN recovery after each replacement.
4. Stop on unexpected drops or connectivity loss. Before shared sync,
   remove only the canary override and replace that agent. After sync,
   restore the prior setting via a scoped override on the affected node,
   replace its agent and revert the shared change through Git. Check
   recovery before reverting another node. Remove temporary overrides
   once the shared configuration matches.

Apply host policies in a separate change. Host endpoint audit mode is lost
on restart. Never leave a policy that could cut off recovery on restart.
Check node-specific API, kubelet, Talos, tunnel, DNS, time, NFS and registry
flows and preserve the manual emergency path.

### Select worker hosts

The [node label unit](../../IaC/terragrunt-catalog/units/live/kubernetes-node-labels/terragrunt.hcl)
sets `homelab.stuhlmuller.dev/host-policy` to each worker's name. Acer has no
enrollment label. Preserve the separate batch and Renovate capacity labels.
Before apply, require a label-only plan and no concurrent host policy change.
Check the three unique values and confirm no control-plane selection.

On December 21 a hostname policy imported successfully but matched no host.
The [local host endpoint](https://github.com/cilium/cilium/blob/v1.20.5/pkg/endpoint/endpoint.go#L2130-L2150)
filters Kubernetes labels separately from remote node identities. Adding
the hostname to `node-labels` changed the identity cache only. The custom
label appeared on the running host endpoint without an agent restart.
Keep the existing control-plane identity filter.

Check `kubectl get nodes -L homelab.stuhlmuller.dev/host-policy` against
`cilium-dbg endpoint list -o json` on every agent. For identity 1 require the
corresponding `k8s:homelab.stuhlmuller.dev/host-policy` label on each worker.
Require the control-plane role on Acer. Use positive worker selectors and
exclude the control-plane role. Removing an enrollment label removes its
policy coverage. Retire dependent rules explicitly before reverting labels.

### Worker host ingress

The [worker policy](../../clusters/homelab/platform/cilium/workload-policy/worker-host-ingress.yaml)
denies other IPv4 ingress to worker hosts, including host-network Pods.
Keep Talos TCP 50000 available from the management LAN, control plane and
the [dedicated exit connector](../../clusters/homelab/apps/tailscale/cilium-networkpolicy.yaml),
DHCP replies from the gateway, peer VXLAN on UDP 8473, peer ICMP echo
and Cilium TCP 4240. Only the API server and the selected metrics accounts
need kubelet TCP 10250. CoreDNS and the tailnet DNS gateway use the Talos
resolver on UDP and TCP 53. Audit caught the gateway's link-local DNS
request on a worker. This stage leaves host egress and Acer unchanged.
IPv6 can have on-link addresses even without a default route. Check the
[physical uplink](#physical-uplink-ipv6) separately.

For a new worker, first verify its label and endpoint identity. Set
`PolicyAuditMode=Enabled` on only its reserved host endpoint before adding
the name to the selector. Check `audit-ingress` after regeneration. Observe
new policy verdicts with `cilium-dbg monitor -t policy-verdict --related-to`
and the host endpoint ID. Exercise direct and proxied Talos access, kubelet
health, metrics and peer connectivity. Check the exit connector's peer
identity against the Talos grant and verify recovery from a routed client.
Check current storage mounts and
callbacks before enabling any new NFS locking protocol.

Disable audit only after required flows pass. Require the Ready host to
show `ingress`, four reachable nodes and fresh metrics. A LAN request to
the worker's TCP 4240 health endpoint must produce a deny verdict while
peer health remains available. A timeout alone is inconclusive. On failure
restore host audit immediately, narrow the selector to previously qualified
workers and verify recovery. Clear temporary audit mode once safe.

### Worker host egress

The [worker egress policy](../../clusters/homelab/platform/cilium/workload-policy/worker-host-egress.yaml)
requires both a listed ZimaBoard worker label and
`homelab.stuhlmuller.dev/host-egress=worker`.
Keep that second label
absent during registration. Confirm the enrolled worker set stays
unchanged when syncing just this policy. Keep host ingress enforced.

Change `host_egress_workers` in the [live shared stack](../../IaC/homelab/us-west-2/shared/terragrunt.stack.hcl)
for enrollment or rollback. The workflow excludes catalog-only edits.
Confirm the plan selects `kubernetes-node-labels` and check the actual
Node label after apply. Add or remove one worker at a time and preserve
all other enrolled workers. An empty list withdraws all workers.

Before enrolling the worker through the node label unit, verify direct
LAN recovery, the offline cache and a cold pull through Harbor. Compare
the Talos hosts entry with the registry Service and its backend port.
Compare the worker's established API connections in `talosctl netstat`
with `cilium-dbg bpf ipcache list` and `cilium-dbg identity get`.
Require the control-plane role on both the LAN and tunnel identities.
On December 24 Talos used the tunnel for TCP 6443 while Multus used
the LAN address. Only the latter carried `reserved:kube-apiserver`.
Check DNS, NTP, discovery, DHCP, Cilium health and tunnel traffic.
[Host DNS policy](https://docs.cilium.io/en/stable/security/policy/host/)
depends on the Cilium DNS proxy. Pre-pull the agent before any restart.
Recheck QNAP mountd against active mounts and a fresh legacy mount.
UDP 37542 was observed on December 24 and can change. Remove the
rpcbind and mountd grants after the last NFSv3 client migrates.

1. Keep an independent recovery session open. Confirm the worker host
   endpoint carries both labels and the control plane is excluded.
   Audit mode affects existing ingress too and resets on agent restart.
   Use it only in isolation when ingress protection must stay active.
2. Wait for the reserved host endpoint to return to `ready` with policy
   `both`. Check the latest regeneration and fresh policy verdicts.
   In the isolated trial the audit flag changed before the BPF reload,
   and a new connection still received an audit verdict.
3. Check fresh kubelet readiness probes for Istio CNI on TCP 8000 and
   ztunnel on TCP 15021. Both probes failed during the first pilot even
   while the node reported Ready. Require allow verdicts for both agents
   and check for new probe failures after the policy regenerates. Check
   local CoreDNS (8080 and 8181), waypoint and ingress gateway (15021)
   and istiod (8080) when present. Verify their Cilium identities and
   probe ports after upgrades or rescheduling.
   Require new worker connections to the API and trust service on TCP
   6443 and 50001. Verify a denied worker connection to control-plane
   TCP 50000 with an egress deny verdict. Verify direct and proxied
   Talos access to the worker, kubelet, DNS, a cross-node Harbor
   challenge, storage remounts and application health. The isolated
   test covered the node ports and cross-node challenge with synthetic
   services. Production DNS, storage and registry paths need live proof.
4. On failure remove only the worker egress label, reconcile the label
   unit and verify `ingress` remains enforced. Recheck both Talos paths
   using fresh requests. A pre-existing proxy connection stalled in the
   egress-only trial and recovered after rollback and reconnection.

### Control-plane host ingress

The [control-plane policy](../../clusters/homelab/platform/cilium/workload-policy/control-plane-host-ingress.yaml)
selects the control-plane role directly. Confirm only Acer matches and that
its host endpoint carries the role. Keep TCP 50000 and 6443 reachable from
the management LAN. Workers use TCP 50001 for Talos trust and 6443 for the
API. Keep the resolver, DHCP, metrics, connector and peer grants in sync
with their worker equivalents. Host-network clients share a node identity.

For each new API client, mirror its Cilium egress selector on the receiving
host, including namespace, service account and workload labels. Include
short-lived jobs and the dedicated CI proxy. Never infer the full allowlist
from active connections. Before enforcement compare observed API clients
and running endpoint identities with the ingress entries for TCP 6443 in
`cilium-dbg bpf policy get` on the host endpoint. On December 21 all 44
listed running clients matched and the other 61 had no such identity grant.

Sync the worker policy first and the control-plane policy separately.
For a fresh rollout use host audit as above. Audit resets on agent restart.
Verify API readiness, proxied kubelet health, fresh metrics, direct Talos
and Talos through Acer to all workers. Require peer health and a Cilium
deny verdict for LAN TCP 4240 after disabling audit. Check a protected
runner request through the CI proxy independently. If a required path
fails, restore audit on Acer, revert only this policy through Git and
remove the named resource after confirming the rollback. Leave worker
enrollment intact. Verify host egress and IPv6 separately.

### Control-plane host egress

The [control-plane policy](../../clusters/homelab/platform/cilium/workload-policy/control-plane-host-egress.yaml)
requires the role and `homelab.stuhlmuller.dev/host-egress=control-plane`.
Register it without that label. Verify zero matches and a valid policy
before enrolling Acer. Set `control_plane_host_egress` in the
[live shared stack](../../IaC/homelab/us-west-2/shared/terragrunt.stack.hcl)
to `true` for enrollment or `false` for rollback. Require one in-place
label change on Acer. Leave all three worker labels unchanged.

Check every admission and conversion webhook and aggregated API against
its EndpointSlice backend port and Cilium identity. Crossplane is paused.
Review its webhook before resuming it or deleting protected resources.
The three remote nodes share one identity. Confirm peer membership before
granting kubelet and Talos access. Recheck the active DNS upstream and
time server on Acer independently of the workers.

Keep authenticated LAN sessions open to Talos and Kubernetes. Before and
after enrollment verify API readiness, etcd, proxied kubelet and Talos
requests to each worker, fresh metrics and server-side dry runs through
the webhooks. Repeat the worker probe, Harbor, registry denial and QNAP
checks. If a required path fails, remove only the control-plane egress
label, reconcile its owner and confirm ingress remains enforced.

Capture established API sessions privately before enrollment with
`talosctl netstat -6 -p` as well as `-4 -p`. The dual-stack listener
reports IPv4 clients in the IPv6 table. On December 24 Cilium dropped
replies on twelve existing TCP 6443 connections during enrollment.
All eleven client addresses reconnected and kube-state-metrics restarted.
Compare denied reply destinations and ports with the original sessions.
Require fresh connections from affected clients, renewed node leases,
healthy controllers and current Prometheus samples for every node.
Roll back if new sessions fail or clients stay disconnected. Keep
ephemeral client ports closed to new host connections.

### Physical uplink IPv6

The IPv4-only Cilium firewall cannot filter native IPv6 on the LAN.
Use the [worker patch](../../clusters/homelab/talos/patches/worker-lan-ipv6.yaml)
for `enp2s0` and the [control plane patch](../../clusters/homelab/talos/patches/controlplane-lan-ipv6.yaml)
for `enp2s0f0`. Leave loopback, tunnels and Pod interfaces alone. Check
the interface name again after hardware changes or reinstalling Talos.

Before each node, confirm direct IPv4 access and inspect Talos addresses,
routes, resolvers and established sockets. Stop for an IPv6 dependency.
Check actual EndpointSlice addresses as well as Service families. The
headless kubelet Service declares dual stack but had only IPv4 endpoints.

From the repository root set `node` to the node's LAN IPv4 address,
`role` to `worker` or `controlplane`, and `dev` to the verified uplink.
Review the dry run privately. Require only the one interface setting.

```sh
patch=clusters/homelab/talos/patches/${role}-lan-ipv6.yaml
talosctl -e "$node" -n "$node" patch mc --mode=no-reboot --dry-run --patch @"$patch"
talosctl -e "$node" -n "$node" patch mc --mode=no-reboot --patch @"$patch"
talosctl -e "$node" -n "$node" read "/proc/sys/net/ipv6/conf/$dev/disable_ipv6"
talosctl -e "$node" -n "$node" get addresses
```

Require `1`, no IPv6 address on the selected uplink, the original IPv4,
four Talos members, Ready nodes, DNS, registry pulls and healthy kubelet
scrapes. Roll one worker at a time and the control plane last. On failure
stop and apply the matching `-rollback.yaml` with the same checks. On
zimaboard-2 the live flag remained set after the 90-second Talos try
window. Verify `0` explicitly and check link-local and advertised addresses
separately. Router advertisements can arrive later. Recheck after a
reboot before relying on the setting for cold recovery.

### Host egress dependencies

Before restricting a host, compare Cilium connection tracking with
`talosctl -n "$node" netstat -4 -p` and `netstat -6 -p` over the LAN.
Forwarded Pod traffic can share the node address. Match the process and
destination before granting host access. On December 21 all four nodes
had a PID 1 connection to the address of
[Talos discovery](https://docs.siderolabs.com/talos/v1.11/configure-your-talos-cluster/system-configuration/discovery)
on TCP 443. Recheck DNS and `talosctl -n "$node" get members` on every
node. Require all four members after reconnect. Keep the destination
specific and verify IPv6 independently of the IPv4 host policy.

Check `talosctl -n "$node" read /proc/mounts` privately. Record only
`vers`, `proto`, `mountproto`, `mountport` and locking options for NFS.
On December 21, 39 NFSv3 mounts used TCP for data and UDP 37542 for
mountd. Five NFSv4.1 mounts used TCP with remote locking. A TCP 2049
check alone misses [NFSv3 mount negotiation](https://man7.org/linux/man-pages/man5/nfs.5.html).
Recheck QNAP rpcbind and mountd ports after NAS maintenance. Verify a
fresh mount and read on disposable claims for both versions before
moving to another node. Leave existing writer mounts intact.

## Make enforcement persistent

Use the authenticated LAN Kubernetes and Talos paths. Before registering the
[enforcement overlay](../../clusters/homelab/platform/cilium/values-policy-enforcement.yaml), require fresh allowed
and denied probes, service checks, and successful local inspection with all
four nodes listed as enforcing. Retain that evidence and the protected
transition receipts in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).
Save the five-file audit registration, ConfigMap, temporary override
definitions, and agent and Envoy Pod UIDs privately.

Register the reviewed main revision through the normal Application ownership
path. Keep manual sync and `OnDelete` on both DaemonSets. Refresh the
Application comparison and check the live diff before sync. The rendered
change must be limited to `kube-system/cilium-config` changing
`policy-audit-mode` from `"true"` to `"false"`. The Helm render checks that
the other resources, Multus delegation, and node identities match.
`enable-policy` remains `default`, so policy selection continues to determine
which directions enforce on each endpoint. Every active CNI workload endpoint
must have both directions selected.

Use the checkout containing the new registration and its exact compared SHA:

This requires a healthy OutOfSync six-file Harbor comparison above the
successful five-file Harbor audit sync, shared audit enabled, all four exact
overrides, and enforcement on every agent and workload endpoint. A shared
change can take effect on any replacement agent, including an unplanned one.
Stop if any node or required flow has lost its qualification.

Manually sync `platform-cilium` at the verified comparison without pruning.
Verify the ConfigMap now reads `"false"` and all saved agent and Envoy UIDs
match. Run the post-sync check with the full remaining override inventory:

The post-sync check requires a healthy Synced six-file Harbor Application,
shared audit disabled, and enforcement on all four nodes. Remove one exact
temporary override at a time, then restart only that node's Cilium agent.
Wait for its replacement UID and Ready status. Restored endpoints can take
longer than the agent to converge. The first worker needed about 40 more
seconds after agent readiness. Re-run inspection once endpoints regenerate
and omit the removed node from the override flags. Require the other agent
UIDs and all Envoy UIDs to match, confirm fresh allowed and denied traffic
and required services, and record the evidence before continuing. After the
last node, run the same check without any override flags.

If shared activation or cleanup fails, stop and use LAN recovery. Keep the
override definitions until the rollout passes. For a rollback to audit on
just the affected node, first restore the verified enforcing overrides on
every unaffected node whose override was removed. Restore the reviewed
five-file audit registration and manually sync the audit ConfigMap. Remove
only the affected node's override if present and restart only that node's
agent. Verify audit verdicts and required traffic there and continued
enforcement elsewhere before resuming.

## Qualify workload default-deny

[The staged workload policy](../../clusters/homelab/platform/cilium/workload-policy/workload-default-deny.yaml) enables default-deny
in both directions when a Cilium endpoint has its Kubernetes Pod namespace
identity. It contains no grants and combines with existing allow policies.
This applies to conventional Pods in every namespace, including new Jobs and
CronJobs. Host-networked Pods, reserved Cilium identities such as host and
health, and Multus secondary networks are outside this boundary. The policy
takes effect when a Pod identity is assigned. Cilium's temporary
`reserved:init` identity lacks the namespace label.
[Cilium endpoint lifecycle](https://docs.cilium.io/en/stable/security/policy/lifecycle/)

Keep the manifest out of reconciliation until shared enforcement and override
cleanup pass. Run the existing Cilium egress qualification in the disposable
Kind environment. It applies the complete manifest and proves directed
allowlists, both denied directions, a new Job endpoint, and rollback.

Use these checks before live activation.

1. Confirm direct LAN API and Talos recovery, the final permanent enforcement
   inspection, and required service checks. Check the rendered policy with
   `kubectl create --dry-run=server -f` against the approved LAN context.
2. Inventory the rendered Pod templates from workload controllers, hooks,
   one-off Jobs, and CronJobs. Include inactive schedules and future install
   and upgrade hooks. Check their namespace, ServiceAccount, and effective
   ingress and egress grants against their dependencies. Exercise bounded
   representatives of backup and restore, Harbor maintenance, and Renovate
   jobs as applicable. An inventory of running Pods cannot qualify templates
   that have no active endpoints.
3. Qualify a copy scoped to one dedicated test namespace by changing just the
   namespace expression to `In` with that exact name. Use fresh connections
   to prove a newly created unselected Pod and Job are blocked in both
   directions and that a fixture's reviewed explicit grant still works.
   Check the peer, port, and Cilium verdict for each probe. Delete the test
   policy and probe resources after verifying their names and ownership.
4. Use a separate reviewed activation. Verify the live diff adds only the
   approved CCNP and scope the first live step to one qualified workload or
   namespace. Add only qualified scopes and require fresh service and job
   checks after each step. Use the final `Exists` selector only after the
   current scopes and intermittent jobs qualify. There is no agent restart.
   Recheck the direct API, node connectivity, ingress, ambient traffic,
   Harbor pulls, and storage and backup paths.

If a required flow fails, stop scope expansion. Remove only the approved
`workload-default-deny` object for a manual trial, or restore its last
qualified scope through the owning reconciliation path. Verify the exact
object name, UID and ownership before removal. Wait for policy regeneration
and verify the affected flows and job behavior. Existing workload policies
continue to enforce during rollback. Record activation and rollback evidence
in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

### Manual Argo rollout

The [dedicated project and Application](../../clusters/homelab/argocd/self-management/workload-boundary.yaml)
let the parent register a manual child. The project admits the named
cluster policies and excludes all namespaced resources. The destination
namespace does not restrict a cluster policy. The rendered selector does.
Keep sync, pruning, self-healing and retries disabled for this rollout.
Do not apply the raw qualification fixture. It targets every namespace.

The [overlay](../../clusters/homelab/platform/cilium/workload-policy/kustomization.yaml) now renders the full selector.
For the original staged rollout, Home Assistant was first.
It has a single controller, deny-all ingress and only CoreDNS egress.
Check the current main revision, all rendered resources and the
Application diff before syncing. Check the workload and worker selectors
independently. Reject extra grants or pending deletions.

```sh
kubectl kustomize clusters/homelab/platform/cilium/workload-policy
kubectl -n argocd get application workload-boundary -o yaml
argocd app diff workload-boundary
```

After the preflight above, sync only the named policy from the reviewed
main revision. Wait for policy regeneration on all four nodes. Verify the
[Home Assistant frontend](home-assistant.md), DNS from the
Pod, a denied direct registry connection with a Cilium verdict and the
unchanged Pod and PVC identities. Confirm fresh responses after closing
and reopening the port-forward. Do not roll the workload or its volume.

On first activation failure, leave automation disabled and remove only the
new policy after checking its Argo tracking annotation, UID and resource
version. Verify the prior namespace policies and repeat the service checks.
For subsequent steps, restore the last accepted selector. Expand one
qualified scope at a time and record results in the migration issue.

### Expand the namespace list serially

A single review can cover multiple namespaces. The child stays manual.
A full sync at the start would activate every remaining namespace at once.
For a scoped revision use the rendered order. Check each namespace's complete controller set,
chart hooks, policy directions and current service behavior before its step.
Keep the current selector and the policy UID outside Git for rollback.

1. At the reviewed main revision, compare the live policy with the overlay.
   The only allowed change is a suffix of additional namespace names in
   `spec.endpointSelector.matchExpressions[0].values`. Verify the Argo
   tracking ID, `In` operator, namespace key, both deny directions and
   absence of grants. Stop on drift or another pending operation.
2. For each intermediate step, preview an operator JSON patch with
   `kubectl patch ccnp workload-default-deny --type=json --patch-file "$private_patch" --dry-run=server`.
   Test the UID, resource version and exact old selector. Append only the
   next reviewed namespace. Apply that same patch and require both rules
   at all four agents. The manual Application should remain OutOfSync.
3. Check fresh connections before and after each step. Verify AFFiNE's
   frontend and API, Langfuse health, the public connector's cache and
   webhook restrictions, both private DNS paths and Traefik ingress.
   Check existing Pod identities, DNS, storage health and a denied flow.
   On failure stop, test the same preconditions against the new version,
   restore the previous selector and repeat the checks.
4. When one namespace remains, confirm an exact single-namespace diff.
   Sync the named resource through Argo at that main SHA, without pruning.
   Check the final scope and require Synced and Healthy. Operator changes
   during this sequence must never include a namespace outside the render.

### Verify applications with scheduled and admission traffic

Use the same serial procedure for the next five namespaces. Compare the
rendered chart, including hooks, with the live controllers and policies.
For each scheduled backup check the latest Job, its service account and
the next scheduled result. Leave the existing schedules in place.

The [backup component](../../clusters/homelab/components/backup-mtls/kustomization.yaml)
enrolls the scheduled backup Pod in ambient mode. It uses the Pod's existing
`app.kubernetes.io/name` for both the strict mTLS selector and the inbound
deny policy. These jobs serve no clients. Use the component only in an app
with one CronJob, as in Bazarr, Maintainerr, Radarr, Seerr, Sonarr
and Uptime Kuma. The policies also cover enrolled initial backup Pods sharing
that label. Do not recreate completed Jobs to enroll them.

Media PostgreSQL has separate backup and restore schedules. Its
[explicit selectors](../../clusters/homelab/apps/media-postgres/batch-access.yaml)
leave the database listener alone. Recovery uses a local Unix socket.
[Renovate](../../clusters/homelab/apps/renovate/batch-access.yaml) selects only
the primary component in the ambient automation namespace. Keep acceptance
schedules suspended. No new egress is needed.

Before sync, compare rendered CronJobs with the previous revision. Only
the ambient Pod label may change. Check that no Service selects those Pods.
After sync, check the running Job's service account, Cilium enforcement in
both directions and the local ztunnel's HBONE entry with the strict policy
and named inbound deny. Confirm the scheduled Job succeeded and check its
backup or restore result. A short-lived Pod without volume mounts can verify
policy selection but cannot verify a backup. On regression revert the
component or explicit policies in Git, retain Cilium isolation and leave
the original claims, schedules and backup files intact.

- Check the OpenWiki Service over a loopback port-forward and verify its
  public tunnel origin separately. Record any pre-existing DNS gap.
- Request Immich's `/api/server/ping` and verify the reader and database Pods retain their identities.
- Render cert-manager's post-install startup API check with its dedicated
  service account. Verify its policy selects the Job and allows the
  Kubernetes API. Use server-side dry runs for certificate admission.
- Verify ExternalSecret admission with a server-side dry run. Check Ready
  conditions for all managed certificates and ExternalSecrets before and
  after each webhook change. Never include secret material in receipts.

### Verify storage and registry traffic

Continue the same serial expansion through storage and Harbor.
Check both directions on each managed endpoint before changing the
namespace selector. Record the previous selector and resource version.
Use the rollback procedure above on any regression.

- Compare the NFS provisioner chart and the platform storage overlay.
  Check the provisioner and both canary Jobs. The reader and writer
  need mounted files and have no Pod network grants. Confirm both
  scheduled Jobs succeed after the change.
- Render Harbor with its current runtime overrides. Check registry
  health, an authenticated pull, the PostgreSQL backup and scan worker,
  and verify direct registry denials from a workload. Keep the registry
  and its upstream permissions separate from the default-deny selector.

### Verify private media and Gateway traffic

Keep the boundary Application manual. First finish the [media transport
rollout](seerr.md#private-network-policy-and-rollout). Confirm both policy
directions for every running workload before appending either namespace.
Leave inactive clients stopped. A new client requires a reviewed pair of
policies before activation.

1. Append only `envoy-gateway-system`. Confirm the certificate hook's
   dedicated identity has Kubernetes API access before any chart sync.
   Verify controller health, webhook admission, GatewayClass acceptance
   and xDS connectivity for any running proxies. For a staged proxy,
   compare its generated account and labels to both sides of each policy
   without starting it. Verify the existing private route.
2. For `media`, check each active backup and restore template. Config
   backups and local restore fixtures need only their mounted files.
   The database backup uses its own DNS and database grants. Check the
   directory Jobs and paused schedules without starting them. Sync the
   remaining single-namespace difference through Argo. Verify the existing
   Pod and claim UIDs, fresh Seerr requests, both Arr ping routes, Prowlarr,
   PostgreSQL, Deluge and a denied connection with a Cilium verdict.
3. On any regression restore the last verified selector with the same
   resource and identity guards. Keep application rules in place. Verify
   connectivity and both enforcement directions at all four agents.

### Mesh defaults alongside Cilium

The namespace owners for ai, automation, home-assistant, nofx, nora,
openwiki and public-tunnel apply strict peer authentication without a
workload selector. The existing policy names stay in place. The ai
namespace already has an empty ALLOW policy. The tunnel keeps its empty
ALLOW in [the policy file](../../clusters/homelab/apps/public-tunnel/authorizationpolicy.yaml)
read by both Helm and Kustomize. Check both renders with the live
`image.ref` override before sync. The other five use the
[shared mesh default](../../clusters/homelab/components/mesh-default-deny/authorizationpolicy.yaml).
Set the destination namespace in the parent Kustomization. Verify the
render contains one namespace-wide STRICT policy and an empty ALLOW.
Keep per-service grants explicit. A catch-all DENY would override them.

These defaults cover enrolled workloads. AdGuard opts out for DNS
forwarding and retains its Cilium policy. Check both DNS pairs over TCP
and UDP, private service health, OpenWiki through the private gateway and a NORA download after a change. Confirm unchanged pod identities
and preserve the NOFX, OpenClaw and Bulldozer pauses. Before resuming a
paused client, verify its own grants. For rollback restore only the affected
namespace's previous selectors and policy set through its owning Application.

The Deluge Application owns the media namespace defaults. Kagent pairs
its empty `kagent-private` allowlist with namespace STRICT. While these
Applications are held, sync only `PeerAuthentication/default` in each
namespace and `AuthorizationPolicy/mesh-default-deny` in media, without
pruning. Preserve the existing drift and replica counts. Do not enable
ambient on the entire media namespace. Seerr requires strict mTLS even on
port 5055. Check Seerr, Prowlarr, Radarr, Sonarr, both PostgreSQL
instances and scheduled Deluge Jobs before and after reconciliation.

### Controller and ingress exceptions

Cert-manager, External Secrets, Tailscale, monitoring and Traefik use
namespace-wide STRICT and empty ALLOW defaults for enrolled workloads.
The [namespace-derived component](../../clusters/homelab/components/mesh-default-deny-from-namespace/kustomization.yaml)
scopes only the authorization policy when a source also owns cluster
resources or readers elsewhere. Compare both renders and reject changes
to issuers, readers, workloads or credentials.

Cert-manager and External Secrets admission webhooks use API-server TLS
outside ambient. Tailscale forwarding pods remain outside ambient. The
enrolled Prometheus operator accepts API-server TLS on workload port
10250 behind Service port 443. Traefik accepts non-mesh clients on 8000
and 8443 for private ingress, 8080 for Funnel and 9443 for node registry
TLS. Keep TCP 9000 strict. [Ambient kubelet probes](https://istio.io/latest/docs/ambient/usage/networkpolicy/)
use the link-local source `169.254.7.127/32` allowed by NetworkPolicy.
Verify successful readiness and liveness counters increase on both
Traefik Pods without new failures. Apply the workload exceptions before
namespace STRICT and reverse that order on rollback.

After sync verify both Traefik pods, private routes, the registry TLS
challenge, DNS and the [controller checks](#verify-applications-with-scheduled-and-admission-traffic).
Dry-run a Certificate, ExternalSecret and PrometheusRule update. Confirm
both Prometheus admission counters advance without a new fail-open event.
Its webhook uses Ignore, so a successful API response alone is insufficient.

### Protect idle namespaces before use

The workload boundary also covers the default namespace, kube-public,
kube-node-lease, cilium-secrets, github-actions-runner, the isolated Kagent
PostgreSQL recovery namespace, Crossplane, Nix Builder and NOFX. This
prevents a new Pod from inheriting unrestricted access while its service
policies are absent. Node leases and Secret objects are outside the Pod
selector.

Before each addition confirm there are no active Pods or scheduled Jobs.
Keep Crossplane, Nix Builder and NOFX scaled to zero. Preserve the NOFX
quota and the recovery namespace's independent network isolation.
Check the exact selector on all four agents, then recheck the API and
node readiness. Revert only the added scope on failure. Before resuming
any workload, qualify its identity, required peers, DNS and denied flows
separately. Keep an empty allowlist until those dependencies are known.

### Paused clients and offline recovery

Check namespace-only peers even when the client or server is absent.
Recreating the retired Octelium namespace would have granted every Pod in
it access to Bazarr. The [Bazarr policies](../../clusters/homelab/apps/bazarr/reconcile-access.yaml)
restrict Traefik by namespace, Pod label and service account. Verify the
application and backup policies independently.

Extend the same boundary to the AgentBox pilots,
Cordium, Kagent and cilium-check-2467. Preserve zero replicas
and suspended jobs. Failed diagnostic Pods are historical records.
Mastodon's active PostgreSQL and Redis Pods already have bidirectional
isolation. Check their local readiness and the latest successful offline
backup and restore verification before and after enrollment. During recovery, keep
web, streaming and Sidekiq stopped until the recovery checks pass.
Web and Sidekiq allow federation to `mastodon.social` on TCP 443 with
matching TLS SNI. Retain DNS, datastore and SMTP access and deny other
public HTTP and HTTPS destinations.
Exercise a named peer and verify unrelated destinations are denied
before enabling federation.

NetworkPolicy grants are additive. Before reactivating a workspace,
inspect Cordium's generated ws-main policy for public IPv4 and IPv6
grants. Its generator can restore the revoked internet rule. Keep
workspaces offline until the generator preserves the destination
allowlist. Check the [retired media uploader](../guides/media-cloud-backup.md)
remains suspended and its orphan policy has no unrestricted TCP 443
grant. Neither revocation requires deleting storage or restarting a job.

### Complete the workload boundary

Keep automatic sync disabled. Preserve the previous 32-namespace selector,
policy UID and rendered spec outside Git. With the existing serial procedure,
append these namespaces in order before syncing the final revision.

1. Add nora, agentbox-storage and cordium-storage individually. Verify
   cache access, denial of direct upstream traffic, provisioner API
   connectivity and isolated helper identities.
2. Add ai, automation and monitoring individually. Check LiteLLM, the
   latest Renovate and Uptime Kuma backup jobs, admission hooks, metrics
   and alert delivery paths. Keep OpenClaw and suspended schedules stopped.
3. Add tailscale, istio-system, argocd and kube-system individually.
   Check private ingress, mesh readiness, GitOps reconciliation, DNS,
   webhooks and the scheduled Descheduler. Retain direct LAN recovery.

At every step verify all four agents, node readiness and both policy
directions on every managed Pod. Restore the previous selector on any
regression. Once the list equals the live namespace inventory, require
the only remaining difference to be the change from In to Exists on
the Pod namespace label. Sync only workload-default-deny at the reviewed
revision without pruning. Verify both rules on every agent, Argo health
and a new Job with no grants. New workloads must declare their peers,
including DNS where needed, before activation. To roll back, restore the
saved selector with UID and resource version tests and keep automatic
sync disabled until the reviewed revert reconciles.
