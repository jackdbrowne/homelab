# Plan for managing the Technitium LXCs

Keep both LAN resolvers running through the Kubernetes rebuild. Adopt existing containers where possible and prove that a replacement can be built from Git and an encrypted DNS backup. Schedule any DNS cutover separately from the K3s outage. This is a plan only.

| Node | Address | Dependency to preserve |
| --- | --- | --- |
| `pve-tdns-01.dns.brwn.network` | `192.168.10.11` | Primary, RFC 2136 updates and the HTTPS API for the cluster exporter |
| `pve-tdns-02.dns.brwn.network` | `192.168.10.12` | Secondary, independent DNS service and TLS probe |

These identities come from the [exporter](../kubernetes/monitoring/prometheus/technitium-metrics.yaml), [probes](../kubernetes/monitoring/prometheus/technitium-probes.yaml) and [ExternalDNS deployment](../kubernetes/networking/external-dns/technitium-deployment.yaml). Confirm them against Proxmox and Technitium before importing anything.

## 1. Inventory and recovery

- Record each CT ID, Proxmox host, storage, mount points, OS and template, CPU, memory, unprivileged mode, features, boot policy, bridge, VLAN, gateway, prefix, firewall and MAC. Check IDs, addresses, capacity and reservations against the Talos VMs. Place one resolver on each physical host. Review any move separately.
- Back up each container and export [Technitium settings](https://github.com/TechnitiumSoftware/DnsServer/blob/master/APIDOCS.md#backup-settings) including zones, catalogs, cluster and authentication settings, web service settings, apps and filtering rules. Check separately for certificates, renewal jobs, TSIG and DNSSEC keys and volumes outside the backups. Encrypt and store copies off-host. Prove restoration on an isolated network without connecting a duplicate node to production.
- Document how a recovery workstation can resolve Cloudflare, GitHub and package hosts if both resolvers are down. Test an independent resolver and Proxmox management access with verified TLS. Keep recovery credentials and backups accessible without Kubernetes or SSO.

## 2. Declare the containers in OpenTofu

Add a separate `infra/technitium/` root after [R2 bootstrap](README.md#bootstrap-the-state-bucket). Use `technitium/terraform.tfstate`, native locking, a dedicated passphrase and the same encryption and independent backups as the VM root. A bucket-wide token can read all three remote objects. Keep DNS out of the Talos inventory and cluster teardown tasks.

Pin `bpg/proxmox` and commit its lock file. Read a non-secret DNS inventory keyed by stable hostnames. Use one [proxmox_virtual_environment_container](https://github.com/bpg/terraform-provider-proxmox/blob/v0.127.0/docs/resources/virtual_environment_container.md) per entry with explicit placement, IDs, sizing, disks, networking, startup policy, SSH public keys and `prevent_destroy`. Use a least-privilege Proxmox identity and verified TLS. Extend `task check` and add separate DNS init, plan and interactive apply tasks.

- **Existing LXCs** — Match observed settings first. Import by `<node_name>/<vm_id>` into the matching resource address. Reconcile provider defaults and creation-only fields until an ordinary plan shows zero changes. Stop on replacement, restart or disk changes. Back up the encrypted mapping before any later change.
- **Fresh deployment** — Pin and verify a compatible OS template on the target storage. Provision an unprivileged LXC with a new ID, unique MAC and isolated test IP. Rehearse creation and recovery before reusing production addresses. Never start two machines with the same identity.

## 3. Configure DNS and roll out one node at a time

Use a dedicated, idempotent Ansible role and inventory group outside K3s provisioning for the pinned Technitium release, service, firewall, TLS renewal and API configuration. Keep credentials in 1Password or Ansible Vault and suppress sensitive output. Keep DHCP disabled. Gate restore and cluster membership changes behind explicit operator actions.

For a new pair, recover or initialize the primary first, then join the secondary. Confirm [cluster synchronization and catalog membership](https://blog.technitium.com/2025/11/understanding-clustering-and-how-to.html) and verify every forward and reverse zone on both nodes. For a working pair, change the secondary first, check service and replication, then schedule primary work. Pause DNS writers during primary maintenance. Fence an old instance before assigning its identity to a replacement.

## 4. Verify and recover

1. From the LAN test each server directly over UDP and TCP port 53. Match the [blackbox checks](../kubernetes/monitoring/prometheus/blackbox-values.yaml) for internal, public, reverse and blocked names. Verify HTTPS on 53443 with each server's name and check certificate renewal. Confirm clients can resolve with either node unavailable.
2. Preserve the `brwn.network` zone, restricted TSIG updates and AXFR to `.11`, TXT owner `my-cluster` and upsert-only policy. Test a disposable record and replication, then remove it. Resume only one production writer. After Argo handoff verify the [read-only exporter and probes](../kubernetes/monitoring/prometheus/technitium-monitoring.md). The exporter relies on the primary, so monitor each resolver independently.
3. Require an unchanged repeat plan and a second configuration run with no unintended changes. On failure, stop the rollout, keep the healthy resolver serving and fence the failed replacement. Restore the affected container and latest consistent DNS data, verify zone serials and membership, then reconcile OpenTofu state before resuming writes.
