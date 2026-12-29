# OpenTofu for the Talos rebuild

These two independent roots declare providers, read the proposed inventory and configure remote state. They contain **no managed resources or data sources**. Ansible and Argo CD still manage the existing cluster. Merging these files does not provision machines, initialize the bucket or start a migration.

| Root | Provider | R2 key in the default workspace |
| --- | --- | --- |
| [proxmox](proxmox/) | [bpg/proxmox](https://github.com/bpg/terraform-provider-proxmox) | `proxmox/terraform.tfstate` |
| [talos](talos/) | [siderolabs/talos](https://github.com/siderolabs/terraform-provider-talos) | `talos/terraform.tfstate` |

[cluster.yaml](cluster.yaml) describes the two proposed storage VMs. Their addresses are still in use by K3s. The third voter, API VIP, hypervisor placement, disk identifiers and NIC reservations must be decided before provisioning. The Pi currently runs qnetd. It is intentionally absent from the Talos inventory.

[versions.yaml](versions.yaml) records initial lab targets. The Talos provider pin is a [prerelease built with the 1.15 SDK](https://github.com/siderolabs/terraform-provider-talos/releases/tag/v0.13.0-beta.1). Verify installation, an unchanged repeat plan, upgrades and recovery in a disposable environment before relying on this combination.

## Check a change

Install the OpenTofu version in [../.opentofu-version](../.opentofu-version). From the repository root, run `task check` with Task v3 or use the same script directly.

```sh
sh infra/check.sh
```

The script checks formatting and runs `init -backend=false -lockfile=readonly` and `validate` in each root with temporary OpenTofu data directories. It needs registry access for provider downloads. No Cloudflare, Proxmox or Talos credentials are required. The PR workflow runs only these checks.

After intentionally changing a provider pin, refresh its committed lock file. For example, for the Talos root, run the following in a clean checkout without a configured backend.

```sh
tofu -chdir=infra/talos init -backend=false -upgrade
tofu -chdir=infra/talos providers lock -platform=darwin_arm64 -platform=linux_amd64
```

## Enable remote state later

**This step contacts Cloudflare.** Skip it for local validation and PR checks.

1. Create a dedicated private R2 bucket independently of these roots. Use the default R2 jurisdiction for the configured endpoint. Issue a bucket-scoped S3 token that can list, read, write and delete objects. Deletion is needed to release locks. A token scoped to this bucket can access both keys. Keep it separate from ExternalDNS, tunnel and backup credentials.
2. Store a different high-entropy passphrase per root in 1Password with an independent recovery copy. Keep it stable across invocations. The [encryption configuration](https://opentofu.org/docs/language/state/encryption/) enforces AES-GCM for state and saved plans. Losing a passphrase prevents recovery of the corresponding files.
3. Use a trusted local session and inject the following environment variables at runtime. Keep credentials out of command arguments, Git, shell tracing and CI logs.

| Variable | Value |
| --- | --- |
| `TF_VAR_r2_account_id` | Cloudflare account ID, 32 lowercase hexadecimal characters |
| `TF_VAR_r2_bucket` | Existing private bucket name |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | R2 S3 access key pair for that bucket |
| `TF_VAR_state_passphrase` | Encryption passphrase for the selected root, at least 16 characters |

Use the default workspace and initialize one root at a time. For example, with the Proxmox passphrase loaded, run `tofu -chdir=infra/proxmox init -input=false -lockfile=readonly`. Switch to the Talos passphrase before initializing `infra/talos`. Never reuse a production key for a scratch test. Save any future plans under `infra/_out/` or outside the checkout.

## Locking and recovery

Both roots use the [OpenTofu S3 backend](https://opentofu.org/docs/language/settings/backends/s3/) with [R2 compatibility settings](https://developers.cloudflare.com/terraform/versioning-with-git/store-state-remotely/) and native lock files. Before commissioning, use a separate scratch bucket to test concurrent writers, lock release, encrypted state and recovery for each root. Each lock protects only its own state key. Serialize changes spanning both roots.

[R2 lacks S3 bucket versioning](https://developers.cloudflare.com/r2/api/s3/api/). Retain timestamped copies of the **encrypted objects** outside the bucket after successful changes and before destructive operations. Record the root and Git revision. Keep old encryption keys while their snapshots exist. Test restore to a separate bucket, verify state lineage and serial, and compare with the actual machines before resuming work. If state unexpectedly disappears, stop and verify the account, bucket, key and workspace. Never apply an empty replacement state or break an active lock.

Machine definitions, Talos identity and bootstrap, the Argo CD handoff and the one-time OpenTodo restore belong in later changes. Keep application backups and cluster recovery credentials independent of OpenTofu state.
