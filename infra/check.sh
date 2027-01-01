#!/bin/sh
set -eu
cd "$(dirname "$0")"

sh test-credentials.sh

# Do not reuse an operator's initialized backend or write to its cache.
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
# Keep the same isolated cache across both commands. Never auto-init a backend.
unset TF_DATA_DIR
export TG_DOWNLOAD_DIR="$scratch"
terragrunt hcl fmt --check
tofu fmt -check -recursive
terragrunt run --all --no-auto-init -- init -backend=false -input=false -lockfile=readonly
terragrunt run --all --no-auto-init -- validate
