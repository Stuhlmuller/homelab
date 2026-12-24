---
type: runbook
title: "Harbor access through Tailscale"
description: "Harbor access through Tailscale for the homelab."
tags: [homelab, guides]
---

# Harbor access through Tailscale

## Protected catalog check

[Verify Harbor Catalog](../../.github/workflows/harbor-mirror.yml) replaces
the verifier [removed in #2984](https://github.com/Stuhlmuller/homelab/pull/2984).
A push to `main` changing the workflow, [inputs](../../.github/harbor)
or catalog runs repository validation followed by 32 production batches.
There is no scheduled or manual trigger. Keep [mirror activation](harbor-image-mirroring.md#delivery)
on hold until every batch and the final **Full Harbor catalog** job succeed
in one run. Record the revision and run URL privately. A cancellation,
skipped job or earlier run with different inputs cannot qualify a cutover.

Two batches run concurrently. Each reads at most seven catalog entries,
including all platforms for each distinct tag. Budget around 115 GiB of
transfer for the current set. Watch Harbor latency, 5xx responses, node
pressure and ordinary pulls. Cancel on service degradation. No job
publishes images, changes nodes or uploads logs or registry content.

### Updating the catalog

Update the [batch fixtures](../../.github/harbor/batches) with the catalog
in the same PR. Keep a repository and digest pair together with all its
aliases, using the format below. Compare the union of expected paths and
digests with the catalog in both directions. Reject missing, extra,
duplicate or conflicting aliases and any registry other than Harbor.
Test each batch with Skopeo in a separate empty destination. Update the
matrix and receipt counts if coverage changes.

From the checkout root, refresh the input list in byte order and review
the resulting diff. The list binds the catalog, both files for every
batch, the JSON schemas and the CUE distribution checksum.

```sh
export LC_ALL=C
sha256sum clusters/homelab/platform/image-policy/images.json \
  .github/harbor/cue.sha256 .github/harbor/*.schema.json \
  .github/harbor/batches/*/sync.yaml .github/harbor/batches/*/expected.sha256 \
  > .github/harbor/inputs.sha256
sha256sum .github/harbor/inputs.sha256
```

Review that hash in the workflow before updating the complete canonical
workflow digest in [Conftest](../../policy/workflows.rego). Require operator
peer review and both positive and negative tests. Never update a digest
just to silence a failure. Check inputs before joining, before assuming
the read session and again for the final receipt.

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
