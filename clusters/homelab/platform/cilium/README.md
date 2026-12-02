# Cilium migration trial

`values-migration.yaml` renders the initial overlay for chart 1.20.5.
The `platform-cilium` Application syncs the coexistence overlay automatically. The trial values keep kube-proxy,
disable Cilium policy enforcement during coexistence, and let Flannel and
Multus own the active CNI configuration. Talos supplies cgroup v2 and agents
run without the kernel-module loading capability.

```sh
helm template cilium cilium --repo https://helm.cilium.io --version 1.20.5 \
  --namespace kube-system --kube-version 1.34.11 \
  -f clusters/homelab/platform/cilium/values-migration.yaml
```

The trial uses `10.245.0.0/16` as a second Pod CIDR and UDP 8473 for its VXLAN
overlay. Before the first automatic sync, run the protected Platform Maintenance
`cilium-route-preflight` stage while the Cilium DaemonSet is absent. The saved-plan
apply checks its versioned receipt against the four current nodes and reviewed
route inputs. A missing, failed or superseded receipt blocks the apply. Verify
the LAN and tailnet routes and UDP availability across nodes as well.
The Homelab values keep operator replicas off the smallest worker,
`zimaboard-2`. The hosted lab measured 170 MiB for its worker agent and
12 MiB for Envoy. Before enabling automatic sync, the protected Application apply verifies that AdGuard is Ready off the smallest worker and each node has at least this combined 182 MiB available in fresh kubelet statistics. Measure host headroom and Cilium working sets under live
load before advancing node cutover.


## Rollout checkpoints

1. Exercise a trial with Flannel, thick Multus, and Istio ambient. Verify
   cross-overlay Pod and Service connectivity, DNS, and the Octelium secondary
   attachment as nodes switch over. Confirm Multus delegates primary network
   setup to the correct plugin, and rehearse restoring its Flannel delegation.
2. Publish and admit the exact chart images through the Harbor image pipeline.
   Deploy the coexistence Application through GitOps, then implement the protected
   node-by-node cutover and rollback. Include eviction feasibility and retain
   a working route to the Talos and Kubernetes APIs throughout the cutover.
   The Application registers the first-worker CiliumNodeConfig after the chart
   installs its CRD. The selector requires both the hostname `zimaboard-2` and
   the protected `homelab.stuhlmuller.net/cilium-primary=true` label. On a fresh
   install it matches no worker. The registration checks for stale labels.
   After the overlay is healthy, the existing evacuation stage records the worker
   UID, boot ID and overlay UID in a protected receipt. Dispatch the `cilium`
   or `all` Harbor mirror on that same main revision after the evacuation
   completes, then run Platform Maintenance with `stage=cilium-activate-worker`.
   Activation checks the pre-overlay route receipt, the evacuation receipt,
   the successful authenticated Harbor pulls over tailnet DNS and current
   worker state. It adds the label with UID and resource-version preconditions
   while the worker remains cordoned. Recreate the worker
   workloads through the guarded cutover so their sandboxes use Cilium.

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

The [cutover patch](../../../../.talos/patches/cilium-cni.yaml) disables the
Talos-managed CNI configuration. Apply it through the protected Talos
delivery path only after Cilium has taken over primary CNI setup on all nodes
and every non-host-network Pod has been recreated on the Cilium overlay.
Verify node and API access, DNS, storage, mesh traffic and Multus attachments
before retiring the Flannel resources. Confirm that new Pod sandboxes still
use Cilium after each node configuration change.

Use contemporaneous, private all-namespace Pod and CiliumEndpoint JSON
snapshots with `scripts/cilium-cutover-check.py --pods <pods.json> --endpoints
<endpoints.json> --cidr 10.245.0.0/16`. The check rejects stale endpoint
ownership, unready endpoints and legacy primary IP addresses. Repeat it
around the cutover and verify host-network and Multus traffic separately.
Before uncordoning `zimaboard-2`, run the same check against private Pod and
CiliumEndpoint snapshots containing the Cilium probe. Supply
`--worker zimaboard-2 --nodes <nodes.json> --previous-boot-id <boot-id>`
to require a changed boot ID, a Ready node and a current Cilium endpoint
while the worker remains cordoned. The `worker-probe/` fixture starts a
temporary Job on the cordoned worker. Its readiness checks the secondary
interface, cluster DNS and TCP access to the Kubernetes Service. Verify
the Cilium endpoint while the Job is Ready and remove the fixture before
restoring scheduling. Its test bridge exercises Multus delegation. Verify
the Octelium attachment on the actual Octelium dataplane separately.



The [rollback patch](../../../../.talos/patches/cilium-cni-rollback.yaml)
restores the Flannel selection. Use it as part of a coordinated rollback
that restores Flannel routing and Multus delegation before recreating
affected workloads. Preserve kube-proxy throughout both changes.
