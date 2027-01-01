include "root" {
  path = find_in_parent_folders("root.hcl")
}

dependencies {
  paths = ["../r2"]
}

inputs = {
  state_key   = "proxmox/terraform.tfstate"
  talos_nodes = read_terragrunt_config(find_in_parent_folders("_shared/talos-nodes.hcl")).locals.nodes
}
