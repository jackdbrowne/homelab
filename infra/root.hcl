terragrunt_version_constraint = "= ${trimspace(file(find_in_parent_folders(".terragrunt-version")))}"
terraform_version_constraint  = "= ${trimspace(file(find_in_parent_folders(".opentofu-version")))}"

# Copy infra/ into the cache so ../cluster.yaml and ../versions.yaml resolve.
terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}//${path_relative_to_include()}"
}

# OpenTofu handles the existing R2 bucket. Keep secrets as variable references.
generate "backend" {
  path      = "backend.generated.tf"
  if_exists = "overwrite_terragrunt"
  contents  = file(find_in_parent_folders("shared/backend.tf"))
}
