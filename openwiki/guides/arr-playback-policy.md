---
type: runbook
title: "QNAP Playback Policy"
description: "QNAP Playback Policy for the homelab."
tags: [homelab, guides]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
sources:
  - id: openwiki-source-c958193eeb53c54a55498c5c
    resource: repo://clusters/homelab/apps/radarr/values.yaml
  - id: openwiki-source-8412fea3ae511bb478ea11c7
    resource: repo://clusters/homelab/apps/sonarr/values.yaml
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
---

# QNAP Playback Policy

Plex on the QNAP TS-451+ has a limited CPU budget for real-time conversion.
Start with the client's decoder support, then check the bitrate. On this
Intel Celeron J1900, a small HEVC file that needs software transcoding can
cost more CPU than a larger H.264 file the client plays directly. The target
is H.264/AVC, SDR, up to 1080p.

## Diagnosing buffering

On October 28, 2026, read-only Plex logs showed a local Roku client rejecting
HEVC Main 10 video. Plex decoded it in software and encoded H.264 with
`libx264`, producing only 0.39–0.57 seconds of video per elapsed second.
Playback repeatedly buffered; audio was copied and no subtitle conversion was
recorded. A previous release was also labeled HEVC with Dolby Vision/HDR,
but its exact playback failure was not present in the retained logs. Do not
attribute that earlier failure specifically to tone mapping without evidence.

At the time of the incident, the Sonarr and Radarr profiles had no codec
custom formats. Resolution-only
profiles admitted both releases. Separately, Sonarr reported a completed
H.264 download as `importPending` because it contained an archive. That is an
extraction/import problem, not evidence of a QNAP decoding limit. There is no
declared media archive extraction service; retain the download and resolve
that separately through a reviewed code path.

Diagnostic hygiene finding: an October 28 agent inspection printed a history
download URL containing a Prowlarr API key. No credential is recorded here.
That key needs coordinated rotation with its Sonarr/Radarr integrations through
a reviewed code path. History and queue responses must be reduced to an
allowlist of safe fields before display; never print download URLs or raw logs.

## Desired Settings

[Sonarr](../../clusters/homelab/apps/sonarr/values.yaml) and
[Radarr](../../clusters/homelab/apps/radarr/values.yaml) share the downloads
claim but mount separate libraries at `/tv` and `/movies`. Check the import
in the correct library before testing playback. Use the same selection
policy in both applications and verify the playback decision in Plex.

- Require an explicit `x264`, `H.264`, or `AVC` release label.
- Reject HEVC/x265, AV1, VP9, HDR/Dolby Vision/HLG, high bit depth, remux,
  raw and disc labels; disable unsupported quality types and resolutions.
- Retain each profile's existing safe qualities and ID. Convert a profile
  with no safe choices, such as Ultra-HD, to a clearly named HD fallback.
- Limit allowed quality definitions to 30 MiB/min through 720p and
  60 MiB/min at 1080p; preferred sizes are at most 20 and 40 MiB/min.
  Preserve stricter existing limits.

Those maximum sizes approximate 4.2 and 8.4 Mbps averaged across the entire
file, including audio. They are conservative selection limits, not measured
hardware maxima or peak bitrate guarantees. Sonarr/Radarr use indexer metadata
and runtime; unknown sizes and Sonarr specials can bypass size checks. The
codec filter trusts release labels and rejects unlabeled releases. Manual
overrides and profiles created after reconciliation can bypass the policy.
Reconcile again after adding profiles. Client quality limits, subtitles,
unexpected codec profiles, and network conditions can still force conversion.

See [QNAP hardware specifications](https://www.qnap.com/en-ph/product/ts-451%2B/specs/hardware),
[Plex NAS compatibility](https://support.plex.tv/articles/201373803-nas-compatibility-list/),
and [Servarr settings](https://wiki.servarr.com/sonarr/settings).

## Apply And Verify

Treat this as an operator policy. The former settings helper is absent from
this checkout. An Argo sync or Pod restart does not establish that the
applications use these settings.

Before changing either application, capture a private snapshot of its
settings and review the proposed differences. Keep API keys inside the
workload. Stop if unrelated custom-format scores could override the codec
constraints. Preserve queued work and existing files. After a reviewed
change, read both profiles back and verify a second comparison shows no
remaining changes.

Then verify a newly imported eligible file on the original client. Plex's
playback dashboard should show direct video playback or stream copy, without
slow software video conversion. Start and seek must work. API convergence
alone does not establish playback acceptance or repair existing incompatible
media. An already queued download retains its earlier selection.

## Rollback

Keep the private snapshot until playback is accepted. Relaxing a size limit
in a policy document cannot restore the previous profile. Use a reviewed
restore of the saved limits, profile scores and managed custom format.
Keep snapshots out of Git and verify both applications after rollback.
A settings snapshot cannot recover media files or databases.
