---
type: runbook
title: "Talos Control-Plane Maintenance"
description: "Talos Control-Plane Maintenance for the homelab."
tags: [homelab, guides]
generated: { by: "codex", at: "2026-12-27T15:55:12.251Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-27T15:55:12.251Z
sources:
  - id: openwiki-source-9b0614a106ed9d5c1e42b8c9
    resource: repo://clusters/homelab/talos/patches/controlplane-coredns-gitops-ownership.yaml
  - id: openwiki-source-eae1a291efc0caf7241ea399
    resource: repo://clusters/homelab/talos/patches/talos-1.11.6.yaml
---

# Talos Control-Plane Maintenance

This runbook owns repository-backed control-plane maintenance for Talos and
Kubernetes. It covers service-account issuer maintenance and the declared,
still-inactive Talos minor-version and Kubernetes upgrade ladder.

Do not use this runbook to make ad hoc live changes. First express desired
state in this repository, validate the rendered Talos machine config, then
apply that reviewed config through the documented Talos path.

Before maintenance, save a fresh private off-node etcd snapshot with the
[routine backup command](talos-etcd-backup.md). Its integrity check does not
replace a restore drill or persistent-volume backups.

## Current Audit Findings

Verified after the 2026-09-07 Kubernetes maintenance:

- All four nodes are Ready on Kubernetes `v1.34.11` and Talos `v1.11.3`.
- The canonical Kubernetes API and service-account issuer are
  `https://10.1.0.199:6443`.
- The CoreDNS ownership handoff completed before the upgrade, and mounted PVC
  metrics returned. Direct Grafana alert-state verification remains pending.

See the [execution record](kubernetes-1.34.11-maintenance-2026-09-07.md#execution-record)
for acceptance scope and remaining verification limits.

The earlier parent audit reported the following pre-repair state:

- Kubernetes OIDC discovery issuer at that audit:
  `https://10.1.0.216:6443`.
- Canonical Kubernetes API endpoint:
  `https://10.1.0.199:6443`.
- Node versions at that audit: Kubernetes `v1.34.1` and Talos `v1.11.3`.

Treat `10.1.0.216` as stale. The corrected issuer was preserved through the
September 7 upgrade; the findings below remain historical context.

Historical security refresh on 2026-05-25:

- Kubernetes `v1.34.1` is still on a supported upstream minor, but upstream
  `1.34` has newer patch releases. Plan a Kubernetes patch upgrade after
  reading the current `1.34` changelog.
- Talos `v1.11.3` is behind the current Talos security baseline. Sidero's
  CVE-2026-31431 guidance recommends upgrading clusters to Talos `1.12.7` or
  newer, or `1.13.0` or newer. Treat a Talos minor upgrade as a separate
  maintenance change with validated machine config and a node-by-node rollout.

## Desired Service-Account Issuer State

The desired service-account issuer is the canonical Kubernetes API endpoint:

```text
https://10.1.0.199:6443
```

The repository-owned patch fragment lives at
`clusters/homelab/talos/patches/controlplane-service-account-issuer.yaml` and sets:

```yaml
cluster:
  controlPlane:
    endpoint: https://10.1.0.199:6443
  apiServer:
    extraArgs:
      service-account-issuer: https://10.1.0.199:6443
```

This keeps the control-plane endpoint and Kubernetes service-account issuer
aligned. The kube-apiserver `service-account-issuer` value becomes the `iss`
claim in issued service-account tokens and drives service-account issuer
discovery. The rendered control-plane config must also keep `10.1.0.199` in
`cluster.apiServer.certSANs` so clients can verify the canonical endpoint.

The reviewed render below still includes the compatibility SAN from
`clusters/homelab/talos/patches/controlplane-octelium-talos-api.yaml`. That DNS
name belonged to the former Octelium TCP transport.
`clusters/homelab/talos/patches/controlplane-kubernetes-api-san.yaml` replaces the Kubernetes
API SAN list with the canonical `10.1.0.199` address. Both SAN patches use
RFC 6902 list replacement so rerendering an already patched live config stays
idempotent and removes the stale `10.1.0.216` SAN.

Live validation on 2026-09-02 recovered the current control-plane configuration
without resetting Talos, generated a new local `os:admin` client from the
original CA, and saved a fresh etcd snapshot off-node. The SAN-only patch then
validated strictly, applied without a reboot, and appeared on Acer's live Talos
server certificate. Kubernetes readiness and Talos services remained healthy.
See [operator Talos access](#operator-talos-access) for the current transport.

## Render And Validate The Control-Plane Changes

This checkout does not currently contain `.talos/controlplane.yaml` or
`.talos/talosconfig`. Add or restore those files only through the established
secret-safe Talos config workflow. Do not commit Talos secrets, raw certificate
material, private keys, or kubeconfigs.

When `.talos/controlplane.yaml` is available locally, render a candidate config:

```sh
talosctl machineconfig patch .talos/controlplane.yaml \
  --patch @clusters/homelab/talos/patches/controlplane-service-account-issuer.yaml \
  --patch @clusters/homelab/talos/patches/controlplane-kubernetes-api-san.yaml \
  --patch @clusters/homelab/talos/patches/controlplane-octelium-talos-api.yaml \
  --output /private/tmp/controlplane-access.yaml

yq -e '
  .cluster.controlPlane.endpoint == "https://10.1.0.199:6443" and
  (.cluster.apiServer.certSANs | length == 1) and
  .cluster.apiServer.certSANs[0] == "10.1.0.199" and
  .cluster.apiServer.extraArgs."service-account-issuer" ==
    "https://10.1.0.199:6443" and
  (.machine.certSANs | length == 1) and
  .machine.certSANs[0] == "talos-api.homelab.local.stinkyboi.com"
' /private/tmp/controlplane-access.yaml
```

Validate before any live apply:

```sh
talosctl validate \
  --config /private/tmp/controlplane-access.yaml \
  --mode metal \
  --strict
```

Review the rendered config and confirm the only intended control-plane changes
are:

- `cluster.controlPlane.endpoint: https://10.1.0.199:6443`
- `cluster.apiServer.certSANs` includes `10.1.0.199`
- `cluster.apiServer.extraArgs.service-account-issuer:
  https://10.1.0.199:6443`
- `machine.certSANs` includes `talos-api.homelab.local.stinkyboi.com`

## Apply Sequence For Issuer Drift

Do not run these commands until the rendered config has passed validation and
the operator has explicitly approved the live Talos apply sequence.
Verify [direct LAN Talos access](#operator-talos-access) and the [local
Kubernetes context](homelab-onboarding.md#operator-kubernetes-access) before
starting this sequence.

1. Confirm every node, non-terminal Pod, the API, and etcd are healthy with
   read-only commands:

   ```sh
   set -euo pipefail
   kubectl get nodes -o wide
   kubectl wait --for=condition=Ready node --all --timeout=1m
   kubectl wait --for=condition=Ready pod --all --all-namespaces \
     --field-selector "status.phase!=Succeeded,status.phase!=Failed" \
     --timeout=1m
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     get services -o json | jq -se '
       map(select(.metadata.id != "dashboard")) as $services
       | ($services | length) > 0 and
         all($services[];
           .spec.running == true and .spec.healthy == true and
           .spec.unknown == false)
     '
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     etcd status
   ```

2. Apply the validated rendered config to the Acer control-plane node:

   ```sh
   set -euo pipefail
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     apply-config --dry-run \
     --file /private/tmp/controlplane-access.yaml

   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     apply-config --mode=reboot \
     --file /private/tmp/controlplane-access.yaml
   ```

3. Watch the control plane recover:

   ```sh
   set -euo pipefail
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     get services -o json | jq -se '
       map(select(.metadata.id != "dashboard")) as $services
       | ($services | length) > 0 and
         all($services[];
           .spec.running == true and .spec.healthy == true and
           .spec.unknown == false)
     '

   kubectl wait --for=condition=Ready node/acer --timeout=10m
   kubectl wait --for=condition=Ready node --all --timeout=1m
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     etcd status
   ```

   Do not require cluster-wide Pod readiness between the Acer reboot and the
   first worker reboot. Talos 1.11 switches the only accepted issuer at once,
   so worker CNI credentials minted by the old issuer can reject API requests
   until that worker reboots. Continue only when every Node is Ready, Acer's
   services and etcd are healthy, and every unready workload is positively
   traced to old-issuer CNI authorization on an unrebooted worker. Stop on any
   unrelated or unexplained failure.

4. Verify issuer discovery no longer reports `10.1.0.216`:

   ```sh
   kubectl get --raw /.well-known/openid-configuration
   ```

   Expected issuer:

   ```json
   {"issuer":"https://10.1.0.199:6443"}
   ```

5. Refresh local kubeconfig only after the API is healthy:

   ```sh
   set -euo pipefail
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     kubeconfig ~/.kube/config --force

   kubectl config set-cluster homelab --server=https://10.1.0.199:6443
   ```

6. Reboot workers one at a time in this order: `zimaboard-2`, `zimaboard-1`,
   `zimaboard-0`. Before each reboot, require every Node, Acer's services and
   etcd, and the target worker's Talos services to be healthy. Start with an
   empty allowlist, then add only Pods whose Events or logs positively trace
   their failure to old-issuer credentials on workers that have not rebooted:

   ```sh
   set -euo pipefail
   node_name=zimaboard-2
   case "$node_name" in
     zimaboard-0) node_ip=10.1.0.200 ;;
     zimaboard-1) node_ip=10.1.0.201 ;;
     zimaboard-2) node_ip=10.1.0.202 ;;
     *) echo "unsupported worker: $node_name" >&2; exit 1 ;;
   esac
   approved_unready_pods='[]'

   services_healthy() {
     talosctl --talosconfig .talos/talosconfig \
       --endpoints 10.1.0.199 \
       --nodes "$1" \
       get services -o json | jq -se '
         map(select(.metadata.id != "dashboard")) as $services
         | ($services | length) > 0 and
           all($services[];
             .spec.running == true and .spec.healthy == true and
             .spec.unknown == false)
       '
   }

   kubectl wait --for=condition=Ready node --all --timeout=1m
   services_healthy 10.1.0.199
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     etcd status
   services_healthy "$node_ip"

   kubectl get pods --all-namespaces -o json | jq -e \
     --argjson approved "$approved_unready_pods" '
       ($approved | arrays) as $expected
       | [.items[]
        | select(.status.phase != "Succeeded" and .status.phase != "Failed")
        | select((.status.conditions // [] |
            any(.type == "Ready" and .status == "True")) | not)
        | "\(.metadata.namespace)/\(.metadata.name)" +
          "@\(.metadata.uid)@" +
          "\(.spec.nodeName // "<unbound>")"] as $actual
       | ($expected | all(.[]; type == "string")) and
         (($expected | unique | length) == ($expected | length)) and
         (($actual | sort) == ($expected | sort))
     '

   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes "$node_ip" \
     reboot --wait --timeout=10m

   kubectl wait --for=condition=Ready "node/$node_name" --timeout=10m
   kubectl wait --for=condition=Ready pod --all --all-namespaces \
     --field-selector \
       "spec.nodeName=$node_name,status.phase!=Succeeded,status.phase!=Failed" \
     --timeout=10m
   ```

   Set `node_name` in the order above; the `case` statement derives its address
   from the [worker address table](#remote-worker-reboot). This is the issuer
   cutover's narrow degraded-state exception to the normal worker reboot
   preflight.
   Rebuild `approved_unready_pods` before every worker; never carry names
   forward without fresh evidence. Each entry uses
   `namespace/name@pod-UID@node`; use `<unbound>` only when `spec.nodeName` is
   empty. Accept direct CNI `Unauthorized` errors or dependents whose failure
   traces to such a CNI error on an unrebooted worker. Missing or different
   evidence is an unrelated failure and stops the sequence. Also stop if the
   reboot or target-local readiness gate fails.
   The sequence recreates worker-bound projected tokens. Keep `zimaboard-0`
   until last in this sequence.

7. After `zimaboard-0`, restore the normal global gates:

   ```sh
   set -euo pipefail
   kubectl wait --for=condition=Ready node --all --timeout=1m
   kubectl wait --for=condition=Ready pod --all --all-namespaces \
     --field-selector "status.phase!=Succeeded,status.phase!=Failed" \
     --timeout=10m
   ```

## Issuer Apply Risks

- A malformed control-plane config can interrupt the only control-plane node.
- If the rendered config accidentally changes cluster secrets, the node can
  lose trust with the existing cluster. Never regenerate secrets for this fix.
- If `certSANs` omits `10.1.0.199`, clients may fail TLS verification after the
  endpoint correction.
- Talos v1.11 cannot configure both the old and new service-account issuers for
  a non-disruptive transition. Existing projected tokens minted with the stale
  issuer fail authentication until kubelet rotates them. The sequence therefore
  reboots Acer with the apply and then each worker to recreate every projected
  token. Stop if any readiness gate fails; do not rely on eventual rotation.
- Do not use `talosctl patch machineconfig` or `talosctl edit machineconfig`.
  Emergency recovery also requires a repository-owned patch, rendered config,
  and validation before applying through the documented path.

## Operator Talos Access

Use Talos mutual TLS with a current private `.talos/talosconfig` and the
direct endpoint `10.1.0.199:50000`. From off-LAN, use the same endpoint only
after the client has accepted the approved Tailscale subnet route and the
authenticated Talos check succeeds. If the route is unavailable, use a
workstation on the homelab LAN. The Tailscale Kubernetes API proxy serves CI
Kubernetes requests separately.

Before an upgrade, verify the direct path from a LAN workstation:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes 10.1.0.199,10.1.0.200,10.1.0.201,10.1.0.202 \
  version
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 --nodes 10.1.0.199 etcd status
```

Expect all four server versions and a healthy etcd member. Use
`talosctl --insecure` only for a node confirmed to be in maintenance mode
before it accepts machine configuration. If a configured node cannot be
reached with valid local credentials, use the reviewed recovery procedure
for that node.

The former `talos-api.homelab` and `talos-api-ci.homelab` transports are part of
the [Octelium retirement](https://github.com/Stuhlmuller/homelab/issues/2307).

## Degraded zimaboard-0 recovery

Use this path for the December 1 worker stall when Talos remains reachable,
Kubernetes has lost the worker heartbeat, and Maintainerr returns HTTP 502.
The worker showed severe memory and I/O pressure, including a deep eMMC queue.
The workload that triggered the pressure remains unconfirmed.

From a trusted operator host with authenticated Talos and Kubernetes access,
Git, jq, SQLite, curl, and access to the private Maintainerr URL:

Preflight checks the worker, its three peers, and Maintainerr's retained local
volume. It refuses SQLite sidecars, reads the database twice, compares the
copies, and runs SQLite integrity_check. Keep the printed private copy path
secure because the database contains integration credentials. The recovery
command requires the script from reviewed main and takes a fresh copy before
requesting one authenticated Talos reboot. It retains the original volume and
does not reset the node or evict workloads. Matching new boot IDs in Talos and
Kubernetes confirm the previous writers stopped. Recovery then checks worker
and Deployment readiness plus HTTP 200 from the private health and UI routes.

If the node fails to reboot or the SQLite capture fails, retain the original
volume and stop. Diagnose the failed step before another reboot or a restore.
For a database restore, use the [Maintainerr recovery
procedure](maintainerr.md#storage-and-recovery).

## Remote Worker Reboot

When physical access is unavailable and a ZimaBoard needs a restart, first
verify [authenticated Talos access](#operator-talos-access) to the target.
Reboot only one exact node at a time:

| Node | Talos address |
| --- | --- |
| `zimaboard-0` | `10.1.0.200` |
| `zimaboard-1` | `10.1.0.201` |
| `zimaboard-2` | `10.1.0.202` |

Select one worker, confirm its Talos API answers, and require every node and
non-terminal pod to be ready before reboot:

```sh
node_name=zimaboard-0
case "$node_name" in
  zimaboard-0) node_ip=10.1.0.200 ;;
  zimaboard-1) node_ip=10.1.0.201 ;;
  zimaboard-2) node_ip=10.1.0.202 ;;
  *) echo "unsupported worker: $node_name" >&2; exit 1 ;;
esac

talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes "$node_ip" \
  get services

kubectl wait --for=condition=Ready node --all --timeout=1m &&
  kubectl wait --for=condition=Ready pod --all --all-namespaces \
    --field-selector "status.phase!=Succeeded,status.phase!=Failed" \
    --timeout=1m
```

If either preflight wait fails, do not reboot. This routine runbook does not
cover degraded-state maintenance; recover the unavailable node or workload
through its reviewed repository-owned path, or add that path first, then repeat
the preflight.

Only after preflight succeeds, reboot and require fresh node and cluster-wide
workload readiness, including unbound `Pending` replacements:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes "$node_ip" \
  reboot --wait

kubectl wait --for=condition=Ready "node/$node_name" --timeout=10m
kubectl wait --for=condition=Ready pod --all --all-namespaces \
  --field-selector "status.phase!=Succeeded,status.phase!=Failed" \
  --timeout=10m
```

If either readiness check times out, do not reboot another worker. Inspect the
affected pods with `kubectl get pods -A -o wide`, then use the workload's
repository-backed recovery path; do not delete, restart, or patch live pods by
hand.

If a normal reboot completes but the node remains stuck and the Talos API still
answers, retry the reboot with `--mode=powercycle`. Never add `--insecure` for
an already configured node. If authenticated Talos access is unavailable,
stop; physical intervention is required.

### Degraded Recovery: Issuer-Cutover Resource Stall

This dated exception covers the 2026-09-02 issuer cutover only. CNI
authentication failures caused restart and termination churn; memory, eMMC,
and NFS I/O then wedged the `zimaboard-1` kubelet. `zimaboard-2` showed severe
pressure and a simultaneous kubelet stall, but its exact cause is unverified.
Acer and `zimaboard-0` remained healthy. API-deleted NFS Pods may still be
executing on an unreachable worker, so its reboot is also writer fencing. Do
not restore it in place, force-delete Pods, or touch PVCs.

Recover `zimaboard-1` first. Run the Talos recovery blocks for `zimaboard-2`
only after every `zimaboard-1` postflight passes. The self-contained preflight
validates the healthy cluster first, then preserves but stops Cordium Workspace
`v64` through
[Cordium's native lifecycle command](https://octelium.com/docs/cordium/latest/use/cli).
Its Kubernetes resource name is `ws-v64`. The gate rejects an ephemeral
Workspace, preserves the exact bound PVC, waits for the controller-owned
ConfigMap, Service, and Deployment to disappear, and allows only zero-replica
remnants or deleting Pods. It never scales or deletes Kubernetes resources
directly.

No worker reboot was submitted before this incident path was added; stop if an
earlier reboot request might still be outstanding. Set the private snapshot
path, select one target, then run this preflight and one-shot reboot exactly
once:

```bash
set -euo pipefail
snapshot_file=/path/to/recent-off-node-etcd-snapshot.db
node_name=zimaboard-1
workspace_name=v64
workspace_resource=ws-v64

case "$node_name" in
  zimaboard-1)
    node_ip=10.1.0.201
    healthy_nodes=(acer zimaboard-0)
    healthy_ips=(10.1.0.199 10.1.0.200)
    ;;
  zimaboard-2)
    node_ip=10.1.0.202
    healthy_nodes=(acer zimaboard-0 zimaboard-1)
    healthy_ips=(10.1.0.199 10.1.0.200 10.1.0.201)
    ;;
  *) echo "unsupported recovery target: $node_name" >&2; exit 1 ;;
esac
attempt_dir="/private/tmp/$node_name.recovery-attempt"

services_healthy() {
  talosctl --talosconfig .talos/talosconfig \
    --endpoints "$1" --nodes "$1" get services -o json | jq -se '
      map(select(.metadata.id != "dashboard")) as $services
      | ($services | length) > 0 and
        all($services[];
          .spec.running == true and .spec.healthy == true and
          .spec.unknown == false)
    '
}

recovery_preflight() {
  test -s "$snapshot_file"
  test ! -e "$attempt_dir"
  for healthy_node in "${healthy_nodes[@]}"; do
    kubectl wait --for=condition=Ready \
      "node/$healthy_node" --timeout=1m
  done
  kubectl get lease -n kube-node-lease "${healthy_nodes[@]}" -o json |
    jq -e --argjson expected "${#healthy_nodes[@]}" \
      --argjson now "$(date -u +%s)" '
        (.items | length) == $expected and
        all(.items[];
          ($now - (.spec.renewTime |
            sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601)) as $age
          | $age >= 0 and $age < 60)
      '
  for healthy_ip in "${healthy_ips[@]}"; do
    services_healthy "$healthy_ip"
  done
  talosctl --talosconfig .talos/talosconfig \
    --endpoints 10.1.0.199 --nodes 10.1.0.199 etcd status
  if [[ "$node_name" == zimaboard-2 ]]; then
    prerequisite_file=/private/tmp/zimaboard-1.recovery-attempt/complete.boot-id
    test -s "$prerequisite_file"
    prerequisite_boot_id="$(talosctl \
      --talosconfig .talos/talosconfig \
      --endpoints 10.1.0.201 --nodes 10.1.0.201 \
      read /proc/sys/kernel/random/boot_id | tr -d '\n')"
    test -n "$prerequisite_boot_id"
    test "$prerequisite_boot_id" = \
      "$(tr -d '\n' <"$prerequisite_file")"
  fi
  kubectl get node "$node_name" -o json | jq -e '
    any(.status.conditions[];
      .type == "Ready" and .status == "Unknown")
  '
  talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" get services -o json |
    jq -se '
      map({key: .metadata.id, value: .spec}) | from_entries as $services
      | ["apid", "machined", "containerd", "cri"] as $required
      | all($required[];
          . as $name
          | $services[$name].running == true and
            $services[$name].healthy == true and
            $services[$name].unknown == false)
    '
}

workspace_json="$(cordium get ws "$workspace_name" \
  --domain stinkyboi.com -o json)"
jq -e --arg name "$workspace_name" '
  .metadata.name == $name and (.spec.isEphemeral // false) == false
' <<<"$workspace_json"
workspace_uid="$(jq -er '.metadata.uid | select(length > 0)' \
  <<<"$workspace_json")"
workspace_pvc="ws-$workspace_uid"
pvc_json="$(kubectl get pvc "$workspace_pvc" -n cordium -o json)"
pvc_uid="$(jq -er '
  select(.status.phase == "Bound") | .metadata.uid | select(length > 0)
' <<<"$pvc_json")"
pvc_volume="$(jq -er '.spec.volumeName | select(length > 0)' \
  <<<"$pvc_json")"

cordium_workspace_stopped() {
  cordium get ws "$workspace_name" --domain stinkyboi.com -o json |
    jq -e --arg uid "$workspace_uid" '
      .metadata.uid == $uid and .status.state == "STOPPED"
    ' &&
    kubectl get configmap,deploy,rs,pod,pvc,service -n cordium -o json |
      jq -e --arg resource "$workspace_resource" \
        --arg uid "$workspace_uid" --arg pvc "$workspace_pvc" \
        --arg pvc_uid "$pvc_uid" --arg volume "$pvc_volume" '
          ([.items[]
            | select(.kind == "ConfigMap" and
                .metadata.name == $resource)] | length == 0) and
          ([.items[]
            | select(.kind == "Deployment" and
                .metadata.name == $resource)] | length == 0) and
          ([.items[]
            | select(.kind == "Service" and
                .metadata.name == $resource)] | length == 0) and
          ([.items[]
            | select(.kind == "ReplicaSet" and
                .metadata.labels["octelium.com/workspace-uid"] == $uid)
            | select((.spec.replicas // 0) != 0 or
                (.status.replicas // 0) != 0 or
                (.status.readyReplicas // 0) != 0)] | length == 0) and
          ([.items[]
            | select(.kind == "Pod" and
                .metadata.labels["octelium.com/workspace-uid"] == $uid)
            | select(.metadata.deletionTimestamp == null)
            | select(.status.phase != "Succeeded" and
                .status.phase != "Failed")] | length == 0) and
          ([.items[]
            | select(.kind == "PersistentVolumeClaim" and
                .metadata.name == $pvc and .metadata.uid == $pvc_uid and
                .spec.volumeName == $volume and
                .status.phase == "Bound")] | length == 1)
        '
}

recovery_preflight
if [[ "$node_name" == zimaboard-1 ]]; then
  workspace_state="$(cordium get ws "$workspace_name" \
    --domain stinkyboi.com -o json |
    jq -er --arg uid "$workspace_uid" '
      select(.metadata.uid == $uid) | .status.state
    ')"
  case "$workspace_state" in
    STOPPING_REQUEST | STOPPING | STOPPED) ;;
    *) cordium stop "$workspace_name" --domain stinkyboi.com ;;
  esac
fi
for attempt in {1..30}; do
  if cordium_workspace_stopped; then
    break
  fi
  ((attempt < 30)) || {
    echo "Cordium workspace did not stop safely" >&2
    exit 1
  }
  sleep 10
done
recovery_preflight
cordium_workspace_stopped

umask 077
mkdir "$attempt_dir"
boot_id_file="$attempt_dir/boot-id.before"
start_file="$attempt_dir/start-epoch"
talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" \
  read /proc/sys/kernel/random/boot_id >"$boot_id_file"
date -u +%s >"$start_file"
test -s "$boot_id_file"
test -s "$start_file"

talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" \
  reboot --mode=default --wait --timeout=10m
```

If the reboot times out, do not submit another reboot or immediately power
cycle. First select the same `node_name` and run this five-minute identity
gate. It fails closed if the node becomes unreachable or its boot ID changes:

```bash
set -euo pipefail
node_name=zimaboard-1
case "$node_name" in
  zimaboard-1)
    node_ip=10.1.0.201
    healthy_nodes=(acer zimaboard-0)
    healthy_ips=(10.1.0.199 10.1.0.200)
    ;;
  zimaboard-2)
    node_ip=10.1.0.202
    healthy_nodes=(acer zimaboard-0 zimaboard-1)
    healthy_ips=(10.1.0.199 10.1.0.200 10.1.0.201)
    ;;
  *) echo "unsupported recovery target: $node_name" >&2; exit 1 ;;
esac

services_healthy() {
  talosctl --talosconfig .talos/talosconfig \
    --endpoints "$1" --nodes "$1" get services -o json | jq -se '
      map(select(.metadata.id != "dashboard")) as $services
      | ($services | length) > 0 and
        all($services[];
          .spec.running == true and .spec.healthy == true and
          .spec.unknown == false)
    '
}

boot_id_file="/private/tmp/$node_name.recovery-attempt/boot-id.before"
test -s "$boot_id_file"
old_boot_id="$(tr -d '\n' <"$boot_id_file")"
for attempt in {1..30}; do
  current_boot_id="$(talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" \
    read /proc/sys/kernel/random/boot_id | tr -d '\n')"
  test -n "$current_boot_id"
  test "$current_boot_id" = "$old_boot_id"
  ((attempt == 30)) || sleep 10
done
kubectl get node "$node_name" -o json | jq -e '
  any(.status.conditions[];
    .type == "Ready" and .status == "Unknown")
'
for healthy_node in "${healthy_nodes[@]}"; do
  kubectl wait --for=condition=Ready \
    "node/$healthy_node" --timeout=1m
done
kubectl get lease -n kube-node-lease "${healthy_nodes[@]}" -o json |
  jq -e --argjson expected "${#healthy_nodes[@]}" \
    --argjson now "$(date -u +%s)" '
      (.items | length) == $expected and
      all(.items[];
        ($now - (.spec.renewTime |
          sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601)) as $age
        | $age >= 0 and $age < 60)
    '
for healthy_ip in "${healthy_ips[@]}"; do
  services_healthy "$healthy_ip"
done
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 --nodes 10.1.0.199 etcd status
if [[ "$node_name" == zimaboard-2 ]]; then
  prerequisite_file=/private/tmp/zimaboard-1.recovery-attempt/complete.boot-id
  test -s "$prerequisite_file"
  prerequisite_boot_id="$(talosctl \
    --talosconfig .talos/talosconfig \
    --endpoints 10.1.0.201 --nodes 10.1.0.201 \
    read /proc/sys/kernel/random/boot_id | tr -d '\n')"
  test -n "$prerequisite_boot_id"
  test "$prerequisite_boot_id" = \
    "$(tr -d '\n' <"$prerequisite_file")"
fi
kubectl get node "$node_name" -o json | jq -e '
  any(.status.conditions[];
    .type == "Ready" and .status == "Unknown")
'
final_boot_id="$(talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" \
  read /proc/sys/kernel/random/boot_id | tr -d '\n')"
test -n "$final_boot_id"
test "$final_boot_id" = "$old_boot_id"
```

Only a fully passing identity gate permits a physical power-cycle of the exact
selected worker; the power event fences its stale NFS writers. If the boot ID
changed, run postflight. If any read failed, wait and inspect the physical node
instead of assuming the reboot stalled. After the reboot or physical recovery,
select the same `node_name` and run the postflight:

```bash
set -euo pipefail
node_name=zimaboard-1

case "$node_name" in
  zimaboard-1)
    node_ip=10.1.0.201
    allowed_unrecovered_node=zimaboard-2
    ;;
  zimaboard-2)
    node_ip=10.1.0.202
    allowed_unrecovered_node=
    ;;
  *) echo "unsupported recovery target: $node_name" >&2; exit 1 ;;
esac

attempt_dir="/private/tmp/$node_name.recovery-attempt"
boot_id_file="$attempt_dir/boot-id.before"
start_file="$attempt_dir/start-epoch"
complete_file="$attempt_dir/complete.boot-id"
test -s "$boot_id_file"
test -s "$start_file"
old_boot_id="$(tr -d '\n' <"$boot_id_file")"
new_boot_id="$(talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" \
  read /proc/sys/kernel/random/boot_id | tr -d '\n')"
test -n "$new_boot_id"
test "$new_boot_id" != "$old_boot_id"

talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" get services -o json |
  jq -se '
    map(select(.metadata.id != "dashboard")) as $services
    | ($services | length) > 0 and
      all($services[];
        .spec.running == true and .spec.healthy == true and
        .spec.unknown == false)
  '
kubectl wait --for=condition=Ready "node/$node_name" --timeout=10m
kubectl get lease -n kube-node-lease "$node_name" -o json |
  jq -e --argjson now "$(date -u +%s)" '
    ($now - (.spec.renewTime |
      sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601)) as $age
    | $age >= 0 and $age < 60
  '
kubectl wait --for=condition=Ready pod --all --all-namespaces \
  --field-selector \
    "spec.nodeName=$node_name,status.phase!=Succeeded,status.phase!=Failed" \
  --timeout=10m

observation_start_epoch="$(date -u +%s)"
pods_json="$(kubectl get pods --all-namespaces -o json)"
restart_baseline="$(jq -c --arg node "$node_name" '
  [.items[]
   | select(.spec.nodeName == $node)
   | select(.status.phase != "Succeeded" and
       .status.phase != "Failed")
   | . as $pod
   | (((.status.initContainerStatuses // []) |
       map({kind: "init", status: .})) +
      ((.status.containerStatuses // []) |
       map({kind: "app", status: .})))[]
   | {key: "\($pod.metadata.uid)/\(.kind)/\(.status.name)",
      restarts: .status.restartCount}]
' <<<"$pods_json")"
for sample in {1..31}; do
  pods_json="$(kubectl get pods --all-namespaces -o json)"
  jq -e '
    [.items[]
     | select((.spec.nodeName // "") == "" or
         .spec.nodeName == "zimaboard-1")
     | select(.metadata.labels["octelium.com/component"] ==
         "workspace")
     | select(.metadata.deletionTimestamp == null)
     | select(.status.phase != "Succeeded" and
         .status.phase != "Failed")]
    | length == 0
  ' <<<"$pods_json"
  current_restarts="$(jq -c --arg node "$node_name" \
    --argjson cutoff "$observation_start_epoch" '
      [.items[]
       | select(.spec.nodeName == $node)
       | select(.status.phase != "Succeeded" and
           .status.phase != "Failed")
       | . as $pod
       | (((.status.initContainerStatuses // []) |
           map({kind: "init", status: .})) +
          ((.status.containerStatuses // []) |
           map({kind: "app", status: .})))[]
       | {key: "\($pod.metadata.uid)/\(.kind)/\(.status.name)",
          restarts: .status.restartCount,
          new_oom:
            (.status.lastState.terminated.reason == "OOMKilled" and
             ((.status.lastState.terminated.finishedAt |
               sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601) >= $cutoff))}]
    ' <<<"$pods_json")"
  jq -en --argjson baseline "$restart_baseline" \
    --argjson current "$current_restarts" '
      (($baseline | map({key, restarts}) | sort_by(.key)) ==
       ($current | map({key, restarts}) | sort_by(.key))) and
      all($current[]; .new_oom == false)
    '

  meminfo="$(talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" read /proc/meminfo)"
  mem_total_kib="$(awk '$1 == "MemTotal:" {print $2}' <<<"$meminfo")"
  mem_available_kib="$(awk \
    '$1 == "MemAvailable:" {print $2}' <<<"$meminfo")"
  blocked="$(talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" read /proc/stat |
    awk '$1 == "procs_blocked" {print $2}')"
  memory_full_avg60="$(talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" read /proc/pressure/memory |
    awk '$1 == "full" {sub("avg60=", "", $3); print $3}')"
  io_full_avg60="$(talosctl --talosconfig .talos/talosconfig \
    --endpoints "$node_ip" --nodes "$node_ip" read /proc/pressure/io |
    awk '$1 == "full" {sub("avg60=", "", $3); print $3}')"

  [[ "$mem_total_kib" =~ ^[0-9]+$ ]]
  [[ "$mem_available_kib" =~ ^[0-9]+$ ]]
  [[ "$blocked" =~ ^[0-9]+$ ]]
  [[ "$memory_full_avg60" =~ ^[0-9]+([.][0-9]+)?$ ]]
  [[ "$io_full_avg60" =~ ^[0-9]+([.][0-9]+)?$ ]]
  ((mem_available_kib * 5 > mem_total_kib))
  ((blocked == 0))
  awk -v memory="$memory_full_avg60" -v io="$io_full_avg60" \
    'BEGIN { exit !(memory < 1 && io < 1) }'
  ((sample == 31)) || sleep 60
done

kubectl get pods --all-namespaces -o json |
  jq -e --arg allowed "$allowed_unrecovered_node" '
    [.items[]
     | select(.status.phase != "Succeeded" and
         .status.phase != "Failed")
     | select((.status.conditions // [] |
         any(.type == "Ready" and .status == "True")) | not)
     | select($allowed == "" or .spec.nodeName != $allowed)]
    | length == 0
  '
kubectl get events --all-namespaces -o json |
  jq -e --argjson cutoff "$observation_start_epoch" '
    [.items[]
     | (.series.lastObservedTime // .lastTimestamp // .eventTime //
        .metadata.creationTimestamp) as $timestamp
     | select(($timestamp |
         sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601) >= $cutoff)
     | select((.message // "") |
         test("unauthorized|credentials are required|token.*issuer"; "i"))]
    | length == 0
  '
verified_boot_id="$(talosctl --talosconfig .talos/talosconfig \
  --endpoints "$node_ip" --nodes "$node_ip" \
  read /proc/sys/kernel/random/boot_id | tr -d '\n')"
test -n "$verified_boot_id"
test "$verified_boot_id" = "$new_boot_id"
(
  set -o noclobber
  printf '%s\n' "$verified_boot_id" >"$complete_file"
)
```

Any postflight failure stops the sequence. After `zimaboard-1` passes, repeat
both blocks once for `zimaboard-2` only if it remains `Unknown`; never reboot a
worker that recovered naturally. Then restore the global Node and Pod gates
from the issuer sequence. Do not reboot `zimaboard-0` merely for symmetry; skip
it when its services stay healthy and no fresh issuer error appears. A clean
pressure sample means more than 20% `MemAvailable`, zero blocked processes, and
less than 1% full memory and I/O stall time over the kernel's 60-second PSI
window. The 31 one-minute samples cover the incident's observed 18–30 minute
failure lag and also reject Pod replacement, container-set changes, new
restarts, OOM kills, or an active Cordium workspace on `zimaboard-1`.

### Degraded Recovery: `zimaboard-2`

On 2026-10-10 this worker lost kubelet heartbeats with about 45 MiB available
memory, heavy memory and I/O stalls, and Argo CD's application controller using
about 658 MiB resident memory. Its n8n PostgreSQL and NOFX Pods still mounted
NFS PVCs; the August no-PVC recovery gate below did not apply. Authenticated
Talos access then became unreachable, so only a physical power-cycle of this
exact worker restored service. After boot, verify a new boot ID, healthy
kubelet, all Nodes Ready, and PostgreSQL/NOFX readiness before trusting the
recovery. The bootstrap Argo CD chart source excludes this undersized worker.
The node failed again after boot when a Langfuse worker using about 495 MiB
landed beside the 634 MiB Argo controller; the Langfuse worker now excludes it.

This exception covers only the unreachable `zimaboard-2` (`10.1.0.202`) from
the August 2026 outage. It does not relax the healthy-cluster gate for routine
reboots. Its 1.28 GiB allocatable memory cannot hold the measured Octelium
dataplane fleet; rebooting while its dataplane label remains would permit the
same overload again.

Before recovery, require the other three nodes Ready and verify the native
Octelium Deployments have available replicas on `zimaboard-0`. Keep the
emergency Deployments in place. Inspect every Pod bound to `zimaboard-2`,
including terminating Pods; if any mounts a PVC, stop and establish a separate
writer-fencing and data-recovery plan before proceeding.

Apply the reviewed `IaC/homelab/us-west-2/shared/kubernetes-node-labels` unit through the
[documented LAN recovery path](ci-cd.md#recover-node-labels-from-the-lan).
Its `zimaboard-2 = {}` input removes the Terragrunt-owned dataplane label while
retaining the label-management resource and Node. The expected plan updates
only `kubernetes_labels.nodes["zimaboard-2"]`; reject unrelated changes.
The Octelium gateway-agent DaemonSet should then mark its old Pod for deletion.
Label removal does not evict already bound Deployment Pods, so verify they are
already terminating rather than assuming the label change fenced them.

Run these read-only gates immediately before either authenticated or physical
recovery; every command must succeed:

```sh
set -euo pipefail
kubectl wait --for=condition=Ready node/acer node/zimaboard-0 node/zimaboard-1 --timeout=1m
kubectl get node zimaboard-2 -o json |
  jq -e '.metadata.labels | has("octelium.com/node-mode-dataplane") | not'
kubectl get pods -A --field-selector spec.nodeName=zimaboard-2 -o json |
  jq -e '
    all(.items[]; all(.spec.volumes[]?; has("persistentVolumeClaim") | not)) and
    all(.items[] | select(.metadata.namespace == "octelium");
      .metadata.deletionTimestamp != null)
  '
```

Use a current Talos client configuration trusted by this cluster; an expired
certificate or one signed by an old CA is not usable. Verify authenticated
access to this exact worker before a remote reboot:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.202 --nodes 10.1.0.202 get services
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.202 --nodes 10.1.0.202 reboot --wait
```

On Talos v1.11, `--mode=powercycle` skips kexec but does not skip graceful
teardown. If this reboot stalls in `stopAllPods` while stopping an unhealthy
kubelet, let the bounded command time out and do not submit another reboot.
The 2026-09-02 recovery attempt reached this state without restarting the node;
the subsequent physical power-cycle restored it.

If authentication is unavailable, do not run the reboot command or use
`--insecure`. An operator with physical access must identify `zimaboard-2`
before power-cycling only that worker. Do not force-delete Pods, clear locks,
patch labels, or change other live resources manually.

After recovery, require a fresh Ready heartbeat and ready node-local Pods:

```sh
kubectl wait --for=condition=Ready node/zimaboard-2 --timeout=10m
kubectl wait --for=condition=Ready pod -A \
  --field-selector \
    'spec.nodeName=zimaboard-2,status.phase!=Succeeded,status.phase!=Failed' \
  --timeout=10m
kubectl get nodes -o wide
kubectl top nodes
kubectl get pods -A --field-selector spec.nodeName=zimaboard-2 -o wide
```

Verify old terminating Pods disappear through kubelet reconciliation, Multus
and Istio node agents recover, the dataplane label remains absent, and restart
counts stop rising. Stop if readiness times out; do not reboot another node.
Do not restore the dataplane label as a rollback on this undersized worker.
Restore redundancy only after a dedicated replacement passes the capacity and
24-hour stability gates in the knowledge-base topology note.

## Talos And Kubernetes Upgrade Checklist

Use this checklist before changing Talos or Kubernetes versions. The verified
2026-09-07 baseline is Talos `v1.11.3` and Kubernetes `v1.34.11` on all four nodes.

The [September 2026 maintenance findings](../operations/kubernetes-patch-maintenance-2026-09.md)
record the completed `1.34.11` upgrade, restored mounted PVC metrics, and the
CoreDNS ownership handoff that preceded execution. Recheck DNS ownership and
all maintenance gates before any future upgrade. Talos `1.11.3`
`upgrade-k8s --dry-run` still pulls images and submits a
nominally unchanged kube-proxy machine configuration; it is not a read-only
preflight, even with image pre-pulling disabled.

1. Refresh official release information:

   ```sh
   talosctl version
   kubectl version
   kubectl get nodes -o wide
   ```

   Then check the Talos support matrix, Talos release notes, Talos security
   guidance, and Kubernetes release notes for the selected target versions.

2. Choose targets:

   - For a Kubernetes patch upgrade within `1.34`, choose the latest supported
     `1.34.z` patch that is compatible with the installed Talos release.
   - For a Talos patch upgrade within `1.11`, choose the latest supported
     `1.11.z` installer image.
   - For a Talos minor upgrade, confirm Kubernetes compatibility and read every
     machine-config migration note before changing anything.

3. Validate repository state:

   ```sh
   nix flake check
   talosctl validate --config <rendered-control-plane-config> --mode metal --strict
   talosctl validate --config <rendered-worker-config> --mode metal --strict
   ```

4. Preflight live state with read-only commands:

   ```sh
   kubectl get nodes -o wide
   kubectl get pods -A
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199,10.1.0.200,10.1.0.201,10.1.0.202 \
     get services
   ```

5. For a Kubernetes upgrade, run the Talos-managed Kubernetes upgrade from the
   control-plane node after reading the target release notes:

   ```sh
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199 \
     upgrade-k8s --to <target-kubernetes-version>
   ```

   Verify every node reports the target Kubernetes version before considering
   the Kubernetes upgrade complete.

6. Upgrade one worker at a time. Follow the
   [installer verification procedure](harbor-image-mirroring.md#independent-talos-boot-qualification)
   and retain the target machine's factory schematic when required. Use the
   reviewed repository and signed index digest for the selected version. The
   [installer pin](../../clusters/homelab/talos/patches/talos-1.11.6.yaml)
   illustrates the first hop. Omit the version tag in the live command.

   Talos 1.11.3 [normalizes pulls](https://github.com/siderolabs/talos/blob/v1.11.3/internal/pkg/containers/image/image.go#L77-L90)
   but [looks up the exact upgrade reference](https://github.com/siderolabs/talos/blob/v1.11.3/internal/pkg/install/install.go#L77-L85).
   In an offline UEFI rehearsal, `repository:tag@sha256:…` caused a network
   fetch after drain and cache unmount. The digest-only reference completed
   the same upgrade from 1.11.3 to 1.11.6 with `--reboot-mode=powercycle`.

   ```sh
   node='<node-ip>'
   installer='<verified-installer-repository>@sha256:<verified-index-digest>'
   talosctl --talosconfig .talos/talosconfig --endpoints 10.1.0.199 --nodes "$node" \
     image pull --namespace system "$installer"
   talosctl --talosconfig .talos/talosconfig --endpoints 10.1.0.199 --nodes "$node" \
     image list --namespace system
   ```

   Stop unless the same row shows the exact `$installer` name and verified
   digest. Confirm evacuation capacity and recovery readiness before proceeding.

   ```sh
   talosctl --talosconfig .talos/talosconfig --endpoints 10.1.0.199 --nodes "$node" \
     upgrade --image "$installer"
   ```

   Wait for the node to return `Ready` and for Talos services to become healthy
   before continuing to the next node. Upgrade the single control-plane node
   last.

7. Post-upgrade verification:

   ```sh
   kubectl get nodes -o wide
   kubectl get pods -A
   kubectl get --raw /.well-known/openid-configuration
   talosctl --talosconfig .talos/talosconfig \
     --endpoints 10.1.0.199 \
     --nodes 10.1.0.199,10.1.0.200,10.1.0.201,10.1.0.202 \
     get systemdisk
   ```

   Required results:

   - All nodes are `Ready`.
   - Kubernetes versions match the target.
   - The OIDC discovery issuer is `https://10.1.0.199:6443`.
   - Talos still reports the intended internal system disks.

## Upgrade Risks

- Talos OS upgrades do not automatically upgrade Kubernetes; plan and validate
  them as separate operations.
- A single control-plane cluster has no API-server redundancy. Schedule a
  maintenance window before upgrading or applying control-plane config.
- Skipping supported version paths can strand the node on an unsupported Talos
  or Kubernetes combination.
- Storage workloads depend on QNAP-backed NFS. Verify stateful applications and
  storage health after every node reboot.
- If a version change requires machine-config schema migration, commit the
  desired config update first, render it locally, and validate it before the
  live upgrade.

## November 2 incident procedure retirement

The staged recovery procedure tied to the November 2 `zimaboard-2` node and
boot IDs has been removed with its one-shot helper and fixtures. Removal does
not establish that the incident was resolved or authorize a reboot. Diagnose
any current failure from fresh node, storage, capacity and backup evidence,
then use the maintained repository-owned maintenance path for that incident.
