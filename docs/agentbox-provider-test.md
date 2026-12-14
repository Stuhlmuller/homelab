# Test the AgentBox Kubernetes provider

This test creates a disposable box through the provider in `agentbox-pilot-b`.
The existing OpenCode box in `agentbox-pilot-a` keeps its current policy,
network, runtime and volumes. Namespace B starts with
`agentbox.dev/provider-test: disabled`; merging this source does not start a
box or enable developer access.

## Operator setup

The owner must finish these site-specific steps before enabling the test:

1. Select and qualify a Linux amd64 **worker** with KVM, capacity and the
   matching Talos Kata extension using the [Kata runbook](agentbox-kata.md).
   Record the real selections in `scripts/config/agentbox-kata.json`, including
   the published image from `scripts/config/agentbox-acer.json`. The existing
   host checker rejects control-plane nodes; the running acer container does
   not qualify a Kata worker.
2. In a reviewed activation change, extend the existing
   [local-path allowlist and topology](../clusters/homelab/apps/agentbox-foundation/local-path-application.yaml)
   to that worker and `/var/lib/kubelet/agentbox-workspaces`, retaining the acer
   entry and both existing claims. Qualify the scoped Cilium agent and CNI
   binaries on the **same** worker with enforcement enabled. Current storage
   and the [Cilium pilot overlay](../clusters/homelab/platform/cilium/values-agentbox.yaml)
   cover only acer. Do not select the migration overlay that disables
   enforcement or expand to unrelated nodes as part of this test.
3. Reconcile the foundation and qualified Kata RuntimeClass. Install the
   [provider network](../clusters/homelab/platform/agentbox-kata/network/kustomization.yaml)
   through the explicit operator path below. Verify namespace B's
   `harbor-pull` ExternalSecret is Ready. Only after this preparation and
   admission dry runs pass, change the B namespace's activation label to
   `enabled` in reviewed source and reconcile it. Keep test credentials scoped
   to B; its developer role cannot change the activation label or policies.

These are operator activation steps, not changes performed by the provider.
The worker name, installed Talos schematic/extensions and live capacity are
not available from this repository. Fill those selections before activation;
do not infer them from the running runc box or invent a node image.

Before applying the network-owner policy, audit live Multus consumers. This
policy requires unescaped selection annotations cluster-wide so JSON encoding
cannot conceal a reference from its ownership check. Existing source uses
literal network names. Ordinary literal names and unescaped JSON for other
networks remain allowed.

Use your existing operator context. From the homelab checkout, with B still
disabled and the consumer audit complete, server-dry-run the network, then
reconcile its owner policy and denials:

```sh
agentbox_operator_context=YOUR_OPERATOR_CONTEXT
agentbox_network=clusters/homelab/platform/agentbox-kata/network

kubectl --context "$agentbox_operator_context" apply --server-side \
  --dry-run=server -k "$agentbox_network"
kubectl --context "$agentbox_operator_context" apply --server-side \
  -f "$agentbox_network/owner.yaml" -f "$agentbox_network/isolation.yaml"
kubectl --context "$agentbox_operator_context" get validatingadmissionpolicy \
  agentbox-provider-workloads agentbox-kata-network-owner -o yaml
```

Resolve any admission type-check errors before continuing. Use server dry
runs to verify B rejects workloads while disabled and that other namespaces
cannot select `agentbox-kata-primary`; those admission checks do not need the
attachment to exist. After these checks pass, make the attachment available:

```sh
kubectl --context "$agentbox_operator_context" apply --server-side \
  -f "$agentbox_network/primary.yaml"
```

Do not enable B if the owner rules or Cilium policy are absent. The new primary
delegate chains Flannel, portmap and Cilium; B stays outside the operator
pilot's Istio enrollment. Actual Kata networking must pass the checks below
before handing the namespace to a developer.

## Install and configure the client

Use Node.js 24 (22.13+ is supported for development) and AgentBox 0.34.0.
The provider checkout must include the `--pod-annotation` change; it also
includes the merged Kata exec-forwarding and doctor fixes. Use the reviewed
revision `ee20e4c82de4d1fbb8005d17d57a480f6552b3aa` from
[provider PR #7](https://github.com/SilverC/agentbox-provider-k8s/pull/7).

From the homelab checkout, retain its location, then move to the provider
checkout and build the plugin:

```sh
agentbox_homelab_dir="$PWD"
cd /path/to/agentbox-provider-k8s
npm ci
npm run build
npm install -g @madarco/agentbox@0.34.0
agentbox plugin add "$PWD"

node dist/cli.js configure \
  --context YOUR_PILOT_B_CONTEXT \
  --namespace agentbox-pilot-b \
  --image "$(jq -r .runtimeImage "$agentbox_homelab_dir/scripts/config/agentbox-acer.json")" \
  --image-pull-secret harbor-pull \
  --service-account agentbox-runtime \
  --runtime-class agentbox-kata \
  --storage-class agentbox-local \
  --pod-annotation v1.multus-cni.io/default-network=agentbox-kata-primary \
  --forward-transport exec \
  --cpu 1 --memory 2 --disk 5
node dist/cli.js doctor
```

Use the same published digest in the Kata inspection configuration. Installing
this client does not require rebuilding the unchanged runtime or issuing new
registry credentials. `doctor` checks configuration and permissions; a passing
result is not evidence of Kata execution or network isolation.

## Run the provider smoke test

Use the CLI from a disposable local project directory. The first box is
agentless and contains no account credentials:

```sh
agentbox create --provider kubernetes --name homelab-test \
  --size 1-2-5 --no-portless
agentbox shell homelab-test
```

In the box, write a nonsecret marker and exit:

```sh
printf 'provider-ok\n' > /workspace/provider-test.txt
exit
```

The operator must now run the existing `agentbox-kata-check.py box` inspection
for this box in namespace B and verify its actual guest, worker, image and
volume ownership. Confirm that its Cilium endpoint owner UID and IP match the
Pod, both directions enforce policy, DNS over UDP/TCP and public HTTPS work,
and private/API/namespace-A traffic and ingress are denied. Include successful
positive controls and policy-drop evidence. These checks qualify the actual
worker and Kata network, not merely the presence of policy objects.

From the local shell:

```sh
agentbox stop homelab-test
agentbox start homelab-test
agentbox shell homelab-test
```

Inside the restarted box:

```sh
cat /workspace/provider-test.txt
exit
```

Require `provider-ok`. Repeat the guest/network checks after replacement.
Verify B's scoped identity cannot read or exec into A, manage namespaces,
change admission, or read Secrets directly. A working administrator shell is
not a scoped-RBAC test. Before real agent/account onboarding, complete the
remaining [Kata acceptance](agentbox-kata.md#controlled-box-acceptance),
including the provider's exec-forwarded bridge/preview path.

After a successful disposable test, remove only that box:

```sh
agentbox destroy homelab-test
```

Confirm its StatefulSet, Service and PVC are removed and the provisioner
reclaims only its directory. Never use namespace deletion, pruning, or the
operator box's name as test cleanup. On failure, stop the test box and retain
its PVC while inspecting the first error; keep developer access withheld.

## Disable the test

Stop the provider-created boxes first. Restore the B activation label to
`disabled` through reviewed source. This blocks new workload creation and
updates; it does not terminate existing Pods or remove PVCs. Keep the network
policies until the test endpoints are gone. Existing shared replica rules
continue to permit scaling to zero. The operator pilot in A is unchanged.

## Validation

Run `nix develop --command python3 -I scripts/ci/agentbox-foundation-test.py`,
the repository's normal policy/static gates, and the provider's normal checks.
The foundation suite renders the dormant network and checks activation,
namespace ownership, the image contract and egress boundaries. A real local
Kubernetes API validates admission/RBAC during development. Neither establishes
live Talos/Kata/Cilium acceptance; record that separately at the tested revision.
