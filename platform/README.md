# Platform updates

The local Python installer automatically applies qualified targets from
[versions.yaml](versions.yaml) on merged main. It does not discover releases
or run an AI task. Leave the Linux timer disabled while launchd owns installation.
There is no release-age delay. Check stable [Talos releases](https://github.com/siderolabs/talos/releases)
and [Kubernetes releases](https://kubernetes.io/releases/) before promotion.

1. Compare the live inventory and merged targets. Stop on an unresolved
   attempt or unexpected drift. Verify the upstream upgrade path, release
   notes, compatibility matrix, API removals and installed add-ons. Plan
   one supported step for one component. Never infer major compatibility
   from the version number.
2. Qualify the exact signed artifacts, Harbor catalog and rollback media.
   Validate machine config migrations offline. Follow the
   [maintenance guide](../openwiki/guides/talos-control-plane-maintenance.md)
   for backup, recovery rehearsal and service checks. Allow planned downtime
   for the single API server and workloads with node-local storage.
3. Deliver the qualified step through a signed protected PR. Verify merged
   main, rerun health checks, take a fresh verified off-node snapshot and
   use the documented Talos upgrade command. Wait for each node and its
   storage and workloads to recover. Stop on failure and retain the receipt.
   Verify all nodes and the API before preparing another step.

The Python patch operator only handles Talos 1.11 and Kubernetes 1.34 with
the stock installer. For other lines follow the supervised
maintenance guide, including the correct per-node schematic, installer
verification and version-matched clients. Never pass a migration to the patch
operator. Argo CD Image Updater retains ownership of workload images.

## Review and rehearsal

From a trusted checkout on an independent host with direct LAN access,
run these commands with private KUBECONFIG and TALOSCONFIG paths exported.
The default command compares versions without making changes. The render
command resolves the stock installer with crane and verifies its digest using
cosign. It creates offline YAML overlays in a new directory.

```sh
python3 -B platform/test_update.py
python3 -I platform/update.py
python3 -I platform/update.py --check
python3 -I platform/update.py --render /tmp/homelab-review
```

Render both private role configs with the overlays, retaining the existing
Cilium proxy-disable patch. Run `talosctl validate --mode metal --strict --config FILE`
on each. Never apply the version overlays directly. Check current release notes,
Harbor availability, maintenance downtime, disruption budgets, node-local data
backups and direct recovery access. The etcd backup excludes volume data.
Rehearse recovery before enabling automation. The single API server will go
offline during its reboot.

## Mac installation

The user LaunchAgent `org.homelab.platform-updates` runs the trusted checkout with
`python3 -I platform/update.py --apply STATE` at local midnight. Keep the
Mac awake, logged in and connected to the LAN. Use the private directory
`~/.local/share/homelab/platform-updates` for the checkout, logs and mode
`0700` state directory. Set absolute KUBECONFIG, TALOSCONFIG and PATH in the
private plist. Stage verified clients under `STATE/clients/vX.Y.Z/talosctl`
for both current and target versions. Keep the trust tools on PATH.
Talos installation pulls the exact signed digest through the Harbor mirror.
Kubernetes uses upstream names. Verify access and node cache digests before
promotion. A temporary registry policy must be removed after maintenance.

The operator starts steps only from 07:00 through 08:59 UTC, covering
midnight Pacific in both seasons. Each invocation handles one component.
Before starting, it records the set of namespace and image digest pairs
with critical Harbor findings in memory. They remain visible while the
upgrade runs. A new affected pair, another firing critical alert, unavailable
monitoring or an unhealthy workload blocks progress. Inspect the private
log and pending marker before using launchctl to restart a failed job.

## Optional Linux patch timer

Use a dedicated, non-shallow checkout of reviewed main at `~/homelab`.
Install Python 3.10+, Git, kubectl, crane, cosign and the talosctl version
matching the running OS. Keep these tools and the local operator current after
each Talos patch. The service fetches only the desired version data from main.
It always uses the operator and backup script in the trusted local checkout.

Create a private `~/.config/homelab/update.env` with absolute paths for
`KUBECONFIG`, `TALOSCONFIG` and `PATH` in systemd EnvironmentFile syntax.
Use clients for this cluster with admin access. Ensure the user manager runs
while logged out. Configure failed-unit notifications and monitor disk space
for retained backups. Install the units with these commands.

```sh
install -d -m 700 ~/.local/state/homelab-updates ~/.config/systemd/user
install -m 644 platform/homelab-update.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now homelab-update.timer
systemctl --user list-timers homelab-update.timer
```

Every day at 08:00 UTC the operator selects one component, Talos first.
It checks node identity, workload readiness, PVC binding, API and Talos health,
and critical alerts. It preloads the signed installer for Talos updates and saves
a verified etcd backup before either upgrade. The Kubernetes dry run follows the backup
because Talos 1.11.3 can submit machine configuration during that step.
Each new action requires unchanged main and a start before 09:00 UTC. Allow in-flight work to finish.
Talos updates one worker at a time and acer last. Kubernetes uses the native
ordered upgrade with image pre-pulling. Check `journalctl --user -u homelab-update`
and the private directory for completion records.

## Stop and recover

Unload the Mac agent with
`launchctl bootout "gui/$(id -u)/org.homelab.platform-updates"` after any
in-flight command completes. For the optional
Linux timer, use the procedure below.

Disable future runs with `systemctl --user disable --now homelab-update.timer`.
If a pending marker exists, investigate node versions, boot IDs, etcd,
application health and storage before archiving the marker outside the state
directory. A partial rollout requires supervised recovery. Follow the
[recovery guide](../openwiki/guides/talos-control-plane-maintenance.md)
and reconcile desired versions before restarting. Reverting the PR stops
promotion of an unapplied target. It cannot roll back running nodes.
