# OpenTofu for the Talos rebuild

The R2 bootstrap manages one private state bucket. The Proxmox and Talos roots read the proposed inventory and have no managed resources or data sources yet. Ansible and Argo CD still manage the existing cluster. Merging this change runs no provisioning.

| Root | Provider | Encrypted state in the default workspace |
| --- | --- | --- |
| [r2](r2/) | [cloudflare/cloudflare](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/r2_bucket.md) | Local `infra/r2/terraform.tfstate` |
| [proxmox](proxmox/) | [bpg/proxmox](https://github.com/bpg/terraform-provider-proxmox) | R2 `proxmox/terraform.tfstate` |
| [talos](talos/) | [siderolabs/talos](https://github.com/siderolabs/terraform-provider-talos) | R2 `talos/terraform.tfstate` |

The [Technitium plan](technitium.md) puts the two DNS LXCs and the Talos VMs in the **same Proxmox root and state**. The root reads the resolver identities separately from the Talos nodes and the prebuilt NixOS template pin from [versions.yaml](versions.yaml). There are no download or container resources yet. Keep DNS running during Kubernetes rebuilds and never destroy the whole Proxmox root.

NixOS will install and run Technitium. A future `infra/technitium` root will manage DNS configuration through its API once the primary is reachable.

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

## Bootstrap the state bucket

**Operator procedure for a future deployment.** Skip this section for PR checks. Use one trusted checkout on the LAN and the default workspace. A second checkout cannot see the local state or lock. Restore the current state before switching machines.

Enable R2 on the Cloudflare account. Inject these variables from 1Password at runtime. Keep secrets out of command arguments, shell tracing, Git and CI. Use a distinct stable passphrase per root and keep independent recovery copies. [OpenTofu encryption](https://opentofu.org/docs/language/state/encryption/) enforces AES-GCM for state and saved plans. Losing a passphrase makes the corresponding files unreadable.

| Variable | When to supply it |
| --- | --- |
| `TF_VAR_state_passphrase` | Every operator command, including initialization. Load the selected root's high-entropy passphrase of at least 16 characters. |
| `TF_VAR_r2_account_id` | Bucket administration and remote backends. Use the same 32 lowercase hexadecimal digits throughout. |
| `TF_VAR_r2_bucket` | Bucket administration and remote backends. Choose one dedicated name such as `homelab-opentofu-state`. |
| `CLOUDFLARE_API_TOKEN` | Bucket administration only. Scope Workers R2 Storage Write to the target account. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Remote backends only. Use the bucket-scoped R2 S3 pair described below. |

1. Load the **R2 bootstrap** passphrase, account, bucket and Cloudflare token. Run `task r2:init` to initialize the local backend. If the bucket already exists, follow the recovery instructions before planning.
2. Run `task r2:plan`. On first creation expect only `cloudflare_r2_bucket.state`. Verify the account, name, default jurisdiction and Western Europe location preference. Keep public access disabled and avoid expiration rules on state objects.
3. When ready to create the bucket, run `task r2:apply`. It computes a fresh plan and asks for confirmation. Recheck the changes before approving. Run `task r2:plan` again and require no changes.
4. Back up the encrypted local state outside this checkout and outside the bucket after every change. Record the revision and test recovery with the escrowed passphrase. Keep the bucket through cluster rebuilds. `prevent_destroy` guards planned deletion while the resource stays in configuration. It cannot prevent deletion through Cloudflare.
5. Remove the admin token from the session. Create an [R2 Object Read & Write token](https://developers.cloudflare.com/r2/api/tokens/) scoped to this bucket. It needs object deletion for lock release and can access both state keys. Store the access key pair separately from DNS, tunnel and backup credentials.
6. Load the S3 pair and the **Proxmox** passphrase, then run `task proxmox:init`. Switch to the **Talos** passphrase before `task talos:init`. These commands contact R2. Never reuse a production key for a scratch test. Save plans under `infra/_out/` or outside the checkout.

### Recover the bucket mapping

Stop all writers. Restore the latest encrypted bootstrap state and its matching passphrase, then initialize and review a plan. If no usable copy survives but the bucket still exists, verify its identity and use a clean checkout with the bootstrap variables loaded. The pinned provider supports [import by account, name and jurisdiction](https://github.com/cloudflare/terraform-provider-cloudflare/blob/v5.30.0/docs/resources/r2_bucket.md#import).

```sh
task r2:init
tofu -chdir=infra/r2 import cloudflare_r2_bucket.state "$TF_VAR_r2_account_id/$TF_VAR_r2_bucket/default"
task r2:plan
```

Investigate any difference before applying. Back up the recovered state. Import only restores the bucket mapping. Missing remote state objects require their own backups.

## Locking and recovery

The Proxmox and Talos roots use the [OpenTofu S3 backend](https://opentofu.org/docs/language/settings/backends/s3/) with [R2 compatibility settings](https://developers.cloudflare.com/terraform/versioning-with-git/store-state-remotely/) and native lock files. Before commissioning, use a separate scratch bucket to test concurrent writers, lock release, encrypted state and recovery for each root. Each lock protects only its own state key. Serialize changes spanning both roots.

[R2 lacks S3 bucket versioning](https://developers.cloudflare.com/r2/api/s3/api/). Retain timestamped copies of the **encrypted objects** outside the bucket after successful changes and before destructive operations. Record the root and Git revision. Keep old encryption keys while their snapshots exist. Test restore to a separate bucket, verify state lineage and serial, and compare with the actual machines before resuming work. If state unexpectedly disappears, stop and verify the account, bucket, key and workspace. Never apply an empty replacement state or break an active lock.

Machine definitions, Talos identity and bootstrap, the Argo CD handoff and the one-time OpenTodo restore belong in later changes. Keep application backups and cluster recovery credentials independent of OpenTofu state.
