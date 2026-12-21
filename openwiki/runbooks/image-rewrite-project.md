---
type: runbook
title: "image-rewrite"
description: "image-rewrite in the homelab."
tags: [homelab, operations]
---

# image-rewrite

Admission webhook that maps workload images to reviewed mirror digests.

The [deployment](../../clusters/homelab/platform/image-policy/kustomization.yaml) loads these files through the component.

Image Updater follows the official Python Alpine release digest for the
webhook through Harbor’s public `mirror/library/python` repository. This
keeps proxy credentials out of `kube-system`. The runtime override leaves
the reviewed workload catalog unchanged. Keep the original
`mirror/docker.io/library/python` bootstrap pin until the first eligible
digest is promoted.

The webhook requires TLS 1.2 or newer. It matches the registry name exactly
before adding the default `library/` namespace to Docker Hub images.
After a change, verify both replicas are ready and check a reviewed image
with a server-side dry run in an enrolled namespace.

Keep `kube-system` unlabeled. Only the webhook Pods opt into ambient,
after [CNI qualification](../guides/runtime-isolation.md#qualify-ambient-cni-enrollment).
Port 9443 uses native TLS for the API server and kubelet HTTPS probes.
Confirm both hosts are serving, the webhook CA is unchanged and an
unreviewed image is denied. Use the existing `image-rewrite-canary`
selector with dry runs only. If enrollment fails, remove the Pod label
before reverting policy. Preserve fail-closed admission.
