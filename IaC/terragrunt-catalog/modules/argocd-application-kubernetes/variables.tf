variable "manifest" {
  description = "Raw Argo CD Application manifest"
  type        = any

  validation {
    condition = var.image_update == null ? true : alltrue([for image in var.image_update.images :
      !startswith(image.image_name, "harbor.stinkyboi.com/homelab/") || can(regex(
        "^harbor\\.stinkyboi\\.com/homelab/[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*:stable$",
        image.image_name
        )) || (
        try(var.manifest.metadata.name, "") == "harbor" &&
        can(regex("^harbor[.]stinkyboi[.]com/homelab/dhi/(nginx:1|harbor-(portal|jobservice|registry|registryctl|redis|trivy-adapter|exporter):2)-debian13$", image.image_name))
      )
    ])
    error_message = "Only the Harbor Application may consume mirrored DHI components in homelab/dhi. Local builds require a signed stable channel."
  }

  validation {
    condition = var.image_update == null || (
      can(regex("^[a-z0-9]([-a-z0-9]*[a-z0-9])?$", var.manifest.metadata.name)) &&
      try(var.manifest.metadata.namespace, "") == "argocd"
    )
    error_message = "Enrollment requires an exact named Application in the argocd namespace."
  }

  validation {
    condition     = try(var.manifest.apiVersion, null) == "argoproj.io/v1alpha1" && try(var.manifest.kind, null) == "Application"
    error_message = "manifest must be an argoproj.io/v1alpha1 Application."
  }
}

variable "image_update" {
  description = "Explicit mutable image selectors and their exclusively owned source files. No resolved workload digests are stored here."
  type = object({
    paused = optional(bool, false)
    images = list(object({
      alias            = string
      image_name       = string
      source_paths     = set(string)
      use_proxy_reader = optional(bool, false)
      force_update     = optional(bool, false)
      paused           = optional(bool, false)
      helm = optional(object({
        name = optional(string)
        tag  = optional(string)
        spec = optional(string)
      }))
      kustomize = optional(object({ name = string }))
    }))
  })

  default = null

  validation {
    condition = var.image_update == null ? true : (
      length(var.image_update.images) > 0 &&
      length(distinct([for image in var.image_update.images : image.alias])) == length(var.image_update.images) &&
      alltrue([for image in var.image_update.images :
        can(regex("^[a-zA-Z0-9][a-zA-Z0-9-._]*$", image.alias)) &&
        can(regex("^[^@[:space:]]+/[^@[:space:]:]+:[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$", image.image_name))
      ])
    )
    error_message = "Provide at least one unique alias and explicit repository:mutable-tag image (no digest or implicit latest)."
  }

  validation {
    condition = var.image_update == null ? true : alltrue([for image in var.image_update.images :
      length(image.source_paths) > 0 && alltrue([for path in image.source_paths :
        startswith(path, "clusters/homelab/") &&
        !can(regex("(^|/)\\.\\.?(/|$)|[\\\\*?\\[\\]{}]|//", path)) &&
        can(regex("\\.ya?ml$", path))
      ])
    ])
    error_message = "source_paths must be exact clusters/homelab YAML files without traversal, backslashes or glob patterns."
  }

  validation {
    condition = var.image_update == null ? true : alltrue([for image in var.image_update.images :
      (image.helm != null) != (image.kustomize != null) &&
      (image.helm == null ? true : (
        image.helm.spec != null ? (
          image.helm.spec != "" && image.helm.name == null && image.helm.tag == null
          ) : (
          (try(length(image.helm.name) > 0, false) || (
            image.helm.name == null && (
              (image.use_proxy_reader && image.helm.tag == lookup({
                "harbor.stinkyboi.com/proxy-ghcr/jkroepke/kube-webhook-certgen" = "prometheusOperator.admissionWebhooks.patch.image.tag"
                "harbor.stinkyboi.com/proxy-dhi/thanos"                         = "prometheusOperator.thanosImage.tag"
              }, split(":", image.image_name)[0], "")) ||
              can(regex("^harbor[.]stinkyboi[.]com/((mirror/dhi[.]io|proxy-dhi)/(prometheus|alertmanager|kube-state-metrics)|proxy-dockerhub/(grafana/grafana|curlimages/curl)|proxy-quay/prometheus-operator/(prometheus-operator|prometheus-config-reloader)):", image.image_name))
            )
          )) && try(length(image.helm.tag) > 0, false) &&
          image.helm.name != image.helm.tag
        )
      )) &&
      (image.kustomize == null ? true : can(regex("^[^@[:space:]=]+$", image.kustomize.name)))
    ])
    error_message = "Each image needs exactly one explicit Helm spec or name/tag mapping (tag only for split monitoring registries), or a Kustomize image name."
  }

  validation {
    condition = var.image_update == null ? true : alltrue([for image in var.image_update.images :
      !image.use_proxy_reader || can(regex(
        "^harbor\\.stinkyboi\\.com/(proxy-ghcr|proxy-quay|proxy-dockerhub|proxy-dhi|proxy-codeberg)/[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*(/[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*)*:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$",
        image.image_name
      ))
    ])
    error_message = "use_proxy_reader requires a valid repository and tag in a supported Harbor proxy project."
  }

  validation {
    condition = var.image_update == null ? true : alltrue([for image in var.image_update.images :
      !image.force_update || (
        (image.helm != null || try(image.kustomize.name == split(":", image.image_name)[0], false)) && (
          image.use_proxy_reader || can(regex(
            "^harbor[.]stinkyboi[.]com/mirror/[a-z0-9]+([._/-][a-z0-9]+)*:[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$",
            image.image_name
          ))
        )
      )
    ])
    error_message = "force_update requires a Helm target or matching Kustomize repository, with a Harbor proxy reader or public mirror."
  }

}

variable "image_update_handoff" {
  description = "Optional paused image-ownership metadata during a temporary source-edit handoff; does not create a controller resource."
  type        = any
  default     = null

  validation {
    condition = var.image_update_handoff == null ? true : (
      var.image_update == null &&
      try(var.image_update_handoff.paused == true, false) &&
      !contains(try(keys(var.manifest.spec.source.helm), []), "parameters") &&
      !contains(try(keys(var.manifest.spec.source.kustomize), []), "images") &&
      alltrue([for source in try(var.manifest.spec.sources, []) :
        !contains(try(keys(source.helm), []), "parameters") &&
        !contains(try(keys(source.kustomize), []), "images")
      ])
    )
    error_message = "A temporary image_update_handoff must be paused and must omit configured Helm parameters and Kustomize images; permanent removal uses neither ownership input."
  }
}
