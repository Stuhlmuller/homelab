# Research decisions

## Route and first workload

**Decision.** Route approved upstream images through the corresponding private project at the workload owner. Keep the upstream repository path and digest. Harbor supports one registry endpoint per proxy project and fetches on first pull. Its seven-day default retention bounds daily coverage to retained artifacts. This feature does not extend retention.
[Harbor — Configure Proxy Cache](https://goharbor.io/docs/main/administration/configure-proxy-cache/)

**Rationale.** The existing PostSync reconciler verifies anonymous TLS endpoints, private projects, automatic scans and SBOMs. The Talos patch serves prepublished images and reaches bootstrap dependencies. A global redirect cannot express workload eligibility. Inventory manifests, rendered chart defaults, controller-created Pods, hooks and init containers
through the [inventory helper](../../scripts/harbor-image-inventory.py). Map each to its owner, upstream and rollout status. Preserve digest writeback, signature checks, recovery paths and intentional shutdowns. Coordinate any generated-image overlap with [issue 1837](https://github.com/Stuhlmuller/homelab/issues/1837).

**Alternatives considered.** Prepublishing each image cannot exercise a cache miss. A registry-wide rewrite risks a cold-start dependency. Prefer [Homepage](../../clusters/homelab/apps/homepage/deployment.yaml) as the first candidate because it has one stateless container and a readiness probe. Its current digest must still be approved and absent from the GHCR cache after recovery.

## Workload authentication

**Decision.** Reuse project-level robot reconciliation and SSM-backed ExternalSecrets. Create a distinct pull-only robot for each required proxy project. After verifying proxy registry bindings, reconcile the robots separately from standard-project creation. Distribute each credential only to consuming namespaces and reference it on eligible Pod templates.
For a multi-project Pod, use separate project-specific Secret entries, verifying credential matching through kubelet. [Existing robot logic](../../clusters/homelab/apps/harbor/bootstrap.py) · [Secret pattern](../../clusters/homelab/apps/harbor/harbor-pull-secret.yaml)

**Rationale and alternatives.** The existing homelab and mirror robots have different project boundaries. A global reader or shared administrative credential would broaden workload access. Preserve existing SSM generation and rotation ownership.

## Daily schedule and first scan

**Decision.** Extend normal Harbor PostSync to reconcile the native global daily schedule and verify the nested schedule response. Use the installed 2.15.2 API. The update handler supports both a missing schedule and an existing one. Daily scans cover all scannable projects. Retain the private historical missing-report backfill. [Schedule
handler](https://github.com/goharbor/harbor/blob/v2.15.2/src/server/v2.0/handler/scan_all.go) · [Schedule Scans](https://goharbor.io/docs/main/administration/vulnerability-scanning/schedule-scans/)

**Rationale and alternatives.** Project auto-scan handles new artifacts. Cache persistence and scan completion are asynchronous. Wait for the workload's platform report. A second CronJob would duplicate the native scheduler, and a manually triggered scan would obscure whether the cache and daily triggers work. [Proxy
controller](https://github.com/goharbor/harbor/blob/v2.15.2/src/controller/proxy/controller.go) · [Event handlers](https://github.com/goharbor/harbor/tree/v2.15.2/src/controller/event/handler/internal)

## Monitoring

**Decision.** Extend the current exporter inventory and preserve its critical-count meaning. Add a project-level gauge for scannable platform images lacking a successful report. Exclude indexes, signatures, and attestations from that coverage calculation using the existing backfill's image eligibility rules. Surface both critical findings and coverage in Grafana.

**Rationale and alternatives.** The current collector returns zero for absent and unfinished reports. Adding project names alone leaves that indistinguishable from clean coverage. The existing dashboard and alert already select project labels dynamically. Preserve complete-inventory publication, last-success time and stale-scrape failure. Measure full
collection time over five projects against the existing freshness window before changing timeouts. [Collector](../../projects/harbor-vulnerability-exporter/vulnerability-exporter.py) · [Dashboard](../../clusters/homelab/apps/grafana/dashboards/security-overview.json)
