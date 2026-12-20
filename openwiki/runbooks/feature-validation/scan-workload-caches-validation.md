---
type: runbook
title: "Harbor proxy pilot operator acceptance"
description: "Harbor proxy pilot operator acceptance in the homelab."
tags: [homelab, operations]
---

# Harbor proxy pilot operator acceptance

Use this procedure after Harbor is healthy and before merging or activating the Homepage pilot. It is manual and read-only. Do not delete cached artifacts to create a miss. If the selected image already exists in Harbor, select another approved upstream tag.

## Before the change

1. Confirm Harbor Core, Registry, Jobservice, and Trivy are ready and the merged bootstrap revision is reconciled.
2. Use the dedicated proxy project audit and artifact-reader credentials from the approved local secret store. Keep the credential file outside the repository.
3. Query Harbor artifact metadata for the exact `proxy-ghcr/gethomepage/homepage` tag. Confirm the candidate is absent and record timestamp, project, repository, and tag.
4. Confirm the GHCR upstream is on the reviewed allowlist and the workload route points only at the Harbor proxy project.

## After the reviewed change is applied

1. Confirm the expected GitOps revision and Homepage Deployment.
2. Record Ready Pod UID, node, image reference, and runtime image ID.
3. Confirm Harbor records the authenticated pull for the expected project, repository, robot, and tag in the rollout window.
4. Read artifact metadata and match the Pod's platform manifest digest to its index child, when applicable.
5. Read the matching vulnerability report. Record scan completion, scanner, and findings. Findings are monitoring data and do not block rollout.
6. Recheck the GitOps revision after collecting evidence. Roll back by restoring the previous image source through GitOps if the workload does not become Ready or its pull cannot be verified.

## Ongoing monitoring

Verify the daily scan-all schedule and confirm a later completed Trivy report for a retained artifact. Keep missing reports, failed scans, and nonzero findings visible in Harbor metrics and alerts; do not turn findings into a merge or deployment gate.
