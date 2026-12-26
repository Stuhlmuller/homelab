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
