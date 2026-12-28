# openGym

[openGym](https://github.com/DuarteSantos8/openGym) is available at
[gym.stinkyboi.com](https://gym.stinkyboi.com) on the homelab tailnet. The dedicated
`homelab-opengym` Tailscale machine forwards to an HTTPS Envoy Gateway.
The Gateway uses a cert-manager DNS-01 certificate. Private split DNS
publishes the machine address from the Gateway's LoadBalancer Service.
Compass discovers the canonical HTTPRoute.

openGym binds passkeys to `gym.stinkyboi.com`. Keep the hostname and HTTPS
origin stable when upgrading or restoring. The [API](workload.yaml) uses Pocket ID with the
`homelab-users` group enforced by both the issuer and the API. Follow the
[profile linking procedure](../../../../openwiki/runbooks/pocket-id.md#opengym)
before using the provider button on the sign-in page.
New group members can create a standard profile on first sign-in.
The native passkey remains available for recovery. Revoke app credentials
and device sessions separately when removing access.
The pod can reach CoreDNS and the dedicated issuer gateway.

The API and web containers share a pod and use the same digest-pinned
upstream release through Harbor's GHCR cache. External Secrets supplies
the namespace's pull-only reader. The Service targets nginx on 8080.
nginx forwards the API over loopback, and workload policy only allows
the dedicated Envoy proxy to reach nginx. The proxy and backend use ambient
mTLS. Port 10443 accepts native client TLS from the dedicated Tailscale
proxy because that hop does not originate Istio mTLS. Cilium restricts
the sender. Istio authorizes the Envoy identity on backend port 8080
and controller port 18000.

Only the stateless Envoy proxy opts into Descheduler. It prefers nodes
without the Renovate capacity label. A cross-node replacement briefly
interrupted HTTPS before the UI and `/api/health` returned 200 again.
Remove `portable-gateway` from the app's components to withdraw the proxy
from balancing. Leave the API writer and its claim in place.

Readiness checks the writable QNAP mount through `/api/health`. API
liveness uses `/api/config` so a storage write failure alone does not
restart the writer. A blocked event loop can still trigger a restart.

The single API writer uses a retained 5 GiB `nfs-default` claim mounted at
`/data`. Back up the whole directory, including users, passkeys, the session
secret and media uploads. Stop the writer through GitOps for a consistent
backup or restore. Store the archive in a restricted, off-NAS location.
Restore into the retained claim while the writer is stopped, then verify
account sign-in and workout history on the same hostname. There is no scheduled
backup for this workload.

On Pod replacement, the [checkpoint init container](workload.yaml) reads
`/data` before the API starts. Keep one replica and the Recreate strategy.
It requires a nonempty JSON file and rejects links and special files. It
extracts the archive and compares the restored tree before publishing a
`verified-*` directory on `opengym-checkpoints`. A failure blocks startup.
Check the init status and both mounts before retrying. Retain earlier
checkpoints and monitor space as these copies accumulate on the same NAS.

The BusyBox checkpoint uses the namespace's Docker Hub proxy reader and a digest
pinned in Git. Change that digest through a reviewed workload update and verify
the checkpoint before accepting the rollout. The shared BusyBox promotion policy
requires a separate recovery contract. Image Updater manages the API and web
containers. See the
[shared image recovery checks](../../../../openwiki/guides/argocd-image-updater.md).

For rollback, stop the writer through GitOps. Mount the checkpoint claim
read-only and choose a verified directory from before the change. Run
`sha256sum -c SHA256SUMS` there and extract `data.tar.gz` as UID 65534 into
an empty replacement claim. Preserve the original claim. Reconcile the
matching API and web pins with the replacement claim and verify the
original HTTPS route, sign-in and workout history.

Sync the reviewed `control-plane-host-ingress` resource through the
`workload-boundary` Application so the dedicated Tailscale proxy can reach
the Kubernetes API. After the Terragrunt registration and Argo sync, check the Deployment,
claim, Certificate and Gateway status and confirm the HTTPRoute reports
`Accepted=True` and `ResolvedRefs=True`. From the tailnet, verify the new
device's address matches split DNS and check both the UI and
`https://gym.stinkyboi.com/api/health` with TLS verification enabled. The API
health check writes a temporary file on the claim. Verify the existing passkey and linked profile in a browser.

Roll back image updates through GitOps with both container versions together.
Keep the namespace and retained claim during rollback.
