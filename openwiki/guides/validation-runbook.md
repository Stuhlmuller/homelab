---
type: runbook
title: "Validation Runbook"
description: "Validation Runbook for the homelab."
tags: [homelab, guides]
---

# Validation Runbook

Run these checks before any live mutation. Record output or a short summary in
the PR.

See the [CI/CD security model](ci-cd.md#security-model) for the protected
Tailscale plan and apply identities, GitHub environments, and AWS OIDC roles.

GitHub Actions obtains its tools from the
[shared setup action](../../.github/actions/setup-ci/action.yml) and invokes the
[offline suite](../../scripts/ci/offline-validation.sh) against an archive of
the checked-out commit in a disposable Git repository. The commands below
use the local Nix development shell.

`scripts/ci/static-checks.sh` puts Terragrunt downloads and backend-free
OpenTofu initialization metadata in a unique mode-0700 directory under `/tmp`,
including Terragrunt launched by child checks. It removes that directory on
success, failure, or handled termination. This cache location changes no
desired-state inputs. The artifact scanner remains strict: pre-existing
plan/state files inside the checkout still fail validation and require private
inspection; the static gate does not delete or exempt them.

## Pre-Mutation Checks

For local plans and live diffs, first follow [operator Kubernetes
access](homelab-onboarding.md#operator-kubernetes-access). Confirm the current
context in `~/.kube/config` uses the direct Kubernetes API and passes the
authenticated node check. The local Helm and Kubernetes providers use that
file. Use the same kubeconfig for `kubectl` and keep `KUBECONFIG` unset in the
shell running the Terragrunt plan.

Open the development shell with `nix develop` from the repository root.

```sh
nix run .#validate
nix develop --command bash scripts/ci/terragrunt-plan.sh
```

Expected result: affected allowed units are planned and policy-checked, their
dependencies remain ordered, and unrelated units are skipped. Shared IaC changes
and dirty local checkouts retain full coverage. See [plan performance](ci-cd.md#plan-performance)
for generated-stack selection and provider caching. Secret-bearing units use
the separate protected apply validation path.

Render or dry-run GitOps sources:

```sh
for overlay in clusters/homelab/platform/* clusters/homelab/apps/*; do
  test -f "$overlay/kustomization.yaml" || continue
  echo "rendering $overlay"
  if ! kubectl kustomize "$overlay" >/dev/null; then
    exit 1
  fi
done
```

Run the server-side diff for the changed overlay. Replace `SERVICE` or `APP`
with its directory name. An exit status of 1 indicates differences to review.
An exit status above 1 indicates the diff failed.

```sh
kubectl --kubeconfig "$HOME/.kube/config" diff --server-side \
  -k clusters/homelab/platform/SERVICE
kubectl --kubeconfig "$HOME/.kube/config" diff --server-side \
  -k clusters/homelab/apps/APP
```

Scan cluster configuration, infrastructure code, and OpenWiki for possible
secrets. Show only file paths and matching line counts so the terminal log
does not capture the values.

```sh
rg -ic 'password|token|secret|api[_-]?key|private key|begin certificate|kubeconfig' \
  clusters IaC openwiki
```

Exit status 0 means matches need review. Inspect them locally for expected
references such as ExternalSecret names, SSM paths, and documentation
examples. Stop if you find credential material and keep it out of PRs and
logs. Status 1 means no matches. For status 2, fix the scan error and rerun
even if some files reported matches.

## Readiness Checks

An upstream app is available only when Argo CD reports it registered, synced,
and healthy:

```sh
argocd app get external-secrets
argocd app get cert-manager
argocd app get istio
argocd app get platform-dns
argocd app get platform-storage
```

Private ingress also requires healthy `tailscale` and `traefik` Applications,
online mesh peers and valid canonical TLS. Follow the
[native ingress retirement runbook](../runbooks/traefik-cutover.md#octelium-native-ingress-retirement)
for private application access and the [shared public tunnel
runbook](../runbooks/public-tunnel.md) for retained public
routes. The [Octelium retirement plan](https://github.com/Stuhlmuller/homelab/issues/2307)
records the legacy route and CI cutover evidence.

For image automation, validate Renovate configuration:

```sh
npx --yes --package renovate renovate-config-validator renovate.json
```

For Policy Bot, verify the app stays narrow before registering the GitHub App
webhook URL:

```sh
argocd app get policy-bot
kubectl -n automation get deploy/policy-bot svc/policy-bot virtualservice/policy-bot-octelium virtualservice/policy-bot-webhook-octelium externalsecret/policy-bot-config
kubectl -n traefik get deployment/traefik service/traefik-private
kubectl -n traefik get ingress
curl -I https://policy-bot.stinkyboi.com/
curl -I https://policy-bot.stinkyboi.com/details/example/example/1
curl -sS -D - -o /dev/null https://policy-bot-hook.tail67beb.ts.net/api/github/hook
curl -sS -D - -o /dev/null https://policy-bot-hook.tail67beb.ts.net/
```

Expected result: the internal host serves normal Policy Bot UI routes, details
redirect to `/api/github/auth`, and a safe public hook GET returns `404` with
one valid backend `X-Request-ID`; root returns `404` without it. This checks
routing only. Require the [guarded App URL change and fresh signed delivery](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/policy-bot/README.md#routes).

Stateful apps auto-sync by default, but they must not be considered ready until
`platform-storage` is synced, the `nfs-default` StorageClass is verified, and
`openwiki/guides/storage-nfs.md` records backup coverage.

Deluge, Radarr, and Sonarr downloads, movies, and TV mounts use static claims
against the QNAP `/media` export. Verify `showmount -e 10.1.0.2` lists `/media`
for all four Talos node addresses, the directory-setup Jobs succeeded, and the
media claims remain Bound.

Sonarr, Radarr, and Prowlarr require healthy `media-postgres` and Ready
ExternalSecrets. Verify their private `config.xml` uses the declared Servarr
PostgreSQL connection fields without printing credentials. For Radarr and
Sonarr, verify the active QNAP config claim and the separate archive claim
are Bound, the Pod is Ready with `/config` mounted from `active/`, and the
latest config archive completed successfully. Use the [config recovery
procedure](storage-nfs.md#radarr-and-sonarr-configuration-recovery) for the claim
names and restore checks.

Check the active database and scheduled backup:

```sh
kubectl get storageclass media-postgres-local qnap-nfs41-retain
kubectl -n media get pvc media-postgres-local media-postgres-qnap \
  media-postgres-data-nfs41 media-postgres-restore-nfs41 data-media-postgres-0
kubectl -n media get statefulset media-postgres-local
kubectl -n media get pod media-postgres-local-0 -o wide
kubectl -n media logs media-postgres-local-0 -c validate-existing-data
kubectl -n media get endpointslice \
  -l kubernetes.io/service-name=media-postgres
kubectl -n media exec statefulset/media-postgres-local -- \
  psql -U media_apps -d media_apps -Atqc 'SELECT 1'
kubectl -n media exec statefulset/media-postgres-local -- \
  psql -U media_apps -d media_apps -Atqc 'SHOW default_transaction_read_only'
kubectl -n media get cronjob media-postgres-backup
kubectl -n media get job -l app.kubernetes.io/name=media-postgres-backup
```

Require the `media-postgres-data-nfs41` claim to be Bound to its dynamic QNAP
subdirectory, the startup validation init container to complete, the Ready
database Pod to mount that claim, only that Pod in the Service endpoints, all
six application databases, writable SQL access, and a completed scheduled
backup with seven checksum successes. Before resuming clients, verify the
startup result and the Prowlarr, Sonarr, and Radarr integrations. The backup
uses the Service endpoint and mounts only the separate QNAP backup PVC.
Use the
[database restore procedure](rollback-argocd-apps.md#media-postgresql-logical-recovery)
for recovery; preserve the writer claim, stopped local source, backup claim,
NFSv3 historical claim, and both isolated restore claims.

For Radarr access lockout checks, validate that the auth-normalized
`config.xml` contains exactly one `AuthenticationMethod=External` entry and
one `AuthenticationRequired=DisabledForLocalAddresses` entry, with no
`AuthenticationEnabled` or `AuthenticationType` entries. Also verify the UI
bootstrap endpoint returns success while discarding the response body:

```sh
kubectl -n media exec deploy/radarr -c app -- \
  sh -c 'grep -nE "<Authentication(Enabled|Method|Required|Type)>" /config/config.xml || true'
kubectl -n media exec deploy/radarr -c app -- \
  sh -c 'curl -fsS -o /dev/null http://127.0.0.1:7878/initialize.json'
```

Do not print `/initialize.json`; it contains the live Radarr API key. A bare
`/api/v3/...` request without that key may still return `401` and is not, by
itself, a lockout signal.

n8n must also wait for `n8n-postgres` to sync and become healthy. Verify the
`n8n-postgres-auth` and `n8n-postgres-client` ExternalSecrets, the StatefulSet,
the PVC, and an authenticated connection to the `n8n` database documented in
[archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/n8n-postgres/README.md) before treating n8n as migrated
to PostgreSQL.

n8n startup probes use `/healthz`, while readiness and liveness use the
database-aware `/healthz/readiness` endpoint. This distinction lets migrations
finish during startup but replaces an n8n process whose PostgreSQL connection
pool stays closed after a database interruption. A pod that is Ready while
`/healthz/readiness` returns HTTP 503 is running stale probe configuration.

n8n advertises `https://n8n-webhook.tail67beb.ts.net` through path-limited Funnel
and Traefik using `N8N_WEBHOOK_URL`. Its editor keeps the canonical private mesh
URL. Converge Funnel before n8n restarts. The legacy migration helper targets
only the existing Emergency Bot registration, which remains on Funnel with its
unsigned path contained. The [signed replacement
procedure](../runbooks/tailnet-ingress.md#pending-n8n-signed-emergency-callback)
has separate approval and read-only verification. Keep the retired Codex
Review Helper registration absent.

```sh
kubectl -n traefik get deployment/traefik service/traefik-private
kubectl -n traefik get ingress
kubectl -n automation exec deploy/n8n -c app -- \
  node -e 'fetch("http://127.0.0.1:5678/healthz/readiness").then((response) => console.log(response.status))'
curl -I https://n8n.stinkyboi.com/
curl -sS -D /tmp/n8n-webhook-headers.txt -o /tmp/n8n-webhook-body.txt -w '%{http_code}\n' https://n8n-webhook.tail67beb.ts.net/webhook/__missing__
grep -i webhook /tmp/n8n-webhook-body.txt
```

Require the backend-specific missing-webhook 404 and public root and admin
denial for routing acceptance. After approved signed-trigger activation, verify
the old Funnel path still returns edge 404 and require a fresh successful
signed GitHub delivery and corresponding workflow execution before retiring
the old hook. Use naturally occurring deliveries and non-executing route
probes.

## Current Validation Record

- Legacy artifact cleanup on 2026-10-10 verified that the
  `grafana-alert-cleanup` Application and its retired monitoring resources were
  absent before removing the empty source. Grafana runbook URLs and OpenClaw
  instructions now use canonical `openwiki/` pages; the old redirects and their
  validation fixtures were removed. Active migration helpers, state tombstones,
  and rollback assets remain because they still support current operations.
- Read-only `showmount -e 10.1.0.2` verified the QNAP `/homelab` export is
  allow-listed to the four Talos node IPs.
- Read-only `showmount -e 10.1.0.2` on 2026-05-26 verified the QNAP `/media`
  export is also allow-listed to the four Talos node IPs.
- Read-only `kubectl get storageclass` returned no resources before the QNAP
  NFS provisioner desired state was added.
- Stateful readiness is blocked until `platform-storage` is synced and a PVC
  write/delete/recreate test passes.
- `terragrunt hcl fmt --check` passed on 2026-05-24.
- Image Updater retirement validation passed on 2026-08-26: Terragrunt HCL
  format/validation and the focused generated unit validation, all Kustomize
  renders, Helm chart `1.2.2` rendering with zero replicas, Kubernetes client
  schema dry-run, Renovate configuration validation, full static/Checkov
  checks, Conftest policy checks, secret scan, and all-system flake evaluation.
  The isolated clone had no production credentials, so the state-backed plans,
  marker-only Application update, and retired SSM reader-IAM revocation remain
  with the normal post-merge Terragrunt workflow.
- `kubectl kustomize` passed for every app overlay under
  `clusters/homelab/apps`, for `clusters/homelab/argocd/self-management`, and
  for `clusters/homelab/platform/storage`.
- Repository secret scan found no raw secret material. Matches were expected
  ExternalSecret names, AWS SSM paths, documentation references, and existing
  placeholder environment variable names.
- First-rollout Funnel review found no enabled public Funnel paths. At that
  stage, external callbacks used Octelium-public first-level hostnames.
- Prometheus direct tailnet ingress is intentionally absent from desired state;
  Grafana is the reviewed operator-facing metrics UI.
- First live rollout on 2026-05-24 applied AWS SSM Parameter Store placeholders
  through `IaC/homelab/us-west-2/shared/aws-ssm-parameters` and registered Argo CD Applications
  through `IaC/homelab/us-west-2/apps`.
- Prometheus disables the `kube-prometheus-stack` node-exporter subchart during
  this rollout because the cluster's baseline Pod Security policy rejects its
  host namespaces, hostPath mounts, and host port `9100`.
- Grafana disables the chart `initChownData` job because the QNAP NFS-backed
  volume rejects root `chown`; the NFS provisioner-created directory permissions
  are used instead.
- Grafana dashboards, Prometheus and Alertmanager datasources, Grafana metrics
  scraping, and Grafana-managed alert rules are now provisioned from
  `clusters/homelab/apps/grafana`. Validate the kustomize output and Helm chart
  render before relying on those dashboards or alert rules.
- The PR-readiness checklist was incomplete when implementation began; the
  operator explicitly waived the checklist gate to continue, and this runbook
  records the resulting validation evidence.
- Prowlarr desired state was added on 2026-05-24. `terragrunt hcl fmt --check`,
  `terragrunt hcl validate`, `kubectl kustomize clusters/homelab/apps/prowlarr`,
  a full `kubectl kustomize` pass across app and storage overlays,
  `git diff --check`, repository secret scanning, and
  `nix flake check --no-build --all-systems` passed before live rollout.
  Focused Prowlarr Terragrunt initialization and validation use the
  repository-local `IaC/terragrunt-catalog/modules/argocd-application-kubernetes` module.
- Kiali desired state was added on 2026-05-26. `terragrunt hcl fmt --check`,
  `terragrunt hcl validate`, `kubectl kustomize clusters/homelab/apps/kiali`,
  `helm template kiali-operator kiali-operator --repo
  https://kiali.org/helm-charts --version 2.26.0 --namespace istio-system -f
  clusters/homelab/apps/kiali/values.yaml`, focused
  `terragrunt --log-disable validate -no-color`, focused
  `terragrunt --log-disable plan -no-color`, `git diff --check`, repository
  secret scanning, and `nix develop --command bash scripts/ci/static-checks.sh`
  passed before any live rollout. The focused Kiali plan showed `1 to add, 0
  to change, 0 to destroy`.

## Failure Modes

| Failure | Operator response |
| --- | --- |
| Missing Application module | Stop, fix the local `IaC/terragrunt-catalog/modules/argocd-application-kubernetes` module or explicitly document a temporary catalog fallback before applying. |
| Dependency cycle | Stop, remove the cycle from Terragrunt dependencies before applying. |
| Existing unmanaged app | Stop, document adoption or delete/recreate strategy before Argo CD takes ownership. |
| External DNS lookup failures from pods | Verify `platform-dns` is synced and CoreDNS forwards through `1.1.1.1` and `1.0.0.1`; confirm the upstream answer is not a sinkhole response such as `0.0.0.0`; do not manually patch the live CoreDNS `ConfigMap`. |
| Missing AWS SSM parameter | Create the parameter outside the repo, then re-sync the owning ExternalSecret. |
| External Secrets unavailable | Hold dependent apps until `external-secrets` is synced and healthy. |
| NFS provisioner missing | Restore `platform-storage` readiness first; do not rely on stateful apps until PVC validation passes. |
| Media PostgreSQL unavailable | Hold Sonarr, Radarr, and Prowlarr; verify `media-postgres-auth`, `media-postgres-arr-env`, the StatefulSet, and the six logical databases before app sync. |
| Tailscale unavailable | Check Kubernetes and Talos from the homelab LAN with private credentials. Hold hosted plans and applies until their scoped Tailscale API proxy checks pass. Verify private ingress and Funnel separately after Tailscale recovers. |
| Policy Bot webhook unreachable | Check the Funnel route and Policy Bot webhook HMAC handling. For the retained Cloudflare callback, inspect the `public-tunnel` connector, public DNS CNAME, and `policy-bot-webhook-octelium` Istio route. |
| n8n webhook unreachable | Check the Funnel route and n8n webhook path. For the retained Cloudflare callback, inspect the `public-tunnel` connector, public DNS CNAME, and `n8n-webhook-octelium` Istio route. Keep editor and API routes private. |
| Image update PR is incompatible | Add a narrow Renovate `allowedVersions` rule or close the PR, then document the workload-specific migration gate; never bypass digest pin checks. |
| Argo CD app unhealthy | Record status, operator action, and rollback decision in `openwiki/guides/argocd-app-onboarding.md`. |
