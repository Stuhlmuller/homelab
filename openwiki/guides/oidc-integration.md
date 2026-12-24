---
type: guide
title: "Choosing an application sign-in boundary"
description: "Pocket ID clients, native authentication, browser policy and machine exceptions."
tags: [identity, gateway, oidc]
---

# Choosing an application sign-in boundary

Start with one confidential client per app and exact HTTPS redirects.
Assign an explicit allowed group at Pocket ID. An unrestricted client admits
unassigned users. Keep administrators separate from app membership. Map
the immutable issuer and subject to an existing account only with proof of
ownership. Test a nonmember and a removed member through session expiry.

## Native client

Use code flow with PKCE where supported. Discover endpoints from
[the issuer](https://id.stinkyboi.com/.well-known/openid-configuration).
For a Grafana pilot merge these keys into the existing Helm values and add
an ExternalSecret volume at the indicated path. Retain Azure AD and the
local form. The example restricts sign-in to already linked pilot viewers.
Never turn an existing editor into a viewer during testing.

```yaml
grafana.ini:
  auth.generic_oauth:
    enabled: true
    name: Pocket ID
    allow_sign_up: false
    auto_login: false
    use_pkce: true
    client_id: $__file{/etc/secrets/grafana.oidc/client-id}
    client_secret: $__file{/etc/secrets/grafana.oidc/client-secret}
    scopes: openid profile email groups
    auth_url: https://id.stinkyboi.com/authorize
    token_url: https://id.stinkyboi.com/api/oidc/token
    api_url: https://id.stinkyboi.com/api/oidc/userinfo
    groups_attribute_path: groups
    allowed_groups: grafana-pilot
    role_attribute_path: contains(groups[*], 'grafana-pilot') && 'Viewer'
    role_attribute_strict: true
    allow_assign_grafana_admin: false
```

Verify group scope and claim names on the actual client. Test discovery,
JWKS and token access from the application's service identity through the
reviewed network policies. Browser connectivity alone proves none of these.

## Browser-only Gateway

For a browser app without per-user privileges, include
[the component](../../clusters/homelab/components/browser-oidc/kustomization.yaml)
after the Gateway component. Use one dedicated HTTPRoute with one host in
a namespace-scoped overlay. Never include it in the issuer or a mixed
browser and callback overlay.

```yaml
components:
  - ../../components/ambient-gateway
  - ../../components/browser-oidc
```

The route name selects an ESO-managed Secret named `<route>.oidc` with
`client-id` and `client-secret`. Register the exact callback
`https://<host>/oauth2/callback`. The component leaves credentials
host-scoped and disables refresh, upstream token forwarding and bearer
bypass. Use `/oauth2/logout` and verify both cookie deletion and provider
logout. Application sessions can outlive these cookies. Test revocation,
expiry, denied client assignment and issuer outage. Never depend on
immediate logout across apps.

Check SecurityPolicy status and the actual unauthenticated response before
DNS publication. A missing or rejected policy must never leave an exposed
route. Permit only the dedicated proxy service account over strict mTLS,
block direct Service access and close old ingress paths in the same cutover.
Revert to the previous authenticated route before removing a policy.

## Trusted header boundary

Forwarding an ID token does not produce a verified username header.
For a supported backend, authenticate the token against the issuer, client
audience and JWKS before mapping a claim. The following JWT provider
fragment is for an already authenticated token hop. Confirm filter ordering
before pairing it with browser OIDC. Do not accept client-controlled
`X-Verified-ID`, duplicate identity headers or alternate proxies.

```yaml
jwt:
  providers:
    - name: pocket
      issuer: https://id.stinkyboi.com
      audiences: [replace-with-client-id]
      remoteJWKS:
        uri: https://id.stinkyboi.com/.well-known/jwks.json
      extractFrom:
        headers:
          - name: X-Verified-ID
      claimToHeaders:
        - claim: sub
          header: X-Forwarded-User
```

A subject value is usable only if the app already maps it correctly.
Test a forged username, wrong audience, absent token and direct requests.
Retain native login if the chain cannot guarantee replacement of inbound
headers or prove the account mapping.

## Machine access and native exceptions

Keep API keys, webhooks, mobile authentication and service accounts on
their existing native checks. A separate machine HTTPRoute should match
only the actual method and exact path. For example, a signed POST callback
can use the following rule match while retaining signature validation and
replay checks in the receiver.

```yaml
matches:
  - method: POST
    path: {type: Exact, value: /example/signed-callback}
```

Reject other verbs and paths, bad signatures and expired requests.
Keep existing Funnel hosts and controls unchanged. Test WebSocket upgrades
and API failures without browser redirects. Never exempt a whole API prefix
or treat the presence of an Authorization header as authentication.

## Declarative client assignments

The [client module](../../IaC/terragrunt-catalog/modules/pocket-id-clients/)
uses the [official provider](https://github.com/pocket-id/terraform-provider-pocketid/tree/v3.1.0/docs/resources).
It has no active stack during enrollment. Configure the provider in a
separate authenticated stack after independent issuer recovery works.
Keep its token out of git and limit access to encrypted state. Map the
sensitive credentials output directly into SecureStrings consumed by ESO.
Do not publish the client secret as a root output.

```hcl
applications = {
  grafana-pilot = {
    name     = "Grafana pilot"
    callback = "https://grafana.stinkyboi.com/login/generic_oauth"
  }
  compass-pilot = {
    name     = "Compass pilot"
    callback = "https://compass.stinkyboi.com/api/auth/callback/homepage-oidc"
  }
}
```

Each client gets one dedicated group. Empty client access lists would
allow every user. The defaults create no users and do not skip consent.
Supply private membership data only for accounts whose entire group list
is managed here. Never import a recovery administrator. Keep a client
disabled until PKCE, exact redirect and membership tests are ready.
Setting `enabled = false` stops new logins. Check existing sessions separately.

Run `tofu init -backend=false`, `tofu validate` and `tofu test` in the
module directory to check the provider schema and mocked client plans.
