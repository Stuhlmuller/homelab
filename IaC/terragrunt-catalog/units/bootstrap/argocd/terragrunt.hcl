include "root" {
  path = find_in_parent_folders("root.hcl")
}

locals {
  root_config            = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  kubernetes_config_path = local.root_config.locals.kubernetes_config_path
  self_management_dir    = "${dirname(find_in_parent_folders("root.hcl"))}/../clusters/homelab/argocd/self-management"
  root_manifests = [
    for filename in ["appproject.yaml", "workloads-appproject.yaml", "application.yaml"] :
    yamldecode(file("${local.self_management_dir}/${filename}"))
  ]
  root_release_values = {
    itemTemplates = [{
      template = "{{ toYaml .manifest }}"
      items = [
        for manifest in local.root_manifests : {
          manifest = merge(manifest, {
            metadata = merge(manifest.metadata, {
              annotations = merge(manifest.metadata.annotations, {
                "helm.sh/resource-policy" = "keep"
              })
            })
          })
        }
      ]
    }]
  }
  oidc_sso_secret_name = "argocd-oidc-sso"
  oidc_sso_issuer      = "https://login.microsoftonline.com/2aee152b-5281-40d0-8f4b-60faf40514ab/v2.0"
  oidc_sso_admin_group = "argocd-admins"
  # Entra object ID for the existing rodman@stinkyboi.com administrator.
  # Argo CD v3 authorizes this immutable Dex federated user ID, not an email.
  oidc_sso_admin_entra_object_id = "08dfba7f-71ea-4eae-ae56-b3fb6cb2ad45"
  argocd_metrics = {
    enabled = true
  }
  ambient_pod_labels = {
    "istio.io/dataplane-mode" = "ambient"
  }
}

# Preserve the reviewed provider selection while using the pinned catalog module.
generate "provider_versions" {
  path      = "provider-versions_override.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "3.6.3"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "3.2.0"
    }
  }
}
EOF
}

generate "helm_provider" {
  path      = "helm-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "helm" {
  kubernetes = {
    config_path = pathexpand("${local.kubernetes_config_path}")
  }
}
EOF
}

generate "root_registration" {
  path      = "root-registration.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
# Resolve the public ref at apply time, after any controller upgrade.
# timestamp() defers the read even when the controller has no changes.
data "http" "registration_main" {
  count      = ${local.root_config.locals.hosted_apply ? 1 : 0}
  depends_on = [helm_release.this]
  url        = ${jsonencode(values.registration_ref_url)}
  request_headers = {
    "Cache-Control" = "no-cache"
    "X-Request-ID"  = timestamp()
  }
  request_timeout_ms = 15000
}

resource "helm_release" "root_registration" {
  depends_on = [helm_release.this]

  name           = "argocd-root-registration"
  namespace      = "argocd"
  repository     = "https://argoproj.github.io/argo-helm"
  chart          = "argocd-apps"
  version        = "2.0.5"
  take_ownership = true
  values         = [${jsonencode(yamlencode(local.root_release_values))}]

  lifecycle {
    precondition {
      condition = alltrue([
        for ref in data.http.registration_main :
        ref.status_code == 200 && try(
          jsondecode(ref.response_body).ref == ${jsonencode(values.registration_ref)} &&
          jsondecode(ref.response_body).object.sha == "${local.root_config.locals.apply_revision}",
          false
        )
      ])
      error_message = "Cannot confirm the reviewed commit is still main after the controller upgrade."
    }
  }
}
EOF
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/helm-release"
}

inputs = {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  chart_version    = "9.5.15"

  values = [
    yamlencode({
      global = {
        # GHSA-rq7v-q562-vwcq: patched Argo CD 3.4 release.
        # Keep the existing chart pin to avoid unrelated chart migration.
        image = {
          tag = "v3.4.14"
        }
        affinity = {
          nodeAffinity = {
            type = "hard"
            matchExpressions = [{
              key      = "kubernetes.io/hostname"
              operator = "NotIn"
              values   = ["zimaboard-2"]
            }]
          }
        }
      }

      configs = {
        cm = {
          url          = "https://argocd.stinkyboi.com"
          "dex.config" = <<-EOT
            connectors:
              - type: oidc
                id: oidc
                name: OIDC
                config:
                  issuer: ${local.oidc_sso_issuer}
                  clientID: ${format("$%s:clientID", local.oidc_sso_secret_name)}
                  clientSecret: ${format("$%s:clientSecret", local.oidc_sso_secret_name)}
                  userIDKey: oid
                  scopes:
                    - openid
                    - profile
                    - email
                  insecureSkipEmailVerified: true
                  insecureEnableGroups: true
          EOT
        }

        params = {
          annotations = {
            "argocd.argoproj.io/compare-options" = "IgnoreExtraneous"
            "argocd.argoproj.io/sync-options"    = "Prune=false"
          }
          "controller.sync.timeout.seconds" = "900"
          "server.insecure"                 = "true"
        }

        rbac = {
          "policy.default" = "role:readonly"
          "policy.csv"     = "g, ${local.oidc_sso_admin_group}, role:admin\ng, ${local.oidc_sso_admin_entra_object_id}, role:admin\n"
          scopes           = "[groups]"
        }
      }

      dex = {
        enabled   = true
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/dhi.io/dex"
          tag        = "2.46.1-debian13@sha256:4363d89c66d7bf90282df086b093f2e71ce4741a8fce135b4309753ffd23d211"
        }
        initImage = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
      }

      redisSecretInit = {
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
      }

      redis = {
        # DHI uses tini as its entrypoint. The chart supplies only server flags.
        extraArgs = ["redis-server"]
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/dhi.io/redis"
          tag        = "8.12.2-alpine3.24@sha256:3d918b0f1b549fa8ceb3da987d08bdbcc449a320e8a0943f887567de75f30db3"
        }
        automountServiceAccountToken = false
        serviceAccount = {
          create                       = true
          name                         = "argocd-redis"
          automountServiceAccountToken = false
        }
      }

      notifications = {
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
      }

      applicationSet = {
        podLabels = local.ambient_pod_labels
        # Single replica with leader election disabled. Avoid overlapping reconcilers.
        deploymentStrategy = {
          type = "Recreate"
        }
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
      }

      controller = {
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
        replicas            = 2
        podManagementPolicy = "Parallel"
        metrics             = local.argocd_metrics
        podAnnotations = {
          "homelab.stuhlmuller.dev/sync-timeout-revision" = "v2"
        }
      }

      repoServer = {
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
        # Reserve CPU for the full health check during concurrent manifest renders.
        resources = {
          requests = {
            cpu    = "600m"
            memory = "320Mi"
          }
        }
        metrics = local.argocd_metrics
      }

      server = {
        podLabels = local.ambient_pod_labels
        image = {
          repository = "harbor.stinkyboi.com/mirror/quay.io/argoproj/argocd"
        }
        service = {
          type = "ClusterIP"
        }
        metrics = local.argocd_metrics
      }
    })
  ]

  wait          = true
  wait_for_jobs = true
  timeout       = 600
}
