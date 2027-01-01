locals {
  # Initial lab targets. Upgrade the OS independently of the config contract.
  talos_config_contract = "v1.15.0"
  talos_os              = "v1.15.0"
  kubernetes            = "v1.37.1"
}
