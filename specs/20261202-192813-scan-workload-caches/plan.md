# Implementation plan: Scan cached workload images

**Git branch** `2145-scan-workload-caches` · **Date** 2026-12-02 · [Feature specification](spec.md)

## Summary

After Harbor recovers, migrate eligible non-bootstrap workloads to its three existing pull-through projects. Use explicit, digest-pinned workload references. Reconcile a native daily rescan and publish scan coverage alongside critical findings. Roll out one workload first and record its cold pull and completed Trivy report before migrating a second. [Harbor
— Configure Proxy Cache](https://goharbor.io/docs/main/administration/configure-proxy-cache/)

## Technical context

The target is the Talos Kubernetes homelab, managed through Argo CD, Kustomize, Helm and Terragrunt. Harbor chart 1.19.2 provides Harbor 2.15.2 and Trivy. Reuse the Python bootstrap and exporter, External Secrets, SSM, the existing registry storage and Prometheus. Workload inputs and the schedule live in Git. Credentials stay in the existing
secret-management path. Daily coverage applies while a scannable image remains in Harbor. Retain bounded project-level metric labels and the current scrape freshness contract.

## Constitution check

| Principle | Before research | After design |
| --- | --- | --- |
| I–II. Desired state and secrets | GitOps and managed credentials required | Workload owners, Harbor PostSync and ExternalSecrets own reconciliation |
| III. Validation | Static checks and live acceptance required | Cold-pull proof precedes fleet activation, scheduled refresh has separate evidence |
| IV–V. Review and bootstrap | Preserve recovery path and PR delivery | Separate prerequisite, pilot and fleet changes. Keep Talos and registry recovery independent |
| VI–VII. Formatting and shared ownership | Use repository checks and shared interfaces | Extend the existing collector, policy checks and bootstrap. Failures return to the owning component |

Design satisfies the constitutional gates. Implementation and runtime gates remain pending.

## Project structure

| Owner | Planned change |
| --- | --- |
| `clusters/homelab/apps/harbor/` | Extend bootstrap and secret inputs, schedule readback, exporter metrics and its mounted-script rollout annotation |
| `IaC/terragrunt-catalog/units/live/aws-ssm-parameters/` | Extend the existing secret contract with distinct proxy-reader parameters |
| Workload manifests, chart values and controller settings | Set reviewed cache path, digest and namespace pull Secret on the actual Pod producer |
| `scripts/ci/harbor-images-check.py`, `policy/`, Harbor and workload tests | Canonicalize three cache prefixes to their exact approved upstreams. Reject wrong project, digest, robot permissions and bootstrap rewrites |
| `clusters/homelab/apps/grafana/` | Show scan coverage beside existing critical findings |
| `docs/harbor-image-mirroring.md`, `openwiki/operations/harbor-oci.md` | Document eligible routes, coverage, verification and rollback with the source change |

## Delivery sequence

1. **Recovery.** Prepare source changes in draft. Start merge, deployment and live verification only after the storage owner restores normal Harbor configuration, Core, Registry, Jobservice, Trivy and PostSync. Verify actual nonzero readiness. A Healthy Application can represent the intended maintenance fence.
2. **Prerequisites.** Inventory running and declared workloads with owner, canonical upstream, digest, bootstrap dependency, credentials and rollback reference. Classify locally built, remediated, unsupported-upstream and recovery artifacts separately. Reconcile the daily schedule, proxy readers and five-project monitoring before moving traffic. Run declared
   CI, including negative tests for permission drift, wrong routes, a missing report, malformed inventory, repeated reconciliation and schedule readback mismatch.
3. **Pilot.** Select one running stateless workload with an approved cold digest. Homepage is the first candidate. Deliver its protected PR separately. Bind its before/after evidence to the deployed revision and platform as described in the [quickstart](quickstart.md).
4. **Fleet.** Enforce pilot evidence in the existing required `Lint` status before the fleet PR can merge to `main`, which Argo CD watches. Reuse the [trusted-base provenance pattern](../../.github/workflows/harbor-native-chainguard-receipt-provenance.yml) and the managed GitHub ruleset. Run the protected, main-only evidence workflow twice. Record cache absence
   before pilot merge, then verify the deployed revision, authenticated workload pull, platform digest and Trivy result after merge. Pin the preflight run to the designated pilot PR head and route. The trusted-base verifier checks the successful run, workflow identity, repository, main revision and artifact checksum before comparing the evidence to the
   designated pilot. The exemption applies to that pilot workload and approved route only. Test missing, untrusted and mismatched evidence and prove the ruleset blocks a fleet PR before Argo can see it. Migrate remaining eligible owners in reviewable batches. Exercise generated Pods and admission rules where applicable. Reconcile rendered inventory with
   observed running Pods and the eligibility decisions. Preserve shutdown states.
5. **Acceptance and rollback.** Observe a subsequent native daily run refresh the same retained digest without redeployment. Match the scheduled execution ID and window to the successful task and Trivy report ID for the pilot platform artifact. Use a read-only Harbor database query against the pinned execution and task models. Verify project counts,
   collection health and coverage. Before the pilot, exercise a cross-project pull denial from an isolated GitOps-managed acceptance workload and confirm the kubelet reports authorization failure. On rollout failure, stop additional migrations and revert the affected Git references to verified prepublished digests through normal delivery. Remove reader
   bindings only after their consumers have reverted. Restore a changed schedule through its declared reconciler. Keep storage recovery under its existing owner.

## Design artifacts

[Research](research.md) · [Data model](data-model.md) · [Integration contracts](contracts/harbor.md) · [Validation quickstart](quickstart.md)
