# Tasks: Retire Public App Subdomain DNS

**Input**: Design documents in `specs/005-retire-public-app-dns/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [cutover contract](../../openwiki/runbooks/feature-validation/retire-public-app-dns-cutover.md), [quickstart.md](../../openwiki/runbooks/feature-validation/retire-public-app-dns-validation.md)

**Tests**: Include focused safety tests because this feature deletes live DNS records and the plan requires mocked Cloudflare and preflight coverage.

**Organization**: Work is grouped by user story. Source delivery and the guarded live cutover are separate tasks; no public record deletion is part of a source test.

## Phase 1: Setup (Existing Path)

**Purpose**: Confirm the fixed migration snapshot and the current guard before changing code.

---

## Phase 2: Foundational (Shared Retirement Set)

**Purpose**: Establish one validated 26-name public deletion set while retaining all 29 current private answers.

**Checkpoint**: The preflight distinguishes public deletion targets from private resolver approvals.

---

## Phase 3: User Story 1 - Retire Public App Subdomain Answers (Priority: P1) 🎯 MVP

**Goal**: Delete only public A, AAAA, and CNAME records at the 26 approved non-apex owners after private access passes.

**Independent Test**: Mock a preview and execution, then confirm exactly the 26 owner names are queried and only their address records are removed; after live cutover, public authoritative and recursive answers are absent for those names and a concrete Cordium wildcard child.

**Checkpoint**: The guarded helper can retire the 26 exact owner names without selecting the apex.

---

## Phase 4: User Story 2 - Keep Intentional Public DNS Working (Priority: P2)

**Goal**: Preserve public apex, mail and validation records, other record types, and unrelated public names while private apex resolution remains healthy.

**Independent Test**: Mock a cutover with apex A/MX/TXT/CAA, NS/SOA, legacy, Mastodon, and other unrelated records; confirm none change, the current 29-name private checker still covers the apex, and read-only public DNS-01 readiness passes before and after live cutover.

- [X] T008 [P] [US2] Explain the preserved public zone, private apex, DNS-01 validation, and unrelated-name behavior; replace stale 27-name public-retirement wording with the 26-name boundary and keep legacy endpoints distinct in `openwiki/guides/networking-tailnet-ingress.md`, `clusters/homelab/platform/tailnet-dns/README.md`, `openwiki/guides/secrets-aws-ssm.md`, and `openwiki/guides/octelium.md`.

**Checkpoint**: Public preservation and private apex behavior are explicit and testable independently of live deletion.

---

## Phase 5: User Story 3 - Complete a Guarded and Recoverable Cutover (Priority: P3)

**Goal**: Block deletion on missing evidence or drift, support safe partial retry, and document private-only recovery.

**Independent Test**: Reject a stale 27-name evidence file, missing caller decisions, changed or incomplete records, excess TTL, or a public wildcard/CNAME/child-delegation conflict before any DELETE; allow an unchanged partial subset to resume.

- [X] T014 [P] [US3] Update exact 26-name preview, reviewed-SHA execution,
  caller evidence, previous-TTL verification, partial retry, and
  private-resolver recovery in `openwiki/runbooks/traefik-cutover.md` and
  `openwiki/runbooks/feature-validation/retire-public-app-dns-validation.md`; add
  superseded-public-cutover notices and 005 links to 004's `spec.md`, `plan.md`,
  `research.md`, `tasks.md`, `data-model.md`, `quickstart.md`,
  `contracts/cutover.md`, and `contracts/dns-publication.md`, narrowing stale
  fail-closed text to the 26 retired non-apex names while retaining the
  historical 27-name private-resolver contract.
- [X] T015 [P] [US3] Replace stale 27-name public-retirement wording with the
  26-name boundary, add the 005 cutover link, and update source-linked cutover
  and secret context through the repository OpenWiki workflow in
  `openwiki/runbooks/tailnet-ingress.md`,
  `openwiki/architecture/gitops-flow.md`,
  `openwiki/architecture/secrets-and-identity.md`, and, if its gate text changes,
  `openwiki/operations/validation-gates.md`.

**Checkpoint**: A reviewed 26-name baseline and complete private/caller evidence are required before any Cloudflare write.

---

## Phase 6: Polish, Delivery, and Live Acceptance

**Purpose**: Validate and merge the reviewed code, then execute and verify the guarded cutover from `main`.

**T017 delivery (2026-10-19):** PR #1410 merged through the protected path at
`2f94bec3f4d42b4759bfe5cab566633eaa7cb6d3`; no public DNS records were
deleted. Revalidate current `main` before the live cutover because later changes
affect the private-name inventory and readiness checks.
- [X] T026 Before T018's public-callback signoff, merge the guarded
  repository-owned retirement of unused Codex Review Helper hook `589400612`,
  run its exact-ID deletion from clean reviewed `main`, then verify the ID and
  callback path are absent while fresh Github Emergency Bot and Policy Bot
  deliveries still succeed; leave the inactive n8n workflow unpublished.

**T026 delivery (2026-10-25):** PR #1586 merged at `9380278e`; the guarded
helper removed only the unused hook. Its ID and callback path are absent.
Fresh Emergency Bot and Policy Bot deliveries returned HTTP 200; the inactive
workflow remains unpublished.

- [X] T018 From clean reviewed `main`, capture read-only Argo, resolver,
  all 29 ordinary tailnet DNS answers, the original 27 migration HTTPS routes and declared/live
  zero-replica suspensions, Fleet, Harbor node pulls, native API, Cordium
  reconnect, public callbacks, apex, and unrelated-name observations outside
  git; before deletion also verify Cloudflare authoritative delegation, Ready
  status of the `cert-manager-cloudflare-api-token` ExternalSecret and
  `letsencrypt-cloudflare` ClusterIssuer, unchanged DNS-01 solver/secret
  references in `clusters/homelab/apps/cert-manager/externalsecret.yaml` and
  `clusters/homelab/apps/cert-manager/issuer.yaml`, and Ready Traefik and Istio
  Certificates from `clusters/homelab/apps/traefik/certificate.yaml` and
  `clusters/homelab/apps/istio/certificate.yaml` using
  `openwiki/runbooks/feature-validation/retire-public-app-dns-validation.md` and
  `openwiki/runbooks/traefik-cutover.md`.

**T018 acceptance (2026-10-25):** On clean `main` `e10199f2`, Argo reported
tailnet DNS, Traefik, and Fleet Synced/Healthy. The resolver passed all
29 approved names over UDP/TCP; normal macOS DNS and the original 27 HTTPS
routes passed. Fleet setup aliases returned 404 and its enrolled iPhone checked
in after one guarded APNs ping. All four Talos nodes passed Harbor hostname
validation and previously pulled the reviewed image. Authenticated native
Octelium and Cordium calls and both surviving callbacks passed. A private
baseline preserved 51 public DNS comparisons, Cloudflare delegation, four
Ready DNS-01/certificate resources, and their source references.

**T019 preview (2026-10-25):** The current-main preview selected exactly 26
unique non-apex A records, all pointing at the reviewed private Traefik IP,
with a measured 60-second maximum TTL. The full-zone conflict and effective
authoritative-answer checks passed; the public apex and unrelated records were
outside the deletion set. The private baseline is
`~/.local/state/homelab/app-subdomain-retirement-e10199f2.json`.

- [X] T020 Record current `migrated` or `accepted_loss` decisions for every one of the 26 names and confirm the owner DNS setting, all normal-client and critical-path checks, and exact baseline in `~/.local/state/homelab/app-subdomain-retirement.json`; stop if any evidence or caller decision is missing.

**T020 evidence (2026-10-25):** The private `0600` evidence matched reviewed
`main`, recorded `accepted_loss` for every approved off-tailnet name, and
included the owner DNS setting, normal-client checks, and five critical paths.
The exact-main read-only execution preflight passed before deletion. The
completed evidence is
`~/.local/state/homelab/app-subdomain-retirement-e10199f2-completed.json`.

- [X] T021 Record the confirmed 26-owner public absence and post-change TTL/client evidence in this task record; current procedures offer read-only preparation and verification
  only.

**T021 execution (2026-10-25 06:34 UTC):** The guarded helper completed from
clean `main` `e10199f2` and read back all 26 approved owners without public
A/AAAA/CNAME records. Subsequent TTL and client receipts are in T022–T023.

- [X] T022 After the saved previous TTL from the last deletion, follow any
  child delegation and verify no effective authoritative or recursive public
  A/AAAA/CNAME answer for all 26 names and
  `dns-preflight.cordium.stinkyboi.com`; compare apex A/MX/TXT/CAA, NS/SOA,
  and unrelated public names with the private pre-cutover record, then repeat
  Cloudflare authoritative delegation, Ready
  `cert-manager-cloudflare-api-token` ExternalSecret, Ready
  `letsencrypt-cloudflare` ClusterIssuer, unchanged DNS-01 solver/secret
  references, and Ready Traefik and Istio Certificate checks using
  `openwiki/runbooks/feature-validation/retire-public-app-dns-validation.md`,
  `clusters/homelab/apps/cert-manager/externalsecret.yaml`,
  `clusters/homelab/apps/cert-manager/issuer.yaml`,
  `clusters/homelab/apps/traefik/certificate.yaml`, and
  `clusters/homelab/apps/istio/certificate.yaml`.

**T022 verification (2026-10-25):** After the 60-second TTL, 324/324 public
A/AAAA/CNAME queries were empty for the 26 owners and a concrete Cordium child
at both authoritative servers and two public recursive resolvers. All 51
preserved public DNS comparisons matched the pre-cutover baseline. Cloudflare
delegation and DNS-01 references were unchanged; the ExternalSecret,
ClusterIssuer, and both Certificates remained Ready.

- [X] T023 Recheck ordinary tailnet DNS for all 29 names, the original 27 migration HTTPS/access restrictions, critical callers, and isolated-client fail-closed behavior for sampled retired names; record results and restore private DNS only through the declared path if needed, following `openwiki/runbooks/traefik-cutover.md` and `openwiki/runbooks/feature-validation/retire-public-app-dns-cutover.md`.

**T023 acceptance (2026-10-25):** All 29 approved direct and normal-client DNS
answers and the original 27 HTTPS routes passed after retirement. Fleet health
was HTTP 200, setup aliases remained HTTP 404, and the enrolled iPhone MDM
timestamp advanced after one guarded APNs ping. A guarded Harbor pull passed on
`zimaboard-0` without reboot; authenticated native Octelium and Cordium calls
passed. Fresh Emergency Bot and Policy Bot callback deliveries returned HTTP
200. A controlled nonmutating outage probe at about 06:43 UTC blackholed an
isolated UDP resolver on `127.0.0.1` at an ephemeral port:
`nofx.stinkyboi.com`, `harbor.stinkyboi.com`, and
`dns-preflight.cordium.stinkyboi.com` timed out. All 18 A/AAAA/CNAME public fallback
queries through `1.1.1.1` and `8.8.8.8` had no answer; the direct private
resolver again returned `100.99.16.74` for all three. This proves the sampled
resolver-failure and public-DNS boundary, not OS automatic failover or a
physical off-tailnet client's behavior.
Emergency deliveries also intermittently returned HTTP 500 at GitHub's client
deadline before and after deletion; monitor callback latency separately.

**Checkpoint**: The source is merged, the public 26-name retirement is observed after cache expiry, preserved public DNS still works, and private app access passes.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)** starts immediately.
- **Foundational (Phase 2)** follows setup; T003 follows the failing test T002.
- **US1 (Phase 3)** follows foundational; T005 follows T004, then T006 checks execution behavior.
- **US2 (Phase 4)** uses the US1 deletion path but its preservation fixtures and documentation can be prepared in parallel.
- **US3 (Phase 5)** uses the same 26-name set and deletion path; T011–T013 follow failing safety tests T010. Documentation can proceed in parallel.
- **Polish and live acceptance (Phase 6)** follows all source changes; T017 follows local validation, T026 precedes T018's callback signoff, T018–T020 are read-only gates, T021 is the sole public DNS write, and T022–T023 follow its last deletion and previous TTL.

### User Story Dependencies

- **US1 (P1)**: Depends on the shared 26-name set; delivers the smallest working cutover helper.
- **US2 (P2)**: Tests preservation on the US1 helper; no new runtime service or DNS publication path.
- **US3 (P3)**: Adds evidence and conflict guards to the US1 helper before live use; live deletion depends on all three stories, a merged PR, and current accepted evidence.

### Parallel Opportunities

- T008 can proceed while T007 adds preservation fixtures because the files differ.
- T014 and T015 can proceed alongside T010–T013 because the documentation files differ from the helper and tests.
- T018's independent read-only checks can be delegated, but the private evidence review in T020 remains one operator gate.

### Parallel Example: User Story 2

### Parallel Example: User Story 3

## Implementation Strategy

1. **MVP**: Finish Phases 1–3 so exact 26-name targeting and no-apex deletion are proved locally; do not execute a live deletion from an unmerged branch.
2. **Safety**: Finish US2 and US3 preservation, evidence, and pre-delete conflict checks; validate and merge the reviewed source.
3. **Cutover**: Capture a fresh private baseline and current caller evidence on clean `main`, execute only through the helper, wait the old TTL, and verify public absence plus private and preserved-public behavior.

## Phase 7: Convergence

- [X] T024 Correct the unqualified public-resolution claim for `nofx.stinkyboi.com` in `clusters/homelab/apps/nofx/README.md` and, through the native OpenWiki update workflow, `openwiki/apps/nofx.md`; distinguish the current private DNS path from public-record retirement status without claiming live deletion before T021–T023, per FR-002 and FR-010 (partial).

## Phase 8: Convergence

- [X] T025 After T022–T023 verify the live cutover, update
  `clusters/homelab/apps/nofx/README.md` and `openwiki/apps/nofx.md` through a
  reviewed follow-up PR. Use the native OpenWiki workflow when it scopes the
  update safely; if it selects unrelated paths, document that finding and
  update only the affected authored page in the same PR. State the verified
  public-record status with dated evidence; if retirement is deferred or
  incomplete, retain accurate pending/partial wording, per FR-010 (partial).

**T025 documentation (2026-10-25):** The NOFX README and authored wiki page
now state the verified public-record retirement and private route. The native
OpenWiki updater selected 907 unrelated changed paths since its prior snapshot
and modified `AGENTS.md` during planning; those unintended edits were reverted.
The reviewed follow-up uses authored-page-only wiki updates until that updater
can scope this repository change safely.
