resource "cloudflare_r2_bucket" "state" {
  account_id   = var.r2_account_id
  name         = var.r2_bucket
  location     = "weur"
  jurisdiction = "default"

  lifecycle {
    prevent_destroy = true
  }
}
