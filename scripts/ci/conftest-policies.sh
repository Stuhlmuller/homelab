#!/usr/bin/env bash
set -euo pipefail

echo "::group::Conftest policies"
conftest verify --policy policy --output github

workflow_files=()
while IFS= read -r yaml_file; do
  workflow_files+=("$yaml_file")
done < <(
  find .github \
    \( -name '*.yaml' -o -name '*.yml' \) \
    -not -path './.terragrunt-cache/*' \
    -print 2>/dev/null | sort
)

if ((${#workflow_files[@]} > 0)); then
  conftest test --policy policy --output github "${workflow_files[@]}"
fi

rendered_dir="$(mktemp -d)"
trap 'rm -rf "$rendered_dir"' EXIT
rendered_files=()
kagent_graph="$rendered_dir/kagent"
immich_graph="$rendered_dir/immich-valkey"
mkdir "$kagent_graph" "$immich_graph"

while IFS= read -r overlay; do
  rendered_file="${rendered_dir}/${overlay//[\/.]/_}.yaml"
  echo "rendering ${overlay} for policy evaluation"
  kubectl kustomize "$overlay" >"$rendered_file"
  rendered_files+=("$rendered_file")
  # Reuse exactly the manifests evaluated by Conftest in each Checkov graph.
  case "$overlay" in
    clusters/homelab/apps/kagent/backup|clusters/homelab/apps/kagent/qnap-writer)
      cp "$rendered_file" "$kagent_graph/${overlay##*/}.yaml" ;;
    clusters/homelab/apps/immich/valkey-backup)
      cp "$rendered_file" "$immich_graph/component.yaml" ;;
  esac
done < <(
  find clusters/homelab/argocd clusters/homelab/apps clusters/homelab/platform \
    -name kustomization.yaml -print | sed 's|/kustomization\.yaml$||' | sort
)

# This local Helm chart no longer has a Kustomize overlay. Exercise both
# sides of the first digest write-back with a synthetic, never-pulled hash.
printf -v fixture_digest '%064d' 0
canary=clusters/homelab/apps/argocd-image-updater/canary
helm template image-updater-canary "$canary" --namespace automation >"$rendered_dir/curl-bootstrap.yaml"
helm template image-updater-canary "$canary" --namespace automation \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:latest@sha256:$fixture_digest" \
  >"$rendered_dir/curl-deployment.yaml"
rendered_files+=("$rendered_dir/curl-bootstrap.yaml" "$rendered_dir/curl-deployment.yaml")

# The Kagent database chart shares one runtime image. Scan a fully rendered
# suspended backup and zero-replica writer with a synthetic digest in addition to raw source checks.
kagent_chart=clusters/homelab/apps/kagent/database-chart
kagent_fixture="$rendered_dir/kagent-database.yaml"
helm template kagent-database "$kagent_chart" --namespace kagent \
  --set backup.enabled=true --set writer.enabled=true \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18-bookworm@sha256:$fixture_digest" \
  >"$kagent_fixture"
test -s "$kagent_fixture"
# Evaluate the workload and its selected policies in the same Checkov graph.
cp "$kagent_fixture" "$kagent_graph/database.yaml"
for component in backup qnap-writer; do
  test -s "$kagent_graph/$component.yaml"
done
checkov --config-file .checkov.yaml --framework kubernetes --directory "$kagent_graph"
rendered_files+=("$kagent_fixture")

# Exercise the dormant queue backup with its own identity and selected policies.
test -s "$immich_graph/component.yaml"
helm template immich-valkey clusters/homelab/apps/immich/valkey-chart --namespace immich \
  --set backup.enabled=true \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey:9@sha256:$fixture_digest" \
  >"$immich_graph/backup.yaml"
test -s "$immich_graph/backup.yaml"
checkov --config-file .checkov.yaml --framework kubernetes --directory "$immich_graph"
rendered_files+=("$immich_graph/backup.yaml")

homepage=clusters/homelab/apps/homepage
helm template compass "$homepage" --namespace monitoring >"$rendered_dir/compass-bootstrap.yaml"
helm template compass "$homepage" --namespace monitoring \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage:latest@sha256:$fixture_digest" \
  >"$rendered_dir/compass-deployment.yaml"
rendered_files+=("$rendered_dir/compass-bootstrap.yaml" "$rendered_dir/compass-deployment.yaml")

public_tunnel=clusters/homelab/apps/public-tunnel
helm template public-tunnel "$public_tunnel" --namespace public-tunnel >"$rendered_dir/public-tunnel-bootstrap.yaml"
helm template public-tunnel "$public_tunnel" --namespace public-tunnel \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-dockerhub/cloudflare/cloudflared:latest@sha256:$fixture_digest" \
  >"$rendered_dir/public-tunnel-deployment.yaml"
# The raw chart scan omits the generated Deployment. Check its seeded render.
checkov --config-file .checkov.yaml --framework kubernetes --file "$rendered_dir/public-tunnel-deployment.yaml"
rendered_files+=("$rendered_dir/public-tunnel-bootstrap.yaml" "$rendered_dir/public-tunnel-deployment.yaml")

policy_bot=clusters/homelab/apps/policy-bot
helm template policy-bot "$policy_bot" --namespace automation >"$rendered_dir/policy-bot-bootstrap.yaml"
helm template policy-bot "$policy_bot" --namespace automation \
  --set-string "image.ref=harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot:latest@sha256:$fixture_digest" \
  >"$rendered_dir/policy-bot-deployment.yaml"
checkov --config-file .checkov.yaml --framework kubernetes --file "$rendered_dir/policy-bot-deployment.yaml"
rendered_files+=("$rendered_dir/policy-bot-bootstrap.yaml" "$rendered_dir/policy-bot-deployment.yaml")

helm template tailscale-proxyclasses clusters/homelab/apps/tailscale/proxyclasses \
  --namespace tailscale --values clusters/homelab/apps/tailscale/values.yaml \
  >"$rendered_dir/tailscale-proxyclasses.yaml"
rendered_files+=("$rendered_dir/tailscale-proxyclasses.yaml")

if ((${#rendered_files[@]} > 0)); then
  conftest test --policy policy --output github "${rendered_files[@]}"
fi
echo "::endgroup::"
