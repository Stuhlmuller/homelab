# Tasks: Private Tailnet Service DNS

Historical task record: its 27-name public-retirement scope is superseded by
the [26-name app subdomain cutover](../../openwiki/runbooks/feature-validation/retire-public-app-dns-validation.md).
The completed checkboxes below describe the original resolver delivery.

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts](contracts/), and [quickstart.md](../../openwiki/runbooks/feature-validation/tailnet-service-dns-validation.md)

**Scope boundary**: Implement and deploy the resolver, verify its assigned tailnet IPv4 and direct DNS path, then pause for the owner to add that IP as the restricted
`stinkyboi.com` nameserver. Retain record-scope constraints and read-only public-retirement preparation; no supported write procedure is offered.

## Phase 1: Setup — publish the pinned DNS image

**Purpose**: The consuming Argo Application must not reach `main` until the exact Codeberg image is present and pullable in Harbor. The unrelated full-catalog LiteLLM failure is not a reason to bypass publication.

- [X] T002 [P] Add the Codeberg registry to the strict Talos mirror declaration in `clusters/homelab/talos/patches/harbor-mirrors.yaml` and its upstream recovery declaration in `clusters/homelab/talos/patches/harbor-mirrors-rollback.yaml`; do not apply a Talos change merely to pull the direct Harbor image.

---

## Phase 2: Foundational — reviewed name and trust boundaries

**Purpose**: Declare the only allowed publication source, tailnet access and endpoint contract shared by the user stories.

- [X] T008 [P] Admit the exact k8s_gateway OCI chart source and `tailnet-dns` destination namespace in `clusters/homelab/argocd/self-management/appproject.yaml`.
- [X] T011 [P] Add the private-DNS approval label and `coredns.io/hostname` annotation with exactly the 27 migration names to `service.private` in `clusters/homelab/apps/traefik/values.yaml`; leave Traefik HTTPS routes, Fleet denial, Harbor registry listener, and Funnel routes unchanged.

**Checkpoint**: Only one reviewed Traefik Service can publish the migration names, and the DNS proxy has an explicit tailnet trust path.

---

## Phase 3: User Story 1 — reach private apps by existing names (Priority: P1) 🎯 MVP

**Goal**: A separately hosted resolver answers the 27 approved names with the current private Traefik IPv4, preserves unrelated public names and apex non-address records, and accepts UDP/TCP 53 over Tailscale.

**Independent test**: Render the chart and namespace overlay; after GitOps rollout, query the assigned DNS tailnet IP from an ordinary tailnet client over UDP and TCP for every approved
exact name and a concrete Cordium child. Compare A answers with live `traefik-private` Service status; check approved AAAA NODATA, apex MX/TXT, unrelated public A, and representative HTTPS
routes. Normal OS lookup acceptance waits for the owner's nameserver setting.

- [X] T014 [P] [US1] Create the `tailnet-dns` namespace and supporting Kustomize source in `clusters/homelab/platform/tailnet-dns/namespace.yaml` and `clusters/homelab/platform/tailnet-dns/kustomization.yaml`.
- [X] T015 [US1] Set the pinned `4.0.0` chart's CoreDNS A/AAAA `view`, Service-only k8s_gateway watch, private label selector, LoadBalancer-status IPv4 preference, 30-second TTL/cache, public fallthrough/other-type forwarding, two stateless replicas, restrictive Pod settings, direct Harbor image digest, and Tailscale UDP/TCP 53 Service in `clusters/homelab/platform/tailnet-dns/values.yaml`.
- [X] T016 [P] [US1] Register a `main`-tracking multi-source Argo Application with Tailscale and Traefik dependencies in `IaC/stacks/tailnet-dns/stack.hcl` and `IaC/terragrunt.stack.hcl`.
- [X] T019 [P] [US1] Document bounded direct UDP/TCP queries, exact observed device identity and expected private A/AAAA answers in `openwiki/guides/networking-tailnet-ingress.md`; verify
  approved-name parity with the Traefik Service.

**Checkpoint**: The resolver can be rendered and directly verified without changing the tailnet DNS setting or public records.

---

## Phase 4: User Story 2 — register only approved names automatically (Priority: P2)

**Goal**: Reviewed route-plus-Service-annotation changes update k8s_gateway answers through its Service watch; no second per-name DNS record writer is introduced.

**Independent test**: Fixture changes that add, change, and remove a route/annotation pair pass only when both declarations agree. Unapproved Service, discovery-only Ingress, public-only route, duplicate, retired, and out-of-zone names fail. The rendered resolver watches only the selected Service; observe convergence on the first later reviewed live name change.

**Checkpoint**: A paired GitOps exposure change is the continuing approval action; DNS answer synchronization is controller-managed.

---

## Phase 5: User Story 3 — prepare safe public retirement (Priority: P3)

**Goal**: Implement a guarded, idempotent deletion path for the 27 public A/AAAA/CNAME names, with no way for the old publication mode to recreate them. Do not execute deletion in this run.

**Independent test**: Mock Cloudflare API records and cutover evidence. Before owner handoff or with missing live baseline/TTL/off-tailnet acceptance, execution fails before writes. A valid preview lists only exact approved record IDs; execution deletes/readbacks only those records, preserving unrelated names and non-address types, and a retry resumes partial deletion safely.

**Checkpoint**: Retirement code is reviewable but remains unexecuted until the owner applies the restricted nameserver and later cutover gates pass.

---

## Phase 6: Polish, delivery, and owner handoff

- [X] T026 [P] Explain architecture, DNS query behavior, on-demand tailnet-path health check, proxy recovery, restricted nameserver setting, exit-node option, record-retirement gates, cache wait, and fail-closed rollback in `clusters/homelab/platform/tailnet-dns/README.md`, `openwiki/guides/networking-tailnet-ingress.md`, and `openwiki/runbooks/traefik-cutover.md`.
- [X] T027 Refresh the affected platform inventory/topology and validation notes through the repository's native OpenWiki update path for `openwiki/workloads/inventory.md`, `openwiki/architecture/cluster-topology.md`, and `openwiki/operations/validation-gates.md`; keep generated page provenance intact.
- [X] T029 After the T007 Harbor receipt and T028 gates, merge the reviewed Application/Traefik/tooling PR into `main`, then apply `IaC/stacks/tailnet-dns/stack.hcl` through the declared Terragrunt/Argo path and inspect Application, Deployment, Pod, and Service status read-only.
- [X] T030 From an authorized client, verify the fixed DNS proxy identity, direct UDP/TCP queries and the
  UDP/TCP, 27-name, apex mail, unrelated-public, and HTTPS checks in `openwiki/runbooks/feature-validation/tailnet-service-dns-validation.md` against the actual online Service/peer IPv4. Record the verified address
  and peer identity in private rollout evidence, not as invented static values. The initial 27-name registration and offline mutation checks establish handoff evidence; observe later live
  change convergence on the first actual reviewed name change.
- [X] T031 Give the owner the verified IPv4 and restricted `stinkyboi.com` nameserver instruction from `openwiki/guides/networking-tailnet-ingress.md`, then pause before any DNS policy
  change.

T028–T030 receipt: [image publication](https://github.com/Stuhlmuller/homelab/actions/runs/39161113974),
[reviewed application](https://github.com/Stuhlmuller/homelab/pull/1384), and
[targeted production apply](https://github.com/Stuhlmuller/homelab/actions/runs/39168123702), and
[handoff checker fix](https://github.com/Stuhlmuller/homelab/pull/1388).
The direct checker and representative HTTPS requests passed from the authorized Mac, which is an untagged tailnet member. A separate member-client shell was unavailable; normal OS DNS on another client remains a post-handoff cutover check. The local Nix daemon rejected the trusted-builder cache/key policy for `nix run .#validate`; the PR's required repository and Terragrunt checks passed.
The owner confirmed the restricted nameserver was added. On 2026-10-18, normal OS A lookups from the untagged Mac returned the private Traefik address for all 27 approved names and a Cordium wildcard child. Public-record retirement remains gated by the [cutover contract](../../openwiki/runbooks/feature-validation/tailnet-service-dns-cutover.md).

## Dependencies and execution order

- **Publication gate**: T001–T005 → T006 publisher-only PR merge → T007 exact-image publication. T007 blocks T029, not local manifest work.
- **Shared foundation**: T008–T013 precede the final render/approval gates and consuming PR merge. T008, T009, T011, and T012 can be developed in parallel.
- **US1**: T014–T020 depend on the foundation; T016 and T019 can proceed alongside chart authoring, then T017/T018/T020 validate the finished source.
- **US2**: T021–T022 depend on T011 and T015, and can be implemented alongside US1 validation.
- **US3**: T023–T025 depend on the 27-name baseline and reviewed cutover contract, not on a live DNS change; their execution path stays disabled by preconditions until after T031 and later owner acceptance.
- **Delivery**: T026–T028 follow code completion; T029 requires T007 and T028; T030 requires T029; T031 requires T030. The owner-controlled DNS setting and public record retirement are subsequent work, outside this handoff.

## Parallel examples

- **US1**: Draft `IaC/stacks/tailnet-dns/stack.hcl` while `clusters/homelab/platform/tailnet-dns/values.yaml` is rendered and the direct-query procedure is documented; reconcile
  names, image, and ports before T028.

## Implementation strategy

Publish the exact DNS image first. Build the shared approval and trust declarations, then the stateless resolver and direct-check path (US1 MVP). Enforce future reviewed registration (US2)
and prepare guarded public retirement (US3). Validate and roll out through protected `main`, verify and directly query the assigned DNS proxy, then stop at the requested owner handoff. Keep
all current public application records through that pause.
