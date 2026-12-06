# Data model

| Entity | Identity and fields | Invariant |
| --- | --- | --- |
| Workload image | Application, namespace, owner, container role, source repository and approved digest, desired running state | Exactly one eligibility decision per reference, including init containers, hooks and generated Pods |
| Cache route | Registry, project, repository suffix and approved digest | Only Docker Hub → proxy-dockerhub, GHCR → proxy-ghcr and Quay → proxy-quay. Preserve the repository suffix including Docker Hub library paths |
| Pull identity | Project, robot, consumer namespace, managed Secret reference | Pull only. Secret material never enters Git, metrics or receipts |
| Platform artifact | Project, repository, requested digest, platform OS/architecture and manifest digest, optional config digest | Verify index membership and platform when the workload requests an index |
| Vulnerability report | Platform artifact, scanner identity, completion time, severity summary | A completed Trivy report may contain CVEs. Missing, pending or failed means incomplete coverage |
| Scan schedule | Registry-wide schedule type and six-field cron | One daily native schedule. Repeated reconciliation preserves its effective configuration |
| Acceptance evidence | Deployed revision, time-bounded preflight and pull, workload and Pod identity, image chain, successful scan and report time | The same workload and digest link absence, pull, presence and report. Keep credentials and raw private logs out of public evidence |

The pilot advances from authorized metadata absence to observed workload pull, cached artifact, then completed report. A cached artifact can become unreported if a scan fails. A later scheduled completion updates the report time for the same artifact. A stale or failed collection is a separate state from a successfully collected inventory with missing reports.
