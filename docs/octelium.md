<!-- markdownlint-disable MD013 -->

# Octelium Access Plane

Application and control hostnames retain their existing `*.stinkyboi.com`
names while moving to private Traefik ingress on Tailscale. n8n and Policy Bot
callbacks use public Funnel URLs; four legacy endpoint names remain public
until a separate retirement. Follow the
[ordered cutover](../clusters/homelab/apps/traefik/CUTOVER.md); DNS changes,
Mac migration, and CI/native transport changes have separate acceptance gates.

This guide retains the existing Octelium catalog, credentials, bootstrap, and
carrier recovery procedures until replacement acceptance. Their presence does
not authorize restoring public Tunnel DNS. Cordium and its required Octelium
control plane remain; retiring other native resources is a separate change.

## Current Model

The following catalog model describes the retained legacy resources during
cutover. The [network guide](networking-tailnet-ingress.md) owns the target
routing model; old clientless app routes stop receiving application DNS traffic
after the private records converge.

The Argo CD Application at `IaC/homelab/us-west-2/apps/octelium/argocd` installs the
repo-owned Kubernetes manifests from `clusters/homelab/apps/octelium`.

The Kubernetes namespace is `octelium-client`. It contains:

- `octelium-client-auth`, an ExternalSecret that reads
  `/homelab/octelium/client-auth-token` and renders the versioned workload
  token Secret consumed by the connector.
- `octelium-client`, the repo-owned Octelium client Deployment running after
  the Octelium API served real traffic and the catalog credential was stored in
  SSM. It resolves `octelium-api.stinkyboi.com` to the internal Istio gateway
  to avoid depending on Cloudflare gRPC proxying for the in-cluster connector.
- `octelium-demo`, a small Podinfo HTTP service exposed only as a ClusterIP.
- `octelium-demo-allow-client`, a NetworkPolicy that allows only the Octelium
  client pod to call the demo service once a policy-enforcing CNI exists.

The namespace is enrolled in Istio ambient mesh so protected apps can allow the
connector by service-account principal. The connector's principal is:

```text
cluster.local/ns/octelium-client/sa/octelium-client
```

The Octelium client is configured for `--implementation=tun` with `NET_ADMIN`
and `MKNOD` so it can create `/dev/net/tun` for the demo and any future
connector-served upstream. The production app access path does not require a
local user VPN session or the in-cluster connector: public app requests enter
through Cloudflare Tunnel, land on the Octelium public ingress, and are
forwarded to the in-cluster Istio gateway. Octelium authorizes app UIs as
clientless browser sessions; only the anonymous AFFiNE Service delegates user
authentication entirely to the application.

## Octelium Service Catalog

The external Octelium Cluster resources live at:

```text
docs/examples/octelium/homelab-services.yaml
```

They create:

- Core `ClusterConfig` `default`, raising the human session ceiling to 32 so
  disconnected CLI retries cannot exhaust the default 16-session allowance
  before its 16-hour sessions expire.
- Octelium Namespace `homelab` for the demo and Namespace `ci` for CI-only
  transport.
- Policy `homelab-human-web-access`, allowing authenticated human client
  sessions and clientless browser sessions to app `WEB` Services.
- Policy `homelab-cordium-user-access`, allowing only the dedicated
  `homelab-cordium-user` HUMAN identity to reach Cordium's package-managed
  `default.cordium` public `WEB` Service. The catalog attaches this policy to
  that dedicated repo-owned User because the system Service cannot be edited.
- Policy `homelab-workload-web-serve`, reserved for the
  `homelab-octelium-client` workload User if future Services need connector
  served upstreams.
- Policy `homelab-private-kubernetes-access`, allowing the `homelab-owner`
  client full operator access and limiting `homelab-cordium-user` to
  Kubernetes `get`, `list`, and `watch` requests while denying sensitive
  resources and subresources.
- Policy `homelab-ci-kubernetes-api-access`, allowing only the
  `homelab-ci` workload User to create an Octelium client session and access
  the Kubernetes API Service.
- Workload User `homelab-octelium-client`, retained for connector bootstrap and
  future private upstreams.
- Workload User `homelab-ci` for GitHub Actions plan/apply and diagnostics,
  with matching 30-day clientless-session and access-token lifetimes. Rotate
  its credential every 21 days with `scripts/octelium-ci-credential.sh`.
- Dormant workload User `homelab-catalog-ci` for the protected private
  Kubernetes catalog workflow. Its helper-only Credential template lives in
  `homelab-private-kubernetes-ci-credential.yaml` outside this general catalog.
  The helper replaces the template's already-expired timestamp with a 30-minute
  expiry; the Credential auto-deletes when used, and its highest-priority inline
  policy denies everything except List/Create/Update for Policy and Service.
- Human User `homelab-e2e` for noninteractive app-access validation.
- Private `KUBERNETES` Service `kubernetes-api.homelab`, forwarding to
  `https://10.1.0.199:6443` for operator and restricted read-only Cordium
  access.
- Clientless `KUBERNETES` Service `kubernetes-api-ci`, forwarding to
  `https://10.1.0.199:6443` for CI Kubernetes API access.
- Public `WEB` Services `affine`, `argocd`, `bazarr`, `compass`, `deluge`, `dispatcharr`,
  `grafana`, `litellm`, `langfuse`, `n8n`, `nofx`, `openclaw`,
  `policy-bot`, `prowlarr`, `radarr`, and `sonarr`. Their public FQDNs are the
  existing app hostnames, such as `https://grafana.stinkyboi.com`.
- Bazarr's public `WEB` Service at `https://bazarr.stinkyboi.com` requires
  Octelium human authentication and forwards directly to
  `http://bazarr.media.svc.cluster.local:6767`. See the
  [Bazarr runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/bazarr/README.md) for the guarded
  single-Service reconciliation and public tunnel DNS commands.
- The `affine` Service sets `isAnonymous: true`. AFFiNE Desktop uses a native
  `assets://.` origin and must directly reach its server-discovery, login,
  GraphQL, blob, and Socket.IO endpoints. AFFiNE signup stays disabled after
  account bootstrap, so existing AFFiNE credentials remain the boundary.
- The `nofx` Service requires `homelab-human-web-access` before forwarding to
  NOFX, whose own login remains a second authentication boundary.
- Package-managed public `WEB` Service `default.cordium`, created by Cordium
  genesis with primary hostname `cordium`. Do not also declare a `cordium`
  Service in Octelium's default Namespace; both derive
  `cordium.stinkyboi.com` and make the ingress reject its routing snapshot.
- Cordium-specific identities: HUMAN User `homelab-cordium-user` for browser
  workspace access and WORKLOAD User `homelab-cordium-agent` for agent API
  automation through Cordium's package-managed API, plus the matching
  `cordium-users` and `cordium-agents` Groups those Users reference.
- WEB Service `homelab-demo.homelab` with two proxy replicas for service-proxy
  smoke tests. With at least two Ready dataplane gateways, verify that the
  Service has two Ready endpoints on distinct workers and that an authenticated
  request through the demo route succeeds.

The Enterprise console hostname `https://console.stinkyboi.com` is not an
Octelium app catalog Service. The public tunnel forwards it to the Istio
gateway, and the `octelium-cluster` `VirtualService` routes it to the
package-owned `console.octelium` backend without exposing the nested
`console.octelium.stinkyboi.com` hostname.

Each public repo-defined app `WEB` Service forwards HTTPS to the in-cluster Istio gateway while
setting `Host`, `X-Forwarded-Host`, `X-Forwarded-Port`, and
`X-Forwarded-Proto` for the original app hostname. The HTTPS hop avoids the
gateway's HTTP-to-HTTPS redirect loop for authenticated clientless browser
requests. The header block also sets `forwardedMode: TRANSPARENT` so Octelium
preserves those explicit forwarded headers instead of deriving them from the
internal upstream. That keeps each app's existing Istio `VirtualService` and
base URL intact while moving the user-facing authentication layer to Octelium
clientless access. AFFiNE instead owns its user-facing authentication, and
Cordium's package-managed `default.cordium` Service terminates its Octelium
route directly.

Apply the service catalog to the Octelium Cluster:

```sh
octeliumctl apply --domain stinkyboi.com \
  --include ClusterConfig \
  docs/examples/octelium/homelab-services.yaml
octeliumctl apply --domain stinkyboi.com docs/examples/octelium/homelab-services.yaml
```

`--include ClusterConfig` overrides the normal apply include list, so keep the
second command to apply the catalog's other resource kinds.

Never add `--prune` to that command: this catalog is not an exhaustive list of
every non-system resource in the Octelium Cluster. The standalone private catalog deployment has been retired. IdentityProvider, User,
Namespace, ClusterConfig, and other Credential changes still use the
authenticated operator path above. Never apply the helper-only Credential
template directly; its committed timestamp is deliberately expired.

When upgrading a Cluster
that previously applied the repo-defined Cordium Services, first apply the
updated catalog and then remove only the obsolete duplicates:

```sh
if octeliumctl get service cordium.default --domain stinkyboi.com >/dev/null 2>&1; then
  octeliumctl delete service cordium.default --domain stinkyboi.com
fi
if octeliumctl get service cordium-agent-api.homelab --domain stinkyboi.com >/dev/null 2>&1; then
  octeliumctl delete service cordium-agent-api.homelab --domain stinkyboi.com
fi
```

Cordium is bootstrapped after that catalog exists. The `cordium` Argo CD
Application first converges the network, secret, and host prerequisites, then
creates the `cordium-bootstrap` child Application at Sync wave 1. The child
runs upstream `cordium-genesis init` from a pinned
`ghcr.io/octelium/cordium-genesis:0.12.7` image and routes the public
`https://cordium.stinkyboi.com` browser path plus workspace app subdomains under
`*.cordium.stinkyboi.com` through the package-managed Octelium
`default.cordium` WEB Service, whose primary hostname is `cordium`. Browser
access is scoped to the dedicated `homelab-cordium-user` HUMAN identity by the
User-attached `homelab-cordium-user-access` policy. Agent automation should use a credential
for `homelab-cordium-agent` scoped to `homelab-cordium-agent-api-access`; do
not reuse the human browser identity for automated workspace runs. A PostSync
hook applies the repo-owned Cordium `ClusterConfig`, which sends new Workspace
PVCs to the disposable `cordium-local` StorageClass on `zimaboard-1`. Its
ExternalSecret polls the current agent credential from SSM every five minutes
so replacing the bootstrap placeholder is reconciled without another git
change. A repo-owned DaemonSet uses a root init container with access only to
the user-namespace sysctl file on `zimaboard-1` to converge the value required
by Cordium's rootless Podman runtime whenever GitOps or a node reboot recreates
the Pod; the Talos worker patch remains the machine-config source of truth. The
genesis hook pins the image's numeric non-root identity and carries
bootstrap-only RBAC `bind` and `escalate` on Roles and ClusterRoles because
upstream Cordium creates managed RBAC such as `cordium-nocturne` before the
long-running controllers exist. The parent waits for its normal wave to become
healthy before creating the child, so a stalled prerequisite cannot create the
identity. The child starts with a fresh 15-minute operation timeout, creates
that identity at PostSync wave -1, and runs genesis at wave 0. Genesis fails
after 12 minutes, leaving three minutes for its SyncFail cleanup. The same
cleanup Job runs at PostSync wave 1 after success and as a SyncFail hook after
failure, deleting only the named genesis ServiceAccount, ClusterRole, and
ClusterRoleBinding. Its persistent cleanup RBAC has `delete` on
`resourceNames: [cordium-genesis]` and cannot create, bind, or escalate
arbitrary RBAC. The cleanup uses kubectl's default in-cluster token and CA
and a 120-second Job deadline. Keep the request-timeout override out of the
Job so kubectl can select the mounted identity. After a reviewed child sync,
verify the three genesis resources are absent. In-operation retries are
disabled because they share the original timeout start. Each new full
`cordium-bootstrap` sync gets a fresh budget and recreates the identity
immediately before genesis.
Developer shell access should use the Octelium-backed Cordium browser route and
workspace subdomains, while agent automation uses the separate workload
identity with access restricted to the package-managed Cordium
`ManagementService`.

## Private Kubernetes Access

The private `kubernetes-api.homelab` Service is the normal operator path. It
<!-- checkov:skip=CKV_SECRET_6:Public name of an Octelium Secret, not secret data. -->
reuses the existing server-side Octelium Secret `homelab-ci-kubeconfig`; the
upstream kubeconfig stays inside Octelium and is never copied to the client or
committed to this repository. The Service uses that kubeconfig's cluster CA;
do not add `insecureSkipVerify`.

The kubeconfig helper validates and minifies the selected context, requires the
canonical API endpoint and embedded CA, and verifies authenticated TLS plus the
current operator authorization contract before creating a Secret. It accepts
only an inline token or embedded client certificate/key pair; exec plugins,
file references, proxy overrides, and insecure TLS are rejected. Private
validation output stays outside git and is removed on exit.

Existing Secrets are never overwritten or deleted. Initial bootstrap may create
`homelab-ci-kubeconfig`; an existing name fails closed. For an authorized rotation,
stage a new name such as `homelab-ci-kubeconfig-20261101t120000z` using
`--secret-name`, optionally selecting `--context`. Staging does not cut over any
consumer. Before cutover, a separate reviewed change must update both catalog
Service references and their exact-name validation/credential-helper contracts.
Apply that catalog through the declared workflow, then verify CI, operator and
Cordium access. Retain the previous Secret through the rollback window; rollback
restores the reviewed previous references. This helper provides no retirement
operation. A failed create is checked by exact name; an ambiguous outcome must
be inspected before retrying or choosing another name.

From an operator workstation, install the current
[Octelium CLI](https://octelium.com/docs/octelium/latest/install/cli/install)
and [Cordium CLI](https://octelium.com/docs/cordium/latest/use/cli) first. They
are not included in this repository's Nix shell.

```sh
octelium login --domain stinkyboi.com
octelium connect --domain stinkyboi.com --ip-mode=v4 -d
octelium config kubernetes-api.homelab --domain stinkyboi.com
```

Run the `KUBECONFIG` export printed by `octelium config`, then restrict the
generated file and verify the private path:

```sh
chmod 0600 "$KUBECONFIG"
kubectl --request-timeout=15s get nodes
# Run after finishing Octelium-backed work.
octelium disconnect --domain stinkyboi.com
```

`octelium config` does not replace `~/.kube/config`, which the repository's
local Kubernetes and Helm providers read. Keep protected Terragrunt applies in
CI unless the Octelium context is deliberately merged into that file.

For an in-cluster developer shell, start a Cordium Workspace:

```sh
cordium run --rm --domain stinkyboi.com \
  --repository https://github.com/Stuhlmuller/homelab.git
```

Each running Workspace already has its own Octelium client session. Inside the
Workspace, run `octelium config kubernetes-api.homelab --domain
stinkyboi.com`, run the printed `KUBECONFIG` export, set it to mode `0600`, and
run `kubectl --request-timeout=15s -n ai get pods` (replace this homelab
namespace as needed). The staged Cordium allowlist permits GET-based
`get`, `list`, and `watch` only for namespaced core/v1 events, pods and services;
apps/v1 daemonsets, deployments, replicasets and statefulsets; and batch/v1
cronjobs and jobs. Discovery is limited to `/api`, `/api/v1`, `/apis`,
`/apis/apps/v1` and `/apis/batch/v1`. Nodes, cluster-wide lists, subresources,
unknown resources and other API groups are denied. Verify these denials plus
Secret reads and server-side dry-run creates after protected activation:

```sh
! kubectl get secrets --all-namespaces
! kubectl get nodes
! kubectl get pods --all-namespaces
! kubectl create namespace octelium-policy-deny-check --dry-run=server -o name
```

Run `python3 -I scripts/ci/octelium-kubernetes-policy-check.py` in the pinned
Nix shell for the actual v0.35.0 parser/CEL regression. Merging this catalog
does not apply it. Use the existing exact-main private Kubernetes workflow;
retain #846 until the separate identity/credential and live owner/Cordium
acceptance gates pass. Rollback uses a reviewed catalog change through that
same path; do not restore broad reads merely to make a probe pass.

Neither path needs the Tailscale subnet route.

This Service covers Kubernetes only. Octelium has no Talos-native Service
mode; `talosctl` still needs `.talos/talosconfig` and a separately validated
private transport. Keep Tailscale available as the temporary Talos/LAN fallback
until that path is replaced and tested.

## Microsoft Entra Login

The Octelium portal login provider is Microsoft Entra OIDC. The Entra
application registration is managed by:

```text
IaC/homelab/us-west-2/apps/octelium/azuread
```

The application uses `https://stinkyboi.com/callback` as the primary OAuth
redirect URI. `https://portal.stinkyboi.com/callback` is also
registered because browser sessions may start from the portal hostname. The
unit writes the generated client ID, one-year client secret, tenant ID, and
tenant-specific issuer URL to SSM under `/homelab/octelium/entra/*`.

After that Terragrunt unit has applied, configure the Octelium native
IdentityProvider from the SSM values:

```sh
scripts/octelium-entra-oidc.sh
```

For an operator/admin login, apply a runtime-only HUMAN user mapping. Do not
commit personal email addresses or Entra identifiers into this public repo:

```sh
scripts/octelium-entra-oidc.sh \
  --admin-user-name homelab-owner \
  --admin-email '<contact-email>' \
  --admin-object-id '<entra-object-id>'
```

The script reads the generated SSM parameters, creates or updates the Octelium
native Secret `entra-oidc-client-secret`, applies IdentityProvider `entra`, and,
when all three admin flags are supplied, creates or updates the HUMAN mapping.
New administrators receive `allow-all`; existing users retain their fields,
contact email and policies. `--admin-email` sets contact email only for a new
user. The IdentityProvider requests the
`openid`, `email`, and `profile` OIDC scopes and uses immutable Entra `oid` as
the login identifier, with `spec.disableEmailAsIdentity: true` disabling email
fallback. Email and `preferred_username` can change or be reassigned;
they must not bind privileged access. Octelium's OIDC email fallback can use
the token's separate `email` claim even when the selected identifier is `oid`,
so changing the identifier alone is insufficient. Microsoft Entra may omit
`email_verified`, so the IdentityProvider intentionally does not require that
claim.

Create a workload authentication token:

```sh
octeliumctl create cred \
  --user homelab-octelium-client \
  --policy homelab-workload-web-serve \
  homelab-octelium-client
```

Do not attach `homelab-human-web-access` to this workload credential. That
Policy is intentionally human-only and denies `WORKLOAD` users.

Store the printed token in SSM, not git:

```sh
aws ssm put-parameter \
  --region us-west-2 \
  --name /homelab/octelium/client-auth-token \
  --type SecureString \
  --overwrite \
  --value '<authentication-token>'
```

### Entra owner conversion

Octelium binds privileged access to immutable Entra `oid` and has
`disableEmailAsIdentity: true`. Preserve that binding across any future owner
identity change: email and `preferred_username` are not privilege identifiers.
Do not bind privileged access to a UPN or a new pilot user. The complete live
mapping inventory must bind only the original owner `oid` to owner access,
show no email fallback, and contain no target-pilot binding. Preserve a working
session while validating a fresh owner browser login and the Services page.

On October 7, 2026 UTC, the reviewed migration applied the original owner's
`oid` binding and disabled email fallback. Fresh owner sessions through Entra
callbacks rendered the Services page before and after the separate directory-mail
attempt. That proves the `oid` binding only. The mail attempt left the old SMTP
alias reserved, so its alias-release and pilot-rename route is retired. The
blocked one-off conversion procedure has been removed. The federated target
remains unresolved in the [Fleet runbook](../clusters/homelab/apps/fleet/FREE-ENTRA.md).
Future identity changes must preserve the owner `oid` and validate fresh
Octelium and Fleet console SAML sign-ins.

## Cutover Gate

The checks below describe the retained legacy ingress. They are not acceptance
for the Traefik migration or [public app subdomain retirement](../specs/005-retire-public-app-dns/quickstart.md).
After the 26 approved non-apex records are retired, this historical public-app
gate cannot pass; use the current private DNS and HTTPS checks instead.

Run the e2e gate before declaring any Octelium app route ready:

```sh
scripts/octelium-e2e-check.sh
```

The gate uses ordinary public HTTPS requests to the existing
`https://*.stinkyboi.com` app hostnames. It fails if any app hostname still
resolves to Octelium private service IPs, if an app Service is not `WEB` with
`isPublic: true`, or if the public hostname returns a routing 404. It requires
AFFiNE's Service to remain anonymous, requires NOFX to use
`homelab-human-web-access`, and verifies that unauthenticated NOFX requests are
denied. It also checks the AFFiNE native-client CORS preflight and public
`serverConfig` GraphQL query. A negative workspace query must still return
AFFiNE's `AUTHENTICATION_REQUIRED` error, and all other app Services must remain
non-anonymous.

A missing or malformed catalog, or a missing or duplicate private Kubernetes
or Talos policy, records an explicit failure and reaches the final failure
summary. Parser diagnostics and catalog contents are not printed. Validate
this offline with `python3 -I scripts/ci/octelium-catalog-test.py`; this does
not replace the authenticated owner and Cordium access checks.

If the Octelium control plane is external to the homelab cluster, pass separate
Kubernetes contexts so control-plane checks run against the Octelium Cluster and
connector checks run against homelab:

```sh
scripts/octelium-e2e-check.sh \
  --octelium-context <octelium-cluster-context> \
  --homelab-context <homelab-context>
```

The gate verifies:

- the Octelium control-plane namespace and services exist;
- `octelium-client-auth` is synced from SSM and renders the versioned workload
  token Secret consumed by the connector;
- `octelium-client` has at least one ready replica;
- `stinkyboi.com`, `portal.stinkyboi.com`, `octelium-api.stinkyboi.com`, and
  the `octelium.stinkyboi.com` alias respond over TLS. The API host may
  return `404` at the HTTP root because the real API is gRPC;
- every homelab app Service in `docs/examples/octelium/homelab-services.yaml`
  exists in the Octelium Cluster, and
  Cordium's generated `default.cordium` Service is present without a duplicate
  primary hostname;
- `kubernetes-api.homelab` is a private `KUBERNETES` Service;
- IdentityProvider `entra` exists in the Octelium Cluster;
- each existing app hostname resolves publicly through Cloudflare and responds
  over HTTPS without `octelium connect`; the Enterprise console check must not
  redirect to `console.octelium.stinkyboi.com`;
- a synthetic `tls-audit.cordium.stinkyboi.com` workspace hostname completes
  edge TLS and reaches Cordium's wildcard route;
- AFFiNE's native `assets://.` origin can preflight and query `serverConfig` at
  `https://affine.stinkyboi.com/graphql`, while an anonymous workspace query is
  denied by AFFiNE;
- reviewed callback hostnames `n8n-webhook.stinkyboi.com` and
  `policy-bot-hook.stinkyboi.com` resolve publicly and reach their path-limited
  callback routes.

Keep per-app `VirtualService` objects as private Istio backend routes for the
Octelium `WEB` Services. CI Kubernetes access now uses the `kubernetes-api-ci`
Octelium Service, and reviewed external callbacks use the `octelium-public`
tunnel with path-limited Istio routes. If the gate fails, treat the failure
output as the repair work queue.

## Bootstrap UI Access

The Octelium Cluster domain for this homelab is `stinkyboi.com`. With that
domain, Octelium clients contact `octelium-api.stinkyboi.com`, and browser
access may use `portal.stinkyboi.com`. `octelium.stinkyboi.com` is kept as a
public Octelium alias, but it is not the CLI domain because
`octelium-api.octelium.stinkyboi.com` would require paid nested wildcard
coverage at Cloudflare. The Istio origin certificate requests `stinkyboi.com`
plus `*.stinkyboi.com`, which covers the domain, API, portal, and alias names.

Until DNS or another private route reaches the Octelium Cluster ingress, use a
local port-forward as the bootstrap path:

```sh
kubectl -n octelium get svc
sudo kubectl -n octelium port-forward svc/<octelium-ingress-service> 443:443
```

For the bootstrap workstation only, point the Octelium Cluster names at the
local port-forward:

```text
127.0.0.1 octelium.stinkyboi.com
127.0.0.1 stinkyboi.com
127.0.0.1 portal.stinkyboi.com
127.0.0.1 octelium-api.stinkyboi.com
```

Then authenticate and set up the cluster resources:

```sh
octelium login --domain stinkyboi.com
scripts/octelium-entra-oidc.sh \
  --admin-user-name homelab-owner \
  --admin-email '<contact-email>' \
  --admin-object-id '<entra-object-id>'
octeliumctl apply --include ClusterConfig docs/examples/octelium/homelab-services.yaml
octeliumctl apply docs/examples/octelium/homelab-services.yaml
octeliumctl create cred \
  --user homelab-octelium-client \
  --policy homelab-workload-web-serve \
  homelab-octelium-client
```

Keep the port-forward and temporary host entries in place until the first VPN
or other private access path is working. Remove the temporary host entries once
real DNS can resolve the same names to the Octelium ingress.

The API uses two outbound Cloudflare Tunnel routes. Browser gRPC-Web uses
`octelium-api.stinkyboi.com` over HTTPS. Native Octelium and Cordium clients
use `octelium-transport.stinkyboi.com`, a TCP-over-WebSocket carrier to the
existing API-only Istio TLS gateway. Both DNS records are proxied CNAMEs to
`<tunnel-uuid>.cfargotunnel.com`. No router forward or WAN address is required.
The inner connection retains `octelium-api.stinkyboi.com` for certificate
verification, HTTP/2, and Octelium authentication.

Cloudflare does not support native gRPC on public HTTP Tunnel routes. Its
[supported TCP carrier](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/non-http/cloudflared-authentication/arbitrary-tcp/)
transports the TLS stream instead. Cloudflare warns that long-lived carrier
connections can disconnect; require real Cordium execution, terminal streaming,
and reconnect tests before treating this as a proven execution transport.
An account policy requiring Cloudflare Access may add a separate login gate;
the carrier does not grant Octelium authorization.

The public DNS-restoration workflow is removed before private DNS cutover.
Use the [current tailnet DNS cutover](../specs/005-retire-public-app-dns/quickstart.md),
which requires a resolver, direct queries and an owner nameserver handoff
before retiring the 26 approved non-apex public app address records. The
public apex and four legacy public endpoints remain. Keep the
Tunnel Deployment and old carrier only until replacement acceptance. Reverting
transport requires a reviewed desired-state change; do not restore public DNS
through a historical workflow or an ad hoc command.

### Retained carrier rollback

The following carrier procedure is only for pre-cutover access or reviewed
rollback. After normal canonical DNS/API validation, native clients use
Tailscale directly and must not recreate a loopback API override.

Native clients need a local TCP carrier and a resolver mapping scoped to
their execution environment. The pinned Octelium client calls the canonical
API hostname on port 443:

```sh
cloudflared access tcp --hostname octelium-transport.stinkyboi.com --url 127.0.0.1:443
```

In a dedicated client container or Pod, map `octelium-api.stinkyboi.com` to
`127.0.0.1` (for example, a declared Pod `hostAliases` entry) and run the
carrier in that same network namespace. Binding port 443 may require the
container's low-port capability. Keep the transport hostname publicly resolved;
do not map it to loopback. Do not add an unmanaged workstation-wide hosts entry that
would redirect the browser's gRPC-Web traffic to an unverified listener. The standalone transport probe
uses a temporary high port and curl `--connect-to`, so it needs neither root
nor a hosts-file change. CI and OpenClaw client integration remains a separate
rollout gate; the carrier probe alone does not prove authenticated execution.

### macOS native API carrier

The pinned macOS client fixes the native API port at 443. The repository-owned
`scripts/octelium-macos-api-carrier.py` installs a loopback-only Cloudflare TCP
carrier as a LaunchDaemon. This machine requires root to bind that port. The
installer verifies native gRPC and browser gRPC-Web over the same carrier with
normal TLS verification before adding one marked `/etc/hosts` entry for the
canonical API hostname. The public transport hostname remains publicly resolved.
It refuses an existing unmanaged API hosts entry or occupied listener port.

```sh
sudo python3 scripts/octelium-macos-api-carrier.py install
octelium status --domain stinkyboi.com
# If the saved human session has expired, complete the normal Entra login:
octelium login --domain stinkyboi.com
```

The carrier restarts through launchd but does not grant access or keep an expired
human session valid. After login, install the persistent Multica connection as
the signed-in user (without sudo):

```sh
python3 scripts/multica-desktop-connect.py
```

This user LaunchAgent runs the native client in foreground gvisor mode, leaves
system DNS unchanged, and publishes Multica on `127.0.0.1:18080`. Only after the
route returns HTTP 200 does it back up and update `~/.multica/desktop.json` for
HTTP and WebSocket access. Restart Multica to load the endpoint. launchd starts
the connection at login and restarts failed clients; expired sessions still
require normal Octelium login.

On 2026-10-01, privileged carrier installation, authenticated native API,
private HTTP 200, and a restarted Multica desktop displaying both runtimes
Online were verified on the home LAN. Off-LAN reachability and a new chat send
remain unverified. Roll back the desktop connection before removing its carrier:

```sh
launchctl bootout "gui/$(id -u)/com.stuhlmuller.multica-octelium"
rm -f ~/Library/LaunchAgents/com.stuhlmuller.multica-octelium.plist
cp ~/.multica/desktop.before-octelium.json ~/.multica/desktop.json
# Restart Multica, then remove the API carrier if no other client uses it:
```

```sh
sudo python3 scripts/octelium-macos-api-carrier.py uninstall
```

Uninstall removes only the managed hostname line and this LaunchDaemon. Browser
API traffic then returns to public DNS; native CLI traffic again needs a carrier.

Once the API and gRPC path are true, create or rotate the
`homelab-octelium-client` credential, store it in SSM, bump
`remoteRef.version` on `octelium-client-auth`, update the ExternalSecret target
Secret name to match that SSM version, bump
`homelab.rst.io/octelium-credential-ssm-version` on both the ExternalSecret and
the connector pod annotations, sync the `octelium` Argo CD Application, then
run `scripts/octelium-e2e-check.sh`.

Gateway `_gw-*` records remain a separate native transport concern. Private
application/control DNS must follow the [ordered cutover](../clusters/homelab/apps/traefik/CUTOVER.md):

```sh
scripts/octelium-gateway-dns.sh --dry-run
```

The old public application DNS publisher is retired. The private resolver
follows reviewed Traefik routes and its Service annotation for all 29 current
approved names; [public-record retirement](../specs/005-retire-public-app-dns/quickstart.md)
selects only the 26 non-apex names from the original 27-name migration set.

## Octelium Enterprise Package

Octelium Enterprise comes from
`https://github.com/octelium/octelium-ee` as the `octeliumee` Octelium package.
It is not a replacement for the Kubernetes client chart in this repository.
The package installs into an already running Octelium Cluster with `octops`,
while the homelab Kubernetes side remains the client connector and private
service bridge described above.

The current desired Enterprise package version for this homelab is `0.22.0`.
The upstream Enterprise README requires `octops` `v0.29.0` or later and an
existing Octelium Cluster. Commercial or production use requires an Enterprise
license; license material must stay outside git.

Live homelab state: `octeliumee` `0.22.0` was installed on 2026-06-10 UTC with
`scripts/octelium-enterprise-package.sh`. The package creates `octeliumee-*`
Deployments plus Octelium Services such as `console.octelium`,
`enterprise.octelium-api`, `public.octelium`, and `dirsync.octelium`. It also
provisions `octelium-rscstore`, `octelium-logstore`, and
`octelium-metricstore` PVCs on `nfs-default`; preserve or back up those PVCs
before removing or reinstalling the Enterprise package.

The Kubernetes steady state for those Enterprise resources is now committed in
`clusters/homelab/apps/octelium-enterprise` and registered by
`IaC/homelab/us-west-2/apps/octelium-enterprise/argocd`. The Argo CD Application adopts the
package Deployments, Services, ConfigMaps, ServiceAccounts, and PVC
declarations after the initial `octops` package install. Generated Secrets such
as `sys-init-kek`, database credentials, license material, and kubeconfigs stay
outside git.

During the August 2026 two-node dataplane outage,
`clusters/homelab/apps/octelium-enterprise/emergency-dataplane.yaml` provides a
bounded fallback on `acer`. It restores the ingress and shared authorization
service, the Portal and API control paths, the CI Kubernetes API, and
18 public WEB Services without adding the control-plane node to the native
dataplane pool. The fallback service Pods use only the primary
Kubernetes network and reuse the existing generated Service selectors;
`default.cordium` and `console.octelium` include their required managed
sidecars. Refresh a fallback UID whenever Octelium recreates its Service.

Do not remove the fallback after a single worker becomes Ready. Use the
capacity, 24-hour native-fleet stability, direct native Pod probe, and public
end-to-end gates in [emergency dataplane recovery](#emergency-dataplane-recovery).

The `octeliumee-logstore`, `octeliumee-metricstore`, and
`octeliumee-rscstore` Deployments use `Recreate` because each store opens a
DuckDB-backed `store.db` on its PVC. Do not change those workloads back to
rolling updates unless the package moves to a multi-writer-safe storage model.
Keep resource-level `argocd.argoproj.io/sync-options: Replace=true` on those
Deployments so Argo uses replace semantics for the strategy handoff and clears
the package-adopted rolling-update field. Omit `rollingUpdate`; an explicit
`rollingUpdate: null` can compare differently from the live object's absent
field.

The generated Enterprise service-proxy Deployments `svc-console-octelium`,
`svc-dirsync-octelium`, `svc-enterprise-octelium-api`, and
`svc-public-octelium` keep digest-pinned images in the committed package
capture, but the Octelium controller normalizes live `vigil` and `managed`
container images back to tag-only references. The `octelium-enterprise` Argo CD
Application ignores exactly those image fields with
`RespectIgnoreDifferences=true` so automated self-heal does not fight the
controller-owned values.

The configured Octelium Cluster domain is `stinkyboi.com`, which makes the
client use `octelium-api.stinkyboi.com`. The Istio origin certificate needs
apex plus first-level `*.stinkyboi.com` coverage. Cloudflare edge TLS also
needs an advanced `*.cordium.stinkyboi.com` wildcard for workspace hosts.

Install the pinned package:

```sh
scripts/octelium-enterprise-package.sh \
  --domain stinkyboi.com \
  --version 0.22.0
```

Upgrade an existing Enterprise installation after this repository has been
updated to the intended package version:

```sh
scripts/octelium-enterprise-package.sh \
  --domain stinkyboi.com \
  --version 0.22.0 \
  --upgrade
```

Use `--kubeconfig <path>` when the Octelium Cluster kubeconfig is not the
default kubeconfig for the operator shell.

After install or upgrade, refresh the GitOps capture in
`clusters/homelab/apps/octelium-enterprise/resources.yaml`, keep images pinned
as `tag@sha256:digest`, preserve `Recreate` and resource-level `Replace=true`
on the three store Deployments, omit `rollingUpdate`, preserve the generated
service-proxy image ignore rule, and sync the `octelium-enterprise` Argo CD
Application.

## Full Cluster Bootstrap

The self-hosted Octelium Cluster bootstrap is now represented by repo-owned
prerequisites plus the Octelium-native `octops init` operation.

Terragrunt/OpenTofu manages the Octelium node labels:

| Node | Octelium label |
| --- | --- |
| `zimaboard-0` | `octelium.com/node-mode-dataplane=` |
| `zimaboard-1` | `octelium.com/node-mode-controlplane=`, `octelium.com/node-mode-cordium=` |
| `zimaboard-2` | No Octelium dataplane label; insufficient memory for the fleet |

Argo CD manages:

- `platform-multus`, a Talos-compatible Multus thick DaemonSet in `kube-system`.
- `octelium-storage`, PostgreSQL and Redis stores in `octelium-storage`.
- `octelium-cluster`, the Istio `VirtualService` that routes
  `stinkyboi.com`, `octelium.stinkyboi.com`, `portal.stinkyboi.com`, and
  `octelium-api.stinkyboi.com` to
  `octelium-ingress-dataplane.octelium.svc.cluster.local:8080`, routes
  `console.stinkyboi.com` to `svc-console-octelium`, plus the `DestinationRule`
  that upgrades Istio-to-Octelium upstream traffic to HTTP/2 so Octelium CLI
  gRPC calls keep response trailers.

The `octelium-cluster` Application deliberately keeps the `VirtualService` in
`istio-system` and does not manage the `octelium` namespace. The Octelium
Cluster workloads and their runtime namespace are created and upgraded by
`octops`, and genesis deletes/recreates that namespace during `octops init`.
Automated pruning is disabled on the front-door Application so Argo does not
delete the formerly managed namespace during the handoff to `octops`.
Use the repo-owned wrapper after the prerequisite apps are synced:

```sh
scripts/octelium-cluster-bootstrap.sh \
  --domain stinkyboi.com \
  --version 0.35.0
```

The wrapper reads the generated storage credentials from
`octelium-storage-auth`, writes a temporary bootstrap file outside git, enables
`network.quicv0.enable` for hosted CI tunnels, and runs `octops init` with
Octelium ingress front-proxy mode so the existing Istio gateway terminates TLS.
The wrapper sets `OCTELIUM_INGRESS_FRONT_PROXY=true` for Octelium v0.35 and also
sets the older `OCTELIUM_FRONT_PROXY_MODE=true` name for documentation
compatibility. The wrapper also labels the `octelium` namespace with the
privileged Pod Security profile that Octelium data-plane workloads require. If
an Octelium deployment already exists, the same wrapper reads the full current
`ClusterConfig` with `octeliumctl`, sets only
`spec.network.quicv0.enable=true`, applies the full updated config back to the
Cluster, runs `octops upgrade`, answers the upgrade confirmation, and waits for
the newly created `octelium-genesis-upgrade-*` Job and Kubernetes workloads to
roll out instead of using Octelium's portal-authenticated wait mode. Existing
Cluster upgrades therefore require `octeliumctl`, `jq`, and an Octelium admin
login in addition to the Kubernetes access used by `octops`.

Then follow the private DNS acceptance order before executing DNS changes:

```sh
scripts/octelium-gateway-dns.sh --dry-run
scripts/octelium-gateway-dns.sh
```

For current application DNS, follow the
[tailnet DNS handoff](../clusters/homelab/apps/traefik/CUTOVER.md#current-tailnet-dns-cutover)
instead of publishing public application A/AAAA records.

After `octops` completes, apply the service catalog and create the connector
credential:

```sh
octeliumctl apply docs/examples/octelium/homelab-services.yaml
octeliumctl create cred \
  --user homelab-octelium-client \
  --policy homelab-workload-web-serve \
  homelab-octelium-client
```

Store the printed credential in `/homelab/octelium/client-auth-token`, sync the
`octelium` Argo CD Application, and run `scripts/octelium-e2e-check.sh`.

Cordium genesis `0.12.7` declares the non-root image user by name
(`octelium`). Kubelet cannot verify that named user when `runAsNonRoot` is set,
so the hook pins the image's numeric runtime identity (`runAsUser: 100`,
`runAsGroup: 65533`). Bump
`homelab.rst.io/cordium-genesis-revision` on the genesis Job and tracked cleanup
ServiceAccount when the hook template needs to be recreated. The latter change
starts a full `cordium-bootstrap` sync; selective sync does not run the PostSync
or SyncFail hooks that bound the bootstrap privilege.

## Validation

Before rollout:

```sh
kubectl kustomize clusters/homelab/apps/octelium
kubectl kustomize clusters/homelab/apps/octelium-cluster
kubectl kustomize clusters/homelab/apps/octelium-storage
kubectl kustomize clusters/homelab/apps/istio
kubectl kustomize clusters/homelab/platform/multus
bash -n scripts/octelium-gateway-dns.sh
bash -n scripts/tailscale-private-dns.sh
bash -n scripts/octelium-entra-oidc.sh
scripts/octelium-cluster-bootstrap.sh --help
scripts/octelium-enterprise-package.sh --help
scripts/octelium-e2e-check.sh --help
```

After activation:

```sh
kubectl -n argocd get application cordium cordium-bootstrap
kubectl -n argocd get application cordium-bootstrap \
  -o jsonpath='{.status.operationState.phase}{"\n"}'
kubectl -n octelium get serviceaccount cordium-genesis
kubectl get clusterrole/cordium-genesis clusterrolebinding/cordium-genesis
kubectl auth can-i --as=system:serviceaccount:octelium:cordium-genesis create clusterrolebindings
kubectl get storageclass cordium-local
cordium man get clusterconfig -o yaml
kubectl -n octelium-client get externalsecret,secret octelium-client-auth
kubectl -n octelium-client get deploy,pod -l app.kubernetes.io/instance=octelium-client
kubectl -n octelium-client logs deploy/octelium-client
scripts/octelium-gateway-dns.sh --dry-run
scripts/octelium-e2e-check.sh \
  --octelium-context <octelium-cluster-context> \
  --homelab-context <homelab-context>
```

Successful hook Jobs are deleted by `HookSucceeded`; inspect Jobs and logs only
during an active or failed child operation. After a successful full child sync,
or a failed sync whose SyncFail cleanup completed, the genesis identity lookups
must return `NotFound` and the authorization check must print `no`. If
control-plane or scheduler failure also prevented cleanup, recover it, inspect
the resources, and start a full `cordium-bootstrap` sync; cleanup is idempotent.

Check the in-cluster demo locally:

```sh
kubectl -n octelium-client port-forward svc/octelium-demo 8080:8080
curl http://127.0.0.1:8080/version
```

Check a service through Octelium from a client machine:

```sh
octelium connect --domain stinkyboi.com --ip-mode=v4
curl -I https://grafana.stinkyboi.com/
```

Before public app subdomain retirement, app hostnames published exact proxied
Cloudflare Tunnel CNAMEs for Octelium clientless `WEB` access. The current
26-name cutover removes those public app answers; ordinary tailnet clients
resolve them privately to Traefik. CLI VPN sessions still use
`octelium-api.stinkyboi.com` and the Octelium Gateway records.

The `octelium-public` tunnel is also the reviewed backbone for unauthenticated
external callbacks that cannot complete an Octelium browser login, currently
`n8n-webhook.stinkyboi.com` and `policy-bot-hook.stinkyboi.com`. Keep those
callback `VirtualService` objects path-limited and annotated with
`homelab.rst.io/public-callback: "true"` plus a reviewed purpose.

Check the CI Kubernetes API Service through Octelium from a client machine:

```sh
KUBE_API_SERVER_URL=https://kubernetes-api-ci.stinkyboi.com \
OCTELIUM_AUTH_TOKEN=<octelium-clientless-access-token> \
bash scripts/ci/install-kubeconfig.sh
kubectl --request-timeout=15s version
```

The `homelab-ci-kubernetes-api-access` policy is the enforcement boundary for
this clientless workload credential. The upstream kubeconfig lives only in the
Octelium Secret `homelab-ci-kubeconfig`, created with
`scripts/octelium-ci-kubeconfig-secret.sh --kubeconfig <path>`. GitHub Actions
uses the access token as the public Service bearer credential, avoiding the
IPv6-only Gateway transport entirely. The rotation helper deletes this
dedicated User's old Sessions before issuing the replacement, so Octelium
creates a fresh 30-day Session instead of reusing the prior expiry.

## Rollback

Roll back the Cordium storage default through
`clusters/homelab/apps/cordium-bootstrap/cluster-config.yaml`: remove the
storage rule or point it at a reviewed replacement, merge, and let Argo CD
rerun the full child lifecycle and then its ClusterConfig PostSync hook.
Existing Workspace PVCs do not migrate; recreate only disposable Workspaces
that should use the replacement. Remove the `cordium-local` provisioner only
after no PVC references it.

For full Cordium retirement, remove `cordium-bootstrap-application.yaml` from
the parent Kustomization and sync `cordium` before deleting the parent
Application. The child Application's foreground resources finalizer cascades
its tracked bootstrap resources, preventing an orphaned genesis identity.

Do not retire the connector, application catalog, shared Kubernetes Secret, or
Tunnel Deployment until the [replacement acceptance gate](../clusters/homelab/apps/traefik/CUTOVER.md#final-retirement)
passes. Express rollback or retirement in reviewed repository desired state and
use its declared operator path. Funnel remains the approved callback transport;
private application DNS remains on Tailscale unless a reviewed rollback changes
it. Keep Cordium state and its required native services.

Remove or downgrade the Enterprise package through an Octelium-supported
package operation. Record the target package version in this document before
running the operator script again.


The follow-up failure on 2026-10-01 was a running native client with no local
listener, while the API carrier and authenticated session remained healthy.
Restarting that client restored HTTP 200. Process-only `KeepAlive` cannot catch
this state. The installed supervisor checks HTTP every five seconds, allows 90
seconds for startup and 30 seconds of sustained failure after readiness, then
reaps the client so launchd can restart it. Session expiration still requires
login; the original client hang trigger remains unknown. The supervisor is
copied into `~/.multica/octelium-client.py`, independent of worktree lifetime.

## Retire an app Service

Catalog apply does not prune removed Services. In a clean checkout of the
reviewed current `main`, use the operator admin login:

```sh
python3 -I scripts/octelium-service-retire.py \
  --service <removed-service> --homedir <private-admin-login-directory> \
  --removal-sha <app-removal-commit>
python3 -I scripts/octelium-service-retire.py \
  --service <removed-service> --homedir <private-admin-login-directory> \
  --removal-sha <app-removal-commit> --expected-sha <current-main-sha> --execute
```

The helper requires an ancestor removal commit whose parent catalog declares
that public WEB Service, with no matching entry in current source. It also
accepts `<app>.homelab` when the app directory remains removed and its prior
README documents that exact legacy Service. Legacy retirement is limited to
private TCP port 443 routed through the Istio ingress gateway. It verifies the
pinned CLI, transport, live identity and contract, deletes that exact Service,
and checks absence. Already absent succeeds.

For the Kiali retirement in #2111, use the full removal SHA
`438de0c76d7a71f7a71cebba905eb5c502bb84c8`. The helper reads the Kiali
README immediately before #1959 removed nested READMEs. That revision documents
the exact `kiali.homelab` Service.

For a future private app removal, change the Traefik route and approved Service
hostname annotation together, then verify the resolver removes its locally
authoritative answer after the reviewed change is deployed. Public records for
the 26 non-apex app subdomains have their own
[guarded retirement path](../specs/005-retire-public-app-dns/quickstart.md);
the apex and legacy public endpoints remain. Verify the old URL no longer
serves the app.
Restore its catalog entry and apply the catalog to roll back; generated proxy
UIDs must be refreshed after recreation.

## Emergency dataplane recovery


For the outage of both labeled dataplane nodes,
`clusters/homelab/apps/octelium-enterprise/emergency-dataplane.yaml` runs 25
uniquely named temporary Deployments on `acer`: the Octelium ingress, shared
Octovigil authorization service, Portal, login, Auth API, admin API,
CI Kubernetes API, and 18 public WEB Service proxies. The
public set is AFFiNE, Argo CD, Homepage (at `compass.stinkyboi.com`), Cordium, the Enterprise
console, Deluge, Dispatcharr, Grafana, LiteLLM, Multica, n8n, NOFX,
OpenClaw, Policy Bot, Prowlarr, Radarr, and Sonarr. Existing Service selector
labels restore these paths without a new Service, ingress, port, node label, or
controller-owned Deployment patch. Cordium and the Enterprise console retain
their required digest-pinned managed sidecars; Cordium gets a bounded writable
`/tmp` for its bbolt cache. Temporary containers are capped at 256 MiB except
the measured Auth API and admin API managed containers, which request 384 MiB
and are capped at 512 MiB.

The 24 temporary service-proxy Pods intentionally use only the primary
Kubernetes network. The ingress Envoy resolves their existing Kubernetes
Services, and Vigil listens on all Pod interfaces. Attaching Octelium's
secondary Multus network would require the privileged gateway agent that is
deliberately absent from the control-plane node. Each fallback embeds its
generated `octelium.com/svc-uid`; refresh that value if Octelium recreates the
corresponding Service.

Do not remove the file merely because one dataplane node reports Ready;
`zimaboard-2` alone does not have enough capacity. First validate the replacement
node against measured use plus startup and rolling-update headroom. Keep the
full native fleet on it for 24 hours with a stable Ready condition and restart
counts. The package-managed `octelium-ingress-dataplane`,
`octelium-octovigil`, all six original control and CI Service Deployments, and
all 18 additional public WEB Service Deployments must each have a Ready replica. Before
pruning, probe the native Pod IPs directly—not the selector-balanced
Services—for every recovered path, then run `scripts/octelium-e2e-check.sh`.
Remove the file from the Enterprise Kustomization only after both checks pass;
the `octelium-enterprise` Application then prunes the 26 uniquely named
temporary Deployments. Reverify native-only endpoints and the public paths
afterward.

Keep Multus `connectionLimit` at `4`; lowering it to `1` or `2` is not a safe
capacity fix. The [upstream option](https://github.com/k8snetworkplumbingwg/multus-cni/pull/1510)
limits simultaneous Unix-socket connections to the thick daemon so its
delegated CNI child processes stay within the daemon container's memory budget.
It does not limit scheduler placement or the final number of proxy Pods. During
the August 2026 failure, the limit was already
`4`: 51 dataplane-selected Pods were created in eight seconds, an unrelated
client Pod joined the same window, container starts continued for about 27
seconds, and `zimaboard-2` became NotReady 44 seconds later. Multus peaked near
`24Mi` memory and `162m` CPU, far below its `512Mi` memory limit, with no
observed container OOM event before telemetry stopped. The node exposes only
about `1.28Gi` allocatable memory, so even the retained fleet's `2.7Gi` p95
cannot reach steady state there. A lower connection limit would only queue CNI
work and can add head-of-line delay to every node-local CNI operation; it would
not remove the overcommit. Revisit the value only with a controlled startup
test on a correctly sized dedicated dataplane worker.

Retain Multus `v4.3.0` and `connectionLimit: 4`; a version rollback is rejected
for this outage. The [v4.3.0 release](https://github.com/k8snetworkplumbingwg/multus-cni/releases/tag/v4.3.0)
and [connection-limit implementation](https://github.com/k8snetworkplumbingwg/multus-cni/pull/1510)
show an opt-in Unix-listener cap, while Kubernetes v1.34.1
[GenericPLEG](https://github.com/kubernetes/kubernetes/blob/v1.34.1/pkg/kubelet/pleg/generic.go#L232-L258)
gets pod state through CRI sandbox and container lists, not CNI. No controlled
reproduction ties the limit to the worker hang, and rollback would remove its
burst-memory protection while restarting the thick daemon.

`kube-multus-ds` uses `system-node-critical` to prevent ordinary pods from
starving node CNI on a recovered or saturated worker. This follows Kubernetes
[critical DaemonSet guidance](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/#how-daemon-pods-are-scheduled),
matches [Talos v1.11.3 Flannel](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/k8s/internal/k8stemplates/testdata/flannel-daemonset.yaml#L82),
and addresses the version-independent condition in
[Multus issue #1531](https://github.com/k8snetworkplumbingwg/multus-cni/issues/1531).
It cannot revive an unreachable kubelet; the NotReady workers still require an
operator reboot or physical recovery before GitOps can roll out this hardening.

The Multus installer and daemon pull the same digest from upstream GHCR.
Harbor Core needs Multus to create a pod, so pulling the CNI from Harbor can
stall recovery even when the image layers are already cached. The Cilium
coexistence trial installs the declared Multus manifest and checks both
admitted image references before waiting for the DaemonSet. After a rollout,
verify four Ready Multus pods, the Harbor registry authentication challenge,
and ready Octelium service proxy endpoints.

## Generated proxy alerts

Prometheus monitors the generated `svc-*` and `upstream-svc-*` resources
in the `octelium` namespace. Argo reports on resources in its application
tree, which omits these controller-generated Deployments.

- `OcteliumGeneratedProxyUnavailable` fires after five minutes when a
  generated Service exists and its same-name Deployment has no available
  replica. Inspect the Service, Deployment, and related Pod scheduling
  events in the authenticated operator context. The check matches the native
  Deployment name. Emergency fallback Deployments use separate names.
- `OcteliumGeneratedProxyStaleTerminating` fires when a generated
  ReplicaSet-owned Pod has been terminating for more than 15 minutes and
  the condition persists for another five minutes. Match the Pod UID
  before investigating its deletion, finalizers, and node health.

For an Octelium Deployment with fewer available replicas than requested,
check `KubeDeploymentReplicasMismatch` in Prometheus Alerts. Filter by
namespace and Deployment. This alert can fire while Argo reports Healthy.
Alertmanager routes it to `homelab-notifications`. Use the
read-only Prometheus verification path in the validation runbook
to inspect its firing state.

The Service supplies the expected inventory for each generated proxy.
Detecting simultaneous loss of a Service and its Deployment requires a
separate desired-Service inventory. Detecting an entirely absent control-plane
or dataplane role requires an explicit role inventory. Use separate probes for
endpoint reachability, public gRPC, and authorization.

Run `bash scripts/ci/octelium-proxy-alert-check.sh` in the repository's Nix
devShell to exercise generated-proxy failure and recovery.
