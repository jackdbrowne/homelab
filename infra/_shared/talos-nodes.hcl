# Reuse these addresses only after retiring K3s. The third voter is undecided.
inputs = {
  talos_nodes = {
    talos-01 = {
      platform      = "proxmox"
      management_ip = "192.168.10.101"
    }
    talos-02 = {
      platform      = "proxmox"
      management_ip = "192.168.10.102"
    }
  }
}

generate "talos_nodes" {
  path      = "talos-nodes.generated.tf"
  if_exists = "overwrite_terragrunt"
  contents  = file(find_in_parent_folders("_shared/talos-nodes.tf"))
}
