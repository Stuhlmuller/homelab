# Homelab

**One Acer, three ZimaBoards, and a NAS walk into a Kubernetes cluster.**

This is my Talos Linux homelab and a field guide for building your own.
The lab doubles as a place to self-host, try out infrastructure ideas,
and practice getting services back online when things break.

[![Latest homelab commit][last-commit]][history]
[![Monthly homelab commit activity][commit-activity]][activity]

## Meet the hardware

| Node | Hardware | Role | Logical CPUs | RAM visible to Kubernetes |
| --- | --- | --- | ---: | ---: |
| `acer` | Acer PC | Talos control plane | 8 | 15.5 GiB |
| `zimaboard-0` | ZimaBoard | Talos worker | 4 | 7.6 GiB |
| `zimaboard-1` | ZimaBoard | Talos worker | 4 | 7.6 GiB |
| `zimaboard-2` | ZimaBoard | Talos worker | 2 | 1.8 GiB |

**Storage sidekick.** A QNAP TS-451+ serves Kubernetes persistent volumes
over NFS. Its storage pool uses four 2 TB disks in RAID 5.
See the [storage guide](openwiki/guides/storage-nfs.md).

## Lab notebook

Green squares mark GitHub contributions by [@rstuhlmuller][profile]
across repositories. For homelab-specific changes, see the repository's
[commit activity chart][activity] and [contributor graphs][contributors].

[![GitHub contribution heatmap for rstuhlmuller][heatmap]][profile]

## How it works

- **Infrastructure as code.** Terragrunt orchestrates OpenTofu modules for
  infrastructure, cluster bootstrap, and Argo CD application registration.
- **GitOps.** Argo CD reconciles Kubernetes workloads from Helm charts,
  Kustomize overlays, and committed manifests.
- **Operations.** Manual bootstrap, local Terragrunt deployments, and operator
  maintenance are supported. Keep lasting configuration in `main` through
  pull requests. CI/CD validates changes and helps keep the lab aligned with
  `main`. See the [CI/CD guide](openwiki/guides/ci-cd.md).

## Engineering notes from the media services

- **Can the NAS transcode in real time?** A Roku rejected HEVC Main 10.
  In that session, the NAS could
  transcode only 0.39–0.57 seconds of video per second. The
  [playback policy](openwiki/guides/arr-playback-policy.md) explains why
  codec support matters even when a file fits the bandwidth budget.
- **Can we trust a restore?** A Seerr snapshot passed integrity checks but
  lacked recent changes. The [restore rehearsal](openwiki/runbooks/seerr.md#isolated-restore-and-storage-decision)
  compared records and settings, then interrupted a write on a disposable copy.
- **Which dependency failed?** The [Deluge exporter](openwiki/runbooks/deluge-metrics-project.md)
  checks the daemon and VPN separately so an operator can distinguish a
  failed query from an empty queue.

## Agents in the lab

I use Codex to work on the lab. [OpenWiki](openwiki/quickstart.md) helps it
find the relevant source and runbooks, and repository skills give it
repeatable workflows for jobs like adding an app or repairing a PR.

For larger changes, Spec Kit turns an idea into a spec, plan, and task list.
Agents work in isolated Git worktrees, run focused checks, and follow signed
PRs through protected merge. When a change rolls out, they verify the deployed
revision and exercise the service. See the
[agent workflows](openwiki/operations/agent-workflows.md).

## Get started

- **Set up a cluster** with the [Talos onboarding guide](openwiki/guides/homelab-onboarding.md) and
  [Argo CD bootstrap guide](openwiki/guides/argocd-bootstrap.md).
- **Add a workload** with the [application onboarding guide](openwiki/guides/argocd-app-onboarding.md).
- **Explore the architecture or find a runbook** through the
  [OpenWiki quickstart](openwiki/quickstart.md).

> [!IMPORTANT]
> Adapt networking, identity, DNS, and storage settings to your environment
> before applying the configuration. This repository is public. Commit only
> safe secret references and placeholders. Keep credentials and private key
> material out of Git.

## Validate changes

Use the [validation runbook](openwiki/guides/validation-runbook.md) to pick focused checks
for your change and find the relevant plan, render, or rollout verification.

[last-commit]: https://img.shields.io/github/last-commit/Stuhlmuller/homelab?style=flat-square
[commit-activity]: https://img.shields.io/github/commit-activity/m/Stuhlmuller/homelab?style=flat-square
[history]: https://github.com/Stuhlmuller/homelab/commits/main/
[activity]: https://github.com/Stuhlmuller/homelab/graphs/commit-activity
[contributors]: https://github.com/Stuhlmuller/homelab/graphs/contributors
[heatmap]: https://ghchart.rshah.org/22a06b/rstuhlmuller
[profile]: https://github.com/rstuhlmuller#contribution-graph
