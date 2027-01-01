terraform {
  backend "s3" {
    bucket = var.r2_bucket
    key    = var.state_key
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

variable "state_key" {
  type        = string
  description = "Stable R2 object key supplied by this unit's terragrunt.hcl."
  nullable    = false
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
  description = "Existing private R2 bucket for remote state."
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.r2_bucket))
    error_message = "Use 3 to 63 lowercase letters, numbers or hyphens, with no leading or trailing hyphen."
  }
}

variable "state_passphrase" {
  type        = string
  description = "Stable, externally stored encryption passphrase for this root."
  sensitive   = true
  ephemeral   = true
  nullable    = false
}
