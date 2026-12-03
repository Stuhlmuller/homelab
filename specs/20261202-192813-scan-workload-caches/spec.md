# Feature Specification: Scan cached workload images

**Feature Branch**: `2145-scan-workload-caches`

**Created**: 2026-12-02

**Status**: Specified

**Input**: Route non-bootstrap workloads through Harbor, rescan daily, monitor proxy CVEs and verify a cold pull with a Trivy report.

## Clarifications

### Session 2026-12-02

- Q: When should non-bootstrap workloads begin pulling through Harbor relative to the first verified workload pull and Trivy report? → A: Defer implementation until Harbor recovers. Migrate one eligible workload first, verify its cold pull and completed Trivy report, then migrate the remaining eligible workloads.

- Q: Which work may proceed while Harbor is fenced? → A: Implement the source changes in draft PR #2295. Defer merge, deployment and live verification until Harbor recovers.

## User Scenarios & Testing

### User Story 1 - Start a workload with a new image (Priority: P1)

An application owner deploys an approved public image by digest. The first workload pull populates the private cache.

**Independent test**: Record absence of the repository digest in Harbor. Start the workload through its declared rollout, verify its resolved image and confirm the cached artifact and successful Trivy report.

### User Story 2 - Reassess retained images (Priority: P1)

An operator receives updated vulnerability information even when an image has not been redeployed.

**Independent test**: Observe a scheduled scan of an already reported artifact and compare the completed report timestamps.

### User Story 3 - See vulnerabilities across caches (Priority: P2)

An operator can identify the affected cache project from existing monitoring.

**Independent test**: Compare project-level critical findings with successful report data for each of the three upstreams.

### Edge Cases

- Denied or unavailable cache pulls must surface as workload failures.
- An unavailable scanner or missing report must remain distinguishable from a clean result.
- For a multi-platform image, correlate the running platform digest and report with the requested index.

## Requirements

### Functional Requirements

- **FR-001**: Declare cache routes for eligible application images from Docker Hub, GHCR and Quay, preserving approved digests and existing release controls.
- **FR-002**: Grant workloads pull-only access to their required private projects through managed credentials.
- **FR-003**: Keep bootstrap and recovery dependencies independently pullable and preserve workload shutdowns.
- **FR-004**: Automatically scan newly cached images and schedule daily vulnerability rescans of retained scannable images.
- **FR-005**: Include each proxy project in existing critical-vulnerability monitoring and expose collection failures.
- **FR-006**: Record the workload, deployed revision, cache absence before rollout, resolved digest and completed scanner report as acceptance evidence.
- **FR-007**: Keep source implementation in draft until normal Harbor service resumes following database maintenance. Begin merge, deployment and live verification after recovery. Migrate the remaining eligible workloads only after FR-006 succeeds for the first workload.

### Key Entities

- **Eligible image** — an upstream image used by a non-bootstrap workload with an approved digest available from its configured upstream.
- **Scan report** — findings for a specific image digest and platform at a recorded time.

## Success Criteria

### Measurable Outcomes

- All eligible image references use their designated cache. Bootstrap and recovery paths pass their existing checks.
- Before the second workload migrates, the first has started with a previously uncached digest and a completed Trivy report has been verified for its running image.
- An existing report is refreshed by the daily schedule without redeployment.
- All three upstream cache projects appear in successful monitoring data.

## Assumptions

- Locally built or remediated artifacts retain their reviewed publication path.
