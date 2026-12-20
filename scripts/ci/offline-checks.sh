#!/usr/bin/env bash
# shellcheck disable=SC1091,SC2329 # Sourced helpers and test fixtures resolve names indirectly.
set -euo pipefail

# These suites use independent disposable fixtures. The flake builds them
# alongside the rest of this script and requires all results.
case "${1:-}" in
  --private-dns)
    exec python3 -I scripts/ci/tailscale-private-dns-test.py
    ;;
  --n8n)
    python3 -I scripts/ci/n8n-paired-checkpoint-test.py
    exec python3 -I scripts/ci/n8n-paired-residual-cleanup-test.py
    ;;
  --harbor)
    exec python3 -I scripts/ci/harbor-publish-test.py
    ;;
  --remaining) ;;
  "")
    bash "$0" --private-dns
    bash "$0" --n8n
    bash "$0" --harbor
    ;;
  *) echo "Unknown offline fixture group: $1" >&2; exit 2 ;;
esac

# Generated units are fixtures here; no provider init or live API access.
source scripts/ci/terragrunt-filter-base.sh
terragrunt_generate_stack

# Kuma catalog/freshness/ownership/recovery contracts run in the pinned offline
# tool set. Real-image timed/network fixtures are a separate local delivery gate.
python3 -I scripts/ci/uptime-kuma-check.py
python3 -I scripts/ci/uptime-kuma-check-test.py
node --test scripts/ci/uptime-kuma-test.js
python3 -I scripts/ci/uptime-kuma-backup-test.py

python3 -I scripts/ci/speckit-check.py
python3 -I scripts/ci/release-test.py
python3 -I scripts/ci/codeql-workflow-test.py
python3 -I scripts/ci/static-cache-test.py
python3 -I scripts/ci/checkov-reviewed-findings-test.py
python3 -I scripts/ci/argocd-computed-fields-test.py
python3 -I scripts/ci/argocd-image-updater-test.py --unit
python3 -I scripts/ci/argocd-image-updater-policy-test.py
python3 -I scripts/ci/argocd-image-updater-policy.py
node --test scripts/ci/renovate-repository-test.js
python3 -I scripts/ci/renovate-registry-relay-test.py
python3 -I scripts/ci/verify-gitops-test.py
python3 -I projects/kagent-alert-adapter/kagent-alert-adapter-test.py
python3 -I projects/kagent-pr-resolver/test_resolver.py
ruby scripts/ci/mastodon-launch-test.rb
ruby scripts/ci/mastodon-bootstrap-test.rb
python3 -I scripts/ci/mastodon-database-role-test.py
python3 -I scripts/ci/mastodon-routes-test.py
python3 -I scripts/ci/terragrunt-app-equivalence-test.py
python3 -I scripts/ci/mastodon-release-check-test.py
python3 -I scripts/ci/litellm-release-check-test.py
python3 -I scripts/ci/descheduler-release-check-test.py
python3 -I scripts/ci/qnap-pvc-canary-test.py
python3 -I scripts/ci/nfs-latency-test.py
python3 -I scripts/ci/mastodon-smtp-credential-test.py
python3 -I scripts/ci/mastodon-public-dns-test.py
python3 -I scripts/ci/openwiki-check.py
node --test projects/openwiki-viewer/openwiki-viewer-navigation-test.mjs
python3 -I scripts/ci/pr-delivery-test.py
python3 -I scripts/ci/traefik-routes-test.py
ruby scripts/ci/traefik-sidecar-canary-test.rb
python3 -I scripts/ci/network-policy-peers-test.py
python3 -I scripts/ci/agentbox-foundation-test.py
python3 -I scripts/ci/agentbox-kata-check-test.py
python3 -I scripts/ci/agentbox-image-test.py
python3 -I scripts/ci/agentbox-workflow-test.py
python3 -I scripts/ci/cilium-egress-audit-test.py
python3 -I scripts/ci/install-kubeconfig-test.py
python3 -I scripts/ci/deluge-vpn-credentials-test.py
python3 -I scripts/ci/octelium-plan-policy-test.py
python3 -I scripts/ci/octelium-ci-credential-test.py
python3 -I scripts/ci/tailscale-ci-configure-test.py
python3 -I scripts/ci/tailscale-ci-api-proxy-test.py
python3 -I scripts/ci/tailscale-operator-oauth-rotate-test.py
python3 -I scripts/ci/harbor-tailscale-production-test.py
python3 -I scripts/ci/harbor-tailscale-production-sign-test.py
python3 -I scripts/ci/tailscale-ingress-sign-test.py
python3 -I scripts/ci/tailscale-service-host-approve-test.py
python3 -I scripts/ci/tailscale-access-check-test.py
python3 -I scripts/ci/octelium-api-response-test.py
python3 -I scripts/ci/octelium-catalog-test.py
python3 -I scripts/ci/terragrunt-credential-duration-test.py
python3 -I scripts/ci/tailnet-dns-check-test.py
python3 -I scripts/ci/tailnet-dns-test.py --declarations
python3 -I scripts/ci/adguard-test.py
python3 -I scripts/ci/adguard-check-test.py
python3 -I scripts/ci/adguard-recovery-test.py
python3 -I scripts/ci/adguard-dns-cutover-test.py
python3 -I scripts/ci/multica-desktop-connect-test.py
python3 -I scripts/ci/policy-bot-webhook-test.py
python3 -I scripts/ci/n8n-github-webhooks-test.py
python3 -I scripts/ci/cordium-ci-retire-test.py
python3 -I scripts/ci/octelium-service-retire-test.py
python3 -I scripts/ci/cordium-isolation-check-test.py
python3 -I scripts/ci/bulldozer-credential-test.py
python3 -I scripts/ci/nofx-registry-credential-test.py
python3 -I scripts/ci/litellm-provider-credential-test.py
python3 -I scripts/ci/litellm-postgres-check.py
python3 -I scripts/ci/langfuse-valkey-recovery-test.py
python3 -I scripts/ci/langfuse-postgres-checkpoint-test.py
python3 -I scripts/ci/langfuse-postgres-object-restore-test.py
python3 -I scripts/ci/n8n-pvc-restore-check-test.py
python3 -I scripts/ci/entra-ci-configure-test.py
python3 -I scripts/ci/entra-oidc-verify-test.py
python3 -I scripts/ci/octelium-entra-oidc-test.py
python3 scripts/ci/octelium-nofx-reconcile-test.py
python3 -I scripts/ci/octelium-harbor-reconcile-test.py
python3 -I scripts/ci/octelium-langfuse-reconcile-test.py
python3 -I scripts/ci/octelium-bazarr-reconcile-test.py
python3 -I scripts/ci/bazarr-bootstrap-test.py
python3 -I scripts/ci/cleanuparr-bootstrap-test.py
node --test scripts/ci/maintainerr-bootstrap-test.mjs
python3 -I scripts/ci/retire-media-bucket-test.py
python3 -I scripts/ci/nas-media-permissions-test.py
python3 -I scripts/ci/arr-playback-policy-test.py
python3 -I scripts/ci/harbor-bootstrap-test.py
python3 -I scripts/ci/harbor-vulnerability-exporter-test.py
python3 -I scripts/ci/fleet-bootstrap-test.py
python3 -I scripts/ci/fleet-backup-test.py
python3 -I scripts/ci/immich-backup-test.py
python3 -I scripts/ci/immich-valkey-qnap-writer-test.py
python3 -I scripts/ci/immich-valkey-backup-test.py
python3 -I scripts/ci/postgres-backup-publication-test.py
python3 -I scripts/ci/kagent-postgres-backup-test.py
python3 -I scripts/ci/kagent-qnap-writer-test.py
python3 -I scripts/ci/fleet-apple-csr-test.py
python3 -I scripts/ci/fleet-free-setup-test.py
python3 -I scripts/ci/fleet-google-login-test.py
python3 -I scripts/ci/fleet-airvpn-setup-test.py
python3 -I scripts/ci/openclaw-enterprise-image-test.py
python3 -I scripts/ci/openclaw-enterprise-test.py
python3 -I scripts/ci/openclaw-enterprise-active-test.py
python3 -I scripts/ci/harbor-encrypt-diagnostic-test.py
python3 -I scripts/ci/static-checks-timeout-test.py
python3 -I scripts/ci/harbor-native-chainguard-receipt-test.py
python3 -I scripts/ci/harbor-native-chainguard-receipt-import-test.py
python3 -I scripts/ci/harbor-core-source-test.py
python3 -I scripts/ci/harbor-core-scope-test.py
python3 -I scripts/ci/harbor-core-scan-check-test.py
python3 -I scripts/ci/validate-runtime-scope-test.py
python3 -I scripts/ci/harbor-render-check-test.py
python3 -I scripts/ci/harbor-full-sync-test.py
python3 -I scripts/ci/harbor-images-check-test.py
python3 -I scripts/ci/image-automation-test.py
python3 -I scripts/ci/image-automation.py check
python3 -I scripts/ci/image-automation.py render-check
python3 -I scripts/ci/harbor-images-check.py
python3 -I scripts/ci/harbor-chart-publish.py --check
python3 -I scripts/ci/harbor-chart-publish-test.py
python3 -I scripts/ci/image-rewrite-check.py
python3 -I scripts/ci/network-policy-inventory-test.py
python3 -I scripts/ci/network-policy-candidate-report-test.py
python3 -I scripts/ci/crossplane-retirement-check-test.py
python3 -I scripts/ci/talos-harbor-mirror-credential-test.py
python3 -I scripts/ci/talos-harbor-mirrors-test.py
python3 -I scripts/ci/talos-nri-preparation-check-test.py
python3 -I scripts/ci/talos-nri-preparation-check.py
python3 -I scripts/ci/talos-nix-builder-seccomp-test.py
python3 scripts/ci/octelium-tunnel-check-test.py
python3 -I scripts/ci/octelium-macos-api-carrier-test.py
python3 scripts/ci/terragrunt-plan-stage-test.py
python3 -I scripts/ci/terragrunt-affected-units-test.py
python3 -I scripts/ci/terragrunt-plan-runner-test.py
python3 -I scripts/ci/octelium-private-kubernetes-apply-test.py
python3 scripts/ci/istio-ambient-log-check-test.py
python3 scripts/ci/istio-ambient-probe-check.py
python3 -I scripts/ci/istio-egress-test.py
python3 -I scripts/ci/affine-suspension-probe-check.py
python3 -I scripts/ci/affine-checkpoint-test.py
python3 scripts/ci/talos-etcd-backup-check.py
python3 scripts/ci/talos-etcd-schedule-check.py
python3 scripts/ci/etcd-offline-restore-check-test.py
python3 -I scripts/ci/application-backup-test.py
python3 -I scripts/ci/octelium-rscstore-capture-test.py
python3 -I scripts/ci/octelium-rscstore-backup-receipt-test.py
python3 -I scripts/ci/application-backup-restore-test.py
python3 -I scripts/ci/nofx-backup-verify-test.py
python3 scripts/ci/job-alert-recovery-check.py
python3 scripts/ci/renovate-alert-check.py
python3 -I scripts/ci/harbor-scan-health-check.py
python3 -I scripts/ci/grafana-postgres-alert-check.py
python3 -I scripts/ci/grafana-target-node-alert-check.py
python3 -I scripts/ci/memory-overcommit-check.py
python3 -I scripts/ci/talos-filesystem-check.py
python3 -I scripts/ci/state-encryption-test.py
python3 -I scripts/ci/terragrunt-stack-test.py
python3 scripts/ci/terragrunt-apply-test.py
bash scripts/ci/terragrunt-deleted-apply-test.sh
python3 scripts/ci/etcd-offsite-backup-check.py
python3 scripts/ci/etcd-offsite-schedule-check.py
python3 -I scripts/ci/n8n-runtime-check.py
python3 -I scripts/ci/clickhouse-log-quarantine-test.py
python3 projects/deluge-metrics/deluge-daemon-status-test.py
python3 -I scripts/ci/deluge-catalog-recovery-test.py
python3 -I scripts/ci/deluge-torrent-catalog-compare-test.py
python3 -I scripts/ci/deluge-restore-verification-test.py
kubectl kustomize clusters/homelab/apps/deluge |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    . as $all |
    [.[] | select(.metadata.name == "deluge-config-restore-verification")] as $objects |
    [.[] | select(.kind == "CronJob" and .metadata.name == "deluge-config-backup")] as $backups |
    [.[] | select(.kind == "CronJob" and .metadata.name == "deluge-config-restore-verification")] as $restore_jobs |
    [$all[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "deluge-config-nfs41")] as $nfs41_claims |
    [$all[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "deluge-restore-scratch-nfs41")] as $nfs41_scratch_claims |
    [$all[] | select(.kind == "PersistentVolumeClaim" and (.metadata.name == "deluge-config" or .metadata.name == "deluge-config-qnap"))] as $nfs3_claims |
    [$all[] | select(.kind == "PersistentVolume" and .metadata.name == "deluge-config-local")] as $local_pvs |
    $backups[0].spec.jobTemplate.spec.template as $backup_template |
    $backup_template.spec as $backup_pod |
    $restore_jobs[0].spec.jobTemplate.spec.template as $restore_template |
    $restore_template.spec as $pod |
    ($objects[] | select(.kind == "NetworkPolicy") | .spec) as $policy |
    ($backups | length) == 1 and
    ($restore_jobs | length) == 1 and
    $restore_jobs[0].spec.jobTemplate.spec.template.spec.initContainers[1].command == ["python3", "-I", "/rehearsal/prepare-restore-rehearsal.py"] and
    ($nfs41_claims | length) == 1 and
    $nfs41_claims[0].spec.storageClassName == "qnap-nfs41-retain" and
    $nfs41_claims[0].spec.accessModes == ["ReadWriteOnce"] and
    $nfs41_claims[0].spec.resources.requests.storage == "5Gi" and
    $nfs41_claims[0].metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false" and
    ($nfs41_scratch_claims | length) == 1 and
    $nfs41_scratch_claims[0].spec.storageClassName == "qnap-nfs41-retain" and
    $nfs41_scratch_claims[0].spec.accessModes == ["ReadWriteOnce"] and
    $nfs41_scratch_claims[0].spec.resources.requests.storage == "1Gi" and
    $nfs41_scratch_claims[0].metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false" and
    ([ $all[] | .. | objects | select((.persistentVolumeClaim? | .claimName?) == "deluge-config-nfs41" or (.persistentVolumeClaim? | .claimName?) == "deluge-restore-scratch-nfs41") ] | length) == 0 and
    ($nfs3_claims | map(.metadata.name) | sort) == ["deluge-config", "deluge-config-qnap"] and
    all($nfs3_claims[]; .spec.storageClassName == "nfs-default") and
    ($local_pvs | length) == 1 and
    $local_pvs[0].spec.hostPath.path == "/var/lib/deluge" and
    $local_pvs[0].spec.nodeAffinity.required.nodeSelectorTerms[0].matchExpressions[0].values == ["zimaboard-0"] and
    $backups[0].metadata.labels == {
      "app.kubernetes.io/name": "deluge-config-backup",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $backup_template.metadata.labels == {
      "app.kubernetes.io/name": "deluge-config-backup",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $backup_pod.nodeSelector == {"kubernetes.io/hostname": "zimaboard-0"} and
    $restore_jobs[0].metadata.labels == {
      "app.kubernetes.io/name": "deluge-config-restore-verification",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $restore_template.metadata.labels == {
      "app.kubernetes.io/name": "deluge-config-restore-verification",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $pod.nodeSelector == {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"} and
    $backup_pod.affinity == {
      "podAntiAffinity": {
        "requiredDuringSchedulingIgnoredDuringExecution": [{
          "topologyKey": "kubernetes.io/hostname",
          "namespaceSelector": {},
          "labelSelector": {"matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}}
        }]
      }
    } and
    $pod.affinity == $backup_pod.affinity and
    $pod.automountServiceAccountToken == false and
    ($pod.hostNetwork // false) == false and
    ($pod.initContainers | map(.name)) == ["isolate-network", "restore-archive", "deluge"] and
    $pod.initContainers[0].securityContext.capabilities == {"drop": ["ALL"], "add": ["NET_ADMIN"]} and
    $pod.initContainers[1].securityContext.capabilities.drop == ["ALL"] and
    $pod.initContainers[2].securityContext.capabilities.drop == ["NET_ADMIN", "NET_RAW"] and
    $pod.initContainers[2].restartPolicy == "Always" and
    ($pod.containers | map(.name)) == ["verify"] and
    $pod.containers[0].securityContext.capabilities.drop == ["ALL"] and
    ($backup_pod.volumes | map(.persistentVolumeClaim.claimName? // empty) | sort) == ["deluge-config", "deluge-config-local"] and
    ($pod.volumes | map(.persistentVolumeClaim // empty)) == [
      {"claimName": "deluge-config", "readOnly": true},
      {"claimName": "deluge-restore-scratch"}
    ] and
    ($pod.initContainers[1].volumeMounts | any(.name == "archive" and .readOnly == true)) and
    (($pod.initContainers[2].volumeMounts + $pod.containers[0].volumeMounts) |
      all(.name != "archive")) and
    ($policy.policyTypes | sort) == ["Egress", "Ingress"] and
    ($policy | (has("egress") or has("ingress")) | not)
  ' >/dev/null
yq -e '.persistence.config.existingClaim == "deluge-config-local"' \
  clusters/homelab/apps/deluge/values.yaml >/dev/null
echo "::group::Paused BusyBox canary and staged isolation"
busybox_canary=clusters/homelab/apps/image-updater-busybox-canary
terragrunt --working-dir IaC/homelab/us-west-2/apps/image-updater-busybox-canary/argocd \
  render --json --write=false |
  jq -e --arg source "$busybox_canary" '
    .inputs.image_update.paused == true and
    (.inputs.manifest.spec.sources | map(.path)) == [$source]
  ' >/dev/null
kubectl kustomize "$busybox_canary" |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    length == 1 and
    (.[0] |
      .kind == "Deployment" and
      .metadata.name == "image-updater-busybox-canary" and
      .metadata.namespace == "automation" and
      .spec.replicas == 0 and
      .spec.template.metadata.labels["istio.io/dataplane-mode"] == null and
      .spec.template.spec.serviceAccountName == null and
      .spec.template.spec.automountServiceAccountToken == false and
      .spec.template.spec.imagePullSecrets == null and
      .spec.template.spec.containers[0].image == "harbor.stinkyboi.com/mirror/docker.io/library/busybox:issue-1846-canary")
  ' >/dev/null
kubectl kustomize "${busybox_canary}-staged" |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    [.[] | select(.kind == "Deployment" and .metadata.name == "image-updater-busybox-canary")] as $deployments |
    [.[] | select(.kind == "ServiceAccount" and .metadata.name == "image-updater-busybox-canary")] as $accounts |
    [.[] | select(.kind == "CiliumNetworkPolicy" and .metadata.name == "image-updater-busybox-canary")] as $policies |
    [.[] | select(.kind == "PeerAuthentication" and .metadata.name == "image-updater-busybox-canary")] as $peers |
    [.[] | select(.kind == "AuthorizationPolicy" and .metadata.name == "image-updater-busybox-canary")] as $authorizations |
    length == 5 and
    all(.[]; .metadata.namespace == "automation") and
    ($deployments | length) == 1 and
    ($accounts | length) == 1 and
    ($policies | length) == 1 and
    ($peers | length) == 1 and
    ($authorizations | length) == 1 and
    $deployments[0].spec.replicas == 0 and
    $deployments[0].spec.template.metadata.labels["app.kubernetes.io/name"] == "image-updater-busybox-canary" and
    $deployments[0].spec.template.spec.serviceAccountName == "image-updater-busybox-canary" and
    $deployments[0].spec.template.spec.automountServiceAccountToken == false and
    $deployments[0].spec.template.spec.imagePullSecrets == null and
    $deployments[0].spec.template.spec.containers[0].image == "harbor.stinkyboi.com/mirror/docker.io/library/busybox:issue-1846-canary" and
    $deployments[0].spec.template.metadata.labels["istio.io/dataplane-mode"] == "ambient" and
    $accounts[0].automountServiceAccountToken == false and
    $policies[0].spec == {
      "endpointSelector": {"matchLabels": {
        "app.kubernetes.io/name": "image-updater-busybox-canary",
        "io.cilium.k8s.policy.serviceaccount": "image-updater-busybox-canary"
      }},
      "enableDefaultDeny": {"ingress": true, "egress": true},
      "ingress": [{"fromEntities": ["none"]}],
      "egress": [{"toEntities": ["none"]}]
    } and
    $peers[0].spec == {
      "selector": {"matchLabels": {"app.kubernetes.io/name": "image-updater-busybox-canary"}},
      "mtls": {"mode": "STRICT"}
    } and
    $authorizations[0].spec == {
      "selector": {"matchLabels": {"app.kubernetes.io/name": "image-updater-busybox-canary"}},
      "action": "ALLOW",
      "rules": []
    }
  ' >/dev/null
echo "::endgroup::"
kubectl kustomize clusters/homelab/apps/sonarr |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    [.[] | select(.kind == "CronJob" and .metadata.name == "sonarr-config-backup")] as $backups |
    $backups[0].spec.jobTemplate.spec.template as $template |
    $template.spec as $pod |
    ($backups | length) == 1 and
    $backups[0].metadata.labels == {
      "app.kubernetes.io/name": "sonarr-config-backup",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $template.metadata.labels == {
      "app.kubernetes.io/name": "sonarr-config-backup",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $pod.nodeSelector == {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"} and
    $pod.affinity == {
      "podAntiAffinity": {
        "requiredDuringSchedulingIgnoredDuringExecution": [{
          "topologyKey": "kubernetes.io/hostname",
          "namespaceSelector": {},
          "labelSelector": {"matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}}
        }]
      }
    } and
    $backups[0].spec.schedule == "15 4 * * *" and
    $backups[0].spec.timeZone == "America/Los_Angeles" and
    $backups[0].spec.concurrencyPolicy == "Forbid" and
    $pod.containers[0].resources == {
      "requests": {"cpu": "10m", "memory": "16Mi"},
      "limits": {"cpu": "250m", "memory": "128Mi"}
    } and
    ($pod.volumes | map(.persistentVolumeClaim // empty)) == [
      {"claimName": "sonarr-config-qnap", "readOnly": true},
      {"claimName": "sonarr-config"}
    ]
  ' >/dev/null
echo "::group::Cleanuparr exclusive backup placement"
kubectl kustomize clusters/homelab/apps/cleanuparr |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    [.[] | select(.kind == "CronJob" and .metadata.name == "cleanuparr-config-backup")] as $cronjobs |
    [.[] | select(.kind == "Job" and .metadata.name == "cleanuparr-initial-backup")] as $jobs |
    $cronjobs[0] as $cronjob |
    $cronjob.spec.jobTemplate.spec.template as $cron_template |
    $cron_template.spec as $cron_pod |
    $jobs[0] as $job |
    $job.spec.template as $job_template |
    $job_template.spec as $job_pod |
    ($cronjobs | length) == 1 and
    ($jobs | length) == 1 and
    $cronjob.metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $cron_template.metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $job.metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $job_template.metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $cronjob.spec.schedule == "22 5 * * *" and
    $cronjob.spec.timeZone == "America/Los_Angeles" and
    $cronjob.spec.concurrencyPolicy == "Forbid" and
    $cronjob.spec.startingDeadlineSeconds == 3600 and
    $cronjob.spec.jobTemplate.spec.activeDeadlineSeconds == 1800 and
    $job.spec.activeDeadlineSeconds == 1800 and
    $cron_pod.nodeSelector == {"kubernetes.io/hostname": "zimaboard-0"} and
    $job_pod.nodeSelector == $cron_pod.nodeSelector and
    $cron_pod.affinity == {
      "podAntiAffinity": {
        "requiredDuringSchedulingIgnoredDuringExecution": [{
          "topologyKey": "kubernetes.io/hostname",
          "namespaceSelector": {},
          "labelSelector": {"matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}}
        }]
      }
    } and
    $job_pod.affinity == $cron_pod.affinity and
    $job.metadata.annotations["argocd.argoproj.io/hook"] == "PostSync" and
    $job.metadata.annotations["argocd.argoproj.io/hook-delete-policy"] == "BeforeHookCreation" and
    [$cron_pod.volumes[].persistentVolumeClaim.claimName | select(. != null)] ==
      ["cleanuparr-config-local", "cleanuparr-config-backups"] and
    [$job_pod.volumes[].persistentVolumeClaim.claimName | select(. != null)] ==
      ["cleanuparr-config-local", "cleanuparr-config-backups"]
  ' >/dev/null
echo "::endgroup::"
python3 scripts/ci/langfuse-staging-check.py
python3 scripts/ci/openclaw-config-check.py
python3 scripts/ci/openclaw-assistant-check.py
python3 scripts/ci/openclaw-runtime-storage-check.py
python3 -I scripts/ci/nix-cache-test.py

# Keep the shell fixtures in their own scope with the same generated stack.
(
echo "::group::Terragrunt HCL"
terragrunt hcl fmt --check
terragrunt --working-dir IaC/homelab/us-west-2 hcl validate
expected_units="$(rg '^unit "' IaC/homelab/us-west-2 --glob terragrunt.stack.hcl | wc -l | tr -d ' ')"
parsed_units="$(rg '^  path[[:space:]]*=' IaC/homelab/us-west-2 --glob terragrunt.stack.hcl | wc -l | tr -d ' ')"
if [[ "$parsed_units" -ne "$expected_units" ]]; then
  echo "Parsed ${parsed_units} of ${expected_units} explicit stack units" >&2
  exit 1
fi
discovered_units="$(terragrunt --working-dir IaC/homelab/us-west-2 find --filter 'type=unit' --json | jq length)"
if [[ "$discovered_units" -ne "$expected_units" ]]; then
  echo "Discovered ${discovered_units} of ${expected_units} explicit stack units" >&2
  exit 1
fi
if rg -q '^[[:space:]]+kustomize[[:space:]]*=[[:space:]]*\{\}[[:space:]]*$' IaC/homelab/us-west-2 IaC/; then
  echo "Terragrunt-owned Argo CD Applications must omit empty Kustomize options because Argo CD normalizes them away." >&2
  exit 1
fi
terragrunt --log-disable --working-dir IaC/homelab/us-west-2/apps/kagent/argocd \
  render --json --write=false --no-color \
  | jq -e '
      .inputs.manifest.spec as $spec |
      ($spec.syncPolicy.automated == {allowEmpty: false, enabled: false, prune: false, selfHeal: false}) and
      ($spec.syncPolicy.retry.limit | tonumber == 0) and
      ([$spec.sources[] | select(.chart) | [.repoURL, .chart]] == [
        ["harbor.stinkyboi.com/mirror/helm", "kagent-crds"],
        ["harbor.stinkyboi.com/mirror/helm", "kagent"]
      ]) and
      ([$spec.sources[] | select(.ref == "values") | [.targetRevision, .path]] ==
        [["main", "clusters/homelab/apps/kagent"]])
    ' >/dev/null
terragrunt --log-disable --working-dir IaC/homelab/us-west-2/apps/istio/argocd \
  render --json --write=false --no-color \
  | jq -e '
      .inputs.manifest.spec as $spec |
      $spec.syncPolicy.automated.enabled == true and
      $spec.syncPolicy.automated.prune == true and
      $spec.syncPolicy.automated.selfHeal == true and
      ([ $spec.sources[] | select(has("chart")) |
        [.repoURL, .chart, .helm.releaseName, .targetRevision] ] == [
        ["harbor.stinkyboi.com/mirror/helm", "base", "istio-base", "1.27.3"],
        ["harbor.stinkyboi.com/mirror/helm", "istiod", "istiod", "1.27.3"],
        ["harbor.stinkyboi.com/mirror/helm", "cni", "istio-cni", "1.27.3"],
        ["harbor.stinkyboi.com/mirror/helm", "ztunnel", "ztunnel", "1.27.3"],
        ["harbor.stinkyboi.com/mirror/helm", "gateway", "istio-ingressgateway", "1.27.3"]
      ]) and
      any($spec.sources[];
        .chart == "ztunnel" and
        any(.helm.parameters[]?;
          .name == "podLabels.homelab\\.rst\\.io/service-account-issuer-cutover" and
          .value == "10-1-0-199-v1") and
        any(.helm.parameters[]?;
          .name == "updateStrategy.rollingUpdate.maxSurge" and
          .value == "0") and
        any(.helm.parameters[]?;
          .name == "updateStrategy.rollingUpdate.maxUnavailable" and
          .value == "1")
      )
    ' >/dev/null
jq -e '
  .schemaVersion == 1 and .activationEnabled == false and
  .from == "1.27.3" and .to == "1.28.10" and
  .chartRepository == "https://blob.istio.io/istio-release/charts" and
  ([.components[] | [.chart, .releaseName]] == [
    ["base", "istio-base"], ["istiod", "istiod"], ["cni", "istio-cni"],
    ["ztunnel", "ztunnel"], ["gateway", "istio-ingressgateway"]
  ]) and
  ([.components[].archiveSha256] == [
    "32b3d9833cf6473e8e567407855c029012b1080416ae4f9ee7bd4ce93617e132",
    "125367e6eec08c8e7fc6e165c35ecf306dc23ea069b7953aed57fe83098004f1",
    "7fd3133f6232c590493bb94974b2647dc287cd9a3a6acde621f6d4c7c1939295",
    "02dc5cee6532b0ed7ebf289e4dff003518a9bda5f09ab1ff7eff8c2530d6fc49",
    "7c79ecf1ca2b79760be73ad521b50cc1fa573297c41169042a116a13ce3005df"
  ])
' clusters/homelab/apps/istio/upgrade-1.28.10.json >/dev/null
if rg -q 'extra_arguments[[:space:]]+"plan"|arguments[[:space:]]*=[[:space:]]*\[[^]]*plan\.out' IaC/root.hcl; then
  echo "IaC/root.hcl must not persist every local plan; saved plans belong only in explicit, cleaned-up workflows." >&2
  exit 1
fi
if rg -q 'show[[:space:]]+-no-color[[:space:]]+.*plan\.out|cat[[:space:]]+"?\$state_list_file"?' scripts/ci/terragrunt-plan.sh; then
  echo "The PR plan job must not render saved plan or state details." >&2
  exit 1
fi
if ! yq -e '[.repos[] | select(.repo != "local") | .rev | test("^[0-9a-f]{40}$")] | all' \
  .pre-commit-config.yaml >/dev/null; then
  echo "Remote pre-commit hooks must be pinned to full commit SHAs." >&2
  exit 1
fi
echo "::endgroup::"

echo "::group::Terragrunt deleted-unit ownership"
(
  fixture_repo_root="$PWD"
  git() {
    if [[ "$1" == -C ]]; then
      [[ "$2" == "$fixture_repo_root" ]] || return 1
      shift 2
    fi
    case "$1" in
      rev-parse)
        if [[ "$2" == --show-toplevel ]]; then printf '%s\n' "$fixture_repo_root"; fi
        return 0
        ;;
      diff) printf '%s\n' IaC/terragrunt-catalog/units/live/old/terragrunt.hcl IaC/operator/old/terragrunt.hcl IaC/live/old/terragrunt.hcl IaC/bootstrap/old/terragrunt.hcl ;;
      *) return 1 ;;
    esac
  }
  terragrunt_stack_unit_paths_at_ref() {
    printf '%s\n' IaC/live/old
    if [[ "$1" == "base" ]]; then
      printf '%s\n' IaC/live/retired IaC/operator/retired
    fi
  }
  export TERRAGRUNT_EFFECTIVE_FILTER_BASE_REF="base"
  export TERRAGRUNT_EFFECTIVE_FILTER_HEAD_REF="head"
  [[ "$(terragrunt_deleted_unit_paths)" == $'IaC/bootstrap/old\nIaC/live/retired' ]]
)
echo "::endgroup::"

echo "::group::Terragrunt deleted-unit providers"
(
  deleted_unit_test_root="$(mktemp -d)"
  trap 'rm -rf -- "$deleted_unit_test_root"' EXIT
  terragrunt_create_deleted_unit_destroy_stack "$deleted_unit_test_root" IaC/live/argocd-apps/deleted-unit-test
  (
    cd "${deleted_unit_test_root}/IaC/live/argocd-apps/deleted-unit-test"
    terragrunt render --json
  ) | jq -e '
    .generate.kubernetes_provider.contents as $kubernetes |
    .generate.deleted_unit_destroy_config.contents as $config |
    ($kubernetes | contains("provider \"kubernetes\"")) and
    ($kubernetes | contains("config_path = pathexpand(\"~/.kube/config\")")) and
    ($config | contains("provider \"helm\"")) and
    ($config | contains("config_path = pathexpand(\"~/.kube/config\")"))
  ' >/dev/null
)
echo "::endgroup::"

echo "::group::Terragrunt generated-unit filters"
(
  cd IaC/homelab/us-west-2/apps
  [[ "$(TERRAGRUNT_ARGOCD_APP=affine terragrunt_argocd_app_filter)" == "affine/argocd" ]]
  if TERRAGRUNT_ARGOCD_APP=../bootstrap terragrunt_argocd_app_filter; then
    echo "Unsafe Argo CD Application unit filter was accepted" >&2
    exit 1
  fi
  [[ -z "$(TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=false terragrunt_argocd_app_state_repair_unit)" ]]
  if TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=invalid terragrunt_argocd_app_state_repair_unit; then
    echo "Invalid Argo CD Application state repair value was accepted" >&2
    exit 1
  fi
  if TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=true GITHUB_EVENT_NAME=push \
    TERRAGRUNT_ARGOCD_APP=affine terragrunt_argocd_app_state_repair_unit; then
    echo "Non-dispatch Argo CD Application state repair was accepted" >&2
    exit 1
  fi
  if TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=true GITHUB_EVENT_NAME=workflow_dispatch \
    terragrunt_argocd_app_state_repair_unit; then
    echo "Untargeted Argo CD Application state repair was accepted" >&2
    exit 1
  fi
  if TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=true GITHUB_EVENT_NAME=workflow_dispatch \
    TERRAGRUNT_ARGOCD_APP=../bootstrap terragrunt_argocd_app_state_repair_unit; then
    echo "Unsafe Argo CD Application state repair target was accepted" >&2
    exit 1
  fi
  [[ "$(TERRAGRUNT_REPAIR_ARGOCD_APP_STATE=true GITHUB_EVENT_NAME=workflow_dispatch \
    TERRAGRUNT_ARGOCD_APP=affine terragrunt_argocd_app_state_repair_unit)" == "affine/argocd" ]]
)
echo "::endgroup::"

echo "::group::Cloudflare API response handling"
(
  check_cloudflare_response() (
    local script="$1"
    local mock_response="$2"
    local curl_status="${3:-0}"
    local cf_api_source

    cf_api_source="$(awk '/^cf_api\(\)/,/^}/' "$script")"
    [[ -n "$cf_api_source" ]]

    # Used by the helper evaluated below.
    # shellcheck disable=SC2034
    # checkov:skip=CKV_SECRET_6: Inert leak-detection sentinel, not secret material.
    cloudflare_token="mock-token-must-not-leak"
    # Invoked indirectly by the evaluated helper.
    # shellcheck disable=SC2329
    curl() {
      # Curl reads stdin before returning when headers are passed with @-.
      if [[ " $* " == *" --header @- "* ]]; then
        local header
        IFS= read -r header || return 1
        [[ "$header" == "Authorization: Bearer $cloudflare_token" ]] || return 1
      fi
      printf '%s\n' "$mock_response"
      return "$curl_status"
    }

    eval "$cf_api_source"
    cf_api GET "/zones/mock"
  )

  for script in scripts/tailscale-private-dns.sh scripts/octelium-gateway-dns.sh; do
    success_response='{"success":true,"result":[]}'
    [[ "$(check_cloudflare_response "$script" "$success_response")" == "$success_response" ]]

    for rejected_response in \
      '{"success":false,"errors":[{"code":1000,"message":"rejected"}]}' \
      '{}' \
      'not-json'; do
      if response_error="$(check_cloudflare_response "$script" "$rejected_response" 2>&1)"; then
        echo "${script} accepted a rejected or invalid Cloudflare API response" >&2
        exit 1
      fi
      if grep -Fq 'mock-token-must-not-leak' <<<"$response_error"; then
        echo "${script} exposed the Cloudflare API token while reporting a response error" >&2
        exit 1
      fi
    done

    if transport_error="$(check_cloudflare_response "$script" "$success_response" 22 2>&1)"; then
      echo "${script} accepted a failed Cloudflare API transport" >&2
      exit 1
    fi
    if grep -Fq 'mock-token-must-not-leak' <<<"$transport_error"; then
      echo "${script} exposed the Cloudflare API token while reporting a transport error" >&2
      exit 1
    fi
  done
)
echo "::endgroup::"

echo "::group::Helm workload token contracts"
yq -e '.automountServiceAccountToken == false' \
  clusters/homelab/apps/grafana/values.yaml >/dev/null
echo "::endgroup::"

echo "::group::Grafana persisted alert cleanup"
yq -e '
  ([.alerting."rules.yaml".deleteRules[] |
    select(.orgId == 1 and .uid == "homelab-octelium-api-upnp-stale")] | length) == 1 and
  ([.alerting."rules.yaml".groups[].rules[] |
    select(.uid == "homelab-octelium-api-upnp-stale")] | length) == 0
' clusters/homelab/apps/grafana/values.yaml >/dev/null
echo "::endgroup::"

echo "::group::n8n persisted encryption key"
n8n_values="clusters/homelab/apps/n8n/values.yaml"
if rg -q '^[[:space:]]+N8N_ENCRYPTION_KEY:' "$n8n_values"; then
  echo "n8n must not inject N8N_ENCRYPTION_KEY directly; retained configs own the active key." >&2
  exit 1
fi
echo "::endgroup::"

echo "::group::Kustomize overlays"
while IFS= read -r overlay; do
  echo "rendering ${overlay}"
  kubectl kustomize "$overlay" >/dev/null
done < <(
  find clusters/homelab/argocd clusters/homelab/apps clusters/homelab/platform \
    -name kustomization.yaml \
    -exec dirname {} \; | sort
)
echo "::endgroup::"

echo "::group::NOFX runtime storage"
kubectl kustomize clusters/homelab/apps/nofx |
  yq ea -o=json -I=0 '[.]' - |
  python3 scripts/ci/nofx-runtime-check.py
echo "::endgroup::"

echo "::group::Media PostgreSQL backup and restore verification"
kubectl kustomize clusters/homelab/apps/media-postgres |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    [.[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "data-media-postgres-0")] as $claims |
    [.[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "media-postgres-restore-nfs41")] as $targets |
    [.[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "media-postgres-data-nfs41")] as $writer_targets |
    [.[] | select(.kind == "StatefulSet" and .metadata.name == "media-postgres-local")] as $writers |
    [.[] | select(.kind == "CronJob" and .metadata.name == "media-postgres-backup")] as $backups |
    [.[] | select(.kind == "NetworkPolicy" and .metadata.name == "media-postgres-backup")] as $backup_policies |
    [.[] | select(.kind == "CronJob" and .metadata.name == "media-postgres-restore-verification")] as $restores |
    [.[] | select(.kind == "NetworkPolicy" and .metadata.name == "media-postgres-restore-verification")] as $policies |
    [.[] | select(.kind == "ConfigMap" and (.metadata.name | startswith("media-postgres-restore-verification-")))] as $scripts |
    [.[] | select(.kind == "CiliumNetworkPolicy" and .metadata.name == "media-postgres-backup-egress")] as $transport |
    $backups[0].spec.jobTemplate.spec.template as $backup_template |
    $backup_template.spec as $backup |
    $restores[0].spec.jobTemplate.spec.template as $restore |
    ($claims | length) == 1 and
    ($backups | length) == 1 and
    ($backup_policies | length) == 1 and
    $claims[0].metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false" and
    $claims[0].spec.storageClassName == "nfs-default" and
    ($targets | length) == 1 and
    ($writer_targets | length) == 1 and
    $writer_targets[0].metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false" and
    $writer_targets[0].spec.storageClassName == "qnap-nfs41-retain" and
    $writer_targets[0].spec.accessModes == ["ReadWriteOnce"] and
    $writer_targets[0].spec.resources.requests.storage == "20Gi" and
    ($writers | length) == 1 and
    ([$writers[0].spec.template.spec.volumes[] | .persistentVolumeClaim.claimName // empty]) == ["media-postgres-data-nfs41"] and
    ([$writers[0].spec.template.spec.initContainers[].name] == ["require-real-password", "validate-existing-data"]) and
    ($writers[0].spec.template.spec.containers[] | select(.name == "postgres") | .command) == ["postgres"] and
    all($writers[0].spec.template.spec.volumes[]; .name != "retired-data") and
    $targets[0].metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false" and
    $targets[0].spec.storageClassName == "qnap-nfs41-retain" and
    $targets[0].spec.accessModes == ["ReadWriteOnce"] and
    $claims[0].spec.resources.requests.storage == "20Gi" and
    [$backup.volumes[].persistentVolumeClaim.claimName | select(. != null)] == ["data-media-postgres-0"] and
    $backup.nodeSelector == {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"} and
    $backups[0].metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $restores[0].metadata.labels["homelab.stuhlmuller.dev/batch"] == "exclusive" and
    $backup_template.metadata.labels == {
      "istio.io/dataplane-mode": "ambient",
      "app.kubernetes.io/name": "media-postgres-backup",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $restore.metadata.labels == {
      "app.kubernetes.io/name": "media-postgres-restore-verification",
      "app.kubernetes.io/part-of": "homelab-media",
      "homelab.stuhlmuller.dev/batch": "exclusive"
    } and
    $backup.affinity == {
      "podAntiAffinity": {
        "requiredDuringSchedulingIgnoredDuringExecution": [{
          "topologyKey": "kubernetes.io/hostname",
          "namespaceSelector": {},
          "labelSelector": {"matchLabels": {"homelab.stuhlmuller.dev/batch": "exclusive"}}
        }]
      }
    } and
    $restore.spec.affinity == $backup.affinity and
    any($backup.volumes[]; .secret.secretName == "media-postgres-auth") and
    any($backup.volumes[]; .name == "work" and .emptyDir.medium == "Memory") and
    ($backup.containers[0].command[2] | contains("host=media-postgres.media.svc.cluster.local")) and
    ($backup_policies[0].spec.egress // []) == [] and
    ($transport | length) == 1 and
    ([$transport[0].spec.egress[].toPorts[].ports[] | [.protocol, .port]] ==
      [["UDP", "53"], ["TCP", "53"], ["TCP", "15008"]]) and
    $transport[0].spec.egress[0].toEndpoints[0].matchLabels["k8s:io.kubernetes.pod.namespace"] == "kube-system" and
    $transport[0].spec.egress[0].toEndpoints[0].matchLabels["k8s:k8s-app"] == "kube-dns" and
    $transport[0].spec.egress[1].toEndpoints[0].matchLabels["app.kubernetes.io/name"] == "media-postgres" and
    ($restores | length) == 1 and
    ($policies | length) == 1 and
    ($scripts | length) == 1 and
    $scripts[0].metadata.namespace == $restores[0].metadata.namespace and
    ($scripts[0].data | has("verify-restore.sh")) and
    any($restore.spec.volumes[];
      .name == "script" and .configMap.name == $scripts[0].metadata.name) and
    $restores[0].spec.concurrencyPolicy == "Forbid" and
    $restore.spec.automountServiceAccountToken == false and
    $restore.spec.securityContext.runAsUser == 65534 and
    $restore.spec.securityContext.runAsGroup == 65534 and
    $restore.spec.nodeSelector == {"kubernetes.io/hostname": "zimaboard-1"} and
    $restore.spec.securityContext.seccompProfile == {"type": "RuntimeDefault"} and
    ($restore.spec.containers | map(.name)) == ["verify"] and
    ($restore.spec.initContainers // []) == [] and
    $restore.spec.containers[0].securityContext.seccompProfile == {
      "type": "Localhost", "localhostProfile": "profiles/media-postgres-unix-only.json"
    } and
    $restore.spec.containers[0].securityContext.capabilities.drop == ["ALL"] and
    $restore.spec.containers[0].terminationMessagePath == "/root/restore-termination-log" and
    $restore.spec.containers[0].terminationMessagePolicy == "File" and
    $restore.spec.containers[0].securityContext.readOnlyRootFilesystem == true and
    ($restore.spec.volumes | all(has("secret") | not)) and
    ([$restore.spec.volumes[] | .persistentVolumeClaim // empty] | sort_by(.claimName)) == [
      {"claimName": "data-media-postgres-0", "readOnly": true},
      {"claimName": "media-postgres-restore-nfs41"}
    ] and
    $policies[0].spec.podSelector.matchLabels["app.kubernetes.io/name"] ==
      $restore.metadata.labels["app.kubernetes.io/name"] and
    ($policies[0].spec.policyTypes | sort) == ["Egress", "Ingress"] and
    ($policies[0].spec | (has("egress") or has("ingress")) | not)
  ' >/dev/null
kubectl kustomize clusters/homelab/apps/media-postgres-recovery |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    any(.[];
      .kind == "Job" and (.metadata.name | startswith("media-postgres-restore-")) and
      any(.spec.template.spec.volumes[];
        .persistentVolumeClaim.claimName == "media-postgres-data-nfs41"
      )
    ) and
    any(.[];
      .kind == "CronJob" and .metadata.name == "media-postgres-restore-verification" and
      .spec.suspend == true
    )
  ' >/dev/null
python3 -I scripts/ci/media-postgres-recovery-test.py
echo "::endgroup::"

echo "::group::DNS NetworkPolicy peers"
python3 -I scripts/ci/coredns-placement-test.py
yq -e '.metadata.namespace == "kube-system" and
  (.spec.selector | keys | length) == 1 and
  .spec.selector."k8s-app" == "kube-dns"' \
  clusters/homelab/platform/dns/coredns-service.yaml >/dev/null
yq -e '.metadata.namespace == "kube-system" and
  (.spec.selector | keys | length) == 1 and
  (.spec.selector.matchLabels | keys | length) == 1 and
  .spec.selector.matchLabels."k8s-app" == "kube-dns" and
  .spec.template.metadata.labels."k8s-app" == "kube-dns"' \
  clusters/homelab/platform/dns/coredns-deployment.yaml >/dev/null
(
  rendered="$(mktemp)"
  trap 'rm -f "$rendered"' EXIT
  for overlay in harbor mastodon nix-builder nofx public-tunnel; do
    kubectl kustomize "clusters/homelab/apps/$overlay" >> "$rendered"
    printf '\n---\n' >> "$rendered"
  done
  yq ea -o=json -I=0 '[.]' "$rendered" |
    jq -e '
      [.[] | select(.kind == "CiliumNetworkPolicy" and .metadata.namespace == "harbor" and
                    .metadata.name == "harbor-postgres-backup-egress")] as $backup |
      [$backup[].spec.egress[]? | select(any(.toPorts[]?.ports[]?; .port == "53"))] as $backup_dns |
      [.[] | select(.kind == "CiliumNetworkPolicy" and .metadata.namespace == "public-tunnel" and
                    .metadata.name == "cloudflared")] as $tunnel |
      [$tunnel[].spec.egress[]? | select(any(.toPorts[]?.ports[]?; .port == "53"))] as $tunnel_dns |
      ["harbor/harbor-vulnerability-exporter",
       "harbor/harbor-image-signing",
       "nix-builder/nix-builder", "nofx/nofx-frontend"] as $ids |
      [.[] | select(.kind == "NetworkPolicy") |
        (.metadata.namespace + "/" + .metadata.name) as $id |
        select($ids | index($id)) |
        {id: $id, dns: [.spec.egress[]? | select(any(.ports[]?; .port == 53))]}
      ] as $reviewed |
      [.[] | select(.kind == "CiliumNetworkPolicy" and .metadata.namespace == "mastodon") |
        .spec.endpointSelector.matchLabels["io.cilium.k8s.policy.serviceaccount"] as $sa |
        .spec.egress[]? | select(any(.toPorts[]?.ports[]?; .port == "53")) |
        {sa: $sa, peers: .toEndpoints, ports: .toPorts[0].ports}
      ] as $mastodon_dns |
      ([$mastodon_dns[].sa] | sort) == [
        "mastodon-migrate", "mastodon-owner-bootstrap", "mastodon-sidekiq",
        "mastodon-streaming", "mastodon-web"
      ] and
      all($mastodon_dns[];
        .peers == $backup_dns[0].toEndpoints and .ports == $backup_dns[0].toPorts[0].ports) and
      ($backup | length) == 1 and
      $backup[0].spec.endpointSelector.matchLabels == {
        "app.kubernetes.io/name": "harbor-postgres-backup",
        "io.cilium.k8s.policy.serviceaccount": "harbor-postgres-backup"
      } and
      $backup_dns == [{
        "toEndpoints": [{"matchLabels": {
          "k8s:io.kubernetes.pod.namespace": "kube-system",
          "k8s:k8s-app": "kube-dns",
          "io.cilium.k8s.policy.serviceaccount": "coredns"
        }}],
        "toPorts": [{"ports": [{"protocol": "UDP", "port": "53"}, {"protocol": "TCP", "port": "53"}]}]
      }] and
      ($tunnel | length) == 1 and
      $tunnel[0].spec.endpointSelector.matchLabels["io.cilium.k8s.policy.serviceaccount"] == "cloudflared" and
      $tunnel_dns == $backup_dns and
      ($reviewed | map(.id) | sort) == ($ids | sort) and
      all($reviewed[];
        (.dns | length) == 1 and
        .dns[0].to == [{
          "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}},
          "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}}
        }] and
        ([.dns[0].ports[] | {protocol, port}] | sort_by(.protocol)) ==
          [{"protocol": "TCP", "port": 53}, {"protocol": "UDP", "port": 53}]
      )
    ' >/dev/null
)
echo "::endgroup::"

echo "::group::Argo CD project and shared SSM namespaces"
yq ea -o=json -I=0 '[.]' clusters/homelab/argocd/self-management/appproject.yaml |
  jq -e '
    [.[] | select(.kind == "AppProject" and .metadata.name == "homelab")][0].spec as $project |
    ([$project.clusterResourceWhitelist[]
      | select(.group == "tailscale.com" or .group == "*")
      | select(.kind == "ProxyGroup" or .kind == "*")] ==
      [{"group":"tailscale.com","kind":"ProxyGroup","name":"homelab-ci-api"}]) and
    any($project.sourceRepos[]; . == "https://github.com/Stuhlmuller/homelab.git") and
    any($project.destinations[]; . == {
      "server": "https://kubernetes.default.svc",
      "namespace": "argocd"
    }) and
    all($project.destinations[]; .namespace | IN("octelium", "octelium-client", "octelium-storage") | not) and
    any($project.destinations[]; . == {
      "server": "https://kubernetes.default.svc",
      "namespace": "octelium-public"
    }) and
    any($project.destinations[]; . == {
      "server": "https://kubernetes.default.svc",
      "namespace": "public-tunnel"
    }) and
    any($project.clusterResourceWhitelist[]; . == {
      "group": "rbac.authorization.k8s.io",
      "kind": "ClusterRole"
    }) and
    any($project.clusterResourceWhitelist[]; . == {
      "group": "rbac.authorization.k8s.io",
      "kind": "ClusterRoleBinding"
    })
  ' >/dev/null
yq -e '
  ([.spec.conditions[].namespaces[] | select(test("^octelium(-client|-storage)?$"))] | length) == 0 and
  ([.spec.conditions[].namespaces[] | select(. == "octelium-public")] | length) == 1 and
  ([.spec.conditions[].namespaces[] | select(. == "public-tunnel")] | length) == 1 and
  ([.spec.conditions[].namespaces[] | select(. == "cordium-runners")] | length) == 1
' clusters/homelab/apps/external-secrets/cluster-secret-store.yaml >/dev/null
python3 -I scripts/ci/external-secrets-recovery-test.py
echo "::endgroup::"

echo "::group::Prowlarr config normalization"
bash scripts/ci/prowlarr-config-check.sh
echo "::endgroup::"

echo "::group::Octelium catalog security contracts"
yq ea -o=json -I=0 '[.]' openwiki/examples/octelium/homelab-services.yaml |
  jq -e '
    [.[] | select(.kind == "User" and .metadata.name == "homelab-ci")] as $users |
    [.[] | select(.kind == "User" and .metadata.name == "homelab-ci-plan")] as $plan_users |
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-ci-kubernetes-api-access")] as $policies |
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-ci-kubernetes-api-plan-access")] as $plan_policies |
    [.[] | select(.kind == "Service" and .metadata.name == "kubernetes-api-ci")] as $kube_api_ci |
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-human-web-access")] as $human |
    [.[] | select(.kind == "Service" and .metadata.name == "multica")] as $multica |
    [.[] | select(.kind == "Service" and .metadata.name == "nofx")] as $nofx |
    [.[] | select(.kind == "Namespace" and .metadata.name == "oce")] as $oce_namespace |
    [.[] | select(.kind == "Service" and .metadata.name == "console.oce")] as $oce_console |
    [.[] | select(.kind == "Service" and .metadata.name == "openclaw")] as $openclaw_redirect |
    ($users | length) == 1 and
    $users[0].spec.type == "WORKLOAD" and
    $users[0].spec.session.clientlessDuration == {"days": 30} and
    $users[0].spec.session.accessTokenDuration == {"days": 30} and
    ($plan_users | length) == 1 and
    $plan_users[0].spec.type == "WORKLOAD" and
    $plan_users[0].spec.session.clientlessDuration == {"days": 30} and
    $plan_users[0].spec.session.accessTokenDuration == {"days": 30} and
    ($kube_api_ci | length) == 1 and
    $kube_api_ci[0].spec.authorization.policies == [
      "homelab-ci-kubernetes-api-access",
      "homelab-ci-kubernetes-api-plan-access"
    ] and
    ($nofx | length) == 1 and
    $nofx[0].spec.isAnonymous == false and
    $nofx[0].spec.authorization.policies == ["homelab-human-web-access"] and
    $nofx[0].spec.config.http.header.authorizationMode == "PASS" and
    ($oce_namespace | length) == 1 and
    $oce_namespace[0].spec.authorization.policies == ["homelab-human-web-access"] and
    ($oce_console | length) == 1 and
    $oce_console[0].spec.isPublic == true and
    $oce_console[0].spec.isAnonymous == false and
    $oce_console[0].spec.mode == "WEB" and
    $oce_console[0].spec.port == 80 and
    $oce_console[0].spec.authorization.policies == ["homelab-human-web-access"] and
    $oce_console[0].spec.config.upstream.url == "http://openclaw-enterprise-api.openclaw-system.svc.cluster.local:8080" and
    $oce_console[0].spec.config.http.header.host.preserve == true and
    $oce_console[0].spec.config.http.header.removeRequestHeaders == [
      "Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Port",
      "X-Forwarded-Proto", "X-Real-IP"] and
    ($openclaw_redirect | length) == 1 and
    $openclaw_redirect[0].spec.isAnonymous == false and
    $openclaw_redirect[0].spec.authorization.policies == ["homelab-human-web-access"] and
    ($openclaw_redirect[0].spec.config | has("upstream") | not) and
    $openclaw_redirect[0].spec.config.http.plugins == [{
      "name": "enterprise-redirect", "phase": "POST_AUTH",
      "condition": {"matchAny": true},
      "direct": {"statusCode": 303, "headers": [
        {"key": "Location", "value": "https://console.oce.stinkyboi.com/"},
        {"key": "Cache-Control", "value": "no-store"}]}
    }] and
    ($human | length) == 1 and
    ($human[0].spec.rules[0].condition.all.of | any(.any.of == [
      {"match": "ctx.session.status.type == \"CLIENT\""},
      {"match": "ctx.session.status.type == \"CLIENTLESS\" && ctx.session.status.isBrowser"}
    ])) and
    ($multica | length) == 1 and
    $multica[0].spec.isPublic == true and
    ($multica[0].spec.isAnonymous // false) == false and
    $multica[0].spec.mode == "WEB" and
    $multica[0].spec.port == 80 and
    $multica[0].spec.authorization.policies == ["homelab-human-web-access"] and
    $multica[0].spec.config.http.header.authorizationMode == "PASS" and
    ($policies | length) == 1 and
    $policies[0].spec.rules == [{
      "name": "kubernetes-api-service",
      "effect": "ALLOW",
      "condition": {"all": {"of": [
        {"match": "ctx.user.metadata.name == \"homelab-ci\""},
        {"match": "ctx.user.spec.type == \"WORKLOAD\""},
        {"match": "ctx.session.status.type == \"CLIENTLESS\""},
        {"match": "ctx.service.metadata.name == \"kubernetes-api-ci.default\""},
        {"match": "ctx.service.spec.mode == \"KUBERNETES\""}
      ]}}
    }] and
    ($plan_policies | length) == 1 and
    $plan_policies[0].spec.rules == [
      {
        "name": "deny-non-dry-run-writes",
        "effect": "DENY",
        "priority": -4,
        "condition": {"all": {"of": [
          {"match": "ctx.user.metadata.name == \"homelab-ci-plan\""},
          {"match": "ctx.service.metadata.name == \"kubernetes-api-ci.default\""},
          {"match": "ctx.request.kubernetes.verb in [\"create\", \"update\", \"patch\", \"delete\", \"deletecollection\"]"},
          {"match": "!has(ctx.request.kubernetes.http.queryParams.dryRun) || ctx.request.kubernetes.http.queryParams.dryRun != \"All\""}
        ]}}
      },
      {
        "name": "deny-subresources",
        "effect": "DENY",
        "priority": -4,
        "condition": {"all": {"of": [
          {"match": "ctx.user.metadata.name == \"homelab-ci-plan\""},
          {"match": "ctx.service.metadata.name == \"kubernetes-api-ci.default\""},
          {"match": "has(ctx.request.kubernetes.subresource)"}
        ]}}
      },
      {
        "name": "read-or-dry-run",
        "effect": "ALLOW",
        "condition": {"all": {"of": [
          {"match": "ctx.user.metadata.name == \"homelab-ci-plan\""},
          {"match": "ctx.user.spec.type == \"WORKLOAD\""},
          {"match": "ctx.session.status.type == \"CLIENTLESS\""},
          {"match": "ctx.service.metadata.name == \"kubernetes-api-ci.default\""},
          {"match": "ctx.service.spec.mode == \"KUBERNETES\""},
          {"match": "!has(ctx.request.kubernetes.subresource)"},
          {"any": {"of": [
            {"match": "ctx.request.kubernetes.http.method in [\"GET\", \"HEAD\"] && ctx.request.kubernetes.verb in [\"get\", \"list\", \"watch\"]"},
            {"match": "ctx.request.kubernetes.verb in [\"create\", \"update\", \"patch\", \"delete\", \"deletecollection\"] && ctx.request.kubernetes.http.queryParams.dryRun == \"All\""}
          ]}}
        ]}}
      }
    ]
  ' >/dev/null
echo "::endgroup::"

echo "::group::Terragrunt pull request gate"
yq -o=json '.' .github/workflows/terragrunt-plan.yml |
  jq -e --slurpfile validation <(yq -o=json '.' .github/workflows/validate.yml) '
    $validation[0] as $validate |
    $validate.jobs.repo as $repo |
    [.jobs["plan-scope"].steps[] | select(.id == "live-plan-scope")] as $scope |
    [.jobs["terragrunt-plan"].steps[] | select(.name == "Cache Terragrunt Providers")] as $provider_cache |
    [.jobs["terragrunt-plan"].steps[] | select(.name == "Verify Live Plan Inputs")] as $plan_inputs |
    [.jobs["terragrunt-plan"].steps[] | select(.name == "Configure AWS Credentials")] as $aws_credentials |
    [.jobs["terragrunt-plan"].steps[] | select(.name == "Run Live Terragrunt Plan")] as $live_plan |
    (.on | keys) == ["pull_request"] and
    .on.pull_request.types == ["opened", "synchronize", "reopened", "ready_for_review", "edited"] and
    .on.pull_request.paths == null and
    .concurrency == null and
    (.jobs | keys | sort) == ["plan-scope", "terragrunt-gate", "terragrunt-plan"] and
    .jobs["plan-scope"].permissions == {"contents": "read"} and
    .jobs["plan-scope"].steps[0].with["fetch-depth"] == 0 and
    .jobs["plan-scope"].outputs["requires-live-plan"] == "${{ steps.live-plan-scope.outputs.requires-live-plan }}" and
    ($scope | length) == 1 and
    $scope[0].env.BASE_REF == "${{ github.base_ref }}" and
    ($scope[0].run | type) == "string" and
    ([.jobs["plan-scope"].steps[].name] == ["Check Out Repository", "Detect Live Terragrunt Plan Scope"]) and
    $validate.on.pull_request.branches == null and
    ($validate.on.pull_request + {"branches": ["main"]}) == .on.pull_request and
    $repo.if == null and $repo.needs == null and
    ([$repo.steps[] | select(.name == "Verify Offline Checks" or .name == "Run Static Checks")] |
      length == 2 and
      .[0].name == "Verify Offline Checks" and .[0].if == null and
      .[0].run == "bash scripts/ci/offline-validation.sh" and
      .[1].name == "Run Static Checks" and .[1].if == "github.event_name == '\''pull_request'\''" and
      .[1].run == "bash scripts/ci/static-checks.sh --offline-verified") and
    .jobs["terragrunt-plan"].needs == ["plan-scope"] and
    .jobs["terragrunt-plan"].concurrency == {
      "group": "terragrunt-plan-${{ github.event.pull_request.number }}",
      "cancel-in-progress": false,
      "queue": "max"
    } and
    .jobs["plan-scope"].concurrency == null and
    .jobs["terragrunt-gate"].concurrency == null and
    .jobs["terragrunt-plan"].if == "github.base_ref == '\''main'\'' && github.event.pull_request.head.repo.full_name == github.repository && needs.plan-scope.outputs.requires-live-plan == '\''true'\''" and
    .jobs["terragrunt-gate"].steps[0].env.TRUSTED_HEAD == "${{ github.base_ref == '\''main'\'' && github.event.pull_request.head.repo.full_name == github.repository }}" and
    .jobs["terragrunt-plan"].environment == {"name": "homelab-plan"} and
    .jobs["terragrunt-plan"].permissions == {
      "contents": "read",
      "id-token": "write"
    } and
    .jobs["terragrunt-plan"].env == null and
    ($provider_cache | length) == 1 and
    $provider_cache[0].uses == "actions/cache@0057852bfaa89a56745cba8c7296529d2fc39830" and
    $provider_cache[0].with.path == "~/.cache/terragrunt/providers" and
    $provider_cache[0].env == null and
    ($plan_inputs | length) == 1 and
    $plan_inputs[0].env == {
      "AWS_PLAN_ROLE_ARN": "${{ vars.AWS_ROLE_TO_ASSUME_HOMELAB || secrets.AWS_ROLE_TO_ASSUME_HOMELAB }}"
    } and
    ($aws_credentials | length) == 1 and
    $aws_credentials[0].with["role-to-assume"] == "${{ vars.AWS_ROLE_TO_ASSUME_HOMELAB || secrets.AWS_ROLE_TO_ASSUME_HOMELAB }}" and
    ($live_plan | length) == 1 and
    $live_plan[0].env == {
      "BASE_REF": "${{ github.base_ref }}",
      "ARM_CLIENT_ID": "${{ secrets.AZUREAD_CLIENT_ID }}",
      "ARM_USE_OIDC": "true",
      "ARM_USE_CLI": "false",
      "ARM_USE_MSI": "false",
      "ARM_TENANT_ID": "${{ secrets.AZUREAD_TENANT_ID }}"
    } and
    ([.jobs["terragrunt-plan"].steps[] |
      .env.ARM_CLIENT_SECRET // empty] | length) == 0 and
    (. | tostring | contains("update-pr-plan-description") | not) and
    (. | tostring | contains("pull-requests") | not) and
    ([.jobs | to_entries[] | select(.value.environment != null) | .key]) == ["terragrunt-plan"] and
    .jobs["terragrunt-gate"].if == "${{ !cancelled() }}" and
    .jobs["terragrunt-gate"].needs == ["plan-scope", "terragrunt-plan"] and
    .jobs["terragrunt-gate"].permissions == {} and
    .jobs["terragrunt-gate"].environment == null and
    (.jobs["terragrunt-gate"] | tostring | contains("secrets") | not) and
    (.jobs["terragrunt-gate"].steps | length) == 1 and
    (.jobs["terragrunt-gate"].steps[0].run | type) == "string"
  ' >/dev/null
scope_body_sha256="$(
  yq -r '.jobs."plan-scope".steps[] | select(.id == "live-plan-scope") | .run' \
    .github/workflows/terragrunt-plan.yml |
    sha256sum |
    cut -d' ' -f1
)"
gate_body_sha256="$(
  yq -r '.jobs."terragrunt-gate".steps[0].run' .github/workflows/terragrunt-plan.yml |
    sha256sum |
    cut -d' ' -f1
)"
[[ "$scope_body_sha256" == "d71625ab0f92c1effac7654d8de56d87935b90d70c282b9de49f20687b8db167" ]] || {
  echo "Live-plan scope body changed; review it and update its exact security hash." >&2
  exit 1
}
[[ "$gate_body_sha256" == "daf49edfc832bd4d292ec88853fe1eac7b2399f950bc527962c94c03dd8ab0ad" ]] || {
  echo "Terragrunt gate body changed; review it and update its exact security hash." >&2
  exit 1
}

workflow_sha256() {
  yq -o=json '.' "$1" |
    jq -cS '.' |
    sha256sum |
    cut -d' ' -f1
}

credentialed_job_inventory="$({
  while IFS= read -r -d '' workflow; do
    yq -o=json '.' "$workflow" |
      jq -r --arg workflow "$workflow" '
        def has_write($permissions):
          if ($permissions | type) == "object" then
            any($permissions[]; . == "write")
          else
            $permissions == "write-all"
          end;
        def credential_context($text):
          $text | ascii_downcase |
          test("(^|[^A-Za-z0-9_])(secrets|github)([^A-Za-z0-9_]|$)");

        . as $document |
        (.permissions // {}) as $workflow_permissions |
        ((.env // {}) | tostring) as $workflow_env_text |
        .jobs | to_entries[] |
        . as $entry |
        ($entry.value | tostring) as $job_text |
        select(
          ($entry.value.environment? != null) or
          credential_context($job_text) or
          credential_context($workflow_env_text) or
          (($document.on | tostring) | contains("workflow_call")) or
          has_write($entry.value.permissions // {}) or
          has_write($workflow_permissions)
        ) |
        "\($workflow):\($entry.key)"
      '
  done < <(find .github/workflows -maxdepth 1 -type f \( -name '*.yml' -o -name '*.yaml' \) -print0)
} | LC_ALL=C sort)"
jq -en '
  def credential_context($text):
    $text | ascii_downcase |
    test("(^|[^A-Za-z0-9_])(secrets|github)([^A-Za-z0-9_]|$)");
  credential_context("${{ GITHUB [ \"token\" ] }}") and
  credential_context("${{ SECRETS [ \"NAME\" ] }}") and
  credential_context("${{ toJSON(GITHUB) }}")
' >/dev/null
expected_credentialed_job_inventory="$({
  printf '%s\n' \
    '.github/workflows/agentbox-images.yml:published-digest' \
    '.github/workflows/agentbox-images.yml:publish' \
    '.github/workflows/agentbox-images.yml:test-build' \
    '.github/workflows/affine-paired-checkpoint.yml:checkpoint' \
    '.github/workflows/affine-paired-checkpoint.yml:static-policy' \
    '.github/workflows/bulldozer-credential.yml:credential' \
    '.github/workflows/bulldozer-credential.yml:static-policy' \
    '.github/workflows/cilium-migration-check.yml:coexistence' \
    '.github/workflows/cilium-migration-check.yml:preflight-checks' \
    '.github/workflows/cilium-migration-check.yml:route-preflight' \
    '.github/workflows/codeql.yml:analyze-actions' \
    '.github/workflows/codeql.yml:analyze-python' \
    '.github/workflows/codex-review-gate.yml:verify' \
    '.github/workflows/deluge-vpn-credentials.yml:credential' \
    '.github/workflows/deluge-vpn-credentials.yml:static-policy' \
    '.github/workflows/deluge-vpn-image.yml:published-digest' \
    '.github/workflows/deluge-vpn-image.yml:publish' \
    '.github/workflows/deluge-vpn-image.yml:test-build' \
    '.github/workflows/deployment-checks.yml:validate' \
    '.github/workflows/entra-oidc-verify.yml:authorize' \
    '.github/workflows/entra-oidc-verify.yml:verify' \
    '.github/workflows/harbor-core-images.yml:publish' \
    '.github/workflows/harbor-core-images.yml:published-digest' \
    '.github/workflows/harbor-core-images.yml:scope' \
    '.github/workflows/harbor-helm-charts.yml:publish' \
    '.github/workflows/harbor-helm-charts.yml:validate' \
    '.github/workflows/harbor-mirror.yml:mirror' \
    '.github/workflows/harbor-mirror.yml:static-policy' \
    '.github/workflows/harbor-native-chainguard-receipt-provenance.yml:verify' \
    '.github/workflows/harbor-native-chainguard-receipt.yml:receipt' \
    '.github/workflows/harbor-native-chainguard-receipt.yml:static-policy' \
    '.github/workflows/langfuse-postgres-checkpoint.yml:checkpoint' \
    '.github/workflows/langfuse-postgres-checkpoint.yml:static-policy' \
    '.github/workflows/langfuse-postgres-object-restore.yml:restore' \
    '.github/workflows/langfuse-postgres-object-restore.yml:static-policy' \
    '.github/workflows/lint.yml:build' \
    '.github/workflows/litellm-provider-credential.yml:credential' \
    '.github/workflows/litellm-provider-credential.yml:static-policy' \
    '.github/workflows/mastodon-smtp-credential.yml:credential' \
    '.github/workflows/mastodon-smtp-credential.yml:static-policy' \
    '.github/workflows/n8n-paired-checkpoint.yml:checkpoint' \
    '.github/workflows/n8n-paired-checkpoint.yml:static-policy' \
    '.github/workflows/nofx-images.yml:publish' \
    '.github/workflows/nofx-images.yml:published-digests' \
    '.github/workflows/nofx-images.yml:test-build' \
    '.github/workflows/nofx-registry-credential.yml:credential' \
    '.github/workflows/nofx-registry-credential.yml:static-policy' \
    '.github/workflows/openclaw-config.yml:native-batch' \
    '.github/workflows/openclaw-enterprise-images.yml:publish' \
    '.github/workflows/openclaw-enterprise-model-credential.yml:credential' \
    '.github/workflows/openclaw-enterprise-model-credential.yml:static-policy' \
    '.github/workflows/openclaw-enterprise-operator-smoke.yml:build-operator' \
    '.github/workflows/release.yml:release' \
    '.github/workflows/terragrunt-apply.yml:static-policy' \
    '.github/workflows/terragrunt-apply.yml:terragrunt-apply' \
    '.github/workflows/terragrunt-plan.yml:plan-scope' \
    '.github/workflows/terragrunt-plan.yml:terragrunt-gate' \
    '.github/workflows/terragrunt-plan.yml:terragrunt-plan' \
    '.github/workflows/validate.yml:harbor-core-compatibility' \
    '.github/workflows/validate.yml:image-policy' \
    '.github/workflows/validate.yml:network-policy' \
    '.github/workflows/validate.yml:repo' \
    '.github/workflows/validate.yml:runtime-scope'
} | LC_ALL=C sort)"
[[ "$credentialed_job_inventory" == "$expected_credentialed_job_inventory" ]] || {
  echo "Credentialed workflow-job inventory changed; review and hash every exact job." >&2
  diff -u \
    <(printf '%s\n' "$expected_credentialed_job_inventory") \
    <(printf '%s\n' "$credentialed_job_inventory") >&2 || true
  exit 1
}

for workflow in .github/workflows/*.yml; do
  workflow_json="$(yq -o=json '.' "$workflow")"
  jq -e '
    all(.jobs[] | select(.uses == "./.github/workflows/deployment-checks.yml");
      .permissions == {"contents":"read"} or .permissions == {"contents":"read","actions":"read"})
  ' <<<"$workflow_json" >/dev/null || {
    echo "Deployment Checks callers must explicitly limit their token to read-only access: $workflow" >&2
    exit 1
  }
  jq -e --arg workflow "$workflow" '
    (if $workflow == ".github/workflows/release.yml" then
       .on == {"push": {"branches": ["main"]}}
     else
       all((.on // {} | objects | to_entries[] | select(.value | type == "object"));
         (.value | has("branches-ignore") | not) and
         ((.value | has("branches") | not) or
          (.value.branches == ["main"] and
           (.key == "push" or
            (.key == "pull_request" and
             ($workflow == ".github/workflows/codeql.yml" or $workflow == ".github/workflows/terragrunt-plan.yml"))))))
     end) and
    if (.on // {} | has("pull_request")) then
      (.on.pull_request.types | index("edited") != null)
    else true end
  ' <<<"$workflow_json" >/dev/null || {
    echo "Workflows must check pull requests when retargeted and restrict any filtered push to main: $workflow" >&2
    exit 1
  }
  jq -e '
    if (.on // {} | has("pull_request")) then
      [.permissions, .jobs[].permissions] |
      all(. != "write-all" and (type != "object" or .statuses != "write"))
    else true end
  ' <<<"$workflow_json" >/dev/null || {
    echo "Pull-request workflow can forge protected commit statuses: $workflow" >&2
    exit 1
  }
done

while read -r workflow expected_hash; do
  [[ "$(workflow_sha256 "$workflow")" == "$expected_hash" ]] || {
    echo "Credential-bearing workflow changed; review it and update its exact security hash: $workflow" >&2
    exit 1
  }
done <<'EOF'
.github/workflows/agentbox-images.yml 449f8cada2e722e49edc245afb1f38ed5f4243ef9b2b0bee10ec067ef63fec73
.github/workflows/affine-paired-checkpoint.yml 5488694cc9e07a5deefbd9715b1d1345bf1aa0917bd6ba6bac4854e211874e87
.github/workflows/cilium-migration-check.yml 97ba91d627e5aaed4eddb298aab5d0e108290ad12fc14a6e2a8c1bed92af932e
.github/workflows/codex-review-gate.yml 8169b12c7d6ea1a3ecfcefff9c32cbbb50d1f123cde2af6afc949f685defece1
.github/workflows/bulldozer-credential.yml 6dadb2ee378c574a2da4472c1d0d3c07dbcf16790eee872a865fb16afab26c1c
.github/workflows/deluge-vpn-credentials.yml 82b53560b950e645a707604d690670a1215f14a87be545d0b95a66aaf824a955
.github/workflows/deluge-vpn-image.yml c596ffdb8bed95d31a097752cbaca247408d38920451998e4a1e7f1d70c4a967
.github/workflows/deployment-checks.yml 28aa817df1cd8e86beeb51836b3012c7910e54d51502215ec8c7341724492337
.github/workflows/entra-oidc-verify.yml ff7b5f747f6d3d01d40286df3f4bedc956145bfc06f2952016fab10b5538e0ab
.github/workflows/codeql.yml 5f8f1d38c38311c32c39b6cc54ee90b792680d9db0c846d46470177e487dd254
.github/workflows/harbor-core-images.yml 061851766090b5f5797ea42c2d2c228238cccaf2dcde58f16f1f8b388fe3e2c6
.github/workflows/harbor-helm-charts.yml 09b978a7cd3a991fe6efb90ad6174d07615ea156627644fc6ddf170da6b46815
.github/workflows/harbor-mirror.yml 22fbf2ece72771d67aae88c780626f0256b557635ee8b53a690e2ae1f25e1661
.github/workflows/harbor-native-chainguard-receipt-provenance.yml 1fd8b998454b8a2dc438c98bf521eda7deed6039e1706206f040bdf79c6ebd2d
.github/workflows/harbor-native-chainguard-receipt.yml a3ac6c654ba59eba010eaf1412b464ce9504332d93938f4785895e92a80b3f25
.github/workflows/langfuse-postgres-checkpoint.yml 362f69dd6c5d5ed3df644759eb3c9fd58e147789f92a89a62bc6c16fac44f704
.github/workflows/langfuse-postgres-object-restore.yml b9918aa396f48ac44bc9afdf00b2b9f839193dba5f423ebae899ab4ce0e3b1af
.github/workflows/lint.yml f1154bba8c556b076e0f27cadb73f3b40007b2556536969d1fe989f19bfd1c49
.github/workflows/nofx-images.yml cc31d800715d570a993e647b57439db7b7343cd33a19352fc846366dbecbd67a
.github/workflows/openclaw-enterprise-images.yml 88541989abbfc7fd106c9590d8021ffd2fb26475cabec52ecb22d2d744a27dc5
.github/workflows/openclaw-enterprise-model-credential.yml ccce47f81f280de7205dc7c0e7b81fb2b262a1e76fe37953ac5e098ecacc8103
.github/workflows/nofx-registry-credential.yml cbb99856cac07aa585ea1e84b8cd592f3dfbb486d5f7280e53644047f8ffe9ce
.github/workflows/litellm-provider-credential.yml 7c44a08aec66758be82e970d9a9dc37166b9181e3e9d14c925bbb1c56e0a901e
.github/workflows/mastodon-smtp-credential.yml d79203ff4d29281aa40dd7290f89dde7adda88eeb65e7c360ff29aed7caf86f1
.github/workflows/n8n-paired-checkpoint.yml b8a4b4a22f13cb7808e791f5601924ef6f3a8ac3f0f24e08b199202eef106a48
.github/workflows/release.yml 329627fc53a323b35f93b55f9fc1935d36ac1db324ba9d675cf3d2ac82c3657e
.github/workflows/terragrunt-apply.yml 631df88bf32dff69eb4171f529ab35892d04fdf02cfa4a495705787395168869
.github/workflows/terragrunt-plan.yml 44b0b99e8bb2f34a712fe7b046de1d704ca3ca0b577168340588d15ebfb993f2
.github/workflows/openclaw-config.yml 3016fdfe8f25f8eb0163edbc01cc7cfc6e9946e73cc6f93f926cb0055bb3e381
.github/workflows/openclaw-enterprise-operator-smoke.yml 7140885c7e3a106d972ee320a77c2469517efb58e882b4232ebac4fbc0c025d0
.github/workflows/validate.yml 8b007798d6be0ca3dd963804bf501621840c3a0b6e60b01be5897b42e4b1bc1f
EOF
echo "::endgroup::"

echo "::group::Exact workflow dispatch commits"
for workflow_job in \
  '.github/workflows/agentbox-images.yml:publish' \
  '.github/workflows/bulldozer-credential.yml:static-policy' \
  '.github/workflows/deluge-vpn-image.yml:publish' \
  '.github/workflows/entra-oidc-verify.yml:verify' \
  '.github/workflows/harbor-native-chainguard-receipt.yml:static-policy' \
  '.github/workflows/langfuse-postgres-checkpoint.yml:static-policy' \
  '.github/workflows/langfuse-postgres-object-restore.yml:static-policy' \
  '.github/workflows/openclaw-enterprise-images.yml:publish' \
  '.github/workflows/openclaw-enterprise-model-credential.yml:static-policy' \
  '.github/workflows/nofx-images.yml:test-build' \
  '.github/workflows/nofx-registry-credential.yml:static-policy' \
  '.github/workflows/litellm-provider-credential.yml:static-policy' \
  '.github/workflows/mastodon-smtp-credential.yml:static-policy' \
  '.github/workflows/n8n-paired-checkpoint.yml:static-policy'; do
  workflow="${workflow_job%%:*}"
  job="${workflow_job##*:}"
  yq -o=json '.' "$workflow" |
    jq -e --arg job "$job" '
      .on.workflow_dispatch.inputs.expected_sha.required == true and
      .jobs[$job].steps[0].name == "Verify Dispatch Commit" and
      .jobs[$job].steps[0].env.ACTUAL_SHA == "${{ github.sha }}" and
      .jobs[$job].steps[0].env.EXPECTED_SHA == "${{ inputs.expected_sha }}" and
      (.jobs[$job].steps[0].run | contains("test \"${ACTUAL_SHA}\" = \"${EXPECTED_SHA}\""))
    ' >/dev/null
done
yq -o=json '.' .github/workflows/harbor-mirror.yml |
  jq -e '
    (.on | keys) == ["push", "schedule"] and
    (.on.push | keys) == ["branches", "paths"] and
    .on.push.branches == ["main"] and
    (.on.push.paths | contains(["scripts/config/harbor-*.json", "scripts/ci/harbor-*",
      ".github/workflows/harbor-mirror.yml"])) and
    .on.schedule == [{"cron":"23 7 * * 0"}] and
    .["run-name"] == "Mirror all @ ${{ github.sha }}" and
    .concurrency == {"group":"harbor-mirror-production", "cancel-in-progress":false} and
    .jobs["static-policy"].permissions == {"contents":"read"} and
    .jobs["static-policy"].steps[0].name == "Verify Protected Main Trigger" and
    (.jobs["static-policy"].steps[0].run |
      contains("GITHUB_REPOSITORY") and contains("refs/heads/main") and
      contains("GITHUB_SHA") and contains("GITHUB_EVENT_NAME")) and
    .jobs.mirror.needs == ["static-policy"] and
    .jobs.mirror.strategy["max-parallel"] == 1 and
    .jobs.mirror.environment.name == "homelab-production" and
    .jobs.mirror.permissions == {"contents":"read","id-token":"write"} and
    any(.jobs.mirror.steps[]; .name == "Verify Publication Source Before Credentials" and
      .run == "bash scripts/ci/harbor-publication-source.sh all")
  ' >/dev/null
yq -o=json '.' .github/workflows/harbor-core-images.yml |
  jq -e '
    (.on | keys) == ["push"] and
    .on.push.branches == ["main"] and
    (.on.push | keys) == ["branches"] and
    .jobs.scope.permissions == {"actions":"read"} and
    (.jobs.scope | has("env") | not) and
    (.jobs.scope.steps[0] | has("env") | not) and
    .jobs.scope.steps[-1].env == {"GH_TOKEN":"${{ github.token }}"} and
    .jobs.publish.needs == "scope" and
    (.jobs.scope.steps[-1].run | contains("harbor-core-scope.py") and contains("git ls-remote")) and
    (.jobs.publish.if | contains("needs.scope.outputs.changed")) and
    (.jobs.scope.if | contains("github.repository == '\''Stuhlmuller/homelab'\''") and
      contains("github.ref == '\''refs/heads/main'\''") and contains("github.event_name == '\''push'\''")) and
    .jobs.publish.steps[0].name == "Verify Protected Main Push" and
    .jobs.publish.steps[0].env.ACTUAL_SHA == "${{ github.sha }}" and
    (.jobs.publish.steps[0].env | has("EXPECTED_SHA") | not) and
    (.jobs.publish.steps[0].run | contains("GITHUB_REF") and contains("GITHUB_EVENT_NAME") and contains("git ls-remote")) and
    any(.jobs.publish.steps[]; .name == "Verify Current Main Commit" and
      .env.ACTUAL_SHA == "${{ github.sha }}" and
      (.run | contains("git rev-parse HEAD") and contains("git ls-remote"))) and
    .jobs.publish.environment.name == "homelab-production" and
    .jobs.publish.permissions == {"contents":"read","id-token":"write"} and
    ([.jobs.publish.steps[].name | select(contains("Bootstrap"))] | length == 0)
  ' >/dev/null || {
    echo "Harbor Core publication must remain an exact protected-main push with reviewed approval, current-main and no-ECR gates." >&2
    exit 1
  }
yq -o=json '.' .github/workflows/affine-paired-checkpoint.yml |
  jq -e '
    .on.workflow_dispatch.inputs.expected_sha.required == true and
    .jobs["static-policy"] == {
      "uses": "./.github/workflows/deployment-checks.yml",
      "permissions": {"contents": "read"},
      "with": {"expected_sha": "${{ inputs.expected_sha }}"}
    }
  ' >/dev/null
yq -o=json '.' .github/workflows/terragrunt-apply.yml |
  jq -e --arg eligible "\${{ inputs.argocd_app != '' && !inputs.retire_argocd_app && !inputs.existing_argocd_only && !inputs.repair_argocd_app_state && !inputs.application_backup_storage }}" '
    .on.workflow_dispatch.inputs.expected_sha.required == true and
    .jobs["static-policy"] == {
      "uses": "./.github/workflows/deployment-checks.yml",
      "permissions": {"actions": "read", "contents": "read"},
      "with": {"expected_sha": "${{ inputs.expected_sha }}", "reuse_main_offline": $eligible}
    }
  ' >/dev/null
yq -o=json '.' .github/workflows/harbor-native-chainguard-receipt.yml |
  jq -e '
    (.on | keys) == ["workflow_dispatch"] and
    .on.workflow_dispatch.inputs == {
      "expected_sha": {
        "description": "Exact current main commit containing the reviewed native Chainguard contract",
        "required": true,
        "type": "string"
      }
    } and
    .permissions == {} and
    .env == null and
    (.jobs | keys | sort) == ["receipt", "static-policy"] and
    .jobs["static-policy"].permissions == {"contents": "read"} and
    .jobs.receipt.needs == ["static-policy"] and
    .jobs.receipt.environment == {"name": "homelab-production"} and
    .jobs.receipt.permissions == {"contents": "read", "id-token": "write"} and
    .jobs.receipt.concurrency == {"group": "harbor-native-chainguard-receipt", "cancel-in-progress": false} and
    ([.jobs.receipt.steps[] | select(.name == "Configure Exact Receipt Credential Access")] | length) == 1 and
    ([.jobs.receipt.steps[] | select(.name == "Configure Exact Receipt Credential Access")][0].uses ==
      "chainguard-actions/aws-actions-configure-aws-credentials@2ea09546a514e2cbdbe87dd880db44555f7d3508") and
    ([.jobs.receipt.steps[] | select(.name == "Configure Exact Receipt Credential Access")][0].with["inline-session-policy"] |
      contains("parameter/homelab/harbor/robot-pull-password") and
      contains("parameter/homelab/harbor/robot-scan-password") and
      contains("ssm:GetParameter") and contains("kms:ViaService")) and
    ([.jobs.receipt.steps[] | select(.name == "Verify Native Imports Without Exposing Transport Output")][0].env == {
      "EXPECTED_SHA": "${{ inputs.expected_sha }}"
    }) and
    ([.jobs.receipt.steps[] | select(.name == "Upload Native Receipt")][0].with == {
      "name": "harbor-native-chainguard-receipt-${{ github.sha }}",
      "path": "${{ runner.temp }}/harbor-native-chainguard-receipt.json",
      "if-no-files-found": "error",
      "retention-days": 30,
      "include-hidden-files": false
    })
  ' >/dev/null
yq -o=json '.' .github/workflows/harbor-native-chainguard-receipt-provenance.yml |
  jq -e '
    [.jobs.verify.steps[] | select(.name == "Check Out Trusted Base")] as $checkout |
    [.jobs.verify.steps[] | select(.name == "Revalidate Open Pull Requests Against Current Main")] as $revalidate |
    .name == "Verify Native Chainguard Receipt Provenance" and
    (.on | keys | sort) == ["push", "workflow_run"] and
    .on.push == {"branches": ["main"]} and
    .on.workflow_run == {"workflows": ["Terragrunt Plan"], "types": ["completed"]} and
    .permissions == {} and
    .concurrency == {"group": "native-chainguard-receipt-provenance", "cancel-in-progress": false} and
    .env == null and
    (.jobs | keys) == ["verify"] and
    .jobs.verify.name == "Native Chainguard Receipt Provenance" and
    .jobs.verify["runs-on"] == "ubuntu-24.04" and
    .jobs.verify["timeout-minutes"] == 20 and
    .jobs.verify.permissions == {"actions": "read", "contents": "read", "pull-requests": "read", "statuses": "write"} and
    .jobs.verify.environment == null and
    .jobs.verify.env == null and
    (.jobs.verify.steps | length) == 2 and
    ($checkout | length) == 1 and
    $checkout[0].uses == "chainguard-actions/actions-checkout@9b08549f11b1cea64a914e482f95fa1413656505" and
    $checkout[0].with == {
      "ref": "main",
      "fetch-depth": 1,
      "persist-credentials": false
    } and
    ($revalidate | length) == 1 and
    $revalidate[0].if == null and
    $revalidate[0].env == {"GH_TOKEN": "${{ github.token }}"} and
    ($revalidate[0].run |
      contains("set -euo pipefail") and
      contains("base_sha=\"$(git rev-parse HEAD)\"") and
      contains("repos/${GITHUB_REPOSITORY}/pulls?state=open&base=main&per_page=100") and
      contains("jq -r '\''.[].head.sha'\''") and
      contains("$GITHUB_EVENT_NAME") and
      contains("verification_base_sha=\"$base_sha\"") and
      contains(".workflow_run.event == \"pull_request\"") and
      contains(".workflow_run.head_sha") and
      contains("grep -Fxq -- \"$event_head\" \"$all_heads_file\"") and
      contains("--base-sha \"$verification_base_sha\" --head-sha \"$head_sha\"") and
      contains("native-receipts-unchanged") and
      contains("--base-sha \"$base_sha\" --head-sha \"$head_sha\"") and
      contains("python3 -I scripts/ci/harbor-native-chainguard-receipt-import.py verify-pull-request") and
      contains("repos/${GITHUB_REPOSITORY}/commits/main") and
      contains("repos/${GITHUB_REPOSITORY}/statuses/${head_sha}"))
  ' >/dev/null
python3 -I scripts/ci/harbor-native-chainguard-provenance-event-test.py
python3 -I scripts/ci/codex-review-gate-test.py
fixture_env=""
if [[ -n "${NIX_BUILD_TOP:-}" && "$PWD" == "$NIX_BUILD_TOP/source" ]]; then
  fixture_env="$(type -P env || true)"
fi
trusted_source_sha256() {
  local source="$1" first_line
  IFS= read -r first_line <"$source" || return 1
  if [[ "$fixture_env" == /nix/store/*-coreutils-*/bin/env && "$first_line" == "#!$fixture_env python3" ]]; then
    # Only the active Nix fixture rewrites this exact interpreter; production bytes stay pinned.
    { printf '%s\n' '#!/usr/bin/env python3'; tail -n +2 "$source"; } | sha256sum | cut -d' ' -f1
  else
    sha256sum "$source" | cut -d' ' -f1
  fi
}
while read -r source expected_hash; do
  [[ "$(trusted_source_sha256 "$source")" == "$expected_hash" ]] || {
    echo "Trusted native receipt provenance source changed; review it and update its exact security hash: $source" >&2
    exit 1
  }
done <<'EOF'
scripts/ci/harbor-native-chainguard-receipt-import.py 3bb5541f181af9d8945ea5be68ecccaf9d7a1a1dc9b432d45a0f52e241af4c3e
scripts/ci/harbor-native-chainguard-receipt.py aa0f770ca2d3ca4184d609581f11fb828d28a1c0e219cedbf744cbb5caad5380
EOF
yq -o=json '.' .github/workflows/terragrunt-apply.yml |
  jq -e '
    [.jobs["terragrunt-apply"].steps[] | select(.name == "Run Live Terragrunt Apply")] as $live_apply |
    (.concurrency == null) and
    (.on | keys) == ["workflow_dispatch"] and
    (.jobs | keys) == ["static-policy", "terragrunt-apply"] and
    (."run-name" | contains("inputs.existing_argocd_only && format(\u0027Existing Argo CD @ {0}\u0027, github.sha) || inputs.argocd_app == \u0027\u0027 && format(\u0027Full apply @ {0}\u0027, github.sha)") and
      contains("Targeted {0} @ {1}") and contains("Backup storage @ {0}") and contains("Retire {0} @ {1}")) and
    .on.workflow_dispatch.inputs.retire_argocd_app == {
      "description": "Optional exact deleted Argo CD Application unit to retire",
      "required": false,
      "type": "string"
    } and
    .on.workflow_dispatch.inputs.repair_argocd_app_state == {
      "description": "Untaint the selected Argo CD Application before reconciling it",
      "required": false,
      "default": false,
      "type": "boolean"
    } and
    .on.workflow_dispatch.inputs.existing_argocd_only == {
      "description": "Reconcile only Argo CD Applications already registered live",
      "required": false,
      "default": false,
      "type": "boolean"
    } and
    .on.workflow_dispatch.inputs.application_backup_storage == {
      "description": "Apply only the application backup storage unit",
      "required": false,
      "default": false,
      "type": "boolean"
    } and
    .jobs["terragrunt-apply"].needs == ["static-policy"] and
    .jobs["terragrunt-apply"].environment == {"name": "homelab-production"} and
    ($live_apply | length) == 1 and
    ([.jobs["terragrunt-apply"].steps[] | select(.name == "Configure Kubernetes Credentials").env] ==
      [null]) and
    $live_apply[0].env == {
      "ARM_CLIENT_ID": "${{ secrets.AZUREAD_CLIENT_ID }}",
      "ARM_USE_OIDC": "true",
      "ARM_USE_CLI": "false",
      "ARM_USE_MSI": "false",
      "ARM_TENANT_ID": "${{ secrets.AZUREAD_TENANT_ID }}"
    } and
    ([.jobs["terragrunt-apply"].steps[] |
      .env.ARM_CLIENT_SECRET // empty] | length) == 0 and
    (.jobs["terragrunt-apply"].env | keys | sort) == [
      "TERRAGRUNT_APPLICATION_BACKUP_STORAGE",
      "TERRAGRUNT_ARGOCD_APP",
      "TERRAGRUNT_EXISTING_ARGOCD_ONLY",
      "TERRAGRUNT_REPAIR_ARGOCD_APP_STATE",
      "TERRAGRUNT_RETIRE_ARGOCD_APP"
    ] and
    (.jobs["terragrunt-apply"].env | tostring | contains("secrets") | not) and
    .jobs["terragrunt-apply"].env.TERRAGRUNT_ARGOCD_APP == "${{ inputs.argocd_app }}" and
    .jobs["terragrunt-apply"].env.TERRAGRUNT_EXISTING_ARGOCD_ONLY == "${{ inputs.existing_argocd_only }}" and
    .jobs["terragrunt-apply"].env.TERRAGRUNT_APPLICATION_BACKUP_STORAGE == "${{ inputs.application_backup_storage }}" and
    .jobs["terragrunt-apply"].env.TERRAGRUNT_RETIRE_ARGOCD_APP == "${{ inputs.retire_argocd_app }}" and
    .jobs["terragrunt-apply"].env.TERRAGRUNT_REPAIR_ARGOCD_APP_STATE == "${{ inputs.repair_argocd_app_state }}" and
    .jobs["terragrunt-apply"].concurrency == {
      "group": "terragrunt-apply-production",
      "cancel-in-progress": false,
      "queue": "max"
    } and
    .jobs["terragrunt-apply"].steps[1] == {
      "name": "Verify Current Main Commit",
      "run": "bash scripts/ci/terragrunt-current-main.sh"
    } and
    ([.jobs["terragrunt-apply"].steps | to_entries[] |
      select(.value | tostring | contains("secrets.")) | .key] | min) > 1 and
    (.jobs["terragrunt-apply"].steps[] | select(.name == "Resolve Last Successful Apply").run |
      contains("--paginate --slurp") and
      contains("branch=main&status=success&per_page=100") and
      contains(".event == \"push\"") and
      contains(".event == \"workflow_dispatch\"") and
      contains(".display_title == \"Full apply @ \\(.head_sha)\"") and
      contains("sort_by(.run_number)") and
      contains("git merge-base --is-ancestor"))
  ' >/dev/null
yq -o=json '.' .github/workflows/entra-oidc-verify.yml |
  jq -e '
    [.jobs.verify.steps[] | select(.name == "Verify Four Entra Units Without Applying")] as $verify |
    (.on | keys) == ["workflow_dispatch"] and
    (.on.workflow_dispatch.inputs | keys) == ["expected_sha"] and
    .name == "Entra OIDC Verify" and
    ."run-name" == "Entra OIDC verification @ ${{ github.sha }}" and
    .permissions == {} and
    (.jobs | keys) == ["authorize", "verify"] and
    .jobs.authorize.if == "github.repository == '\''Stuhlmuller/homelab'\''" and
    .jobs.authorize.environment == {"name": "homelab-production"} and
    .jobs.authorize.permissions == null and
    .jobs.verify.needs == "authorize" and
    .jobs.verify.strategy == {"fail-fast": false, "matrix": {"include": [
      {"identity": "plan", "environment": "homelab-plan"},
      {"identity": "apply", "environment": "homelab-production"}
    ]}} and
    .jobs.verify.environment == {"name": "${{ matrix.environment }}"} and
    .jobs.verify.permissions == {"contents": "read", "id-token": "write"} and
    .jobs.verify.env == null and
    ($verify | length) == 1 and
    $verify[0].env == {
      "ARM_CLIENT_ID": "${{ secrets.AZUREAD_CLIENT_ID }}",
      "ARM_TENANT_ID": "${{ secrets.AZUREAD_TENANT_ID }}",
      "ARM_USE_OIDC": "true", "ARM_USE_CLI": "false", "ARM_USE_MSI": "false",
      "EXPECTED_SHA": "${{ inputs.expected_sha }}", "GH_TOKEN": "${{ github.token }}"
    } and
    ($verify[0].run | contains("python3 -I scripts/ci/entra-oidc-verify.py")) and
    ([.jobs.verify.steps[] | .env.ARM_CLIENT_SECRET // empty] | length) == 0 and
    (.jobs.verify | tostring | contains("OCTELIUM") | not)
  ' >/dev/null
sha256sum --check --status <<<'c283bf8f43c12e6575232996917d105ef5ffe46b3e94fd5137c333aef7b31a30  scripts/ci/protected-octelium-tailnet.sh'
bash -n \
  scripts/ci/octelium-private-kubernetes-apply.sh \
  scripts/octelium-private-kubernetes-credential.sh
[[ "$(sha256sum scripts/ci/octelium-private-kubernetes-apply.sh | cut -d' ' -f1)" == \
  "082a1cf887b755cf24100bf3681b12cccfd2e42a0dda04131f9ca53f5b7f1df9" ]] || {
  echo "Octelium private Kubernetes apply helper changed; review its exact security hash." >&2
  exit 1
}
[[ "$(sha256sum scripts/octelium-private-kubernetes-credential.sh | cut -d' ' -f1)" == \
  "58468339df16124c3df94ee015b1eaf8bf8a9bc8976fc8aebe536f96ba28b66b" ]] || {
  echo "Octelium private Kubernetes credential helper changed; review its exact security hash." >&2
  exit 1
}
bash -n scripts/ci/terragrunt-apply.sh
rg -Fq 'terragrunt run -- untaint -no-color kubernetes_manifest.this' scripts/ci/terragrunt-apply.sh
echo "::endgroup::"

echo "::group::Renovate config"
jq empty renovate.json
echo "::endgroup::"

echo "::group::Private cluster access"
# Native parser/CEL regression runs in the network static gate; keep its exact reviewed policy offline.
private_policy_hash="$(
  yq ea -o=json -I=0 'select(.kind == "Policy" and .metadata.name == "homelab-private-kubernetes-access")' \
    openwiki/examples/octelium/homelab-services.yaml | jq -cS . | sha256sum | cut -d' ' -f1
)"
[[ "$private_policy_hash" == d232749dfe13897937645fa8fe3e47a62e5cb6ee307b1ab42326fcab0ae584ab ]] || {
  echo "Private Kubernetes policy changed; review the native boundary test and update its exact security hash." >&2
  exit 1
}
yq ea -o=json -I=0 '[.]' openwiki/examples/octelium/homelab-services.yaml |
  jq -e '
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-private-kubernetes-access")] as $policies |
    [.[] | select(.kind == "Service" and .metadata.name == "kubernetes-api.homelab")] as $services |
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-private-talos-access")] as $talos_policies |
    [.[] | select(.kind == "Service" and .metadata.name == "talos-api.homelab")] as $talos_services |
    [.[] | select(.kind == "Policy" and .metadata.name == "homelab-platform-talos-ci-access")] as $talos_ci_policies |
    [.[] | select(.kind == "Service" and .metadata.name == "talos-api-ci.homelab")] as $talos_ci_services |
    [.[] | select(.kind == "User" and .metadata.name == "homelab-catalog-ci")] as $catalog_users |
    [.[] | select(.kind == "Credential" and .metadata.name == "homelab-private-kubernetes-ci")] as $catalog_credentials |
    ($policies | length) == 1 and
    ($services | length) == 1 and
    ($services[0].spec.isPublic // false) == false and
    $services[0].spec.mode == "KUBERNETES" and
    $services[0].spec.port == 6443 and
    $services[0].spec.authorization.policies == ["homelab-private-kubernetes-access"] and
    $services[0].spec.config.upstream.url == "https://10.1.0.199:6443" and
    # checkov:skip=CKV_SECRET_6:Public name of an Octelium Secret, not secret data.
    $services[0].spec.config.kubernetes.kubeconfig.fromSecret == "homelab-ci-kubeconfig" and
    ($services[0].spec.config.tls.insecureSkipVerify // false) == false and
    ($talos_policies | length) == 1 and
    $talos_policies[0].spec.rules == [
      {
        "name": "operator-client",
        "effect": "ALLOW",
        "condition": {"all": {"of": [
          {"match": "ctx.user.spec.type == \"HUMAN\""},
          {"match": "ctx.session.status.type == \"CLIENT\""},
          {"match": "ctx.service.metadata.name == \"talos-api.homelab\""},
          {"match": "ctx.service.spec.mode == \"TCP\""},
          {"match": "ctx.user.metadata.name == \"homelab-owner\""}
        ]}}
      }
    ] and
    ($talos_services | length) == 1 and
    $talos_services[0].spec == {
      "displayName": "Homelab Talos API",
      "isPublic": false,
      "isTLS": false,
      "mode": "TCP",
      "port": 50000,
      "authorization": {"policies": ["homelab-private-talos-access"]},
      "config": {"upstream": {"url": "tcp://10.1.0.199:50000"}}
    } and
    ($talos_services[0].spec.config.tls // null) == null and
    ($talos_services[0].spec.config.clientCertificate // null) == null and
    ($talos_ci_policies | length) == 1 and
    $talos_ci_policies[0].spec.rules == [{
      "name": "protected-maintenance-client",
      "effect": "ALLOW",
      "condition": {"all": {"of": [
        {"match": "ctx.user.metadata.name == \"homelab-ci\""},
        {"match": "ctx.user.spec.type == \"WORKLOAD\""},
        {"match": "ctx.session.status.type == \"CLIENT\""},
        {"match": "ctx.service.metadata.name == \"talos-api-ci.homelab\""},
        {"match": "ctx.service.spec.mode == \"TCP\""}
      ]}}
    }] and
    ($talos_ci_services | length) == 1 and
    $talos_ci_services[0].spec == {
      "displayName": "Protected CI Talos API",
      "isPublic": false,
      "isTLS": false,
      "mode": "TCP",
      "port": 50000,
      "authorization": {"policies": ["homelab-platform-talos-ci-access"]},
      "config": {"upstream": {"url": "tcp://10.1.0.199:50000"}}
    } and
    ($talos_ci_services[0].spec.config.tls // null) == null and
    ($talos_ci_services[0].spec.config.clientCertificate // null) == null and
    ($catalog_users | length) == 1 and
    $catalog_users[0].spec == {
      "type": "WORKLOAD",
      "session": {
        "clientDuration": {"minutes": 15},
        "maxPerUser": 2
      }
    } and
    ($catalog_credentials | length) == 0
  ' >/dev/null
yq -o=json '.' openwiki/examples/octelium/homelab-private-kubernetes-ci-credential.yaml |
  jq -e '
    .kind == "Credential" and
    .metadata.name == "homelab-private-kubernetes-ci" and
    .spec == {
      "type": "AUTH_TOKEN",
      "user": "homelab-catalog-ci",
      "expiresAt": "1970-01-01T00:00:00Z",
      "sessionType": "CLIENT",
      "maxAuthentications": 1,
      "autoDelete": true,
      "authorization": {
        "inlinePolicies": [{
          "name": "private-kubernetes-catalog-apply",
          "spec": {
            "rules": [
              {
                "name": "deny-other-core-methods",
                "priority": -4,
                "effect": "DENY",
                "condition": {
                  "not": "ctx.user.metadata.name == \"homelab-catalog-ci\" && ctx.user.spec.type == \"WORKLOAD\" && ctx.session.status.type == \"CLIENT\" && ctx.namespace.metadata.name == \"octelium-api\" && ctx.service.metadata.name == \"default.octelium-api\" && ctx.service.spec.mode == \"GRPC\" && ctx.request.grpc.serviceFullName == \"octelium.api.main.core.v1.MainService\" && ctx.request.grpc.method in [\"ListPolicy\", \"CreatePolicy\", \"UpdatePolicy\", \"ListService\", \"CreateService\", \"UpdateService\"]"
                }
              },
              {
                "name": "required-core-methods",
                "priority": -4,
                "effect": "ALLOW",
                "condition": {
                  "match": "ctx.user.metadata.name == \"homelab-catalog-ci\" && ctx.user.spec.type == \"WORKLOAD\" && ctx.session.status.type == \"CLIENT\" && ctx.namespace.metadata.name == \"octelium-api\" && ctx.service.metadata.name == \"default.octelium-api\" && ctx.service.spec.mode == \"GRPC\" && ctx.request.grpc.serviceFullName == \"octelium.api.main.core.v1.MainService\" && ctx.request.grpc.method in [\"ListPolicy\", \"CreatePolicy\", \"UpdatePolicy\", \"ListService\", \"CreateService\", \"UpdateService\"]"
                }
              }
            ]
          }
        }]
      }
    }
  ' >/dev/null
yq -o=json '.' clusters/homelab/apps/istio/values.yaml |
  jq -e '
    .service.type == "ClusterIP" and
    .service.loadBalancerClass == null and
    (.service.annotations["tailscale.com/hostname"] // null) == null and
    (.service.annotations["homelab.rst.io/pod-security"] // "") != "tailscale-proxy-requires-privileged"
  ' >/dev/null
python3 -I scripts/ci/octelium-ci-kubeconfig-secret-test.py
if rg -Fq 'octeliumctl delete secret' scripts/octelium-ci-kubeconfig-secret.sh; then
  echo "Shared Octelium kubeconfig rotation must not delete the active Secret." >&2
  exit 1
fi
echo "::endgroup::"

echo "::group::Image digest pins"
python3 -I builds/local-path-provisioner/scan-test.py
cert_manager_values="clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"
terragrunt --log-disable --working-dir IaC/homelab/us-west-2/apps/cert-manager/argocd \
  render --json --write=false --no-color \
  | jq -e '
      any(.inputs.manifest.spec.sources[];
        .repoURL == "harbor.stinkyboi.com/mirror/helm" and
        .chart == "cert-manager" and
        .targetRevision == "v1.20.3" and
        .helm.valueFiles == ["$values/clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
      )
    ' >/dev/null
yq -o=json '.' "$cert_manager_values" \
  | jq -e '[
      .image.digest,
      .webhook.image.digest,
      .cainjector.image.digest,
      .acmesolver.image.digest,
      .startupapicheck.image.digest
    ] | all(.[]; type == "string" and test("^sha256:[0-9a-f]{64}$"))' \
    >/dev/null
echo "::endgroup::"

echo "::group::Multica Argo project boundary"
echo "::endgroup::"

echo "::group::OpenClaw Discord plugin"
node scripts/ci/openclaw-github-check.cjs
python3 -I scripts/ci/openclaw-credential-containment-test.py
# homelab-workloads deliberately has no cluster-scoped resource permissions.
kustomize build clusters/homelab/apps/openclaw | yq eval-all -e \
  '[select(.kind == "PersistentVolume" or .kind == "StorageClass")] | length == 0' - >/dev/null
node --experimental-vm-modules scripts/ci/openclaw-subscription-recovery-check.mjs
openclaw_values="clusters/homelab/apps/openclaw/values.yaml"
rg -Fq '"npm:@openclaw/discord@${openclaw_version}"' "$openclaw_values"
rg -Fq -- '--pin --force --accept-capabilities' "$openclaw_values"
rg -Fq 'openclaw plugins enable discord --accept-capabilities' "$openclaw_values"
rg -Fq 'openclaw plugins inspect discord --runtime --json |' "$openclaw_values"
rg -Fq 'plugin.get("origin") == "global"' "$openclaw_values"
rg -Fq 'plugin.get("status") == "loaded"' "$openclaw_values"
rg -Fq 'install.get("source") == "npm"' "$openclaw_values"
rg -Fq 'install.get("spec") == f"@openclaw/discord@{expected_version}"' "$openclaw_values"
rg -Fq 'install.get("version") == expected_version' "$openclaw_values"
rg -Fq 'package.get("version") == expected_version' "$openclaw_values"
rg -Fq 'for delay in 0 5 15 30' "$openclaw_values"
rg -Fq 'verify_discord_plugin installed' "$openclaw_values"
rg -Fq 'verify_discord_plugin loaded' "$openclaw_values"
rg -Fq 'tar --one-file-system' "$openclaw_values"
rg -Fq -- '--exclude=openclaw/npm' "$openclaw_values"
rg -Fq -- '--exclude=openclaw/extensions' "$openclaw_values"
rg -Fq 'verify_backup_dir "$backup_dir"' "$openclaw_values"
rg -Fq 'required_kib=$((state_kib * 2 + 2097152))' "$openclaw_values"
rg -Fq '"maxConcurrent": 4' clusters/homelab/apps/openclaw/assistant/config.json
if [[ "$(rg -Fc 'openclaw plugins install ' "$openclaw_values")" -ne 1 ]] ||
  rg -q 'falling back|current_discord_plugin_spec|clawhub:@openclaw/discord|plugin\.get\("origin"\) == "bundled"' "$openclaw_values"; then
  echo "OpenClaw Discord bootstrap must use only the exact external plugin version" >&2
  exit 1
fi
if ! awk '
  /tar --one-file-system/ && !backup { backup = NR }
  /^[[:space:]]+verify_backup_dir "\$backup_dir"[[:space:]]*$/ && !backup_verified { backup_verified = NR }
  /--pin --force --accept-capabilities/ && !install { install = NR }
  /openclaw config validate/ && !config_validate { config_validate = NR }
  END {
    exit !(backup && backup_verified && install && config_validate &&
      backup < backup_verified && backup_verified < install && install < config_validate)
  }
' "$openclaw_values"; then
  echo "OpenClaw must back up, install Discord, then validate persisted state" >&2
  exit 1
fi
yq -e '
  .controllers.openclaw.initContainers."bootstrap-config".image.tag == "2026.9.5@sha256:ea298b62be8955d3ef750e2004a610dd90c3a30e5f9886e5d654d78a0c573218" and
  .controllers.openclaw.initContainers."bootstrap-config".dependsOn == "01-runtime-storage" and
  .controllers.openclaw.initContainers."00-operator-toolbox" != null and
  .controllers.openclaw.containers.app.image.tag == "2026.9.5@sha256:ea298b62be8955d3ef750e2004a610dd90c3a30e5f9886e5d654d78a0c573218" and
  .controllers.openclaw.containers.proxy.image.tag == "2026.9.5@sha256:ea298b62be8955d3ef750e2004a610dd90c3a30e5f9886e5d654d78a0c573218" and
  .controllers.openclaw.strategy == "Recreate" and
  .controllers.openclaw.pod.nodeSelector."kubernetes.io/hostname" == "zimaboard-1" and
  .persistence."runtime-state".existingClaim == "openclaw-runtime-local" and
  .persistence."runtime-database".existingClaim == "openclaw-runtime-state-local" and
  .persistence."runtime-agent".existingClaim == "openclaw-runtime-agent-local" and
  ([.persistence."runtime-database".advancedMounts.openclaw[][] | has("subPath")] | any == false) and
  ([.persistence."runtime-agent".advancedMounts.openclaw[][] | has("subPath")] | any == false) and
  .persistence."codex-runtime" == null and
  .controllers.openclaw.initContainers."01-runtime-storage".dependsOn == "00-operator-toolbox" and
  .controllers.openclaw.initContainers."01-runtime-storage".securityContext.runAsNonRoot == true and
  .controllers.openclaw.containers.app.probes.liveness.spec.failureThreshold == 36 and
  .controllers.openclaw.containers.app.probes.liveness.spec.periodSeconds == 10 and
  .controllers.openclaw.containers.app.probes.liveness.spec.timeoutSeconds == 3 and
  .controllers.openclaw.initContainers."bootstrap-config".env.OPENCLAW_SUPERVISOR_MODE == "external" and
  .controllers.openclaw.initContainers."bootstrap-config".env.OPENCLAW_SERVICE_REPAIR_POLICY == "external" and
  .controllers.openclaw.initContainers."bootstrap-config".env.OPENCLAW_NO_AUTO_UPDATE == "1" and
  .controllers.openclaw.containers.app.env.OPENCLAW_SUPERVISOR_MODE == "external" and
  .controllers.openclaw.containers.app.env.OPENCLAW_NO_AUTO_UPDATE == "1" and
  .controllers.openclaw.initContainers."bootstrap-config".env.LITELLM_TOKEN.valueFrom.secretKeyRef.name == "openclaw-secrets" and
  .controllers.openclaw.initContainers."bootstrap-config".env.LITELLM_TOKEN.valueFrom.secretKeyRef.key == "LITELLM_TOKEN" and
  .controllers.openclaw.initContainers."bootstrap-config".env.GRAFANA_USERNAME == null and
  .controllers.openclaw.initContainers."bootstrap-config".env.GRAFANA_PASSWORD == null and
  .controllers.openclaw.initContainers."bootstrap-config".env.GITHUB_APP_ID == null and
  .controllers.openclaw.initContainers."bootstrap-config".env.GITHUB_APP_INSTALLATION_ID == null and
  .controllers.openclaw.containers.app.env.GRAFANA_ALERT_HOOK_TOKEN == null and
  .persistence.config.advancedMounts.openclaw.proxy == null and
  .persistence."github-app-private-key".advancedMounts.openclaw."bootstrap-config" == null
' "$openclaw_values" >/dev/null
rg -Fq 'LITELLM_TOKEN must be provided by openclaw-secrets' "$openclaw_values"
rg -Fq '/data/openclaw/tmp/openclaw-1000/litellm-token.tmp' "$openclaw_values"
echo "::endgroup::"

echo "::group::Credential rotation script"
bash -n scripts/rotate-external-secrets-aws-key.sh
python3 -I scripts/ci/external-secrets-aws-key-rotation-test.py
rg -Fq 'set +x' scripts/rotate-external-secrets-aws-key.sh
rg -Fq -- '--cli-input-json "file://$1"' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'KUBECONFIG must be unset' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'f83fb4e86c60ea695e6d7d951d5bfef2ea52a33c87707e5f6e540050d9aa8bce' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'actual_kubernetes_insecure_skip_tls_verify' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'json_excludes_new_credentials' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'ambient_aws_variables' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'live-secret-before.json' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'probe_controller_key "$old_key_id" "$old_secret_access_key" old-key' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'probe_controller_key "$new_access_key_id" "$new_secret_access_key" new-key' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'DenyTemporarySessionCredentials' scripts/rotate-external-secrets-aws-key.sh
rg -Fq '"Bool": {"aws:ViaAWSService": "false"}' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'probe_temporary_session_denied' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'duration-seconds 900' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'new-parameters.json' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'cleanup_uncertain_created_key' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'delete_access_key_safely' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'acquire_rotation_lock' scripts/rotate-external-secrets-aws-key.sh
rg -Fq 'release_rotation_lock' scripts/rotate-external-secrets-aws-key.sh
echo "::endgroup::"
)
