# Terragrunt and OpenTofu for the Talos rebuild

Create one private bucket manually. The R2 root then imports it and stores its encrypted state in that same bucket. The Cloudflare, UniFi, Proxmox and Talos units contain only provider and backend configuration, provider locks and dependency ordering. Ansible and Argo CD still manage the existing cluster. Merging this change runs no provisioning.

| Root | Provider | Encrypted state in the default workspace |
| --- | --- | --- |
| [r2](../../infra/r2/) | [cloudflare/cloudflare](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/r2_bucket.md) | R2 `r2/terraform.tfstate` |
| [cloudflare](../../infra/cloudflare/) | [cloudflare/cloudflare](https://github.com/cloudflare/terraform-provider-cloudflare/tree/v5.30.0) | R2 `cloudflare/terraform.tfstate` |
| [unifi](../../infra/unifi/) | [ubiquiti-community/unifi](https://github.com/ubiquiti-community/terraform-provider-unifi/tree/v0.70.2) | R2 `unifi/terraform.tfstate` |
| [proxmox](../../infra/proxmox/) | [bpg/proxmox](https://github.com/bpg/terraform-provider-proxmox) | R2 `proxmox/terraform.tfstate` |
| [talos](../../infra/talos/) | [siderolabs/talos](https://github.com/siderolabs/terraform-provider-talos) | R2 `talos/terraform.tfstate` |

## Future provisioning

The two network units currently expose only initialization tasks. Add provider credentials and adoption commands when the first resources are ready. Keep separate 1Password items for the Cloudflare account token, R2 administration and UniFi API key.

- **Cloudflare** will cover the existing [tunnel](../../kubernetes/networking/cloudflared/README.md) and selected static records. Keep the connector and SealedSecret in Argo CD and dynamic records in ExternalDNS. Preserve wildcard routing, host-based SNI and TLS verification. Defer ingress management until the provider can preserve all three.
- **UniFi** will cover confirmed DHCP reservations and cluster routes. Check the controller version, back it up and distinguish DHCP leases from guest static addresses. Keep the API VIP and Cilium address pool outside DHCP allocation. The current gateway lacks BGP support. Retain L2 announcements until a separate migration after a gateway upgrade.

Inventory existing settings before adoption. Import each selected resource and require a no-change plan before allowing writes.

Define guest and cluster inputs alongside the first resources that consume them. Proxmox will manage Talos VMs and Technitium LXCs in the same state. Follow the [DNS rollout guide](technitium.md) to keep the resolvers available during cluster work. NixOS will run the service and a future Technitium unit will manage DNS through its API.

Confirm host placement, disk identities, NIC reservations, the API VIP and the third voter before provisioning. The Pi runs qnetd. Fence the retiring K3s guests before reusing their addresses. Test installation, repeat plans, upgrades and recovery with the [prerelease Talos provider](https://github.com/siderolabs/terraform-provider-talos/releases/tag/v0.13.0-beta.1) in a disposable environment.

## Running the units

Install the pinned [Terragrunt](../../.terragrunt-version) and [OpenTofu](../../.opentofu-version) versions on your PATH and Task v3 for the shortcuts. Run tasks from the repository root. Use Task for authenticated operations so it selects the correct 1Password fields for each unit. Running OpenTofu directly in a source directory bypasses backend generation and risks using local state.

Each unit's `terragrunt.hcl` includes [root.hcl](../../infra/root.hcl) and sets an explicit `inputs.state_key`. Terragrunt [generates](https://docs.terragrunt.com/features/units/state-backend/) `backend.generated.tf` in the cache from [the shared backend](../../infra/_shared/backend.tf). The S3 backend uses `var.state_key`. Keep the keys in the table above stable across directory moves. Keep `_shared/` free of `terragrunt.hcl` and `terragrunt.stack.hcl` so only deployable units are discovered.

Both [Task helpers](../../scripts/infra/) clear inherited `TF_VAR_state_key` before Terragrunt runs because [shell variables override inputs](https://docs.terragrunt.com/reference/hcl/attributes/inputs/). Avoid setting the state key in variable files or CLI flags. Keep credentials and passphrases in the environment. Never commit generated files or edit the cache.

Run `task infra:graph` to see the dependencies. Terragrunt orders multi-unit checks as R2 → Cloudflare and R2 → UniFi → Proxmox → Talos without reading other units' state. The UniFi edge allows future reservations to precede VM creation. Single-unit tasks run only the named unit. Check service readiness separately. Use one unit and its own passphrase at a time for authenticated operations. Avoid stack-wide apply and destroy because [Terragrunt can add automatic approval](https://docs.terragrunt.com/reference/cli/commands/run/).

## Check a change

Run `task check` or use the same script directly.

```sh
sh scripts/infra/check.sh
```

The script checks Terragrunt and OpenTofu formatting. It discovers units with `terragrunt run --all` and runs `init -backend=false -input=false -lockfile=readonly` followed by `validate` in a temporary download directory with auto-init disabled. It needs registry access for provider downloads. Neither `task check` nor `task infra:graph` needs 1Password or infrastructure credentials. The PR workflow runs only these checks. When updating Terragrunt, update the Linux AMD64 checksum in the [workflow](../../.github/workflows/opentofu-check.yaml) alongside the version pin.

When changing the helpers or backend, use disposable credentials with local test endpoints to check the import guard, missing fields, state paths and locks. Set a stale `TF_VAR_state_key` and verify each task still uses its declared path. Backend-disabled validation does not test remote state selection.

After intentionally changing a provider pin, refresh its committed lock file. For example, for the Talos root, run the following in a clean checkout without a configured backend.

```sh
terragrunt --working-dir infra/talos run --no-auto-init -- init -backend=false -input=false -upgrade
terragrunt --working-dir infra/talos run --no-auto-init -- providers lock -platform=darwin_arm64 -platform=linux_amd64
```

## Bootstrap the state bucket

**Operator procedure for a future deployment.** Skip this section for PR checks. Run these tasks from a trusted checkout in the default workspace. The bucket must exist before any backend can initialize.

1. Enable R2 and manually create a dedicated private bucket in Cloudflare, for example `homelab-opentofu-state`. Match [bucket.tf](../../infra/r2/bucket.tf) with the default jurisdiction, Western Europe location preference and Standard storage. Keep public access disabled. Avoid expiration rules on state objects.
2. Create an [R2 Object Read & Write token](https://developers.cloudflare.com/r2/api/tokens/) scoped to this bucket. Its S3 keys allow listing, reading, writing and deleting objects, including releasing locks. The keys can access every root's objects. Keep them separate from the provider's Cloudflare API token and from DNS, tunnel and backup credentials.
3. Set up 1Password as described below. Run the adoption tasks only after the bucket and credentials exist.

### 1Password setup

Install and authenticate 1Password CLI v2 (`op`) on the operator workstation. Use the `Network` vault by default or set `HOMELAB_OP_VAULT` to a different vault name or ID. Create two items with the following field labels. Store credentials and passphrases in concealed fields.

| Item | Field | Purpose |
| --- | --- | --- |
| `homelab-state` | `account_id` | Cloudflare account ID, 32 lowercase hexadecimal digits |
| `homelab-state` | `bucket` | Existing private bucket name |
| `homelab-state` | `access_key_id`, `secret_access_key` | Bucket-scoped R2 S3 keys for all units |
| `homelab-state` | `r2_passphrase` | R2 state and plans |
| `homelab-state` | `cloudflare_passphrase` | Cloudflare state and plans |
| `homelab-state` | `unifi_passphrase` | UniFi state and plans |
| `homelab-state` | `proxmox_passphrase` | Proxmox state and plans |
| `homelab-state` | `talos_passphrase` | Talos state and plans |
| `homelab-r2-admin` | `token` | Cloudflare API token with Workers R2 Storage Write scoped to the target account |

For existing state, use the original passphrase for each unit. For new state, generate distinct high-entropy passphrases of at least 16 characters. Keep independent recovery copies. Changing a field alone does not rotate the [OpenTofu encryption key](https://opentofu.org/docs/language/state/encryption/).

The [Taskfile helper](../../scripts/infra/unit.sh) uses [`op run`](https://developer.1password.com/docs/cli/reference/commands/run/) to resolve references for one subprocess with output masking enabled. It sets the account, bucket, S3 credentials and `TF_VAR_state_passphrase` from the selected unit's field, overriding stale shell values. Only `r2:import`, `r2:plan` and `r2:apply` request the Cloudflare management token. Initialization needs only the backend credentials and selected passphrase. Missing fields or authentication errors stop the task. Keep secrets out of command arguments, Git, shell tracing and CI.

### Adopt the bucket once

Confirm the account and bucket in 1Password because the CLI can mask both in output. Run each command separately and stop on error.

```sh
task r2:init
task r2:import
task r2:plan
```

The [provider import](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/r2_bucket.md#import) reads `<account_id>/<bucket_name>/default` and records `cloudflare_r2_bucket.state` in `r2/terraform.tfstate`. Import writes remote state and a temporary lock. It leaves the bucket settings unchanged. **Require a no-change plan.** Investigate any difference, including the actual location assigned by Cloudflare. Never approve bucket creation or replacement to reconcile a mismatch.

Back up the encrypted state object outside the bucket. Run `task cloudflare:init`, `task unifi:init`, `task proxmox:init` and `task talos:init`. Each task selects its own passphrase automatically.

### Subsequent use

After a fresh checkout, switching to Terragrunt or removing a unit’s cache, rerun the applicable initialization task with matching credentials. The bucket, state keys and encryption settings are unchanged. Stop and investigate any unexpected state migration prompt. Skip import when the bucket is already tracked. For a later intentional bucket change, review `task r2:plan` and then the fresh interactive plan from `task r2:apply`. The apply task checks for the imported resource in state first. Keep the bucket through cluster rebuilds. `prevent_destroy` guards against planned deletion while the resource stays in configuration. It cannot prevent deletion through Cloudflare.

## Locking and recovery

All five roots use the [OpenTofu S3 backend](https://opentofu.org/docs/language/settings/backends/s3/) with [R2 compatibility settings](https://developers.cloudflare.com/terraform/versioning-with-git/store-state-remotely/) and native lock files. Before commissioning, use a separate scratch bucket to test concurrent writers, lock release, encrypted state and recovery for each root. Each lock protects only its own state key. Serialize changes spanning multiple roots. Never reuse a production key for a scratch test. Use absolute paths outside the checkout for saved plans because relative paths resolve inside the disposable cache.

[R2 lacks S3 bucket versioning](https://developers.cloudflare.com/r2/api/s3/api/). Retain timestamped copies of the **encrypted objects** outside the bucket after import, after successful changes and before destructive operations. Record the root and Git revision. Keep old encryption keys while their snapshots exist. Test restore to a separate bucket, verify state lineage and serial, and compare with the actual machines before resuming work. If state unexpectedly disappears, stop and verify the account, bucket, key and workspace. Never apply an empty replacement state or break an active lock.

If the bucket was deleted, recreate it manually with matching settings and restore the encrypted objects to their original keys before resuming work. If only the bucket mapping is lost and no usable backup for it survives, verify the bucket identity and absence of the mapping, then repeat `task r2:init`, `task r2:import` and `task r2:plan`. Reimport cannot recover other roots' state. A new checkout alone is never a reason to reimport.

Machine definitions, Talos identity and bootstrap, the Argo CD handoff and the one-time OpenTodo restore belong in later changes. Keep application backups and cluster recovery credentials independent of OpenTofu state.
