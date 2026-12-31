terraform {
  backend "s3" {
    bucket = var.r2_bucket
    key    = "r2/terraform.tfstate"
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
