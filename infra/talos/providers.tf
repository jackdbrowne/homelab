terraform {
  required_version = "~> 1.13.0"

  required_providers {
    talos = {
      source  = "siderolabs/talos"
      version = "= 0.13.0-beta.1"
    }
  }
}
