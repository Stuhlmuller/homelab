---
type: architecture
title: "AI observability"
description: "LiteLLM caller routing, OpenRouter credentials, Langfuse attribution, and per-caller telemetry acceptance gates."
tags: ["homelab", "navigation"]
sources:
  - id: openwiki-source-869eecdfa0764960d85fe017
    resource: repo://clusters/homelab/apps/n8n/values.yaml
  - id: openwiki-source-cce2f8f33e3b3639655d2b33
    resource: repo://clusters/homelab/apps/openclaw/assistant/bootstrap.py
  - id: openwiki-source-16c66cdb690dec6706cb1de1
    resource: repo://scripts/ci/n8n-runtime-check.py
generated: { by: "codex", at: "2026-10-29T05:33:11.026Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-29T05:33:11.026Z
---

# AI observability

Langfuse is the operator UI for prompts, outputs, errors and token usage.
LiteLLM is the in-cluster inference gateway. It authenticates named callers
with dedicated keys scoped to `openrouter/free` and emits trusted application
attribution to Langfuse. Gateway administrators can also use the Bedrock
chat routes below. LiteLLM signs those requests with a mounted AWS
credentials profile. The initial OpenRouter credential came from
`/homelab/litellm/openai-api-key`. The active credential is now held in the
native database.

[Cilium rules](../../clusters/homelab/apps/langfuse/cilium-networkpolicy.yaml)
limit web and store ingress to named clients over HBONE. The
[Istio policies](../../clusters/homelab/apps/langfuse/authorizationpolicy.yaml)
require mTLS and authorize the inner port for each server. Store egress is
closed. Web and worker still need S3 access for raw events. Verify fresh
ingestion separately from UI health after a change.

The gateway rejects request-supplied callback, tracing and credential overrides
before LiteLLM parses them. Langfuse credentials are file-mounted, never passed
by callers. See the [gateway contract](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md).

## Bedrock chat

| LiteLLM model | Amazon Bedrock model or US inference profile |
| --- | --- |
| `bedrock/claude-sonnet-4-5` | `us.anthropic.claude-sonnet-4-5-20250929-v1:0` |
| `bedrock/nova-lite` | `us.amazon.nova-lite-v1:0` |
| `bedrock/gpt-6.2-sol` | `us.openai.gpt-6.2-sol` |
| `bedrock/deepseek-v3.2` | `deepseek.v3.2` |

Use `/v1/chat/completions` with an authenticated gateway administrator.
All routes use Converse through `us-west-2`. US inference profiles process
requests within the US. DeepSeek V3.2 runs directly in Oregon.
The gateway enforces the administrator requirement even if a virtual key
has a broad model allowlist.

The [operator runbook](../../docs/operator-infrastructure.md#litellm-bedrock)
covers provisioning. Check the `ai/litellm-bedrock` ExternalSecret Ready
condition before testing the routes. Missing Bedrock credentials leave
OpenRouter available. After credential rotation and ExternalSecret refresh,
roll the gateway through GitOps to clear its cached AWS credentials.

## Gateway capacity and protected rollout check

The staged LiteLLM values reserve 1 GiB and constrain the gateway to Acer,
following memory pressure during overlapping unreserved Pods on the smallest
worker. RollingUpdate and native PostgreSQL remain unchanged. The protected
capacity check requires fresh requested and actual memory evidence for sustainable
surge capacity; the first replacement fitting does not prove future rollouts.
The November 2 snapshot was short by at least 241.3 MiB of reservations for
two reserved gateway Pods. This is not a failure-capacity acceptance receipt.
See the [capacity preflight and recovery separation](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md#gateway-memory-reservation-and-executable-rollout-gate).
Coordinate PR #1656's separate PostgreSQL/Cordium capacity assumptions. Existing
worker recovery and #775/#793/#785 remain separate, open gates. Budget the
full inventory of unsuspended Acer-eligible CronJobs, including unpinned
backups: currently 960 MiB conservatively when all are absent, counting each
active owned Job only once. Reduce that budget only with verified duration and
overlap evidence. The hourly Renovate Job's 512 MiB completion produced a
transient gap, not permanent capacity; its budget alone is insufficient.
Fresh observed Dispatcharr Celery
usage exceeds PR #1656's proposed lower request, invalidating that old saving.
Incomplete startup/recovery evidence and telemetry gaps keep smaller reduction
candidates unverified; do not change reservations from an instantaneous sample.

## Caller inventory

### AgentBox operator pilot

[OpenCode](../../clusters/homelab/apps/agentbox-foundation/acer/opencode.json)
uses only `litellm/openrouter/free` through the dedicated chat proxy.
The [gateway hook](../../projects/litellm-gateway/app_identity.py)
requires the native key alias and user ID to match `agentbox`. There is no
startup key import for this caller. Confirm a real streaming generation
using the [operator procedure](../../docs/agentbox-pilot.md#opencode-through-litellm).

### Native key ownership and October 2026 rollout

LiteLLM uses dedicated PostgreSQL for native caller authorization and encrypted
provider credentials. Separate durable import markers preserve UI revocations
across restarts. Model routing stays in
Git. Preserve the entire database and matching secrets during
[recovery](../../docs/secrets-aws-ssm.md#litellm-native-key-and-provider-recovery).
The [native-key rollout record](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md#october-10-2026-native-key-rollout)
records the original inference restrictions, UI visibility and revocation checks.

October 10 security gate: the pinned LiteLLM 1.80.8 is within the affected
range (`<1.84.0`) of
[GHSA-4xpc-pv4p-pm3w](https://github.com/BerriAI/litellm/security/advisories/GHSA-4xpc-pv4p-pm3w).
A crafted Host header can make native authentication evaluate a different
route from FastAPI. The prepared ASGI guard now rejects malformed and duplicate
Host headers before native authentication on all HTTP routes. The regression
pins the live image's FastAPI 0.120.1 and Starlette 0.49.1, reproduces an
unauthenticated management-route bypass without admission, and rejects it with
admission. Local auth and attribution tests pass; the mitigation is not yet
deployed or verified through the live internal service. The local environment
previously resolved a newer Starlette with a fixed parser, hiding this exposure.
Keep the guard until a reviewed image upgrade establishes the upstream fix.
The separately inspected
[salt-key advisory](https://github.com/BerriAI/litellm/security/advisories/GHSA-7hp6-4w63-5g45)
does not include 1.80.8 in its affected ranges.

The synthetic streaming failure fixture also exposed native Router logs
echoing a synthetic provider credential embedded in upstream error text.
Langfuse redaction does not protect native stdout. No production credential
was used in this fixture. Add and test credential redaction for native error
logs, and inspect client error responses, before claiming end-to-end secret
redaction.

On October 10, PR #1230's SSM credentials and PostgreSQL were provisioned;
the app role passed local-socket `SELECT 1` and remained a nonsuperuser.
An outage of `zimaboard-1` removed Istio's admission endpoint. Argo exhausted
its retries and the database AuthorizationPolicy remained absent, even after
the worker and `istiod` recovered. Both database access policies now precede
PostgreSQL in sync wave `-1`, so future initial deployments stop at admission
failure before starting the database. This correction requires protected merge
and automatic reconciliation; no live policy bypass or node changes were made.
Keep native authentication, UI listing and revocation marked unverified until
the separate key migration and its live acceptance finish.

Pre-cutover inspection found zero public tables in the live `litellm` database
and confirmed its owner is not a superuser. A private off-NAS custom-format
`pg_dump` was captured and its archive table of contents verified before any
native schema migration. This is a readable logical backup, not a completed
restore drill. The local PostgreSQL fixture passed the pinned native migrations,
concurrent atomic import, collision rollback and preservation of revocations.

PR #1238 merged as `cecd243f`; Argo observed that revision and its operation
succeeded. The database AuthorizationPolicy is now present at wave `-1` with
the exact LiteLLM principal and port 5432. PostgreSQL remains Ready. Argo still
reports its StatefulSet OutOfSync although `kubectl diff` is empty; inspect
Argo's normalized comparison before declaring full convergence. No PVC was
replaced and no live force-sync was used.

Follow-up read-only inspection found no diff through the controller's native
`argocd app diff --core`. A Kubernetes server-side dry run using field manager
`argocd-controller` also found no change after including Argo's generated
tracking annotation. PostgreSQL's current/update revisions match, its replica
is Ready, and both database ExternalSecrets are Ready. Argo's OutOfSync status
remains unexplained; no ignore rule, force-sync or live repair was introduced.

Before native credential import, the `litellm-app-keys` revision `v2`
refreshed the mounted OpenRouter credential after protected SSM injection. In
the current gateway, SSM refreshes the bootstrap slot. After the provider
import marker exists, rotate the active credential in LiteLLM and verify a
gateway generation and its Langfuse trace. Follow the
[OpenRouter credential procedure](../../docs/secrets-aws-ssm.md#ai-gateway-contract).

| Caller | Gateway identity | State |
| --- | --- | --- |
| OpenClaw | `/homelab/openclaw/litellm-app-token` | Routed to `openrouter/free`; Codex subscription runtime removed. |
| Multica | `/homelab/multica/litellm-token` | OpenCode uses the internal gateway; Codex runtime removed. |
| NOFX | `/homelab/nofx/litellm-token` | Backend uses the internal gateway through a file-backed route and dedicated read-only token mount; its pinned image includes patch `0013`. |
| kagent | `/homelab/kagent/litellm-token` | The private assistant calls `openrouter/free` with its own inference-only key. |
| n8n | `/homelab/n8n/litellm-token` | Secret-backed OpenAI credential override targets LiteLLM. One-time workflow conversion overlays have been removed. The gateway key never enters workflow JSON. |

The [assistant](../../clusters/homelab/apps/kagent/agent.yaml) uses the
controller's Go runtime version through the Harbor mirror. Soft preferences
favor larger nodes and keep a rolling replacement off the old Pod's node
when capacity permits. Check the generated Deployment's image, placement
and agent card after reconciliation. Revert the Agent change through Git
if the replacement cannot become Ready.

The [Kagent alert adapter](../../docs/kagent.md#argo-cd-health-alert-triage)
uses the same inference-only route. It stages synthetic Argo CD health
notifications with only fixed health and lifecycle values in model input.

AFFiNE has no active AI workload. Cordium
may host user workloads and remains outside this cluster-owned routing contract.

## Current rollout dependency

### December 2, 2026 — Kagent inference awaits LiteLLM rollout capacity

At 08:48 UTC, Alertmanager accepted a two-minute synthetic health alert on
the staged route from [#2171](https://github.com/Stuhlmuller/homelab/pull/2171).
The adapter recorded 21 failed deliveries and the serving gateway recorded
21 HTTP 401 responses on the chat endpoint. The alert expired without a
successful firing or resolution receipt.

Both ExternalSecrets reported Ready and referenced the same dedicated SSM
parameter. Kagent reads `kagent-litellm/token`. The
[gateway startup hook](../../projects/litellm-gateway/gateway.py) invokes
the [native key importer](../../projects/litellm-gateway/native_keys.py)
during application startup. The serving gateway still ran identity revision
12. Kubernetes reported insufficient memory for revision 13 on its only
eligible node, `acer`.

At observation, the node had 15,626,920 KiB allocatable and 15,070 MiB in
requests. The 1 GiB replacement needed another 833.34 MiB of schedulable
memory while the existing replica served traffic. The
[rollout capacity check](../../scripts/ci/litellm-release-check.py) also
accounts for scheduled jobs and physical headroom. Reclaim sufficient capacity
through a reviewed placement or hardware change, retain the serving replica
throughout the rollout, and verify revision 13 becomes Ready. Repeat the
[synthetic firing and resolution test](../../docs/kagent.md#argo-cd-health-alert-triage)
before enabling production alert routing.

### October 10, 2026: Langfuse queue recovery pending

Read-only follow-up found `langfuse-valkey` in CrashLoopBackOff and its worker
restarting. Valkey 8.0.11 loaded its base RDB, then rejected
`appendonly.aof.4.incr.aof` as malformed. The PVC `langfuse-valkey-data` is
retained; no files were removed or repaired. Trace acceptance is blocked even
though the web Pod is Ready. Queue repair requires a private backup and reviewed
repository-owned recovery path; truncation can discard queued events after the
corruption point. Obtain approval for that risk before any repair, then require
stable Valkey/worker readiness and a fresh correlated generation per caller.
The [copy-only inspection helper](../../scripts/langfuse-valkey-recovery.py)
preserves a verified original and repairs only a private candidate. Its safety
tests include a synthetic corrupt tail checked with native Valkey 8.0.11.
The authorized capture stage stops web/worker/Valkey through GitOps and mounts
the queue read-only in a credential-free inspector. The helper verifies all
writers exited before capture to private off-NAS storage. No live replacement
path is activated; see the [recovery runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#valkey-offline-capture-and-candidate-inspection).

[PR #1240](https://github.com/Stuhlmuller/homelab/pull/1240) merged as verified
`fe1838c49eaa11897f5d7f375eae94ba439e3f4f`. Argo observed that revision and
finished Synced/Healthy; all three writer Pods exited, the read-only inspector
became Ready, and PostgreSQL/ClickHouse remained Ready. Full static validation,
26,152 rendered policy checks and all required CI gates passed.
The private off-NAS archive passed SHA-256 verification. Native Valkey 8.0.11
validated the repaired candidate: only `appendonly.aof.4.incr.aof` changed,
from 10,328,329 to 9,987,809 bytes, discarding 340,520 bytes. Original source
and backup hashes stayed unchanged. This measures bytes, not lost events, and
does not prove runtime loading or fresh ingestion. Langfuse remained
intentionally offline pending approved replacement and a repository-owned
restart. LiteLLM native/UI-visible key migration has since completed; live
trace acceptance remains pending.

Subsequent October 10 approval explicitly permits the 340,520-byte truncation
and restart while retaining the off-NAS original. The prepared promotion path
keeps all writers stopped, changes only the inspector's PVC mount to writable,
verifies archive/original/candidate integrity and exact live hashes, and stages
then atomically replaces only the approved incremental AOF. The approved
candidate was promoted and exact live hashes verified. A reviewed GitOps change
removed the inspector first, with writers still stopped. Argo observed merged
`836e7f0f`, pruned the inspector and reported Synced/Healthy; no Pod mounted
its PVC. This separate reviewed revision restores writers. Runtime loading
and fresh ingestion remain unverified until live checks pass.
LiteLLM's later native-key rollout is now recorded in its
[owning runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md#october-10-2026-native-key-rollout).

Native-key cutover inspection confirmed all four mounted caller credentials
already use the `sk-` format required by pinned LiteLLM 1.80.8. Its
`GenerateKeyRequest.key` accepts an existing value, so import need not rotate
clients. Its custom-auth branch returns before database key verification;
adding database rows alone would not enforce UI revocation. The new
`scripts/ci/litellm-native-auth-test.py` exercises the actual pinned native
authentication dependency with an in-memory store: existing keys authenticate;
blocked/deleted keys, disallowed models and management routes are denied.
Allowed routes must include both versioned and unversioned paths. This does
not test a live database, UI mutation or cache invalidation. Database connection,
one-time import and removal of the custom-auth bypass remain required before
claiming migration; retain pre-auth telemetry admission and provider controls.

An earlier ClickHouse logging change exposed a sync-wave dependency: its
generated ConfigMap followed the Deployment, so Argo waited for a Pod that
could not mount its configuration. [PR #1167](https://github.com/Stuhlmuller/homelab/pull/1167)
fixed the ordering. That logging override has since been removed; keep future
generated configuration ahead of its consumers. An existing sync can hold an
older revision until the declared 900-second controller timeout releases it.
See [GitOps Flow](gitops-flow.md) and Argo CD's
[timeout handling](https://github.com/argoproj/argo-cd/blob/v3.4.2/controller/appcontroller.go#L1454-L1465).

## Acceptance

### Follow-up verification, October 6, 2026 PDT

Live OpenClaw configuration now contains only the provider targeting
`http://litellm.ai.svc.cluster.local:4000/v1`, default `openrouter/free`, no
fallbacks or active auth profiles, and disabled OpenAI/Codex plugins. OpenClaw,
LiteLLM, Multica, n8n, NOFX and Langfuse Applications report Synced/Healthy.
These checks establish configuration and readiness, not inference acceptance.

The isolated installed n8n `LmChatOpenAi` node completed a fresh request without
executing downstream workflow actions. Langfuse generation `a82fef8bb18694a3`,
trace `0640a8d5deac6725d1b702d25cc9c151`, matched marker
`homelab-n8n-native-node-20261006`, identity `n8n`, output, and 244 tokens
(43 input, 201 output). OpenRouter resolved the free alias to
`nvidia/nemotron-3-super-120b-a12b:free`. Its timestamp is October 7 UTC;
the first immediate query was empty and the subsequent query found the event.
This closes native-node inference and tracing acceptance, not a full workflow
execution.

A fresh real OpenClaw agent turn returned `4` through `openrouter/free` without
fallback. Langfuse generation `4fe660e4218bbdd7`, trace
`6e7258a4f9893cce75ea36773559f639`, matched marker
`homelab-openclaw-generation-20261006`, identity `openclaw`, output and 42041
tokens (42039 input, 2 output). Generation typing is fixed, but its observation
model field is empty; inspect the streaming exporter before claiming complete
model visibility. A real SDK-span regression reproduced the cause: 47 tool
schemas exceed the default 128-attribute limit and evict the early model
attribute. The prepared callback revision 8 retains model identity after native
metadata expansion; it still needs protected delivery and live verification.
PR #1216 merged as `f7ddf33e76452716c24192175145f21ede2ee2f0`; GitOps
deployed callback revision 8. A fresh real OpenClaw turn produced generation
`67b9bc7760a75b0d`, trace `d1cadeb7dba7972fa54363db0fd53bbf`, with model
`openrouter/free`, authenticated identity `openclaw`, matching marker
`homelab-openclaw-revision8-20261006`, output, and 43007 tokens (42980 input,
27 output). The native agent confirmed no fallback. This verifies the model
retention correction live. NOFX's gateway-only image rollout remains unverified.

A fresh installed Multica OpenCode run also succeeded on revision 8. Generation
`054b15591f8c0ac1`, trace `3ad6047c4bb253380f478cda968dc0d1`, matched its
synthetic marker, identity `multica`, model `openrouter/free`, input/output and
7882 tokens. A second attributed generation used 833 tokens. Live config
enabled only `litellm`, with both model slots pointing to `litellm/openrouter/free`
and the API key referencing the mounted file. This remains installed-client
acceptance, not a backend-dispatched task.

Configuration is not acceptance. For each active caller, verify a real request
creates one Langfuse generation with its gateway app identity, `openrouter/free`,
input/output and provider token usage. Verify error traces do not expose bearer
credentials. A healthy Deployment, Argo sync or synthetic gateway test is not
enough.

On 2026-10-06 UTC, protected workflow run `37408906677` wrote SSM version 3;
the temporary GitHub credential was removed. PR #1199 deployed revision `v2`,
and LiteLLM became Synced/Healthy. A bounded HTTP smoke from the OpenClaw pod
using its dedicated key returned text through `openrouter/free` (HTTP 200).
Langfuse generation `a6a4ff345e23339a`, trace
`142c5a894eca6a1199b2e41f395356ba`, matched the synthetic input and output,
identity `openclaw`, and 155 tokens. The resolved provider model was
`inclusionai/ling-3.0-flash-sante:free`. This verifies the gateway credential
path, not a full OpenClaw agent turn or acceptance of the other callers.
This deployment uses Langfuse v4 events-only mode: use
`/api/public/v2/observations` with field groups `core,basic,model,usage,io`;
legacy traces/observations endpoints return 404. Ingestion was delayed.

Further verification on the same date: the deployed Multica OpenCode client
returned text through `litellm/openrouter/free`; generation `8bd8445cfd4767b4`
matched the test marker, identity `multica`, input/output and 7592 tokens.
This exercises the installed agent client, not Multica backend task dispatch.
A real OpenClaw gateway agent turn returned text with `openrouter/free`, no
tool calls, and 49720 tokens. Observation `2e79c0fc1c0a30df` in trace
`03b7bd8d4b6aeeefd2e70edc16c088af` matched its marker, input/output, identity
and usage, but Langfuse classified it as `SPAN`, not `GENERATION`. Inspect
streaming observation typing before claiming generation-level acceptance.
The n8n read-only CLI export hung and was terminated. A subsequent read-only
database inventory of all ten workflows confirmed the active model node uses
`openrouter/free` and `litellm-managed`. It also found two inactive workflows
still configured with `gpt-5.5` and AWS Bedrock Claude 3 Sonnet, respectively.
A newer read-only PostgreSQL inventory on 2026-10-24 found all three exact
target nodes using `openrouter/free` and `litellm-managed`; the same one active
and two inactive flags remain. The Deployment has no workflow rewrite init
container. The excluded one-time AI and GitHub Trigger conversion overlays
have been removed, so GitOps syncs do not edit workflow data. The
[runtime check](../../scripts/ci/n8n-runtime-check.py) preserves startup and
LiteLLM authorization coverage. Future conversions must use a fresh workflow
inventory and the [paired recovery procedure](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/n8n/README.md#inactive-paired-backup-maintenance-fence).
The active error workflow includes HTTP actions and Discord
notifications; do not trigger it wholesale for an inference smoke check.
Bounded native-node acceptance and NOFX inference acceptance remain outstanding.

The isolated installed n8n model node failed with a connection error on
2026-10-06; a direct authenticated model-discovery request from the same pod
also ended with a socket close. Both namespaces use ambient mesh, and the
live LiteLLM AuthorizationPolicy omitted n8n's confirmed service account.
The prepared fix admits only `cluster.local/ns/automation/sa/n8n` on port 4000;
the n8n regression now checks that route. Re-test native-node inference and
Langfuse attribution after GitOps deployment; no workflow actions were run.

Gateway checks on 2026-10-06 confirmed five distinct, nonempty internal keys,
all different from the upstream credential. Each lists only `openrouter/free`;
missing/invalid keys return 401. All four app keys reject administration (403),
nonfree model requests (400), and caller-supplied provider credentials (400).
Multica's Ready gateway ExternalSecret still reports Argo drift; declare its
three remote-reference defaults explicitly, matching the converged LiteLLM
contract. This does not rotate its key or change its `OnChange` policy.

### NOFX credential contract mismatch

Read-only SQLite inspection found one enabled model (`openrouter/free`), six
disabled provider defaults, and zero running traders. The deployed source
archive still contains patch `0013`'s `addLiteLLMProviderAPIKey`: both chat paths
add the original provider credential as body `api_key`. LiteLLM's current
admission rejects caller-supplied provider credentials. Prepared patch `0020`
removes this forwarding and the old provider-key prerequisite in the shared
NOFX client; routed calls authenticate only with the dedicated mounted gateway
token. Synthetic tests cover both chat paths, absent provider credentials,
token rotation and concurrent calls. Publish/verify a new private
image through the declared build workflow before changing its deployment.
Do not weaken the gateway guard or start trading to test the repair.

Publication run [37568856616](https://github.com/Stuhlmuller/homelab/actions/runs/37568856616)
successfully built, published, signed and verified both private images from
`a4d5dc78247ddf3e5a6a540c38f7de019c8ed225`. The prepared deployment references
come directly from its digest artifact. Live rollout and native NOFX inference
acceptance remain pending; recheck stopped traders and simulations before merge.

PR [#1221](https://github.com/Stuhlmuller/homelab/pull/1221) merged as
`a6b2ee45deb04846dba4eeb66d896b5cbcf58427` on October 7 at 04:16 UTC.
All exact-head checks passed; the verified signed squash commit has the tested
tree. Immediately before merge, both required ExternalSecrets were Ready,
running traders and running/paused backtests each counted zero, and the lock
lookup succeeded with no results.

At 04:20 UTC, rollout was blocked by infrastructure: `zimaboard-2` reported
`Ready=Unknown` with `node.kubernetes.io/unreachable` taints. The unready
`argocd-application-controller-0` on that node was marked for eviction.
NOFX still reported the preceding revision `018218b0` and old image pair;
its Healthy status was not evidence of the new deployment. No manual restart,
force-sync, pod deletion or node mutation was performed. After node/controller
recovery, verify Argo observes the merged revision, both published digests run,
and traders remain stopped. Native NOFX inference and its Langfuse generation
also remain pending an authenticated NOFX browser session; do not bypass login
or activate trading for acceptance.

The subsequent October 7 UTC check found the node Ready and NOFX
Synced/Healthy at `2d8af0b36f04a032a27b98be106563c4d87701b6`, a descendant
of the rollout merge, with its Argo operation Succeeded. Both running containers
used the published backend `e42a347e...` and frontend `75e81702...` digests.
The served source includes patch `0020` and no longer contains
`addLiteLLMProviderAPIKey`. Fresh database checks again found zero running
traders and running/paused backtests; the lock lookup succeeded with no results.
This closes deployment verification, not inference acceptance. The browser
remained at Octelium login; an authenticated NOFX session is still needed for
the native nontrading AI test and matching Langfuse generation.

### Earlier retirement gap: retained OpenClaw configuration

The pre-migration inspection found an enabled `codex` plugin, the OpenAI provider
pointing at the ChatGPT Codex backend, subscription auth-profile references,
and `openai/gpt-5.5` / `openai/gpt-6-astra` model and allowlist entries.
The default used LiteLLM, but full subscription retirement was not established.
The former bootstrap merged providers/models and appended to existing
allowlists, so omitting old entries from the managed patch did not remove them.
Current `assistant/bootstrap.py` replaces provider/model maps, restricts each
configured agent to the gateway model, disables OpenAI/Codex plugins, and removes
subscription auth-profile references. Original config and private credential
files are retained, not revoked or erased. Offline regression covers legacy
defaults, non-main overrides, unrelated settings and idempotence. The October 6
follow-up above records deployed configuration and a real agent turn. Inspect
session overrides and actual-agent traces before making broader routing claims.
The offline CLI displays 16 old Codex model/runtime associations among 37
stored sessions, but these are not proof of current routing overrides. Native
read-only store projection found no explicit model/provider/runtime overrides;
the running gateway resolved all 29 visible sessions (including two archived)
to `openrouter/free` and native `openclaw`, with none active or runtime-locked.
Do not rewrite historical usage to look migrated. Both focused OpenClaw checks
and the full static gate passed for the prepared config migration.

### Earlier prepared tracing correction

The exporter now declares chat completions as `generation`, including streamed
responses, and sends `x-langfuse-ingestion-version=4`. The
[current OTEL contract](https://langfuse.com/integrations/native/opentelemetry)
documents that explicit observation types win and that omitting this header can
delay v4 visibility by up to ten minutes. At that checkpoint, these changes
awaited deployment and a new streamed agent trace; the earlier observations
were not relabeled. See the dated follow-up above for subsequent acceptance.

### Operational finding: Langfuse worker instability

The same read-only check found 67 worker restarts and a non-retryable
ClickHouse `system.query_log` read error (3400 bytes read, 3456 expected),
reported by `v4-legacy-api-usage-job`. Ingestion eventually completed, so this
does not establish the cause of its delay. Diagnose the worker termination and
ClickHouse part integrity before proposing repository-owned recovery; do not
delete data or restart workloads manually. No repair was performed.

### LiteLLM rollout capacity check

The protected PR plan runs
[`litellm-release-check.py`](../../scripts/ci/litellm-release-check.py) for gateway
runtime or check changes. It requires fresh target health, complete Pod/Job/CronJob
inventories and scheduler room for the serving Pod's actual effective request
plus the new Pod's 1 GiB request and all eligible recurring reservations.
RollingUpdate keeps the old revision's resources: the first unreserved-to-1-GiB
transition needs 1 GiB; future 1-GiB-to-1-GiB rollouts need 2 GiB. Existing active
Job requests are counted once; terminating Pods, init sidecars and overhead
retain their cost. Unknown scheduling, resize or parallel recurring behavior
fails closed. The protected plan reads fresh Node and Pod samples from the
[Kubernetes Metrics API](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/).
It subtracts the Node working set from allocatable memory and requires room
for the full 2 GiB gateway envelope and remaining recurring reservations.
The serving Pod sample must match its current name and namespace, postdate
its creation, and fit within 1 GiB. This sampled margin is not a hard memory
bound. A denied or stale metrics read fails `Terragrunt Gate`; private
metrics stay out of CI logs.
It does not prove N-1 capacity, recover a worker or activate an extra approval
step.
