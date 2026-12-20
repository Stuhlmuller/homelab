# Tasks for scanning cached workload images

**Design** [Spec](spec.md) · [Plan](plan.md) · [Research](research.md) · [Data model](data-model.md) · [Contracts](contracts/harbor.md) · [Quickstart](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md)

The upstream guide defines first-pull caching and project routing. [Harbor Configure Proxy Cache](https://goharbor.io/docs/main/administration/configure-proxy-cache/)

Each task uses a sequential ID. `[P]` marks work that can run alongside the other identified tasks after its dependencies pass. Paths are relative to the repository root unless linked locally.

## Implementation checkpoint

The implementation branch is stacked on [planning PR #2294](https://github.com/Stuhlmuller/homelab/pull/2294)
at `240e13518e150ef18859ad4222f7b323e7d1735a`. Task T001 is pending under FR-007.

Harbor Argo CD reported Healthy and Synced at `68b342bb8517dfb4fdfdc0384456499b051c7921` with the
maintenance values still selected. Core, Registry and Jobservice each had zero desired replicas.
The [PostgreSQL cutover PR #2272](https://github.com/Stuhlmuller/homelab/pull/2272) remains open.

Source implementation is authorized in draft while Harbor recovers. Keep merge, deployment and
live verification deferred. Resume T001 when the storage owner restores the normal Harbor sources
and the live recovery checks in [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md) pass.

Draft PR #2295 contains the Harbor prerequisites and protected evidence gate.
The Homepage route and its pull Secret are staged in a separate child PR.
After recovery, land and verify the prerequisites, retarget the pilot to main,
and record its cache miss before the pilot merges. The required Lint check
validates the protected pilot receipt before enrolling fleet proxy routes.

The full local gate previously stopped in the unrelated Mastodon PostgreSQL
fixture because the host could not allocate another shared-memory segment.
Harbor and Homepage focused checks passed.

## Phase 1 · Setup

- [ ] T001 Verify the restored Harbor configuration, healthy Core, Registry, Jobservice and Trivy, successful normal PostSync and authenticated API access.
  Follow recovery in [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md) and confirm the live sources match `IaC/homelab/us-west-2/apps/harbor/stack.hcl`. Begin merge, deployment and live verification after recovery.
- [ ] T002 Inventory eligible workload images with `scripts/harbor-image-inventory.py` and the owning files under `clusters/homelab/`. Include rendered defaults, init containers, hooks and generated Pods. Record owner, approved upstream digest, project, credential, activation state and rollback reference. Check bootstrap dependency chains and coordinate generated-image changes with issue #1837.

## Phase 2 · Foundations

- [ ] T003 [P] Extend `scripts/ci/harbor-images-check.py` and `scripts/ci/harbor-images-check-test.py` for canonical Docker Hub, GHCR and Quay proxy routes. Validate repository and digest against the approved upstream and reject wrong projects, unreviewed digests and bootstrap rewrites through the owning policy in `policy/kubernetes.rego` where applicable.
  Preserve existing published-image and signature checks.
- [X] T004 [P] Declare distinct proxy reader credentials using `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl` and wire them into `clusters/homelab/apps/harbor/externalsecret.yaml` and `clusters/homelab/apps/harbor/bootstrap-job.yaml`. Reuse the existing generation and rotation path.
- [X] T005 Extend `clusters/homelab/apps/harbor/bootstrap.py` to reconcile and read back project-scoped pull-only robots after verifying the private proxy projects and anonymous TLS endpoints. Extend `scripts/ci/harbor-bootstrap-test.py` for repeat reconciliation and permission drift. Depends on T004.

## Phase 3 · US1 · Start a workload with a new image (P1)

**Goal** Route one eligible workload through a private proxy and verify its first cache fill and scan.

**Independent test** An authorized metadata lookup returns 404 before rollout. The new Ready Pod pulls through its project identity, Harbor stores the digest, and Trivy reports success for the platform manifest that ran.

- [ ] T006 [P] [US1] Select the pilot using `scripts/config/harbor-homepage-images.json` and [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md). Prefer the current approved Homepage digest if eligible and uncached. For a cached digest, select another approved stateless workload with an authorized metadata 404. Record the pilot owner and rollback digest.
- [ ] T007 [US1] Prepare a separate pilot PR using `clusters/homelab/apps/homepage/deployment.yaml` and `clusters/homelab/apps/homepage/kustomization.yaml`, or the selected workload's equivalents. Keep the approved digest, point to the matching project, and declare its namespace-scoped ExternalSecret and Pod pull-secret reference. Verify rendered init and
  main container routes and credential selection. Prepare a separate GitOps-managed negative pull fixture using a valid robot against a different private proxy project and an already cached reference.
- [X] T008 [P] [US1] Document manual read-only pilot acceptance, Harbor cache absence, authenticated pull evidence, platform digest correlation, and Trivy report verification in `openwiki/runbooks/feature-validation/scan-workload-caches-validation.md`. Do not add a workflow dispatch or make findings a deployment gate.

## Phase 4 · US2 · Reassess retained images (P1)

**Goal** Refresh vulnerability reports daily through Harbor's native scheduler.

**Independent test** An existing retained digest gets a later successful report from a scheduled run while the workload revision stays constant.

- [X] T009 [US2] Add absent, already-current and changed schedule cases, and a failed readback case, to `scripts/ci/harbor-bootstrap-test.py`.
- [X] T010 [US2] Reconcile the daily native scan schedule and verify persisted type and cron in `clusters/homelab/apps/harbor/bootstrap.py`. Use the API in [contracts/harbor.md](contracts/harbor.md). Preserve the existing missing-report and SBOM backfill in `clusters/homelab/apps/harbor/scan-backfill-cronjob.yaml`. Depends on T009.

## Phase 5 · US3 · See vulnerabilities across caches (P2)

**Goal** Show critical findings and incomplete scan coverage for each proxy project.

**Independent test** Prometheus scrapes all three proxy labels. Compare counts with Harbor reports, distinguish missing reports from clean scans, and verify expired collection remains visible as a scrape failure.

- [X] T011 [P] [US3] Add all three proxy projects, empty inventories, missing and failed reports, non-image artifacts, malformed pagination and stale data cases to `scripts/ci/harbor-vulnerability-exporter-test.py`.
- [X] T012 [US3] Include the proxy projects and per-project unscanned gauge in `clusters/homelab/apps/harbor/vulnerability-exporter.py`. Preserve the critical metric and atomic publication of fresh inventory. Bump the script revision in `clusters/homelab/apps/harbor/vulnerability-exporter.yaml`. Depends on T011.
- [X] T013 [P] [US3] Add the agreed coverage gauge to `clusters/homelab/apps/grafana/dashboards/security-overview.json` alongside the existing critical findings and collector freshness. Use the project labels from [contracts/harbor.md](contracts/harbor.md).

## Phase 6 · Integration, rollout and acceptance

- [ ] T014 Update `openwiki/guides/harbor-image-mirroring.md` and `openwiki/operations/harbor-oci.md` with the cache routes, retention, daily schedule, monitoring and GitOps rollback. Include each affected doc update with its owning change.
- [ ] T015 Run `scripts/ci/static-checks.sh` and `scripts/ci/offline-checks.sh --harbor` in the Nix shell, render the workloads and plan the affected SSM unit. Deliver the prerequisites through protected PRs and verify the deployed Harbor revision using `scripts/verify-gitops.py`. Confirm proxy permissions, scanner settings, schedule readback and fresh
  five-project exporter metrics before the pilot rollout.
- [ ] T016 Run the cross-project denial fixture and remove it through its declared path after collecting the kubelet failure, as specified in [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md). Have the T008 producer record authorized cache absence immediately before the pilot merge and verify the deployed revision before and after acceptance with `scripts/verify-gitops.py`.
  Bind the Ready Pod and authenticated pull to the cached digest and completed platform Trivy report. Publish the producer artifact and verify its provenance before opening fleet PRs.
- [ ] T017 [P] Observe the next native daily run through [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md). Use the read-only execution and task query to match the scheduled execution ID, timestamps, artifact ID and successful task to the new Trivy report UUID for the retained pilot platform digest. Verify the Pod UID and deployment revision are unchanged.
- [ ] T018 [P] Compare fresh Prometheus and Grafana series with Harbor report totals for all three proxy projects via [quickstart.md](../../openwiki/runbooks/feature-validation/scan-workload-caches-validation.md) and `clusters/homelab/apps/grafana/dashboards/security-overview.json`. Record incomplete coverage and successful collection timing against the existing freshness window.
- [ ] T019 Migrate the remaining eligible workload owners under `clusters/homelab/` in protected GitOps batches after T016 passes the fleet check. Update the actual Pod producers and their managed pull secrets. Validate each batch against `scripts/ci/harbor-images-check.py` and its owning render checks. Preserve shutdowns and recovery paths, and use the documented GitOps rollback if a batch fails.
- [ ] T020 Reconcile final rendered and live inventory with the eligibility list using `scripts/harbor-image-inventory.py`. Record release revisions, coverage and outcomes from T016–T019 in the repository's task record. Recheck the fleet state and complete functional acceptance only when each story's evidence is present.

## Dependencies and execution order

T001 → T002 → T003 and T004 → T005. Complete the foundations before the story source changes. Prepare T006 and T008 independently after the foundations, then finish T007 using the selected candidate and credential contract. T009–T010 can proceed alongside pilot source changes. T011 and T013 are independent after foundations, with T012 following T011.
Complete the story source work and T014 before T015. T015 → T016. T017, T018 and T019 can proceed independently after T016, using evidence tied to the pilot revision. T020 joins their results.

| Story | Parallel work |
| --- | --- |
| US1 | Pilot selection and fleet evidence-check work can proceed independently once the project and image validation contract is set. |
| US2 | Schedule tests can proceed alongside pilot manifest and exporter changes. Coordinate the shared bootstrap and test files with T005. |
| US3 | Exporter tests and the Grafana panel can proceed in parallel using the agreed metric contract. |

## Implementation strategy

Release the Harbor prerequisites through the existing protected path. The MVP is one eligible workload with a verified authenticated cold pull and a completed Trivy report. Keep fleet changes in later batches and use the pilot evidence to unlock them. Verify daily refresh and coverage separately, alongside those batches.
