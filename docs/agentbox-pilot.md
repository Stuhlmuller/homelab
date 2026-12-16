# AgentBox Kubernetes pilot

## Container-only pilot on acer

The operator pilot is paused during the Cilium primary-CNI transition.
The AgentBox StatefulSet and inference Deployment both specify zero replicas.
Both PVCs remain retained. Keep `agentbox-pilot-b` closed and leave the Kata
Application disabled.
The earlier worker qualification and developer onboarding plan below is
historical. It does not authorize another box or a VM.

The [box](../clusters/homelab/apps/agentbox-foundation/acer/box.yaml) uses
the [published build](../scripts/config/agentbox-acer.json), one CPU,
2 GiB of memory and a 5 GiB local claim. Run the packaged supervisor
directly with `agentbox-ctl daemon`. The provider's default bootstrap needs
root and sudo. This operator pilot uses authenticated Kubernetes exec,
a read-only root filesystem, no added capabilities and no service-account
token. It has no developer credentials. Its sole browser route is the
[password-protected OpenCode UI](#private-opencode-browser) on Tailscale.

The initializer creates private workspace directories and maps the image's
`vscode` account to UID and GID 10001. Only the initializer mounts the
volume root. The supervisor sees its writable subdirectories and read-only
account files. On each Pod sandbox creation the initializer waits for an
operator signal. No approval file survives replacement. Keep access to
exec, the workspace and the developer service accounts restricted to the
operator. Re-evaluate these assumptions before granting developer access.

The Talos kubelet runs in its own mount namespace. On acer the writable
`/var/lib/kubelet` bind lets kubelet and containerd resolve the same
`subPath` files. A host-only path under `/var/lib/agentbox-workspaces`
left kubelet seeing empty directories where the initializer had created
files. A bound PVC keeps its original path even after a provisioner update.
Keep the original `abx-acer-653a2b45-data` claim offline. The pilot uses
`abx-acer-653a2b45-workspace`. Together the claims use the namespace's
two-claim, 10 GiB request allowance. These are planning allocations on
node-local storage. Watch node disk usage.

### Bring up the operator pilot

Use the ordinary Multus primary after the four-node Cilium handoff.
The two namespaces enroll in Istio ambient. Neither Pod template selects
an attachment. Keep both replicas at zero, both namespace holds and
the temporary admission denial while changing the network owner.

1. Require manual sync for the foundation, both quotas enforced and both
   PVCs retained. Check the live admission binding and compare the
   permanent owner rule with the prior reviewed revision. Preserve the
   final maintenance denial. Stop if the live validations differ otherwise.
2. Sync the foundation admission rules manually. Update only the permanent
   rule in the operator-owned [network owner](../clusters/homelab/platform/cilium/agentbox-network-owner.yaml)
   with a JSON Patch. Test UID, resource version and the entire prior
   validations list before replacing index zero. Preview with
   `--dry-run=server`. Never apply the baseline over the temporary denial.
3. Verify the denial remains effective and the policies have no type-check
   warnings. Require zero pilot Pods, zero inference Pods and zero Pod
   quota usage in both pilot namespaces. Run the
   [endpoint comparison](../clusters/homelab/platform/cilium/README.md#final-comparison-and-rollback)
   for active workloads. The earlier pre-install hold check requires an
   empty endpoint inventory and only applies before coexistence.
   Reconcile each stopped template independently. Confirm unchanged
   claim names and UIDs.
4. Before releasing any hold, verify policy enforcement on the actual
   primary network, DNS over both transports, strict mTLS, the inference
   identity and denial of unapproved traffic. Keep the operator pilot
   stopped until a reviewed restart. Use one writer for the retained
   workspace. Check the restored workspace and the proxy after restart.

For rollback, preserve the hold and revert the templates and owner rule
together through review. The old attachment requires the original pilot
overlay with Flannel. Do not select it on the steady network.

#### Historical chained pilot

The following procedure describes the original pilot revision only.
Do not use it with the current templates or to release the migration hold.

1. Verify the [scoped chain](../clusters/homelab/platform/cilium/README.md#agentbox-network-qualification),
   route receipt, agent images, node headroom, existing Multus delegation,
   ambient node-agent health and ordinary workload traffic. Require no
   other Cilium rollout, no existing unrelated endpoints and no drain.
   Use the reviewed `platform-cilium` Terragrunt unit. Check the manual
   Application uses the pilot overlay last before syncing. One agent and
   one operator must run on acer. Retain kube-proxy and Flannel everywhere.
2. Verify the foundation revision, including admission, namespace enrollment,
   quotas and both synced Harbor targets. Manually sync the dedicated
   local-path Application. Only acer can provision a directory under
   `/var/lib/kubelet/agentbox-workspaces`. Check the live
   `agentbox-local-path-config` node path before creating a claim. Never
   mount the parent kubelet directory into a Pod. Retain the claim on
   shutdown.
3. Apply the operator resources from reviewed main in the order below.
   Use server-side dry runs first and inspect the admission policy status
   for errors before making the attachment selectable.

```sh
net=clusters/homelab/platform/cilium
pilot=clusters/homelab/apps/agentbox-foundation/acer
kubectl apply --server-side -f "$net/agentbox-network-owner.yaml"
kubectl apply --server-side -f "$net/agentbox-isolation.yaml"
kubectl apply --server-side -f "$net/agentbox-primary.yaml"
kubectl apply --server-side -f "$pilot/runtime.yaml"
kubectl apply --server-side -f "$pilot/box.yaml"
```

4. Require exactly one managed endpoint in `agentbox-pilot-a`. Match its owner UID, IP and Ready
   state to the initializing Pod. Require ambient redirection, a ztunnel
   registration for that UID, and both directions of Cilium enforcement.
   Resolve a cluster name over both UDP and TCP from the initializer, then
   verify an external HTTPS response with certificate validation. The pilot
   opts into [Istio DNS capture](https://istio.io/latest/docs/ops/configuration/traffic-management/dns-proxy/).
   Without capture, ztunnel can send TCP DNS to a CoreDNS Pod address
   outside the Service IP allowed by Cilium. Keep private Pod ranges closed.
   Confirm private and host requests cannot return data, including the API
   by service and node address. Compare Cilium policy drop counters around
   each request. Verify ingress denial with a controlled client. A TCP
   connection to the local proxy alone cannot prove upstream reachability.
   Fail closed on missing evidence. Repeat after every replacement.

The Cilium policy keeps namespace-wide ingress and egress denied. Only the
`agentbox-runtime` service account receives DNS and public IPv4 TCP 443. The
runtime needs changing public destinations for native account login, provider
APIs, connectors and HTTPS Git; this is general public HTTPS, not an FQDN
allowlist. Private and reserved IPv4 ranges remain blocked. IPv6, SSH Git and
private connectors need separate review.

Cilium Pod egress policy does not restrict containerd image pulls, which occur
over the node network before the Pod endpoint exists. The pilot uses a
project-scoped Harbor pull credential, and its separate admission policy
requires the exact digest-pinned Harbor image; it currently denies direct
registry references. Keep that admission policy enabled. This is not evidence
of node-level network restriction.

```sh
ns=agentbox-pilot-a
pod=abx-acer-653a2b45-0
kubectl -n "$ns" get pod,cep -o wide
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg endpoint list
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg bpf metrics list
```

5. Once the checks pass for this Pod, signal its waiting initializer.
   Check the process identity, supervisor status, workspace persistence
   across replacement and ordinary same-node and cross-node connectivity.

```sh
kubectl -n "$ns" exec "$pod" -c initialize-data -- bash -c 'kill -USR1 1'
kubectl -n "$ns" wait --for=condition=Ready "pod/$pod" --timeout=120s
kubectl -n "$ns" exec "$pod" -c agent -- id
kubectl -n "$ns" exec "$pod" -c agent -- agentbox-ctl status --json
```

Stop on failed checks. Scale the named StatefulSet to zero, check endpoint
removal and retain the PVC. Withdraw the operator RuntimeClass and pilot
attachment before removing policy. Keep unrelated networks intact. Do not
remove shared CRDs, restart other workloads or modify node CNI files. Check
normal traffic again before any further change.

### OpenCode through LiteLLM

Run OpenCode from the pilot shell. Prompts and responses go to OpenRouter
and the homelab Langfuse project. Keep private data out of prompts.

```sh
kubectl -n agentbox-pilot-a exec -it abx-acer-653a2b45-0 -c agent -- bash
opencode models
opencode run --pure --title "Pilot check" "Reply with exactly PILOT_OK. Do not use tools."
```

The only model should be `litellm/openrouter/free`. The selected free model
can vary. Check for a Langfuse generation with caller `agentbox`, matching
input and output and token usage. Repeat the isolation checks above.
Direct access to LiteLLM, the API and unrelated Pods must remain blocked.

#### Operator setup and recovery

1. Verify two-Pod capacity before rolling LiteLLM. If necessary, pause only
   the pilot and retain both claims. Wait for the reviewed gateway revision.
   Apply the network owner and primary attachment above, then the
   [inference endpoint](../clusters/homelab/apps/agentbox-foundation/acer/inference.yaml).
   These are operator resources. Recreate only the proxy after a proxy
   ConfigMap change.

```sh
kubectl apply --server-side --dry-run=server -f "$pilot/inference.yaml"
kubectl apply --server-side -f "$pilot/inference.yaml"
kubectl -n ai rollout status deployment/agentbox-inference
kubectl -n ai get cep -l app.kubernetes.io/name=agentbox-inference
```

2. Check Cilium manages the box and its dedicated proxy. Only the proxy
   identity receives the pilot's extra TCP 15008 grant. Istio requires
   the pilot principal over mTLS on port 4000. Nginx accepts only POST to
   the fixed LiteLLM chat path. Confirm a management path returns 404
   and unauthenticated chat fails.
3. Issue one native LiteLLM virtual key with user ID and alias `agentbox`,
   models `["openrouter/free"]` and allowed routes
   `["/v1/chat/completions"]` through the authenticated operator interface.
   Send only the virtual key by private standard input to
   `/home/vscode/.config/opencode/agentbox-key` in the container, mode
   0600, directory mode 0700. Never pass keys as arguments. Processes
   running as the pilot user can read this limited key.
4. Install OpenCode under the non-root user's home. The pilot uses
   `opencode-ai@1.19.6`. Install the [settings](../clusters/homelab/apps/agentbox-foundation/acer/opencode.json)
   as `/home/vscode/.config/opencode/opencode.json` and verify the model
   list and live request above. Keep sharing and fallback providers disabled.

For rollback, block the key in LiteLLM and verify rejection. Revoke before
claim reuse. Delete the pilot's `agentbox-inference` Cilium grant before
withdrawing the proxy. Remove its Deployment before its policies and Service.
Restore the previous network owner, attachment and gateway policy through
reviewed changes. Retain the workspace and existing pilot isolation.

### Private OpenCode browser

Connect to Tailscale and open [OpenCode](https://agentbox.stinkyboi.com)
with username `opencode`. Copy the password on an authorized Mac without
printing it. Clear the clipboard after login.

```sh
kubectl -n agentbox-pilot-a exec abx-acer-653a2b45-0 -c agent -- cat /home/vscode/.config/opencode/web-password | pbcopy
```

This grants command execution as the pilot user. Code in the box can read
that user's files, including both credentials. Keep the box operator-only.
The [supervisor service](../clusters/homelab/apps/agentbox-foundation/acer/agentbox.yaml)
runs OpenCode 1.19.6's bundled UI and API on port 8080. It exports the
password only to the server process. It checks the private file before
launch and expects an unauthenticated HTTP 401 for readiness.

1. After the isolation and inference checks, verify that no other unit owns
   port 8080 or `/workspace/agentbox.yaml`. On first install, create the
   independent password in the private OpenCode home. Keep it on the claim.
   The exclusive writes below refuse to replace existing files.

```sh
box_exec() {
  kubectl -n agentbox-pilot-a exec -i abx-acer-653a2b45-0 -c agent -- "$@"
}
box_exec python3 - <<'PY'
import os, pathlib, secrets
os.umask(0o077)
with pathlib.Path("/home/vscode/.config/opencode/web-password").open("x") as f:
    f.write(secrets.token_urlsafe(36))
PY
box_exec sh -ec 'set -C; cat > /workspace/agentbox.yaml' < "$pilot/agentbox.yaml"
box_exec agentbox-ctl validate /workspace/agentbox.yaml
box_exec agentbox-ctl reload
box_exec agentbox-ctl status
```

2. Require 401 for both `/` and `/global/health` on loopback without a
   password, then 200 with valid credentials. Keep credentials out of URLs,
   logs and command arguments. Check the namespace has strict mTLS and
   the baseline allow-nothing policy. Apply only the [web exception](../clusters/homelab/apps/agentbox-foundation/acer/web.yaml)
   after inspecting the server dry run.

```sh
kubectl apply --server-side --dry-run=server -f "$pilot/web.yaml"
kubectl apply --server-side -f "$pilot/web.yaml"
```

3. Confirm the private DNS answer matches `traefik-private`. Test trusted
   HTTPS, credential rejection, a browser prompt via the free model and
   denied direct ingress from other Pods. The private router rejects foreign
   origins. Cilium admits only the ambient tunnel from Flannel peers.
   Istio restricts the inner connection to the Traefik service account
   on 8080. Keep the supervisor port closed.

For rollback or credential rotation, withdraw `web.yaml` first, then run
`box_exec agentbox-ctl stop opencode-web`. Remove only this service from the
workspace configuration and reload for permanent shutdown. Revert private
DNS and the route through Git. To rotate, replace only the password file
with a freshly generated mode-0600 file, start the unit, verify the old
password fails and repeat acceptance before restoring access. Rotate after
claim restore. Retain the claim and the separate inference configuration.

## Earlier developer pilot design

This was a staged, CLI-only pilot. Merging its foundation registers disabled Argo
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
`agentbox-kata`, and worker qualification. The runtime Dockerfile and provider
package remain in the public AgentBox Kubernetes provider repository.
[The image build](../builds/agentbox/source.json) pins that source by commit and
archive hash. The pilot still has no selected image digest or running box.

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
node-local directory per PVC under `/var/lib/kubelet/agentbox-workspaces`. Its current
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
monitor actual node disk use. Stopping a box keeps its PVC. Destroying a box
can remove the claim and, by default, the backing directory. Both existing
pilot volumes have a separate [retention hold](repo-rules.md#protect-existing-local-workspace-volumes).
Preserve both claims, their directories and their off-node backups.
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

**The wider developer network is not accepted for fleet access.** The
original operator pilot used a separate acer overlay. Both the coexistence
and steady transition values keep Cilium policy enforcement disabled. Before expanding beyond the pilot, complete the existing
[network-policy qualification](runtime-isolation.md#staged-networkpolicy-enforcement)
for the actual data plane and test denial of other developer Pods,
cluster/private addresses and metadata addresses while DNS, required public
HTTPS and port-forward still work. Include node/host traffic and externally
routed homelab addresses; standard NetworkPolicy alone is not a host firewall
or a universal destination-identity boundary.

## Private image and credentials

Harbor is this homelab's existing registry. The runtime belongs in the dedicated
private `agentbox/agentbox-runtime` repository. Its pull robot cannot read the
unrelated private `homelab` project. Public source access removes the need for a
cross-repository GitHub token; Harbor push and pull still require authentication.

[The fixed build](../builds/agentbox/build.sh) downloads the reviewed provider
commit anonymously and verifies its archive SHA-256. It runs the provider's
actual Docker context check and builds before registry credentials are acquired.
Only ten approved runtime/license files reach the Docker context. The provider
pins its Node base and AgentBox runtime archive; Debian package installation
still resolves packages during the build. The resulting image is therefore
selected by its verified registry digest, not an assumption of identical bytes
across rebuilds. The source is GPL-3.0-only with retained upstream notices.

Account auth, `.env` files, private keys, kubeconfig and developer workspaces
are excluded from the build. Account credentials arrive after startup through
the developer's normal AgentBox login and remain runtime data on that
developer's PVC. The image build does not log in to Claude or Codex.

The [shared SSM declarations](../IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl)
generate independent `agentbox-robot-push-password` and
`agentbox-robot-pull-password` parameters under `/homelab/harbor/`. Land and apply
that prerequisite through the existing reviewed private-plan path before
merging the Harbor consumers. Ordinary PR plans omit this secret-bearing unit
and cannot prove the parameters exist.

The [Harbor bootstrap](../clusters/homelab/apps/harbor/bootstrap.py) reconciles
the private project and its `robot$agentbox+publisher` and `robot$agentbox+pull`
identities. The existing Harbor ExternalSecret refreshes on source changes;
password rotation needs a new generated-secret revision followed by bootstrap
reconciliation. Both pilot namespaces receive a five-minute-refresh
[`harbor-pull` ExternalSecret](../clusters/homelab/apps/agentbox-foundation/harbor-pull.yaml)
containing only the AgentBox reader. Neither namespace receives publisher or
Harbor administration credentials. The policy permits only the exact pull
parameter for these namespaces.

Developer workload-creation privileges can expose namespace Secrets through a
container's environment, so treat this reader as accessible to that developer.
Its authority is limited to the AgentBox project. The provider's
`imagePullSecrets` field normally supplies the kubelet without mounting the
credential into a box; it does not conceal the reader from a namespace owner.

### Publish and hand off the image

The [AgentBox image workflow](../.github/workflows/agentbox-images.yml) runs the
build on pull requests without production credentials. Publication is a manual
dispatch on reviewed current `main`, in `homelab-production`, after the SSM and
Harbor prerequisites reconcile. Merging the publisher changes the existing
Harbor bootstrap and secret desired state; those changes are live even though
the pilot Applications and publication workflow remain manually activated.

From an authenticated operator checkout, after those prerequisites pass:

```sh
reviewed_sha="$(gh api repos/Stuhlmuller/homelab/git/ref/heads/main --jq .object.sha)"
gh workflow run agentbox-images.yml --repo Stuhlmuller/homelab \
  --ref main -f expected_sha="$reviewed_sha"
gh run list --repo Stuhlmuller/homelab --workflow agentbox-images.yml --limit 1
```

The publisher uses the existing private Tailnet/Kubernetes route and AWS OIDC.
Its AWS session can read only the two AgentBox robot parameters. It pushes the
fixed image, verifies a complete pull with the separate reader, signs in the
cluster with the enrolled Harbor key and AgentBox registry credential, and
verifies the signature with the reader. It emits no successful receipt if any
step fails. Private transport and registry output are withheld.

The separate report job uploads only `agentbox-published-image.txt`, in artifact
`agentbox-published-image-<reviewed-main-sha>`. After the entire run succeeds,
review that exact `harbor.stinkyboi.com/agentbox/agentbox-runtime:homelab-…@sha256:…`
reference. Commit the returned digest to `scripts/config/agentbox-kata.json`
alongside the actual worker selections, and use the same reference with the
provider's `--image` and `--image-pull-secret harbor-pull` options. Do not fill
`runtimeImage` from a build log, a tag alone or a failed run. No image digest is
fabricated or deployed by this source change. Check Harbor's scan/SBOM results
separately; pull and signature verification are not a vulnerability scan.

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
   `/var/lib/kubelet/agentbox-workspaces`; the committed empty allowlist provisions
   nothing. Apply the reviewed node label while developer access remains
   withheld, then manually sync the foundation, Kata RuntimeClass and local-path
   Applications. Do not issue developer credentials
   until admission, storage and network tests below pass. The operator performs
   qualification with temporary scoped test credentials through the private
   access process.
4. Complete the image-publication prerequisites above, publish and completely
   pull the private runtime at its real digest, and verify both namespace
   pull-secret targets are Ready. Use the dedicated AgentBox reader only.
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
nix develop --command python3 -I scripts/ci/agentbox-image-test.py
nix develop --command python3 -I scripts/ci/agentbox-workflow-test.py
nix develop --command python3 -I scripts/ci/harbor-bootstrap-test.py
nix develop --command python3 -I scripts/ci/harbor-publish-test.py
nix develop --command bash builds/agentbox/build.sh
nix develop --command bash scripts/ci/conftest-policies.sh
nix run .#validate
git diff --check
```

Offline checks do not establish Talos/Kata support, Kubernetes admission
execution, private publication, CNI enforcement or account/connector behavior.
All remain explicit activation gates. Before image publication, revert its
workflow and consuming manifests through review if required; do not delete SSM
parameters, project robots or the Harbor project as incidental rollback. Once
boxes consume a published digest, retain the image and pull credentials until
those boxes have stopped using them. With no pilot activation, reverting the
foundation removes only its staged registration/authorization proposal. After activation,
first stop owned boxes, protect any data to retain, and follow a reviewed
decommission plan. Check each volume's actual reclaim policy and keep the
migration hold intact.
