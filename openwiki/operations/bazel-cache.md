---
type: reference
title: "Homelab Bazel remote cache"
description: "The Bazel cache is available to local operators using the Nix wrapper."
tags: ['operations', 'runbook']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Homelab Bazel remote cache

The Bazel cache is available to local operators using the Nix wrapper.
GitHub Actions runs [offline validation](ci-cd.md) directly.

Run the offline checks from the root of the Git checkout.

```sh
nix run .#bazel-offline
```

The pinned Bazel command runs the offline fixture suite, manifest policy,
n8n recovery fixtures, OpenWiki setup, and XERJ autoindex. A single target can
be selected with `--target`. Each action includes the exact corresponding
Nix derivation and signature policy in its inputs. On a Bazel miss, Nix
can substitute a signed output or run the original check in the Nix sandbox.
The signature test builds its own small fixture so it can verify trusted,
unknown-key, and unsigned imports on a fresh runner after a Bazel cache hit.

Publish from an x86-64 Linux Nix environment using an AWS session allowed
to decrypt `/homelab/public-tunnel/bazel-cache-writer-password`.

```sh
nix develop --command nix run .#bazel-offline -- --publish
```

Publication verifies that an independent read-only Bazel run hits the cache.
The credential helper sends the password only to
`https://bazel-cache.stinkyboi.com`. Reading is anonymous. Writing requires
authentication. The offline suites have no deployment credentials. Keep private or untracked inputs out of
published test runs. Successful test actions retain only Bazel's test results
and logs from the wrapper.

The tracked source tree and Nix platform participate in the Nix derivation.
An unchanged tree can reuse a result across machines. A changed PR merge tree
or a different platform can miss. The offline and manifest checks still read
the full tracked tree, so changes to unrelated tracked files can invalidate
those results. Live plans and network checks continue to run separately.

## Deployment and verification

1. Publish the pinned image with the protected **Mirror Kubernetes Images To
   Harbor** workflow, using `image_scope=bazel-cache` and current main.
2. After the workload merges, run the protected **Terragrunt Apply** workflow
   with `argocd_app=public-tunnel` and the exact current main SHA. Verify that
   its cache backend is Ready and the new Secret accepts the existing writer.
3. Confirm the Cloudflare record still points to the existing tunnel. Verify
   that both connector ConfigMaps send Bazel traffic to
   `bazel-cache.public-tunnel.svc.cluster.local:8080` before their replicas overlap.
4. Confirm a public GET on a missing CAS object returns 404 and an anonymous
   PUT to a valid digest path returns 401. An authorized publisher can then
   run a test and an independent cache reader can run the same target from
   the same tree. A remote cache hit in the second Bazel invocation confirms
   reuse.

The workload only accepts traffic from the Cloudflare Tunnel pods. The tunnel
publishes the Bazel `/ac/<digest>` and `/cas/<digest>` paths. Cache entries
are evicted when the 2 GiB cache fills and can disappear on Pod replacement.
They can be recreated by a later trusted test run.

To revoke a writer, rotate the generated credential through the protected
SSM apply, trigger External Secrets refresh with the declared annotation,
and roll out the cache Pod. If cached results may have been compromised, also
replace the Pod so it starts with an empty cache. Removing the Cloudflare
route disconnects the public hostname from the cache.
