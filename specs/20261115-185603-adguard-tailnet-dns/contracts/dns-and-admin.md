# DNS, administration and delivery contracts

## DNS

Tailnet-facing UDP/TCP 53 on operator Service `automation/adguard-dns`, hostname
`homelab-adguard`, expected tag `tag:homelab-ingress`. DNS Service exposes no UI.
Both A and AAAA are supported over IPv4 transport. Configured null-IP blocking
returns 0.0.0.0 / :: for the respective blocked address query, with blocked TTL
10 seconds; test the selected release's actual behavior before activation.
Public permitted and nonexistent names use explicit general upstreams. Private
`stinkyboi.com` queries use existing private resolver; private failure must not
reach general upstreams. MagicDNS remains the Tailscale client's responsibility.

Direct test: 10 blocked and 10 permitted fresh queries per transport, explicit
A/AAAA checks, nonexistent-domain response, all approved private-name inventory
and private failure fixture. Each direct query: 3-second deadline, one attempt.
Initial empty cache is not ready for cutover until an enabled nonempty filter
and a contained test domain have been verified.

## Administration

Private `https://adguard.stinkyboi.com` -> Traefik private listener ->
`adguard-admin.automation.svc.cluster.local:3000`. TLS must validate. AdGuard
requires admin login; empty users or first-run setup are invalid. No Funnel
router may match this host or backend. Unauthenticated settings/write calls must
fail. UI inspection is supported; persistent settings change through GitOps.
Credentials are read privately through existing approved custody, never chat.

## Operator acceptance helpers

Rollback does not require a healthy AdGuard server, admin UI, active filter,
online peer or unchanged failed Service. It must not invoke the normal cutover
health gate. Missing prior-policy record, unrelated drift or administrator
connection failure still blocks apply. Private resolver availability is diagnostic,
not a prerequisite for restoring global DNS. Preserve split DNS/MagicDNS,
volumes, secrets and existing trust. Read back effective policy and separately
report actual client results after restoration.

Tests must reject stale receipts, mismatched IP/identity, failed queries,
invalid config/hash, exposed setup, unsafe plans and incorrect prior policy.
Include rollback with unreachable AdGuard as a passing eligibility case, paired
with unrelated-drift rejection. Expired check windows, future timestamps and
changed plan bytes must be negative cases.
No dry-run, static fixture, synthetic credential or mock peer proves live rollout.
