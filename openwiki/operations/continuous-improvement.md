---
type: operation
title: "Continuous Improvement"
description: "Security and reliability stewardship, source-backed finding format, open operational risks, and concrete follow-up gates."
tags: ["operations", "security", "reliability", "stewardship"]
sources:
  - id: openwiki-source-29ced481494f3a85c0d7921b
    resource: repo://.github/workflows/terragrunt-apply.yml
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-4d2fadfab8ad487c08b7b73c
    resource: repo://IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:10:05.694Z
---

# Continuous Improvement

Source: `AGENTS.md`

This homelab should improve continuously through small, reviewable changes.
Agents should treat it as home turf: notice weak assumptions, hardening
opportunities, reliability gaps, missing validation, and operational friction
before they become incidents.

## Stewardship Loop

The [November 1 issue burndown](issue-burndown-2026-11-01.md) records all 98
starting issues, independently verified closures, bounded source fixes, and
remaining delivery/runtime gates. Preserve issue-specific acceptance evidence
when continuing that inventory.

1. Start from source-backed context: relevant code, runbooks, knowledge-base
   notes, and read-only live inspection when the question depends on current
   cluster reality.
2. Prefer repo-owned desired state over manual repair. Express fixes in
   Terragrunt, OpenTofu, Helm values, Kustomize/manifests, scripts, or docs
   before any rollout.
3. Keep improvements small enough to review. Security and reliability work is
   better as a steady stream of scoped PRs than a rare sweeping rewrite.
4. Validate with the smallest gate that proves the change, then record any
   unavailable validation plainly.
5. Update this wiki whenever a finding, decision, source path, risk, or
   follow-up matters beyond the current chat.
6. Own PR follow-through for Claw-authored work: push the branch, open the PR,
   monitor required checks, resolve merge blockers, and merge when repository
   policy allows. PR creation is not the finish line.
7. Use Conventional Commits for Claw-authored commit messages and PR titles so
   release automation and reviewers can classify changes consistently.

## Finding Format

Record findings in the most specific affected note when one exists. Use this
page for cross-cutting or not-yet-owned findings.

- **Status:** open, planned, fixed, accepted risk, or obsolete.
- **Area:** workload, platform service, Talos, networking, storage, CI/CD,
  secrets, observability, or agent runtime.
- **Evidence:** source path, command, PR, or read-only observation.
- **Risk:** what could fail, leak, drift, or become hard to operate.
- **Next step:** concrete repo-owned action or validation gate.

## Current Standing Order

Rodman asked Claw to continue making security and reliability improvements as
needed, to treat the homelab as home, and to mark findings in
`openwiki/`. This page is the durable capture point for that work
when a more specific note does not already own the finding.

Rodman also expects Claw to make sure Claw-authored PRs actually get merged.
Merging to `main` is the handoff to the repository's Terragrunt/GitOps apply
path, so check and merge ownership is part of the operational work.

Claw-authored commits and PR titles should use Conventional Commit format, for
example `docs: update homelab runbook` or `fix: tighten openclaw network
policy`.

GitHub vulnerability alerts must be enabled; Renovate owns security-fix PRs,
while Dependabot automated fixes stay disabled to avoid duplicate PRs. The
organization-policy blocker is tracked below.

## Open Findings

Treat incident timings and past reviewer settings as historical observations.
For the worker incident, check the current [Argo CD placement rule](../../IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl)
excluding `zimaboard-2`. For approval issues, distinguish the
[plan](../../.github/workflows/terragrunt-plan.yml) and
[production](../../.github/workflows/terragrunt-apply.yml) environments.
Verify their current protection rules in GitHub before drawing conclusions.

- **Status:** Open; the Renovate freshness check is correctly reporting a
  scheduler capacity failure.
- **Area:** Renovate / workload capacity and availability monitoring.
- **Evidence:** On 2026-12-26, the latest scheduled jobs remained unsuccessful
  for more than two hours. The active Job Pod requested 1 GiB and was Pending
  because the only node matching `homelab.stuhlmuller.dev/renovate-capacity=verified`
  had insufficient memory. Recent successful jobs used up to about 1 GiB, so
  lowering the request without a capacity review would understate observed
  usage. The check is defined in
  [`monitors.json`](../../clusters/homelab/apps/uptime-kuma/monitors.json).
- **Risk:** Missed dependency scans leave update discovery stale. Reducing the
  request below observed use or widening node placement without qualification
  could pressure other workloads or violate the verified placement boundary.
- **Next step:** Review node request reservations and the verified Renovate
  placement through repository-owned source; keep the check active until a
  successful scheduled run is observed. Track the capacity work in
  [#793](https://github.com/Stuhlmuller/homelab/issues/793).

- **Status:** Offline replay and claim handoff verified. Verify single-writer service recovery.
- **Area:** Prometheus TSDB storage and monitoring continuity.
- **Evidence:** On 2026-12-14, one Prometheus replica on `zimaboard-0`
  used `nfs-default` with 15-day retention and no remote write. Instant
  TSDB metrics accounted for 10.36 GiB of blocks, 0.27 GiB of WAL and
  0.07 GiB of head chunks. The roughly 10.7 GiB total is a lower bound.
  Sizing also needs room for growth, compaction and restore. The worker had
  11.53 GiB free on its shared system filesystem. The other workers had
  less space. Talos found no spare data device. Acer had 366 GiB free and
  its storage-integrity finding remains open.
- **Risk:** [Prometheus excludes NFS for TSDB storage](https://prometheus.io/docs/prometheus/latest/storage/#operational-aspects).
  Local XFS ties the writer to one host. Keep an independent backup and
  preserve the offline NFS source.
- **Next step:** During the monitoring gap, retain direct LAN access.
  The recovered S3 archive matched the original capture. Isolated replay
  preserved 22 blocks and five historical query samples. The operator
  selected `tsdb-acer` with zero replicas in #2707. Confirm both original
  claim bindings and no competing writer before starting one replica. After restart, verify the target
  mount, historical and recent queries, fresh scrapes and rule evaluation.
  Before new writes, stop a failed target and return to the preserved source
  only after fencing it. After new writes, keep the target as the source of
  truth. Stop it, capture and verify it offline, and reconcile divergent
  history before restoring service. Never run concurrent writers. Follow
  [the capture and replay procedure](../guides/application-recovery.md#prometheus-tsdb-chunks),
  [the retained target runbook](../guides/storage-nfs.md#prometheus-local-storage-exception),
  [#867](https://github.com/Stuhlmuller/homelab/issues/867), and
  [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).

- **Status:** PostgreSQL move superseded. The November 1 credential finding
  predates the December CI transport cutover.
- **Area:** Langfuse / CI access and storage recovery.
- **Evidence:** The proposed [evacuation PR #1584](https://github.com/Stuhlmuller/homelab/pull/1584)
  and [PostgreSQL move PR #1583](https://github.com/Stuhlmuller/homelab/pull/1583)
  were closed after the [existing-node decision](https://github.com/Stuhlmuller/homelab/pull/1772)
  chose `zimaboard-0` without moving Langfuse. The October 31
  [checkpoint run 40452838353](https://github.com/Stuhlmuller/homelab/actions/runs/40452838353)
  failed without a backup receipt; its private capture failure remains
  unclassified. Both GitHub environment `OCTELIUM_CI_AUTH_TOKEN` secrets still
  show 2026-09-26 update times on November 1, beyond the 30-day token lifetime
  configured for the `homelab-ci` User. The saved values cannot be read back,
  so their validity is not proven by those timestamps alone.
- **Risk:** The old token may have expired at the time of that checkpoint.
  Its private failure was not classified.

- **Status:** recovered; capacity follow-up open
- **Area:** Talos / Argo CD reconciliation, 2026-10-10
- **Evidence:** [Dated incident record](../guides/argocd-node-pressure-2026-10-10.md).
  `zimaboard-2` lost kubelet health; its Argo controller stopped reconciling.
  Automatic eviction and replacement restored reconciliation by 22:38:34 UTC,
  without manual mutation. Low available memory and high memory/I/O PSI
  suggest a resource stall; the exact cause remains unproven.
- **Risk:** Worker capacity remains unresolved. Stale `Healthy`/`Synced` status
  hid the unobserved merge until revision and reconciliation timestamps were
  checked. The node hosted a PostgreSQL PVC writer, so force-deletion would
  have risked concurrent writers.
- **Next step:** Measure sustained pressure and NFS latency; review controller
  placement, workload budgets, and stale-reconciliation alerts through reviewed
  desired state. Preserve database writer fencing during any recovery.

- **Area:** OpenClaw assistant scheduling
- **Finding:** Before the cleanup rollout, Gateway readiness and SQLite mount
  identity passed, but the assistant reconciliation receipt already reported
  failure at `2026-10-05T05:57:58Z`: the Gateway automation API rejected
  reconciliation. The three declared jobs exist; morning/daily jobs are enabled
  with timed-out last runs, while health-watch is disabled.
- **Next step:** Compare this baseline after rollout, preserve the disabled job,
  and diagnose the existing scheduler failure through the declared configuration
  and operator workflow. Gateway health alone does not establish assistant
  scheduling acceptance.

- **Status:** pending rollout
- **Area:** n8n AI routing
- **Evidence:** Read-only database inspection on 2026-10-05 found the configured
  workflow still uses the Bedrock model node while the n8n Pod is Pending. The
  declared workflow initializer has not completed its intended routing change.
- **Next step:** Resolve scheduling through reviewed desired state, then verify
  the declared initializer and model routing. Keep the initializer until those
  checks pass; repository cleanup must not discard a pending functional change.

- **Status:** open
- **Area:** GitOps application health
- **Evidence:** Read-only inspection during repository cleanup on 2026-10-05
  found LiteLLM and Multica OutOfSync/Healthy and n8n Synced/Degraded. These
  findings predate this source cleanup; no live mutation was performed.
- **Next step:** Inspect current diffs and failing n8n resources, then repair
  their repository-owned desired state and validate through normal rollout.

The [Homelab Audit — 2026-09-04](audit-2026-09-04.md) records NOFX access-boundary and runtime findings. The
[Homelab Audit — 2026-09-02](audit-2026-09-02.md) records the preceding repository fixes, read-only live
inspection, validation, and remaining blockers. The broader
[Homelab Audit — 2026-08-30](audit-2026-08-30.md) records prior live repairs and remediation PRs. Public API
port mapping, image debt, and independent restore proof remain open; older
observations below retain their original dates.

- **Status:** delivery healthy; reliability follow-ups open
- **Area:** observability / Discord alert delivery audit, 2026-09-20 PDT
- **Evidence:** Read-only checks at approximately 19:47 PDT found about 70
  Discord notification attempts and zero failures over 24 hours; seven days
  contained about 352 attempts and one failure. Alertmanager logs identify that
  failure as Discord HTTP 429 at `2026-09-15T14:55:39Z` for the three retained
  UPnP Job failures. Later delivery counters increased normally, most recently
  at approximately 19:22 PDT during the initial check. The configured webhook's
  metadata GET returned HTTP 200; no synthetic message was sent or channel
  history read. Alertmanager had no silences, and its loaded route matched
  `clusters/homelab/apps/prometheus/externalsecret.yaml`.
- **Alert state:** Grafana metrics reported 18 active rules, one paused rule,
  36 normal instances, no firing/error/no-data instances, and zero evaluation
  failures over seven days. Grafana attempted eight notifications to
  Alertmanager during that week. Prometheus currently reported CPU and memory
  overcommit plus three old UPnP Job failures; media CPU-throttling information
  alerts were intentionally inhibited. Retained metrics confirmed recent NOFX
  unhealthy and Harbor OutOfSync alerts. All four nodes and 189 non-terminal
  Pods were Ready; all 43 Argo CD Applications were Healthy and Synced.
- **Risk:** Watchdog remains disabled without an independent dead-man receiver
  ([archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/prometheus/README.md)). A monitoring-stack outage can
  therefore remain silent. Retired UPnP Job failures still generate recurring
  noise. Authenticated Grafana API inspection returned HTTP 401 using the
  current `grafana-admin` Secret, so per-rule/API checks were unavailable;
  aggregate rule/evaluation state above came from scraped Grafana metrics.
- **Next step:** Add an independently hosted heartbeat receiver through reviewed
  desired state; make an explicit, narrowly scoped decision about retired UPnP
  alerts without deleting Job evidence; investigate the Grafana credential/API
  mismatch before any credential change. Verify the user's expected Discord
  channel against webhook metadata if channel visibility remains in doubt.
- **Validation:** Read-only Kubernetes health, Prometheus instant/range queries,
  Grafana metrics, Alertmanager API/logs, and Discord webhook metadata. No live
  desired-state changes. Documentation-only update checked with `git diff
  --check`; infrastructure rendering and rollout checks do not apply.

- **Status:** fixed
- **Area:** Talos / `zimaboard-2` recovery
- **Evidence:** On 2026-09-02, the reviewed degraded-recovery gates passed:
  the other three nodes were Ready, the dataplane label was absent, no Pod on
  the worker mounted a PVC, and every Octelium Pod there was terminating.
  Authenticated Talos access showed kubelet health failing for about 171 hours
  with CRI and PLEG timeouts. The bounded reboot stalled at phase 1/10,
  `stopAllPods`, while gracefully stopping kubelet; uptime remained 85.7 days
  after the client timed out, proving the node did not restart. A subsequent
  power-cycle reset uptime and restored healthy kubelet, CRI, and containerd.
- **Risk:** Talos v1.11 has no force reboot mode; its `powercycle` mode skips
  kexec but still performs the same graceful teardown. The 1.28 GiB worker
  remains too small for the Octelium dataplane fleet.
- **Validation:** All four nodes, every non-terminal cluster Pod, and all five
  Pods bound to `zimaboard-2` became Ready. The worker retained no Octelium
  dataplane label. Do not restore that label; use the separately tracked
  dedicated replacement capacity.

- **Status:** partially fixed
- **Area:** software supply chain / immutable artifacts
- **Evidence:** The privileged Cordium local-path provisioner now resolves
  Rancher release `v0.0.36` to exact upstream commit
  `5d4bfc84b32cd9c5f56ed3aba921b1a3924ea2f0`; both runtime images were already
  digest-pinned. cert-manager `v1.20.3` and all five of its runtime image
  digests are staged in one versioned Application input so the protected apply
  changes the chart, CRDs, RBAC, and binaries atomically. Issue `#791` tracks
  the remaining chart/native image pins and continuous SBOM, vulnerability,
  and signature checks.
- **Risk:** Other tag-only generated images can still drift, and CI does not
  yet identify actionable HIGH or CRITICAL image vulnerabilities.
- **Next step:** Complete the remaining image inventory and add the smallest
  continuous scan and exception-expiry gate under issue `#791`.

- **Status:** fixed
- **Area:** Istio ambient / ztunnel readiness
- **Evidence:** Read-only inspection on 2026-08-28 found the `zimaboard-0`
  ztunnel returning 13,872 readiness HTTP 500 responses over 36 hours. Its
  workload manager had one pending workload: the live `octelium-client` pod,
  annotated `ambient.istio.io/redirection=pending`. During node recovery, Istio
  CNI first attached before ztunnel was available. Ztunnel later logged
  `[::1]:15053` bind failures, and CNI logged `::/0` route failures. The cluster
  Pod and Service CIDRs are IPv4-only. Desired state now disables ambient IPv6
  in both CNI and ztunnel, forces the CNI DaemonSet to roll, and explicitly
  enrolls the connector pod so its replacement receives a fresh network
  namespace.
- **Validation:** Read-only verification on 2026-09-05 met the recovery gates
  for `#778`: CNI and ztunnel were fully updated and Ready on all four nodes,
  live IPv6 settings were disabled, Istio was `Synced/Healthy`, and every active
  connector reported redirection `enabled`. Prometheus recorded uninterrupted
  ztunnel readiness and no failed CNI or ztunnel readiness probes for 24 hours.
  Current and retained rotated logs covered that window without readiness
  HTTP 500 or IPv6 bind/route errors. September 6 revalidation found one later,
  unclassified CNI probe miss with continuous Pod readiness and no matching IPv6
  signature; this does not establish recurrence of the original defect. A full
  repeat at September 6 23:01 UTC passed the 24-hour acceptance gate, including
  exact Pod-UID series, complete scrape coverage, zero failed probes, and
  current/rotated log coverage without error signatures. The acceptance hold is
  closed; the earlier transient's cause remains unknown. See [Homelab Audit — 2026-09-04](audit-2026-09-04.md).
- **Risk:** Future node recovery can interrupt ambient enrollment. Protected
  workloads depend on the connector's Istio service-account principal.
- **Next step:** After future node recovery, repeat
  [Istio Ambient Recovery](validation-gates.md#istio-ambient-recovery) and classify any further probe
  failure. Roll back by reverting the desired-state settings
  and letting Argo CD reconcile;
  do not opt the connector out of ambient to bypass readiness failures.

- **Status:** fixed
- **Area:** observability / Grafana startup and security
- **Evidence:** Read-only inspection on 2026-08-27 found Grafana running the
  chart-default `12.3.1` image, one imported dashboard truncated to zero bytes,
  recurring `EOF` provisioning errors, and the known SQLite lock race between
  Grafana's annotation and star migrations. The annotation migration completed
  with `totalUpdated=0`. Desired state now uses maintained Grafana Community
  chart `12.11.2` with Grafana `13.2.0`, where the racing star migration is
  removed, plus the compatible Infinity datasource `4.0.0`. Desired state
  deletes obsolete dashboard datasource rewrites, uses TLS-verified transfers,
  and fails fast so Kubernetes retries the complete download step with fresh
  output instead of accepting or concatenating partial JSON. An idempotent,
  verified, atomic pre-v13 SQLite copy provides a schema-rollback checkpoint
  after the old pod stops and before Grafana 13 starts. The first Grafana 13
  rollout exposed the chart's switch to `GF_PLUGINS_PREINSTALL_SYNC`; the
  Infinity pin now uses its native `plugin-id@version` syntax instead of the
  retired custom-URL syntax that made Grafana exit after startup.
- **Risk:** A persistent Grafana.com outage still blocks remote dashboard
  downloads after retries. Grafana remains single-replica SQLite on NFS.
- **Next step:** Keep the community chart current and retain `Recreate` while
  Grafana uses the single SQLite PVC.

- **Status:** blocked by Cloudflare edge certificate subscription
- **Area:** Cordium / public workspace TLS
- **Evidence:** On 2026-08-27 wildcard DNS resolved
  `tls-audit.cordium.stinkyboi.com`, but both Cloudflare edge addresses closed
  the TLS handshake. The active edge certificate covers only `stinkyboi.com`
  and `*.stinkyboi.com`; Cordium advertises workspace hosts under
  `*.cordium.stinkyboi.com`.
- **Risk:** Cordium's browser entrypoint can authenticate, but generated
  workspace app URLs fail before HTTP routing.

- **Status:** sustained transport acceptance pending
- **Area:** Octelium / public gRPC transport
- **Evidence:** The declared outbound Tunnel separates browser gRPC-Web from
  native TLS gRPC over a TCP carrier. Initial authentication succeeds; sustained
  execution and carrier reconnection require separate verification.
- **Risk:** Carrier disconnects can interrupt operator and Cordium sessions.

- **Status:** fixed
- **Area:** CI/CD / credential isolation
- **Evidence:** On 2026-08-27 `homelab-plan` and `homelab-production` were
  configured with required reviewers, production was limited to `main`,
  repository Actions began enforcing full commit SHA references, and ruleset
  `14700233` began requiring signed squash pull requests, strict always-on
  checks, and non-fast-forward protection. Unused repository secrets
  `KUBE_CONFIG_B64`, `TAILSCALE_AUTH_KEY`, and `TS_AUTH_KEY` were removed.
- **Update:** The operator requested no deployment approval for `main`.
  `homelab-production` retains its exact main-only branch restriction, with no
  required reviewers. On 2026-10-24, github-iac PR #120 removed the
  `homelab-plan` reviewer requirement for PR branches, then a saved Terragrunt
  plan applied that single environment update.
  The source is `github-iac/Stuhlmuller/repositories/terragrunt.hcl`; its
  focused reconciler verifies both boundaries before and after apply.
- **Risk:** Main jobs receive production credentials without another human
  checkpoint; merged-code review and branch protections remain the boundary.
- **Next step:** Keep credentials environment-scoped and review PR plans before
  merge.

- **Status:** blocked by organization policy and authority
- **Area:** dependency security
- **Evidence:** Organization security configuration `249879` enforces disabled
  dependency graph and Dependabot alerts for this repository. Repository-level
  enablement returns HTTP 422, and the current operator token has `read:org`
  but not `write:org`.
- **Risk:** Renovate cannot consume GitHub vulnerability alerts, so known
  vulnerable dependencies may not produce security-fix pull requests.
- **Next step:** An organization owner should attach a scoped security
  configuration that enables dependency graph and Dependabot alerts for
  `Stuhlmuller/homelab` while leaving Dependabot security updates disabled.

- **Status:** transport and Octelium login verified; application setup pending
- **Area:** Dispatcharr / NFS ownership and access
- **Evidence:** The UID/GID correction produced a healthy three-container web
  Pod and ready PostgreSQL StatefulSet on 2026-08-27. Declaring the API-normalized
  PVC template type returned Argo CD to `Synced/Healthy`. An in-Pod HTTP check
  returned `200` while the protected hostname returned `503`. On September 6,
  Entra login reached Dispatcharr `0.29.0`; first-run setup rejected the
  forwarded public IP. A loopback-only authenticated port-forward allowed the
  read-only setup check. PostgreSQL has no accounts/admins, channels or streams
  and no configured provider beyond the default custom M3U seed. The user
  confirmed the app was never configured. No account was created during these
  checks.
- **Risk:** The service is reachable but first-admin/provider setup and
  functional use remain incomplete.
- **Next step:** Complete human-owned first-admin setup through the documented
  loopback tunnel, then verify protected account login and
  provider/EPG/channel/playback behavior. Preserve both claims and the upstream
  setup-IP restriction. See [Dispatcharr](../workloads/application-notes.md#dispatcharr).

- **Status:** mitigated; hardware diagnosis pending
- **Area:** Acer control plane / storage integrity
- **Evidence:** On 2026-08-25, two OpenClaw image modules on `acer` contained
  bit-flipped source bytes. The API server also could not decode the
  `clustersecretstores.external-secrets.io` CRD or decrypt obsolete Argo CD
  Helm history revision `v6` and generated `media-postgres-arr-env`, preventing
  CRD and Secret informer sync. The incident repair recovered the affected records and rescheduled OpenClaw
  away from `acer`; desired state keeps it excluded. Future corruption requires
  a new evidence-backed recovery change and verified off-node snapshot. On 2026-09-02, the current
  control-plane configuration restored authenticated Talos access without a
  reset. A consistent 61,505,568-byte etcd snapshot at revision `36011142` was
  copied off `acer` before the reviewed Octelium Talos DNS SAN was applied and
  verified without a reboot.
- **Risk:** Other image layers or etcd records may be damaged, and the single
  control-plane node remains a cluster-wide failure domain.
- **Next step:** Test or replace `acer` memory and system storage before
  allowing workloads to schedule there again. Keep current Talos credentials
  and recurring etcd backups outside the public repository.

- **Status:** mitigated; local database storage still required
- **Area:** Octelium / access recovery
- **Evidence:** On 2026-07-29, an NFS-backed `octelium-postgres` stall made the
  public login origin return HTTP 502 while repeated CLI retries accumulated
  15 disconnected `homelab-owner` client sessions alongside its browser
  session. Octelium then denied new authentication at the default 16-session
  ceiling even after PostgreSQL recovered. The service catalog now declares
  core `ClusterConfig` `default` with human `maxPerUser: 32`; the canonical
  runbook applies that kind separately before the normal catalog resources.
  During the confirmed live rollout on 2026-07-29, PostgreSQL again accepted
  sockets while bounded `SELECT 1` queries timed out and the console save
  remained pending. The storage manifest now uses `SELECT 1` for readiness and
  liveness instead of the shallow `pg_isready` check. The first recovery phase
  temporarily fences the StatefulSet at zero replicas without deleting its
  retained PVC; the follow-up restores one replica on the new revision. That
  fresh pod stalled again on `acer`, while earlier node-level NFS evidence
  showed millions of write timeouts there and almost none on the ZimaBoards.
  Desired state now pins only `octelium-postgres` to `zimaboard-1`. Live
  verification then caught the same retained NFS claim query-stalling again on
  `zimaboard-1`; the SQL liveness probe correctly marked the pod unready. The
  runtime liveness window is now 90 seconds so this failure restarts instead of
  leaving Octelium authentication unavailable for 30 minutes.
- **Risk:** The larger ceiling restores recovery headroom but does not make the
  QNAP NFS path reliable; another retry storm could still fill 32 sessions.
- **Next step:** Review durable block storage with an explicit Talos volume,
  Kubernetes storage path and verified restore before changing placement. Keep
  availability alerts active and diagnose renewed probe failures against the
  recorded storage evidence.

- **Status:** fix staged; rollout verification pending
- **Area:** observability / retained CronJob failure alerts
- **Evidence:** The September 2026 audit found the default `KubeJobFailed`
  expression still alerting for retained backup failures after later successful
  runs. The repository replacement in
  `clusters/homelab/apps/prometheus/job-prometheusrules.yaml` requires an actual
  observed failure before a newer success of its unique CronJob controller.
  Namespace and creation checks prevent unrelated owners or recreated names
  from establishing recovery; missing metrics leave failures eligible.
- **Risk:** Observation history is limited to the configured 15-day retention.
  Missing or coarse history can preserve an alert until another successful run.
  The dedicated five-minute group bounds scan frequency; the 15-minute firing
  hold begins after detection at a group evaluation.
  Suspension alone does not establish recovery, including the retired UPnP path.
- **Bounded validation:** On September 7, the refreshed branch passed 39
  promtool cases and 18,872 rendered policy checks. Local chart comparison
  preserved all other fields across 79 objects, including the current memory
  requests and 15-day retention. Read-only Prometheus queries used a five-second
  server timeout: owner selection passed in 0.04 seconds; the first history
  query returned HTTP 422 without a retained error body, so its cause is
  unclassified. One repeat at the same evaluation time passed in 2.78 seconds.
  The final expression, with recording rules inlined and never installed,
  passed in 3.93 seconds and retained three UPnP failures. These bounded reads
  preceded the final namespace/Job-name aggregation fix, whose duplicate and
  target-turnover cases first failed against the old expression and then
  passed. The history query and recovery joins are unchanged. These reads do
  not establish sustained rule-evaluation cost; verify that after rollout.
- **Next step:** After Argo CD reconciliation, verify one healthy replacement
  rule, recovered backup alerts cleared, and later or unrecovered failures still
  present. Keep retained Jobs and independent backup-staleness alerts. See
  [Homelab Audit — 2026-09-04](audit-2026-09-04.md) and [Validation Gates](validation-gates.md).

- **Status:** fixed; direct availability alert retained
- **Area:** observability / kube-state-metrics
- **Evidence:** Read-only checks on 2026-07-19 showed all four expected nodes
  `Ready`, and the kube-state-metrics endpoint exported `kube_node_info` for
  each node. Prometheus nevertheless reported the target as `up == 0`, spent
  10.000 seconds on each scrape, and ingested zero samples. Both the minimum
  and maximum target state were zero across the full 15-day retention window.
  The previous Grafana inventory query used `or vector(0)`, converting this
  telemetry outage into a false report that all four machines were missing. A
  read-only Prometheus query on 2026-08-27 returned
  `up{job="kube-state-metrics"} == 1` for `10.244.1.114:8080`; the only down
  targets were kubelets for the NotReady nodes `10.1.0.200` and `10.1.0.202`.
- **Risk:** A scrape-path recurrence could again hide real node or workload
  state, but the direct availability alert now reports that failure separately.
- **Next step:** Keep the availability alert and inventory health guard. If the
  target drops again, diagnose the Prometheus-to-exporter path before changing
  scrape configuration.

- **Status:** fixed
- **Area:** networking / DNS
- **Evidence:** Read-only checks on 2026-07-19 showed that the configured
  Cloudflare Family resolvers (`1.1.1.3` and `1.0.0.3`) returned `0.0.0.0` and
  `::` for a required Prowlarr indexer while standard Cloudflare DNS returned
  its public IPv4 addresses. Prowlarr general HTTPS egress remained healthy,
  proving the connection refusal came from DNS sinkholing rather than TLS,
  IPv6, or workload egress. `platform-dns` now uses `1.1.1.1` and `1.0.0.1`.
- **Risk:** cluster DNS no longer receives Cloudflare Family malware and adult
  category filtering. Silent category sinkholes are incompatible with required
  media indexers and can present as application transport failures.
- **Next step:** keep explicit public resolvers and monitor CoreDNS errors. If
  category filtering is required later, introduce a reviewed allow/deny policy
  with observable denial behavior instead of switching the shared resolver back
  to an opaque sinkhole response.

- **Status:** `affine-postgres` and `n8n-postgres` restored;
  `media-postgres`, Prowlarr, Radarr, and Sonarr cutovers validated; open for
  other NFS workloads
- **Area:** storage / database recovery
- **Evidence:** Read-only inspection on 2026-07-19 found simultaneous probe
  failures across NFS-backed workloads on multiple healthy Kubernetes nodes.
  `media-postgres` remained in crash recovery longer than its liveness window,
  so kubelet repeatedly terminated it with exit code 137 before it could become
  ready. Prowlarr then returned PostgreSQL connection-refused errors while Argo
  CD still reported the app healthy. The QNAP NFS exports and RPC services were
  reachable when checked after the initial stall. The repository now gives
  `media-postgres` a 30-minute startup window and a 120-second termination grace
  period. A recurrence on 2026-07-20 affected NFS-backed workloads across three
  nodes. `media-postgres`, `n8n-postgres`, and `octelium-postgres` recovered
  after kubelet restarts, but `affine-postgres` entered more than 130 restarts
  and then failed to open `postmaster.pid` with `Permission denied`. AFFiNE's
  first recovery phase set the StatefulSet to zero replicas without modifying
  its PVC; Argo CD then reported the Application synced and healthy, the pod was
  absent, and the retained claim remained bound. The second phase uses a
  repository-owned, early-wave Sync hook to remove only the fenced stale lock
  before restoring one replica. Argo recreates a failed hook before retrying. A
  completion marker on the declared PostgreSQL claim makes later runs read-only
  after the first successful recovery, and a fresh claim safely skips removal.
  The restore configuration tolerates 30 minutes of startup or liveness
  failures and grants 120 seconds for shutdown. Live rollout validation at
  `d7268376` captured the hook removing the stale lock and writing its marker;
  PostgreSQL then completed crash recovery, became ready with zero restarts,
  retained pgvector `0.8.1` and the committed settings, and returned AFFiNE to a
  synced, healthy Argo CD state. HTTPS, native-client CORS, server discovery,
  and the anonymous-workspace denial checks all passed. The incident-only hook
  was removed from steady-state desired state after those checks. Read-only
  inspection on 2026-07-24 confirmed another broad recurrence:
  `media-postgres` had restarted 148 times in four days, Deluge's app and
  Gluetun containers had restarted 669 and 413 times in ten days, and Radarr
  had restarted 147 times in three and a half days. Sonarr and Prowlarr had
  zero restarts in their current pods but logged repeated PostgreSQL connection
  refusals and read timeouts. Prometheus recorded about 22,465 I/O-wait
  task-seconds for `media-postgres`, 11,062 for Radarr, 5,677 for Deluge, 5,141
  for Sonarr, and 2,476 for Prowlarr over the preceding 24 hours, with no media
  container OOM events. The NFSv3 client statistics shared by the affected
  mounts on `acer` recorded 7,732,718 WRITE RPC timeouts and roughly 69 seconds
  of average write execution time over the mount lifetime, compared with 12
  and 24 WRITE timeouts and roughly 46 and 87 milliseconds average execution
  time on `zimaboard-0` and `zimaboard-1`. Deluge's VPN metric was healthy
  99.8% of the last 24 hours while daemon RPC health was only 65.3%; its
  previous app instance stalled during `/config` ownership initialization
  before the liveness probe restarted it. All affected persistent volumes
  target the QNAP at `10.1.0.2` over NFSv3.
  A new recurrence on 2026-07-29 provided a 20-second kernel mount-stat delta:
  311 `media-postgres` NFS writes completed with about 26.9 seconds average
  queue time, 8.1 seconds RPC round-trip, and 35.0 seconds execution per write.
  PostgreSQL readiness failed immediately before Prowlarr timed out and then
  received connection refusals. Concurrent probe failures affected NFS-backed
  workloads on `acer`, `zimaboard-0`, and `zimaboard-1`, while every node
  remained Ready and physical NIC error counters stayed at zero. Desired state
  uses `media-postgres-local` on an `acer`-pinned volume with real SQL probes.
  Verified nightly logical backups retain 14 days on NFS; the declared recovery
  overlay fences database writers and the schedule before restore. Prowlarr
  runs on `zimaboard-0` with its retained config claim. These placements remove
  the observed control-plane NFS path from active PostgreSQL I/O but do not
  establish independent backup or node-failure tolerance.
  Read-only inspection on 2026-08-01 found Radarr independently
  `CrashLoopBackOff` with 785 restarts because its NFS-backed
  `/config/config.xml` was empty. The local-config Deluge replacement remained
  healthy with zero restarts, 17 torrents, and successful Sonarr connectivity,
  separating this recurrence from the completed Deluge cutover.
  On 2026-08-03, `n8n-postgres` entered `CrashLoopBackOff` and failed to open
  its NFS-backed `postmaster.pid` with `Permission denied`; n8n then failed
  database initialization and its public callback returned HTTP 503 `no healthy
  upstream`. Argo CD remained synced, ExternalSecrets remained ready, and the
  Kubernetes nodes and QNAP RPC services were reachable. Read-only node-side
  inspection found no PostgreSQL process or other PVC consumer; `pgdata` was
  mode `0700` with UID/GID `65534`, while `postmaster.pid` was a zero-byte mode
  `000` file with the same owner. Phase one fenced the StatefulSet at zero
  replicas without modifying its retained claim, while adding 30-minute startup
  and liveness windows plus 120 seconds for shutdown. Live validation at
  `e9f42313` confirmed Argo CD synced and healthy, desired/current replicas
  `0/0`, the old pod, process, and cgroup absent, no other claim consumer, and
  the original PVC still bound to the same volume. Live phase-two validation at
  `6c6f1182` confirmed the completion-marked hook succeeded, its durable marker
  existed, the same PVC remained bound, PostgreSQL completed crash recovery
  with zero restarts, SQL returned `1`, n8n became ready, and its internal and
  public checks returned HTTP 200 and 404 instead of 503. The incident-only
  hook is now removed from desired state; the explicit retained claim and
  hardened probes remain.
  Read-only inspection on 2026-08-03 reconfirmed the zero-byte file and found
  four valid built-in backup archives; the newest, dated 2026-07-27, contains a
  complete config with one API key plus the expected PostgreSQL and auth tags.
  The 81 MiB config tree is small relative to the 13.89 GB available on
  `zimaboard-0`. Desired state now declares guarded Radarr and Sonarr recovery
  into retained local storage, preserves both NFS claims, and schedules verified
  14-day archives back to NFS. Read-only inspection on 2026-08-27 found both
  Applications `Synced`, both local claims `Bound`, and successful backup Jobs
  through 2026-08-25. Their current degraded health follows the separately
  tracked `zimaboard-0` outage, not a reopened config cutover.
  Live Prometheus queries also confirmed kube-state-metrics healthy and exposed
  last-success timestamps for all four media backup CronJobs. Deluge, Radarr,
  and Sonarr were roughly 40 hours stale; `media-postgres-backup` remained
  current at roughly 17 hours. Grafana desired state now alerts after 30 hours
  and treats a missing last-success series from an established CronJob as stale.
- **Risk:** probe hardening and local config cutovers cannot make the remaining
  shared media and backup paths responsive. The same NFS failure domain affects
  unrelated workloads across the cluster. The nominal local-disk RPO is 24
  hours, but the actual RPO is the age of the newest verified set and can be
  older. n8n can recur until the shared storage failure is corrected.
- **Next step:** Inspect QNAP pool, disk,
  NFS-service, and network history because the same failure domain still affects
  other NFS-backed workloads. Verify recovery clears each stale-backup alert
  after its next successful Job.

- **Status:** fixed; kubelet fallback retained
- **Area:** monitoring / PostgreSQL availability
- **Evidence:** Read-only validation on 2026-07-20 found Prometheus reporting
  `up{job="kube-state-metrics"} == 0` with a scrape `context deadline exceeded`,
  even though the kube-state-metrics pod and EndpointSlice were ready and a
  local port-forward returned metrics. Ztunnel recorded inbound HBONE
  connections from the correctly identified Prometheus service account to the
  kube-state-metrics pod timing out with zero bytes transferred. The new
  `homelab-postgres-unavailable` Grafana rule therefore uses kubelet
  `prober_probe_total` readiness counters, which live Prometheus queries
  confirmed for `affine-postgres-0`, `media-postgres-0`, `n8n-postgres-0`, and
  `octelium-postgres-0`. The healthy expression returned no series, while a
  simulated missing pod returned a labeled alert instance. The later
  `media-postgres-local-0` rollout was validated. On 2026-08-27, Prometheus
  reported `up{job="kube-state-metrics"} == 1`, confirming that the primary
  workload-metrics path is restored.
- **Risk:** A future scrape regression could suppress kube-state-metrics-backed
  rules, while the kubelet readiness fallback continues protecting PostgreSQL.
- **Next step:** Keep both the direct scrape alert and PostgreSQL kubelet
  fallback. Treat a future `up == 0` as transport regression before changing
  workload alert expressions.

The PostgreSQL rule now covers AFFiNE, n8n and media PostgreSQL. Its current
[evaluation contract](monitoring-resource-requests.md#postgresql-readiness-alert)
also checks stalled success counters and excludes the retired Octelium target.

- **Status:** mitigated; 30-minute rollout validation passed
- **Area:** AFFiNE / storage I/O
- **Evidence:** The operator reported that QNAP responsiveness returned several
  minutes after AFFiNE, its PostgreSQL database, and Redis were scaled to zero.
  The previous Redis desired state added two persistence paths that AFFiNE's
  official deployment does not use: AOF with an NFS `fsync` every second and an
  RDB snapshot after 1,000 changes in 60 seconds. AOF rewrites and RDB snapshots
  can rewrite the full Redis dataset. The deployed mitigation now uses a
  node-local `emptyDir` for Redis, retains the former NFS claim unmounted, and
  paces/compresses PostgreSQL checkpoint and WAL writes. During the 2026-07-16
  rollout, AFFiNE stayed synced, healthy, and restart-free for more than 30
  minutes. Redis reported AOF and RDB persistence disabled. The `acer` NFS
  client averaged about 4.2 RPC/s, 0.49 writes/s, and 0.27 commits/s with no
  retransmissions; wired QNAP latency remained sub-millisecond with no packet
  loss.
- **Risk:** Redis is now ephemeral, so a pod or node restart can discard cache
  entries and queued work. PostgreSQL remains durable on the QNAP and still
  needs normal backup and latency monitoring.
- **Next step:** keep the mitigation and retained, unmounted former Redis claim
  until the rollback window closes. Track remaining operator-to-wired latency
  under the separate networking finding below.

- **Status:** open
- **Area:** networking / storage access
- **Evidence:** Read-only checks on 2026-07-13 isolated the remaining NAS
  slowness to the router/AP-to-wired-switch path. From the operator Mac,
  `10.1.0.1` averaged about 4 ms while the QNAP and every wired Talos node
  averaged roughly 600-1,100 ms. From `zimaboard-0`, the QNAP averaged 0.85 ms
  and `zimaboard-1` averaged 0.62 ms, but the router averaged 271 ms. A 64 MiB
  memory-only TCP transfer from the Wi-Fi operator Mac to a wired Talos node
  took 70.4 seconds (about 7.6 Mbit/s), while a wired pod read an existing QNAP
  file at 108 MB/s. Talos node NIC counters showed 1 Gbit/full-duplex links
  without meaningful errors, and cluster NFS traffic was nearly idle after
  OpenClaw stopped. AFFiNE,
  AFFiNE PostgreSQL, and AFFiNE Redis were temporarily scaled to zero by an
  explicit operator-requested `kubectl scale`; OpenClaw was also held at zero,
  but the cross-uplink latency initially remained. The operator later reported
  that QNAP responsiveness returned after AFFiNE had been off for several
  minutes. That timing correlates the recovery with AFFiNE shutdown, but the
  fast wired NFS benchmark and slow router boundary still leave the original
  gateway-path symptom unexplained. The 2026-07-16 AFFiNE rollout reproduced
  mild cross-uplink jitter while NFS remained nearly idle: the Mac saw the QNAP
  and `acer` rise together to roughly 40 ms while the router stayed near 4 ms,
  but `acer` continued reaching the QNAP in about 0.2-0.3 ms. This isolates the
  remaining symptom from AFFiNE's Redis and PostgreSQL storage activity. On
  2026-07-18 the Mac measured 30-60% packet loss to every wired Talos node and
  the QNAP while the router remained at 0% loss. During the same incident,
  public sites returned Cloudflare 524 errors and `cloudflared` repeatedly
  failed QUIC handshakes with `no recent network activity`. The GitOps
  mitigation now uses cloudflared automatic transport selection and permits
  TCP/7844 so public HTTP traffic can fall back to HTTP/2. The emergency
  rollout also exposed a circular recovery dependency: the local Kubernetes
  API had 70-80% packet loss, the homelab GitHub Actions runner was offline,
  and policy-bot could not approve the PR. A bounded GitHub-hosted recovery
  attempt could not publish `kubernetes-api.ci` because authenticated Octelium
  gRPC calls through Cloudflare lost their trailers, so no Argo CD operation
  was submitted. A later 2026-07-18 sample deteriorated to 100% loss from the
  Mac to `acer`, while the Xfinity gateway remained at 0% loss; the QNAP and
  worker nodes still lost 60-80% of packets. The Mac's `en0` counters showed
  no errors or collisions during the same interval, further isolating the
  fault to the gateway-to-wired-segment path rather than the operator host.
  The August 2026 recovery manifest now declares bounded, primary-network
  fallbacks on `acer` for the Octelium control paths, CI API, and 18 additional
  public WEB Services; it does not grant `acer` the native
  dataplane label.
- **Risk:** traffic that crosses between the router/Wi-Fi side and the wired
  homelab appears to hang even when the NAS and wired switch fabric are healthy.
  Operator SMB access can still be slow, and the same failure can block both
  the normal PR approval path and remote GitOps recovery. OpenClaw was restored
  on 2026-07-19; its separate read-storm risk remains tracked below.
- **Next step:** inspect the router/AP-to-switch uplink negotiation, utilization,
  error/drop counters, spanning-tree state, patch cable, and switch ports.
  Restore reliable UDP/7844 so long-lived Octelium gRPC streams remain on QUIC;
  HTTP/2 fallback preserves basic public access but is not the preferred steady
  state. Validate the declared emergency replicas through direct Pod probes and
  the public end-to-end gate. The durable path remains a correctly sized third
  dataplane worker; the `acer` fallback is incident-only.

- **Status:** mitigation staged; root-cause diagnosis open
- **Area:** agent runtime / storage
- **Evidence:** Before OpenClaw was stopped on 2026-07-13, `acer` sustained about
  3,850 NFSv3 reads per second and 206 Mbit/s of receive traffic. Process-level
  counters attributed roughly 33 MiB/s of physical reads to
  `openclaw-gateway`; AFFiNE, PostgreSQL, Deluge, and other sampled NFS-mounted
  containers were nearly idle. OpenClaw's read-only `memory status` command
  timed out while this activity continued. After OpenClaw was restored on
  2026-07-19, its gateway stopped accepting loopback connections for 22 seconds:
  Kubernetes recorded six readiness timeouts from 17:33:01-17:33:23 UTC, then
  OpenClaw's health monitor released a stale `Memory Dreaming Promotion` session
  and the gateway recovered at 17:33:27 UTC. A 2026-07-26 read-only inspection
  found the app had 584 restarts in seven days because exec probes were failing
  with `OCI runtime exec failed` / `setns` errors even while logs showed normal
  gateway startup. The app and proxy now use native HTTP probes through the
  proxy so kubelet no longer depends on container exec, while probe success
  still requires the loopback gateway to return an HTTP response. A TCP probe
  of the proxy listener was rejected because it could succeed before the proxy
  discovered that the upstream gateway was unavailable. Read-only inspection
  on 2026-09-02 confirmed an active restart loop, not historical counters: the
  Pod reached 279 app restarts and 180 liveness-triggered kills, while readiness
  had timed out more than 3,000 times. A bounded comparison found `/`,
  `/healthz`, and `/readyz` timing out together; the app used 1.13 CPU cores and
  647 MiB, below its 1.5-core and 4 GiB limits. Previous-container logs showed
  Kubernetes send SIGTERM during recovered main-session work and OpenClaw exit
  cleanly. Desired state now preserves the ten-second readiness window but
  extends liveness from three to 36 ten-second failures, bounding an actual
  restart at about six minutes instead of repeatedly killing recoverable work.
- **Risk:** hot OpenClaw gateway state, memory indexing, or workspace scanning
  on the QNAP-backed PVC can amplify storage pressure and obscure independent
  network faults.
- **Next step:** roll out the liveness change through GitOps and require 24
  hours without a restart increase. If the app stays unready for the full
  six-minute window or restarts again, capture the recovered session, gateway
  log, NFS counters, and CPU profile before changing the threshold further.
  Keep durable agent state on the PVC, but move any rebuildable hot index,
  cache, or watcher-heavy state to pod-local storage if the read storm returns.

- **Status:** open
- **Area:** agent runtime / Codex diagnostics
- **Evidence:** On 2026-08-13, a minimal Codex turn reproduced the gateway
  stall after the sandbox error was fixed. The per-agent `codex-home` was 8.7
  GiB on NFS: `logs_2.sqlite` was 5.7 GB and its WAL was 2.2 GB. During a fresh
  turn, Codex read 2.2 GB in 22 seconds while cgroup memory climbed from 1.1 to
  1.6 GB; gateway probes then timed out and liveness restarted the app.
  Moving only SQLite exposed a second startup backfill over 5,651 native Codex
  sessions. Repository desired state now mounts the whole per-agent Codex home
  from a `2Gi` pod-local `emptyDir` while leaving durable OpenClaw state on the
  PVC. On 2026-08-22, the shared Nix store alone measured `2.7Gi`; the old
  `3Gi` app limit then evicted the pod while its replacement reproduced the
  same base footprint. Desired state now requests `5Gi` and limits `6Gi`,
  reserving the separately capped `2Gi` Codex runtime while retaining headroom
  for writable-layer and log overhead.
- **Risk:** Codex-native threads, indexes, caches, and diagnostics reset with a
  pod replacement. OpenClaw retains its own session history and OAuth profile.
- **Validation:** PR #672 rolled out at commit `d858083b`. The pod-local Codex
  home was 109 MiB, a minimal turn returned `OPENCLAW_OK` in 7.3 seconds, and
  the ready pod retained zero restarts. Read-only inspection on 2026-08-27
  confirmed the live Deployment requests `5Gi`, limits `6Gi`, and its last
  ready Pod had zero restarts before the separately tracked worker outage. On
  2026-08-28, the replacement restarted 16 times and last exited `137`; memory
  then rose from `530Mi` to `5.36Gi` in seven minutes while all user containers
  reached `6.51Gi` on the `7.58Gi` worker, immediately before kubelet telemetry
  stopped. Desired state now sets the app memory limit to `4Gi`, deliberately
  preferring an app OOM over starving node services.
- **Next step:** recover `zimaboard-1` with current authenticated Talos access,
  inspect kernel and kubelet logs, identify the memory-growth path, and retain
  the `4Gi` cap until 48 hours of healthy measurements prove safe headroom.

- **Status:** open
- **Area:** agent runtime / sandboxing
- **Evidence:** On 2026-07-19, restored OpenClaw cron runs reported that
  `agents.defaults.sandbox.mode=non-main` requires Docker, but the workload has
  no Docker command or sandbox backend. The affected nested cron lanes failed
  rather than falling back to the embedded backend. On 2026-08-13, a direct
  agent request failed with the same error while the gateway, OAuth profile,
  secrets, pod, and public route were healthy. Repository desired state now
  sets the sandbox mode to `off` because the workload has no supported backend.
  The 2026-08-29 audit confirmed from the
  [v2026.7.1 sandbox source](https://github.com/openclaw/openclaw/blob/v2026.7.1/docs/gateway/sandboxing.md)
  that OpenClaw supports Docker, SSH, and OpenShell. Talos provides no Docker
  daemon to this pod, and the repository declares neither a dedicated SSH target
  and trust material nor an OpenShell account/runtime. The same audit removed
  the floating Discord-plugin fallback:
  bootstrap now installs only the exact image-version official external package
  from npm into pod-local storage, without ClawHub or a floating fallback, and
  fails startup if it is unavailable or incompatible. Unused app credentials
  and persistent state were also removed from the bootstrap and proxy containers.
- **Risk:** agent execution is contained by the Kubernetes workload, not an
  OpenClaw sandbox. Non-main and scheduled work can access resources available
  inside the pod, including the persistent workspace, operator toolbox, and
  mounted application credentials. The service account token is disabled and
  ingress is restricted, but workload egress is not restricted.
- **Next step:** provide and validate dedicated SSH or OpenShell sandbox
  capacity, or another upstream-supported backend, before enabling `non-main`.
  Do not expose a Talos/container-runtime socket to OpenClaw. Egress enforcement
  also remains blocked by the flannel limitation tracked in GitHub issue #784.

- **Status:** open
- **Area:** CI/CD identity
- **Evidence:** the August 2026 remediation inventories the active consumers
  and declares four exact environment subjects in the operator unit:
  `homelab-plan`, `homelab-production`, `github-iac-plan`, and
  `github-iac-production`.
- **Risk:** the live GitHub OIDC trust boundary is broader than this
  repository's declared consumers while wildcard subjects remain applied.
- **Next step:** after the two `github-iac` environments and workflows are
  protected, keep this finding open until an administrator conditionally
  imports the existing role, applies the single-role saved plan, verifies live
  IAM contains only these subjects, and confirms approved plan/production jobs
  in both repositories can assume the role while a non-environment branch job
  cannot.

- **Status:** fixed
- **Area:** agent runtime
- **Evidence:** OpenClaw runs on an NFS-backed PVC where files can appear as
  `nobody:nogroup`; PR #296 configured workspace scratch paths and Git
  safe-directory state in pod bootstrap. Read-only inspection on 2026-08-27
  found the live bootstrap init completed successfully and the last Pod reached
  `2/2` Ready with zero restarts.
- **Risk:** future agent work can hit Git ownership checks or brittle cleanup
  paths if runtime setup drifts from the PVC ownership model.
- **Next step:** keep `GIT_CONFIG_GLOBAL=/data/openclaw/gitconfig`, the
  safe-directory entries, and `/data/openclaw/workspace/.openclaw/trash` in the
  bootstrap contract.
- **Status:** fixed
- **Area:** agent runtime
- **Evidence:** Rodman requires Claw to sign all commits. The current OpenClaw
  image lacks `gpg` and `ssh-keygen`; PR #297 configured pod bootstrap to
  provide a persistent SSH signing helper and key. The same 2026-08-27
  inspection confirmed that bootstrap completed successfully.
- **Risk:** unsigned commits weaken auditability for agent-authored
  infrastructure changes.
- **Next step:** keep `commit.gpgsign=true` and verify future Claw branch
  commits show a good SSH signature before push.
- **Status:** fixed
- **Area:** CI/CD
- **Evidence:** Active ruleset `14700233` allows only squash merges and requires
  signatures on `main`. GitHub signs the generated squash commit; read-only API
  inspection on 2026-08-27 verified the active `main` tip had a valid GitHub
  PGP signature.
- **Risk:** weakening either the squash-only or required-signature rules would
  reopen the mainline audit gap.
- **Next step:** keep both rules enforced and verify their live ruleset state
  during future GitHub policy changes.

- **Status:** fixed
- **Area:** CI/CD
- **Risk:** deleting a Terragrunt unit can otherwise leave remote-state-backed
  cloud or Kubernetes resources orphaned while reviewers assume post-merge apply
  cleaned them up.
- **Next step:** keep deleted-unit cleanup in the CI path: generate a temporary
  empty Terragrunt unit at each deleted path, rely on `IaC/root.hcl` to target
  the original backend key, list the remote-state resources, and apply the saved
  destroy plan before applying the current checkout.
- **Status:** fixed
- **Area:** CI/CD
- **Risk:** using only the immediately preceding push could let a failed apply's
  units fall out of every later affected set; scanning all reachable history on
  manual dispatch also re-raised unrelated historical findings.
- **Next step:** keep `actions: read` on the apply job and fail closed when no
  trustworthy successful base exists, so an unknown deleted-unit range is never
  checkpointed as successfully applied.

- **Status:** mitigated; automatic approval expiry pending
- **Area:** CI/CD
- **Evidence:** GitHub issue #781 records that push-triggered production jobs
  accumulated behind `homelab-production` review. The protected apply is
  dispatch-only and rechecks current `main` before credentials or live work.
- **Risk:** GitHub's native environment and concurrency queue cannot expire an
  approval-waiting job against a strict SLA or safely distinguish it from an
  active apply.
- **Next step:** if automatic expiry is required, host a GitHub App deployment
  protection rule outside the homelab with a durable lease; until then,
  dispatch only when a reviewer is ready to approve.

- **Status:** fixed
- **Area:** CI/CD / NOFX recovery
- **Evidence:** The retired `Break Glass NOFX Recovery` workflow applied the
  shared `aws-ssm-parameters` unit and used a concurrency lane separate from
  production apply. The existing protected `Terragrunt Apply` dispatch already
  accepts one validated `argocd_app` and uses the production concurrency lane,
  so the duplicate workflow was removed.
- **Risk:** a supposedly narrow recovery could otherwise rotate or update
  unrelated workload parameters concurrently with another production apply.
- **Next step:** reconcile NOFX with `argocd_app=nofx` on the protected
  `Terragrunt Apply` workflow; manage shared parameters only through the normal
  production apply.
- **Status:** open
- **Area:** secrets / CI/CD
- **Evidence:** the August 2026 remediation changes the bootstrap module to an
  OpenTofu 1.11 ephemeral `aws_ssm_parameter` read and Kubernetes
  `data_wo`/`data_wo_revision` write. Provider schemas for AWS `6.56.0` and
  Kubernetes `3.2.1` support that path without persisting decrypted values. It
  also removes the root-level implicit `-out plan.out`, forbids saved plans in
  the working tree, cleans intentional CI plans on exit, and withholds live
  plan/apply/diagnostic details from public GitHub surfaces.
  Terraform policy now permits only this exact write-only Secret contract and
  runs positive and unsafe-negative Rego tests in the normal Conftest gate.
- **Risk:** decrypted External Secrets AWS provider credentials could otherwise
  be exposed to anyone or anything with access to OpenTofu state, plan caches, or
  CI artifacts.
- **Next step:** Verify the applied write-only Secret contract and review the
  exact backend object's retained versions for credential exposure. Track IAM
  access-key rotation with a matching committed revision bump; do not infer
  historical-state sanitization from the current module source.
- **Status:** open; first AppProject tranche and Kiali tailnet bypass fixed
- **Area:** platform service / GitOps
- **Evidence:** the `homelab-workloads` AppProject limits the first four
  verified ordinary workloads to three namespaces, two source repositories,
  and no cluster-scoped resources. Platform controllers, namespace-owning
  apps, cluster-scoped storage apps, and later-tranche workloads remain in the
  cluster-capable `homelab` project. `n8n-postgres` also remains there because
  its `CreateNamespace` and managed metadata contract reconciles the
  cluster-scoped `automation` Namespace. n8n is the first app-template workload
  hardened with its upstream UID/GID `1000`, `RuntimeDefault` seccomp, no
  privilege escalation, and no Linux capabilities. Kiali's anonymous UI is
  now reachable by humans only after Octelium authentication; its direct
  Tailscale path was removed.
- **Risk:** these are reviewability, reconnaissance, and lateral-movement risks
  that are larger than a single safe patch.
- **Next step:** stage namespace ownership transfers before migrating
  namespace-owning workloads, migrate the next zero-cluster-resource tranche,
  and harden remaining compatible app-template values independently.
- **Status:** fixed
- **Area:** infrastructure supply chain
- **Evidence:** The Terragrunt catalog release tag `0.4.0` was verified with
  `git ls-remote` as commit `19df2cb291eef0084cafb85bed644dcdb082108c`, and
  the bootstrap/Entra units now pin module sources to that immutable commit.
- **Risk:** mutable or retargeted module tags can change infrastructure module
  code outside this repository's review path.
- **Next step:** keep remote Terragrunt module sources pinned to immutable
  commits, or vendor the module before using a mutable release tag again.
- **Status:** fixed
- **Area:** platform service / Pod Security
- **Evidence:** June 2026 security audits found namespaces using weak
  `audit`/`warn` Pod Security labels. The fixes keep required
  `enforce: privileged` exceptions for Deluge VPN, Istio ingress, Octelium,
  Octelium client, Tailscale, and the host-networked GitHub Actions runner,
  and require repo-owned namespaces to
  set `audit` and `warn` to `restricted` through Conftest.
- **Risk:** privileged audit/warn labels hide workloads that could run under a
  tighter profile or accidentally expand the exception blast radius.
- **Next step:** continue splitting the Deluge VPN privilege exception into a
  dedicated namespace once the media workloads can stay restricted.
- **Status:** fixed
- **Area:** workload reliability / Deluge
- **Evidence:** On 2026-06-15 UTC, Deluge was Kubernetes-ready and Argo CD
  `Synced/Healthy`, but `deluged` was repeatedly crashing with
  `libtorrent::libtorrent_exception: invalid type requested from entry`.
  `deluge_daemon_rpc_healthy` was `0` until the documented
  `session.state` recovery restored `/config/session.state.bak` and archived
  the broken state file as `session.state.broken-20260615T040836Z`. On
  2026-07-24, Deluge reported zero loaded torrents even though
  `/config/state` still contained 14 `.torrent` files and a 37,454-byte
  `torrents.fastresume`. Both the live `torrents.state` and its backup were
  only 80 bytes. The two retained `torrent-recovery-20260720` archives
  preserved all 14 metadata files but their 2,287-byte catalogs each referenced
  only one torrent, so neither was a complete rollback source. The daemon
  logged `Bad shutdown detected` followed by `Finished loading 0 torrents`.
  The startup wrapper validated `/config/session.state`, which holds libtorrent
  session settings, but did not validate or restore
  `/config/state/torrents.state`, which is the actual Deluge torrent catalog.
  During recovery validation, the still-running daemon rewrote the live catalog
  and fast-resume file to one entry, but nine retained `state-*.tar.xz`
  snapshots still held all 14 fast-resume records. After the guarded recovery
  rollout, a short NFS/RPC stall caused three 12-second liveness failures and
  Kubernetes killed the otherwise recoverable app container with exit code
  137. The restart then traversed the entire root-squashed `/config` tree in
  LinuxServer's recursive ownership hook, producing hundreds of rejected
  `chown` calls before Deluge reloaded all 14 torrents and resumed downloads.
  The recovered snapshot marked only three entries complete; 11 pointed at
  `/downloads/incomplete`, including nine shown as queued, even though all 11
  had complete-root files matching every expected file count and byte size.
- **Risk:** Abrupt node or daemon loss can still interrupt libtorrent writes,
  and the retained local config remains tied to the `zimaboard-0` system disk.
- **Resolution:** guarded startup recovery now treats an empty
  `torrents.state` as invalid when `.torrent` files exist. It requires matching
  fast-resume records from the live file or a retained archive plus
  `/downloads`-scoped save paths before atomically restoring fast-resume data
  and rebuilding the catalog, and it archives the pre-recovery files. Runtime
  liveness now allows the same 30-minute recovery window as startup, and the
  wrapper skips the futile recursive ownership hook. Deluge reloaded all 14
  torrents and resumed downloads after the observed restart. The guarded
  operator reconciliation adopts exact-size complete-root files without
  replacement and makes libtorrent hash-check them before trusting completion.
  Its guard resumes verified entries and pauses hash failures instead of
  redownloading them. The active config volume now uses retained local storage
  on `zimaboard-0`; the initial guarded cold copy took 4 minutes 6 seconds for
  roughly 5.2 MB and retained the NFS claim for nightly archives. The
  replacement loaded all 17 torrents with no error-state entries or container
  restarts.
  This removes the recurring QNAP config stall from the daemon, probe, and
  catalog paths while keeping shared media on the NAS. Steady-state startup
  replaces LinuxServer's broad ownership hook with a non-recursive ownership
  assignment on the local config root, preserving clean bootstrap while
  avoiding a repeated scan and the futile root-squashed downloads `chown`. The
  first scheduled NFS archive,
  `20260731T103003Z.tar.gz`, completed and passed archive listing validation
  before the migration-only mount was removed from the app pod.
  On 2026-08-02, Gluetun then accumulated 11 clean Kubernetes-initiated
  restarts while its internal health loop could not pass traffic through
  `198.54.129.62`. The source AirVPN hostname had changed to
  `198.54.129.125`, but the completed `config-wireguard` init container had
  resolved it only once when the pod started. The resolver now runs in
  Gluetun's startup wrapper, so every sidecar restart rebuilds the normalized
  profile with the current DNS answer. Unused public-IP discovery is disabled
  to stop permission errors while clearing `/tmp/gluetun/ip`.
  Live rollout validation at merged revision `ea35c590` resolved the profile to
  `198.44.133.70`, returned Argo CD to `Synced/Healthy`, and left replacement
  pod `deluge-76c8959f9d-sx289` Ready with zero restarts after more than two
  minutes. VPN and daemon health were both `1`, all 17 torrents loaded with
  zero errors, and the pod mounted only `deluge-config-local` and
  `media-downloads`. The 2026-08-02 scheduled backup also completed and
  validated archive `20260802T103004Z.tar.gz`.
  Roughly three hours later, another VPN health failure exposed a restart
  bootstrap loop: Gluetun had changed the pod resolver to its own
  `127.0.0.1`, then Kubernetes restarted the container and the wrapper tried to
  resolve AirVPN before that local DNS server existed. Gluetun exited with
  `failed to resolve WireGuard endpoint hostname`, accumulated nine restarts,
  and left Argo CD `Progressing`. The wrapper now passes only the profile's
  client keys and IPv4 address to Gluetun's native AirVPN provider. Gluetun
  owns server selection, so container recovery no longer needs pre-start DNS
  or the removed writable normalized-profile volume.
  The first native-provider rollout at revision `a8093bf3` exposed one parser
  defect: splitting the profile on every `=` removed the WireGuard key's
  base64 padding. Revision `be8977d0` instead keeps everything after the first
  delimiter. After Argo CD exhausted the failed revision's bounded retries, it
  applied the correction without a manual refresh. Replacement pod
  `deluge-54dcf44bbd-hstck` reached Ready with zero restarts, Argo CD returned
  to `Synced/Healthy`, VPN and daemon health were both `1`, and all 17 torrents
  loaded with zero errors. Its only PVCs are `deluge-config-local` and
  `media-downloads`; the old NFS config claim and generated VPN-profile volume
  are absent.
- **Next step:** keep the guarded startup, native AirVPN provider, and verified
  nightly archives; use the documented restore path if corruption recurs.

## November 2, 2026: worker pressure during LiteLLM rollout

Read-only inspection at 02:59 UTC found `zimaboard-2` still Ready=Unknown
(last full kubelet status 02:39:20), while the other three nodes were Ready.
Authenticated Talos remained reachable with the same boot ID; kubelet health
checks timed out. The 1,792 MiB node had roughly 48–52 MiB available and severe
memory/I/O pressure. Exact old and new LiteLLM Pod cgroups consumed about
869 MiB combined during RollingUpdate. Both had zero memory requests; no OOM
counter or matching OOM log established a kill. The timing supports a rollout
pressure correlation, not a proven sole root cause.

The same hardened gateway revision recovered automatically on `acer`, Ready
with zero restarts and about 539 MiB resident memory. Runtime checks confirmed
zero effective/bounding capabilities, NoNewPrivs, seccomp filtering and no
ServiceAccount token mount. This verifies Phase 1 controls, not the #844
24-hour/caller acceptance or Phase 2 writable-path requirement.

Issues #775, #793 and #785 remain open. Prepare a measured gateway memory
request and placement correction; coordinate capacity with #1656, which moves
PostgreSQL only. A current reviewed node-recovery path and its preconditions
are required before any reboot or drain. No live cleanup, reboot or credential
change occurred. Hold #1805's Descheduler repair until readiness/capacity
preflight is restored; keep its existing eviction guards.
