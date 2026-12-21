# Tasks: Mutable References and Automatic Image Digests

**Input**: Design documents in `specs/20261117-050238-mutable-image-digests/`

**Prerequisites**: `spec.md`, `plan.md`, `research.md`, `data-model.md`,
`contracts/enrollment.md`; requirements and ownership reviews completed.

Tests below are required by the specification's observable acceptance outcomes
and provider ownership clarification. They are not optional implementation mirrors.
All paths are repository-relative. `[P]` indicates independent files only;
maintain one writer per branch and serialize shared-file edits.

## Phase 1: Setup

- [x] T001 Record installed binary/provider/chart availability, current branch/base and reviewed checklist state in `specs/20261117-050238-mutable-image-digests/checkpoint.md`; use existing tools and report unavailable capabilities without bypassing the sandbox.

## Phase 2: Foundation

- [x] T002 Define typed enrollment inputs in
  `IaC/terragrunt-catalog/modules/argocd-application-image-updater/variables.tf` and update
  `specs/20261117-050238-mutable-image-digests/contracts/enrollment.md` with exact names: unique aliases,
  tagged image names, Helm/Kustomize mappings, exact repository-relative owned `source_paths` and paused
  state; preserve the constraint "No digest, semver-update policy, wildcard application selection, Git
  credential or write-back branch input is accepted."

**Checkpoint**: Exact inputs and negative acceptance fixtures exist. No live
enrollment or broad source ownership change is permitted.

## Phase 3: US1 — Follow the selected mutable reference (P1)

**Independent test**: Native CR output retains the declared tag, selects exactly
one Application and uses digest strategy with Argo CD write-back; a selector
change changes the CR while Git source branches remain declarative.

- [x] T004 [US1] Implement native per-Application ImageUpdater CR construction in `IaC/terragrunt-catalog/modules/argocd-application-image-updater/main.tf`, including exact selector, digest strategy, image mappings and native pause fields; validate against the pinned v1.3.0 CRD without introducing committed resolved workload digests.
- [x] T005 [P] [US1] Correct chart-supported controller settings in `clusters/homelab/apps/argocd-image-updater/values.yaml` and `clusters/homelab/apps/argocd-image-updater/paused-config.yaml`; remove Git API commit/write-back assumptions, reuse registry references, and render chart 1.3.1 to prove the settings are effective.
- [x] T006 [US1] Prepare the explicit controller registration in `IaC/homelab/us-west-2/apps/argocd-image-updater/terragrunt.stack.hcl` and update `IaC/homelab/us-west-2/apps/argocd-image-updater/stack.hcl`; permit an idle controller only after existing image/chart/access prerequisites pass, otherwise retain the staged state and record the concrete blocker without enrolling a guessed workload.

## Phase 4: US2 — Preserve runtime hashes during registration (P1)

**Independent test**: With actual provider 3.2.1, controller B survives an unrelated
registration apply; a between-plan/apply change either survives or rejects the
apply. Nonimage settings and deliberate selectors continue changing.

- [x] T009 [US2] Implement `kubernetes_manifest.this` in
  `IaC/terragrunt-catalog/modules/argocd-application-image-updater/main.tf` with identical existing state
  identity/encryption/normalization, literal image-collection lifecycle ignores, matching computed fields and
  non-forced conflicts; reject every configured runtime override collection, including empty or image-only
  seeded lists, and unsupported source topology; live controller-only collections remain preserved through
  computed fields.
- [x] T010 [US2] Select the opt-in module only for explicit enrollment in
  `IaC/terragrunt-catalog/units/live/argocd-app/terragrunt.hcl`; default module and historical backend keys
  remain unchanged, and intentional selector changes stay outside ignored collections; seed default `sources`
  only if neither source form is supplied and test actual unit rendering for single-source and unchanged
  default inputs; preserve `image_update_handoff` in rendered inputs for policy while selecting the default
  module, reject active+handoff combinations, require handoff paused=true and absent configured runtime
  collections, and do not pass handoff-only metadata as an undeclared default-module variable.

## Phase 5: US3 — Protected delivery and explicit recovery (P1)

**Independent test**: Workflow validation rejects protected-ref writes or bypasses;
legacy candidate validation still runs before normal protected PR delivery.
Documented transitions preserve one owner and distinguish readiness from updates.

- [x] T015 [P] [US3] Document exact enrollment, selector changes, pause, declarative removal handoff,
  recreation and recovery in `openwiki/guides/argocd-image-updater.md` and
  `clusters/homelab/apps/argocd-image-updater/README.md`, including reserved override collections, unsupported
  inputs, provider race behavior and no manual live patching; show exact Renovate package/file rules,
  provenance prerequisites and the three-reconciliation pause/default-omission/reenrollment source-edit
  handoff with `image_update_handoff`, and separate permanent-removal override replacement; existing
  configured arrays require prior ordinary-owner migration, never copying a digest into code for the supported
  temporary handoff.

### Policy ownership completion (US3, appended IDs preserve earlier references)

## Phase 6: Cross-cutting validation and delivery evidence

- [x] T017 Run the applicable formatting, native HCL/provider, CR/Helm/Kustomize, legacy image-automation, actionlint, wiki and Spec Kit checks listed in `openwiki/runbooks/feature-validation/mutable-image-digests-validation.md`; save exact results and unavailable-check reasons in `specs/20261117-050238-mutable-image-digests/checkpoint.md` and reconcile the quickstart with actual commands.
- [ ] T018 Deliver through protected PR checks/merge and declared registration paths, recording PR/head,
  actual deployment evidence or blockers in `specs/20261117-050238-mutable-image-digests/checkpoint.md`;
  verify idle-controller health if activated, keep actual workload A-to-B acceptance pending until an
  operator-selected mapping exists, and do not close issue #1846 as runtime-complete without that evidence.

## Dependencies and execution order

T001 → T002 → T003 establish shared inputs and fixtures. US1 T004–T007 then
creates controller/CR support. US2 T008–T011 depends on the typed inputs and
integrates the opt-in module; source delivery with enrollment must wait for its
provider acceptance, including omitted-collection history and temporary handoff.
T010 completed after the provider-evidence correction with seven shared-unit
renders and positive/negative default-module handoff cases. US3 T012–T015 can be implemented independently of provider
work after the input contract exists, but shared test-file edits are serialized.
T019 follows T002/T003 and runs before T020; write T021 failing fixtures before
T019/T020 implementation and re-run them after both. T019–T021 complete the
FR-009 ownership correction. These appended IDs are scheduled here by dependency,
not numerical order. T016 follows all story changes including T019–T021; T017 follows wiring/documentation; T018 follows
successful checks and separate convergence, including T023 registration guard correction. A blocked external acceptance is
recorded as pending, not a checked runtime test.

Parallel opportunities: T005 can proceed alongside T004 in different files;
T012 can proceed alongside T008/T009 only if the shared test file has no other
writer; T015 can proceed alongside T013/T014. These are optional schedules, not
instructions to create additional workers. Within US2, keep module edits and
unit integration sequential; independent source-backed review can run in parallel.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001–003, FR-013 | T002–T007, T010 |
| FR-004–006, SC-007 | T003, T008–T011, T015, T019–T021, T023 |
| FR-007 | T012–T014, T018 |
| FR-008 | T005, T007–T008, T015, T017 |
| FR-009 | T003, T009, T012, T014, T016, T019–T021 |
| FR-010 | T004, T008, T015, T021, T023 |
| FR-011 | T001, T006–T008, T011, T017–T018 |
| FR-012 | T002, T005–T006, T013, T017–T021 |

## Implementation strategy

Use bounded completed turns: foundation plus US1 configuration, then US2
ownership/provider acceptance, then US3 and cross-cutting checks. A minimal
source increment may prepare an idle updater without enabling workloads, but
runtime enrollment is not an MVP until ownership preservation passes. Run
read-only analysis before implementation and append-only convergence after
implementation. Route design failures back to planning rather than loosening
requirements. Keep custom checklist markers reviewer-owned.

## Phase 7: Convergence

## Phase 8: Convergence

- [x] T026 Integrate origin/main 8b37fe41 without losing native updater or
  Uptime Kuma/AdGuard changes. Resolve the feature pointer to this feature,
  retain both validation sections and fixture inputs, and run affected apply,
  offline static, secret and documentation checks. Leave the uncommitted merge
  ready for parent-owned signing and protected delivery.

- [x] T027 Reconcile the enabled updater with the Uptime Kuma catalog: replace
  the stale suspended entry with active workload coverage using the existing
  Prometheus deployment-health pattern. Update catalog assertions and operator
  documentation, preserve exclusion/freshness policy, and run the full offline
  suite plus scoped lint. Depends on T026 integration.
