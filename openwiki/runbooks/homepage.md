---
type: runbook
title: "Homepage"
description: "Homepage in the homelab."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-28T04:54:57.657Z
sources:
  - id: openwiki-source-36968472a326337231cf4dee
    resource: repo://clusters/homelab/apps/homepage/catalog.cjs
  - id: openwiki-source-08e59d799094912597124a47
    resource: repo://clusters/homelab/apps/homepage/gateway.cjs
  - id: openwiki-source-ca4271752d0cae359d7ce8c7
    resource: repo://clusters/homelab/apps/homepage/templates/deployment.yaml
generated: { by: "codex", at: "2026-12-28T04:54:57.657Z" }
---

# Homepage

Homepage serves the homelab dashboard at `https://compass.stinkyboi.com`.
The private Istio route and Service keep the Compass hostname. The gateway
listens on port 3000 and proxies only approved routes to Homepage on loopback
port 3001. It verifies Pocket ID sign-in with the generated Compass credential.
A restart invalidates its five-minute sessions. Sign out at `/logout`.

Compare the initial page, `/api/services` and status dots with the
[role policy](../../clusters/homelab/apps/homepage/access.json).
Admin sees every discovered service. Other groups combine allowed origins.
A missing group must never produce a catalog. Test anonymous rejection,
a hidden status request and fresh sessions for each role after image changes.
Run `node --test clusters/homelab/apps/homepage/catalog.test.cjs` before rollout.
If the page format changes, hold the update and restore the last working
filtered image. Keep the unfiltered backend on loopback.

Homepage lists opt-in Kubernetes Ingresses and HTTPRoutes using its projected service account.
Add `gethomepage.dev/enabled: "true"` to a Kubernetes Ingress you want to
discover. Use Homepage annotations for its display name, group and icon. Only
grant annotation write access to people trusted to configure Homepage widgets.

The existing Istio and Traefik file-provider apps are listed in
`config/services.yaml`. These links have no controller-managed Kubernetes
Ingress. Label any deliberately paused workload whose link is retained for
recovery, and remove cards when their routes are retired.

The Compass Application tracks this directory. After editing the catalog,
render the Helm chart with a verified `image.ref` and check the Deployment
config checksum. Without a digest the chart renders only supporting resources.
Follow the [updater runbook](../guides/argocd-image-updater.md#compass-runtime-updates)
for initial deployment and rollback. Revert the reviewed Git change to restore the previous catalog.

Compass runs as `homepage`. The chart renders a closed Kubernetes
NetworkPolicy and the [Cilium policy](../../clusters/homelab/apps/homepage/cilium-networkpolicy.yaml) even before
Image Updater supplies the first digest. The Deployment starts only after
that handoff. Verify Cilium policy reconciliation before syncing the chart.

Cilium selects the app, instance, namespace and service account. Ingress
allows Traefik and the Istio ingress gateway on HBONE TCP 15008, plus
ambient kubelet probes on TCP 3000. Istio requires strict mTLS and permits
only the two gateway principals on the inner TCP port 3000. Egress allows
CoreDNS on UDP and TCP 53 and the Kubernetes API on TCP 6443 after Service
translation. The Homepage service account also reaches the Pocket ID gateway over HBONE. Check the API identity on the control plane and workers.
During Cilium audit, check the verdicts separately from Istio denials.

After sync, verify that the Ready Homepage Pod mounts the new ConfigMap and the
Service has a ready endpoint. Open the dashboard through the existing hostname
and confirm the changed cards and the established Argo CD and Grafana links.

During a December 21, 2026 move, the container took 31 seconds to become
Ready and the one-second liveness probe timed out during startup. The
startup probe allows about a minute after container start. Image pulls
take additional time. After a move check the Ready transition, restart
count and Service endpoint before accepting the replacement.

Verify HTTP 200 on the private Compass health route. From an unauthorized
ambient workload, request `http://compass.monitoring.svc.cluster.local:8080/`
with the normal Compass Host header. Require a matching rejection in the
destination ztunnel access log. A TCP reset can occur before HTTP. A client
timeout or an application error alone cannot prove policy enforcement.
After Cilium activation, also match a denied direct connection on TCP 3000
to a Cilium drop and repeat the authorized route, probe, DNS and discovery
checks. Revert the policy change through Git if required traffic fails.
