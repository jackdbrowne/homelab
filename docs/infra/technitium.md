# Technitium on prebuilt NixOS LXCs

Keep DNS available through the K3s outage. Schedule the OS migration separately. This PR records the two resolver identities and a template for testing. Provisioning, NixOS activation and DNS API changes are future work.

| Layer | Owner | State |
| --- | --- | --- |
| Template, LXCs and Talos VMs | Existing [Proxmox root](../../infra/proxmox/technitium.tf) using `bpg/proxmox` | Shared encrypted `proxmox/terraform.tfstate` |
| OS, Technitium service, firewall, TLS renewal and backup timers | NixOS configuration and a pinned flake | Git plus persistent per-node data and independent backups |
| Static DNS configuration | Future `infra/technitium` root using `ilijamt/technitium` | Encrypted `technitium/terraform.tfstate` with its own passphrase and lock |
| Dynamic Kubernetes records and ownership TXT records | ExternalDNS | Technitium zones |

| Node | Address | Dependency to preserve |
| --- | --- | --- |
| `pve-tdns-01.dns.brwn.network` | `192.168.10.11` | Primary, RFC 2136 updates and the HTTPS API for the cluster exporter |
| `pve-tdns-02.dns.brwn.network` | `192.168.10.12` | Secondary, independent DNS service and TLS probe |

These identities come from the [exporter](../../kubernetes/monitoring/prometheus/technitium-metrics.yaml), [probes](../../kubernetes/monitoring/prometheus/technitium-probes.yaml) and [ExternalDNS deployment](../../kubernetes/networking/external-dns/technitium-deployment.yaml). Confirm them against Proxmox and Technitium before importing anything.

## 1. Inventory and recovery

- Record each CT ID, Proxmox host, storage, mount points, OS and template, CPU, memory, unprivileged mode, features, boot policy, bridge, VLAN, gateway, prefix, firewall and MAC. Check IDs, addresses, capacity and reservations against the Talos VMs. Place one resolver on each physical host. Review any move separately.
- Back up each container and export [Technitium settings](https://github.com/TechnitiumSoftware/DnsServer/blob/master/APIDOCS.md#backup-settings) including zones, catalogs, cluster and authentication settings, web service settings, apps and filtering rules. Check separately for certificates, renewal jobs, TSIG and DNSSEC keys and volumes outside the backups. Encrypt and store copies off-host. Prove restoration on an isolated network without connecting a duplicate node to production.
- Document how a recovery workstation can resolve Cloudflare, GitHub and package hosts if both resolvers are down. Test an independent resolver and Proxmox management access with verified TLS. Keep recovery credentials and backups accessible without Kubernetes or SSO.

## 2. Qualify the prebuilt template

1. Use the [Hydra Proxmox LXC build](https://hydra.nixos.org/build/359313623) pinned by URL and SHA-256 in [the Proxmox unit](../../infra/proxmox/technitium.tf). Retain a verified copy for recovery. Use the published x86_64 archive directly. No custom image build or Mac-based Linux builder is required.
2. In `infra/proxmox`, use [proxmox_download_file](https://github.com/bpg/terraform-provider-proxmox/blob/v0.127.0/docs/resources/download_file.md) with `vztmpl` storage and SHA-256 verification. Download once per distinct storage location. Use a versioned filename and retain the previous template. A pin update must never silently replace either resolver.
3. Test an unprivileged [NixOS LXC](https://github.com/bpg/terraform-provider-proxmox/blob/v0.127.0/docs/resources/virtual_environment_container.md) on an isolated network with a spare ID, address and MAC. Verify the actual Proxmox version handles `nixos`, hostname, static networking, SSH key injection, console recovery and reboot before relying on remote activation. Stop if unattended access fails. Keep production addresses fenced from the test.
4. Apply a pinned NixOS configuration on the guest using [remote rebuilds](https://wiki.nixos.org/wiki/Nixos-rebuild). Retain the Proxmox LXC module. Let Proxmox supply networking and hostname. Enable the [Technitium service](https://github.com/NixOS/nixpkgs/blob/master/nixos/modules/services/networking/technitium-dns-server.nix), verify service sandboxing and port 53, and restrict management access. Test TLS renewal on 53443, persistent data under `/var/lib/technitium-dns-server`, backups, upgrades and rollback. Supply secrets at runtime outside Git and the Nix store. NixOS generations do not restore DNS data.

## 3. Adopt and migrate through the existing Proxmox root

The [Technitium guest map](../../infra/proxmox/technitium.tf) keys both containers by hostname separately from the Talos nodes. Add reusable `modules/nixos-lxc` under `infra/proxmox` alongside `modules/talos-vm`. Use the existing provider pin, verified TLS, least-privilege credentials and state lock. Check IDs, MACs, addresses and capacity across all guests.

- **Adopt first.** Match each existing guest's actual OS and settings. Import by `<node_name>/<vm_id>` and require a no-change plan. Import preserves the installed OS. Back up the shared state before and after adoption.
- **Protect both resolvers.** Use Proxmox protection and OpenTofu `prevent_destroy`. Never destroy the shared root. Review the complete plan and reject any DNS changes during Talos work or unrelated VM changes during DNS work.
- **Replace one at a time.** Stage a new NixOS guest under a distinct resource address and temporary identity. Migrate the secondary first, then prove DNS and replication before scheduling the primary. Pause writers and take a final backup before primary cutover. Fence the previous guest and its automatic restart before moving any identity. Keep its disks available for rollback. Use in-place NixOS activation for routine upgrades.

## 4. Bootstrap and manage DNS

Use an explicitly invoked NixOS oneshot service for [cluster operations](https://github.com/TechnitiumSoftware/DnsServer/blob/master/APIDOCS.md#initialize-and-join-cluster). Check membership first. For a working pair preserve the existing cluster identity and catalog. For a fresh pair establish trusted HTTPS, restore or initialize the primary, then join the secondary. Require approval before joining because it overwrites secondary settings. Never initialize or join on routine boot. Verify [catalog synchronization](https://blog.technitium.com/2025/11/understanding-clustering-and-how-to.html) and every forward and reverse zone.

Once the primary API is healthy, qualify [ilijamt/technitium](https://github.com/ilijamt/terraform-provider-technitium/tree/v0.1.0) against the deployed server version. Give the API unit a `terragrunt.hcl` that includes [root.hcl](../../infra/root.hcl) and depends on `../proxmox` for ordering. Set `state_key = "technitium/terraform.tfstate"` in its `inputs` block and use a dedicated encryption passphrase. Verify that `task check` discovers it. A separate readiness check must confirm NixOS activation and API access before applying DNS changes. Export to private staging, remove secrets and exclude ExternalDNS and cluster-generated records. Import static records, zones, forwarding, filtering and TSIG policies incrementally. Review permissions and require a no-change plan before enabling writes. Keep DHCP disabled. Keep API tokens in 1Password and use distinct credentials for monitoring and updates.

## 5. Verify and recover

1. From the LAN test each server directly over UDP and TCP port 53. Match the [blackbox checks](../../kubernetes/monitoring/prometheus/blackbox-values.yaml) for internal, public, reverse and blocked names. Verify HTTPS on 53443 with each server's name and check certificate renewal. Confirm clients can resolve with either node unavailable.
2. Preserve the `brwn.network` zone, restricted TSIG updates and AXFR to `.11`, TXT owner `my-cluster` and upsert-only policy. Test a disposable record and replication, then remove it. Resume only one production writer. After Argo handoff verify the [read-only exporter and probes](../../kubernetes/monitoring/prometheus/technitium-monitoring.md). The exporter relies on the primary, so monitor each resolver independently.
3. Require an unchanged repeat plan and a second configuration run with no unintended changes. On failure, stop the rollout, keep the healthy resolver serving and fence the failed replacement. Restore the affected container and latest consistent DNS data, verify zone serials and membership, then reconcile OpenTofu state before resuming writes.
