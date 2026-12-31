locals {
  cluster  = yamldecode(file("${path.module}/../cluster.yaml"))
  versions = yamldecode(file("${path.module}/../versions.yaml"))

  vms = {
    for name, node in local.cluster.nodes : name => node
    if node.platform == "proxmox"
  }

  technitium_lxcs = local.cluster.technitium
  nixos_template  = local.versions.nixos_proxmox_lxc
}
