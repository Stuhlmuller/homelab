locals {
  enrolled = var.image_update != null
  images   = local.enrolled ? var.image_update.images : []

  has_single_source = try(var.manifest.spec.source, null) != null
  sources           = jsondecode(try(var.manifest.spec.sources, null) == null ? "[]" : jsonencode(var.manifest.spec.sources))
  render_source = jsondecode(local.has_single_source ? jsonencode(var.manifest.spec.source) : jsonencode(
    try(local.sources[0], {})
  ))
  render_kind = try(local.render_source.helm, null) != null ? "helm" : "kustomize"

  secondary_sources = slice(local.sources, min(1, length(local.sources)), length(local.sources))
  source_refs       = compact([for source in local.sources : try(source.ref, null)])
  helm_value_files  = try([for file in local.render_source.helm.valueFiles : file], [])
  referenced_helm_value_paths = flatten([for source in local.secondary_sources : [
    for file in local.helm_value_files : trimprefix(file, format("$%s/", source.ref))
    if try(startswith(file, format("$%s/", source.ref)), false)
  ] if try(length(source.ref) > 0, false)])

  ref_only_sources = alltrue([for source in local.secondary_sources :
    try(length(source.ref) > 0, false) &&
    try(source.helm, null) == null && try(source.kustomize, null) == null &&
    try(source.plugin, null) == null && try(source.directory, null) == null &&
    try(source.path, "") == "" && try(source.chart, null) == null
  ])

  values_source    = try(local.sources[1], {})
  companion_source = try(local.sources[2], {})
  # Image Updater v1.3.0 selects the first supported source type in status order.
  # The operator owns both images. The trailing chart provides placement
  # and pull settings only. Image Updater selects the first Helm source.
  tailscale_proxyclasses = try(
    length(local.sources) == 4 && local.render_source.chart == "tailscale-operator" &&
    local.companion_source.path == "clusters/homelab/apps/tailscale" &&
    jsonencode(local.sources[3]) == jsonencode({
      repoURL        = local.companion_source.repoURL
      targetRevision = local.companion_source.targetRevision
      path           = "${local.companion_source.path}/proxyclasses"
      helm = {
        releaseName = "tailscale-proxyclasses"
        valueFiles  = local.helm_value_files
      }
    }), false
  )

  # Keep the chart ahead of the implicit companion's renderer. Only chart values
  # can be claimed for the first source's Helm parameters.
  helm_with_companion = (
    (length(local.sources) == 3 || local.tailscale_proxyclasses) && local.render_kind == "helm" &&
    try(length(local.render_source.chart) > 0, false) &&
    try(local.render_source.path, null) == "." && try(local.render_source.ref, null) == null &&
    length(setsubtract(try(keys(local.values_source), []), ["repoURL", "targetRevision", "path", "ref", "directory"])) == 0 &&
    can(regex("^[a-zA-Z0-9_-]+$", local.values_source.ref)) &&
    (
      (!can(local.values_source.path) && !can(local.values_source.directory)) ||
      (try(local.values_source.path, null) == "." &&
      try(jsonencode(local.values_source.directory), "") == jsonencode({ include = ".argocd-values-ref-placeholder.yaml" }))
    ) &&
    length(setsubtract(try(keys(local.companion_source), []), ["repoURL", "targetRevision", "path"])) == 0 &&
    can(regex("^clusters/homelab/(apps|platform)/[a-z0-9][a-z0-9-]*$", local.companion_source.path)) &&
    try(length(local.values_source.repoURL) > 0 && local.values_source.repoURL == local.companion_source.repoURL, false) &&
    try(length(local.values_source.targetRevision) > 0 && local.values_source.targetRevision == local.companion_source.targetRevision, false) &&
    length(local.helm_value_files) > 0 &&
    length(local.referenced_helm_value_paths) == length(local.helm_value_files) &&
    length(distinct(local.referenced_helm_value_paths)) == length(local.helm_value_files) &&
    alltrue([for path in local.referenced_helm_value_paths :
      try(startswith(path, "${local.companion_source.path}/"), false)
    ])
  )

  # Sources are atomic. Injecting directory.jsonnet = {} changes ownership
  # even when only the chart's image parameters should be computed.
  application_manifest = var.manifest

  # A local wrapper chart may read its parent overlay's values file.
  # Its sibling manifests remain outside the Helm parameter boundary.
  wrapper_overlay = try(
    length(local.sources) == 2 && local.render_kind == "helm" &&
    length(setsubtract(keys(local.values_source), ["repoURL", "targetRevision", "path"])) == 0 &&
    local.render_source.repoURL == local.values_source.repoURL &&
    local.render_source.targetRevision == local.values_source.targetRevision &&
    can(regex("^clusters/homelab/apps/[a-z0-9-]+$", local.values_source.path)) &&
    local.render_source.path == "${local.values_source.path}/identity-chart" &&
    length(local.helm_value_files) == 1 && local.helm_value_files[0] == "../values.yaml", false
  )

  # Only the local Kustomize source contains VPA workloads. The second
  # source selects one CRD from a commit-pinned upstream directory.
  vpa_crd_companion = try(
    length(local.sources) == 2 && local.render_kind == "kustomize" &&
    local.render_source.path == "clusters/homelab/apps/vpa" &&
    local.values_source.repoURL == "https://github.com/kubernetes/autoscaler.git" &&
    can(regex("^[0-9a-f]{40}$", local.values_source.targetRevision)) &&
    local.values_source.path == "vertical-pod-autoscaler/deploy" &&
    jsonencode(local.values_source.directory) == jsonencode({ include = "vpa-v1-crd-gen.yaml" }) &&
    length(setsubtract(keys(local.values_source), ["repoURL", "targetRevision", "path", "directory"])) == 0,
    false
  )

  valid_source_topology = (
    local.has_single_source != (length(local.sources) > 0) &&
    (try(local.render_source.helm, null) != null) != (try(local.render_source.kustomize, null) != null) &&
    try(local.render_source.plugin, null) == null &&
    try(local.render_source.directory, null) == null &&
    try(var.manifest.spec.sourceHydrator, null) == null &&
    length(local.source_refs) == length(distinct(local.source_refs)) &&
    (local.ref_only_sources || local.helm_with_companion || local.wrapper_overlay || local.vpa_crd_companion)
  )

  helm_parameter_names = flatten([for image in local.images :
    image.helm == null ? [] : compact([image.helm.name, image.helm.tag, image.helm.spec])
  ])
  kustomize_image_names = [for image in local.images : image.kustomize.name if image.kustomize != null]
  # Absence is intentional: provider omission preserves controller-only values
  # during a paused default-module handoff. Even an empty configured list changes
  # that state history, so never seed these collections from mutable selectors.
  valid_override_ownership = (
    !contains(try(keys(local.render_source.helm), []), "parameters") &&
    !contains(try(keys(local.render_source.kustomize), []), "images")
  )

  valid_image_targets = (
    length(local.helm_parameter_names) == length(distinct(local.helm_parameter_names)) &&
    length(local.kustomize_image_names) == length(distinct(local.kustomize_image_names)) &&
    alltrue([for image in local.images :
      local.render_kind == "helm" ? image.helm != null : image.kustomize != null
    ])
  )
  valid_source_paths = alltrue([for image in local.images :
    alltrue([for path in image.source_paths :
      (local.wrapper_overlay && try(path == "${local.values_source.path}/values.yaml", false)) ||
      (!local.wrapper_overlay && !local.helm_with_companion && try(startswith(path, "${local.render_source.path}/"), false)) ||
      contains(local.referenced_helm_value_paths, path)
    ])
  ])

  enrollment_valid = !local.enrolled || (
    local.valid_source_topology && local.valid_image_targets && local.valid_override_ownership && local.valid_source_paths
  )

  default_computed_fields = [
    "metadata.annotations",
    "metadata.labels",
    "spec.destination.name",
  ]
  multi_source_computed_fields = length(local.sources) > 1 ? [
    for idx, source in local.sources : "spec.sources[${idx}].path"
    if(try(source.path, null) == null || try(source.path, null) == ".") && (
      try(source.chart, null) != null ||
      try(source.ref, null) != null ||
      try(source.directory, null) != null
    )
  ] : []
  image_override_path = "${local.has_single_source ? "spec.source" : "spec.sources[0]"}.${local.render_kind == "helm" ? "helm.parameters" : "kustomize.images"}"
  computed_field_defaults = concat(
    local.default_computed_fields, local.multi_source_computed_fields, local.enrolled ? [local.image_override_path] : [],
    local.enrolled && local.helm_with_companion && can(local.values_source.directory) ? ["spec.sources[1].directory.jsonnet"] : []
  )

  image_updater_manifest = local.enrolled ? {
    apiVersion = "argocd-image-updater.argoproj.io/v1alpha1"
    kind       = "ImageUpdater"
    metadata = {
      name      = var.manifest.metadata.name
      namespace = "argocd"
    }
    spec = {
      writeBackConfig = { method = "argocd" }
      commonUpdateSettings = {
        updateStrategy = "digest"
        ignoreTags     = var.image_update.paused ? ["*"] : []
      }
      applicationRefs = [{
        namePattern    = var.manifest.metadata.name
        useAnnotations = false
        images = [for image in local.images : merge(
          {
            alias     = image.alias
            imageName = image.image_name
            manifestTargets = merge(
              image.helm == null ? {} : { helm = { for key, value in image.helm : key => value if value != null } },
              image.kustomize == null ? {} : { kustomize = image.kustomize }
            )
            # A defaulted per-image semver strategy masks the parent digest
            # strategy and excludes that channel from delayed promotion.
            commonUpdateSettings = merge({ updateStrategy = "digest" }, image.use_proxy_reader ? {
              pullSecret = format(
                "%s:%s/%s",
                "pullsecret",
                var.manifest.metadata.namespace,
                "harbor-${regex("^harbor\\.stinkyboi\\.com/(proxy-ghcr|proxy-quay|proxy-dockerhub|proxy-dhi|proxy-codeberg)/", image.image_name)[0]}-pull"
              )
            } : {}, image.force_update ? { forceUpdate = true } : {}, image.paused ? { ignoreTags = ["*"] } : {})
          },
          # DHI channels are upstream mirrors. Only locally built :stable images
          # carry the homelab publisher signature.
          startswith(image.image_name, "harbor.stinkyboi.com/homelab/dhi/") ? {
            commonUpdateSettings = {
              updateStrategy = "digest"
              # checkov:skip=CKV_SECRET_6: Image Updater references the Harbor pull Secret by namespace and name.
              pullSecret = "pullsecret:argocd/harbor-homelab-pull"
            }
          } : {},
          { for key, value in {
            commonUpdateSettings = {
              updateStrategy = "digest"
              pullSecret     = format("%s:%s/%s", "pullsecret", var.manifest.metadata.namespace, "harbor-homelab-pull")
            }
            imagesVerification = {
              enabled   = true
              cosignKey = { secretName = "harbor-image-verifier", key = "cosign.pub" }
            }
          } : key => value if startswith(image.image_name, "harbor.stinkyboi.com/homelab/") && endswith(image.image_name, ":stable") }
        )]
      }]
    }
  } : null
}

moved {
  # Preserve existing native updater state when enrollment becomes optional.
  from = kubernetes_manifest.image_updater
  to   = kubernetes_manifest.image_updater[0]
}

resource "kubernetes_manifest" "image_updater" {
  count      = local.enrolled ? 1 : 0
  manifest   = local.image_updater_manifest
  depends_on = [kubernetes_manifest.this]

  field_manager {
    name            = "terragrunt-image-enrollment"
    force_conflicts = false
  }
}

# Retain the existing Application address across enrollment and handoff.
resource "kubernetes_manifest" "this" {
  manifest        = local.application_manifest
  computed_fields = local.computed_field_defaults

  lifecycle {
    precondition {
      condition     = local.enrollment_valid
      error_message = "Enrollment requires a supported source layout, absent configured image overrides, unique mapping targets and source_paths owned by the primary renderer or its referenced values."
    }
  }

  field_manager {
    name            = "terragrunt"
    force_conflicts = !local.enrolled
  }
}
