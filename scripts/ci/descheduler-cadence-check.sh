#!/usr/bin/env bash
set -euo pipefail

# The previous values revision must also render a suspended CronJob while the
# Application is staged. Keep this historical fixture usable in shallow checkouts.
python3 -I scripts/ci/descheduler-release-check.py --cadence <<'YAML'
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
