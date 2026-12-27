---
type: runbook
title: "Argo CD Bootstrap Runbook"
description: "Argo CD Bootstrap Runbook for the homelab."
tags: [homelab, guides]
---

# Argo CD Bootstrap Runbook

The [Terragrunt stack](../../IaC/homelab/us-west-2/bootstrap/terragrunt.stack.hcl)
installs Argo CD and its CRDs, then registers the `homelab` and
`homelab-workloads` AppProjects and the `argocd-self-management`
Application through the `argocd-root-registration` Helm release. Argo CD
uses an internal ClusterIP service.

## Plan and apply

Use reviewed `main` and authenticate to Kubernetes and the S3/KMS state
backend. From the repository root, generate the unit and inspect the plan.

```sh
terragrunt --working-dir IaC hcl fmt --check
cd IaC/homelab/us-west-2/bootstrap
terragrunt stack generate
cd argocd
terragrunt init
terragrunt plan
```

The plan should preserve the existing Argo CD backend and
`helm_release.this` address. The registration release runs after the
controller release and adopts existing root resources in place. Those
resources have Helm's keep annotation so they survive registration release
deletion.

## Controller mesh access

The chart enrolls ApplicationSet and notifications through their Pod labels.
Both watch the Kubernetes API. Neither accepts inbound calls under the current
configuration. The self-management Application enforces strict mTLS and denies
inbound requests to these two controllers. Keep the namespace unlabeled so
login, Redis and rendering can be qualified separately.

After a bootstrap update, verify both Deployments are available, each Pod has
`ambient.istio.io/redirection=enabled`, and the `image-updater-canary`
ApplicationSet reports `ResourcesUpToDate=True`. Check controller logs for API
watch failures. Before enabling an ApplicationSet webhook, qualify its caller
and port in both Cilium and Istio. Roll back the two chart labels through the
bootstrap stack if the watches fail.

The chart also enrolls both application controller replicas. Before rolling
out this Pod label on a new cluster, sync both Prometheus and Argo CD
self-management. Cilium must allow the [mesh tunnel](https://istio.io/latest/docs/ambient/usage/networkpolicy/)
on TCP 15008 in both directions of the scrape policy. Namespace STRICT and
the controller's Istio policy admit only the Prometheus identity on TCP 8082.
Prometheus reaches both controllers through the tunnel. Preserve the kubelet
readiness probe. Verify fresh successful scrapes from both replicas.
Check that a normal refresh advances the reconciliation timestamp and that
the controller can still render applications and use Redis. If either fails,
restore the scoped direct scrape grants on both ends before reverting the
controller Pod label through the bootstrap stack.

The API server uses the same chart label. Before rolling it out, check the
Traefik and Prometheus tunnel grants for ambient server Pods. Istio limits
Traefik to TCP 8080 and Prometheus to TCP 8083. Restore the direct grants
on both ends before reverting the label. Test the original HTTPS login
redirect, full health endpoint and fresh metrics after every transition.

Sync self-management, Prometheus, Traefik and the Envoy Gateway policies
before enrolling Dex and the repository server. Check Dex discovery and
signing keys through the original HTTPS host, a fresh Git render and a
Harbor chart render. Confirm the tunnel identifies each caller. The API
server alone may call Dex. Only the API server and application controllers
may call the renderer. Prometheus has a separate metrics grant.

Enroll Redis last, once all three client identities use the mesh. Verify
the API server, repository server and both controller replicas reach the
Redis authentication challenge without credentials. The notifications
controller must receive no response. Check the tunnel byte counters and
identities because a local TCP handshake can succeed before authorization.
Verify fresh renders and full API health. Restore scoped direct grants at
both ends before rolling back the corresponding chart labels.

After validating the plan, run `terragrunt apply` in the generated unit
from the reviewed workstation checkout to install both releases. See the
[Terragrunt workflow](ci-cd.md) for the CI path.

## Verify

```sh
kubectl -n argocd get pods
kubectl -n argocd get svc argocd-application-controller-metrics \
  argocd-repo-server-metrics argocd-server-metrics
kubectl -n argocd get appprojects.argoproj.io homelab homelab-workloads
kubectl -n argocd describe applications.argoproj.io argocd-self-management
```

Expect ready Pods, all three metrics Services, and a synced, healthy
self-management Application pointing to
[`clusters/homelab/argocd/self-management`](../../clusters/homelab/argocd/self-management/application.yaml).
The default AppProject should have no source repositories or destinations.
Argo CD reconciles the self-management path with automated prune and
self-heal.

The self-management source owns namespace STRICT and the empty inbound
mesh allowlist. Keep ambient enrollment on individual pod templates.
Qualify each controller's clients and grants before enrolling it through
the owning chart. Verify the Argo health route and Image Updater checks
after reconciliation. Preserve the Helm-managed `argocd-cmd-params-cm`
and its prune protection.

## Dex SSO

Register `homelab-argocd` with `python3 scripts/pocket-id-clients.py --app argocd`
during the [Pocket ID registration window](../runbooks/pocket-id.md#client-registration).
Wait for the [generated Secret](../../clusters/homelab/argocd/self-management/pocket-id.yaml)
and issuer gateway grants before applying the control plane. Dex uses S256
and maps `client_groups` to groups. Only `infrastructure-admins` can sign in
through this client and receive Argo CD admin access. Verify a fresh passkey
login, the group in User Info and admin permissions before retiring Entra or
local login. To roll back, restore the prior Dex and RBAC configuration before
revoking the client. Deleting the Secret requires coordinated client rotation.

The fallback Dex connector uses the Microsoft Entra issuer and Argo CD URL
declared in the [unit](../../IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl).
Register `https://argocd.stinkyboi.com/api/dex/callback` in Entra. Use
`openid`, `profile`, and `email` scopes and emit group membership through the
`groups` claim. The connector allows Entra to omit `email_verified` and uses
the issuer, callback, client credentials, and Argo CD RBAC.

External Secrets Operator must be running with access to the `aws-ssm`
ClusterSecretStore. The self-management Application creates the
`argocd-oidc-sso` ExternalSecret, which maps these Parameter Store entries.

| Parameter | Secret key |
| --- | --- |
| `/homelab/argocd/oidc/issuer` | `issuer` |
| `/homelab/argocd/oidc/client-id` | `clientID` |
| `/homelab/argocd/oidc/client-secret` | `clientSecret` |

Store the client secret as a SecureString. The SSM issuer is a compatibility
copy, while Dex startup uses the issuer in the unit. Keep the generated Secret
labeled `app.kubernetes.io/part-of: argocd` so Argo CD can resolve its keys.

```sh
kubectl describe clustersecretstore aws-ssm
kubectl -n argocd describe externalsecret argocd-oidc-sso
```

Both resources should report Ready. If the store is unready, check whether the
shared external-secrets AWS SSM auth stack created its credentials Secret.
The ExternalSecret uses `refreshPolicy: OnChange`. After an SSM-only update,
reconcile a reviewed ExternalSecret metadata or spec change to refresh it.

## Recovery

For routine drift, validate the source on `main` and let Argo CD reconcile.
During authorized manual recovery, account for Git reconciliation. Capture
lasting fixes in the owning source and verify sync after recovery.

- If registration fails because CRDs are missing, inspect the `argocd` Helm
  release and Pods. Repair the controller install before retrying.
- If the Application cannot sync, inspect its source path and revision. Fix
  them in the repository, then reconcile.
- If Dex login fails, check ExternalSecret readiness, the Secret label, Entra
  app registration, RBAC, and `kubectl -n argocd logs deploy/argocd-dex-server`.
  Keep assertion, token, and Secret values out of logs you share.
- For a partial install or rollback, inspect both releases and apply the
  corrected or reverted reviewed source through the same stack. Review any
  conflict with an existing manual install before applying.

Recovery depends on the remote state backup, repository source, and external
secret material. The stack provisions no workload persistent volumes.
