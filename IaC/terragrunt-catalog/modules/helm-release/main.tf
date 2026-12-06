resource "helm_release" "this" {
  name             = var.name
  chart            = var.chart
  namespace        = var.namespace
  repository       = var.repository
  version          = var.chart_version
  create_namespace = var.create_namespace
  timeout          = var.timeout
  values           = var.values
  wait             = var.wait
  wait_for_jobs    = var.wait_for_jobs

  # Preserve the existing explicit values for provider attributes without defaults.
  devel         = false
  set           = []
  set_list      = []
  set_sensitive = sensitive([])
  set_wo        = sensitive([])
}
