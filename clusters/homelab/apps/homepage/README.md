# Homepage

Homepage serves the homelab dashboard at `https://compass.stinkyboi.com`.
The Argo CD Application, Kubernetes Service and private Traefik route retain
the `compass` identity so Tailscale clients can keep their bookmarks. The
workload is stateless.

Homepage lists opt-in Kubernetes Ingresses using its projected service account.
Add `gethomepage.dev/enabled: "true"` to a Kubernetes Ingress you want to
discover. Use Homepage annotations for its display name, group and icon. Only
grant annotation write access to people trusted to configure Homepage widgets.

The existing Istio and Traefik file-provider apps are listed in
`config/services.yaml`. These links have no controller-managed Kubernetes
Ingress. Label any deliberately paused workload whose link is retained for
recovery, and remove cards when their routes are retired.

The Compass Application tracks this directory. After editing the catalog,
render the Kustomize root and check that the Deployment references the generated
ConfigMap. Revert the reviewed Git change to restore the previous catalog.

After sync, verify that the Ready Homepage Pod mounts the new ConfigMap and the
Service has a ready endpoint. Open the dashboard through the existing hostname
and confirm the changed cards and the established Argo CD and Grafana links.
