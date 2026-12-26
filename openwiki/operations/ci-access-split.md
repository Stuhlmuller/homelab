---
type: runbook
title: CI access split
description: Ownership and recovery for privileged cluster delivery.
tags: [homelab, ci, gitops]
---

# CI access split

Public CI keeps Policy Bot, Terragrunt Plan, repository validation and
Lint. The plan and apply filters exclude the Argo CD bootstrap unit.
That unit reads Helm release Secrets and can change shared controllers.
It retains its existing Terragrunt directory, backend and locks.

Use the [operator's direct Kubernetes endpoint][operator] and existing
infrastructure credentials to plan the bootstrap unit from the reviewed
public revision. Verify that the plan retains the existing Helm release
and Application registration. Use the operator-only path for the
corresponding locked apply after rollout authorization.

[operator]: ../guides/homelab-onboarding.md#operator-kubernetes-access

## Recovery verification

The companion private workflow checks the direct Kubernetes API from a
dedicated operator runner. It asserts the endpoint, rejects the public
plan and apply identities, and checks the ability to recover their RBAC
binding using server-side dry run. The workflow reads no Secret values.

Record the private GitHub run and commit, and keep the current permissions
through verification. Narrow public Kubernetes and AWS permissions only
after an authorized recovery run and a successful public workflow test.
Before credentials are enrolled, verify denial for reads of private
Secrets and logs, exec, controller writes, permission grants and private
AWS secret or key access. AppProject scope controls Argo CD authorization
inside the controller.
