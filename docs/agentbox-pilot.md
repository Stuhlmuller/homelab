# AgentBox Kubernetes pilot

This is a staged, CLI-only pilot. Merging its foundation registers disabled Argo
applications; it does not install Kata, label a worker, start a box, publish an
image, or grant a person access. Live acceptance is still required.

## What this change owns

| Source | Responsibility |
| --- | --- |
| [Foundation](../clusters/homelab/apps/agentbox-foundation/kustomization.yaml) | Two developer namespaces, test identities, quota, admission and network policy |
| [Local-path application](../clusters/homelab/apps/agentbox-foundation/local-path-application.yaml) | Separate, disabled provisioner and `agentbox-local` StorageClass |
| [AppProject](../clusters/homelab/argocd/self-management/agentbox-pilot-appproject.yaml) | Exact source repositories, namespace destinations and resource kinds |
| [Registration](../IaC/homelab/us-west-2/apps/agentbox-foundation/stack.hcl) | Foundation Application with automatic sync, pruning, self-healing and retries disabled |

The companion Kata change supplies `platform-agentbox-kata`, RuntimeClass
`agentbox-kata`, and worker qualification. The runtime image, provider package
and their build remain in the separate AgentBox Kubernetes provider repository.
There is no image consumer or fabricated digest in this foundation.

The foundation and provisioner require separate manual syncs. The provisioner
is a child Application, so registering or syncing the foundation does not start
it. No live platform root includes its storage resources. Do not enable
automatic sync as a shortcut around qualification.

The [Kuma catalog](../clusters/homelab/apps/uptime-kuma/monitors.json) classifies
the provisioner as staged even when its child Application exists after the
foundation sync. Before syncing the provisioner itself or enabling its
automatic sync, change that classification to active and add enabled coverage
for its actual workloads in the same reviewed activation change. A staged
catalog entry does not establish live workload health.

## Developer boundary and capacity

`agentbox-pilot-a` and `agentbox-pilot-b` are separate developer boundaries.
Each contains a test `agentbox-developer` service account, a namespaced role
matching the provider's tested RBAC example, and a cluster role that can only
get that namespace. An operator must issue short-lived test credentials through
the existing private access path. No bearer token or token Secret is committed.
Replace the individual subject through review when real developer identities
are known; do not bind a broad authenticated-user group.

The role can manage its own StatefulSets, Services and PVCs and can inspect,
exec into and port-forward its own Pods. It cannot manage namespaces, RBAC,
policies, service accounts, Secrets, nodes or storage infrastructure. Boxes
belonging to one developer share this namespace trust boundary. The local CLI's
box filter is convenience, not authorization, and multiple laptops do not share
their local AgentBox inventory automatically.

Workload admission requires `agentbox-kata`, the unprivileged
`agentbox-runtime` service account, disabled token automounting and ordinary
scheduler placement. It validates both StatefulSet templates and resulting
Pods. Workloads cannot select a PriorityClass or supply nonzero numeric priority;
the API server's normal default of numeric zero remains allowed. RuntimeClass
scheduling requires a worker labeled
`agentbox.dev/kata-pilot=qualified`; this change labels no node. Baseline Pod
Security permits the provider's root initialization and root supervisor while
blocking privileged containers, host namespaces and direct hostPath volumes.
An additional volume-source allowlist admits only PVC mounts, preventing inline
NFS/CSI mounts from bypassing the StorageClass and Pod network boundaries.
Normal agent commands run as the runtime's `vscode` user. Restricted auditing
and warnings remain enabled.

The initial assumption is **1 CPU, 2 GiB memory and a 5 GiB PVC per box**. Each
namespace allows two boxes, two PVCs and two internal Services, with aggregate
limits of 3 CPU, 5 GiB memory and 10 GiB requested storage. Two boxes including
the proposed Kata overhead of 250m CPU and 130 MiB each account for 2.5 CPU and
4,356 MiB. LimitRange defaults cover the provider's otherwise unbounded init
container. These are scheduling and request limits, not proof that any current
homelab node has sufficient spare resources. Qualify capacity for both
developers together, host services, helpers and image storage before use.

## Storage and networking

After worker qualification, `agentbox-local` dynamically allocates a fresh
node-local directory per PVC under `/var/lib/agentbox-workspaces`. Its current
node-path allowlist is empty: the owner must add only the qualified worker and
that dedicated path through review. An unknown node is always rejected, even
if a developer forges a PVC's selected-node annotation. Remove the node-path
entry when withdrawing qualification. It uses the repository's existing pinned
Rancher chart, provisioner and helper images, `WaitForFirstConsumer`, and the
qualified-node topology. POSIX `chown`, private file modes and the provider's
`home`, `workspace` and `run` subPath mounts must pass a real Kata test before
account login. The guest-squashed default NFS class is rejected by admission.
Existing Cordium volumes and its retired workspace controller are not used.

Only `agentbox-storage` permits the local-path helper's hostPath access. The
chart's namespaced Role creates/deletes helpers there; its cluster Role supplies
the provisioner PV/PVC, node, storage-class, event and watch permissions. Neither
developer account receives these rights. The controller also requires the
qualified-node label. Helpers do not receive system-critical priority.

Local-path storage is tied to its node, is not replicated, and does not enforce
the PVC's requested byte capacity. The 5 GiB claim is a planning allocation;
monitor actual node disk use. Stopping a box keeps its PVC; destroying it
deletes the PVC and, with this class's `Delete` reclaim policy, its directory.
Use disposable repositories and accounts for the initial pilot. Node loss or
loss of its local data is not an automatic failover/recovery path.

Each developer namespace has default-deny ingress and egress. Explicit egress
permits cluster DNS and public IPv4 TCP 443 for native account login, provider
APIs, public connectors and HTTPS Git. Private, loopback, link-local,
carrier-grade NAT, benchmark and multicast/reserved ranges are excluded. This
permits public HTTPS generally; it is not a provider-domain allowlist. IPv6
internet, SSH Git and private connectors need a separately reviewed exception.
There is no Ingress, external Service or dashboard. Native interaction uses
the user's authenticated Kubernetes exec/port-forward path.

**Network isolation is not accepted yet.** The repository's staged Cilium
configuration has `policyEnforcementMode: never`; declaring these policies
does not enforce them. Before issuing developer access, complete the existing
[network-policy qualification](runtime-isolation.md#staged-networkpolicy-enforcement)
for the actual data plane
and test denial of other developer Pods, cluster/private addresses and metadata
addresses while DNS, required public HTTPS and port-forward still work. Include
the node/host traffic behavior and externally routed homelab addresses in that
review; standard NetworkPolicy alone is not a host firewall or a universal
destination-identity boundary.

## Private image and credentials

Harbor is this homelab's existing registry. The proposed runtime belongs in its
private `homelab` project, with an immutable digest from a successful protected
publication. Publication requires authenticated push access; anonymous pull
must fail. The existing
[NOFX private-image contract](nofx-private-images.md) and
[protected publisher](../.github/workflows/nofx-images.yml) illustrate the
reviewed-main, protected `homelab-production`, SSM and separate pull-verification
flow. They do not authorize reuse of the NOFX credential or publication target.

The provider repository must build from a clean, allowlisted context before
registry login. Its Docker layers, build arguments, caches and uploaded
artifacts must contain no account auth, `.env` files, keys, kubeconfig or user
workspace. Review the complete image, including deleted files in older layers.
Account credentials arrive only after startup through the developer's normal
AgentBox login and remain runtime data on that developer's PVC.

Use a dedicated project-scoped publisher robot only in protected CI, and a
different pull-only robot for the pilot. Follow the homelab's SSM/ExternalSecret
pattern to deliver a namespace `harbor-pull` image-pull Secret after the real
credential and reader permissions exist. Do not give boxes the publisher
credential. No new credential, SSM slot, ExternalSecret or image reference is
provisioned by this PR.

A Harbor project-scoped reader can read every image in that project. Before
issuing it into developer namespaces, the owner must either approve access to
all private `homelab` artifacts or choose a dedicated private AgentBox project.
Developer workload-creation privileges can reference namespace Secrets in
container environment variables; treat even
pull-only credentials as accessible to that developer. The provider's
`imagePullSecrets` field normally supplies the kubelet without mounting the
credential into a box, but it is not a secrecy boundary against that developer.

## Activation order

1. Review and merge the paired staged changes; register applications through
   the existing Terragrunt workflow. Confirm all three Applications remain
   disabled: foundation, local-path provisioner and Kata platform. The project
   registration is an authorization prerequisite, not runtime readiness.
2. Qualify a dedicated worker's hardware/KVM, exact Talos extension and runtime
   compatibility, spare capacity and local storage. Install the reviewed Kata
   node configuration separately and verify those prerequisites. No worker is
   selected by this PR; the label does not itself prove workload acceptance.
3. Review the explicit local-path node entry for the qualified worker and
   `/var/lib/agentbox-workspaces`; the committed empty allowlist provisions
   nothing. Apply the reviewed node label while developer access remains
   withheld, then manually sync the foundation, Kata RuntimeClass and local-path
   Applications. Do not issue developer credentials
   until admission, storage and network tests below pass. The operator performs
   qualification with temporary scoped test credentials through the private
   access process.
4. Publish and completely pull the private runtime image at its real digest;
   finish the project-reader decision and namespace pull-secret delivery.
5. Perform actual `agentbox-kata` execution and overhead checks with the
   published image. Repeat provider lifecycle and both-direction namespace
   isolation checks using the two test accounts. Test omission/change of RuntimeClass,
   direct host access, wrong storage class, external Service and quota excess
   as rejected requests. Complete the priority checks below and confirm ordinary
   initialization still succeeds.
6. Verify ownership/mode, write/read, stop/start, Pod replacement with retained
   PVC, then destruction and volume reclamation. Prove DNS/provider access,
   denied cross-namespace/private egress and authenticated port-forward under
   the actual CNI. Record versions and results without credentials.
7. Complete the following native account and connector acceptance separately
   for Claude and Codex before onboarding real developers.

## Developer CLI flow after acceptance

From the approved provider repository checkout, install its pinned dependencies
and local plugin. AgentBox 0.34.0 and Node.js 22.12+ are the provider's tested
versions; operators supply the accepted kubeconfig context, namespace and image
digest. The uppercase arguments below are documentation placeholders only.

```sh
npm ci
npm run build
npm install -g @madarco/agentbox@0.34.0
agentbox plugin add "$PWD"

node dist/cli.js configure \
  --context YOUR_SCOPED_CONTEXT \
  --namespace agentbox-pilot-a \
  --image VERIFIED_PRIVATE_IMAGE_AT_DIGEST \
  --image-pull-secret harbor-pull \
  --service-account agentbox-runtime \
  --runtime-class agentbox-kata \
  --storage-class agentbox-local \
  --cpu 1 --memory 2 --disk 5
node dist/cli.js doctor

cd /path/to/your/project
agentbox claude login
agentbox codex login
agentbox claude --provider kubernetes --name pilot-claude \
  --size 1-2-5 --no-portless --no-attach
agentbox codex --provider kubernetes --name pilot-codex \
  --size 1-2-5 --no-portless --no-attach
agentbox list
agentbox claude attach pilot-claude --inline
```

After returning to the local terminal:

```sh
agentbox codex attach pilot-codex --inline
agentbox shell pilot-claude
agentbox stop pilot-claude
agentbox start pilot-claude
agentbox claude attach pilot-claude --inline
```

The upstream guided login uses Docker on the developer's local endpoint. The
remote runtime does not require a Docker daemon. Native agent creation seeds
that account's normal configuration into the box; do not substitute generic
`agentbox create` when testing account handoff. For a deliberately agentless
box, `agentbox create --provider kubernetes --name pilot-shell --size 1-2-5
--no-portless` is available after freeing one of the two quota slots.

Confirm the account identity, run a simple native prompt, then make a read-only
request through an already authorized hosted connector. Repeat after reconnect,
stop/start, operator Pod replacement retaining the PVC, and the account's
ordinary token-refresh interval. A copied token or working prompt alone does
not prove that a particular account's connectors are available to its native
CLI. Record the native CLI version and connector actually tested.

`agentbox destroy pilot-claude` asks for confirmation and removes that box and
its PVC. Detaching leaves the box running. Stop remaining boxes at the end of
the pilot; deleting a namespace or enabling Argo pruning is not a safe cleanup
shortcut for account-bearing volumes.

## Validation and rollback

Before activation, an operator must confirm that the cluster has no global
default PriorityClass:

```sh
kubectl --context YOUR_OPERATOR_CONTEXT get priorityclasses -o json |
  jq -e 'all(.items[]; .globalDefault != true)'
```

Kubernetes [priority admission](https://github.com/kubernetes/kubernetes/blob/v1.35.0/plugin/pkg/admission/priority/admission.go)
injects a global default's class name into otherwise ordinary Pods. The pilot
rejects that name, including a global default with value zero. If this check
fails, keep developer access disabled and review an explicit priority design;
do not remove a cluster-wide default to activate this pilot. Priority zero does
not prevent preemption of negative-priority workloads.

After an ordinary provider box starts, use its developer context for these
server dry runs against the existing StatefulSet. Both requests must be denied
by `agentbox-pilot-workloads`, and the stored workload must remain unchanged:

```sh
kubectl --context YOUR_SCOPED_CONTEXT -n agentbox-pilot-a \
  patch statefulset YOUR_BOX_STATEFULSET --type merge --dry-run=server \
  -p '{"spec":{"template":{"spec":{"priorityClassName":"system-node-critical"}}}}'
kubectl --context YOUR_SCOPED_CONTEXT -n agentbox-pilot-a \
  patch statefulset YOUR_BOX_STATEFULSET --type merge --dry-run=server \
  -p '{"spec":{"template":{"spec":{"priority":1}}}}'
```

Repeat the first request with `system-cluster-critical` and for developer B in
`agentbox-pilot-b`. Confirm the normal resulting Pods have no selected priority
class and numeric priority zero. A successful metadata-only dry-run patch must
still work, proving normal updates are permitted.

The focused offline suite renders the real Kustomization and checks scoped
management permissions, runtime/storage/priority admission selection, network boundaries,
quota accounting and dormant application registration. Run it in the repo's
normal toolchain:

```sh
nix develop --command python3 -I scripts/ci/agentbox-foundation-test.py
nix develop --command bash scripts/ci/conftest-policies.sh
nix run .#validate
git diff --check
```

Offline checks do not establish Talos/Kata support, Kubernetes admission
execution, private publication, CNI enforcement or account/connector behavior.
All remain explicit activation gates. With no activation, reverting the source
removes only the staged registration/authorization proposal. After activation,
first stop owned boxes, protect any data to retain, and follow a reviewed
decommission plan; the local-path `Delete` policy makes PVC destruction
irreversible without a separate backup.
