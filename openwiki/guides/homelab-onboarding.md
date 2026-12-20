---
type: runbook
title: "Homelab Onboarding"
description: "Homelab Onboarding for the homelab."
tags: [homelab, guides]
---

<!-- markdownlint-disable MD013 -->

# Homelab Onboarding

This document captures the completed Talos control-plane and worker onboarding
process for the homelab Kubernetes cluster.

## Completed Talos Control Plane

| Node | Static IP | Role | Onboarding | Notes |
| --- | --- | --- | --- | --- |
| `acer` | `10.1.0.199` | control-plane | Complete | Canonical Talos and Kubernetes API endpoint |

`acer` is the active seed control-plane node. Keep `10.1.0.199` as the canonical
cluster endpoint unless intentionally migrating the control plane again.

## Completed Talos Workers

| Node | Static IP | Temporary USB IP | Active NIC | System Disk | Onboarding |
| --- | --- | --- | --- | --- | --- |
| `zimaboard-0` | `10.1.0.200` | `10.1.0.184` | `enp2s0` | `mmcblk0` | Complete |
| `zimaboard-1` | `10.1.0.201` | `10.1.0.139` | `enp2s0` | `mmcblk0` | Complete |
| `zimaboard-2` | `10.1.0.202` | `10.1.0.150` | `enp2s0` | `mmcblk0` | Complete |

These tables record completed onboarding, not current node health. Use
`kubectl get nodes` for live readiness.

Use hyphenated hostnames such as `zimaboard-1`. Do not use underscore names such
as `zimaboard_1`; underscores are not valid Kubernetes node hostnames.

## Cluster Assumptions

- Talos control plane endpoint: `10.1.0.199`
- Kubernetes API endpoint: `https://10.1.0.199:6443`
- Talos config: `.talos/talosconfig`
- Control-plane config: `.talos/controlplane.yaml`
- Base worker config: `.talos/worker.yaml`
- Worker install disk: `/dev/mmcblk0`
- Persistent storage NAS: QNAP at `10.1.0.2`
- Persistent storage NFS share: `homelab`
- USB install media appears as `/dev/sda` and must not remain the system disk.
- Worker NICs are expected to look like:
  - `enp2s0`: linked and active
  - `enp3s0`: down

Use `--insecure` only while a node is booted into Talos maintenance mode from
fresh USB install media. Once a node has accepted machine config, use
authenticated Talos API calls through `.talos/talosconfig`.

The old `10.1.0.216` control-plane address is stale. Do not use it as the
canonical Kubernetes API endpoint or Talos endpoint for new work.

Read-only discovery on 2026-10-10 confirmed the service-account issuer and
JWKS URL use `https://10.1.0.199:6443`. Keep
`clusters/homelab/talos/patches/controlplane-service-account-issuer.yaml` in the desired Talos
configuration so rebuilds preserve that endpoint. See
`openwiki/guides/talos-control-plane-maintenance.md` for verification and recovery.

## Operator Kubernetes Access

From a workstation on the homelab LAN, use a private kubeconfig for
`https://10.1.0.199:6443`. Local Helm and Kubernetes providers in Terragrunt
read `~/.kube/config`. Use that file and its current context for operator
checks so they target the same cluster as Terragrunt. If credentials are
missing or expired, follow [Kubeconfig Refresh](#kubeconfig-refresh).

```sh
chmod 0600 "$HOME/.kube/config"
kubectl --kubeconfig "$HOME/.kube/config" config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
```

Confirm the output is `https://10.1.0.199:6443`, then run:

```sh
kubectl --kubeconfig "$HOME/.kube/config" --request-timeout=15s get nodes
```

For off-LAN work, the Tailscale Connector declares the `10.1.0.0/24` subnet.
Use the same direct endpoints only after verifying that the route is accepted
on your client, your identity has access, and the authenticated checks succeed.
Use a LAN workstation for bootstrap or when the Connector path fails. See the
[Talos maintenance runbook](talos-control-plane-maintenance.md#operator-talos-access)
for Talos client authentication and recovery access.

The [protected Terragrunt workflows](ci-cd.md#security-model) use the
Tailscale operator API proxy with separate plan and apply identities on GitHub
runners. The former Octelium and Cordium paths are recorded in the
[retirement plan](https://github.com/Stuhlmuller/homelab/issues/2307).

## Repository Source of Truth

Permanent homelab changes are made through code in this repository. External
infrastructure must be modeled as OpenTofu modules orchestrated by
Terragrunt, with a documented path that can rebuild the project from scratch
with one `terragrunt apply` command after required credentials and deliberately
external secret material are available.

Kubernetes runtime changes must be delivered through Argo CD, Helm, Kustomize,
or repository-owned manifests. The Talos commands in this guide apply
repo-authored machine configuration; they are not a substitute for capturing
lasting configuration in git.

Desired-state inputs must be committed as non-secret code or repository data.
Do not use environment variables as normal operator inputs for Terragrunt,
OpenTofu, Helm, Kustomize, Talos config, or application configuration.
Environment variables are reserved for CI/CD credential plumbing and secret
injection. If a secret is required, inject it in the CI/CD pipeline and keep
only safe references, encrypted values, templates, or contracts in git.

## Knowledge Base

The project knowledge base lives in [OpenWiki](../quickstart.md). Start
with its task routes, then read the relevant sections and linked source. The
repository installs OpenWiki and homelab context skills for agent retrieval and
maintenance; see [wiki maintenance](../operations/wiki-maintenance.md).

Use the knowledge base for cross-cutting context that spans multiple runbooks or
source directories: cluster topology, GitOps flow, workload inventory, storage
and secret boundaries, validation gates, and patterns for adding new apps or
platform services. It complements the repository source of truth; when a note
disagrees with code, Terragrunt, Kubernetes manifests, or a detailed runbook,
fix the source of truth first and update the note in the same change.

## Persistent Storage

Shared persistent storage for Kubernetes workloads is provided by a QNAP NAS on
the homelab LAN. The detailed setup and validation runbook lives in
`openwiki/guides/storage-nfs.md`.

| System | Address | Protocol | Share | Intended use |
| --- | --- | --- | --- | --- |
| QNAP NAS | `10.1.0.2` | NFS | `/homelab` | Backing storage for Kubernetes persistent volumes |

The NAS share is the cluster-level durable storage target. It is separate from
Talos node persistence: each node should still boot from and keep Talos state on
its internal system disk, while workload data that must survive pod rescheduling
or node replacement should use the QNAP-backed `nfs-default` StorageClass.

NAS-side expectations:

- NFS service is enabled on the QNAP.
- A shared folder named `homelab` is exported as `/homelab`.
- The export allows read/write access from the Talos node addresses
  `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and `10.1.0.202`, or from the
  narrower trusted node subnet if the node list changes.
- The export uses `sys` security and squashes all users to the NAS `guest`
  identity.
- Access controls, UID/GID ownership, and squash behavior are documented beside
  any workload that depends on a specific filesystem identity.

Kubernetes storage integration is declared in git rather than configured by hand
in the cluster. The Terragrunt app registration at
`IaC/live/argocd-apps/platform-storage` creates the `platform-storage`
Application, and that parent creates the `nfs-subdir-external-provisioner`
child Application:

```yaml
server: 10.1.0.2
path: /homelab
storageClass: nfs-default
mountOptions:
  - nfsvers=3
```

Operator workstation checks:

```sh
showmount -e 10.1.0.2
```

Expected evidence:

```text
Exports list on 10.1.0.2:
/homelab 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199
```

Before depending on stateful workloads, verify that a test PVC can be created,
written, deleted, and recreated with the expected reclaim policy. Document
backup and restore expectations before placing important stateful workloads on
this storage.

## Required Control-Plane Config

The control-plane config must preserve the same cluster secrets as the worker
configs and should set the Acer node as the canonical endpoint:

```yaml
machine:
  type: controlplane
  network:
    hostname: acer
    interfaces:
      - interface: ACTIVE_NIC
        addresses:
          - 10.1.0.199/24
        routes:
          - network: 0.0.0.0/0
            gateway: 10.1.0.1
    nameservers:
      - 1.1.1.1
      - 1.0.0.1
  install:
    disk: CONTROL_PLANE_INTERNAL_DISK
    image: ghcr.io/siderolabs/installer:v1.11.3
    wipe: true
cluster:
  controlPlane:
    endpoint: https://10.1.0.199:6443
  apiServer:
    certSANs:
      - 10.1.0.199
    extraArgs:
      service-account-issuer: https://10.1.0.199:6443
```

Before applying, replace `ACTIVE_NIC` and `CONTROL_PLANE_INTERNAL_DISK` with the
values proven by maintenance-mode inspection. Do not assume the control-plane
disk name matches the Zimaboard workers.

If the control-plane IP changes, update all of these together:

- `cluster.controlPlane.endpoint`
- `cluster.apiServer.certSANs`
- `cluster.apiServer.extraArgs.service-account-issuer`
- `.talos/talosconfig` endpoints and nodes
- local kubeconfig server URL
- worker configs that point at the control-plane endpoint

## Control-Plane Onboarding

Boot Acer from Talos USB media and find its temporary DHCP address. Inspect the
node before applying config:

```sh
talosctl -n TEMP_IP get disks --insecure
talosctl -n TEMP_IP get links --insecure
talosctl -n TEMP_IP get addresses --insecure
```

Confirm the selected install disk is the intended internal disk and not the USB
installer. Validate, then apply the control-plane config:

```sh
talosctl validate \
  --config .talos/controlplane.yaml \
  --mode metal \
  --strict

talosctl apply-config --insecure \
  -n TEMP_IP \
  --file .talos/controlplane.yaml
```

Once the node answers securely at `10.1.0.199`, bootstrap etcd only for the first
control-plane node:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes 10.1.0.199 \
  bootstrap
```

Do not re-run `bootstrap` after the cluster is initialized.

After the API is ready, [fetch the private kubeconfig from Acer](#kubeconfig-refresh).

Verify the control-plane node:

```sh
kubectl get node acer -o wide
```

Required result:

```text
acer   Ready   control-plane   ...   10.1.0.199
```

Verify Talos persistence with authenticated access:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes 10.1.0.199 \
  get systemdisk

talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes 10.1.0.199 \
  get volumestatuses
```

The control-plane is not considered USB-independent until `systemdisk`, `META`,
`STATE`, and `EPHEMERAL` all point at the intended internal disk.

## Required Base Worker Config

The base worker config should set the shared worker defaults:

```yaml
machine:
  network:
    hostname: zimaboard-0
    interfaces:
      - interface: enp2s0
        addresses:
          - 10.1.0.200/24
        routes:
          - network: 0.0.0.0/0
            gateway: 10.1.0.1
    nameservers:
      - 1.1.1.1
      - 1.0.0.1
  install:
    disk: /dev/mmcblk0
    image: ghcr.io/siderolabs/installer:v1.11.3
    wipe: true
cluster:
  controlPlane:
    endpoint: https://10.1.0.199:6443
```

`zimaboard-0` can use the base file directly. Additional nodes should use small
JSON6902 patch files rather than copying the full worker config.

Example per-node patch:

```yaml
- op: replace
  path: /machine/network/hostname
  value: zimaboard-2
- op: replace
  path: /machine/network/interfaces/0/addresses/0
  value: 10.1.0.202/24
```

Render a per-node config:

```sh
talosctl machineconfig patch .talos/worker.yaml \
  --patch @clusters/homelab/talos/patches/worker-zimaboard-2.yaml \
  --output /private/tmp/worker-zimaboard-2.yaml
```

### Small-disk worker image headroom

The [image GC overlay](../../clusters/homelab/talos/patches/worker-small-disk-image-gc.yaml)
covers all three Zimaboard workers, whose image filesystems
are approximately 29 GB. It starts kubelet image garbage collection at 75%
used and targets 65% used. It merges two native kubelet configuration fields;
existing eviction thresholds, storage, authentication and flags are preserved.
It is not applied automatically. Keep the larger `acer` control plane unchanged.

Render and strict-validate locally, selecting one approved node:

```sh
node=zimaboard-2
case "$node" in
  zimaboard-0) set -- ;; # The base file already selects this worker.
  zimaboard-1|zimaboard-2) set -- --patch "@clusters/homelab/talos/patches/worker-$node.yaml" ;;
  *) exit 1 ;;
esac
talosctl machineconfig patch .talos/worker.yaml "$@" \
  --patch @clusters/homelab/talos/patches/worker-small-disk-image-gc.yaml \
  --output "/private/tmp/worker-$node.yaml"
talosctl validate --config "/private/tmp/worker-$node.yaml" --mode metal --strict
```

This onboarding render is for a new worker. For an existing worker, privately
render against that node's current complete configuration, preserving other
configuration documents. Review the entire diff: only the two GC fields may
change. Do not apply a regenerated onboarding config to a running worker.
Check effective kubelet arguments first: explicit `image-gc-high-threshold`
or `image-gc-low-threshold` flags take precedence; stop on a conflicting flag
rather than silently changing existing arguments.

**Activation requires a controlled kubelet restart.** Talos 1.11.3 accepts
`.machine.kubelet` updates with `--mode=no-reboot`, but its
[service controller](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/kubelet_service.go#L167-L201)
stops and starts kubelet after rewriting its configuration. No host reboot is
needed for these two fields. Schedule one worker at a time and check
the active maintenance window and recovery path first.

Before that window, verify independent authenticated LAN access, Ready nodes,
healthy runtime and storage, and no concurrent maintenance. During an
authorized downtime window, keep recovery access working and verify affected
services after restart. Otherwise require continuity on surviving nodes.
Verify an independent digest-pinned
re-pull path for current and rollback images; GC can reclaim unused caches.
Record boot ID, Pod UIDs/container IDs,
restart counts, PVC/PV UIDs and bindings, mounted-data integrity and effective
eviction/GC configuration privately. A kubelet-only restart must not include
a drain, Pod deletion, runtime restart, image deletion or storage operation.
Existing containers are expected to continue under containerd; verify service
traffic throughout rather than assuming uninterrupted availability.

After activation on one node, require the same boot ID, healthy kubelet and
Ready node, effective GC 75/65, unchanged eviction/storage/auth settings and
flags, unchanged workload/container identities and retained data, and no new
evictions or pressure events. Wait for native GC and verify measured imagefs
free bytes and inodes. Stop on failed recovery or insufficient reclamation;
do not advance to another node. Rollback restores only the previous two field
values (or removes newly added fields), requires another kubelet restart and
does not restore evicted cached images. Retain the private pre-change config.

GC is not a capacity reservation: in-use/pinned images and recently used images
can prevent reclamation. For Cilium admission require measured free space
above the unchanged imagefs eviction floor **plus** the cold compressed layers,
expanded snapshots, pull/unpack overlap and an explicit growth margin for the
exact per-node image set. Account for inodes and nodefs separately. At 29 GB,
75/65 corresponds to roughly 7.25 GB free at the trigger and 10.15 GB at the
target, while the existing 15% eviction floor is approximately 4.35 GB. These
targets are not evidence of available space. A pre-pulled unused image can
also be reclaimed before admission; recheck immediately before each admission.

## Safety Gates

Before changing live node state, run the repository validation:

```sh
nix run .#validate
```

This generates the Terragrunt stack, checks HCL formatting and validity, runs
static checks, and applies Conftest policies. Pair it with the relevant
change-specific validation:

- Talos machine config: `talosctl validate --mode metal --strict`.
- Kubernetes or Argo CD desired state: `kubectl kustomize`, `kubectl diff`, or a
  server-side dry run before apply.
- Terragrunt/OpenTofu: `terragrunt hcl fmt --check`, OpenTofu validation, and a
  reviewed `terragrunt plan` from the documented stack root before apply.

## Argo CD Bootstrap

The [Argo CD bootstrap runbook](argocd-bootstrap.md) covers the
Terragrunt plan and apply, GitOps registration, Dex SSO, and recovery.

## Argo CD Application Onboarding

Application delivery is modeled through Terragrunt-registered Argo CD
Applications under `IaC/live/argocd-apps/`. Start with these runbooks before
reconciling or rolling back application desired state:

- `openwiki/guides/argocd-app-onboarding.md`: app inventory, owning paths, dependency
  readiness, and sync/health exception format.
- `openwiki/guides/storage-nfs.md`: default NFS StorageClass prerequisite, backup gate,
  and restore expectations.
- `openwiki/guides/networking-tailnet-ingress.md`: Tailscale private application routing,
  public ingress, and DNS assumptions.
- `openwiki/guides/secrets-aws-ssm.md`: AWS SSM Parameter Store references and External
  Secrets rules.
- `openwiki/guides/validation-runbook.md`: pre-mutation checks, Argo CD readiness checks,
  and failure handling.
- `openwiki/guides/rollback-argocd-apps.md`: dependency-aware rollback order.

Stateful apps auto-sync by default, but they must not be considered ready until
the NFS provisioner exists and NFS backup coverage is documented in
`openwiki/guides/storage-nfs.md`.

Then validate the Talos config that will be applied:

```sh
talosctl validate --config .talos/worker.yaml --mode metal --strict
talosctl validate --config /private/tmp/worker-zimaboard-2.yaml --mode metal --strict
```

If a validation helper is unavailable, record that fact and run the applicable
Talos validation and read-only node inspection before proceeding.

## Maintenance-Mode Inspection

Boot the target machine from fresh Talos USB media and find its temporary DHCP
address. Before applying config, confirm the disk and NIC layout:

```sh
talosctl -n TEMP_IP get disks --insecure
talosctl -n TEMP_IP get links --insecure
talosctl -n TEMP_IP get addresses --insecure
```

Required disk evidence:

```text
mmcblk0   31 GB   false   mmc
sda       31 GB   false   usb   SanDisk 3.2Gen1
```

Required NIC evidence:

```text
enp2s0   up     true
enp3s0   down   false
```

Do not apply config if `mmcblk0` is missing or read-only, or if the active
interface is not the interface used in the worker config.

## Apply Worker Config

For the base node:

```sh
talosctl apply-config --insecure \
  -n 10.1.0.184 \
  --file .talos/worker.yaml
```

For patched nodes:

```sh
talosctl apply-config --insecure \
  -n TEMP_IP \
  --file /private/tmp/worker-zimaboard-N.yaml
```

The command may report:

```text
Applied configuration without a reboot
```

That is acceptable. The node should leave the temporary DHCP address and begin
answering on its static IP.

## Verify Machine Configuration

After apply, the old temporary address should stop answering:

```sh
talosctl -n TEMP_IP get addresses --insecure
```

The new static address should reject insecure requests with:

```text
tls: certificate required
```

That message means the node accepted config and is no longer in maintenance
mode. Switch to authenticated Talos calls.

## Persistence Verification

Use authenticated Talos access against the static IP:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes STATIC_IP \
  get systemdisk
```

Required result:

```text
SystemDisk   system-disk   mmcblk0
```

Confirm networking:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes STATIC_IP \
  get addresses
```

Required result:

```text
enp2s0/STATIC_IP/24
```

Confirm persistent volumes are on internal storage:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes STATIC_IP \
  get volumestatuses
```

Required result:

```text
META        /dev/mmcblk0p2
STATE       /dev/mmcblk0p3
EPHEMERAL   /dev/mmcblk0p4
```

Do not remove the USB until `systemdisk`, `META`, `STATE`, and `EPHEMERAL` all
point at `mmcblk0`.

## Kubernetes Verification

Wait for the node to register and become ready:

```sh
kubectl get node zimaboard-N -o wide
kubectl get nodes -o wide
```

Required result:

```text
zimaboard-N   Ready   <none>   ...   v1.34.1   STATIC_IP
```

`NotReady` for a short period immediately after first registration is normal
while kubelet and CNI settle.

## Physical Boot Test

After persistence is verified:

1. Remove the USB installer.
2. Reboot the node.
3. Confirm the node returns at its static IP.
4. Re-run the `systemdisk`, `volumestatuses`, and `kubectl get node` checks.

The machine is not considered fully independent of USB until it reboots with:

```text
SystemDisk   system-disk   mmcblk0
```

## Kubeconfig Refresh

From the homelab LAN, wait for the Kubernetes API to be ready and use a valid
private `.talos/talosconfig` to fetch kubeconfig from Acer. If
`~/.kube/config` already exists, back it up to a private location before
refreshing its homelab credentials.

```sh
umask 077
install -m 0700 -d "$HOME/.kube"
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes 10.1.0.199 \
  kubeconfig "$HOME/.kube/config" --force
chmod 0600 "$HOME/.kube/config"
kubectl --kubeconfig "$HOME/.kube/config" config get-contexts
```

Select the homelab context shown by `config get-contexts`. The cluster entry
for this homelab is `homelab`. Verify the endpoint and authenticated access
before using the refreshed credentials. Replace `HOMELAB_CONTEXT` with the
context name from the previous command.

```sh
kubectl --kubeconfig "$HOME/.kube/config" config use-context HOMELAB_CONTEXT
kubectl --kubeconfig "$HOME/.kube/config" config set-cluster homelab \
  --server=https://10.1.0.199:6443
```

Repeat the [operator access checks](#operator-kubernetes-access) before
running a live validation or apply.

## Failure Modes

`tls: certificate required` with `--insecure` means the node is already
configured. Use authenticated Talos access instead.

`systemdisk = sda` means Talos is still running from USB. Do not pull the USB in
that state. Boot fresh install media, verify maintenance mode, and apply the
worker config to the temporary DHCP address.

`kubectl` timeouts to `10.1.0.216:6443` mean the local kubeconfig is stale. Reset
the `homelab` cluster server to `https://10.1.0.199:6443`.

If a broad physical NIC selector assigns the static IP to both NICs, pin the
worker config to `interface: enp2s0`.

If Kubernetes reports `nodes "zimaboard-N" not found` immediately after Talos
comes up, wait and check kubelet health:

```sh
talosctl --talosconfig .talos/talosconfig \
  --endpoints 10.1.0.199 \
  --nodes STATIC_IP \
  get services
```

`kubelet`, `containerd`, and `cri` should be running and healthy.
