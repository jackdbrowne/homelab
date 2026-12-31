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
  description = "Existing private R2 bucket to import and use for remote state."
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
