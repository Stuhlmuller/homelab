---
type: operation
title: "Deluge CPU Audit \u2014 2026-09-05"
description: "Historical Gluetun CPU throttling, Deluge capacity evidence, and profiling gates required before changing the VPN CPU limit."
tags: ["homelab", "navigation"]
sources:
  - id: openwiki-source-efd15335758af38c6e6af9ab
    resource: repo://clusters/homelab/apps/deluge/daemon-status.py
  - id: openwiki-source-653e94c230cb8a02b742f512
    resource: repo://clusters/homelab/apps/deluge/values.yaml
generated: { by: "codex", at: "2026-10-09T05:26:38.825Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-10T18:57:48.826Z
---

# Deluge CPU Audit — 2026-09-05

September status: diagnostic code prepared with profiling disabled; activation and capture
remain unverified. The September observations are historical; current high CPU
has not been revalidated. Diagnosis is required before changing the VPN CPU cap.

Source: `clusters/homelab/apps/deluge/values.yaml`, read-only Kubernetes and
Prometheus inspection on September 5 Pacific / September 6 UTC.

## October 8 Daemon Health Failure

Read-only inspection on October 8 Pacific / October 9 UTC found Deluge `3/4`
Ready with no serving Service endpoint. Gluetun was healthy and local Web
returned HTTP 200, but the console-based daemon health check failed. The old
pod had 106 Gluetun and four app restarts. An operator-triggered Argo restart
at 05:21:48 UTC produced a fresh pod with the same failed startup check.

The daemon loaded all 43 torrents. Direct authenticated RPC reported zero
error-state entries: client imports took 5.785 seconds, connection 2.422
seconds, daemon info 0.004 seconds and torrent states 0.194 seconds. A separate
session-status call took 0.003 seconds. The console took 22.723 seconds in the
metrics sidecar (above its 20-second deadline) and exceeded 40 seconds in the
600m app container. Calling the console's Python entry point directly also
exceeded 35 seconds. Worker CPU was 86–95% in snapshots; the app was throttled.
These checks establish a health-client false negative, not a damaged catalog.
The wider worker pressure and earlier restarts remain separate findings.

The [daemon-status helper](../../clusters/homelab/apps/deluge/daemon-status.py)
uses the installed Deluge client to authenticate with the mounted local
credential and request only torrent states. Startup, liveness and cached
metrics share it; callers retain their 25/20-second deadlines, recovery
windows and fail-closed behavior. A live stdin execution returned 43 torrents
and zero errors before deployment. This evidence does not establish that the
new GitOps revision is deployed. Verify readiness, metrics, the Service path
and original user access after merge. Browser sign-in was skipped at the
operator's request.

VPN startup also selected IPv6 endpoints that repeatedly failed DNS health
checks before an IPv4 endpoint succeeded. The pinned Gluetun version treats
[any non-loopback IPv6 route as IPv6 support](https://github.com/qdm12/gluetun/blob/v3.41.3/internal/netlink/ipv6.go),
then allows IPv6 server selection. Stripping the client's IPv6 address does
not restrict remote endpoint selection. Preserve this as an open VPN finding:
evaluate a supported endpoint-family fix or a reviewed IPv4 endpoint pin with
its loss of automatic server rotation documented. No VPN, CPU-cap or storage
change is part of the health repair.

## Finding

During the September 5-6 observation window, Gluetun's 300m CPU limit was
continuously binding. This is more than a high
throttled-period percentage, but a higher limit is not yet a proven throughput
fix. The CPU shift followed a container restart without corresponding traffic
growth.

| Window | Mean CPU | 95th percentile CPU |
| --- | ---: | ---: |
| 1 hour | 300m | 300m |
| 6 hours | 299m | 300m |
| 24 hours | 299m | 300m |
| 7 days | 96m | 300m |

The sidecar restarted at `2026-09-04T07:56:48Z`; the first hourly sample above
285m was at `2026-09-04T08:15:21Z`. Every hourly sample in the latest daily window,
ending `2026-09-06T02:15:21Z`, exceeded that threshold. The earlier 24-hour window
offset by 48 hours averaged about 25m. Combined tunnel receive/transmit traffic
averaged 55.2 kB/s in the latest daily window versus 56.6 kB/s in the preceding
window; the current combined rate was about 89 packets/s. Startup logs confirm
kernel WireGuard. These observations
support investigating a process CPU regression; they do not identify its cause.
The retained logs showed no VPN restart loop or error burst.

The throttled-period ratio was approximately 100% over the latest daily window.
Throttled-seconds metrics are not collected, so lost CPU time cannot be inferred
from that ratio. Gluetun is a restartable init container: inspect
`initContainerStatuses` and `kube_pod_init_container_status_restarts_total`, not
only regular container restart metrics.

## Capacity and Health

`zimaboard-0` had 3,950m allocatable CPU and 3,395m requested, leaving 555m
unreserved. A node usage snapshot was about 1,668m. Regular and restartable-init
workload CPU averaged 1.17 cores over 24 hours, with a 1.19-core 95th percentile;
these container totals exclude host overhead. Sustained host CPU/idle metrics
were unavailable, so the snapshot does not establish durable node or N-1
headroom. The existing capacity work remains under #785.

Deluge RPC stayed healthy through the daily window. VPN health was approximately
99.84%, with isolated readiness failures but no liveness failures or container
restart during that window; the Pod stayed Ready. Current Gluetun healthcheck
passed. This is an efficiency and intermittent-health finding, not a demonstrated
Deluge outage.

## September 6 Recheck

At 20:39 UTC, mean CPU remained 298.7m over one hour and 299.8m over 24 hours.
The same Pod and pinned Gluetun image were Ready with no init-container restart
increase in that daily window. VPN and daemon health samples remained healthy;
the daemon reported 17 torrents and zero errors. One-hour `tun0` traffic averaged
50,381 bytes/s received and 5,059 bytes/s transmitted.

At 20:41 UTC, a read-only 26.11-second accounting sample measured 7.22 CPU seconds
in PID 1 (`gluetun-entrypo`), or 276.5m, versus 7.834 CPU seconds in its container
cgroup, or 300.0m. The process accounted for approximately 92% of consumed CPU:
3.86 seconds in user mode and 3.36 in system mode, using verified `CLK_TCK=100`.
Pod UID, container identity, process start time, and restart count stayed stable.
Sequential reads, health probes, and diagnostic overhead limit exact attribution.
This supports profiling the Go process; it does not establish its busy function
or demonstrate a current functional outage.

## Historical profiling proposal

The temporary capture tooling was retired before activation. The image default
keeps profiling disabled. The following describes the original proposal.

Keep the 300m cap while identifying the busy path. The diagnostic change keeps
Gluetun's existing pprof listener disabled, commits its loopback-only address,
and supplies a bounded private capture helper. A later reviewed activation
requires fresh sustained high CPU and a successful latest Deluge backup.
Profiling is disabled in the upstream image by default. Although the Go fallback
is `localhost:6060`, the pinned
[image Dockerfile](https://github.com/passteque/gluetun/blob/v3.41.3/Dockerfile#L221-L224)
overrides its address to `:6060`. Explicitly set `127.0.0.1:6060` when enabling
profiling; enabling the flag alone would bind a wildcard listener.

The pinned [file reader](https://github.com/passteque/gluetun/blob/v3.41.3/internal/configuration/sources/files/reader.go)
supports committed `/gluetun/pprof_enabled` and
`/gluetun/pprof_http_server_address` inputs ahead of the image environment.
The app chart mounts those individual files read-only from its ConfigMap
only into Gluetun. Block and mutex profiling remain disabled. No Service,
ingress, firewall change, or additional capability is needed. Capture through
a loopback-only operator port-forward, with a bounded duration and private
output outside the public repository.

Profiling starts with the process: activation and removal each require a
reviewed Recreate rollout. Verify VPN/Deluge health and recurrence of sustained
CPU saturation before interpreting a profile, since a restart may change the
busy condition. Confirm listener removal afterward. The chart's ConfigMap
checksum triggers rollout when the committed enabled value changes; individual
subPath mounts do not refresh in place. See the app README for the helper's
`check`, `capture`, and `check-disabled` commands and health/backup gates.
No diagnostic rollout or profile collection has been performed.

The profiling static gate accepts both reviewed `off` and `on` states with the
exact loopback address. Deployment defaults remain `off`; the capture helper
requires clean, committed `on` values before live access. See the
[activation runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/deluge/README.md#gluetun-cpu-profiling).

If profiling shows useful work is quota-limited, compare a small declarative
limit change against the same CPU, packet-rate, VPN-health, and node-headroom
windows. Revert if CPU grows without a health or throughput benefit. Do not
remove the limit or increase the request solely from throttled-period percentage.
This diagnostic keeps the existing `media/deluge` ownership. Reconcile its
namespace assumptions if the separate namespace-isolation PR #829 is adopted.

## Validation

Rendering with Helm 3.20.2 and exact app-template 4.4.0 adds only ConfigMap
`media/deluge`, its volume, the two Gluetun-only read-only file mounts, and the
Pod checksum. Prior resources, networking, probes, storage, security settings,
and limits compare unchanged. The committed `"off"` setting leaves profiling
disabled. Rendering `"on"` changes only the ConfigMap's enabled value and
checksum. The proposed ConfigMap name was absent from the live namespace at
the September preflight; current absence is unverified.

Twelve offline helper tests cover endpoint/TLS fences, ownership/identity races,
loopback-only sockets, committed config, private files, idempotent cleanup,
HTTP deadlines, and complete gzip/CRC
validation under compressed and expanded size bounds. These synthetic cases
do not validate the live Gluetun listener, profiling overhead, or the CPU cause.

See [Homelab Audit — 2026-09-04](audit-2026-09-04.md) and [Continuous Improvement](continuous-improvement.md).
