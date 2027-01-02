mock_provider "kubernetes" {}
variables {
  manifest = {
    apiVersion = "argoproj.io/v1alpha1"
    kind       = "Application"
    metadata   = { namespace = "argocd", name = "test" }
    spec       = { source = { path = "clusters/homelab/apps/test", helm = { releaseName = "test" } } }
  }
}

run "mirror" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias        = "app"
        image_name   = "harbor.stinkyboi.com/mirror/linuxserver/bazarr:latest"
        source_paths = ["clusters/homelab/apps/test/values.yaml"]
        force_update = true
        helm         = { name = "default.image.repository", tag = "default.image.tag" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.updateStrategy == "digest" &&
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret)
    )
    error_message = "Mirror requires anonymous digest access"
  }
}

run "proxy" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "app"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/linuxserver/bazarr:latest"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { name = "default.image.repository", tag = "default.image.tag" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.updateStrategy == "digest" &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-ghcr-pull")
    )
    error_message = "Proxy requires existing reader"
  }
}

run "normal_proxy" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "app"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/linuxserver/bazarr:latest"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        helm             = { name = "image.repository", tag = "image.tag" }
      }]
    }
  }
  assert {
    condition = (
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate) &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.updateStrategy == "digest" &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-ghcr-pull")
    )
    error_message = "Unforced proxy must not change"
  }
}

run "codeberg_proxy" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "k8s-gateway"
        image_name       = "harbor.stinkyboi.com/proxy-codeberg/k8s-gateway/k8s_gateway:1.9.0"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        helm             = { name = "image.repository", tag = "image.tag" }
      }]
    }
  }
  assert {
    condition     = local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-codeberg-pull")
    error_message = "Codeberg must use its own namespace-scoped proxy reader."
  }
}

run "normal_mirror" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias        = "app"
        image_name   = "harbor.stinkyboi.com/mirror/dhi.io/uptime-kuma:2-debian13"
        source_paths = ["clusters/homelab/apps/test/values.yaml"]
        helm         = { name = "image.repository", tag = "image.tag" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.updateStrategy == "digest" &&
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate) &&
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret)
    )
    error_message = "Unforced mirrors must explicitly select digest without requesting credentials"
  }
}

run "invalid_registry" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias        = "app"
        image_name   = "example.com/mirror/linuxserver/bazarr:latest"
        source_paths = ["clusters/homelab/apps/test/values.yaml"]
        force_update = true
        helm         = { name = "image.repository", tag = "image.tag" }
      }]
    }
  }
  expect_failures = [var.image_update]
}

run "legacy_proxy" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "app"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage:latest"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { spec = "image.ref" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-ghcr-pull")
    )
    error_message = "Legacy proxy lost force or reader"
  }
}

run "kustomize_proxy" {
  command = plan
  variables {
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata   = { namespace = "argocd", name = "test" }
      spec       = { source = { path = "clusters/homelab/apps/test", kustomize = {} } }
    }
    image_update = {
      paused = true
      images = [{
        alias            = "app"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/we-promise/sure:stable"
        source_paths     = ["clusters/homelab/apps/test/server.yaml"]
        use_proxy_reader = true
        force_update     = true
        kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/we-promise/sure" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.updateStrategy == "digest" &&
      local.image_updater_manifest.spec.commonUpdateSettings.ignoreTags[0] == "*"
    )
    error_message = "Kustomize discovery must preserve digest tracking and the pause."
  }
}

run "mismatched_kustomize_repository" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "app"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/we-promise/sure:stable"
        source_paths     = ["clusters/homelab/apps/test/server.yaml"]
        use_proxy_reader = true
        force_update     = true
        kustomize        = { name = "other" }
      }]
    }
  }
  expect_failures = [var.image_update]
}

run "private_dhi_and_signed_core" {
  command = plan
  variables {
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata   = { namespace = "argocd", name = "harbor" }
      spec       = { source = { path = "clusters/homelab/apps/harbor", helm = { releaseName = "harbor" } } }
    }
    image_update = {
      images = [for name, channel in { core = "homelab-harbor-core:stable", portal = "dhi/harbor-portal:2-debian13" } : {
        alias        = name
        image_name   = "harbor.stinkyboi.com/homelab/${channel}"
        source_paths = ["clusters/homelab/apps/harbor/values.yaml"]
        helm         = { name = "${name}.image.repository", tag = "${name}.image.tag" }
      }]
    }
  }
  assert {
    condition = (
      local.image_updater_manifest.spec.applicationRefs[0].images[0].imagesVerification.enabled &&
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[1].imagesVerification) &&
      alltrue([for image in local.image_updater_manifest.spec.applicationRefs[0].images :
        # checkov:skip=CKV_SECRET_6: Image Updater references the Harbor pull Secret by namespace and name.
        image.commonUpdateSettings.pullSecret == "pullsecret:argocd/harbor-homelab-pull" &&
        image.commonUpdateSettings.updateStrategy == "digest"
      ])
    )
    error_message = "Keep the project reader on both images and the local signature requirement on Core."
  }
}

run "split_registry_monitoring" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias        = "prometheus"
        image_name   = "harbor.stinkyboi.com/mirror/dhi.io/prometheus:3-debian13"
        source_paths = ["clusters/homelab/apps/test/values.yaml"]
        helm         = { tag = "prometheus.prometheusSpec.image.tag" }
      }]
    }
  }
  assert {
    condition     = keys(local.image_updater_manifest.spec.applicationRefs[0].images[0].manifestTargets.helm) == ["tag"]
    error_message = "A split image registry must retain the repository from chart values."
  }
}

run "wrapper_helm_ownership" {
  command = plan
  variables {
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata   = { namespace = "argocd", name = "example" }
      spec = {
        sources = [
          { repoURL = "https://example.org/repo", targetRevision = "main", path = "clusters/homelab/apps/example/identity-chart", helm = { valueFiles = ["../values.yaml"] } },
          { repoURL = "https://example.org/repo", targetRevision = "main", path = "clusters/homelab/apps/example" }
        ]
      }
    }
    image_update = {
      images = [{
        alias        = "web"
        image_name   = "harbor.stinkyboi.com/mirror/example/web:1"
        source_paths = ["clusters/homelab/apps/example/values.yaml"]
        helm         = { name = "web.image.repository", tag = "web.image.tag" }
      }]
    }
  }
  assert {
    condition = (
      contains(kubernetes_manifest.this.computed_fields, "spec.sources[0].helm.parameters") &&
      !kubernetes_manifest.this.field_manager[0].force_conflicts &&
      !can(local.application_manifest.spec.sources[0].helm.parameters) &&
      !can(local.application_manifest.spec.sources[1].helm)
    )
    error_message = "Leave only the wrapper's runtime parameters under controller ownership."
  }
}

run "preserve_values_directory" {
  command = plan
  variables {
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata   = { namespace = "argocd", name = "example" }
      spec = {
        sources = [
          { chart = "example", path = ".", helm = { valueFiles = ["$values/clusters/homelab/apps/example/values.yaml"] } },
          { repoURL = "https://example.org/repo", targetRevision = "main", path = ".", ref = "values", directory = { include = ".argocd-values-ref-placeholder.yaml" } },
          { repoURL = "https://example.org/repo", targetRevision = "main", path = "clusters/homelab/apps/example" }
        ]
      }
    }
    image_update = {
      images = [{
        alias        = "example"
        image_name   = "harbor.stinkyboi.com/mirror/example/web:1"
        source_paths = ["clusters/homelab/apps/example/values.yaml"]
        helm         = { name = "image.repository", tag = "image.tag" }
      }]
    }
  }
  assert {
    condition = (
      !can(local.application_manifest.spec.sources[1].directory.jsonnet) &&
      contains(kubernetes_manifest.this.computed_fields, "spec.sources[1].directory.jsonnet") &&
      contains(kubernetes_manifest.this.computed_fields, "spec.sources[0].helm.parameters") &&
      !kubernetes_manifest.this.field_manager[0].force_conflicts
    )
    error_message = "Do not add Jsonnet defaults or seize the atomic sources list during enrollment."
  }
}

run "operator_proxy_ownership" {
  command = plan
  variables {
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata   = { namespace = "argocd", name = "example" }
      spec = {
        sources = [
          { chart = "tailscale-operator", path = ".", helm = { valueFiles = ["$values/clusters/homelab/apps/tailscale/values.yaml"] } },
          { repoURL = "https://example.org/repo", targetRevision = "main", path = ".", ref = "values", directory = { include = ".argocd-values-ref-placeholder.yaml" } },
          { repoURL = "https://example.org/repo", targetRevision = "main", path = "clusters/homelab/apps/tailscale" },
          {
            repoURL        = "https://example.org/repo"
            targetRevision = "main"
            path           = "clusters/homelab/apps/tailscale/proxyclasses"
            helm = {
              releaseName = "tailscale-proxyclasses"
              valueFiles  = ["$values/clusters/homelab/apps/tailscale/values.yaml"]
            }
          }
        ]
      }
    }
    image_update = {
      images = [{
        alias        = "example"
        image_name   = "harbor.stinkyboi.com/mirror/example/web:1"
        source_paths = ["clusters/homelab/apps/tailscale/values.yaml"]
        helm         = { name = "proxyConfig.image.repository", tag = "proxyConfig.image.tag" }
      }]
    }
  }
  assert {
    condition = (
      !contains(kubernetes_manifest.this.computed_fields, "spec.sources[3].helm.parameters") &&
      contains(kubernetes_manifest.this.computed_fields, "spec.sources[1].directory.jsonnet") &&
      contains(kubernetes_manifest.this.computed_fields, "spec.sources[0].helm.parameters") &&
      !kubernetes_manifest.this.field_manager[0].force_conflicts
    )
    error_message = "Only the operator chart may receive proxy image parameters."
  }
}

run "webhook_certgen" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "webhook-certgen"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/jkroepke/kube-webhook-certgen:1.8.2"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { tag = "prometheusOperator.admissionWebhooks.patch.image.tag" }
        }, {
        alias            = "thanos"
        image_name       = "harbor.stinkyboi.com/proxy-dhi/thanos:0-debian13"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { tag = "prometheusOperator.thanosImage.tag" }
      }]
    }
  }
  assert {
    condition = (
      keys(local.image_updater_manifest.spec.applicationRefs[0].images[0].manifestTargets.helm) == ["tag"] &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-ghcr-pull") &&
      local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.forceUpdate &&
      local.image_updater_manifest.spec.applicationRefs[0].images[1].commonUpdateSettings.pullSecret == format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-proxy-dhi-pull") &&
      local.image_updater_manifest.spec.applicationRefs[0].images[1].manifestTargets.helm.tag == "prometheusOperator.thanosImage.tag"
    )
    error_message = "Discovery must use the scoped reader and preserve the chart repository."
  }
}

run "reject_certgen_operator_override" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "webhook-certgen"
        image_name       = "harbor.stinkyboi.com/proxy-ghcr/jkroepke/kube-webhook-certgen:1.8.2"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        helm             = { tag = "prometheusOperator.image.tag" }
      }]
    }
  }
  expect_failures = [var.image_update]
}

run "reject_thanos_operator_override" {
  command = plan
  variables {
    image_update = {
      images = [{
        alias            = "thanos"
        image_name       = "harbor.stinkyboi.com/proxy-dhi/thanos:0-debian13"
        source_paths     = ["clusters/homelab/apps/test/values.yaml"]
        use_proxy_reader = true
        helm             = { tag = "prometheusOperator.image.tag" }
      }]
    }
  }
  expect_failures = [var.image_update]
}

run "pause_only_volatile_queue" {
  command = plan
  variables {
    image_update = {
      images = [for name in ["server", "queue"] : {
        alias        = name
        image_name   = "harbor.stinkyboi.com/mirror/example/${name}:stable"
        source_paths = ["clusters/homelab/apps/test/values.yaml"]
        helm         = { spec = "${name}.image" }
        paused       = name == "queue"
      }]
    }
  }
  assert {
    condition = (
      length(local.image_updater_manifest.spec.commonUpdateSettings.ignoreTags) == 0 &&
      !can(local.image_updater_manifest.spec.applicationRefs[0].images[0].commonUpdateSettings.ignoreTags) &&
      local.image_updater_manifest.spec.applicationRefs[0].images[1].commonUpdateSettings.ignoreTags[0] == "*"
    )
    error_message = "A queue hold must not pause its server or override an application-wide hold."
  }
}
