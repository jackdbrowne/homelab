terragrunt_version_constraint = "= ${trimspace(file(find_in_parent_folders(".terragrunt-version")))}"
terraform_version_constraint  = "= ${trimspace(file(find_in_parent_folders(".opentofu-version")))}"

# Run OpenTofu in the cache and preserve relative paths to local modules.
terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}//${path_relative_to_include()}"
}

# OpenTofu handles the existing R2 bucket. Keep secrets as variable references.
generate "backend" {
  path      = "backend.generated.tf"
  if_exists = "overwrite_terragrunt"
  contents  = file(find_in_parent_folders("_shared/backend.tf"))
}
