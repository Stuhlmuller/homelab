---
type: runbook
title: "OpenClaw Enterprise reconciler"
description: "OpenClaw Enterprise reconciler in the homelab."
tags: [homelab, operations]
---

# OpenClaw Enterprise reconciler

The journal operator checks and reconciles the Enterprise installation.
The [image build](../../builds/openclaw-enterprise/build-operator.sh) packages
the reconciler for the [Kubernetes Job](../../clusters/homelab/apps/openclaw-enterprise-operator/).
Run the [image and source fixtures](../../scripts/ci/openclaw-enterprise-operator-image-test.py)
from the repository root with `python3 -I`.
