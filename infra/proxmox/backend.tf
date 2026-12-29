terraform {
  backend "s3" {
    bucket = var.r2_bucket
    key    = "proxmox/terraform.tfstate"
    region = "auto"

    endpoints = {
      s3 = "https://${var.r2_account_id}.r2.cloudflarestorage.com"
    }
    use_lockfile   = true
    use_path_style = true

    # R2 speaks S3 but does not implement AWS identity and region APIs.
    skip_credentials_validation = true
    skip_metadata_api_check     = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_s3_checksum            = true
  }

  encryption {
    key_provider "pbkdf2" "state" {
      passphrase = var.state_passphrase
    }

    method "aes_gcm" "state" {
      keys = key_provider.pbkdf2.state
    }

    state {
      method   = method.aes_gcm.state
      enforced = true
    }

    plan {
      method   = method.aes_gcm.state
      enforced = true
    }
  }
}

variable "r2_account_id" {
  type        = string
  description = "Cloudflare account hosting the private R2 bucket."
  nullable    = false

  validation {
    condition     = can(regex("^[a-f0-9]{32}$", var.r2_account_id))
    error_message = "Expected a 32-character Cloudflare account ID."
  }
}

variable "r2_bucket" {
  type        = string
  description = "Existing bucket managed independently of this root."
  nullable    = false
}

variable "state_passphrase" {
  type        = string
  description = "Stable, externally stored encryption passphrase for this root."
  sensitive   = true
  ephemeral   = true
  nullable    = false
}
