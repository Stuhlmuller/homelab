# Validate the Harbor workload rollout

Run from the repository root with the normal Nix development shell, read-only cluster access and an authenticated Harbor metadata reader. For the examples, set shell-local variables to the reviewed SHA and the path of a private curl configuration containing reader authentication. Use protected runner secret mounts for automated checks. Keep private receipts
outside the checkout. Harbor's expected first-pull behavior is documented in [Configure Proxy Cache](https://goharbor.io/docs/main/administration/configure-proxy-cache/).

## 1. Establish recovery and validate the change

Before merge, deployment or live verification, confirm the recovered source revision and positive desired/available replicas for all three services. Check Trivy readiness, a successful normal bootstrap and an authenticated Harbor API response. An Argo sync that applied the maintenance fence does not qualify.

```sh
kubectl -n argocd get application harbor -o json | jq '.spec.sources, .status.sync.revisions'
kubectl -n harbor get deploy harbor-core harbor-registry harbor-jobservice
kubectl -n harbor get statefulset harbor-trivy
python3 scripts/verify-gitops.py --application harbor --expected-sha "$recovery_sha" \
  --deployment harbor/harbor-core --deployment harbor/harbor-registry --deployment harbor/harbor-jobservice
```

After implementation, validate the declared entry point and affected infrastructure plans. Deliver through protected PRs and the repository's existing apply and Argo sync paths.

```sh
nix develop --command bash scripts/ci/static-checks.sh
nix develop --command bash scripts/ci/offline-checks.sh --harbor
```

Split the draft changes before merge. Land the producer workflow, evidence
reader, gate and Harbor scan prerequisites first. Keep the Homepage route in
its own main-targeting PR until the protected preflight has recorded absence.

## 2. Verify denial and record cache absence

Use the repository's GitOps path to deploy the isolated acceptance fixture from T007. Select a known cached digest in one private proxy project and configure the fixture with only a valid pull robot scoped to a different project. Confirm the same robot can pull through its own project. Set the fixture pull policy to `Always` and target a node with no
additional credential for the target project. Read pod status and events with `kubectl -n <fixture-namespace> describe pod <fixture-pod>`. Expect `ErrImagePull` or `ImagePullBackOff` with a registry authorization error and no started container. DNS, network, missing-image and local-cache outcomes do not demonstrate denial. Remove the fixture through GitOps.

The protected main-only pilot evidence workflow records the following authenticated metadata check immediately before allowing the pilot merge. Keep the verifier's credentials in protected secret mounts. The commands also support operator readback.

Example candidate: the Compass Application, Deployment `monitoring/homepage`. Recheck its approved digest against current main. Use an authenticated reader with artifact-read access verified in this project. Only the artifact metadata API is appropriate for the preflight. A registry manifest request can itself populate the cache.

```sh
api=https://harbor.stinkyboi.com/api/v2.0
project=proxy-ghcr
repo=gethomepage%252Fhomepage
digest=$(jq -r '.images[0].source | split("@")[1]' scripts/config/harbor-homepage-images.json)
artifact="$api/projects/$project/repositories/$repo/artifacts"
curl --config "$reader_config" -fsS "$api/projects/$project/repositories?page_size=1" | jq -e 'type=="array" or .==null'
status=$(curl --config "$reader_config" -sS -o /dev/null -w '%{http_code}' "$artifact/$digest")
test "$status" = 404
```

Record timestamp, project and digest. Verify the reader can distinguish a known existing artifact from a missing one using the same permission scope. Select another approved candidate if this digest is present. Avoid probing the pilot's cache through Docker or forcing a miss by deleting data.

Dispatch **Harbor Proxy Pilot Evidence** from current main and save the successful
preflight run ID and its main commit. Use the exact open pilot PR head for
`pilot_head`. The workflow uses only the dedicated project audit and artifact
reader. The pilot PR must merge at that head within two hours of the preflight
observation.

```sh
gh workflow run harbor-proxy-pilot.yml --ref main \
  -f phase=preflight -f expected_sha="$preflight_sha" \
  -f pilot_pr="$pilot_pr" -f pilot_head="$pilot_head"
```

## 3. Prove the first workload pull

Deliver only the pilot route through GitOps. Use the new protected merge SHA. Run the following read-only checks and repeat the revision check after collecting the report.

```sh
python3 scripts/verify-gitops.py --application compass --expected-sha "$pilot_sha" \
  --deployment monitoring/homepage
kubectl -n monitoring get pods -l app.kubernetes.io/name=homepage -o json |
  jq '.items[] | {pod:.metadata.uid,node:.spec.nodeName,images:.status.containerStatuses}'
curl --config "$reader_config" -fsS "$artifact/$digest" |
  jq '{digest,references:[.references[]? | {child_digest,platform}]}'
```

Correlate the new Ready Pod and node platform with a Harbor pull event for the expected project, robot, repository and digest in the rollout window. Verify the cached digest via Harbor metadata after the pull. For an index, select its matching child manifest and confirm the runtime image ID belongs to that manifest, resolving its config digest if required.
Set `platform_digest` to that verified manifest digest. For a single-platform image use its verified manifest digest directly. Poll with a bounded deadline through asynchronous caching and scanning.

```sh
curl --config "$reader_config" -fsS "$artifact/$platform_digest?with_scan_overview=true" |
  jq -e --arg d "$platform_digest" '
    select(.digest==$d) | .id as $artifact_id | .scan_overview[] |
    select(.scan_status=="Success" and (.scanner.name | ascii_downcase | contains("trivy"))) |
    {artifact_id:$artifact_id,report_id,scan_status,end_time,scanner:.scanner.name,summary}'
```

Record the artifact ID, Trivy report ID, completion time and Pod UID. Nonzero CVE findings are valid acceptance data. Have the protected producer publish a sanitized receipt with the preflight run, pilot PR head and timestamp, successful pilot verification run and deployed main SHA, workload and Pod identity, project, repository, pull robot, requested and
platform digests, and report ID and timestamp. Confirm the preflight predates the pilot pull.

Once the pilot is Ready and a report is available, dispatch verification from
current main. It reads the earlier receipt from Actions and checks the cache
creation window, authenticated Harbor audit event, running platform digest and
Trivy report against the deployed Compass revision.

```sh
gh workflow run harbor-proxy-pilot.yml --ref main \
  -f phase=verify -f expected_sha="$verification_sha" \
  -f preflight_run="$preflight_run" -f preflight_sha="$preflight_sha"
```

In the fleet PR, put the successful verification run ID, its exact main
revision, and the SHA-256 of its uploaded archive in
`scripts/config/harbor-proxy-pilot.json` with keys `run_id`, `revision` and
`artifact_sha256`. Obtain the digest from the GitHub Actions artifact metadata.
Keep both artifacts available until the promotion PR merges. List the exact
reviewed workload manifest paths in `scripts/config/harbor-proxy-fleet-paths.json`.

The required `Lint` check verifies a changed promotion using trusted main
code, then checks that proxy routes use reviewed digests and are either the
fixed pilot or enrolled fleet workloads. Confirm the fleet PR fails without the
promotion and passes with valid evidence before allowing the fleet rollout.

## 4. Verify daily refresh and monitoring

Verify the persisted schedule with an authorized reader. After the next scheduled run, read the same platform artifact metadata and successful Trivy overview again. Capture its numeric artifact ID and new report UUID. In an authorized PostgreSQL session, run the following read-only query with `artifact_id` and `report_id` set as `psql` variables from that
API response. The pinned Harbor controller records the artifact ID and report UUIDs in the task for the scan-all execution. [Harbor scan controller](https://github.com/goharbor/harbor/blob/v2.15.2/src/controller/scan/base_controller.go) · [Execution and task schema](https://github.com/goharbor/harbor/blob/v2.15.2/src/pkg/task/dao/model.go)

```sql
BEGIN READ ONLY;
SELECT e.id AS execution_id, e.start_time, e.end_time,
       t.id AS task_id, t.start_time AS task_start, t.end_time AS task_end
FROM execution AS e
JOIN task AS t ON t.execution_id = e.id
WHERE e.vendor_type = 'SCAN_ALL'
  AND e.trigger = 'SCHEDULE'
  AND t.status = 'Success'
  AND t.extra_attrs::jsonb->>'artifact_id' = :'artifact_id'
  AND t.extra_attrs::jsonb->'report_uuids' ? :'report_id'
  AND e.end_time IS NOT NULL;
ROLLBACK;
```

Require one matching completed execution and task in the expected daily window, with the task time and report time consistent with that execution. Confirm the report finished after the pilot's first report and that the Pod UID and deployed revision stayed constant. Record the execution ID, task ID and report ID.

```sh
curl --config "$schedule_reader_config" -fsS "$api/system/scanAll/schedule" |
  jq -e '.schedule | select(.type=="Daily" and .cron=="0 0 0 * * *")'
kubectl -n harbor port-forward service/harbor-vulnerability-exporter 18080:metrics
```

From a second shell, inspect each proxy series and collection freshness.

```sh
curl -fsS http://127.0.0.1:18080/metrics |
  rg '^harbor_vulnerability_(critical_total|unscanned_images|collector_last_successful_timestamp_seconds)'
```

Expect critical and unscanned gauges for five projects. Compare each proxy project's critical counts against its successful reports, and confirm Prometheus scraped all three proxy labels and Grafana displays them. Missing or failed scans must remain visible as incomplete coverage. Recheck fleet render and runtime inventory against the eligible workload list after the last batch.
