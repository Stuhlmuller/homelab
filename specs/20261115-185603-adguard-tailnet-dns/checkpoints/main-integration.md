# Main integration while prerequisite CI runs

Integration validation session24394 COMPLETE exit0:35 targeted apply tests,
offline-static-checks.sh and git diff --check passed. Log:
/workspace/adguard-progress/adguard-main-integration.log. No dependency or lock
changes from integration. Separate scoped integration convergence is next.

Prerequisite PR1851 head05c1bd6... remains open; required repo check passed10m58s.
Terragrunt staticjob133913988228 is in Run Static Checks, all precedingstepspass.
Originalwatch49913 remains the only CI watcher. Optional Harbor audit baseline
failure is recorded separately; no protection changes. No deploy/DNS change.
Next separate turn: scoped integration convergence, continue PR1851 required
check completion/protected merge and exact-main adguard publisher dispatch.
Do not restart completed local tests without a new change or concern.
