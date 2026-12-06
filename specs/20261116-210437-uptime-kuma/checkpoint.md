# Uptime Kuma delivery checkpoint

Deployment and acceptance completed in [#1847](https://github.com/Stuhlmuller/homelab/issues/1847#issuecomment-6944944618).
The [protected apply](https://github.com/Stuhlmuller/homelab/actions/runs/44050500579)
registered the Application. The [Prowlarr and replacement follow-up](https://github.com/Stuhlmuller/homelab/pull/1854/files)
converged through Argo CD at `016bfbe84369dcd684f9d7d830b87c629c23d2e0`.

All 54 managed monitors matched their definitions and recorded three
observations after replacement. Prowlarr passed its native `/ping` check.
Octelium Enterprise still reported its existing workload outage.
Two reconciles made zero changes. All 55 monitor IDs and 546 baseline
heartbeat rows survived replacement.

Private TLS and login, controlled failure and recovery, the first backup,
and the fenced native restore passed. The nightly run had yet to execute
at acceptance.
