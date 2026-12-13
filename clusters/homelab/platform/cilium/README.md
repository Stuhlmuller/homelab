# Cilium migration trial

## AgentBox network qualification

The [container trial](../../../../scripts/ci/cilium-migration-check.py) uses a
dedicated disposable Kind cluster. Run it with
`nix develop --command python3 -I scripts/ci/cilium-migration-check.py` on
a Linux host with Docker. The manual Application adds the
AgentBox overlay last. The [operator runbook](../../../../docs/agentbox-pilot.md#container-only-pilot-on-acer)
owns attachment, admission and verification. Keep the primary network
and policy outside automatic sync.

The manual operator applies [runtime policy](agentbox-isolation.yaml), which
retains DNS and public TLS egress for the staged `agentbox-runtime` identity.
The disposable trial separately applies
[identity-policy fixture](agentbox-policy-trial.yaml) in a second namespace:
namespace-wide ingress/egress default deny and cluster DNS on UDP/TCP 53 only
for `agentbox-client`. It proves denied DNS for the default ServiceAccount
without changing the operator's policy. Neither fixture is part of automatic
Argo sync; the runtime policy is applied only through the operator runbook.

Multus can regenerate `00-multus.conf` ahead of the Istio chain. The
[pilot delegate](agentbox-primary.yaml) runs Istio directly after Cilium,
preserves Flannel's `cbr0` leases and attaches Cilium to the primary veth.
The trial checks containerd's loaded plugins before and after Multus
restarts. It requires both blocked HTTP exchanges and Cilium policy drops. [Cilium](values-agentbox.yaml)
uses a separate pool for its host address and leaves Service translation to
kube-proxy. Only [pilot policy](agentbox-isolation.yaml) controls these endpoints.

Before activation, verify enrollment across both installers' restarts,
mesh identity from the first connection, and Cilium policy verdicts.
Check ordinary traffic on both nodes and exercise rollback on an isolated
cluster. A dummy client in Kind cannot establish acceptance of the live runtime.

## Overlay migration

`values-migration.yaml` renders the initial overlay for chart 1.20.5.
The `platform-cilium` registration has automatic sync disabled. The trial values keep kube-proxy,
disable Cilium policy enforcement during coexistence, and let Flannel and
Multus own the active CNI configuration. Talos supplies cgroup v2 and agents
run without the kernel-module loading capability.

```sh
helm template cilium cilium --repo https://helm.cilium.io --version 1.20.5 \
  --namespace kube-system --kube-version 1.34.11 \
  -f clusters/homelab/platform/cilium/values-migration.yaml
```

The trial uses `10.245.0.0/16` as a second Pod CIDR and UDP 8473 for its VXLAN
overlay. Verify that the CIDR is unused by cluster, LAN and tailnet routes and
that the port is available across nodes before registering the chart.
The Homelab values keep operator replicas off the smallest worker,
`zimaboard-2`. The hosted lab measured 170 MiB for its worker agent and
12 MiB for Envoy. Measure host headroom and Cilium working sets under live
load before advancing node cutover.


## Protected route preflight

Request the live check on a reviewed Cilium PR by including
`[cilium-preflight]` in the squash commit title or body. The
[migration workflow](../../../../.github/workflows/cilium-migration-check.yml)
runs the protected job on the path-filtered push to `main`. Pull requests
run the disposable trials. After merge, while Deployment Checks run, use
the [operator procedure](../../../../docs/repo-rules.md#cilium-route-preflight)
to provision the one-hour reader certificate. Remove it when the job finishes.

Deployment Checks run before the protected job. The job rechecks `main`
after preparing its tools. The pinned Tailscale CLI uses GitHub OIDC to join
as an ephemeral apply runner with subnet routes and DNS disabled. The GitHub
action adds `--accept-routes` during enrollment, which conflicts with this
preflight's initial routing requirement. See the
[action's enrollment arguments](https://github.com/tailscale/github-action/blob/d1b6cd204f8dceda5b3eaad7f1f767be390056cd/src/main.ts#L870-L879).
It verifies that the scoped CI identity sees only the approved router offering
the exact subnet, using the prefixes Tailscale uses for routing. It checks the
same router and the host routes after enabling subnet acceptance. Tailscale
[reapplies DNS on a route change](https://github.com/tailscale/tailscale/blob/v1.102.3/wgengine/userspace.go#L904-L926),
so the runner restores its per-link MagicDNS settings and verifies that the
Kubernetes API name resolves before reading the inventories. Talos route
reads use mTLS. The trial CIDR must avoid all observed
networks. Expect a successful
**Protected Cilium Route Preflight** job and a matching versioned private
receipt with a verified SHA-256 checksum before continuing the rollout.
The receipt is under
`openclaw-enterprise/platform/<sha>/<run-id>/cilium-route-preflight-<attempt>.json`
in the application backup bucket. Inspect failed receipts privately.

### First sync on acer

The [AgentBox pilot](https://github.com/Stuhlmuller/homelab/issues/2451)
owns the first manual sync of `platform-cilium`. Hold the four-node
coexistence sync and all node migration labels. Before the pilot sync,
verify that the Application selects the reviewed acer-only values and
that automatic sync is disabled.

Give the pilot operator the protected job URL, merged SHA and run attempt.
Match them to the checksum-verified private receipt. A successful route
check has `stage=cilium-route-preflight`, `phase=route-check`,
`exitCode=0` and `verified=true`. Keep node route inventories private.
Track the actual first sync and its live acceptance in the pilot issue.


## Rollout checkpoints

1. Run the disposable [Cilium coexistence trial](../../../../scripts/ci/cilium-migration-check.py)
   for Flannel, thick Multus, and Cilium. It verifies cross-overlay Pod and
   Service connectivity, DNS, and the interface and IP of a synthetic Multus
   secondary attachment. It repeats the attachment and connectivity checks
   after restoring Flannel as the primary network.
2. Publish and admit the exact chart images through the Harbor image pipeline.
   Register the suspended Application through GitOps, then implement the protected
   node-by-node cutover and rollback. Include eviction feasibility and retain
   a working route to the Talos and Kubernetes APIs throughout the cutover.
   The standalone `node-migration.yaml` selector is for the cutover stage
   after the chart installs its CRD. It allows Cilium to write its primary
   CNI configuration on a selected node while retaining the Multus and
   Flannel configuration files. The staged Helm Application does not include
   this manifest. Before introducing the first selector label in the live
   cluster, qualify Multus primary delegation, Istio ambient enrollment, and
   any approved secondary attachments in a trial that reflects production.
   Rehearse rollback and verify Pod, Service, and DNS connectivity on the
   restored network. The disposable coexistence trial covers the Flannel and
   Multus portion of this qualification.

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

The [cutover patch](../../../../clusters/homelab/talos/patches/cilium-cni.yaml) disables the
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


The [rollback patch](../../../../clusters/homelab/talos/patches/cilium-cni-rollback.yaml)
restores the Flannel selection. Use it as part of a coordinated rollback
that restores Flannel routing and Multus delegation before recreating
affected workloads. Preserve kube-proxy throughout both changes.
