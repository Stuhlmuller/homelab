---
type: runbook
title: "Homelab Bazel remote cache"
description: "Homelab Bazel remote cache for the homelab."
tags: [homelab, guides]
---

# Homelab Bazel remote cache

The cache endpoint is `https://bazel-cache.stinkyboi.com`. Reads are anonymous.
Writes require the credential managed at
`/homelab/public-tunnel/bazel-cache-writer-password`.

The [cache manifests](../../clusters/homelab/apps/public-tunnel/bazel-cache/resources.yaml)
declare the workload. Verify the backend is Ready and the Cloudflare connector
routes to `bazel-cache.public-tunnel.svc.cluster.local:8080`. A public GET on a
missing CAS object should return 404. An anonymous PUT to a valid digest path
should return 401.

The workload only accepts traffic from the Cloudflare Tunnel pods. The tunnel
publishes the Bazel `/ac/<digest>` and `/cas/<digest>` paths. Cache entries
are evicted when the 2 GiB cache fills and can disappear on Pod replacement.
They can be recreated by a later trusted test run.

To revoke a writer, rotate the generated credential through the protected
SSM apply, trigger External Secrets refresh with the declared annotation,
and roll out the cache Pod. If cached results may have been compromised, also
replace the Pod so it starts with an empty cache. Removing the Cloudflare
route disconnects the public hostname from the cache.
