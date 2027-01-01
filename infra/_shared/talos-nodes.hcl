# Reuse these addresses only after retiring K3s. The third voter is undecided.
locals {
  nodes = {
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
