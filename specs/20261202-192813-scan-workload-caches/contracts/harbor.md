# Integration contracts

## Pulls and access

A workload pulls `harbor.stinkyboi.com/<proxy-project>/<upstream-path>@sha256:<approved-digest>`. The project identifies the upstream. Preserve any meaningful version tag alongside the digest. Existing mirrored references such as `mirror/ghcr.io/gethomepage/homepage` become `proxy-ghcr/gethomepage/homepage`. Only a project-authorized identity may pull.
Validate Kubernetes credential selection for Pods that also pull other private Harbor images. Access denials must remain visible.

## Scans

Use the bootstrap's existing admin client and `/api/v2.0/system/scanAll/schedule`. Reconcile via PUT of `{"schedule":{"type":"Daily","cron":"0 0 0 * * *"}}` and an independent GET of the persisted type and cron. The proposed daily time is midnight UTC. Configuration or scanner errors fail reconciliation. Preserve private proxy project metadata `auto_scan:
"true"` and the existing SBOM policy. For a retained digest, check scheduled execution and a later successful Trivy report independently. [Harbor v2.15.2 API](https://github.com/goharbor/harbor/blob/v2.15.2/api/v2.0/swagger.yaml)

## Monitoring

Continue publishing `harbor_vulnerability_critical_total{project}` for completed scan findings. Publish `harbor_vulnerability_unscanned_images{project}` for scannable image manifests with no successful report. Return an explicit zero for an empty, successfully inventoried project. A clean assessment requires fresh collection and zero outstanding scannable
reports as well as zero critical findings. Preserve existing `homelab` and `mirror` series and include all three proxy projects. Publish a consistent snapshot across projects, retain the existing last-success timestamp and HTTP 503 on expiry. Avoid per-artifact labels.

## Rollout evidence

The pilot preflight must establish authorized cache absence without touching the registry pull path. Bind the new Pod to its declared workload revision, capture the authenticated registry pull, verify the original digest and running platform chain, then read the successful native report. A metadata lookup with insufficient access, a locally cached startup
without a registry request, or an index-level summary alone cannot satisfy the fleet gate.
