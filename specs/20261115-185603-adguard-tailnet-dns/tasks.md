# Tasks: AdGuard Tailnet DNS

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [contract](contracts/dns-and-admin.md),
[quickstart](../../openwiki/runbooks/feature-validation/adguard-tailnet-dns-validation.md). Custom review 24/24; built-in checklist 16/16.

Tests below are required by FR-013/017/019 and the reviewed plan, including
negative cases for consequential cutover guards. New behavioral fixtures precede
their implementation. Paths are repository-relative. All tasks initially pending;
a checkbox requires actual evidence. Never edit requirements-review markers from
implementation. Follow existing task ownership/protected PR skills for delivery.

## Phase 1: Setup

- [X] T001 Refresh main, confirm existing issue/branch ownership and inspect available Nix/runtime tools and current prerequisite health; record exact baseline and any unavailable
  validation in `specs/20261115-185603-adguard-tailnet-dns/checkpoints/implementation.md` without replacing the isolated worktree.

## Phase 2: Foundational delivery and contracts

These tasks establish the image, credential and registration boundaries.
Source preparation and fixtures may proceed while T003 publication runs; they do
not prove publication. T031 source review and a draft PR may proceed after T030
while publication is pending. T003 must pass before marking that PR ready or any
consuming-source merge at T032. No application registration/apply or DNS change
is authorized by source-only completion.

- [X] T004 Add generated `/homelab/adguard/admin-password` and exact ESO reader grant in `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl`; enforce “32
  characters, <=72 UTF-8 bytes; exact reader grant; never output values” and cover the declaration with existing SSM module tests.
- [X] T005 Add shared app registration at `IaC/homelab/us-west-2/apps/adguard/stack.hcl` and `terragrunt.stack.hcl`, using homelab-workloads/automation and the five reviewed
  dependencies; generate/inspect Application without broadening AppProject or namespace access.

## Phase 3: US1 — Direct filtering service (P1)

**Goal**: A correctly configured, directly queryable filtering resolver.
**Independent evidence**: Runtime fixture first; live direct UDP/TCP acceptance
at T036. This story alone does not switch global DNS.

- [X] T010 [US1] Implement `clusters/homelab/apps/adguard/init-config.py` to validate schema 34, “exactly one nonempty bcrypt user; no plaintext password,” resolve the fixed
  cluster-local private resolver, and atomically write mode-0600 JSON-compatible YAML; fail closed on malformed input, ambiguous address or failed resolution.
- [X] T011 [US1] Create `clusters/homelab/apps/adguard/externalsecret.yaml` with OnChange/revision-driven bcrypt rendering, guarded password length, default ad filter/daily
  refresh, explicit general/private upstreams, empty fallback and disabled querylog/statistics/discovery; mount files without runtime credential environment variables.
- [X] T012 [US1] Create `clusters/homelab/apps/adguard/deployment.yaml`, `pvc.yaml` and `kustomization.yaml` with Recreate/non-root/NET_BIND_SERVICE-only profile, no token mount,
  ambient opt-out, bounded probes/resources, writable config and 1Gi retained nfs-default work cache; enforce “One writer; retained claim; failed refresh preserves usable cache.”
- [X] T013 [US1] Create `clusters/homelab/apps/adguard/service.yaml` and `networkpolicy.yaml` for DNS-only operator LoadBalancer and separate ClusterIP admin service; declare
  intended peers and document actual external enforcement limitations.

## Phase 4: US2 — Tailnet DNS adoption support (P1)

**Goal**: Reviewed helper and acceptance interfaces for the later global switch.
**Independent evidence**: Fixture validation of cutover and client-mode contracts;
actual tailnet/system-resolver outcome is deliberately delayed to T037–T039 until
US3/US4 and live direct acceptance are complete.

- [X] T020 [US2] Add DNS cutover expectation fixtures under `IaC/terragrunt-catalog/modules/tailscale-access/` for one observed AdGuard global nameserver, override enabled and
  exit-node use while preserving full split DNS/MagicDNS/search paths; do not put a placeholder address into active `main.tf` before T037.

## Phase 5: US3 — Private administration (P2)

**Goal**: Authenticated private HTTPS UI without public routing.
**Independent evidence**: Route/render/auth fixtures followed by live UI checks at
T036; no global DNS switch needed to test this story.

- [X] T022 [US3] Add private AdGuard router/backend in `clusters/homelab/apps/traefik/routes.yaml`, its approved-name annotation in `values.yaml`, and matching private resolver
  allowlist in `clusters/homelab/platform/tailnet-dns/values.yaml`; keep the route/name/view contract synchronized.

## Phase 6: US4 — Recovery and rollback (P2)

**Goal**: Recover effective configuration and restore prior DNS even when AdGuard
is unavailable. **Independent evidence**: Isolated restore and rollback eligibility
fixtures; no destructive live outage is required.

- [X] T028 [US4] Document state reconstruction, protected credential custody, retained cache, explicit rollback CLI and offline-AdGuard recovery in
  `clusters/homelab/apps/adguard/README.md`, `openwiki/guides/storage-nfs.md` and `openwiki/guides/application-recovery.md`; distinguish recovered behavior from backup existence.

## Phase 7: Integration, delivery and functional acceptance

These tasks complete all stories in dependency order. They remain pending when
source tests pass but live prerequisites or required operator access are absent.

- [X] T029 Update `openwiki/workloads/inventory.md`, `openwiki/runbooks/tailnet-ingress.md`, `openwiki/architecture/storage-and-state.md`, `openwiki/guides/secrets-aws-ssm.md` and
  `openwiki/operations/validation-gates.md` with actual app, credential, storage, validation and client limitations; preserve generated wiki artifacts.
- [X] T030 Run all new fixture/render/runtime checks and affected existing route/DNS/SSM/targeted-apply/OpenWiki checks plus relevant HCL formatting/plans from
  `openwiki/guides/validation-runbook.md`; record exact results and material limits in `specs/20261115-185603-adguard-tailnet-dns/checkpoints/validation.md`.
- [X] T031 Review the complete app diff for FR coverage, secret safety and executable cutover/rollback guards; prepare a bounded draft PR and delivery evidence with image
  publication explicitly pending until T003 passes in `specs/20261115-185603-adguard-tailnet-dns/checkpoints/delivery.md` without claiming unfinished runtime acceptance.
- [ ] T033 Refresh live prerequisite health and diagnose the observed Traefik Application Progressing discrepancy; if a source correction is required, deliver it through its owning
  code path and tests before AdGuard apply; record evidence and dependency disposition in `specs/20261115-185603-adguard-tailnet-dns/checkpoints/delivery.md` without bypassing
  preflight.
- [ ] T035 Verify the online AdGuard device identity and Service address, then record private evidence in `specs/20261115-185603-adguard-tailnet-dns/checkpoints/runtime.md`; use
  the declared operator credential path when access is missing.
- [ ] T037 After T036, replace the global DNS entries with the observed AdGuard IPv4 and override/exit-node flags in `IaC/terragrunt-catalog/modules/tailscale-access/main.tf`;
  preserve all unrelated DNS fields, run T020 tests and deliver the narrow cutover PR through protected merge with prior-policy capture referenced in
  `specs/20261115-185603-adguard-tailnet-dns/checkpoints/cutover.md`.
- [ ] T040 Run separate speckit-converge against the implemented task list and current spec/plan, resolve any appended work through additional implementation/convergence turns,
  then update issue #1842 and the existing tracker only after required functional evidence is complete; save final disposition in
  `specs/20261115-185603-adguard-tailnet-dns/checkpoints/converge.md`.

## Dependencies and implementation strategy

```text
T001 -> T002 -> T003
T002 -> T004/T005 -> T006 -> T007
T007 -> US1 (T008..T015)
US1 -> US2 source (T016..T020), US3 (T021..T024), US4 (T025..T028)
all source -> T029 -> T030
T030 -> T031 (source review / draft PR)
T003 + T031 -> T032 (ready / protected merge) -> T033..T036
T036 -> T037 -> T038 -> T039 -> separate convergence T040
```

US2 appears in priority order but its live activation is intentionally in the
final phase: US3 authenticated access and US4 rollback are prerequisites to
switching all client DNS. Within source work, T026 depends on T017 and T025;
T024 depends on T015/T022/T023. T027 depends on T010–012 and T023. Source changes
that share files are sequential, never concurrent writers.

The initial T001–T002 source increment is complete and T003 publication is
running. After the dependency correction is analyzed, prepare T004–T007 source
while monitoring that same publication run. Keep the app branch unmerged until
T003 passes. MVP is directly tested US1 plus its necessary private admin/recovery
support; no global cutover until the final dependency gates pass. Continue in
coherent story increments and retain exact task/test/checkpoint evidence.

Parallel opportunities: only T008/T009 are marked [P] because their independent
fixture files can be authored together after foundation. US2 client fixtures and
US3 route fixtures may be inspected concurrently, but editing shared checker or
runtime-fixture files stays sequential. US4 rollback and restore tasks also share
those files; no parallel writer example applies. This task list does not itself
request additional agents.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 | T002–007, T012, T030–034 |
| FR-002 | T008–009, T012–015, T035–036 |
| FR-003–004 | T009–011, T015, T036 |
| FR-005–006 | T008, T011, T013, T021–024, T036 |
| FR-007 | T004, T010–012, T023, T027–028, T036 |
| FR-008 | T014–017, T035–038 |
| FR-009–011 | T016–020, T022, T037–039 |
| FR-012 | T018–020, T037–039 |
| FR-013–014 | T015–019, T024, T036–039 |
| FR-015 | T016–017, T025–026, T028, T037–039 |
| FR-016 | T008–012, T023–024, T029–030 |
| FR-017 | T027–028, T036 |
| FR-018 | T024, T028–029, T039 |
| FR-019 | T029–040 |

SC-001 maps to T009/T015/T036; SC-002 to T018–019/T038–039;
SC-003 to T015/T021–022/T036/T039; SC-004 to T023–024/T036;
SC-005 to T027/T036; SC-006 to T030–040. All story outcomes need live receipts,
not merely source-file presence or unchecked fixture descriptions.

## Phase 8: Convergence

## Phase 9: Convergence

## Phase 10: Convergence

## Phase 11: Convergence

- [X] T044 Document practical domain-based blocking limits, same-domain ads/content tradeoffs, and browser/application encrypted-DNS bypass prerequisites in
  `clusters/homelab/apps/adguard/README.md`, linked from `openwiki/runbooks/tailnet-ingress.md`, per FR-018 (partial); preserve explicit macOS/exit-node verification limits and do
  not promise all ads are removed.

## Delivery review corrections

- [X] T046 Reconcile AdGuard source with the merged Uptime Kuma ownership/catalog and shared route/apply policies; retain both applications, add exact AdGuard readiness coverage to
  the exhaustive catalog, and validate affected guards before draft delivery.

- [X] T047 Deliver the `bind.dnsutils` devShell addition as a prerequisite before the final AdGuard publication receipt, preserving the byte-identical publication bundle across
  consumer delivery; run the exact-main scoped publisher after that toolchain source is merged.

## Phase 12: Endpoint Identity and Acceptance Evidence

**Goal**: Match the connected client to the exact Service-owned proxy and bind
functional acceptance to fresh identity observations. Fixtures do not establish
normal-client DNS or authorize cutover.

- [X] T052 Keep supported direct/client/cutover/recovery commands and exact device identity requirements in `clusters/homelab/apps/adguard/README.md` and
  `openwiki/workloads/inventory.md`, distinguishing source validation from actual acceptance.
- [ ] T053 Run affected identity, cutover, recovery and documentation checks from `openwiki/guides/validation-runbook.md`, retaining exact outcomes and unavailable-tool limitations.
- [ ] T055 Track owner-run current-main Mac acceptance in `checkpoints/runtime.md`: verify exact identity, direct UDP/TCP/admin, required replacement/recovery and ordinary
  system-resolver/private/MagicDNS behavior, with actual exit-node evidence or an explicit limitation. Complete T036 before DNS application and retain T039 client acceptance.

Coverage: FR-020 maps to T048–T049 and T052–T055; FR-021 maps to T048–T055 with
T036–T039; SC-007 maps to T048–T051, T053 and T055. Preserve one writer and existing
credential boundaries. Missing private receipts remain outstanding.
