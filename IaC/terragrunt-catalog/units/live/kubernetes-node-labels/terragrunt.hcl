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
  # Placement admission selects the canary later; no node is tainted now.
  node_taints = {}
  node_annotations = {
    # Octelium otherwise advertises the ISP-facing IPv6 address, which is not
    # reachable through the reviewed Tailscale 10.1.0.0/24 fallback route.
    zimaboard-0 = {
      "octelium.com/override-gw-ip" = "10.1.0.200"
    }
    zimaboard-1 = {
      "octelium.com/override-gw-ip" = "10.1.0.201"
    }
    zimaboard-2 = {
      "octelium.com/override-gw-ip" = "10.1.0.202"
    }
  }
  node_labels = {
    zimaboard-0 = {
      "octelium.com/node-mode-dataplane" = ""
    }
    zimaboard-1 = {
      "octelium.com/node-mode-controlplane" = ""
      "octelium.com/node-mode-cordium"      = ""
      "octelium.com/node-mode-dataplane"    = ""
    }
    zimaboard-2 = {
      "octelium.com/node-mode-dataplane" = ""
    }
  }
}
