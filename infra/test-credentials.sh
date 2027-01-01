#!/bin/sh
set -eu
cd "$(dirname "$0")"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

# Expose only a stub CLI on PATH. Never resolve references or run Terragrunt.
cat > "$scratch/op" <<'EOF'
#!/bin/sh
set -eu
[ "$1" = run ]
[ "$2" = -- ]
state="op://$expected_vault/homelab-state"
[ "$TF_VAR_r2_account_id" = "$state/account_id" ]
[ "$TF_VAR_r2_bucket" = "$state/bucket" ]
[ "$AWS_ACCESS_KEY_ID" = "$state/access_key_id" ]
[ "$AWS_SECRET_ACCESS_KEY" = "$state/secret_access_key" ]
[ "$TF_VAR_state_passphrase" = "$state/${expected_unit}_passphrase" ]
[ "${CLOUDFLARE_API_TOKEN-}" = "$expected_token" ]
[ -z "${AWS_SESSION_TOKEN-}${AWS_SECURITY_TOKEN-}${TG_ALL-}${OP_RUN_NO_MASKING-}" ]
EOF
chmod +x "$scratch/op"

check_unit() {
  echo "Checking 1Password references for $1:$2"
  env -i PATH="$scratch" HOMELAB_OP_VAULT="${3-}" expected_vault="${3:-Network}" \
    expected_unit="$1" expected_token="${4-}" TF_VAR_state_passphrase=stale \
    CLOUDFLARE_API_TOKEN=stale AWS_SESSION_TOKEN=stale AWS_SECURITY_TOKEN=stale \
    TG_ALL=true OP_RUN_NO_MASKING=true /bin/sh unit.sh "$1" "$2"
}

for unit in r2 proxmox talos; do
  check_unit "$unit" init
done
for action in import plan apply; do
  check_unit r2 "$action" Lab op://Lab/homelab-r2-admin/token
done
