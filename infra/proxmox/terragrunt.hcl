include "root" {
  path = find_in_parent_folders("root.hcl")
}

dependencies {
  paths = ["../unifi"]
}

inputs = {
  state_key = "proxmox/terraform.tfstate"
}
