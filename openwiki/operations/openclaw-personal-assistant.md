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
  - id: openwiki-source-00d374aa17b82a33b8b28024
    resource: repo://clusters/homelab/apps/openclaw/runtime-backup.yaml
  - id: openwiki-source-42b83d236bcd155a4e69b831
    resource: repo://clusters/homelab/apps/openclaw/test_matrix.py
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-1c737fbc1fe673a07dcb4b73
    resource: repo://clusters/homelab/platform/storage/openclaw-runtime.yaml
generated: { by: "codex", at: "2027-01-02T05:54:03.567Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-02T05:54:03.567Z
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

Paired Matrix DMs and the Discord owner's direct messages use
`openai/gpt-6-astra` through the embedded OpenClaw runtime. Matrix rejects
groups. Discord matches the single configured owner ID. Project channels,
isolated heartbeats and automations use `openrouter/free` through LiteLLM
with the file-backed caller key and no fallback. Delivery to a DM does not change the job model.
When adding jobs, explicitly select `openrouter/free` and no fallbacks. The
main agent shares one model allowlist across chats and scheduled runs.

Bootstrap enables the OpenAI provider and preserves private OAuth profiles.
The separate Codex plugin stays disabled. To renew the subscription, run
the following from a trusted terminal and complete the device login privately.

~~~sh
kubectl -n ai exec -it deploy/openclaw -c app -- openclaw models auth login --provider openai --device-code
~~~

Leave the default model unchanged. Check a fresh DM and inspect the model
in the next heartbeat and scheduled run. A saved session override can take
precedence over a channel default. Clear it with `/model default` if needed.

Bootstrap installs the Discord plugin at the pinned gateway version. The toolbox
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
`matrix.stinkyboi.com` and redirect signed-out visitors to Pocket ID.
Sign in with the infrastructure administrator account.
Separate browser origins isolate client storage from uploaded media.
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
   Create a non-admin `openclaw-dm` account with a random password and retain
   only its device access token. Write it directly to the shared SecureString
   `/homelab/openclaw/matrix-access-token` without logging the response.
   Refresh `ai/openclaw-matrix` using the [manual sync procedure](../guides/secrets-aws-ssm.md#manual-synchronization)
   and confirm the Secret is current. Deploy the matching Matrix plugin and
   import the device token into bootstrap and the gateway in one rollout.
4. Check `openclaw channels status --probe` and `openclaw matrix verify status`.
   Confirm the projected token identifies the intended bot and device.
   Check that its public keys have reached Synapse, its local SQLite database
   exists and sync continues past the first health check.
   Send an encrypted DM to `@openclaw-dm:matrix.stinkyboi.com`. Check the full
   sender ID with `openclaw pairing list matrix` before running
   `openclaw pairing approve matrix CODE`. Verify a reply, a silent group
   mention and continued Discord operation.

The [bootstrap](../../clusters/homelab/apps/openclaw/assistant/install_sections.py)
uses the device token alone so the Matrix plugin looks up both the user and
device with `whoami` before starting encryption. Setting only `userId` skips
that lookup and can leave the encryption client without a device ID. The
channel requires pairing and separates sessions by sender and channel. It accepts
invites before room classification on the private server. Group turns and
join introductions stay disabled. Only this account opts into a private
homeserver URL over mesh mTLS. To disable it, revoke the device token,
restore the placeholder, refresh the Secret and roll OpenClaw.

When the bot is ready, sign in to Element on the tailnet with Pocket ID.
Start an encrypted one-to-one conversation with `@openclaw-dm:matrix.stinkyboi.com`.
Send a greeting to request pairing. Confirm the Matrix ID and pairing code
with the operator over a trusted channel. Keep recovery keys private.

The Matrix plugin keeps its account database and owner guard together under
`/data/openclaw/matrix` on a [retained local mount](../../clusters/homelab/apps/openclaw/values.yaml).
The NAS maps the private coordinator directory to UID 65534, which prevents
the plugin from opening SQLite. Preserve the entire local directory with
the gateway stopped before replacing the storage node. The two-database
OpenClaw backup does not include the Matrix device. Never remove an owner
guard to force startup. Inspect blocked stores with `openclaw matrix doctor inspect`.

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

## Discord projects and notifications

Use Matrix for private chat. Discord retains project threads and notifications.
The [scheduler](../../clusters/homelab/apps/openclaw/assistant/reconcile.py)
targets the owner's Discord DM. Check actual job status with
`openclaw automations list --all` and preserve paused jobs.

The Matrix bootstrap disables any previous Telegram channel. The Telegram
parameter is retained for recovery without a live secret projection or API
egress. A placeholder Matrix token leaves the new channel inactive.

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
