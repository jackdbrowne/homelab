include "root" {
  path = find_in_parent_folders("root.hcl")
}

inputs = {
  state_key = "r2/terraform.tfstate"
}
