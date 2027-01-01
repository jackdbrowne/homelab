include "root" {
  path = find_in_parent_folders("root.hcl")
}

dependencies {
  paths = ["../r2"]
}

inputs = {
  state_key = "proxmox/terraform.tfstate"
}
