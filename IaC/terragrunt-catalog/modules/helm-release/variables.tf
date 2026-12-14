variable "name" {
  description = "Helm release name. Helm limits release names to 53 characters"
  type        = string
}

variable "chart" {
  description = "Chart name, chart path, or absolute chart archive URL"
  type        = string
}

variable "namespace" {
  description = "Kubernetes namespace to install the release into"
  type        = string
  default     = "default"
}

variable "repository" {
  description = "Repository URL or repository name containing the chart"
  type        = string
  default     = null
}

variable "chart_version" {
  description = "Exact chart version to install. If omitted, Helm uses the latest matching version"
  type        = string
  default     = null
}

variable "create_namespace" {
  description = "Create the namespace if it does not exist"
  type        = bool
  default     = false
}

variable "timeout" {
  description = "Time in seconds to wait for each Kubernetes operation"
  type        = number
  default     = 300
}

variable "values" {
  description = "Raw YAML value documents to pass to Helm"
  type        = list(string)
  default     = []
}

variable "wait" {
  description = "Wait until all resources are ready before marking the release successful"
  type        = bool
  default     = true
}

variable "wait_for_jobs" {
  description = "When wait is enabled, wait for Jobs to complete"
  type        = bool
  default     = false
}
