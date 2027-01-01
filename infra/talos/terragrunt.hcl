include "root" {
  path = find_in_parent_folders("root.hcl")
}

dependencies {
  paths = ["../proxmox"]
}

inputs = {
  state_key = "talos/terraform.tfstate"
}
