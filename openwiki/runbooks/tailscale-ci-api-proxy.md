---
type: runbook
title: "Dedicated CI Kubernetes API proxy"
description: "Dedicated CI Kubernetes API proxy in the homelab."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-28T06:09:22.704Z
sources:
  - id: openwiki-source-b74a1ab4f8e83a962ec73666
    resource: repo://clusters/homelab/apps/tailscale/ci-api-proxy/templates/proxy.yaml
  - id: openwiki-source-e6a3da90d05ad30c4b4381c9
    resource: repo://clusters/homelab/apps/tailscale/ci-api-proxy/values.schema.json
  - id: openwiki-source-3d0b00f463c6d1bcd66eee8a
    resource: repo://IaC/homelab/us-west-2/apps/tailscale-ci-api-proxy/stack.hcl
---

# Dedicated CI Kubernetes API proxy

This standalone chart owns native `ProxyClass/homelab-ci-api` and
`ProxyGroup/homelab-ci-api`. It is absent from the active Tailscale Application
and Kustomization, and `enabled: false` renders no resources. The separate
Application uses runtime parameters for activation and the image digest.
[CI runner checks and rollback](../guides/ci-cd.md#dedicated-ci-api-proxygroup)
cover the client route.

The group uses `type: kube-apiserver`, explicit `mode: auth`, one replica
and hostname `homelab-ci-api`. Its devices use only `tag:homelab-ci-api`, replacing
the generic tag default. The service identity is exactly `svc:homelab-ci-api`.
This one-replica profile does not establish high availability or failover.
The class selects the existing `batch-memory=6gi-plus` pool without pinning a
node. Its container requests 100m CPU/128Mi and limits 500m CPU/384Mi.

## Native support and image contract

The reviewed operator source is
[Tailscale commit bd219a18](https://github.com/tailscale/tailscale/tree/bd219a1824803eebe7d61aa7454d94c684f2d22d),
matching the version declared in the current Tailscale stack. Its
[ProxyGroup API](https://github.com/tailscale/tailscale/blob/bd219a1824803eebe7d61aa7454d94c684f2d22d/k8s-operator/apis/v1alpha1/types_proxygroup.go)
supports authenticated Kubernetes API groups, explicit replicas/tags and service
hostname. Tags cannot be changed after device creation. Its
[ProxyClass API](https://github.com/tailscale/tailscale/blob/bd219a1824803eebe7d61aa7454d94c684f2d22d/k8s-operator/apis/v1alpha1/types_proxyclass.go#L398-L414)
supports a `k8s-proxy` image override and resource reservations. Generic
`tailscale/tailscale` is not the API-proxy image. The pinned
[group validation](https://github.com/tailscale/tailscale/blob/bd219a1824803eebe7d61aa7454d94c684f2d22d/cmd/k8s-operator/proxygroup.go#L268-L318)
rejects that wrong image family and init-container overrides for this type;
image syntax alone does not establish binary provenance.

When enabled, `image.digest` accepts an independently admitted SHA-256 digest
or the Image Updater reference for the same Harbor repository and `v1.106.6`.
Keep the selector and both chart validators aligned with the operator release.
Verify the proxy binary revision and Harbor scan before manual sync.
The chart strips only that exact prefix, validates 64 lowercase hexadecimal
digits after `sha256:` and constructs only
`harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-proxy@<digest>`. It stores no
runtime digest and cannot override the repository. Supply the
independently verified digest through reviewed runtime values for offline
rendering; do not use the shared operator/tailscale image digest.

The native Pod field `imagePullSecrets` references only
`harbor-proxy-dockerhub-pull`. The pinned
[Pod overlay](https://github.com/tailscale/tailscale/blob/bd219a1824803eebe7d61aa7454d94c684f2d22d/cmd/k8s-operator/sts.go#L1152-L1205)
applies this reference and the image/resources to the generated StatefulSet.
This chart creates no Secret, pull grant or auth
material. Its namespace-scoped pull reference is prepared separately and must
exist in the operator's `tailscale` namespace before any future group creation.

## Offline validation

Use `helm template` to check the chart offline. The private runtime values must
explicitly enable the chart and contain the admitted digest. Missing, malformed
or wrong-type values fail before resources are emitted. Tests use only authored
synthetic checksums and make no pulls, controller calls or network requests.
Existing signer/operator sources are rendered separately to check isolation.

## Activation and recovery checks

- Deliver and verify the protected tailnet policy first: the operator owns
  the dedicated tag, service approval targets exactly `svc:homelab-ci-api`, and
  only the approved plan/apply identities receive TCP 443 access to that service.
  Require an unused service name or ownership by the exact native group UID;
  do not force adoption of another resource's service.
  Test negative identities, direct device/tag paths for this dedicated group,
  UDP and other ports. A source
  policy test is not live evaluator acceptance. Do not enroll with fallback tags.
- Deliver the separate AppProject admission change, reviewed image provenance,
  Harbor pull reference and capacity reservation. This chart changes none of
  those dependencies. Verify the exact runtime image can be pulled on eligible
  nodes without changing the operator's image/defaults.
- After separate protected activation, require current-generation
  `ProxyClassReady`, `ProxyGroupReady`, `KubeAPIServerProxyValid` and
  `KubeAPIServerProxyConfigured` conditions. Require `ProxyGroupAvailable`
  true. The pinned [operator](https://github.com/tailscale/tailscale/blob/bd219a18/cmd/k8s-operator/proxygroup.go#L540)
  omits its observed generation, so verify the current StatefulSet generation
  and revision independently. Check
  generated StatefulSet imageID, pull reference, selector, resource requests,
  exactly one Ready replica, dedicated device tag and native service ownership.
  Verify the status URL instead of constructing a guessed endpoint.
- Keep the current operator proxy and CI route available. Exercise approved
  read-only plan/apply authorization and rejection paths through the new auth
  proxy before any separately reviewed client/transport change. Do not enable
  `noauth`, widen Kubernetes impersonation permissions or bypass protected checks.

Before activation, rollback is removal of this unused chart. After activation,
restore/verify the original client route before withdrawing only the dedicated
ProxyGroup through reviewed GitOps; allow native finalizer cleanup. Keep the
operator, Connector, signer and their credentials/policies intact. Do not force
finalizers, reuse enrolled devices under another tag or delete shared Secrets.
