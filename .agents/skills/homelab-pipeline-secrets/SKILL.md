---
name: homelab-pipeline-secrets
description: Review, add or rotate an approved GitHub Actions environment secret for a homelab pipeline. Excludes application runtime secrets and static cloud credentials.
---

# Manage a pipeline secret

1. Trace the consumer, job, environment, owner and rotation path. Prefer
   OIDC for cloud identity and variables for public settings. Reject static
   AWS keys, Entra client secrets, kubeconfigs and Tailscale auth keys.
   Route runtime data through [secret contracts](../homelab-secret-contracts/SKILL.md).
2. Verify the repository and environment protections. Inspect names only.
   Document purpose, least privilege, exposure, validation and rollback in
   the review. Obtain explicit approval before adding a secret or variable.
   A plan job must never receive a production credential.
3. For an approved non-cloud secret, have the operator use GitHub's masked
   environment form or the interactive CLI prompt in a private terminal.
   Replace ENVIRONMENT and NAME. Never put values in chat, arguments,
   source, artifacts, logs or task records.

```sh
gh secret list --repo Stuhlmuller/homelab --env ENVIRONMENT
gh secret set NAME --repo Stuhlmuller/homelab --env ENVIRONMENT
gh secret list --repo Stuhlmuller/homelab --env ENVIRONMENT
```

4. Reference only the approved name on the consuming step. Verify the
   protected job through its normal event and a minimal authenticated
   operation. Check fork isolation. Listing the name alone proves no access.
   Keep the old version recoverable in the approved store until verified.
   On failure restore the prior version and retest. Revoke superseded access
   after success. Record owner, scope, date and run link only.

Follow [repository rules](../../../openwiki/guides/repo-rules.md) and
[Gruntwork controls](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/security-controls/).
