---
type: runbook
title: "image-rewrite"
description: "image-rewrite in the homelab."
tags: [homelab, operations]
---

# image-rewrite

Admission webhook that maps workload images to reviewed mirror digests.

The [deployment](../../clusters/homelab/platform/image-policy/kustomization.yaml) loads these files through the component.

Image Updater tracks the official Python Alpine digest through Harbor's
`proxy-dockerhub/library/python:alpine` channel. The webhook Pod and Image
Updater use the `harbor-proxy-dockerhub-pull` reader in their respective
namespaces. Keep the Kustomize target aligned with the Deployment repository.
The reviewed workload catalog is independent of the webhook runtime image.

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
