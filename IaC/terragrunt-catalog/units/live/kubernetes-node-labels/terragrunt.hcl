include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "kubernetes_provider" {
  path = find_in_parent_folders("kubernetes-provider.hcl")
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/kubernetes-node-labels"
}

inputs = {
  node_taints      = {}
  node_annotations = {}
  node_labels      = {}
}
