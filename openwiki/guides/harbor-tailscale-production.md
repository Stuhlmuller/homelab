---
type: runbook
title: "Harbor access through Tailscale"
description: "Harbor access through Tailscale for the homelab."
tags: [homelab, guides]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T11:07:41.164Z
sources:
  - id: openwiki-source-3eda5d2b85501c78fc0ba02d
    resource: repo://flake.nix
generated: { by: "codex", at: "2026-12-26T11:07:41.164Z" }
---

# Harbor access through Tailscale

The production verifier was [removed in #2984](https://github.com/Stuhlmuller/homelab/pull/2984).
There is no scheduled receipt. Keep [mirror activation](harbor-image-mirroring.md#delivery)
on hold until the replacement verifies the entire reviewed catalog in
`homelab-production`. The identity and cleanup rules below describe the
requirements for that replacement.

## Identity and access

The workflow is restricted to `Stuhlmuller/homelab` on `main` and the
`homelab-production` environment. It verifies the event and publication inputs
before joining Tailscale or loading AWS credentials. The pinned Tailscale GitHub
Action uses the environment secret `TS_OIDC_CLIENT_ID`, GitHub's OIDC apply
audience, and `tag:homelab-ci-apply`. The [pinned action](https://github.com/tailscale/github-action/blob/d1b6cd204f8dceda5b3eaad7f1f767be390056cd/src/main.ts#L875)
enables subnet routes during enrollment. Passing a second route flag breaks
the join. Keep DNS off during enrollment, then immediately use `tailscale set`
to disable subnet routes and enable tailnet DNS. Check the effective settings,
absence of an exit node, Tailnet Lock status and assigned tag before loading
cloud credentials. Assume the existing AWS role and read only the Harbor
mirror pull credential from SSM. Exclude the publisher credential.

The `apply` tag retains the existing broad ACL grants and Kubernetes
cluster-admin binding. This job has no kubeconfig and makes no Kubernetes API
calls, but the network identity can reach the same tagged destinations as other
apply jobs. Do not treat the Harbor command's read-only behavior as a narrower
Tailnet grant. The Tailscale provider module remains the owner of policy and CI
identity configuration.

The workflow no longer consumes `TAILSCALE_AUTH_KEY`. The provider-owned
production auth-key resource is retained in state; retire it only through its
own reviewed state and credential change. The OIDC client ID is shared by
production Tailscale Action jobs, so do not remove the environment secret to
stop Harbor alone.

## Verification and recovery

Confirm the authenticated tailnet tag and require the strict HTTPS registry
challenge before using the pull robot. Keep the runner ephemeral and log
out of Tailscale in an `always()` cleanup step. Repair missing content
through the approved import path. Never broaden access or fetch upstream
as a fallback.

### Local OCI verification

When the operator machine lacks a Skopeo trust policy, leave its trust
settings intact. Use `regctl` from the development shell to check the
[reviewed catalog](../../clusters/homelab/platform/image-policy/images.json)
on the LAN. Use a private temporary `REGCTL_CONFIG`, an empty
`DOCKER_CONFIG` and only the mirror project's pull robot. Pass the password
to `regctl registry login` on standard input. Never log credentials.

For each source, set `repo` to its registry and repository without a tag,
`sha` to the reviewed SHA-256 hex and `layout` to a new empty absolute
directory. Check the digest tag and any source tag against that same SHA.
Reject conflicting aliases before starting. Run in a shell with
`set -euo pipefail`.

```sh
image="harbor.stinkyboi.com/mirror/$repo"
for alias in "$sha" "${source_tag:-}"; do
  [ -n "$alias" ] || continue
  test "$(regctl manifest head --require-digest \
    --format '{{.GetDescriptor.Digest}}' "$image:$alias")" = "sha256:$sha"
done
regctl image copy --force-recursive "$image@sha256:$sha" "ocidir://$layout:verified"
test "$(regctl manifest get --format raw-body "ocidir://$layout:verified" \
  | shasum -a 256 | cut -d' ' -f1)" = "$sha"
```

The OCI layout can also contain referrer indexes. Select the unique
`verified` tag instead of assuming the first descriptor is the image.
Follow every platform manifest, configuration and layer from that root.
Check each blob's byte length and SHA-256 against its parent descriptor.
Fail on a missing or mismatched blob. Keep results private and remove
temporary credentials and downloads after verification. A local pass does
not authorize node mirror activation.

### Local batch rehearsal

Use a new private directory and an isolated, short-lived pull auth file.
Derive both inputs from the same [reviewed catalog](../../clusters/homelab/platform/image-policy/images.json).
In the [Skopeo sync YAML](https://github.com/containers/skopeo/blob/main/docs/skopeo-sync.1.md),
use only `harbor.stinkyboi.com`. Under `images`, prefix each source repository
with `mirror/`. List its source tag when present and the digest hex as a
second tag. Never use an empty tag list. Deduplicate identical aliases
and reject conflicting digests.

For each alias, put the catalog SHA-256 hex, two spaces and the literal
path `images/harbor.stinkyboi.com/mirror/REPOSITORY:TAG/manifest.json`
in `expected.sha256`. Check full alias coverage against the catalog before
running. Never derive the expected checksums from downloaded content.

```sh
skopeo sync --src yaml --dest dir --src-authfile "$AUTHFILE" \
  --all --preserve-digests --scoped sync.yaml images
sha256sum --check --strict --quiet expected.sha256
```

Require both commands to succeed. Use a separate destination for
`--dry-run`, which can create directories and prevent the real copy.
Remove the temporary auth file and downloads after testing.

On December 24 the dry run covered 223 entries and 408 distinct aliases
in 32 batches. The live sample verified both aliases of an index with ten
child manifests, including attestations, configs and layers. Wrong digests,
missing aliases and malformed checksum lines failed. A sample or dry run
cannot establish full coverage. Require every protected batch to pass.

## Existing verification/access limits

The saved image-updater packet records a Kubernetes read to
`10.1.0.199:6443` rejected with network-sandbox operation-not-permitted. The saved
record does not establish an immutable firewall policy or preserve an approval
review rejection; do not reinterpret it as either. No retry through another
endpoint, proxy, SSH or Talos route is authorized by this source change.

No QNAP backup share was mounted on the operator Mac at inspection. Saved
October 25 initial-backup and isolated-restore receipts are historical;
October 26-27 nightly backups failed. Current source offers no independent
Mastodon backup-receipt workflow. Fresh verification comes from executable
backup/restore checks and their Job status, rather than a document-derived
operator attestation. Do not mount a new share or route the
denied Kubernetes read through another service to manufacture acceptance.
