#!/usr/bin/env bash
set -euo pipefail

[[ $# -eq 0 || ( $# -eq 1 && $1 == --source-only ) ]]
stack=IaC/homelab/us-west-2/apps/harbor/stack.hcl
harbor_values_ref="\$values/clusters/homelab/apps/harbor"
base_values="[\"$harbor_values_ref/values.yaml\"]"
fenced_values="[\"$harbor_values_ref/values.yaml\", \"$harbor_values_ref/maintenance-fence.values.yaml\"]"
active_values="$(sed -nE 's/^[[:space:]]*valueFiles[[:space:]]*=[[:space:]]*(.*)$/\1/p' "$stack")"
active_components="$(sed -nE 's/^[[:space:]]*components[[:space:]]*=[[:space:]]*(.*)$/\1/p' "$stack")"
if ! { [[ "$active_values" == "$base_values" && -z "$active_components" ]] ||
  [[ "$active_values" == "$fenced_values" && "$active_components" == '["maintenance-fence"]' ]]; }; then
  echo 'Harbor maintenance must select the fenced Helm values and Kustomize component together.' >&2
  exit 1
fi
[[ "${1:-}" != --source-only ]] || exit 0

rendered_dir="$(mktemp -d)"
trap 'rm -rf -- "$rendered_dir"' EXIT
helm pull harbor --repo https://helm.goharbor.io --version 1.19.2 --destination "$rendered_dir"
for render in first second; do
  helm template harbor "$rendered_dir/harbor-1.19.2.tgz" --namespace harbor \
    --values clusters/homelab/apps/harbor/values.yaml >"$rendered_dir/${render}.yaml"
done
cmp "$rendered_dir/first.yaml" "$rendered_dir/second.yaml"
{
  kubectl kustomize clusters/homelab/apps/external-secrets |
    yq ea 'select(.kind == "ExternalSecret" and .metadata.namespace == "harbor" and .metadata.name == "harbor-proxy-ghcr-pull")'
  printf '\n---\n'
  cat clusters/homelab/apps/harbor/signing-job.yaml
} >"$rendered_dir/signing.yaml"
{
  kubectl kustomize clusters/homelab/apps/harbor
  printf '\n---\n'
  cat "$rendered_dir/signing.yaml"
} >"$rendered_dir/resources.yaml"
conftest test --policy policy "$rendered_dir/first.yaml" "$rendered_dir/resources.yaml"
yq ea -o=json -I=0 '[.]' "$rendered_dir/first.yaml" "$rendered_dir/resources.yaml" |
  python3 -I scripts/ci/harbor-render-check.py

helm template harbor "$rendered_dir/harbor-1.19.2.tgz" --namespace harbor \
  --values clusters/homelab/apps/harbor/values.yaml \
  --values clusters/homelab/apps/harbor/maintenance-fence.values.yaml >"$rendered_dir/fenced-chart.yaml"
fenced_app="$rendered_dir/clusters/homelab/apps/harbor"
mkdir -p "$(dirname "$fenced_app")" "$rendered_dir/clusters/homelab/components" "$rendered_dir/projects"
cp -R clusters/homelab/apps/harbor "$fenced_app"
cp -R clusters/homelab/components/exclusive-batch "$rendered_dir/clusters/homelab/components/"
cp -R projects/harbor-vulnerability-exporter "$rendered_dir/projects/"
yq -i '.components += ["maintenance-fence"]' "$fenced_app/kustomization.yaml"
{
  kubectl kustomize "$fenced_app"
  printf '\n---\n'
  cat "$rendered_dir/signing.yaml"
} >"$rendered_dir/fenced-resources.yaml"
conftest test --policy policy "$rendered_dir/fenced-chart.yaml" "$rendered_dir/fenced-resources.yaml"
yq ea -o=json -I=0 '[.]' "$rendered_dir/fenced-chart.yaml" "$rendered_dir/fenced-resources.yaml" |
  python3 -I scripts/ci/harbor-render-check.py --maintenance-fence
