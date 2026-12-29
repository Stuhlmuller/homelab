package main

import rego.v1

test_rejects_gateway_attached_non_octelium_external_route if {
	violations := deny with input as {
		"apiVersion": "networking.istio.io/v1",
		"kind": "VirtualService",
		"metadata": {"name": "exposed"},
		"spec": {
			"hosts": ["exposed.example.com"],
			"gateways": ["istio-system/external-gateway"],
		},
	}
	some msg in violations
	contains(msg, "must declare homelab.rst.io/access-plane=octelium")
}

test_allows_private_media_gateways if {
	every name in {"seerr", "pinchflat"} {
		violations := deny with input as private_gateway_fixture(name, "media", name)
		count(violations) == 0
	}
}

test_media_gateways_require_reviewed_parameters if {
	every name in {"seerr", "pinchflat"} {
		violations := deny with input as private_gateway_fixture(name, "media", "different-proxy")
		some msg in violations
		contains(msg, "must declare homelab.rst.io/access-plane=octelium")
	}
}

test_allows_seerr_tailscale_service_without_nodeports if {
	violations := deny with input as seerr_proxy_fixture("tailscale", false)
	count(violations) == 0
}

test_messaging_proxies_leave_local_storage_node_available if {
	every name in {"element", "matrix"} {
		deployment := tailnet_envoy_deployment(name).envoyDeployment
		deployment.container.resources.requests == {"cpu": "50m", "memory": "32Mi"}
		deployment.strategy.rollingUpdate == {"maxSurge": 0, "maxUnavailable": 1}
		affinity := deployment.pod.affinity.nodeAffinity
		affinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms[0].matchExpressions[0] == {
			"key": "kubernetes.io/hostname",
			"operator": "NotIn",
			"values": ["zimaboard-1"],
		}
	}
}

test_tailnet_proxy_resource_requests if {
	every name in {"dawarich", "freqtrade", "home-assistant", "maintainerr", "openclaw", "pinchflat", "prowlarr", "seerr"} {
		tailnet_envoy_deployment(name).envoyDeployment.container.resources.requests == {"cpu": "50m", "memory": "96Mi"}
	}
	every name in {"adguard-admin", "affine", "immich", "langfuse", "litellm", "pocket-id", "sonarr"} {
		tailnet_envoy_deployment(name).envoyDeployment.container.resources.requests == {"cpu": "50m", "memory": "64Mi"}
	}
	every name in {"harbor", "n8n", "unverified"} {
		tailnet_envoy_deployment(name).envoyDeployment.container.resources.requests == {"cpu": "90m", "memory": "96Mi"}
	}
}

test_tailnet_proxy_pod_profiles if {
	every name in {"adguard-admin", "affine", "dawarich", "deluge", "freqtrade", "grafana", "harbor", "home-assistant", "maintainerr", "openclaw", "pinchflat", "pocket-id", "prowlarr", "radarr"} {
		tailnet_envoy_pod(name) == portable_proxy_pod
	}
	tailnet_envoy_pod("unverified") == ambient_proxy_pod
}

test_rejects_unreviewed_seerr_pod_profile if {
	some pod in {ambient_proxy_pod, portable_proxy_pod}
	pod != seerr_proxy_pod
	proxy := seerr_proxy_fixture("tailscale", false) with seerr_proxy_pod as pod
	violations := deny with input as proxy
	some msg in violations
	contains(msg, "match the reviewed Pod labels")
}

test_rejects_seerr_proxy_with_nodeports_or_other_class if {
	every service in [{"class": "tailscale", "nodeports": true}, {"class": "other", "nodeports": false}] {
		violations := deny with input as seerr_proxy_fixture(service.class, service.nodeports)
		some msg in violations
		contains(msg, "standalone Tailscale LoadBalancer without NodePorts")
	}
}

test_rejects_shadowing_the_parent_envoy_image if {
	proxy := seerr_proxy_fixture("tailscale", false)
	every patch in [
		{"mergeType": "Replace"},
		{"provider": {"kubernetes": {"envoyDeployment": {"container": {"image": "example.org/envoy:latest"}}}}},
	] {
		violations := deny with input as object.union(proxy, {"spec": patch})
		some msg in violations
		contains(msg, "standalone Tailscale LoadBalancer without NodePorts")
	}
}

test_rejects_seerr_proxy_without_loadbalancer if {
	violations := deny with input as {"kind": "EnvoyProxy", "metadata": {"name": "seerr", "namespace": "media"}}
	some msg in violations
	contains(msg, "standalone Tailscale LoadBalancer without NodePorts")
}

test_affine_gateway_is_namespace_scoped if {
	allowed := deny with input as private_gateway_fixture("affine", "affine", "affine")
	count(allowed) == 0
	rejected := deny with input as private_gateway_fixture("affine", "media", "affine")
	some msg in rejected
	contains(msg, "must declare homelab.rst.io/access-plane=octelium")
}

private_gateway_fixture(name, namespace, parameters_name) := {
	"apiVersion": "gateway.networking.k8s.io/v1",
	"kind": "Gateway",
	"metadata": {
		"name": name,
		"namespace": namespace,
		"annotations": {"homelab.rst.io/access-plane": "tailscale"},
	},
	"spec": {
		"gatewayClassName": "envoy-gateway",
		"infrastructure": {"parametersRef": {
			"group": "gateway.envoyproxy.io",
			"kind": "EnvoyProxy",
			"name": parameters_name,
		}},
		"listeners": [{
			"name": "https",
			"hostname": sprintf("%s.stinkyboi.com", [name]),
			"port": 443,
			"protocol": "HTTPS",
			"allowedRoutes": {"namespaces": {"from": "Same"}},
			"tls": {"mode": "Terminate", "certificateRefs": [{"name": sprintf("%s-gateway-tls", [name]), "kind": "Secret", "group": ""}]},
		}],
	},
}

ambient_proxy_pod := {"labels": {"istio.io/dataplane-mode": "ambient"}}

portable_proxy_pod := {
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

seerr_proxy_pod := portable_proxy_pod

seerr_proxy_fixture(load_balancer_class, nodeports) := {
	"apiVersion": "gateway.envoyproxy.io/v1alpha1",
	"kind": "EnvoyProxy",
	"metadata": {"name": "seerr", "namespace": "media"},
	"spec": {"mergeType": "JSONMerge", "provider": {
		"type": "Kubernetes",
		"kubernetes": {
			"envoyDeployment": {
				"pod": seerr_proxy_pod,
				"container": {"resources": {"requests": {"cpu": "50m", "memory": "96Mi"}}},
			},
			"envoyService": {
				"name": "seerr-tailnet",
				"labels": {"homelab.rst.io/private-dns": "approved"},
				"type": "LoadBalancer",
				"loadBalancerClass": load_balancer_class,
				"allocateLoadBalancerNodePorts": nodeports,
				"annotations": {
					"tailscale.com/hostname": "homelab-seerr",
					"coredns.io/hostname": "seerr.stinkyboi.com",
					"tailscale.com/proxy-class": "harbor-proxy",
					"tailscale.com/tags": "tag:homelab-ingress",
				},
			},
		},
	}},
}

test_allows_internal_istio_egress_waypoint if {
	violations := deny with input as internal_waypoint_fixture("ClusterIP", "HBONE")
	count(violations) == 0
}

test_rejects_public_istio_egress_gateway if {
	violations := deny with input as internal_waypoint_fixture("LoadBalancer", "HBONE")
	some msg in violations
	contains(msg, "must declare homelab.rst.io/access-plane=octelium")
}

test_rejects_http_listener_on_istio_egress_waypoint if {
	violations := deny with input as internal_waypoint_fixture("ClusterIP", "HTTP")
	some msg in violations
	contains(msg, "must declare homelab.rst.io/access-plane=octelium")
}

internal_waypoint_fixture(service_type, protocol) := {
	"apiVersion": "gateway.networking.k8s.io/v1",
	"kind": "Gateway",
	"metadata": {
		"name": "waypoint",
		"namespace": "istio-egress",
		"annotations": {"networking.istio.io/service-type": service_type},
	},
	"spec": {
		"gatewayClassName": "istio-waypoint",
		"listeners": [{"name": "mesh", "port": 15008, "protocol": protocol}],
	},
}

test_allows_mesh_only_internal_route if {
	violations := deny with input as {
		"apiVersion": "networking.istio.io/v1",
		"kind": "VirtualService",
		"metadata": {"name": "internal-mesh"},
		"spec": {
			"hosts": ["backend.default.svc.cluster.local"],
			"gateways": ["mesh"],
		},
	}
	count(violations) == 0
}

test_allows_gatewayless_internal_route if {
	violations := deny with input as {
		"apiVersion": "networking.istio.io/v1",
		"kind": "VirtualService",
		"metadata": {"name": "internal-default-mesh"},
		"spec": {"hosts": ["backend.default.svc.cluster.local"]},
	}
	count(violations) == 0
}

test_allows_explicit_discovery_ingress if {
	violations := deny with input as {
		"apiVersion": "networking.k8s.io/v1",
		"kind": "Ingress",
		"metadata": {"name": "compass-discovery"},
		"spec": {
			"ingressClassName": "compass-discovery",
			"rules": [{"host": "exposed.example.com"}],
		},
	}
	count(violations) == 0
}

test_rejects_hooked_cordium_bootstrap_application if {
	resource := cordium_bootstrap_app("1", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium-bootstrap", 0)
	resource_with_hook := object.union(resource, {"metadata": object.union(resource.metadata, {"annotations": object.union(resource.metadata.annotations, {"argocd.argoproj.io/hook": "PostSync"})})})
	violations := deny with input as resource_with_hook
	some msg in violations
	contains(msg, "must be a normal resource")
}

test_rejects_early_cordium_bootstrap_application if {
	resource := cordium_bootstrap_app("0", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium-bootstrap", 0)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "parent Sync wave 1")
}

test_rejects_orphaning_cordium_bootstrap_application if {
	resource := cordium_bootstrap_app("1", [], "clusters/homelab/apps/cordium-bootstrap", 0)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must cascade tracked bootstrap resources")
}

test_rejects_shared_cordium_bootstrap_source if {
	resource := cordium_bootstrap_app("1", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium", 0)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must isolate the bootstrap source path")
}

test_allows_isolated_cordium_bootstrap_application if {
	resource := cordium_bootstrap_app("1", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium-bootstrap", 0)
	violations := deny with input as resource
	count(violations) == 0
}

test_rejects_retried_cordium_bootstrap_application if {
	resource := cordium_bootstrap_app("1", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium-bootstrap", 5)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must disable retries")
}

test_rejects_auto_sync_during_cordium_recovery if {
	resource := cordium_bootstrap_app("1", ["resources-finalizer.argocd.argoproj.io"], "clusters/homelab/apps/cordium-bootstrap", 0)
	unsafe := object.union(resource, {"spec": object.union(resource.spec, {"syncPolicy": object.union(resource.spec.syncPolicy, {"automated": {"enabled": true}})})})
	violations := deny with input as unsafe
	some msg in violations
	contains(msg, "automated sync paused")
}

test_rejects_persistent_cordium_genesis_identity if {
	resource := cordium_bootstrap_identity({})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must be a PostSync hook")
}

test_allows_ephemeral_cordium_genesis_identity if {
	resource := cordium_bootstrap_identity({
		"argocd.argoproj.io/hook": "PostSync",
		"argocd.argoproj.io/hook-delete-policy": "BeforeHookCreation",
		"argocd.argoproj.io/sync-wave": "-1",
	})
	violations := deny with input as resource
	count(violations) == 0
}

test_rejects_presync_cordium_genesis_identity if {
	resource := cordium_bootstrap_identity({
		"argocd.argoproj.io/hook": "PreSync",
		"argocd.argoproj.io/hook-delete-policy": "BeforeHookCreation",
		"argocd.argoproj.io/sync-wave": "-1",
	})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must be a PostSync hook")
}

test_rejects_late_cordium_genesis_identity if {
	resource := cordium_bootstrap_identity({
		"argocd.argoproj.io/hook": "PostSync",
		"argocd.argoproj.io/hook-delete-policy": "BeforeHookCreation",
		"argocd.argoproj.io/sync-wave": "0",
	})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "PostSync wave -1")
}

test_rejects_unscoped_cordium_cleanup_role if {
	resource := cordium_cleanup_role({
		"apiGroups": ["rbac.authorization.k8s.io"],
		"resources": ["clusterroles", "clusterrolebindings"],
		"verbs": ["delete"],
	})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "may only delete the named cordium-genesis")
}

test_rejects_cordium_cleanup_role_with_create if {
	resource := cordium_cleanup_role({
		"apiGroups": ["rbac.authorization.k8s.io"],
		"resources": ["clusterroles", "clusterrolebindings"],
		"resourceNames": ["cordium-genesis"],
		"verbs": ["delete", "create"],
	})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "may only delete the named cordium-genesis")
}

test_allows_named_cordium_cleanup_role if {
	resource := cordium_cleanup_role({
		"apiGroups": ["rbac.authorization.k8s.io"],
		"resources": ["clusterroles", "clusterrolebindings"],
		"resourceNames": ["cordium-genesis"],
		"verbs": ["delete"],
	})
	violations := deny with input as resource
	count(violations) == 0
}

test_rejects_early_cordium_cleanup_job if {
	resource := cordium_cleanup_job("PostSync,SyncFail", "BeforeHookCreation,HookSucceeded", "0", true)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "wave 1")
}

test_rejects_success_only_cordium_cleanup_job if {
	resource := cordium_cleanup_job("PostSync", "BeforeHookCreation,HookSucceeded", "1", true)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "both PostSync and SyncFail")
}

test_rejects_nonrepeatable_cordium_cleanup_job if {
	resource := cordium_cleanup_job("PostSync,SyncFail", "HookSucceeded", "1", true)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "BeforeHookCreation,HookSucceeded")
}

test_rejects_unauthenticated_cordium_cleanup_job if {
	resource := cordium_cleanup_job("PostSync,SyncFail", "BeforeHookCreation,HookSucceeded", "1", false)
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must mount its dedicated ServiceAccount token")
}

test_allows_fail_closed_cordium_cleanup_job if {
	resource := cordium_cleanup_job("PostSync,SyncFail", "BeforeHookCreation,HookSucceeded", "1", true)
	violations := deny with input as resource
	count(violations) == 0
}

test_rejects_unbounded_cordium_genesis_job if {
	resource := cordium_genesis_job({})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "must fail after 720 seconds")
}

test_allows_bounded_cordium_genesis_job if {
	resource := cordium_genesis_job({"activeDeadlineSeconds": 720})
	violations := deny with input as resource
	count(violations) == 0
}

cordium_bootstrap_app(wave, finalizers, path, retry_limit) := {
	"apiVersion": "argoproj.io/v1alpha1",
	"kind": "Application",
	"metadata": {
		"name": "cordium-bootstrap",
		"finalizers": finalizers,
		"annotations": {"argocd.argoproj.io/sync-wave": wave},
	},
	"spec": {
		"syncPolicy": {"retry": {"limit": retry_limit}, "automated": {"enabled": false}},
		"source": {
			"repoURL": "https://github.com/Stuhlmuller/homelab.git",
			"targetRevision": "main",
			"path": path,
		},
	},
}

cordium_bootstrap_identity(annotations) := {
	"apiVersion": "rbac.authorization.k8s.io/v1",
	"kind": "ClusterRole",
	"metadata": {
		"name": "cordium-genesis",
		"annotations": annotations,
	},
}

cordium_cleanup_role(rule) := {
	"apiVersion": "rbac.authorization.k8s.io/v1",
	"kind": "ClusterRole",
	"metadata": {"name": "cordium-genesis-cleanup"},
	"rules": [rule],
}

cordium_cleanup_job(hook, delete_policy, wave, automount) := {
	"apiVersion": "batch/v1",
	"kind": "Job",
	"metadata": {
		"name": "cordium-genesis-cleanup",
		"annotations": {
			"argocd.argoproj.io/hook": hook,
			"argocd.argoproj.io/hook-delete-policy": delete_policy,
			"argocd.argoproj.io/sync-wave": wave,
		},
	},
	"spec": {"template": {"spec": {
		"automountServiceAccountToken": automount,
		"serviceAccountName": "cordium-genesis-cleanup",
	}}},
}

cordium_genesis_job(spec) := {
	"apiVersion": "batch/v1",
	"kind": "Job",
	"metadata": {"name": "cordium-genesis"},
	"spec": spec,
}

harbor_public_secret(name, payload) := {
	"apiVersion": "v1", "kind": "Secret", "type": "Opaque",
	"metadata": {
		"name": name, "namespace": "harbor",
		"labels": {"app": "harbor", "chart": "harbor", "release": "harbor", "heritage": "Helm"},
	},
	"data": payload,
}

test_allows_only_exact_public_harbor_chart_secret_data if {
	every name, payload in harbor_public_secret_data {
		violations := deny with input as harbor_public_secret(name, payload)
		count(violations) == 0
	}
}

test_rejects_harbor_shell_with_credential_data if {
	every name, _ in harbor_public_secret_data {
		violations := deny with input as harbor_public_secret(name, {"password": base64.encode("sentinel")})
		some msg in violations
		contains(msg, "raw Kubernetes Secret")
	}
}

test_rejects_harbor_shell_with_string_data if {
	resource := object.union(harbor_public_secret("harbor-exporter", null), {"stringData": {"token": "sentinel"}})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "raw Kubernetes Secret")
}

test_rejects_public_harbor_settings_changed_to_registration_enabled if {
	payload := {"CONFIG_OVERWRITE_JSON": base64.encode(`{"auth_mode":"db_auth","self_registration":true,"project_creation_restriction":"adminonly"}`)}
	violations := deny with input as harbor_public_secret("harbor-core", payload)
	some msg in violations
	contains(msg, "raw Kubernetes Secret")
}

test_rejects_harbor_shell_from_another_namespace if {
	resource := harbor_public_secret("harbor-exporter", null)
	changed := object.union(resource, {"metadata": object.union(resource.metadata, {"namespace": "default"})})
	violations := deny with input as changed
	some msg in violations
	contains(msg, "raw Kubernetes Secret")
}

test_rejects_unlisted_harbor_secret if {
	violations := deny with input as harbor_public_secret("harbor-secrets", null)
	some msg in violations
	contains(msg, "raw Kubernetes Secret")
}

reviewed_callback := {
	"apiVersion": "networking.k8s.io/v1",
	"kind": "Ingress",
	"metadata": {
		"name": "n8n-webhook",
		"namespace": "traefik",
		"annotations": {
			"tailscale.com/funnel": "true",
			"tailscale.com/tags": "tag:homelab-funnel",
			"homelab.rst.io/access-plane": "tailscale",
			"homelab.rst.io/public-callback": "true",
			"homelab.rst.io/public-callback-reviewed": "true",
			"homelab.rst.io/public-callback-purpose": "Path-limited n8n webhooks",
		},
	},
	"spec": {
		"ingressClassName": "tailscale",
		"defaultBackend": {"service": {"name": "traefik-funnel", "port": {"number": 8080}}},
		"tls": [{"hosts": ["n8n-webhook"]}],
	},
}

test_allows_reviewed_funnel_callback if {
	violations := deny with input as reviewed_callback
	count(violations) == 0
}

test_allows_bulldozer_funnel_callback if {
	resource := object.union(reviewed_callback, {"metadata": object.union(reviewed_callback.metadata, {"name": "bulldozer-hook"}), "spec": object.union(reviewed_callback.spec, {"tls": [{"hosts": ["bulldozer-hook"]}]})})
	violations := deny with input as resource
	count(violations) == 0
}

test_rejects_funnel_to_private_entrypoint if {
	resource := object.union(reviewed_callback, {"spec": object.union(reviewed_callback.spec, {"defaultBackend": {"service": {"name": "traefik-private", "port": {"number": 443}}}})})
	violations := deny with input as resource
	some msg in violations
	contains(msg, "Funnel is restricted")
}

test_rejects_unreviewed_funnel_annotation if {
	violations := deny with input as {
		"kind": "Service",
		"metadata": {"name": "fleet", "annotations": {"tailscale.com/funnel": "true"}},
	}
	some msg in violations
	contains(msg, "Funnel is restricted")
}

mastodon_secret(key) := {
	"apiVersion": "external-secrets.io/v1",
	"kind": "ExternalSecret",
	"metadata": {"name": "mastodon-datastores", "namespace": "mastodon"},
	"spec": {
		"secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
		"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
	},
}

test_allows_mastodon_owned_credentials if {
	violations := deny with input as mastodon_secret("/homelab/mastodon/postgres-password")
	count(violations) == 0
}

test_argocd_can_read_only_harbor_pull_robot_password if {
	allowed := deny with input as workload_secret("argocd", "/homelab/harbor/mirror-robot-pull-password")
	count(allowed) == 0
	denied := deny with input as workload_secret("argocd", "/homelab/harbor/mirror-robot-push-password")
	some msg in denied
	contains(msg, "outside its allowed application prefixes")
}

test_agentbox_pilots_can_read_only_their_exact_project_pull_password if {
	every namespace in {"agentbox-pilot-a", "agentbox-pilot-b"} {
		allowed := deny with input as workload_secret(namespace, "/homelab/harbor/agentbox-robot-pull-password")
		count(allowed) == 0
		every key in {"/homelab/harbor/agentbox-robot-push-password", "/homelab/harbor/robot-pull-password", "/homelab/harbor/robot-push-password", "/homelab/harbor/agentbox-robot-pull-password/other", "/homelab/harbor/agentbox-robot-pull-password-extra"} {
			denied := deny with input as workload_secret(namespace, key)
			some msg in denied
			contains(msg, "outside its allowed application prefixes")
		}
	}
}

test_rejects_mastodon_reading_another_workload_secret if {
	violations := deny with input as mastodon_secret("/homelab/fleet/mysql-root-password")
	some msg in violations
	contains(msg, "outside its allowed application prefixes")
}

renovate_secret(key) := {
	"apiVersion": "external-secrets.io/v1",
	"kind": "ExternalSecret",
	"metadata": {"name": "renovate", "namespace": "automation"},
	"spec": {
		"secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
		"data": [{"secretKey": "credential", "remoteRef": {"key": key}}],
	},
}

test_allows_only_declared_renovate_app_keys if {
	issuer_violations := deny with input as renovate_secret("/homelab/renovate/github-app/issuer-id")
	count(issuer_violations) == 0
	key_violations := deny with input as renovate_secret("/homelab/renovate/github-app/private-key")
	count(key_violations) == 0
	violations := deny with input as renovate_secret("/homelab/renovate/github-app/other-key")
	some msg in violations
	contains(msg, "outside its allowed application prefixes")
}

test_allows_codex_funnel_callback if {
	resource := object.union(reviewed_callback, {"metadata": object.union(reviewed_callback.metadata, {"name": "codex-signer"}), "spec": object.union(reviewed_callback.spec, {"tls": [{"hosts": ["codex-signer"]}]})})
	violations := deny with input as resource
	count(violations) == 0
}

codex_signer_secret(key) := object.union(renovate_secret(key), {"metadata": {"name": "codex-cloud-signer", "namespace": "automation"}})

adguard_secret(key) := object.union(renovate_secret(key), {"metadata": {"name": "adguard-config", "namespace": "automation"}})

test_adguard_credential_is_exact_and_bound_to_its_secret if {
	allowed := deny with input as adguard_secret("/homelab/adguard/admin-password")
	count(allowed) == 0
	every key in {"/homelab/adguard/", "/homelab/adguard/admin-password-extra", "/homelab/tailscale/codex-cloud-signer/auth-key"} {
		violations := deny with input as adguard_secret(key)
		some msg in violations
		contains(msg, "outside its allowed application prefixes")
	}
	wrong_secret := deny with input as renovate_secret("/homelab/adguard/admin-password")
	some msg in wrong_secret
	contains(msg, "outside its allowed application prefixes")
}

test_codex_signer_reads_only_four_exact_runtime_credentials if {
	every suffix in {"auth-key", "oauth-client-id", "oauth-client-secret", "webhook-secret"} {
		violations := deny with input as codex_signer_secret(concat("", ["/homelab/tailscale/codex-cloud-signer/", suffix]))
		count(violations) == 0
	}
	every suffix in {"cloud-auth-key", "auth-key-extra", "oauth-client-secret/other"} {
		violations := deny with input as codex_signer_secret(concat("", ["/homelab/tailscale/codex-cloud-signer/", suffix]))
		some msg in violations
		contains(msg, "outside its allowed application prefixes")
	}
	violations := deny with input as renovate_secret("/homelab/tailscale/codex-cloud-signer/webhook-secret")
	some msg in violations
	contains(msg, "outside its allowed application prefixes")
}

test_immich_database_secrets_are_exact_and_namespace_scoped if {
	every key in {"/homelab/immich/postgres-admin-password", "/homelab/immich/postgres-app-password"} {
		allowed := deny with input as workload_secret("immich", key)
		count(allowed) == 0
		wrong_namespace := deny with input as workload_secret("ai", key)
		some namespace_msg in wrong_namespace
		contains(namespace_msg, "outside its allowed application prefixes")
	}
	wrong_key := deny with input as workload_secret("immich", "/homelab/immich/postgres-app-password-extra")
	some key_msg in wrong_key
	contains(key_msg, "outside its allowed application prefixes")
}

test_pocket_id_secrets_are_exact_and_namespace_scoped if {
	every key in {"/homelab/pocket-id/postgres-admin-password", "/homelab/pocket-id/postgres-app-password", "/homelab/pocket-id/encryption-key"} {
		allowed := deny with input as workload_secret("pocket-id", key)
		count(allowed) == 0
		wrong_namespace := deny with input as workload_secret("ai", key)
		some namespace_msg in wrong_namespace
		contains(namespace_msg, "outside its allowed application prefixes")
	}
	wrong_key := deny with input as workload_secret("pocket-id", "/homelab/pocket-id/postgres-app-password-extra")
	some key_msg in wrong_key
	contains(key_msg, "outside its allowed application prefixes")
}

test_sure_secrets_are_exact_and_namespace_scoped if {
	every key in {"/homelab/sure/postgres-admin-password", "/homelab/sure/postgres-app-password", "/homelab/sure/secret-key-base"} {
		allowed := deny with input as workload_secret("sure", key)
		count(allowed) == 0
		wrong_namespace := deny with input as workload_secret("ai", key)
		some namespace_msg in wrong_namespace
		contains(namespace_msg, "outside its allowed application prefixes")
	}
	wrong_key := deny with input as workload_secret("sure", "/homelab/sure/postgres-app-password-extra")
	some key_msg in wrong_key
	contains(key_msg, "outside its allowed application prefixes")
}

test_uptime_kuma_secret_is_exact_and_monitoring_only if {
	allowed := deny with input as workload_secret("monitoring", "/homelab/uptime-kuma/admin-password")
	count(allowed) == 0
	wrong_key := deny with input as workload_secret("monitoring", "/homelab/uptime-kuma/other-password")
	some key_msg in wrong_key
	contains(key_msg, "outside its allowed application prefixes")
	wrong_namespace := deny with input as workload_secret("ai", "/homelab/uptime-kuma/admin-password")
	some namespace_msg in wrong_namespace
	contains(namespace_msg, "outside its allowed application prefixes")
}

test_homepage_can_read_only_its_exact_harbor_ghcr_pull_password if {
	allowed := deny with input as workload_secret("monitoring", "/homelab/harbor/proxy-ghcr-pull-password")
	count(allowed) == 0
	every key in {
		"/homelab/harbor/proxy-ghcr-pull-password-extra",
		"/homelab/harbor/proxy-ghcr-pull-password/other",
		"/homelab/harbor/proxy-dockerhub-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		denied := deny with input as workload_secret("monitoring", key)
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	denied := deny with input as workload_secret("ai", "/homelab/harbor/proxy-ghcr-pull-password")
	some msg in denied
	contains(msg, "outside its allowed application prefixes")
}

test_argocd_can_read_only_its_exact_proxy_reader_parameters if {
	every key in {
		"/homelab/harbor/proxy-dockerhub-pull-password",
		"/homelab/harbor/proxy-ghcr-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		allowed := deny with input as workload_secret("argocd", key)
		count(allowed) == 0
	}
	every key in {
		"/homelab/harbor/proxy-codeberg-pull-password",
		"/homelab/harbor/proxy-dockerhub-pull-password-extra",
		"/homelab/harbor/proxy-dockerhub-pull-password/other",
		"/homelab/harbor/robot-pull-password",
		"/homelab/harbor/proxy-unknown-pull-password",
	} {
		denied := deny with input as workload_secret("argocd", key)
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	every key in {
		"/homelab/harbor/proxy-codeberg-pull-password",
		"/homelab/harbor/proxy-dockerhub-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		every namespace in {"monitoring", "ai", "automation"} {
			denied := deny with input as workload_secret(namespace, key)
			some msg in denied
			contains(msg, "outside its allowed application prefixes")
		}
	}
}

test_codeberg_parameter_is_bound_to_named_readers if {
	key := "/homelab/harbor/proxy-codeberg-pull-password"
	every identity in [
		["argocd", "harbor-codeberg-helm-credentials", "Opaque"],
		["argocd", "harbor-proxy-codeberg-pull", "kubernetes.io/dockerconfigjson"],
		["tailnet-dns", "harbor-proxy-codeberg-pull", "kubernetes.io/dockerconfigjson"],
	] {
		reader := object.union(workload_secret(identity[0], key), {
			"metadata": {"name": identity[1]},
			"spec": {
				"target": {"name": identity[1], "template": {"type": identity[2]}},
				"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
			},
		})
		allowed := deny with input as reader
		count(allowed) == 0
		every change in [
			{"metadata": {"namespace": "automation"}},
			{"metadata": {"name": "other"}},
			{"spec": {"target": {"name": "other"}}},
			{"spec": {"target": {"template": {"type": "kubernetes.io/basic-auth"}}}},
			{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": concat("", [key, "-extra"])}}]}},
		] {
			denied := deny with input as object.union(reader, change)
			some msg in denied
			contains(msg, "outside its allowed application prefixes")
		}
	}
}

test_argocd_dhi_scan_reader_has_one_secret_name_and_type if {
	name := "harbor-proxy-dhi-scan"
	key := "/homelab/harbor/proxy-dhi-scan-password"
	reader := object.union(workload_secret("argocd", key), {
		"metadata": {"namespace": "argocd", "name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "Opaque"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	wrong_target := object.union(reader, {"spec": {"target": {"name": "other"}}})
	denied := deny with input as wrong_target
	some msg in denied
	contains(msg, "outside its allowed application prefixes")
}

test_image_updater_owned_reader_is_bound_to_one_secret if {
	name := "harbor-homelab-pull"
	key := "/homelab/harbor/robot-pull-password"
	publisher := "/homelab/harbor/robot-push-password"
	reader := object.union(workload_secret("argocd", key), {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"namespace": "automation"}},
		{"metadata": {"name": "other"}},
		{"spec": {"target": {"name": "other"}}},
		{"spec": {"target": {"template": {"type": "Opaque"}}}},
		{"spec": {"secretStoreRef": {"name": "other"}}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": publisher}}]}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": concat("", [key, "/other"])}}]}},
	] {
		denied := deny with input as object.union(reader, change)
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_dockerhub_kubelet_reader_is_bound_to_one_secret if {
	every namespace in {"automation", "opengym"} {
		dockerhub_kubelet_reader_is_bound_to_one_secret(namespace)
	}
}

dockerhub_kubelet_reader_is_bound_to_one_secret(namespace) if {
	name := "harbor-proxy-dockerhub-pull"
	key := "/homelab/harbor/proxy-dockerhub-pull-password"
	base := workload_secret(namespace, key)
	reader := object.union(base, {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"namespace": "nofx"}},
		{"metadata": {"name": "other"}},
		{"spec": {"secretStoreRef": {"name": "other"}}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"target": {"name": "other"}}},
		{"spec": {"target": {"template": {"type": "Opaque"}}}},
	] {
		changed := object.union(reader, change)
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	every wrong_key in {
		concat("", [key, "-extra"]),
		concat("", [key, "/other"]),
		"/homelab/harbor/proxy-ghcr-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		changed := object.union(reader, {"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": wrong_key}}]}})
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_renovate_readers_are_bound_to_their_own_secrets if {
	every project, other in {"ghcr": "quay", "quay": "ghcr"} {
		renovate_reader_is_isolated(project, other)
	}
}

renovate_reader_is_isolated(project, other) if {
	name := sprintf("harbor-proxy-%s-pull", [project])
	key := sprintf("/homelab/harbor/proxy-%s-pull-password", [project])
	reader := object.union(workload_secret("automation", key), {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"namespace": "nofx"}},
		{"metadata": {"name": "renovate"}},
		{"spec": {"secretStoreRef": {"name": "other"}}},
		{"spec": {"secretStoreRef": {"kind": "SecretStore"}}},
		{"spec": {"data": [{"secretKey": "other", "remoteRef": {"key": key}}]}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": key}}, {"secretKey": "extra", "remoteRef": {"key": key}}]}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"target": {"name": "renovate"}}},
		{"spec": {"target": {"template": {"type": "Opaque"}}}},
	] {
		changed := object.union(reader, change)
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	every wrong_key in {
		concat("", [key, "-extra"]),
		concat("", [key, "/other"]),
		"/homelab/harbor/proxy-dockerhub-pull-password",
		sprintf("/homelab/harbor/proxy-%s-pull-password", [other]),
		"/homelab/harbor/robot-push-password",
	} {
		changed := object.union(reader, {"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": wrong_key}}]}})
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_seerr_ghcr_reader_is_bound_to_one_secret if {
	name := "seerr-harbor-pull"
	key := "/homelab/harbor/proxy-ghcr-pull-password"
	other_reader := "/homelab/harbor/proxy-quay-pull-password"
	reader := object.union(workload_secret("media", key), {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"name": "other"}},
		{"metadata": {"namespace": "ai"}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": other_reader}}]}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"target": {"name": "other"}}},
	] {
		changed := object.union(reader, change)
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_tailscale_dockerhub_reader_is_bound_to_one_secret if {
	name := "harbor-proxy-dockerhub-pull"
	key := "/homelab/harbor/proxy-dockerhub-pull-password"
	base := workload_secret("tailscale", key)
	reader := object.union(base, {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"namespace": "nofx"}},
		{"metadata": {"namespace": "cert-manager"}},
		{"metadata": {"name": "other"}},
		{"spec": {"secretStoreRef": {"name": "other"}}},
		{"spec": {"secretStoreRef": {"kind": "SecretStore"}}},
		{"spec": {"data": [{"secretKey": "other", "remoteRef": {"key": key}}]}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": key}}, {"secretKey": "extra", "remoteRef": {"key": key}}]}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"target": {"name": "other"}}},
		{"spec": {"target": {"template": {"type": "Opaque"}}}},
	] {
		changed := object.union(reader, change)
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	every wrong_key in {
		concat("", [key, "-extra"]),
		concat("", [key, "/other"]),
		"/homelab/harbor/robot-push-password",
		"/homelab/harbor/admin-password",
		"/homelab/harbor/proxy-ghcr-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		changed := object.union(reader, {"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": wrong_key}}]}})
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_public_tunnel_dockerhub_reader_is_bound_to_one_secret if {
	name := "harbor-proxy-dockerhub-pull"
	key := "/homelab/harbor/proxy-dockerhub-pull-password"
	base := workload_secret("public-tunnel", key)
	reader := object.union(base, {
		"metadata": {"name": name},
		"spec": {
			"target": {"name": name, "template": {"type": "kubernetes.io/dockerconfigjson"}},
			"data": [{"secretKey": "password", "remoteRef": {"key": key}}],
		},
	})
	allowed := deny with input as reader
	count(allowed) == 0
	every change in [
		{"metadata": {"namespace": "nofx"}},
		{"metadata": {"namespace": "cert-manager"}},
		{"metadata": {"name": "other"}},
		{"spec": {"secretStoreRef": {"name": "other"}}},
		{"spec": {"secretStoreRef": {"kind": "SecretStore"}}},
		{"spec": {"data": [{"secretKey": "other", "remoteRef": {"key": key}}]}},
		{"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": key}}, {"secretKey": "extra", "remoteRef": {"key": key}}]}},
		{"spec": {"dataFrom": [{"extract": {"key": key}}]}},
		{"spec": {"target": {"name": "other"}}},
		{"spec": {"target": {"template": {"type": "Opaque"}}}},
	] {
		changed := object.union(reader, change)
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
	every wrong_key in {
		concat("", [key, "-extra"]),
		concat("", [key, "/other"]),
		"/homelab/harbor/robot-push-password",
		"/homelab/harbor/admin-password",
		"/homelab/harbor/proxy-ghcr-pull-password",
		"/homelab/harbor/proxy-quay-pull-password",
	} {
		changed := object.union(reader, {"spec": {"data": [{"secretKey": "password", "remoteRef": {"key": wrong_key}}]}})
		denied := deny with input as changed
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

test_retired_media_backup_secrets_are_denied if {
	every key in {"/homelab/media-backup/ca-certificate", "/homelab/media-backup/ca-private-key", "/homelab/media-backup/repository-password"} {
		denied := deny with input as workload_secret("media", key)
		some msg in denied
		contains(msg, "outside its allowed application prefixes")
	}
}

kuma_identity_fixture := {
	"kind": "Job", "metadata": {"name": "uptime-kuma-first-backup-v1", "namespace": "monitoring"},
	"spec": {"template": {"spec": {
		"securityContext": {"runAsUser": 10001, "runAsGroup": 10001, "fsGroup": 10001},
		"containers": [{"name": "backup", "securityContext": {}}],
	}}},
}

test_kuma_high_identity_and_mismatch_denial if {
	allowed := deny with input as kuma_identity_fixture
	count(allowed) == 0
	every key in {"runAsUser", "runAsGroup", "fsGroup"} {
		bad := json.patch(kuma_identity_fixture, [{"op": "replace", "path": sprintf("/spec/template/spec/securityContext/%s", [key]), "value": 1000}])
		violations := deny with input as bad
		"Kuma runtime identity must remain UID/GID/fsGroup 10001" in violations
	}
	bad_container := json.patch(kuma_identity_fixture, [{"op": "add", "path": "/spec/template/spec/containers/0/securityContext/runAsUser", "value": 0}])
	denied := deny with input as bad_container
	"Kuma containers must inherit or preserve high runtime identity" in denied
}

test_kuma_recursive_ownership_denied if {
	bad := json.patch(kuma_identity_fixture, [{"op": "add", "path": "/spec/template/spec/initContainers", "value": [{"name": "01-ownership", "command": ["sh", "-ec", "chown -R 10001:10001 /app/data"]}]}])
	denied := deny with input as bad
	"Kuma ownership init must only own the initial data mount root" in denied
}

test_rejects_retired_enrollment_route if {
	violations := deny with input as {
		"kind": "HTTPRoute",
		"metadata": {"namespace": "pocket-id", "name": "enrollment-ui"},
	}
	"Pocket ID temporary enrollment route must stay retired" in violations
}
workload_secret(namespace, key) := {
	"apiVersion": "external-secrets.io/v1",
	"kind": "ExternalSecret",
	"metadata": {"name": "oce", "namespace": namespace},
	"spec": {
		"secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
		"data": [{"secretKey": "value", "remoteRef": {"key": key}}],
	},
}

test_hardcover_token_is_bound_to_shelfmark_projection if {
	token := "/homelab/shelfmark/hardcover-api-token"
	projection := {
		"apiVersion": "external-secrets.io/v1",
		"kind": "ExternalSecret",
		"metadata": {"name": "shelfmark-hardcover", "namespace": "media"},
		"spec": {
			"secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-ssm"},
			"target": {"name": "shelfmark-hardcover"},
			"data": [{"secretKey": "hardcover-api-token", "remoteRef": {"key": token}}],
		},
	}
	allowed := deny with input as projection
	count(allowed) == 0
	wrong_target := json.patch(projection, [{"op": "replace", "path": "/spec/target/name", "value": "unrelated"}])
	violations := deny with input as wrong_target
	some msg in violations
	contains(msg, "outside its allowed application prefixes")
	wrong_path := json.patch(projection, [{"op": "replace", "path": "/spec/data/0/remoteRef/key", "value": concat("", [token, "-extra"])}])
	denied := deny with input as wrong_path
	some other_msg in denied
	contains(other_msg, "outside its allowed application prefixes")
}
