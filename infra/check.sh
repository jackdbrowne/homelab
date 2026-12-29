#!/bin/sh
set -eu
cd "$(dirname "$0")"

# Do not reuse an operator's initialized backend or write to its cache.
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
tofu fmt -check -recursive
for root in r2 proxmox talos; do
  export TF_DATA_DIR="$scratch/$root"
  tofu -chdir="$root" init -backend=false -input=false -lockfile=readonly
  tofu -chdir="$root" validate
done
