include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "kubernetes_provider" {
  path = find_in_parent_folders("kubernetes-provider.hcl")
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/kubernetes-node-labels"

  extra_arguments "one_node_at_a_time" {
    commands  = ["apply"]
    arguments = ["-parallelism=1"]
  }
}

inputs = {
  node_taints      = {}
  node_annotations = {}
  node_labels = {
    for node in ["acer", "zimaboard-0", "zimaboard-1", "zimaboard-2"] : node => merge(
      node != "zimaboard-2" ? { "homelab.stuhlmuller.dev/batch-memory" = "6gi-plus" } : {},
      node != "acer" ? { "homelab.stuhlmuller.dev/host-policy" = node } : {},
      node != "acer" && contains(values.host_egress_workers, node) ? { "homelab.stuhlmuller.dev/host-egress" = "worker" } : {},
      node == "acer" && values.control_plane_host_egress ? { "homelab.stuhlmuller.dev/host-egress" = "control-plane" } : {},
    )
  }
}
