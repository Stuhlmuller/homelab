---
type: pattern
title: "New Application Pattern"
description: "New workload registration, shared Application defaults, secret and storage contracts, explicit ingress, and readiness requirements."
tags: ["pattern", "argocd", "workload"]
---

# New Application Pattern

Use this checklist before adding a new runtime application.

## Read First

- [GitOps Flow](../architecture/gitops-flow.md)
- [Storage And State](../architecture/storage-and-state.md)
- [Secrets And Identity](../architecture/secrets-and-identity.md)
- [Workload Inventory](../workloads/inventory.md)
- `openwiki/guides/argocd-app-onboarding.md`
- `openwiki/guides/networking-tailnet-ingress.md` when adding ingress
- `openwiki/guides/storage-nfs.md` when adding persistent state
- `openwiki/guides/secrets-aws-ssm.md` when adding runtime secrets

## Implementation Shape

1. Add app desired state under `clusters/homelab/apps/<app>`.
2. Register the Application in `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` using the shared
   `IaC/terragrunt-catalog/units/live/argocd-app` template. Create
   `IaC/homelab/us-west-2/apps/<app>/stack.hcl`, load `IaC/stack-defaults.hcl`, and set
   `inputs.defaults = local.shared.argocd_defaults`; specify only
   `metadata`/`spec` exceptions. The unit directory supplies the name, namespace, and ordinary
   repository source path. Follow the compact example in
   `openwiki/guides/argocd-app-onboarding.md`; never copy generated HCL.
3. Use `main` as the target revision for Git-backed sources unless a temporary
   branch is explicitly documented.
4. Add Terragrunt dependencies for registration ordering as sibling app names
   in the app file's `inputs.dependencies`.
5. Add runtime readiness notes for dependencies that must be synced and healthy.
6. Keep non-secret desired-state inputs in committed files.
7. Use ExternalSecret and SSM parameter references for secret material.
8. Document persistent storage, backup, and restore behavior before considering
   the app production-ready.

## Image pulls and updates

Use the [image automation defaults](../guides/image-automation.md#workload-images)
as part of app registration. Check the rendered Pod templates, including
chart-injected helpers, init containers, hooks and scheduled jobs. For each
image, identify the Harbor repository, bootstrap digest, pull credential
when needed, and update owner. Add Image Updater enrollment to the app's
Terragrunt stack in the same change.

## Ingress Rule

Traefik is deprecated for new routes. For each user-facing HTTP app, use
[a dedicated Tailscale machine and Kubernetes Gateway API](../runbooks/tailnet-ingress.md#gateway-api-migration)
for private HTTPS. Document who can use the app and verify access from a
connected client before publishing the hostname through tailnet split DNS.
Keep internal services cluster-only. Review public callbacks separately under
the [tailnet ingress runbook](../guides/networking-tailnet-ingress.md).

## Knowledge-Base Update

Update [Workload Inventory](../workloads/inventory.md) and any affected architecture or runbook note in
the same change.

## Verify both ends of each connection

Match DNS client identities in `clusters/homelab/platform/dns/networkpolicy.yaml`
and Kubernetes API clients in
`clusters/homelab/platform/cilium/workload-policy/control-plane-host-ingress.yaml`
with the workload egress rules. Check namespace, service account, workload labels
and port. DevLake's initial driver download stalled because CoreDNS denied its
identity even though client egress allowed DNS. Verify resolution from the
workload and its actual API operation after reconciliation. A server dry run
validates resource shape only.

## Sign-in defaults

Use the [compatibility matrices](../runbooks/pocket-id.md#application-rollout)
before publication. Leave applications already open to their intended
tailnet audience free of new login prompts. For apps with an existing
login, use Pocket ID to replace that sign-in for assigned local users.
Prefer a dedicated native OIDC client with exact HTTPS
callbacks, assignment to an app-specific group and a stable subject binding.
Preserve local recovery and machine authentication. Keep a new browser route
private and closed until its authorization boundary is tested. For an app
without OIDC, use an Envoy policy only if it replaces an existing login.
Only accept identity headers from an authenticated gateway that removes
client-supplied values and replaces them from verified claims. If the app
cannot trust those headers, retain its native login. Split callbacks and
machine endpoints by explicit host, method and path with their own checks.

Use the [integration examples](../guides/oidc-integration.md) for client
values, browser policies, claim mapping and narrow callback matches.

## Browser identity

Start with the [Pocket ID access matrix](../runbooks/pocket-id.md#browser-access-audit).
Record the deployed version, current owners and independent recovery route.
Keep intentionally open hosts open. Prefer native OIDC with a confidential
group-restricted client, code flow, S256 PKCE and exact HTTPS callbacks.
Bind issuer and subject. Require proof of account control before linking.
Map explicit groups to the lowest usable role and deny unmatched users.

For supported proxy login, strip inbound identity headers, authenticate
at the app's Envoy listener and inject only verified claims. Restrict the
Service with Cilium and Istio to the dedicated proxy identity and explicit
machine callers. For shared administration, use a route-wide OIDC
SecurityPolicy with a dedicated group. Preserve authenticated API clients,
WebSockets and webhook signatures. Retain existing auth where a second
prompt or bypass remains.

Before switching off a login, exercise anonymous, unassigned, assigned
and revoked sessions, including a second app with the same browser session.
Compare account IDs, roles and data. Check alternate routes, direct IPs
and Services from an unrelated workload, mobile sync, machine traffic
and emergency recovery. Restore the old protected path before withdrawing
its replacement. Never reopen an unprotected route to recover service.
