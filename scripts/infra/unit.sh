#!/bin/sh
# Select 1Password references before running a single Taskfile operation.
set -eu
cd "$(dirname "$0")/../.."
unit=$1
operation=$2
vault=${HOMELAB_OP_VAULT:-Network}

# Ignore credentials left over from other sessions, especially AWS temporary keys.
unset AWS_SESSION_TOKEN AWS_SECURITY_TOKEN CLOUDFLARE_API_TOKEN
unset UNIFI_API_KEY UNIFI_USERNAME UNIFI_PASSWORD
# An inherited value would override the unit's state key.
unset TF_VAR_state_key
# A stack passphrase must never be used for a multi-unit run.
unset TG_ALL OP_RUN_NO_MASKING
case "$unit:$operation" in
  r2:init|cloudflare:init|unifi:init|proxmox:init|talos:init) ;;
  r2:import|r2:plan|r2:apply)
    export CLOUDFLARE_API_TOKEN="op://$vault/homelab-r2-admin/token"
    ;;
  *) echo "Unsupported infrastructure operation" >&2; exit 1 ;;
esac

state="op://$vault/homelab-state"
export TF_VAR_r2_account_id="$state/account_id"
export TF_VAR_r2_bucket="$state/bucket"
export AWS_ACCESS_KEY_ID="$state/access_key_id"
export AWS_SECRET_ACCESS_KEY="$state/secret_access_key"
export TF_VAR_state_passphrase="$state/${unit}_passphrase"

# Expand the import ID after resolution. Keep the guard and interactive apply
# in one op run so both use the same credentials and output masking.
exec op run -- sh -eu -c '
  : "${TF_VAR_r2_account_id:?}" "${TF_VAR_r2_bucket:?}" "${TF_VAR_state_passphrase:?}"
  : "${AWS_ACCESS_KEY_ID:?}" "${AWS_SECRET_ACCESS_KEY:?}"
  if [ "$2" != init ]; then
    : "${CLOUDFLARE_API_TOKEN:?}"
  fi

  unit_dir="infra/$1"
  shift
  case "$1" in
    init) set -- init -input=false -lockfile=readonly ;;
    import) set -- import -input=false cloudflare_r2_bucket.state "$TF_VAR_r2_account_id/$TF_VAR_r2_bucket/default" ;;
    plan) set -- plan -input=false ;;
    apply)
      if ! terragrunt --working-dir "$unit_dir" run --no-auto-init --tf-forward-stdout -- state list cloudflare_r2_bucket.state |
          grep -Fxq cloudflare_r2_bucket.state; then
        echo "Cannot confirm bucket ownership in state. Check the backend and credentials. For first adoption run task r2:import." >&2
        exit 1
      fi
      ;;
  esac
  exec terragrunt --working-dir "$unit_dir" run --no-auto-init -- "$@"
' sh "$unit" "$operation"
