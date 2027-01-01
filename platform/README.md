# Weekly platform updates

[versions.yaml](versions.yaml) records desired releases. Renovate proposes stable
patches after seven days. Review platform PRs individually. Minor and major
releases need dashboard approval before PR creation. The operator rejects
downgrades and changes outside Talos 1.11 and Kubernetes 1.34, even after merge.
Follow the [maintenance guide](../openwiki/guides/talos-control-plane-maintenance.md)
for a supervised minor migration, compatibility review, and changes to these
supported lines. The stock installer assumes no required factory extensions.
For a custom schematic, keep the timer disabled until a matching signed installer
and its verification policy are supported.

Runtime image ownership stays with Argo CD Image Updater. Renovate handles
Dockerfile patch and digest changes when a build is present. This repository
currently has no Dockerfiles. Chart patch PRs use a seven-day delay. Nix
toolchain PRs retain their existing cross-system review.

## Review and rehearsal

From a trusted checkout on an independent Linux host with direct LAN access,
run these commands with private KUBECONFIG and TALOSCONFIG paths exported.
The default command compares versions without making changes. The render
command resolves the stock installer with crane and verifies its digest using
cosign. It creates offline YAML overlays in a new directory.

```sh
python3 -B platform/test_update.py
python3 -I platform/update.py
python3 -I platform/update.py --render /tmp/homelab-review
```

Render both private role configs with the overlays, retaining the existing
Cilium proxy-disable patch. Run `talosctl validate --mode metal --strict --config FILE`
on each. Never apply the version overlays directly. Check current release notes,
Harbor availability, maintenance downtime, disruption budgets, node-local data
backups and direct recovery access. The etcd backup excludes volume data.
Rehearse recovery before enabling automation. The single API server will go
offline during its reboot.

## Enable after supervised maintenance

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

Every Sunday at 08:00 UTC the operator selects one component, Talos first.
It checks node identity, workload readiness, PVC binding, API and Talos health,
and critical alerts. It preloads the signed installer for Talos updates and saves
a verified etcd backup before either upgrade. The Kubernetes dry run follows the backup
because Talos 1.11.3 can submit machine configuration during that step.
Each new action requires unchanged main and a start before 09:00 UTC. Allow in-flight work to finish.
Talos updates one worker at a time and acer last. Kubernetes uses the native
ordered upgrade with image pre-pulling. Check `journalctl --user -u homelab-update`
and the private directory for completion records.

## Stop and recover

Disable future runs with `systemctl --user disable --now homelab-update.timer`.
If a pending marker exists, investigate node versions, boot IDs, etcd,
application health and storage before archiving the marker outside the state
directory. A partial rollout requires supervised recovery. Follow the
[recovery guide](../openwiki/guides/talos-control-plane-maintenance.md)
and reconcile desired versions before restarting. Reverting the PR stops
promotion of an unapplied target. It cannot roll back running nodes.
