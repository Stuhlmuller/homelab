# Tasks: Homelab uptime monitoring

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [native contract](contracts/native-api.md),
[quickstart](../../openwiki/runbooks/feature-validation/uptime-kuma-validation.md), [review](checklists/review.md).

**Prerequisites**: Requirements review 24/24 pass after R1 correction. Separate
read-only analyze must pass before implementation. All tasks start unchecked;
no implementation or delivery is implied by this document.

**Tests**: Explicitly required by spec FR-010/011 and SC-001–007. Use real pinned
Kuma for interface/storage contracts and negative fixtures for catalog and
freshness. Keep one writer/branch; checkpoints retain evidence and exact SHA.

## Phase 1: Setup

Goal: retain scope, current app inventory and ownership without changing live state.

- [x] T001 Refresh current source/live app union and lifecycle evidence in `specs/20261116-210437-uptime-kuma/inventory-evidence.md`, preserving source-only/staged/partially suspended entries and the issue #1847 ownership record.
- [x] T002 Confirm runtime test tools and existing helper-image pins in `specs/20261116-210437-uptime-kuma/research.md`; use temporary Nix packages when needed, and record actual pinned-image Node/SQLite/Python capabilities without installing runtime dependencies.

## Phase 2: Foundational image publication

Goal: publish required artifacts before any consumer reaches main. Independent
exit condition: exact catalog bundle and authenticated complete-pull receipt.

- [x] T005 Validate and deliver only the image prerequisite through protected PR merge, dispatch exact-main mirror scope, and record successful publication/full-pull run and bundle hash in `specs/20261116-210437-uptime-kuma/delivery.md`; do not merge consuming references before this receipt.

## Phase 3: US1 — See homelab availability (P1, MVP)

Goal: private authenticated Kuma with automatically configured, complete meaningful
coverage. Independent test: pinned-image login/catalog reconciliation, then live
owner access and three observations for every active monitor after delivery.

- [x] T006 [US1] Define explicit app lifecycle and monitor records in `clusters/homelab/apps/uptime-kuma/monitors.json`, reconciling T001 evidence; select each endpoint or exact shared component health signal from current source and record meaning, limits and actual source observation period.
- [x] T008 [US1] Implement native bootstrap and reconciliation in `clusters/homelab/apps/uptime-kuma/reconcile.js`: loopback init server, first-owner setup only, full-record owned-field merge, bounded acknowledgements/events, uncertain-add reread, stable description keys, pause retirement, no-op settings retention and sanitized status.
- [x] T010 [US1] Declare app-template values, service, config packaging, retained local storage and backup claim in `clusters/homelab/apps/uptime-kuma/{values.yaml,kustomization.yaml,local-storage.yaml,backup-pvc.yaml}`; set Recreate, startup/readiness, bounded resources, UID 1000, no API-token mount, loopback init and one reconciler writer.
- [x] T011 [US1] Add generated owner password to `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl` and exact secret projection in `clusters/homelab/apps/uptime-kuma/externalsecret.yaml`; preserve existing reader ownership and mount credential only into bootstrap/reconciler consumers.

## Phase 4: US2 — Trust failure and recovery (P1)

Goal: truthful app health and bounded fault transitions without disrupting any app.
Independent test: health predicates reject redirects/stale/missing signals, and a
disposable fixture transitions healthy→down→healthy within 180 seconds each.

- [x] T016 [US2] Implement read-only verify and bounded acceptance fixture modes in `clusters/homelab/apps/uptime-kuma/reconcile.js`; require three real observations, test localhost-only disposable target failure/recovery, pause only the test-owned monitor afterward and preserve existing app/monitor state.

## Phase 5: US3 — Reproducible durable monitoring (P2)

Goal: retained history and a usable, isolated recovery path. Independent test:
backup a live WAL database, restore it privately, log in and read prior history;
repeat configuration/replacement without duplicate IDs or lost observations.

- [x] T018 [US3] Complete online SQLite snapshot, integrity verification, permitted ancillary files, checked atomic archive publication and safe extraction in `clusters/homelab/apps/uptime-kuma/backup.py`; preserve passing read-only WAL/retention cases, source database and immutable archive. Restore verification is incomplete until T029 fences only its disposable clone before native startup.
- [x] T020 [US3] Complete initial backup, nightly retained backup and restore verification Jobs in
  `clusters/homelab/apps/uptime-kuma/{backup-job.yaml,backup-cronjob.yaml,restore-verification-job.yaml}` with bounded time, concurrency, node affinity and no production data mount
  on restore. Require T031 dedicated restore identity and T029 pre-start fence; declared deny-all NetworkPolicy is additional desired defense, not claimed enforcement.
- [x] T021 [US3] Update `clusters/homelab/apps/uptime-kuma/README.md` with actual reconciliation/rollout, backup schedule/retention, node/NAS limits, clone execution fencing and
  reviewed writer-fenced production recovery. Explain current network-enforcement limits, fixed image/schema acceptance and source/backup immutability; commands must match
  implemented snapshot/verify interfaces and must not offer direct production restore.

## Phase 6: Cross-cutting checks, delivery and functional acceptance

Goal: deliver reviewed source and prove requested behavior. A passing local test,
PR merge or Argo health alone does not complete the task.

- [x] T023 Update affected `openwiki/guides/argocd-app-onboarding.md`, `openwiki/guides/secrets-aws-ssm.md`, `openwiki/workloads/inventory.md`, `openwiki/architecture/storage-and-state.md`, `openwiki/architecture/secrets-and-identity.md` and `openwiki/operations/validation-gates.md`; describe current private routing without claiming stale Octelium-only requirements or touching generated wiki artifacts.
- [x] T024 Run separate source-convergence stage after implementation/checks; append any gaps to this `tasks.md` under convergence, implement them in separate turns and rerun analysis when an owning artifact changes; preserve the report in `specs/20261116-210437-uptime-kuma/checkpoint.md` without marking runtime tasks complete.
- [x] T025 Deliver consuming source through protected PR review/checks/merge, refresh exact main, run declared targeted apply with valid prerequisites and saved-plan safeguards, and record PR/run/source revisions in `specs/20261116-210437-uptime-kuma/delivery.md`; never bypass a failed check or mutate live resources ad hoc.
- [x] T027 Verify repeated reconciliation, declared GitOps replacement preserving IDs/history, first checked backup and clone-fenced native-login/history restore with unchanged archive, dedicated identity and verified pre-start postconditions; recheck deployed revision and record backup/scheduled-run evidence and limits in [issue #1847](https://github.com/Stuhlmuller/homelab/issues/1847#issuecomment-6944944618).
- [x] T028 Run final separate convergence after actual acceptance, close gaps through append-only tasks and implementation loops, update issue #1847 and `specs/20261116-210437-uptime-kuma/checkpoint.md` with final revision, coverage, receipts and truthful remaining limitations; complete only when all requested outcomes pass.

## Dependencies and bounded implementation turns

T001–002 → T003–005 → US1 (T006–014) → US2 (T015–017) and US3 (T018–021)
→ T022–024 → T025 → T026–027 → T028. Within phases, earlier shared-file changes
precede later edits; T013 depends on T006 target selection. T020 depends on T018, T019, and T029–T031 recovery proof. T029 precedes
T030; T031 follows T029 and is checked with T030. T021 and T027 require all
three repair tasks; a local network-none success is insufficient. T025 requires T005 publication evidence and source
convergence; T028 requires functional evidence, not task checkbox counts.

Suggested bounded turns: image prerequisites; catalog/bootstrap/workload;
health acceptance; backup/restore; checks/docs; source convergence; protected
delivery; functional acceptance; final convergence. Each ends in a checkpoint.
Do not bundle analysis or convergence edits into implementation.

Parallel opportunities (optional read-only review or explicitly disjoint work):
US1 T007 validator review versus T011 secret-contract review after T006; US2
predicate-fixture review versus US3 backup test design after US1. No `[P]`
markers are assigned because the delivery owner retains one writer and most
changes share integration/test files. This is not a reason to create extra
feature branches or independent deployments.

## Requirement and outcome coverage

| Requirement/outcome | Tasks |
| --- | --- |
| FR-001, SC-002/007 private access/authentication | T008–014, T017, T026 |
| FR-002, SC-001 complete classified coverage | T001, T006–007, T026 |
| FR-003, SC-004 stable reconciliation | T008–009, T014, T027 |
| FR-004/005, SC-003 meaningful/fresh health | T006–007, T015–017, T026 |
| FR-006 history/retention | T008, T014, T018–020, T027 |
| FR-007, SC-005 durable recovery | T010, T018–021, T027, T029–031 |
| FR-008 declared delivery/secret safety | T003–005, T010–014, T022, T025 |
| FR-009 narrow network permissions | T006, T013, T017, T022, T029–031 |
| FR-010, SC-006 inventory validation | T007, T015, T022–023 |
| FR-011 exact-revision functional proof | T014, T017, T019, T026–028 |
| FR-012 scope and existing observability | T001, T006, T013, T023, T026 |

## Implementation strategy

US1 is the first demonstrable slice, but full delivery includes US2/US3 and
functional proof; an empty dashboard or untested recovery is not completion.
Only mark tasks checked after evidence exists. Pinned-image tests can use
local disposable storage; production writes must remain in declared GitOps or
explicit repository-owned acceptance commands. Review decisions remain in the
review artifacts; implementation must not edit checklist markers.

## P1 restore-isolation repair tasks (append-only IDs)

These tasks implement the separately repaired design. T001–T028 retain their
identities and prior evidence. T018–T021 remain reopened; no production
NetworkPolicy-enforcer activation or other infrastructure repair is authorized
by this correction. Read-only analyze must pass before implementation.

- [x] T029 [US3] Add fail-closed disposable-clone fencing to `clusters/homelab/apps/uptime-kuma/backup.py`: verify fixed image/schema/column types and unique setting keys, capture
  private original account/auth/monitor/notification/history evidence, then transactionally pause monitors, disable notification active/default flags and maintenance, remove
  notification bindings, and upsert JSON `checkUpdate=false`, `nscd=false`, `cloudflaredTunnelToken=""`. Independently reopen and assert every postcondition and unchanged permitted
  evidence before any native spawn. Preserve source/archive unchanged; native verifier uses needSetup=false, login/read-only APIs only, fixed loopback argv and allowlisted child
  environment without inherited Node/Kuma/proxy/tunnel overrides.
- [x] T031 [US3] Add a dedicated `uptime-kuma-restore` ServiceAccount in `clusters/homelab/apps/uptime-kuma/restore-serviceaccount.yaml`, wire it in `kustomization.yaml` and
  `restore-verification-job.yaml`, and verify no token, RBAC, production-backend grants or production PVC. Render/test exact readonly backups/config/credential plus ephemeral
  writable data and fixed verify command. Keep deny-all policy but document its present enforcement limit; validate the version-bound application execution fence as the primary
  guarantee.

Repair coverage: T029/T030 cover FR-007/010/011 and SC-005; T031 covers
FR-008/009 and SC-005. T021 documents limitations; T022 runs all repair tests;
T027 validates the actual deployed fenced verifier. Source convergence and
protected delivery remain mandatory after the repair.

## Phase 7: Convergence

Source convergence found two HIGH partial gaps. T032–T033 must complete before
T022 validation is finalized and T024 source convergence is repeated, then T025
delivery. Existing publication and deployed acceptance tasks remain unchanged.

## Phase 8: Convergence

Deployment prerequisite inspection found one HIGH partial gap. Complete T034,
rerun affected T022 checks and targeted source convergence before retrying T025.

## Phase 9: high-UID policy correction

The final Kubernetes scan found three CKV_K8S_40 failures. The owning design
now requires UID/GID/fsGroup 10001. Complete T035 before final validation and
protected delivery, then repeat separate source convergence. Prior successful
UID1000 fixtures remain historical evidence, not proof of the new identity.

- [x] T035 [US1/US3] Set UID/GID/fsGroup 10001 consistently in
  `clusters/homelab/apps/uptime-kuma/values.yaml`, `backup-job.yaml`,
  `backup-cronjob.yaml` and `restore-verification-job.yaml`; preserve only the
  bounded root ownership init and change its mount-root chown to 10001:10001,
  mode 0700, without recursion. Update workload README and both pinned-image
  integration scripts, including effective-UID assertions. Prove actual pinned
  image executables/modules and projected group-readable config/credentials
  readable, owned data/scratch writable, native setup/login/reconciliation and
  persistent writes at 10001:10001. Repeat separate read-only live-WAL backup
  with attempted-write EROFS, and network-enabled fenced restore with native
  authentication/IDs/history and unchanged archive. Retain dropped capabilities,
  no privilege escalation, read-only source/root and all execution-fence checks.
  Add meaningful identity-consistency/negative coverage and rerun affected
  render/policy/Checkov gates so all three CKV_K8S_40 findings clear. Do not add
  suppressions, broad chmod, root runtime fallback, new images or live migration.
  Record exact evidence in validation-adapter.md, validation-backup.md and
  validation.md. Trace: FR-001, FR-007, FR-008, FR-012, SC-001, SC-005; plan:
  Bootstrap and reconciliation; research: High runtime UID correction;
  data-model: Runtime filesystem identity; native contract: identity compatibility.

## Phase 10: Convergence

Final secret scanning found three MEDIUM partial validation gaps: public schema
and disposable-test literals need bounded review through the existing mechanism.
Complete T036 and rerun affected T022 gates before protected delivery; this does
not change the separate high-UID T035 requirement or allow policy suppressions.

## Phase 11: Runtime convergence

Deployed acceptance identified one HIGH partial health-selection gap. Complete
T037 through protected source delivery, then repeat affected T026/T027 checks.
The observed Octelium target failure remains a truthful existing outage; no
unrelated app repair is authorized.
