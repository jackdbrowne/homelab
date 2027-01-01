locals {
  cluster_name = "homelab"
  network = {
    pod_cidr     = "172.16.0.0/14"
    service_cidr = "172.20.0.0/16"
    cluster_dns  = "172.20.0.10"
    service_vlan = 30
  }

  # Choose the third voter and API VIP before provisioning.
  machine_config = {
    talos-01 = {
      role            = "controlplane"
      service_address = "192.168.30.101/24"
    }
    talos-02 = {
      role            = "controlplane"
      service_address = "192.168.30.102/24"
    }
  }

  nodes = {
    for name, node in var.talos_nodes : name => merge(node, local.machine_config[name])
  }
  control_planes = {
    for name, node in local.nodes : name => node.management_ip
    if node.role == "controlplane"
  }
}
