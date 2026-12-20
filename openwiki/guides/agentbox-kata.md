---
type: runbook
title: "AgentBox Kata pilot"
description: "AgentBox Kata pilot for the homelab."
tags: [homelab, guides]
---

# AgentBox Kata pilot

This is a dormant extension of the [AgentBox foundation](agentbox-pilot.md).
It declares the `agentbox-kata` RuntimeClass and a disabled Argo Application.
It does not install Kata, upgrade Talos, label a worker, publish an image, or
grant developers access. No live Kata, storage, network, or account acceptance
has been performed by this change.

## Source and activation boundary

| Source | Purpose |
| --- | --- |
| `clusters/homelab/platform/agentbox-kata/` | RuntimeClass with handler `kata`, 250m CPU / 130Mi memory overhead, and `agentbox.dev/kata-pilot=qualified` scheduling selector |
| `IaC/homelab/us-west-2/apps/platform-agentbox-kata/` | Disabled Application in the `agentbox-pilot` project; depends on `agentbox-foundation` |
| `clusters/homelab/talos/patches/agentbox-kata-node-label.yaml` | Dormant node label patch; it is not an extension installer |
| `scripts/config/agentbox-kata.json` | Unselected worker, Talos version, extension inventory and immutable runtime image |
| `scripts/agentbox-kata-check.py` | Recurring read-only host and existing-box inspection |

The RuntimeClass uses the official extension's Cloud Hypervisor `kata` handler.
The overhead follows the
[upstream declaration](https://github.com/siderolabs/extensions/blob/v1.11.3/container-runtime/kata-containers/README.md).
Its value is scheduling/accounting overhead, not a measured upper bound for this
homelab. A 1 CPU / 2GiB box is accounted as 1.25 CPU / 2178Mi. Two such boxes use
2.5 CPU / 4356Mi before other workloads. Check live requests, VM memory, disk
space and headroom; allocatable capacity alone is insufficient.

The foundation's namespaces are `agentbox-pilot-a` and `agentbox-pilot-b`, with
`agentbox-local` storage and `agentbox-runtime` ServiceAccounts. The namespace
is the developer boundary. Multiple boxes in one developer namespace share
that developer's authority. Kata adds a guest kernel; it does not replace
Kubernetes RBAC or network enforcement.

## Select a worker and prepare its Talos image

The owner must select a worker with spare capacity and hardware virtualization.
Do not infer the installed Talos version from a patch filename. Do not use the
repository's empty-schematic installer for this work. Existing extensions,
firmware, overlay and customization must survive the change.

Use authenticated read-only inventory with one explicit node, for example:

```sh
talosctl --talosconfig .talos/talosconfig --endpoints TALOS_ENDPOINT --nodes WORKER_IP \
  get versions.runtime.talos.dev version -o json
talosctl --talosconfig .talos/talosconfig --endpoints TALOS_ENDPOINT --nodes WORKER_IP \
  get extensions -o json
```

The capitalized arguments are selections the owner must supply. Keep raw
operator evidence and credentials outside Git. The extension inventory uses
`spec.metadata.name` and `spec.metadata.version`; `spec.image` is an installed
layer filename, not an OCI digest. Talos outputs consecutive JSON objects, so
the checker parses a JSON stream instead of assuming one JSON array.

Before any node change, prepare a separate reviewed installer patch with this
contract:

1. Start from the selected worker's actual Image Factory schematic. Preserve
   every current official/custom extension and all other customization.
2. Add `siderolabs/kata-containers` to `customization.systemExtensions.officialExtensions`.
   Resolve it for the **installed Talos version and amd64 architecture**. The
   [official extension catalog](https://github.com/siderolabs/extensions/blob/v1.11.3/README.md)
   describes the version-matched digest inventory; do not mix release lines.
3. Obtain and verify the resulting Image Factory installer digest. Commit that
   real immutable `machine.install.image` reference in a worker-specific patch.
   No installer reference is supplied here because the worker, complete
   schematic and digest are unknown.
4. Patch the worker's existing private machine configuration, then run
   `talosctl validate --config PRIVATE_RENDERED_CONFIG --mode metal --strict`.
   Check that only the intended image and eventual pilot label differ. Do not
   publish the generated machine configuration.
5. Use the existing [Talos maintenance procedure](talos-control-plane-maintenance.md)
   for a separately authorized maintenance window, capacity/drain and rollback
   checks. Preserve the previous image and schematic. The pilot Application
   never manages a node upgrade.

After installation, set `node`, `talosNode`, `talosEndpoint`, `talosVersion` and
the complete resulting `expectedExtensions` name/version list in the reviewed
configuration. Include pre-existing entries, including schematic metadata when
the node reports it. The `host` check rejects any missing or additional entry.
Use the matching `talosctl` client. A changed Talos release needs a fresh
extension review and repeat qualification.

```sh
python3 scripts/agentbox-kata-check.py host \
  --context homelab --kubeconfig .talos/kubeconfig --talosconfig .talos/talosconfig
```

The committed null selection fails before contacting a cluster. The checker
accepts a Linux amd64 worker only, binds the Talos address to its Kubernetes
InternalIP, checks client/server versions, the exact extension inventory,
CPU virtualization flags, `/dev/kvm` as a character device, and matching Talos
and Kubernetes host kernels. Concatenated Talos JSON is decoded in one pass
without copying the unparsed response for each resource. It rejects cordoned, tainted, pressured and
control-plane nodes. Every external command has a 30-second timeout; raw
command output is withheld on failure. It never reads machine configuration,
credentials, Pod logs, or files under an account's home directory.

These observations do not prove that KVM can start a VM. They also do not prove
free capacity, networking, storage, or account access.

## Controlled box acceptance

After source and host checks pass, an owner must review the network-enforcement
plan and approve a controlled canary. Stage the foundation's explicit local-path
node allowlist and apply the label patch only to the selected worker through the
existing Talos workflow. Then manually sync the foundation, Kata and provisioner
Applications for the owner-only canary. The label admits scheduling; it is not
a certificate that all acceptance gates passed. Do not issue developer
credentials or add real-user/group bindings until the following tests pass.
The owner may issue controlled test-ServiceAccount credentials privately for
the canary; RoleBindings themselves have no disabled state. No step below is
performed by merging this PR.

Configure the provider and create boxes using the complete
[local CLI workflow](agentbox-pilot.md). Use `--runtime-class agentbox-kata`,
`--storage-class agentbox-local` and `--service-account agentbox-runtime`.
For the initial limits, use `--size 1-2-5`. The reviewed runtime image must be
published in the dedicated private Harbor `agentbox` project and pinned by its real digest before
setting `runtimeImage`; do not build an image from a logged-in home directory.

For each existing controlled box, get the Kubernetes StatefulSet name and its
`agentbox.dev/instance` UUID from the provider's local record or resource
metadata. The Kubernetes resource name differs from the CLI display name.
Inspect metadata without printing the box's environment or credentials:

```sh
kubectl --context homelab --kubeconfig .talos/kubeconfig \
  --namespace agentbox-pilot-a get statefulsets \
  -l app.kubernetes.io/managed-by=agentbox-provider-k8s -L agentbox.dev/instance

python3 scripts/agentbox-kata-check.py box \
  --context homelab --kubeconfig .talos/kubeconfig --talosconfig .talos/talosconfig \
  --namespace agentbox-pilot-a --name KUBERNETES_BOX_NAME --instance-id BOX_INSTANCE_UUID
```

This repeats host inspection, verifies the live RuntimeClass, actual worker,
Pod/StatefulSet ownership, exact image, service account, Bound PVC, PV claim UID
and node affinity. It checks the provider's `home`, `workspace`, and `run`
subPath mounts and observes directory ownership and writability as `vscode`.
The fixed `exec` command reads only kernel/user/directory metadata; it creates
no files. A container restart or worker reboot during inspection invalidates
the observation.

A different guest kernel release from the host, combined with that placement
and handler evidence, supports guest execution. It is not cryptographic
attestation. Equal release strings are inconclusive and make the check fail;
do not interpret them alone as proof that Kata was bypassed.

The following acceptance gates remain mandatory and are **not** marked passed
by the checker:

| Gate | Required live observation |
| --- | --- |
| Persistence | Write nonsecret sentinels to `/home/vscode` and `/workspace` as `vscode`; stop/start each box and verify contents, private account-file modes and native login survive. Re-run box inspection after replacement. `/run/agentbox` is transient control data; do not require every file there to persist. |
| Talos volume compatibility | Exercise the actual provider's root initialization, all three PVC subPaths and subsequent non-root commands. Existing OpenClaw storage comments specifically avoid kubelet-namespace subPath resolution on Talos; a successful generic PVC test is insufficient. |
| Developer boundary | A real developer identity for namespace B cannot list, exec, attach or alter namespace A resources. Test using each developer's own context; the operator's cluster-admin success is not evidence. |
| Network boundary | From actual Kata boxes, prove the intended DNS/HTTPS allow paths and denied Pod-IP and Service-IP traffic between A and B. Prove denial to management/LAN ranges and test after replacement/restart. Include unrestricted positive controls so connection failure is not mistaken for enforcement. |
| Native accounts | For both Claude and Codex, local native login, credential staging, attach, an actual read-only hosted-connector request, detach/reconnect, stop/start and normal token renewal work. Model inference alone does not prove connector access. Record only sanitized results. |
| Capacity | Both intended boxes run concurrently without evictions, host pressure or unacceptable VM overhead. The quota does not reserve a worker's free capacity. |

The current Cilium migration values contain `policyEnforcementMode: never`.
Policy YAML therefore cannot establish this gate. Follow
[runtime isolation](runtime-isolation.md) and its maintained network canary
procedures; do not activate a global CNI migration as part of this pilot.
The provider's existing kind suite is for its guarded loopback test cluster,
not a homelab acceptance runner.

## Failure and rollback

On any failed gate, keep developer access closed, stop the controlled boxes and
disable pilot scheduling through the reviewed node configuration. Stopping a
box retains its PVC; `agentbox destroy` deletes the box and its PVC. Do not use
destroy as the default rollback. Local volumes are tied to one worker, so
rescheduling onto a different worker is not data recovery.

Remove or revert the pilot label before permitting further scheduling. Keep
the Argo Application automated sync and pruning disabled. Removing a
RuntimeClass does not stop running Pods. Talos extension/image rollback is a
separate node-maintenance operation with the prior complete schematic; first
stop the pilot workloads and assess node-local data.

## Validation and source references

`python3 -I scripts/ci/agentbox-kata-check-test.py` is part of the existing
offline gate. Its fixtures exercise API formats, target/ownership guards,
failure handling and read-only command arguments. They are not evidence of a
working Kata guest or account. Render the RuntimeClass with `kubectl kustomize
clusters/homelab/platform/agentbox-kata` and render the disabled Application
through the repository's generated Terragrunt stack. Validate an actual
private Talos candidate only after selection; this PR has no complete machine
configuration to claim as validated.

The command parser follows the repository's pinned
[Talos JSON formatter](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/cmd/talosctl/cmd/talos/output/json.go),
[extension metadata](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/pkg/machinery/extensions/metadata.go),
[version resource](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/pkg/machinery/resources/runtime/version.go),
[device listing](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/cmd/talosctl/cmd/talos/list.go),
and [single-file walker](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/pkg/archiver/walker.go).
The corresponding interfaces were also checked against Talos v1.11.3.
