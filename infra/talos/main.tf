locals {
  cluster  = yamldecode(file("${path.module}/../cluster.yaml"))
  versions = yamldecode(file("${path.module}/../versions.yaml"))
  control_planes = {
    for name, node in local.cluster.nodes : name => node.management_ip
    if node.role == "controlplane"
  }
}
