locals {
  cluster = yamldecode(file("${path.module}/../cluster.yaml"))
  vms = {
    for name, node in local.cluster.nodes : name => node
    if node.platform == "proxmox"
  }
}
