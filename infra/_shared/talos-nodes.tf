variable "talos_nodes" {
  description = "Talos machines keyed by hostname, including any physical nodes."
  type = map(object({
    platform      = string
    management_ip = string
  }))
  nullable = false
}
