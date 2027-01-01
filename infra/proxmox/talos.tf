locals {
  vm_defaults = {
    cores             = 6
    memory_mib        = 12288
    system_disk_gib   = 64
    longhorn_disk_gib = 192
  }

  # Key exceptions by hostname, for example a smaller third voter.
  vm_overrides = {}

  vms = {
    for name, node in var.talos_nodes :
    name => merge(local.vm_defaults, lookup(local.vm_overrides, name, {}), node)
    if node.platform == "proxmox"
  }
}
