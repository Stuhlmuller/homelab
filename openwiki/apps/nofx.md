---
type: app
title: "NOFX"
description: "NOFX access, Harbor images, cash-spot competition, SQLite persistence, UI request failures, and partial free-model acceptance."
tags: ["homelab", "navigation"]
workload_status: suspended
updated: 2026-10-17
verified:
  - by: openwiki/0.7.0
    at: 2026-10-29T05:33:11.026Z
sources:
  - id: openwiki-source-b7385f58821387de7a16f687
    resource: repo://clusters/homelab/apps/nofx/deployment.yaml
  - id: openwiki-source-d190dbce4c50934f34b78ce1
    resource: repo://clusters/homelab/apps/nofx/networkpolicy.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://openwiki/runbooks/traefik-cutover.md
  - id: openwiki-source-e6fd9160ab2341143a5d45c8
    resource: repo://openwiki/guides/image-egress-hardening.md
generated: { by: "codex", at: "2026-10-19T07:08:11.339Z" }
---

# NOFX

## Temporary maintenance hold for #2467

The source declares `nofx-backend` and `nofx-frontend` at zero replicas and
adds `ResourceQuota/nofx-maintenance` with `pods: "0"` to block replacement
Pods. This reversible hold retains the `nofx-data` PVC, configuration, route,
Services, identities and authorization policies. The Kuma catalog pauses only
NOFX's workload and HTTP monitors while retaining their history. These source
changes prepare a stopped-source backup and capacity release. They do not
record that the live suspension, capture or restore has occurred.

Before applying the hold, verify zero traders, zero running or paused
simulations, and no locks, and start a temporary read-only idle capture Pod.
Read the PVC only after both Deployments have stopped and a separate Pod-create
probe proves the quota blocks replacements.
Retain the source PVC and all S3 versions through an isolated restore and
integrity check. The [NOFX maintenance procedure](../guides/nofx-private-images.md#temporary-maintenance-suspension-for-2467)
records stop, capture, acceptance and resume gates.

### Staged Cilium and Istio access

The [staged overlay](../../clusters/homelab/apps/nofx-staged-network/kustomization.yaml)
replaces the legacy Kubernetes NetworkPolicies in its render and keeps strict
ambient mTLS, the zero replicas and the Pod quota. The registered Argo source
remains the base. The overlay grants Traefik and the Istio gateway frontend
access and preserves Uptime Kuma checks on both components. The frontend
reaches only CoreDNS and the backend. The backend reaches only CoreDNS,
LiteLLM and the pinned US OKX REST and historical-data host on TLS port 443.
The backend uses `ndots: 1` so dotted names reach the exact DNS rules before
search-domain expansion. Node kubelets handle Harbor image pulls.

Keep the sender grants under their respective Traefik and Istio owners.
Reconcile one sender at a time before changing the receiver. Verify the
old additive policies are absent before any client starts. To roll back,
keep the quota and both replica holds and revert the affected owner in Git.

Qualify both ingress paths, frontend API proxying, Kuma checks, LiteLLM and
read-only US OKX access before resuming. Check that a different identity and
an unrelated external host are denied. Other exchange, optional market-data
and WebSocket endpoints are unqualified. Keep them out of the allowlist until
the supported paths are confirmed.

### Registered sources and maintenance hold

The private NOFX trading endpoint is `https://nofx.stinkyboi.com`.
Tailnet DNS answers this name privately, and Traefik routes its HTTPS
requests. The guarded
[26-name retirement](../runbooks/feature-validation/retire-public-app-dns-validation.md)
removed its public address record on 2026-10-25; authoritative and public
recursive answers were empty after the old 60-second TTL. The retained
Cloudflare Tunnel and Octelium WEB Service remain staged; Octelium requires
`homelab-human-web-access` before NOFX's own login and passes its application
`Authorization` header for the session JWT. The GitOps source is
`clusters/homelab/apps/nofx`. The Argo CD
Application uses `IaC/homelab/us-west-2/apps/nofx/stack.hcl` registration inputs, indexed by
`IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl`.

The [declared frontend policy](../../clusters/homelab/apps/nofx/networkpolicy.yaml)
allows egress only to CoreDNS on TCP/UDP 53 and the NOFX backend on TCP
8080/15008. The [deployment](../../clusters/homelab/apps/nofx/deployment.yaml)
uses a dedicated tokenless `nofx-frontend` ServiceAccount and local `wget`
health probes so they do not depend on network-policy ingress. Istio allows
Traefik and the ingress gateway to reach frontend port 80, the frontend
identity to reach backend port 8080, and Uptime Kuma to check both ports. One
selector-scoped strict PeerAuthentication covers both NOFX workloads. The
[runtime check](../../scripts/ci/nofx-runtime-check.py) rejects default
identity, broad ports, lost monitors, and missing strict mTLS. Cilium enforces selected endpoints under its
[workload policies](../runbooks/cilium.md).
The Pod quota precludes a live NOFX traffic test during maintenance.

The deployment declares maintained Harbor backend and frontend images derived from
`github.com/NoFxAiOS/nofx`. The backend stores SQLite data under `/app/data` on
the `nofx-data` PVC using the `nfs-default` storage class.
The cash-spot rollout uses source revision
`b78cc47ddd5bb9bdace4912b47886e799a9d5efd`, merged in
[PR #1105](https://github.com/Stuhlmuller/homelab/pull/1105).
[Publication run 36461239505](https://github.com/Stuhlmuller/homelab/actions/runs/36461239505)
passed all three jobs: test/build, private signed publication, and digest
reporting. `deployment.yaml` owns the image pair from that verified report.
Runtime and read-only dashboard acceptance passed on 2026-09-29; live model
completion remains partial as described below. Stop all traders before future
rollouts and verify saved visibility settings after reload. Explicit capital
and allocations remain user input; publication does not establish returns.
Patch `0013` is included in the image. Its separate gateway activation pins the
published image pair and mounts only the backend's file-backed LiteLLM route and
dedicated read-only token after the stopped-trader gate passes. A correlated
Langfuse generation remains required for runtime acceptance.
The prepared source archive SHA-256 is
`760e88843ea40956ace7bfb12d97304678dcb089da842f9b2fd646d237e0e904`.
The served archive matched this hash after rollout. This verifies deployment of
the account-read pacing, request-completion, and strict free-model JSON fixes;
it does not establish successful live competition.

## Runtime acceptance: 2026-09-29

[PR #1103](https://github.com/Stuhlmuller/homelab/pull/1103) merged at signed
revision `18fa9225759709928ccf92f7ef1ab290d8c6a255`. Argo reported `Synced` to
that revision, both ready containers matched the publication digests, and the
HTTP-served source archive matched the hash above. The fresh pre-merge gate
found no running traders, active backtests, or heartbeat locks. All four traders
remained stopped after restart; saved configuration and visibility survived.
Authenticated account and position reads returned HTTP 200, and the leaderboard
displayed fresh, separately owned measurements. Argo remained `Degraded` because
the existing inactive, unmounted `nofx-litellm` ExternalSecret was not ready.

After operator activation, the first sampled free-router round completed one
valid structured response and three response-body timeouts at the client's
120-second total HTTP deadline. The timeout identifies incomplete body reception;
status handling occurs afterward, so the recorded error does not establish the
upstream HTTP status or cause. `mcp/free_router.go` retains one application
attempt; the trading loop
records failures and waits for its normal configured ticker without stopping.
AI duration metadata is attached only after a successful call, so a failed
record's zero duration does not mean no request was sent. Consistent completion
across all agents remains unverified. Do not substitute successful waits for
failed model responses.

Provider-side inspection subsequently distinguished the failures: all three
requests generated tokens through Liquid, then ended cancelled with HTTP 499
at about 121 seconds. Throughput was 16–17 tokens/second. One request first
encountered a provider-side 503 and was routed to Liquid; that fallback is
distinct from an application retry. The successful request used AtlasCloud and
completed in 90.7 seconds. These are request metadata, not a claim that a longer
deadline guarantees valid decisions. No provider logging settings were changed.

At deployed revision `b78cc47d`, `AutoTrader.Stop` marks the trader stopped and
waits for active work, but cannot cancel its AI HTTP request. Stop is synchronous
in the API while the frontend times out after 30 seconds. SIGTERM stops traders
sequentially, and the deployment has no custom termination grace.

Patch `0019` adds lifecycle cancellation for strict AI requests in live and
historical runs before extending the free-model deadline to ten minutes.
The configured 8,000-token budget needs roughly 500 seconds at the observed
16 tokens/second. Stop cancels pending inference, and live restart creates a new
context; exchange work already in progress retains its existing completion
semantics. Ordinary AI timeouts remain failed cycles, not lifecycle cancellation.
Other clients keep their existing deadlines and the strict free path retains
one application attempt. A local partial-body reproduction distinguishes an
expired short deadline from a valid later completion. A separate live-caller
regression covers Stop during body reception and restart. Publish and pin the
reviewed source before treating this change as deployed; verify stopped-state
acceptance again before operator activation.

OKX equity-history HTTP 409 remains intentional: legacy whole-account snapshots
cannot establish owned agent returns. The leaderboard explains this state, but
the individual dashboard shows a generic error and untranslated `loadingError`.
Follow up in `web/src/lib/api.ts` and `EquityChart.tsx` with a typed unavailable
state and a regression that preserves the backend history guard. Never clear
history or splice changed allocations onto legacy snapshots to make a chart.

[PR #1086](https://github.com/Stuhlmuller/homelab/pull/1086) merged
`5dbaa5641b47342864092123a76020ae480b91bb`. At 2026-09-28 02:45:06 UTC,
Argo was `Synced` to that commit; both ready image IDs matched the report.
The served `e7014c8b` build included `0015` with verified SHA-256
`d95bdac77ee547b29e658592e5e7f65df6cb24e3b9eef46f519c761e91d1ba79`.
All traders were stopped. UI/account acceptance was pending at that revision.
Argo remained `Degraded`: inactive, unmounted
`nofx-litellm` is `Ready=False`; `ssm:GetParameter` lacks identity-policy access.
The existing `aws-ssm-parameters` unit owns this token and reader IAM.
Follow its separately reviewed full protected
[Terragrunt Apply](../guides/ci-cd.md) path, then check ESO and Argo health.
Do not patch IAM ad hoc or activate gateway routing to clear this finding.

The earlier US connection and dashboard release used source revision
`689df14c755c43dfdfc744316f7a526081d7a2c6`, merged in
[PR #1066](https://github.com/Stuhlmuller/homelab/pull/1066).
[Publication run 35558011393](https://github.com/Stuhlmuller/homelab/actions/runs/35558011393)
passed publication and private pull verification. Retain that pair as recovery
history. Its acceptance evidence below describes the earlier runtime, not the
new cash-spot build.
The prior startup-error build `9716e9d9121a062029c72dc5f03f0d266a166650` from
successful
[run 35555807176](https://github.com/Stuhlmuller/homelab/actions/runs/35555807176)
remains recovery history; it uses global-host routing.
Both deployments reference
`harbor-pull` only through `imagePullSecrets`. Harbor migration preserved the
published digests and passed complete read-only pull checks.
The earlier `25bceceb` rollout in
[PR #1052](https://github.com/Stuhlmuller/homelab/pull/1052) merged at
`047d26f088b6733dcd8b9c48dcec9cdca393c10f`. Read-only inspection on 2026-09-20
showed Argo CD `Synced` and `Healthy`, both deployments ready `1/1`, and running
image IDs matching the declared backend `58c274ba93e0…` and frontend
`92542955d244…` digests. Both packages remain private.

The backend now launches `/app/nofx` from `/app/data`. Pinned upstream writes
relative `backtests` and `data` directories; the image's original `/app`
working directory makes backtest startup fail against the read-only root.
SQLite stays at `/app/data/data.db`, backtests use `/app/data/backtests`, and
new logs use `/app/data/data`. Existing files remain intact. The rendered
runtime gate in `scripts/ci/nofx-runtime-check.py` covers these write paths,
database identity, mount shadowing, and the absolute executable.

Runtime secrets are not committed. External Secrets reads the NOFX secret
contract from AWS SSM:

- `/homelab/nofx/jwt-secret` is generated by the SSM parameter stack.
- `/homelab/nofx/data-encryption-key` is generated by the SSM parameter stack.
- `/homelab/nofx/rsa-private-key` is a generated 2048-bit PEM RSA private key.
- `/homelab/nofx/harbor-pull-password` provides the read-only Harbor robot through
  the `harbor-pull` image pull Secret, without exposing it to app containers.
- `/homelab/nofx/ghcr-read-token` is externally issued with only `read:packages`.
  The separate `nofx-registry-auth` ExternalSecret refreshes every five minutes
  into a retained recovery Docker config Secret, without mounting it in NOFX.

The canonical NOFX hostname uses the tailnet resolver and private Traefik.
NOFX keeps its app login and has no Funnel route. Its old Istio
`VirtualService` remains declared. Use the
[private route definition](../../clusters/homelab/apps/traefik/route-config/routes.yaml)
and GitOps when reconciling current access.

Live validation on 2026-08-22 found the Argo CD Application synced and healthy,
both deployments ready with zero restarts, the 10 GiB claim bound, and the
ExternalSecret synced. The public Octelium route, DNS record, and end-to-end
gate then used `octelium-public` and the former public DNS writer. That writer
and its restoration workflow are now removed. Use the guarded private DNS path;
the retained `octelium-e2e-check.sh` covers only the legacy transport and can
fail intentionally after cutover.

On 2026-09-04, the public root and `/api/health` returned HTTP 200 without
Octelium denial headers. A read-only projection from `octelium_resources`
confirmed `Service/nofx.default` had `isAnonymous: true`, no authorization
policy, and no authorization-header mode. Kubernetes and tunnel routes matched
git. The subsequent Octelium catalog correction disabled anonymous access,
required the human-access policy, and kept authorization passthrough for the
NOFX session. The [historical reconciliation runbook](../guides/octelium-nofx-reconciliation.md)
records that former native operation. Current application access uses the
private Traefik route and NOFX authentication.

## Inspection and configuration findings: 2026-09-14

Read-only native inspection now confirms the human authorization policy and
`Authorization: PASS`. Unauthenticated `/` and `/api/health` return the expected
Octelium 401; an authorized browser reaches NOFX after app MFA. The earlier
anonymous-access drift is resolved.

The storage fix merged in
[PR #1029](https://github.com/Stuhlmuller/homelab/pull/1029), main `e9b13076`.
The Argo CD UI then showed `Synced` and `Healthy`. A new Backtest Lab run passed
directory creation but failed while loading Binance history with HTTP 451.
Successful simulation acceptance remains open.
Backend logs could not be inspected: the direct LAN Kubernetes API was
unreachable and native `kubernetes-api.homelab` returned authenticated NotFound.
Restore the documented private operator route through its reviewed repository
workflow before relying on that diagnostic path; do not reuse the CI identity.

OpenRouter's OpenAI-compatible Base URL must be `https://openrouter.ai/api/v1`,
with model `openrouter/free`. NOFX appends `/chat/completions`; the observed
`/responses` suffix is invalid. The existing OKX trader was stopped;
three private simulation strategies were saved inactive. No live OKX trading
was activated. The original upstream OKX adapter has no demo mode and can change
position mode during client construction; the deployed derivative removes that
construction side effect.

The repository-owned derivative preserves upstream revision
`bdfd8dc0d02c14b295eb36cbaee00d8402867927` and adds passive key-preserving model
save, removal of submitted-credential logging, strict backtest run-ID validation,
and OKX US public historical candles for new simulations. Legacy saved runs keep
their Binance source. Historical decisions exclude current quant/ranking feeds
and use the simulated clock for position age. OKX construction only reads account
mode; it no longer changes it during stopped-trader startup. Existing running
traders still auto-resume, so keep OKX traders stopped when using Backtest Lab.
The frontend offers the patched corresponding source
at `/nofx-source.tar.gz` under AGPL-3.0, including its build recipe. This does not
add demo trading, net-mode order support, or activate a trader.

`builds/nofx/test.sh` and `builds/nofx/build.sh` run without arguments or
credentials on a Linux Docker host. `.github/workflows/nofx-images.yml` runs PR
tests/builds with read-only repository permission. Following the Harbor change,
only current `main` can publish new images to the private Harbor repositories,
tagged `homelab-<full-main-sha>`; manual dispatch requires that exact SHA.
The workflow reports digests after pushing and uses the namespace-scoped
`harbor-pull` Secret. See [Harbor Private OCI Registry](../operations/harbor-oci.md).
The rollout was verified with `harbor-pull` ExternalSecret readiness, both
running Harbor digests, and the live trader stopped. Complete simulation
acceptance remains separate; use the
[private-image runbook](../guides/nofx-private-images.md). Keep the PVC
and storage fix during rollback; reverting to upstream restores its model-save
side effects and Binance dependency.

The registered backend policy denies egress for the maintenance hold.
Keep the zero-Pod quota until the [staged Cilium and Istio rules](#staged-cilium-and-istio-access)
are reconciled and verified. Restoring replicas alone cannot restore
connectivity. Keep the denial in place if a sender or receiver check fails.

The deployed derivative supports key-preserving model edits and removes the
upstream save handler's credential logging and trader reload.
The upstream dashboard's generic 404 label can also mean a trader failed to load;
patch `0011` addresses this as described below. Source evidence, simulation
setup, rollback, and validation commands are in the
[NOFX README](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/nofx/README.md).

The private credential workflow reports fixed command stages and allowlisted
error categories while withholding captured output. This distinguishes registry
pull failures from SSM failures without logging credentials. A failed workflow
does not satisfy the image rollout gate, even when the placeholder ExternalSecret
reports healthy.

The first credential runs successfully pulled both private images but failed at
the AWS CLI input parser before SSM received a write. The helper now supplies a
restricted temporary JSON file, with cleanup on success and failure. An offline
AWS CLI skeleton regression exercises the real input parser using synthetic data;
it does not contact SSM or use the production token.

The [agent competition runbook](../guides/nofx-agent-competition.md) defines three
isolated historical competitors with equal virtual balances, costs, and market
data. The competition build adds a factual Backtest Lab comparison table and
caps leverage on actual fills. Completed still does not prove that all decisions
succeeded, and stop-loss/take-profit triggers are not simulated. Require six
successful decisions and verify every fill's leverage before ranking a round.
The runbook records failed rounds and the required browser reload after image
rollout. The user-selected live setup saves Trend, Mean Reversion, and Breakout
as stopped traders on the same existing OKX connection and `openrouter/free`,
with separate private `Live - <persona>` strategies configured for 1x leverage.
Read-only persisted checks confirmed all three stopped and hidden after using
the trader cards' visibility toggles. In the earlier `25bceceb` runtime, decision
validation loses its leverage clamp and trader creation can override explicit
hidden visibility. Source `05fcf60` patches `0007` and `0008` fix both paths with
focused backend build regressions. Patch `0009`
also checks current OKX cross-margin leverage, skips matching settings, and uses
one instrument-level update when needed. Leverage errors stop openings before
canceling existing orders, with a mocked transport regression. Verify exact
published digests, source patches, persisted stopped state, and saved visibility after
rollout before accepting the runtime. The pre-`0012` runtime shares positions
and account-level returns; Initial Balance does not reserve capital. Independent
live balances then required separate funded accounts or subaccounts. The
published cash-spot ledger below provides owned accounting within one physical
account.
The runbook
records the draft limits without presenting shared balances or historical
simulations as independent live competition results.

The first user-initiated starts after the `05fcf60` rollout failed before the
trading loop: OKX rejected account config/balance reads with code `50119`, so
the manager could not load the traders. The UI replaced the resulting HTTP 500
with generic retry guidance. That build hard-codes `https://www.okx.com`.
[OKX's API FAQ](https://www.okx.com/en-us/help/api-faq) identifies regional-host
mismatch as a common cause: US accounts use `us.okx.com`, EEA accounts
`eea.okx.com`. Confirm the account region before changing routing or credentials;
this error alone does not prove the key is invalid. Regional authentication does
not establish trading compatibility: the adapter uses `*-USDT-SWAP` perpetuals,
which [OKX says are unavailable to US residents](https://www.okx.com/en-us/learn/what-is-perpetual-contracts).
Validate available account instruments read-only before any activation. Do not
work around product eligibility by using another regional endpoint.
Patch `0010` returns fixed HTTP 400 guidance for the known OKX `50119` load
failure and carries that message through the Start toast. Unknown server errors
remain generic. It also propagates account-config lookup failures from the shared
OKX constructor instead of assuming hedge mode. This blocks initialization even
when a saved Initial Balance skips the later balance lookup. All four constructor
callers use their existing error paths. Handler and UI regressions use mocked
exchange/API responses; they verify stopped state with zero and nonzero saved
balances and error visibility, not live authentication. This
repair does not change the endpoint, credentials, or exchange product. Actual
OKX authentication remained unresolved at that rollout; the follow-up below
addresses routing after account-region confirmation.

On September 21, read-only inspection confirmed an existing stopped trader's
positions 404s followed OKX `50119` initialization failures; Kubernetes remained
healthy. The operator confirmed the account is US-registered. Patch `0011`
changes the shared OKX REST host to `https://us.okx.com`, with no regional
fallback or credential change. It distinguishes owned-but-unavailable traders
(safe `503 TRADER_UNAVAILABLE`) from missing/foreign IDs (404), preserves
database-only equity history, and displays the guidance in the shared HTTP
client. It also removes the upstream default lookup's cross-user fallback.
Mocked handler tests reproduce the original 404, verify all ten runtime readers,
and cover stopped successful reads, ownership, failed initialization, and the
public history route.
Transport tests cover signed US GET/POST requests; Axios tests cover error display.
Publication passed. The image-pin rollout merged in
[PR #1069](https://github.com/Stuhlmuller/homelab/pull/1069), commit
`31f58dca93e3118fe729e2bf0384f1f813b99357`. Read-only September 21 checks
confirmed Argo CD `Synced`/`Healthy`, both containers ready at the published
digests, and the served source archive byte-identical to the prepared source
(SHA-256 `c1d4ff37a512c59666a59fb75b5a44b40b372d13e676205eb55032f98c3e7815`).
All traders remained stopped; the three competitors remained hidden. The new
backend still reported OKX `50119`, with no successful initialization or balance
read. Authentication remained unresolved at that inspection. Browser refresh
returned to login, leaving authenticated UI acceptance pending. No trader was
activated. That regional repair alone did not add US spot support or make USDT
perpetuals available. The cash-spot rollout uses the allocation-aware acceptance
checks below; do not carry its predecessor's account-200 requirement into an
unallocated spot trader or use Start as an authentication test.

Credential diagnosis found a possible masking defect in pinned
`crypto/crypto.go`: `EncryptedString.Scan` suppresses storage-decryption errors
and returns the original ciphertext. `manager/trader_manager.go` passes those
values into the exchange client, so decryption failure can resemble an invalid
OKX key. Initialization order and field mapping are correct. This is not yet
proven to cause the live rejection. The repository-owned
[`nofx-credential-check.sh`](../../scripts/nofx-credential-check.sh) compares
the deployed encryption source and dependencies, then inspects the fixed SQLite
database read-only inside the existing backend. Its temporary executable reports
aggregate counters only; no credential material leaves the container. Synthetic
tests cover successful, corrupt, wrong-key, legacy, empty, nested, and whitespace
values and verify rejected writes with unchanged fixture bytes. See the
[operator commands](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/nofx/README.md#read-only-credential-diagnosis).
The locked Nix development shell explicitly supplies Go 1.25 and Python for
this operator path; no ambient language runtime is required.
Live inspection requires an explicit reviewed main SHA matching local HEAD and
GitHub's main ref, plus a clean checkout including untracked files. The helper and
source recipe are built from that commit's archive, excluding ignored files and
concurrent working-tree edits. An offline guard regression verifies refusals
before preparation/runtime access and exclusion of an ignored Go file.
Trusted Git reads disable replacement objects; canonical main is read through
GitHub's fixed-host API rather than Git URL configuration. Go runs in a clean
environment with fresh module/build caches, excluding inherited workspace,
overlay, root/toolchain, and modified-cache substitutions.
If decryption failure is confirmed, make scanning fail closed while retaining
the UI's credential-replacement path; the current full-record list would otherwise
fail before its safe metadata projection. Successful decryption instead requires
checking the saved key's account and live/demo status in OKX and NOFX. Do not
infer that another regional host or credential rotation is the required fix.
The September 21 live diagnostic passed: every saved OKX credential field
decrypted successfully, with no empty results, nested envelopes, or surrounding
API-key whitespace. This rules out those storage defects for that inspection;
the exchange rejection and browser login were unresolved then. A separate
scratch reproduction observed `EncryptedString.Scan` returning ciphertext without an
error for wrong-key/corrupt input. The committed checker suite tests direct
decryption, not `Scan`; retain that separate fail-open finding for repair with
its own regression.

On September 27, the signed-in **Spot allocations** form failed its account
verification and disabled configuration. Source tracing isolated the failure to
the signed US account-config GET, before instrument, wallet, or allocation
checks. The generic UI error cannot distinguish a transport failure, exchange
rejection, or account-schema mismatch. The separate `inspect-account` operator
mode preserves the reviewed-main and deployed-source checks while reporting only
status codes, counts, and validation booleans from that fixed read-only request.
It does not change credentials, account settings, or trading state. Inspection
from reviewed main `e338548a` found one connection with three successfully
decrypted credential fields, no empty/nested values or surrounding key
whitespace, and no HTTP response from the signed request. A credential-free
backend probe resolved the US hostname and received HTTP 200 from its public
time endpoint; standard CA files were readable and no proxy/TLS environment
overrides were set. Those results do not establish an invalid OKX key: local
header rejection and Go transport failures both occur before an HTTP status.
The checker now distinguishes invalid header bytes and reports only a fixed,
allowlisted request-error category, never raw errors. Use the
[operator runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/nofx/README.md#read-only-credential-diagnosis)
before choosing a repair.

The `78852f13` follow-up confirmed valid credential-header bytes but still
reported `other` before an HTTP response. Review then identified a diagnostic
transport mismatch: Go's default-transport clone can retain HTTP/2 in its TLS
ALPN list after the checker selects HTTP/1 only. The checker now aligns both
protocol settings, with a local HTTPS regression offering both protocols.
Treat the earlier no-response results as inconclusive until rerunning the
corrected checker; they do not establish a production network failure.
After the operator fixed the saved connection, reopening **Spot allocations**
enabled the currency, cap, and allocation controls. The form lists eligible
currencies but does not expose available cash; allocation amounts still require
the account owner's balance information. No allocation or activation was saved
during that check.

The same UI session saved a 120-minute scan interval for Trend, Mean Reversion,
and Breakout. A read-only database check confirmed all three remain stopped,
hidden from the public leaderboard, and bound to enabled `openrouter/free`
models through OpenRouter. Their strategies and the Consensus trader were
unchanged. This cadence schedules 36 calls per day before retries; it does not
establish the API key's remaining quota or configure trading capital.

The pre-`0012` US execution gap is concrete: in the
[pinned OKX adapter](https://github.com/NoFxAiOS/nofx/blob/bdfd8dc0d02c14b295eb36cbaee00d8402867927/trader/okx_trader.go),
`convertSymbol` creates `*-USDT-SWAP` IDs and `GetPositions` requests `SWAP`.
It has no cash spot-order path. Shared-account ownership also needs an execution
design: `CancelAllOrders` selects every pending order for an instrument, while
`CloseLong`/`CloseShort` use the account's aggregate position. These paths do
not isolate the three personas' orders or inventory. Before live competition,
add a US-supported spot executor with per-persona order/inventory accounting and
enforced shared exposure limits, then test that one persona cannot cancel or
close another's allocation. The
[competition runbook](../guides/nofx-agent-competition.md#one-okx-account) records
why shared account equity and Initial Balance cannot establish independent
returns. The patch `0011` rollout did not resolve that gap; published patch
`0012` addresses it below, with separate rollout and activation gates.

During this trace, `handleOrderFills` was also found to query fills by order ID
without checking that the order belongs to the resolved trader. The shared
lookup fixes trader ownership but does not establish order ownership. Before
expanding access, add a trader-scoped order lookup and a cross-trader regression
at `api/server.go` / `store/order.go`. The public equity-history single/batch
routes also accept IDs without enforcing hidden visibility; this patch preserves
their existing public contract. Add consistent owner-or-public visibility checks
across both before expanding access; retain the human-only access boundary.

In the pre-`0012` runtime, the unused Arena consensus execution path bypasses
the shared decision validator;
do not infer its leverage enforcement from the normal trader fix. A separate
`store/trader.go` creation default also overrides explicit `IsCrossMargin=false`.
These drafts retain cross margin; preserving an explicit false value needs a
focused follow-up before configuring isolated margin through that create path.
The configured 30% margin target is also advisory: `MaxMarginUsage` appears in
the model prompt but is not enforced by `trader/auto_trader.go`. Implement an
execution check before presenting it as a hard account-exposure limit. Patch
`0012` rejects Arena execution for spot, saves cash margin explicitly, and
enforces the saved utilization limit in the owned spot entry path.

The first observed Trend and Breakout simulations reported Completed with two
and three failed cycles out of six. Missing JSON caused the parser to synthesize
an `ALL` wait, which the runner rejected as `price unavailable for ALL` before
handling the wait action. Adding an explicit JSON-array requirement to all three
saved prompts did not resolve the issue: the second Trend and Breakout runs each
still failed one of six cycles. These incomplete rounds do not establish a
winner.

The competition build requests strict structured output for historical
`openrouter/free` calls to the official OpenRouter API, preserves malformed or
refused responses as failed cycles, and makes one provider attempt per cycle,
including transient errors. Deployment verification does not establish a
complete eligible simulation round. Avoid resuming a round across
a backend restart: the simulator does not persist its loaded saved strategy
object, so a cold resume can lose the selected persona.

The pinned `backtest/manager.go` also saves its pre-start `created` metadata
after launching a runner. Counting only database `running` rows can therefore
miss a first decision in progress. The rollout runbook combines read-only state
counts with absence of heartbeat lock files; unknown activity leaves the gate
closed. A future runtime fix should persist the post-start state consistently.

## Cash-spot competition implementation

### Account read bursts and premature UI completion

On September 27, a user-started cycle failed before model inference with HTTP
429 from the US account-configuration endpoint. Four constructors and their
initial recovery/context reads can issue twelve requests; dashboard and
protection-monitor reads add more. OKX documents
[five requests per two seconds per UID](https://app.okx.com/docs-v5/en/#trading-account-rest-api-get-account-configuration).
The existing execution mutex serializes work but does not enforce that rate.
The observed 429 alone does not identify which upstream layer rejected it.

Maintained patch `0016` spaces this shared read path until 500 ms after the
preceding response, signing only after waiting. It retains fresh account and
borrow-mode checks and adds no application retry or cached success. HTTP 429
propagates; existing internal HTTP transport retries remain possible.
Only account-configuration reads use the gate; order endpoints are unchanged.
This single-process queue can extend total latency beyond the HTTP timeout.
Its mocked regression covers four clients, fresh responses/signatures, one
429 without retry, and an independent write while an account read is blocked.

Pinned Sonner 1.7.4 returns a toast identifier from `toast.promise`, so awaiting
that value refreshed trader state and closed forms before API completion.
Patch `0017` awaits the actual operation, propagates failed persistence to the
modal, and guards each pending Start/Stop request against duplicate clicks.
Create/edit completion is independent of the subsequent list refresh, whose
rejection is explicitly handled. This prevents a pending or unexpectedly
rejected refresh from leaving an already-saved form available for resubmission.
Ordinary SWR fetch errors are generally handled internally; this fixes the
save-promise contract, not a demonstrated production fetch failure. Deferred
regressions cover persistence and refresh separately. Deploy through private
signed publication and a separate reviewed image pin; source validation alone is not runtime acceptance.

The UI inspection also found a minimum trade larger than its allocation and a
Consensus symbol malformed by the editor's automatic `USDT` suffix. Correct
stopped configurations using the [competition runbook](../guides/nofx-agent-competition.md).
The suffix behavior remains a separate editor limitation for other quotes;
the saved spot minimum remains subject to exchange lot and minimum rules.

The subsequent UI save and read-only database check confirmed all four traders
stopped with 120-minute scans and competition visibility enabled. Each now uses
its private `Live - <persona>` strategy with the same three USDT pairs, 1x
leverage caps, 30% utilization, and a positive minimum that fits its allocation.
Consensus uses a copy; the original Default strategy remains unchanged. This
records saved configuration, not successful live cycles or investment returns.

### Live free-model JSON contract

On September 28, read-only decision inspection found six failed cycles where
the legacy parser replaced missing JSON with synthetic `ALL/wait`, then spot
validation rejected that unconfigured symbol. Two responses were empty.
An offline regression reproduced both cases through the real live decision
caller with mocked HTTP. Historical free-model requests already used a strict
JSON contract, while live calls omitted it.

Patch `0018` shares that existing client, schema, and local decoder with OKX
cash-spot calls to the exact official `openrouter/free` route. It requires
structured-output support and keeps one provider attempt. Invalid responses
remain failed cycles; configured symbols, 1x leverage, and execution limits
remain enforced. Other models and live exchanges retain their existing path.
Publish and pin reviewed images before treating this source fix as deployed.
Neither the mocked regression nor deployment proves returns or a winning agent.

The first static-gate attempt on PR #1104 failed in the Harbor publication test
fixture: mock readiness preceded PID-file completion, and cleanup left an empty
PID file. The unchanged focused test and full-gate rerun passed. Production
cleanup tracks its own process ID and did not use that file. If this recurs,
synchronize mock readiness with current PID publication in
`scripts/ci/harbor-publish-test.py`; retain strict cleanup assertions. Evidence:
[run 36455510987](https://github.com/Stuhlmuller/homelab/actions/runs/36455510987).

Published patch `0012` addresses the shared-account execution gap above.
It adds authenticated OKX US spot metadata and candles, per-trader decimal
allocations and fill ownership, durable reservations, native owned OCO orders,
and recovery from persisted entry intent. The UI requires explicit amounts with
all relevant traders stopped. Account aliases share a canonical UID and cap.
Existing manual holdings never become agent inventory. See the
[operator contract](../guides/nofx-agent-competition.md#one-okx-account).
The shared cap bounds outstanding quote reservations plus owned acquisition
cost, while each agent has its own remaining cash and strategy limits. It is
not a marked-value ceiling or guaranteed loss limit.

Published patch `0014` removes misleading legacy futures controls from the OKX
trader form. The backend already ignores its margin and Initial Balance inputs;
the form now omits both and directs capital changes to **Spot allocations** on
the exchange card. It labels existing OKX records as cash spot without rewriting
stored names. Focused form tests cover create/edit payloads and switching to a
non-OKX exchange. This UI repair does not allocate funds or start traders.

Published patch `0015` fixes the entry protection bound reported after PR #1077
merged. Recovery protects the full owned holding, so a new buy must account for
existing dust and reported taker rebates before reservation or submission.
Both fee-adjusted quantity bounds must fit the instrument's protective-order
limits; possible rebates also count toward marked exposure. The existing mocked
execution test covers rejection without POSTs or ledger changes and acceptance
at the lot-rounded maximum. Deployment acceptance remains separate; images
without `0015` retain this finding.

Use the runbook's fresh zero-trader/zero-active-backtest counts and successful
no-lock check immediately before merge. After GitOps readiness and source
checks, verify **OKX US Cash Spot**, preserved account labels, and no margin or Initial
Balance controls. **Spot allocations** must leave unconfigured money inputs
blank; do not infer amounts. Before allocation, expect unavailable/unscored
states rather than requiring HTTP 200 account reads. Missing allocation is not
an authentication failure or a zero-return score. Recheck stopped state and
saved visibility settings after UI reload. Gateway patch `0013` stays unmounted.

Existing non-OKX form finding: `TraderConfigModal.handleFetchCurrentBalance`
queries the persisted trader ID even after an unsaved exchange selection.
Save and reopen before fetching the new exchange's balance. A follow-up should
reject that fetch while the selected and persisted exchange IDs differ, with a
regression proving no account request occurs. OKX no longer exposes that control.

SQLite remains on the existing NOFX PVC. The additive spot tables and immutable
fill history must remain in backups; never remove them to reset a competition.
Keep all OKX traders stopped during rollback. Pre-cash-spot images use
whole-account futures semantics and cannot reconcile the spot ledger;
cash-spot images without `0015` lack its entry protection bound.
Native pending orders require explicit operator review before any rollback.
One backend execution process is required until a durable execution lease exists.

For a stopped-source copy and independent isolated restore, use the offline
[backup verifier](../../scripts/nofx-backup-verify.py) after the fresh
zero-trader, zero-active/paused-backtest, and no-lock checks in the
[NOFX runbook](../guides/nofx-private-images.md#verify-a-stopped-source-backup-and-isolated-restore).
It compares the full `/app/data` tree and modes, checks SQLite integrity and
`DELETE` journal mode, rejects journals and unsafe filesystem entries, and
requires exact restored content. Lock and journal checks reuse the file and
directory inventory to avoid building a second path set. It does not make the copy, prove the live
writer fence, or establish independent retention. Keep the original volume and
backup after verification.

The leaderboard marks failed/timeout/nonfinite account reads unavailable and
uses original allocation for owned returns. Previous whole-account equity curves
are not presented as per-agent history. A missing configuration or rejected
account authentication remains an operational blocker, not a zero-return score.

Signed publication and image rollout are complete; functional acceptance and
live activation remain separate gates. Implementation tests did not start
traders, move funds, or establish a winner. See the dated runtime evidence above.
Build-test coverage includes mocked protocol/ownership, SQLite reservation and
replay, entry-protection recovery, lifecycle shutdown, unavailable-score handling,
bounded competition refresh, and the allocation UI. Full Argo health and
consistent live model completion remain unresolved. Harbor and retained GHCR
images stay private.

An existing credential-log finding remains outside this feature:
`mcp/openai_client.go:SetAPIKey` logs the first and last four characters of
keys longer than eight characters. The earlier model-save patch removed raw
submitted-key logging but did not remove these runtime fragments. Do not copy
raw backend logs into public issues; follow up by removing credential-derived
log fields and add a regression using a synthetic key. No key fragments are
recorded here.

The pinned frontend dependency audit reports 25 existing advisories (2 low,
6 moderate, 16 high, 1 critical). Dependency remediation needs a separate pinned
upgrade with frontend regression checks; this feature changes no dependencies.
