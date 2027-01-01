package main

import rego.v1

homelab_repo_urls := {
	"https://github.com/Stuhlmuller/homelab.git",
	"git@github.com:Stuhlmuller/homelab.git",
}

required_pod_security_labels := {
	"pod-security.kubernetes.io/enforce",
	"pod-security.kubernetes.io/enforce-version",
	"pod-security.kubernetes.io/audit",
	"pod-security.kubernetes.io/audit-version",
	"pod-security.kubernetes.io/warn",
	"pod-security.kubernetes.io/warn-version",
}

deny contains msg if {
	input.kind == "Secret"
	not harmless_harbor_chart_secret
	not harmless_langfuse_chart_secret
	name := object.get(object.get(input, "metadata", {}), "name", "<unknown>")
	msg := sprintf("raw Kubernetes Secret %q must not be committed; use ExternalSecret, encrypted secret material, or a CI-injected secret path", [name])
}

# Harbor 1.19.2 emits six empty or public-configuration Secret shells even
# with every credential sourced from ExternalSecret. Match complete payloads;
# adding any credential field or changing a public value still fails closed.
harbor_public_secret_data := {
	"harbor-core": {"CONFIG_OVERWRITE_JSON": base64.encode(`{"auth_mode":"db_auth","self_registration":false,"project_creation_restriction":"adminonly"}`)},
	"harbor-exporter": null,
	"harbor-jobservice": null,
	"harbor-registryctl": null,
	"harbor-registry": {"REGISTRY_REDIS_PASSWORD": ""},
	"harbor-trivy": {"redisURL": base64.encode("redis://harbor-redis:6379/5?idle_timeout_seconds=30"), "gitHubToken": ""},
}

harmless_harbor_chart_secret if {
	input.kind == "Secret"
	input.metadata.namespace == "harbor"
	input.metadata.labels.chart == "harbor"
	input.metadata.labels.release == "harbor"
	input.metadata.labels.heritage == "Helm"
	input.metadata.labels.app == "harbor"
	input.type == "Opaque"
	object.get(input, "stringData", {}) == {}
	object.get(input, "data", null) == harbor_public_secret_data[input.metadata.name]
}

# Langfuse 2.1.1 always renders this retained Secret shell. The chart emits no
# data when SALT, ENCRYPTION_KEY, and NEXTAUTH_SECRET all come from ESO.
harmless_langfuse_chart_secret if {
	input.kind == "Secret"
	metadata := object.get(input, "metadata", {})
	metadata.name == "langfuse-app"
	metadata.namespace == "langfuse"
	object.get(input, "type", "") == "Opaque"
	object.get(input, "data", null) == null
	object.get(input, "stringData", {}) == {}
}

deny contains msg if {
	input.kind == "Namespace"
	metadata := object.get(input, "metadata", {})
	labels := object.get(metadata, "labels", {})
	some key in required_pod_security_labels
	not has_nonempty_label(labels, key)
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("namespace %q must set %s", [name, key])
}

deny contains msg if {
	input.kind == "Namespace"
	metadata := object.get(input, "metadata", {})
	labels := object.get(metadata, "labels", {})
	object.get(labels, "pod-security.kubernetes.io/audit", "") != "restricted"
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("namespace %q must audit Pod Security violations at restricted", [name])
}

deny contains msg if {
	input.kind == "Namespace"
	metadata := object.get(input, "metadata", {})
	labels := object.get(metadata, "labels", {})
	object.get(labels, "pod-security.kubernetes.io/warn", "") != "restricted"
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("namespace %q must warn on Pod Security violations at restricted", [name])
}

deny contains msg if {
	input.kind == "Namespace"
	metadata := object.get(input, "metadata", {})
	labels := object.get(metadata, "labels", {})
	labels["pod-security.kubernetes.io/enforce"] == "privileged"
	annotations := object.get(metadata, "annotations", {})
	not has_nonempty_annotation(annotations, "homelab.rst.io/privileged-namespace-justification")
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("privileged namespace %q must document why privileged Pod Security is required", [name])
}

deny contains msg if {
	funnel_enabled
	not reviewed_funnel_ingress
	msg := "Tailscale Funnel is restricted to the reviewed Traefik callback Ingresses"
}

funnel_enabled if {
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	truthy(object.get(annotations, "tailscale.com/funnel", "false"))
}

funnel_enabled if {
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	truthy(object.get(annotations, "homelab.rst.io/public-funnel", "false"))
}

reviewed_funnel_ingress if {
	input.kind == "Ingress"
	input.metadata.namespace == "traefik"
	input.metadata.name in {"n8n-webhook", "policy-bot-hook", "bulldozer-hook", "codex-signer"}
	input.metadata.annotations["homelab.rst.io/access-plane"] == "tailscale"
	input.metadata.annotations["homelab.rst.io/public-callback"] == "true"
	input.metadata.annotations["tailscale.com/tags"] == "tag:homelab-funnel"
	input.spec.ingressClassName == "tailscale"
	input.spec.defaultBackend == {"service": {"name": "traefik-funnel", "port": {"number": 8080}}}
	input.spec.tls == [{"hosts": [input.metadata.name]}]
	object.get(input.spec, "rules", []) == []
}

deny contains msg if {
	metadata := object.get(input, "metadata", {})
	annotations := object.get(metadata, "annotations", {})
	truthy(object.get(annotations, "homelab.rst.io/public-callback", "false"))
	not truthy(object.get(annotations, "homelab.rst.io/public-callback-reviewed", "false"))
	kind := object.get(input, "kind", "<unknown>")
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("%s %q exposes an unauthenticated callback path without homelab.rst.io/public-callback-reviewed=true", [kind, name])
}

deny contains msg if {
	metadata := object.get(input, "metadata", {})
	annotations := object.get(metadata, "annotations", {})
	truthy(object.get(annotations, "homelab.rst.io/public-callback", "false"))
	not has_nonempty_annotation(annotations, "homelab.rst.io/public-callback-purpose")
	kind := object.get(input, "kind", "<unknown>")
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("%s %q exposes an unauthenticated callback path without homelab.rst.io/public-callback-purpose", [kind, name])
}

deny contains msg if {
	public_external_route
	not octelium_access_plane
	not reviewed_funnel_ingress
	not internal_waypoint_gateway
	not reviewed_tailnet_gateway
	kind := object.get(input, "kind", "<unknown>")
	name := object.get(object.get(input, "metadata", {}), "name", "<unknown>")
	msg := sprintf("%s %q exposes a public route and must declare homelab.rst.io/access-plane=octelium", [kind, name])
}

deny contains msg if {
	input.kind == "Application"
	spec := object.get(input, "spec", {})
	source := object.get(spec, "source", {})
	source.repoURL in homelab_repo_urls
	object.get(source, "targetRevision", "") != "main"
	name := object.get(object.get(input, "metadata", {}), "name", "<unknown>")
	msg := sprintf("Application %q must target the homelab repository default branch main", [name])
}

deny contains msg if {
	input.kind == "Application"
	spec := object.get(input, "spec", {})
	sources := object.get(spec, "sources", [])
	some index
	source := sources[index]
	source.repoURL in homelab_repo_urls
	object.get(source, "targetRevision", "") != "main"
	name := object.get(object.get(input, "metadata", {}), "name", "<unknown>")
	msg := sprintf("Application %q source %d must target the homelab repository default branch main", [name, index])
}

deny contains msg if {
	cordium_bootstrap_application
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "argocd.argoproj.io/hook", "") != ""
	msg := "Application cordium-bootstrap must be a normal resource, not a hook"
}

deny contains msg if {
	cordium_bootstrap_application
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "argocd.argoproj.io/sync-wave", "") != "1"
	msg := "Application cordium-bootstrap must run at parent Sync wave 1"
}

deny contains msg if {
	cordium_bootstrap_application
	object.get(object.get(input, "metadata", {}), "finalizers", []) != ["resources-finalizer.argocd.argoproj.io"]
	msg := "Application cordium-bootstrap must cascade tracked bootstrap resources on removal"
}

deny contains msg if {
	cordium_bootstrap_application
	source := object.get(object.get(input, "spec", {}), "source", {})
	object.get(source, "path", "") != "clusters/homelab/apps/cordium-bootstrap"
	msg := "Application cordium-bootstrap must isolate the bootstrap source path"
}

deny contains msg if {
	cordium_bootstrap_application
	sync_policy := object.get(object.get(input, "spec", {}), "syncPolicy", {})
	retry := object.get(sync_policy, "retry", {})
	object.get(retry, "limit", -1) != 0
	msg := "Application cordium-bootstrap must disable retries so every genesis attempt gets a fresh operation timeout"
}

deny contains msg if {
	cordium_bootstrap_application
	sync_policy := object.get(object.get(input, "spec", {}), "syncPolicy", {})
	automated := object.get(sync_policy, "automated", {})
	object.get(automated, "enabled", null) != false
	msg := "Application cordium-bootstrap must keep automated sync paused during bootstrap identity recovery"
}

deny contains msg if {
	cordium_genesis_bootstrap_identity
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "argocd.argoproj.io/hook", "") != "PostSync"
	msg := sprintf("%s cordium-genesis must be a PostSync hook so bootstrap privilege does not exist during normal Sync", [input.kind])
}

deny contains msg if {
	cordium_genesis_bootstrap_identity
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "argocd.argoproj.io/hook-delete-policy", "") != "BeforeHookCreation"
	msg := sprintf("%s cordium-genesis must use BeforeHookCreation for repeatable bootstrap", [input.kind])
}

deny contains msg if {
	cordium_genesis_bootstrap_identity
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "argocd.argoproj.io/sync-wave", "") != "-1"
	msg := sprintf("%s cordium-genesis must run immediately before genesis at PostSync wave -1", [input.kind])
}

deny contains msg if {
	cordium_genesis_cleanup_role
	rules := object.get(input, "rules", [])
	count(rules) != 1
	msg := sprintf("%s cordium-genesis-cleanup must have exactly one least-privilege rule", [input.kind])
}

deny contains msg if {
	cordium_genesis_cleanup_role
	rule := object.get(input, "rules", [])[_]
	not cordium_genesis_cleanup_rule_allowed(input.kind, rule)
	msg := sprintf("%s cordium-genesis-cleanup may only delete the named cordium-genesis bootstrap resource", [input.kind])
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis-cleanup"
	annotations := object.get(metadata, "annotations", {})
	object.get(annotations, "argocd.argoproj.io/hook", "") != "PostSync,SyncFail"
	msg := "Job cordium-genesis-cleanup must run as both PostSync and SyncFail"
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis-cleanup"
	annotations := object.get(metadata, "annotations", {})
	object.get(annotations, "argocd.argoproj.io/hook-delete-policy", "") != "BeforeHookCreation,HookSucceeded"
	msg := "Job cordium-genesis-cleanup must use BeforeHookCreation,HookSucceeded for repeatable cleanup"
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis-cleanup"
	annotations := object.get(metadata, "annotations", {})
	object.get(annotations, "argocd.argoproj.io/sync-wave", "") != "1"
	msg := "Job cordium-genesis-cleanup must run at wave 1"
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis-cleanup"
	pod_spec := object.get(object.get(object.get(input, "spec", {}), "template", {}), "spec", {})
	object.get(pod_spec, "serviceAccountName", "") != "cordium-genesis-cleanup"
	msg := "Job cordium-genesis-cleanup must use its dedicated cleanup ServiceAccount"
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis-cleanup"
	pod_spec := object.get(object.get(object.get(input, "spec", {}), "template", {}), "spec", {})
	object.get(pod_spec, "automountServiceAccountToken", false) != true
	msg := "Job cordium-genesis-cleanup must mount its dedicated ServiceAccount token"
}

deny contains msg if {
	input.kind == "Job"
	metadata := object.get(input, "metadata", {})
	object.get(metadata, "name", "") == "cordium-genesis"
	spec := object.get(input, "spec", {})
	object.get(spec, "activeDeadlineSeconds", 0) != 720
	msg := "Job cordium-genesis must fail after 720 seconds so SyncFail cleanup runs before the Argo CD timeout"
}

cordium_genesis_bootstrap_identity if {
	input.kind in {"ServiceAccount", "ClusterRole", "ClusterRoleBinding"}
	object.get(object.get(input, "metadata", {}), "name", "") == "cordium-genesis"
}

cordium_bootstrap_application if {
	input.kind == "Application"
	object.get(object.get(input, "metadata", {}), "name", "") == "cordium-bootstrap"
}

cordium_genesis_cleanup_role if {
	input.kind in {"Role", "ClusterRole"}
	object.get(object.get(input, "metadata", {}), "name", "") == "cordium-genesis-cleanup"
}

cordium_genesis_cleanup_rule_allowed("Role", rule) if {
	rule == {
		"apiGroups": [""],
		"resources": ["serviceaccounts"],
		"resourceNames": ["cordium-genesis"],
		"verbs": ["delete"],
	}
}

cordium_genesis_cleanup_rule_allowed("ClusterRole", rule) if {
	rule == {
		"apiGroups": ["rbac.authorization.k8s.io"],
		"resources": ["clusterroles", "clusterrolebindings"],
		"resourceNames": ["cordium-genesis"],
		"verbs": ["delete"],
	}
}

has_nonempty_annotation(annotations, key) if {
	value := object.get(annotations, key, "")
	count(trim(value, " ")) > 0
}

has_nonempty_label(labels, key) if {
	value := object.get(labels, key, "")
	count(trim(value, " ")) > 0
}

truthy(value) if {
	lower(sprintf("%v", [value])) == "true"
}

octelium_access_plane if {
	annotations := object.get(object.get(input, "metadata", {}), "annotations", {})
	object.get(annotations, "homelab.rst.io/access-plane", "") == "octelium"
}

internal_waypoint_gateway if {
	input.apiVersion == "gateway.networking.k8s.io/v1"
	input.kind == "Gateway"
	input.metadata.namespace == "istio-egress"
	input.metadata.annotations["networking.istio.io/service-type"] == "ClusterIP"
	input.spec.gatewayClassName == "istio-waypoint"
	input.spec.listeners == [{"name": "mesh", "port": 15008, "protocol": "HBONE"}]
}

# Each private Gateway owns one HTTPS listener. Envoy resolves the local parameters
# reference before it provisions the data plane.
tailnet_gateways := {
	"openclaw": {"namespace": "ai", "hostname": "openclaw.stinkyboi.com"},
	"policy-bot": {"namespace": "automation", "hostname": "policy-bot.stinkyboi.com"},
	"affine": {"namespace": "affine", "hostname": "affine.stinkyboi.com"},
	"deluge": {"namespace": "media", "hostname": "deluge.stinkyboi.com"},
	"grafana": {"namespace": "monitoring", "hostname": "grafana.stinkyboi.com"},
	"langfuse": {"namespace": "langfuse", "hostname": "langfuse.stinkyboi.com"},
	"litellm": {"namespace": "ai", "hostname": "litellm.stinkyboi.com"},
	"maintainerr": {"namespace": "media", "hostname": "maintainerr.stinkyboi.com"},
	"openwiki": {"namespace": "openwiki", "hostname": "openwiki.stinkyboi.com"},
	"n8n": {"namespace": "automation", "hostname": "n8n.stinkyboi.com"},
	"freqtrade": {"namespace": "automation", "hostname": "freqtrade.stinkyboi.com"},
	"pinchflat": {"namespace": "media", "hostname": "pinchflat.stinkyboi.com"},
	"prowlarr": {"namespace": "media", "hostname": "prowlarr.stinkyboi.com"},
	"radarr": {"namespace": "media", "hostname": "radarr.stinkyboi.com"},
	"shelfmark": {"namespace": "media", "hostname": "shelfmark.stinkyboi.com"},
	"sonarr": {"namespace": "media", "hostname": "sonarr.stinkyboi.com"},
	"harbor": {"namespace": "harbor", "hostname": "harbor.stinkyboi.com"},
	"pocket-id": {"namespace": "pocket-id", "hostname": "id.stinkyboi.com"},
	"adguard-admin": {"namespace": "automation", "hostname": "adguard.stinkyboi.com"},
	"uptime-kuma": {"namespace": "monitoring", "hostname": "uptime-kuma.stinkyboi.com"},
	"immich": {"namespace": "immich", "hostname": "immich.stinkyboi.com"},
	"adventurelog": {"namespace": "adventurelog", "hostname": "adventurelog.stinkyboi.com"},
	"dawarich": {"namespace": "dawarich", "hostname": "map.stinkyboi.com"},
	"fleet": {"namespace": "fleet", "hostname": "fleet.stinkyboi.com"},
	"home-assistant": {"namespace": "home-assistant", "hostname": "home.stinkyboi.com"},
	"seerr": {"namespace": "media", "hostname": "seerr.stinkyboi.com"},
	"matrix": {"namespace": "matrix", "hostname": "matrix.stinkyboi.com"},
	"element": {"namespace": "element", "hostname": "element.stinkyboi.com"},
	"rackula": {"namespace": "rackula", "hostname": "rackula.stinkyboi.com"},
	"opengym": {"namespace": "opengym", "hostname": "gym.stinkyboi.com"},
}

reviewed_tailnet_gateway if {
	name := input.metadata.name
	route := tailnet_gateways[name]
	input.apiVersion == "gateway.networking.k8s.io/v1"
	input.kind == "Gateway"
	input.metadata.namespace == route.namespace
	input.metadata.annotations["homelab.rst.io/access-plane"] == "tailscale"
	input.spec == {
		"gatewayClassName": "envoy-gateway",
		"infrastructure": {"parametersRef": {
			"group": "gateway.envoyproxy.io",
			"kind": "EnvoyProxy",
			"name": name,
		}},
		"listeners": [{
			"name": "https",
			"hostname": route.hostname,
			"port": 443,
			"protocol": "HTTPS",
			"allowedRoutes": {"namespaces": {"from": "Same"}},
			"tls": {"mode": "Terminate", "certificateRefs": [tailnet_certificate_ref(name)]},
		}],
	}
}

tailnet_certificate_ref(name) := {
	"group": "",
	"kind": "Secret",
	"name": sprintf("%s-gateway-tls", [name]),
}

deny contains msg if {
	input.kind == "EnvoyProxy"
	name := input.metadata.name
	route := tailnet_gateways[name]
	input.metadata.namespace == route.namespace
	not reviewed_tailnet_proxy(name, route)
	msg := sprintf("%s EnvoyProxy must use only its standalone Tailscale LoadBalancer without NodePorts and match the reviewed Pod labels, affinity and resource requests", [name])
}

reviewed_tailnet_proxy(name, route) if {
	input.apiVersion == "gateway.envoyproxy.io/v1alpha1"
	input.spec == {"mergeType": "JSONMerge", "provider": {
		"type": "Kubernetes",
		"kubernetes": object.union(
			{"envoyService": {
				"name": sprintf("%s-tailnet", [name]),
				"type": "LoadBalancer",
				"loadBalancerClass": "tailscale",
				"allocateLoadBalancerNodePorts": false,
				"labels": {"homelab.rst.io/private-dns": "approved"},
				"annotations": {
					"coredns.io/hostname": route.hostname,
					"tailscale.com/hostname": sprintf("homelab-%s", [name]),
					"tailscale.com/proxy-class": "harbor-proxy",
					"tailscale.com/tags": "tag:homelab-ingress",
				},
			}},
			tailnet_envoy_deployment(name),
		),
	}}
}

tailnet_envoy_deployment(name) := object.union(tailnet_envoy_resources(name), {"envoyDeployment": {
	"strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxSurge": 0, "maxUnavailable": 1}},
}}) if {
	name in {"element", "matrix", "openclaw"}
} else := tailnet_envoy_resources(name)

tailnet_envoy_resources(name) := {"envoyDeployment": {
	"pod": pod,
	"container": {"resources": {"requests": requests}},
}} if {
	pod := tailnet_envoy_pod(name)
	messaging := {"cpu": "50m", "memory": "32Mi"}
	small := {"cpu": "50m", "memory": "64Mi"}
	bursty := {"cpu": "50m", "memory": "96Mi"}
	profiles := {
		"adguard-admin": small,
		"affine": small,
		"adventurelog": small,
		"dawarich": small,
		"deluge": small,
		"freqtrade": bursty,
		"home-assistant": bursty,
		"element": messaging,
		"matrix": messaging,
		"immich": small,
		"langfuse": small,
		"litellm": small,
		"maintainerr": bursty,
		"openclaw": messaging,
		"openwiki": {"cpu": "50m", "memory": "24Mi"},
		"pinchflat": bursty,
		"pocket-id": small,
		"prowlarr": bursty,
		"radarr": {"cpu": "90m", "memory": "64Mi"},
		"seerr": bursty,
		"shelfmark": small,
		"syncstorage": small,
		"sonarr": small,
	}
	requests := object.get(profiles, name, {"cpu": "90m", "memory": "96Mi"})
}

tailnet_envoy_pod(name) := object.union(portable_tailnet_pod(name), {"affinity": {"nodeAffinity": {
	"requiredDuringSchedulingIgnoredDuringExecution": {"nodeSelectorTerms": [{"matchExpressions": [{
		"key": "kubernetes.io/hostname",
		"operator": "NotIn",
		"values": ["zimaboard-1"],
	}]}]},
}}}) if {
	name in {"element", "matrix", "openclaw"}
} else := portable_tailnet_pod(name)

portable_tailnet_pod(name) := pod if {
	name in {"adguard-admin", "adventurelog", "affine", "dawarich", "deluge", "freqtrade", "grafana", "harbor", "home-assistant", "immich", "langfuse", "litellm", "maintainerr", "n8n", "openwiki", "openclaw", "matrix", "element", "opengym", "rackula", "pinchflat", "pocket-id", "prowlarr", "radarr", "seerr", "shelfmark", "sonarr", "syncstorage", "uptime-kuma"}
	pod := {
		"labels": {
			"istio.io/dataplane-mode": "ambient",
			"homelab.stuhlmuller.dev/descheduler": "portable",
		},
		"affinity": {"nodeAffinity": {"preferredDuringSchedulingIgnoredDuringExecution": [{
			"weight": 100,
			"preference": {"matchExpressions": [{
				"key": "homelab.stuhlmuller.dev/renovate-capacity",
				"operator": "DoesNotExist",
			}]},
		}]}},
	}
} else := {"labels": {"istio.io/dataplane-mode": "ambient"}}

public_external_route if {
	input.kind == "VirtualService"
	gateway := object.get(object.get(input, "spec", {}), "gateways", [])[_]
	gateway != "mesh"
}

public_external_route if {
	input.kind == "Gateway"
}

public_external_route if {
	input.kind == "Ingress"
	object.get(object.get(input, "spec", {}), "ingressClassName", "") != "compass-discovery"
}

external_secret_allowed_prefixes := {
	"kube-system": {"harbor-proxy-dhi-pull", "harbor-proxy-dockerhub-pull"},
	"matrix": set(),
	"element": set(),
	"rackula": set(),
	"opengym": set(),
	"crossplane-system": {"harbor-proxy-ghcr-pull"},
	"home-assistant": {"harbor-proxy-ghcr-pull"},
	"nora": {"harbor-proxy-ghcr-pull", "harbor-proxy-dockerhub-pull"},
	"traefik": {"harbor-proxy-dockerhub-pull"},
	"storage": {"harbor-proxy-dockerhub-pull", "harbor-proxy-k8s-pull"},
	"openwiki": {"harbor-proxy-dockerhub-pull"},
	"envoy-gateway-system": {"harbor-proxy-dockerhub-pull"},
	"nix-builder": {"harbor-proxy-dockerhub-pull"},
	"cordium-storage": {"harbor-proxy-dockerhub-pull"},
	"agentbox-storage": {"harbor-proxy-dockerhub-pull"},
	"ai": {"/homelab/litellm/", "/homelab/multica/", "/homelab/openclaw/", "/homelab/nofx/litellm-token", "/homelab/n8n/litellm-token", "/homelab/grafana/openclaw-alert-hook-token", "/homelab/langfuse/project-public-key", "/homelab/langfuse/project-secret-key"},
	"affine": {"/homelab/affine/"},
	"agentbox-pilot-a": {"/homelab/harbor/agentbox-robot-pull-password"},
	"agentbox-pilot-b": {"/homelab/harbor/agentbox-robot-pull-password"},
	"argocd": {"/homelab/argocd/", "/homelab/harbor/mirror-robot-pull-password", "/homelab/harbor/proxy-dockerhub-pull-password", "/homelab/harbor/proxy-ghcr-pull-password", "/homelab/harbor/proxy-quay-pull-password"},
	"automation": {"/homelab/n8n/", "/homelab/policy-bot/", "/homelab/bulldozer/github-app/", "/homelab/renovate/github-app/issuer-id", "/homelab/renovate/github-app/private-key"},
	"cert-manager": {"/homelab/cert-manager/"},
	"fleet": {"/homelab/fleet/"},
	"harbor": {"/homelab/harbor/"},
	"immich": {"/homelab/immich/postgres-admin-password", "/homelab/immich/postgres-app-password"},
	"adventurelog": {"/homelab/adventurelog/postgres-password", "/homelab/adventurelog/secret-key"},
	"dawarich": {"/homelab/dawarich/oidc-client-secret", "/homelab/dawarich/postgres-password", "/homelab/dawarich/secret-key-base"},
	"pocket-id": {"/homelab/pocket-id/postgres-admin-password", "/homelab/pocket-id/postgres-app-password", "/homelab/pocket-id/encryption-key"},
	"sure": {"/homelab/sure/postgres-admin-password", "/homelab/sure/postgres-app-password", "/homelab/sure/secret-key-base"},
	"langfuse": {"/homelab/langfuse/"},
	"media": {"/homelab/deluge/", "/homelab/media-postgres/", "/homelab/shelfmark/prowlarr-api-key", "/homelab/shelfmark/deluge-web-password"},
	"monitoring": {"/homelab/grafana/", "/homelab/uptime-kuma/admin-password", "/homelab/harbor/proxy-ghcr-pull-password"},
	"nofx": {"/homelab/nofx/"},
	"cordium-runners": {"/homelab/cordium-runners/"},
	"public-tunnel": {"/homelab/public-tunnel/cloudflare-tunnel-credentials-json", "/homelab/public-tunnel/cloudflare-tunnel-id"},
	"tailscale": {"/homelab/tailscale/"},
	"tailnet-dns": set(),
}

deny contains msg if {
	input.kind == "ExternalSecret"
	metadata := object.get(input, "metadata", {})
	namespace := object.get(metadata, "namespace", "default")

	# Keep workload pull keys out of the namespace-wide prefix list.
	name := object.get(metadata, "name", "<unknown>")
	readers := {
		"matrix": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
		},
		"element": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
		},
		"rackula": {
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"opengym": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"pocket-id": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"sure": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"monitoring": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-quay-pull": "/homelab/harbor/proxy-quay-pull-password",
		},
		"media": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"seerr-harbor-pull": "/homelab/harbor/proxy-ghcr-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"langfuse": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
		},
		"adventurelog": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"dawarich": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
		},
		"immich": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"fleet": {"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password"},
		"cert-manager": {"harbor-proxy-quay-pull": "/homelab/harbor/proxy-quay-pull-password"},
		"ai": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"affine": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
		},
		"automation": {
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
			"harbor-proxy-ghcr-pull": "/homelab/harbor/proxy-ghcr-pull-password",
			"harbor-proxy-quay-pull": "/homelab/harbor/proxy-quay-pull-password",
		},
		"public-tunnel": {
			"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password",
		},
		"tailscale": {"harbor-proxy-dockerhub-pull": "/homelab/harbor/proxy-dockerhub-pull-password"},
		"tailnet-dns": {"harbor-proxy-codeberg-pull": "/homelab/harbor/proxy-codeberg-pull-password"},
		"argocd": {
			"harbor-codeberg-helm-credentials": "/homelab/harbor/proxy-codeberg-pull-password",
			"harbor-homelab-pull": "/homelab/harbor/robot-pull-password",
			"harbor-proxy-codeberg-pull": "/homelab/harbor/proxy-codeberg-pull-password",
			"harbor-proxy-dhi-pull": "/homelab/harbor/proxy-dhi-pull-password",
			"harbor-proxy-dhi-scan": "/homelab/harbor/proxy-dhi-scan-password",
			"harbor-proxy-k8s-pull": "/homelab/harbor/proxy-k8s-pull-password",
		},
	}
	pull_keys := {parameter |
		parameter := readers[namespace][name]
		input.spec.target.name == name
		secret_type := object.get({
			"harbor-codeberg-helm-credentials": "Opaque",
			"harbor-proxy-dhi-scan": "Opaque",
		}, name, "kubernetes.io/dockerconfigjson")
		input.spec.target.template.type == secret_type
		input.spec.secretStoreRef == {"kind": "ClusterSecretStore", "name": "aws-ssm"}
		count(input.spec.data) == 1
		input.spec.data[0].secretKey == "password"
		count(object.get(input.spec, "dataFrom", [])) == 0
	}
	allowed := external_secret_allowed_prefixes[namespace] | pull_keys
	key := external_secret_remote_keys(input)[_]
	not remote_ref_key_allowed(key, allowed)
	not codex_signer_secret_key(key)
	not adguard_secret_key(key)
	not shelfmark_scoped_secret_key(key)
	msg := sprintf("ExternalSecret %q in namespace %q references SSM key %q outside its allowed application prefixes", [name, namespace, key])
}

deny contains msg if {
	input.kind == "ExternalSecret"
	metadata := object.get(input, "metadata", {})
	namespace := object.get(metadata, "namespace", "default")
	not external_secret_allowed_prefixes[namespace]
	name := object.get(metadata, "name", "<unknown>")
	msg := sprintf("ExternalSecret %q uses ClusterSecretStore in namespace %q without an approved SSM prefix policy", [name, namespace])
}

deny contains msg if {
	input.kind == "ExternalSecret"
	metadata := object.get(input, "metadata", {})
	item := object.get(object.get(input, "spec", {}), "dataFrom", [])[_]
	find := object.get(item, "find", {})
	count(find) > 0
	path := object.get(find, "path", "")
	count(trim(path, " ")) == 0
	name := object.get(metadata, "name", "<unknown>")
	namespace := object.get(metadata, "namespace", "default")
	msg := sprintf("ExternalSecret %q in namespace %q uses dataFrom.find without a scoped SSM path", [name, namespace])
}

remote_ref_key_allowed(key, allowed) if {
	some allowed_key in allowed
	endswith(allowed_key, "/")
	startswith(key, allowed_key)
}

remote_ref_key_allowed(key, allowed) if {
	key in allowed
}

external_secret_remote_keys(secret) := keys if {
	spec := object.get(secret, "spec", {})
	data_keys := [key |
		item := object.get(spec, "data", [])[_]
		key := object.get(object.get(item, "remoteRef", {}), "key", "")
		key != ""
	]
	extract_keys := [key |
		item := object.get(spec, "dataFrom", [])[_]
		key := object.get(object.get(item, "extract", {}), "key", "")
		key != ""
	]
	find_keys := [key |
		item := object.get(spec, "dataFrom", [])[_]
		key := object.get(object.get(item, "find", {}), "path", "")
		key != ""
	]
	keys := array.concat(array.concat(data_keys, extract_keys), find_keys)
}

codex_signer_secret_key(key) if {
	input.metadata.namespace == "automation"
	input.metadata.name == "codex-cloud-signer"
	key in {
		"/homelab/tailscale/codex-cloud-signer/auth-key",
		"/homelab/tailscale/codex-cloud-signer/oauth-client-id",
		"/homelab/tailscale/codex-cloud-signer/oauth-client-secret",
		"/homelab/tailscale/codex-cloud-signer/webhook-secret",
	}
}

# Kuma state writers and readers share one high UID; only the bounded initial
# mount ownership command may be root. This also validates rendered Helm Pods.
kuma_pod_spec := input.spec.template.spec if {
	input.metadata.namespace == "monitoring"
	input.metadata.name in {"uptime-kuma", "uptime-kuma-first-backup-v1", "uptime-kuma-restore-verification-v1"}
	input.kind in {"Deployment", "Job"}
}

kuma_pod_spec := input.spec.jobTemplate.spec.template.spec if {
	input.metadata.namespace == "monitoring"
	input.metadata.name == "uptime-kuma-backup"
	input.kind == "CronJob"
}

deny contains "Kuma runtime identity must remain UID/GID/fsGroup 10001" if {
	spec := kuma_pod_spec
	some key in {"runAsUser", "runAsGroup", "fsGroup"}
	object.get(object.get(spec, "securityContext", {}), key, null) != 10001
}

deny contains "Kuma containers must inherit or preserve high runtime identity" if {
	spec := kuma_pod_spec
	non_ownership_init := [c | c := object.get(spec, "initContainers", [])[_]; c.name != "01-ownership"]
	containers := array.concat(object.get(spec, "containers", []), non_ownership_init)
	some container in containers
	some key in {"runAsUser", "runAsGroup"}
	object.get(object.get(container, "securityContext", {}), key, 10001) != 10001
}

deny contains "Kuma ownership init must only own the initial data mount root" if {
	spec := kuma_pod_spec
	some container in object.get(spec, "initContainers", [])
	container.name == "01-ownership"
	container.command != ["sh", "-ec", "chown 10001:10001 /app/data; chmod 0700 /app/data"]
}

adguard_secret_key(key) if {
	input.metadata.namespace == "automation"
	input.metadata.name == "adguard-config"
	key == "/homelab/adguard/admin-password"
}

deny contains "Pocket ID temporary enrollment route must stay retired" if {
	input.kind == "HTTPRoute"
	input.metadata.namespace == "pocket-id"
	input.metadata.name == "enrollment-ui"
}

shelfmark_scoped_secret_key(key) if {
	input.metadata.namespace == "media"
	name := input.metadata.name
	input.spec.target.name == name
	input.spec.secretStoreRef == {"kind": "ClusterSecretStore", "name": "aws-ssm"}
	count(object.get(input.spec, "dataFrom", [])) == 0
	expected := {
		"shelfmark-integration": {{"secretKey": field, "remoteRef": {"key": sprintf("/homelab/shelfmark/%s", [field])}} |
			some field in {"prowlarr-api-key", "deluge-web-password", "smtp-password"}
		},
		"shelfmark-hardcover": {
			# checkov:skip=CKV_SECRET_6: Public Hardcover target name and SSM path.
			{"secretKey": "hardcover-api-token", "remoteRef": {"key": "/homelab/shelfmark/hardcover-api-token"}},
		},
		"shelfmark-backup-certificates": {
			{"secretKey": "recipient.pem", "remoteRef": {"key": "/homelab/shelfmark/backup-recipient"}},
			# checkov:skip=CKV_SECRET_6: Both certificate entries specify public target names and SSM paths.
			{"secretKey": "signer.pem", "remoteRef": {"key": "/homelab/shelfmark/backup-signer"}},
		},
	}[name]
	{entry | some entry in input.spec.data} == expected
	some entry in expected
	key == entry.remoteRef.key
}
