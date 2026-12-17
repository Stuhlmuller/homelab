# Policy Bot runtime updates

Policy Bot uses its own paused digest
updater. Docker Hub `latest` is the release channel. Snapshot builds use a
separate tag. Helm requires a digest from the exact Harbor Docker Hub proxy or
mirror repository. Only proxy pulls use the existing workload reader in
`automation`. The updater uses the separate reader in `argocd`.

Before merging the held Helm source, suspend automatic sync on the existing Argo
Application and protect its live Deployment from pruning using the guarded
[Kustomize-to-Helm handoff](../../../../docs/argocd-image-updater.md#kustomize-to-helm-handoff). Record the Application
and Deployment UIDs and previous revision. After registration, seed `image.ref`
with the exact live mirror reference. Verify that the Application UID and
Deployment Pod template match the pre-handoff state. Sync the Deployment with
pruning disabled and confirm that the running Pod was retained.

Before selecting the first proxy digest, confirm that both readers can resolve
the same digest, the proxy index and node platform match the upstream stable
release, and the workload reader can pull it on a node without a cached image.
Keep both holds during the first proxy rollout. Verify Deployment readiness,
the private UI and a genuine GitHub App webhook with its resulting policy
check before enabling automated sync and then releasing the updater hold.
Keep the captured mirror reference available for rollback. If the proxy rollout
fails, retain the holds and restore that ref through the same guarded Helm
parameter. Verify the webhook and policy check again before resuming.
