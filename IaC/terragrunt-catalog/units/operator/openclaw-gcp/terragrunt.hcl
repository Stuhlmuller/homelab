include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/openclaw-gcp"
}

inputs = {
  domain     = "stuhlmuller.net"
  project_id = "stuhlmuller-openclaw-gmail"
}
