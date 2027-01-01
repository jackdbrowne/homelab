include "root" {
  path = find_in_parent_folders("root.hcl")
}

dependencies {
  paths = ["../proxmox"]
}

inputs = {
  state_key   = "talos/terraform.tfstate"
  talos_nodes = read_terragrunt_config(find_in_parent_folders("_shared/talos-nodes.hcl")).locals.nodes
}
