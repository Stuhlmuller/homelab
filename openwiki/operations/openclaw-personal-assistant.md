---
type: operation
title: "OpenClaw personal assistant"
description: "OpenClaw GitHub access restrictions, model routing, managed assistant behavior, and remaining deployment acceptance."
tags: ["homelab", "navigation"]
sources:
  - id: openwiki-source-e90925160b708943cde5a306
    resource: repo://clusters/homelab/apps/element/config.json
  - id: openwiki-source-c1eccef28af276eebb868f45
    resource: repo://clusters/homelab/apps/element/httproute.yaml
  - id: openwiki-source-3c49c2387c5deab8c57b31e0
    resource: repo://clusters/homelab/apps/matrix/homeserver.yaml
  - id: openwiki-source-c01be7e69e99e96ed1fafa3b
    resource: repo://clusters/homelab/apps/matrix/local-storage.yaml
  - id: openwiki-source-9eff23b3a602607cdbb5983b
    resource: repo://clusters/homelab/apps/openclaw/assistant/AGENTS.md
  - id: openwiki-source-1a1a01e3db3c30a111cb3145
    resource: repo://clusters/homelab/apps/openclaw/assistant/config.json
  - id: openwiki-source-03ad1e3f6fb22120d1534153
    resource: repo://clusters/homelab/apps/openclaw/assistant/gh
  - id: openwiki-source-c57b21a36000ab1c2d16e210
    resource: repo://clusters/homelab/apps/openclaw/assistant/install_sections.py
  - id: openwiki-source-50def51fecdf76d86f12acdd
    resource: repo://clusters/homelab/apps/openclaw/assistant/reconcile.py
  - id: openwiki-source-d21a9fd52b87951b7c672cd8
    resource: repo://clusters/homelab/apps/openclaw/assistant/SOUL.md
  - id: openwiki-source-d5a10a017808218071de7577
    resource: repo://clusters/homelab/apps/openclaw/externalsecret.yaml
  - id: openwiki-source-df94d6406e64c190589692a0
    resource: repo://clusters/homelab/apps/openclaw/networkpolicy.yaml
  - id: openwiki-source-00d374aa17b82a33b8b28024
    resource: repo://clusters/homelab/apps/openclaw/runtime-backup.yaml
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-896d2475329ed85d0665ae55
    resource: repo://IaC/homelab/us-west-2/shared/terragrunt.stack.hcl
generated: { by: "codex", at: "2026-12-29T02:03:52.727Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-29T02:03:52.727Z
---

# OpenClaw personal assistant

The [personal assistant](../../clusters/homelab/apps/openclaw/values.yaml)
requests one replica and its [runtime backup](../../clusters/homelab/apps/openclaw/runtime-backup.yaml)
runs daily. The diagnostic results below describe earlier runs. Verify
the running revision before using them to assess a resumed instance.

Source: [archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw/README.md) and `assistant/`.

The GitHub App credential path was [retired in #1881](https://github.com/Stuhlmuller/homelab/pull/1881).
Verify the Pod and ExternalSecret omit the App IDs and key. The
[managed wrapper](../../clusters/homelab/apps/openclaw/assistant/gh)
must reject authenticated commands before requesting a token. A public
`git ls-remote` can succeed anonymously. Keep the wrapper on PATH and
follow the [credential restrictions](../../clusters/homelab/apps/openclaw/assistant/AGENTS.md#tools).
Do not restore the retired credentials to make a health check pass.

After a cold start, verify both containers stay Ready and the private
`/readyz` route returns HTTP 200 with `ready: true`. The root page can
respond while the gateway is still starting. Check for restarts and
repeat the readiness check after session migration.

Current model routing: interactive turns, heartbeat, and managed jobs use
`openrouter/free` through LiteLLM with no fallback. The managed provider targets
`http://litellm.ai.svc.cluster.local:4000/v1` and authenticates with the dedicated
file-backed caller key; LiteLLM owns upstream OpenRouter authentication.
Bootstrap replaces provider/model maps and disables OpenAI/Codex plugins and
their active auth references. Private historical credentials and backups remain
intact, but do not provide an active subscription recovery route. Bootstrap
installs the Discord plugin at the pinned gateway version. The toolbox
checks the path-list digest, copies signed packages from the
[NORA cache](harbor-oci.md) and creates the profile offline. The verified
profile excludes the Codex CLI and code-mode host. If installation fails,
check the cache and signatures before restarting the workload.

September 7 owner request expands Claw from homelab operations to a natural
Discord assistant, Google Calendar, and computer shopping on Facebook Marketplace.
Managed instructions define private task/deal tracking, Calendar readback and
conflict checks, bounded seller outreach once a search brief exists, and explicit
authorization for purchases, firm offers, and appointments. Homelab repairs retain
the existing PR/CI/GitOps path. No broad live-cluster access is introduced.

The pinned toolbox adds gogcli 0.11.0 and enables only its bundled skill;
existing identity, memory, credentials, and unrelated settings are preserved.
The existing morning briefing includes connected personal sources without adding
another recurring job. Private calendar details and shopping location stay out of git.

Read-only live evidence: OpenClaw 2/2 Ready with zero restarts, Discord enabled;
no gog/Chromium executable or configured browser profiles. Google was selected
by the owner. Account OAuth, persistent file-backed credential setup, private
browser deployment/login, and hardware/budget/pickup criteria remain blockers.
Instructions are not proof of integrations or successful actions. The README
records acceptance and rollback; complete those before claiming live capability.

See [Workload Inventory](../workloads/inventory.md) and [OpenClaw Runtime State](openclaw-runtime-state.md).

September 21 execution-timeout repair: read-only logs showed an interactive
Discord turn stopped exactly 600 seconds after startup with `codex app-server
execution budget timed out`; the live default was 600 seconds. The installed
2026.9.2 deadline handler counts elapsed time even while tools make progress.
The managed default is now 3600 seconds. Heartbeats remain at 600 seconds and
the three managed jobs retain 240/180/600 seconds. The upstream deadline code
with a fake clock reproduced the exact error for an 11-minute turn under the
old limit and allowed it under the new limit, while retaining the one-hour
cutoff. The assistant CI check covers installation and background overrides;
the full static gate and pinned Helm/Kustomize rendering passed locally.
Live rollout and owner-task completion remain acceptance gates; rollback uses
the previous default and bundle digest through GitOps.

Separate finding from the same read-only logs: memory indexing repeatedly
reports the configured OpenAI embedding provider unavailable and refuses an
FTS-only fallback to protect its existing vector index. This is not the Codex
execution-deadline error. Follow up by inspecting the file-backed embedding
credential/provider contract before changing indexing settings; preserve the
existing index. Source: OpenClaw app logs, September 20-21, 2026 UTC.

September 11 integration retains the newer heartbeat rule: check each optional
status, task, and daily-note path before reading; preserve real read failures.
The rollout digest includes that rule and the current runtime-storage bundle.

September 12 UTC hardening acceptance: all init containers exited zero; the
Pod reached 2/2 Ready, proxy HTTP returned 200, and the Discord connection and
read-only credential probe passed. Gateway and proxy reported UID/GID 1000,
zero effective capabilities, `NoNewPrivs: 1`, and seccomp filtering.

The cold rollout took about 21 minutes: toolbox installation took 8m22s and
bootstrap 10m02s. Argo terminated the sync operation after 15 minutes, then
reported Synced/Healthy when startup completed. Retain both observations when
assessing rollout success. This extends the existing
[Measured startup cost](openclaw-bootstrap-batching.md#measured-startup-cost); profile or batch
configuration writes through reviewed code, preserve backup and runtime gates,
and evaluate declared rollout budgets against the measured startup bound.

## Matrix direct messages

Open [Element Web](https://element.stinkyboi.com) on the tailnet. Its
[client settings](../../clusters/homelab/apps/element/config.json) select
[Synapse](../../clusters/homelab/apps/matrix/homeserver.yaml) at
`matrix.stinkyboi.com`. Use Pocket ID with the infrastructure administrator
account. Separate browser origins isolate client storage from uploaded media.
The server disables federation, password login, guest access and open signup.
Keep the server name stable because it is part of every user ID.

1. Verify both Argo applications, image digests, certificates and private
   routes. Check `/_matrix/client/versions` and verify
   `/_matrix/client/v3/login` offers SSO without a password flow. Expect
   `/_synapse/admin/v1/register` to be unreachable through the Gateway.
2. Follow [Pocket ID registration](../runbooks/pocket-id.md#client-registration)
   with `python3 scripts/pocket-id-clients.py --app matrix`. Keep membership
   restricted and close the temporary registration window even on failure.
3. Use the [Synapse registration API](https://element-hq.github.io/synapse/latest/admin_api/register_api.html)
   over loopback inside the server Pod with the generated registration key.
   Create a non-admin `openclaw` account with a random password and retain
   only its device access token. Write it directly to the shared SecureString
   `/homelab/openclaw/matrix-access-token` without logging the response.
   Refresh `ai/openclaw-matrix` using the [manual sync procedure](../guides/secrets-aws-ssm.md#manual-synchronization)
   and roll the gateway after confirming the Secret is current.
4. Check `openclaw channels status --probe` and `openclaw matrix verify status`.
   Send an encrypted DM to `@openclaw:matrix.stinkyboi.com`. Check the full
   sender ID with `openclaw pairing list matrix` before running
   `openclaw pairing approve matrix CODE`. Verify a reply, a silent group
   mention and continued Discord and Telegram operation.

The [bootstrap](../../clusters/homelab/apps/openclaw/assistant/install_sections.py)
enables pairing and separates sessions by sender and channel. It accepts
invites before room classification on the private server. Group turns and
join introductions stay disabled. Only this account opts into a private
homeserver URL over mesh mTLS. To disable it, revoke the device token,
restore the placeholder, refresh the Secret and roll OpenClaw.

The [retained local volume](../../clusters/homelab/apps/matrix/local-storage.yaml)
is tied to zimaboard-1. Its declared capacity does not impose a disk quota.
Monitor free space. Before node replacement or a schema upgrade, stop Synapse
through GitOps and take an encrypted off-node copy of the entire data directory,
including SQLite journals, media, signing key and registration key. Restore
the matching image and directory with owner 10001 before starting one replica.
There is no scheduled Matrix backup. Preserve the OIDC credential separately,
along with client recovery keys and OpenClaw device state. Element Web is
stateless. Roll back the routes and client registration before retiring the
server and retain its volume.

## Telegram direct messages and Discord notifications

Use Telegram for private chat and Discord for project threads and notifications.
The [bootstrap](../../clusters/homelab/apps/openclaw/assistant/install_sections.py)
requires pairing, disables Telegram groups and separates direct sessions by
channel and sender. Discord retains its owner and project rules. The
[scheduler](../../clusters/homelab/apps/openclaw/assistant/reconcile.py)
still targets the owner's Discord DM. Check actual job status with
`openclaw automations list --all` and preserve paused jobs.

1. Save the dedicated BotFather token in the [shared stack](../../IaC/homelab/us-west-2/shared/terragrunt.stack.hcl)
   us-west-2 SecureString
   `/homelab/openclaw/telegram-bot-token`. Keep the value out of Git and logs.
   An absent or placeholder token leaves Telegram inactive.
2. Follow [manual synchronization](../guides/secrets-aws-ssm.md#manual-synchronization)
   for the separate `ai/openclaw-telegram` ExternalSecret. Verify a fresh sync
   before restarting the gateway. Both bootstrap and the gateway use an optional
   `envFrom` reference to this single-key Secret at startup.
3. Check `openclaw channels status --probe` in the app container. The bot uses
   outbound HTTPS to `api.telegram.org`. No inbound webhook is required.
4. DM the bot and verify the owner's request with `openclaw pairing list telegram`.
   Approve only the matching code with `openclaw pairing approve telegram CODE`.
   Verify a private reply and check Discord independently.

To disable Telegram, restore the placeholder, refresh the secret and restart
the gateway. Revoke the token with BotFather if it was compromised.

## Recover a misplaced workspace section

Keep each managed block in its own file. The
[installer](../../clusters/homelab/apps/openclaw/assistant/install_sections.py#L25-L33)
rejects duplicate markers. It checks all three files before writing any
[workspace updates](../../clusters/homelab/apps/openclaw/assistant/install_sections.py#L93-L108).

If bootstrap reports `ambiguous managed section`, keep the gateway stopped.
Check marker counts in the configured workspace without logging its contents.
OpenClaw migrates legacy `TOOLS.md` content into `AGENTS.md`. Keep tool
guidance in the managed Tools section there. Recreating the old file can
duplicate the markers on the next startup. The per-file budget is 24,000
characters. Check the complete file, including local notes, against it.

1. Compare both legacy blocks with the exact previous bundle. Stop on
   mismatches, symlinks, an existing `TOOLS.md` or a concurrent writer.
2. Save a private, byte-verified copy outside the workspace. Atomically
   replace the two known blocks with the combined managed block at the
   original agreement position. Preserve all surrounding bytes.
3. Verify one matching block per managed file and repeat installation to
   check idempotence. Check both containers and the private `/readyz`
   response before accepting recovery.
