terraform {
  required_version = "~> 1.13.0"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "= 5.30.0"
    }
  }
}

# Supply CLOUDFLARE_API_TOKEN only for bucket administration.
provider "cloudflare" {}
