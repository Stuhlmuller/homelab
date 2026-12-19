---
type: reference
title: "Harbor access through Tailscale"
description: "The protected `harbor-mirror.yml` job verifies the complete fixed image catalog"
tags: ['runbook', 'operations']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Harbor access through Tailscale

The protected `harbor-mirror.yml` job verifies the complete fixed image catalog
through Harbor's private HTTPS hostname. It runs on matching protected-main
pushes and weekly. `harbor-publish.sh mirror --tailscale` reads only from
Harbor and never contacts upstream registries or changes tags. A missing
artifact blocks the receipt until a separately approved Harbor import supplies
it. Verification requires the reviewed catalog digests and tags, TLS and the
registry challenge, and complete authenticated pulls from Harbor.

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
cloud credentials. The workflow then assumes the existing AWS role and reads only the
Harbor mirror pull credential from SSM. It does not receive the mirror publisher
credential.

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

The job confirms the authenticated Tailnet tag, then verifies the Harbor
registry challenge and fixed digest aliases before completing each catalog
batch. The read-only Harbor robot pulls every image and platform. The receipt
job succeeds only if the plan and every sequential batch succeed. The runner
logs out of Tailscale in an `always()` cleanup step. The hosted runner is
otherwise ephemeral.

A protected-main revert stops future verification runs. Repair missing Harbor
artifacts through the separately approved import path, then allow the next
protected-main run or weekly check to establish a new full-catalog receipt.
Do not restore the retired static-key workflow or broaden Tailnet access as a
fallback. A source merge or successful subset check does not establish full
catalog coverage.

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
