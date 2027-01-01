include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "talos_nodes" {
  path = find_in_parent_folders("_shared/talos-nodes.hcl")
}

dependencies {
  paths = ["../proxmox"]
}

inputs = {
  state_key = "talos/terraform.tfstate"
}
