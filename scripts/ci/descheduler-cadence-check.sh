#!/usr/bin/env bash
set -euo pipefail

# Keep this render tied to the declared chart and values contract. A chart bump
# must update the fixture together with the owning stack.
activate_suspend=$(python3 - <<'PYTHON'
from pathlib import Path
import re

source = " ".join(Path("IaC/homelab/us-west-2/apps/descheduler/stack.hcl").read_text().split())
expected = ' '.join('''
{
  repoURL = "https://kubernetes-sigs.github.io/descheduler"
  chart = "descheduler"
  path = "."
  targetRevision = "0.33.0"
  helm = {
    releaseName = "descheduler"
    valueFiles = ["$values/clusters/homelab/apps/descheduler/values.yaml"]
    parameters = [ { name = "kind" value = "CronJob" }, { name = "suspend" value = "SUSPEND" } ]
  }
}
'''.split())
mode, = [value for value in ("true", "false") if source.count(expected.replace("SUSPEND", value)) == 1]
assert re.search(r'targetRevision = "main" ref = "values"', source)
print(mode)
PYTHON
)

values=clusters/homelab/apps/descheduler/values.yaml
yq -o=json '.' "$values" |
  jq -e '.kind == "CronJob" and .suspend == true and .schedule == "*/30 * * * *" and .startingDeadlineSeconds == 120' >/dev/null

# Exercise the Argo chart parameters against both values revisions. Deployment
# mode ignores the CronJob settings, so validate the rendered workload kind.
rendered="$(mktemp)"
trap 'rm -f "$rendered"' EXIT

render_stage() {
  local suspend="$2"
  helm template descheduler descheduler --repo https://kubernetes-sigs.github.io/descheduler \
    --version 0.33.0 --namespace kube-system --values "$1" --set kind=CronJob --set "suspend=$suspend" |
    yq ea -o=json -I=0 '[.]' - >"$rendered"
  jq -e --argjson suspend "$suspend" --arg schedule "${3:-}" '
    ([.[] | select(.kind == "Deployment" or .kind == "DaemonSet" or .kind == "StatefulSet" or .kind == "Job")] | length == 0) and
    ([.[] | select(.kind == "CronJob")] |
      length == 1 and
      .[0].metadata.name == "descheduler" and
      .[0].spec.concurrencyPolicy == "Forbid" and
      (.[0].spec.suspend // false) == $suspend and
      ($schedule == "" or (.[0].spec.schedule == $schedule and .[0].spec.startingDeadlineSeconds == 120)))
  ' "$rendered" >/dev/null
}

render_stage "$values" true "*/30 * * * *"
render_stage "$values" "$activate_suspend" "*/30 * * * *"
python3 -I scripts/ci/descheduler-policy-check.py "$rendered"

# Before the repaired values arrive on main, the previously deployed values
# must also render one suspended CronJob under the same overrides.
# Keep the exact values from 934770124f6e3b3c1b0857ce8e510e0ea7a1e894 here so shallow
# deployment checkouts can exercise the transition without fetching history.
render_stage - true <<'YAML'
kind: Deployment
image:
  repository: harbor.stinkyboi.com/mirror/registry.k8s.io/descheduler/descheduler
  tag: v0.33.0@sha256:de38c88dcb1e7d822c4bd320551cc55e541c160c6ba380d99772949b0c967ab0
deschedulerPolicy:
  profiles:
    - name: conservative
      pluginConfig:
        - name: DefaultEvictor
          args:
            evictSystemCriticalPods: false
            ignorePvcPods: true
            minReplicas: 2
      plugins:
        balance:
          enabled:
            - LowNodeUtilization
        deschedule:
          enabled:
            - RemovePodsViolatingInterPodAntiAffinity
deschedulingInterval: 30m
YAML
echo "Descheduler: chart overrides and suspended fallback render the expected CronJobs"
