#!/usr/bin/env bash
set -euo pipefail

values=clusters/homelab/apps/langfuse/values.yaml
# Keep the global fallback aligned with both roles, including a forward fence.
yq -o=json '.langfuse.langfuse | [.replicas, .web.replicas, .worker.replicas]' "$values" |
  jq -e 'unique | length == 1' >/dev/null
# Test the reviewed OCI package. Hosted static checks have no LAN access.
# Use an isolated anonymous Helm config and verify the bytes before rendering.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp -R clusters/homelab/apps/langfuse/identity-chart "$work/chart"
mkdir "$work/chart/charts" "$work/docker"
version="$(yq -er '.dependencies[0].version' "$work/chart/Chart.yaml")"
catalog=scripts/config/harbor-helm-charts.json
digest="$(jq -er --arg v "$version" '.charts[] | select(.chart=="langfuse" and .version==$v) | .sha256' "$catalog")"
repository=harbor.stinkyboi.com/mirror/helm
if [[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]; then
  repository=ghcr.io/langfuse/langfuse-k8s/charts
fi
DOCKER_CONFIG="$work/docker" helm pull "oci://$repository/langfuse" --version "$version" \
  --registry-config "$work/docker/config.json" --destination "$work/chart/charts"
printf '%s  %s\n' "$digest" "$work/chart/charts/langfuse-$version.tgz" | sha256sum -c - >/dev/null
helm template langfuse "$work/chart" --namespace langfuse --values "$values" |
  yq ea -o=json -I=0 '[.]' - |
  jq -e --argjson web "$(yq '.langfuse.langfuse.web.replicas' "$values")" \
    --argjson worker "$(yq '.langfuse.langfuse.worker.replicas' "$values")" '
    ([.[] | select(.kind == "ServiceAccount") | [.metadata.name, .automountServiceAccountToken]]
      == [["langfuse", false]]) and
    ([.[] | select(.kind == "Deployment") |
      [.metadata.name, .spec.template.spec.serviceAccountName, .spec.template.spec.automountServiceAccountToken]] |
      sort == [["langfuse-web", "langfuse", false], ["langfuse-worker", "langfuse-worker", false]]) and
    ([.[] | select(.kind == "Deployment" and
      (.metadata.name == "langfuse-web" or .metadata.name == "langfuse-worker"))] |
    length == 2 and
    all(.[]; .spec.replicas == (if .metadata.name == "langfuse-web" then $web else $worker end)) and
    ([.[] | select(.metadata.name == "langfuse-web" and .spec.strategy == null)] | length == 1) and
    ([.[] | select(.metadata.name == "langfuse-web")
      | .spec.template.spec.containers[] | select(.name == "langfuse-web")] |
    length == 1 and (.[0] |
      .resources.requests.cpu == "250m" and
      .resources.requests.memory == "1280Mi" and
      .resources.limits.cpu == "1" and
      .resources.limits.memory == "2Gi" and
      .livenessProbe.initialDelaySeconds >= 600 and
      .livenessProbe.httpGet.path == "/api/public/health" and
      .livenessProbe.periodSeconds == 10 and
      .livenessProbe.failureThreshold == 3 and
      .readinessProbe.httpGet.path == "/api/public/ready" and
      .readinessProbe.initialDelaySeconds == 20)) and
    ([.[] | select(.metadata.name == "langfuse-web")
      | .spec.template.spec
      | select((.nodeSelector // {}) == {} and .nodeName == null and
          .affinity.nodeAffinity == {
            "requiredDuringSchedulingIgnoredDuringExecution": {
              "nodeSelectorTerms": [{"matchExpressions": [{
                "key": "kubernetes.io/hostname", "operator": "NotIn", "values": ["zimaboard-2"]
              }]}]
            },
            "preferredDuringSchedulingIgnoredDuringExecution": [{
              "weight": 100, "preference": {"matchExpressions": [{
                "key": "kubernetes.io/hostname", "operator": "In", "values": ["zimaboard-0", "zimaboard-1"]
              }]}
            }]
          })] | length == 1) and
    ([.[] | select(.metadata.name == "langfuse-worker")
      | .spec.template.spec.containers[] | select(.name == "langfuse-worker")] |
    length == 1 and (.[0] |
      .livenessProbe.initialDelaySeconds >= 180 and
      .livenessProbe.httpGet.path == "/api/health")) and
    ([.[] | select(.metadata.name == "langfuse-worker")
      | .spec.template.spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms[]?.matchExpressions[]?
      | select(.key == "kubernetes.io/hostname" and .operator == "NotIn" and
          .values == ["zimaboard-2"])] | length == 1)
    )
  ' >/dev/null
echo "Langfuse: rendered replicas, web resources and placement, worker placement, and startup allowances verified"

# Keep the recovery copy managed without redeploying its one-shot writer.
kubectl kustomize clusters/homelab/apps/langfuse |
  yq ea -o=json -I=0 '[.]' - |
  jq -e '
    [.[] | select(.kind == "Job" and
      (.metadata.name | startswith("langfuse-empty-schema-recovery")))] as $jobs |
    [.[] | select(.kind == "ConfigMap" and
      (.metadata.name | startswith("langfuse-empty-schema-recovery")))] as $code |
    [.[] | select(.kind == "PersistentVolumeClaim" and .metadata.name == "langfuse-migration-recovery")] as $claims |
    ($jobs | length == 0) and ($code | length == 0) and ($claims | length == 1) and
    ($claims[0] | .metadata.namespace == "langfuse" and
      .spec.storageClassName == "nfs-default" and
      .spec.accessModes == ["ReadWriteOnce"] and
      .spec.resources.requests.storage == "1Gi" and
      .metadata.annotations["argocd.argoproj.io/sync-options"] == "Prune=false,Delete=false")
  ' >/dev/null
echo "Langfuse: recovery volume retained and one-shot Job/ConfigMap absent"
