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
render the Helm chart with a verified `image.ref` and check the Deployment
config checksum. Without a digest the chart renders only supporting resources.
Follow the [updater runbook](../../../../docs/argocd-image-updater.md#compass-runtime-updates)
for initial deployment and rollback. Revert the reviewed Git change to restore the previous catalog.

The `homepage` service account is the workload identity. Its selected Istio
policies require strict mTLS and allow only the Traefik and Istio ingress
gateway principals on application port 3000. The native `NetworkPolicy`
allows only the Traefik and Istio ingress gateway pods on ambient HBONE TCP
15008, the ambient kubelet probe source on TCP 3000, CoreDNS on TCP/UDP 53,
and the Kubernetes Service on TCP 443. Flannel does not enforce this
NetworkPolicy; it becomes an L3/L4 control
only after a policy-enforcing CNI is installed and qualified.

`clusters/homelab/platform/cilium/homepage-policy.yaml` is the matching
Cilium-specific policy, kept outside active Kustomize and Helm sources because
the cluster still uses Flannel outside the Cilium pilot. It selects the Homepage
service account, permits only the Traefik and ingressgateway service accounts
on TCP 15008 and the probe source, and allows CoreDNS by namespace, service
account, and pod label plus `kube-apiserver` TCP 6443 after Service translation. Do
not apply it until Cilium CRDs are installed and the reviewed Cilium policy
source is reconciled. Cilium cannot see the original caller inside encrypted
HBONE; the Istio AuthorizationPolicy remains the workload-identity gate.

After sync, verify that the Ready Homepage Pod mounts the new ConfigMap and the
Service has a ready endpoint. Open the dashboard through the existing hostname
and confirm the changed cards and the established Argo CD and Grafana links.

Verify HTTP 200 on the private Compass health route. From an unauthorized
ambient workload, request `http://compass.monitoring.svc.cluster.local:8080/`
with the normal Compass Host header. Require a matching rejection in the
destination ztunnel access log. A TCP reset can occur before HTTP. A client
timeout or an application error alone cannot prove policy enforcement.
After Cilium activation, also match a denied direct connection on TCP 3000
to a Cilium drop and repeat the authorized route, probe, DNS and discovery
checks. Revert the policy change through Git if required traffic fails.
