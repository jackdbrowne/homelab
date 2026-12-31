# 🏡 Homelab GitOps

**A small K3s cluster, built with Anible and kept in shape by Argo CD.**

Two Proxmox-hosted servers and a Raspberry Pi make up the control plane. This repository captures the host configuration, cluster bootstrap and infrastructure services that keep the lab running.

`Ansible` · `K3s` · `Argo CD` · `Cilium` · `Traefik` · `Longhorn`

> This is a working homelab configuration, tailored to its own hosts, network, storage and credentials.

## 🗺️ The big picture

```mermaid
flowchart LR
    A[Ansible] -->|provisions hosts and bootstraps| K[K3s cluster]
    A -->|installs| AR[Argo CD]
    G[Git: main] -->|tracks| AR
    AR -->|reconciles| I[Infrastructure applications]
    I --> N[Networking and ingress]
    I --> S[Storage]
    I --> O[Observability]
    I --> C[Controllers and secrets]
```

Ansible installs Gateway API, Cilium, CoreDNS, Sealed Secrets and Argo CD, then creates the root Argo CD Application. That application points back to `kubernetes/bootstrap/`, which registers the projects and component Applications.

> **Changes to `main` can change the cluster.** Applications track `main` with automated sync, pruning and self-healing enabled, so removing a resource from Git can remove it from the cluster.

## 🧰 What's running

| Area | Components | Purpose |
| --- | --- | --- |
| Cluster | K3s, kube-vip | Kubernetes and a virtual API endpoint |
| Networking | Cilium, CoreDNS, external-dns | Cluster networking, load-balancer addresses and DNS |
| Ingress | Traefik, Gateway API, cert-manager | Routing and TLS certificates |
| Storage | Longhorn | Persistent storage |
| Operations | Argo CD, Sealed Secrets | Reconciliation and encrypted Kubernetes secrets |
| Observability | Prometheus, Grafana, metrics-server | Metrics and dashboards |

The manifests are the source of truth for addresses, hostnames, versions and component settings.

## 📁 Repository map

```text
ansible/
├── inventory/cluster/     Hosts, variables and encrypted vault
├── roles/                 Host setup, K3s and initial controllers
├── bootstrap.yaml         Initial SSH and sudo configuration
└── provisioning.yaml      Host and cluster provisioning

kubernetes/
├── bootstrap/             Argo CD root application, projects and apps
├── controllers/           Argo CD, cert-manager and Sealed Secrets
├── networking/            Cilium, CoreDNS, external-dns and Traefik
├── storage/               Longhorn
└── monitoring/            Prometheus, Grafana and metrics-server
```

Component directories contain Kustomizations, pinned Helm chart versions and values where applicable, and related Kubernetes resources.

## 🚀 Provisioning

Run Ansible from `ansible/` so its configuration, inventory and vault password script are picked up. The provisioning playbook requires Ansible 2.15 or newer.

### Before you start

- Ensure the control machine has SSH access and privilege escalation on the nodes, and the tools needed by the Kubernetes Kustomize/Helm lookups.
- Authenticate the 1Password CLI. `vault_password.sh` uses it to retrieve the Ansible Vault password; the encrypted inventory vault contains the Sealed Secrets key and certificate needed during bootstrap.
- Install the declared collections and ensure `community.general` and `ansible.utils`, which the playbooks also use, are installed.
- Review `inventory/cluster/hosts.yaml` and `inventory/cluster/group_vars/all/vars.yaml` against the intended hosts and disks.

```sh
cd ansible
ansible-galaxy collection install -r collections/requirements.yaml
```

### Existing cluster

Run from a reviewed checkout with a current recovery plan. Review the pins, configuration changes and release notes first. A K3s restart or kube-vip replacement can briefly interrupt traffic.

```sh
ansible-playbook provisioning.yaml --check
ansible-playbook provisioning.yaml
```

The default run reconciles Helm, the Cilium CLI, the experimental Gateway API bundle, K3s (binary, systemd unit, server config, registries and kubelet settings) and the kube-vip static pod on participating servers. Use `--tags helm`, `--tags k3s`, `--tags cilium_cli` or `--tags gateway_api` to narrow both commands. The K3s tag includes kube-vip. Unsupported selections such as `--tags kube_vip` or `--tags charts` fail preflight. Use the normal inventory and narrow the target servers with `--limit`. For example, to preview a K3s upgrade on the second server alone, run the following from `ansible/`.

```sh
ansible-playbook provisioning.yaml --check --limit pve-k3s-02 --tags k3s
```

Existing servers use their local server token unless an explicit token is configured. The first server does not have to be selected. Before any writes, each K3s target must be within one minor of every running control plane, including excluded servers. The check uses the kubelet version bundled with K3s. Finish each minor rollout before starting the next. Agent nodes can be present but this playbook only upgrades servers.

**Gateway API changes affect the entire cluster.** A limited run skips Gateway API unless you explicitly include `--tags gateway_api`. In that case the first selected server performs the cluster-wide operation once. Preflight rejects combinations of limits and tags that leave no operations selected.

- Preflight checks cluster health through a selected server, including readiness of inventory nodes outside the limit. Version checks follow the selected tags. Only K3s runs check server state, data mounts, hostname and VIP configuration. Unknown versions, downgrades and skipped K3s minor versions stop the run. A Helm major upgrade requires `-e provision_allow_helm_major=true` when applying after review. Check mode can preview the upgrade without approval.
- Check mode compares managed files and reports versions and planned K3s service state. It fetches the Gateway API manifest when selected and skips binary downloads and service changes. Review the version messages even when the recap shows zero changed files.
- Provisioning completes one server at a time. For a changed kube-vip pod definition, Ansible waits for a new mirror pod UID, the pinned image, readiness and cluster health before restarting K3s. It saves the old UID in `/etc/rancher/k3s/.kube-vip-pending` so a retry enforces the same checks even when the manifest already matches. K3s restarts when its inputs change or its running version differs. The playbook checks API readiness, node Ready and EtcdIsVoter conditions, kube-vip pods, Cilium, CoreDNS and Longhorn volumes before proceeding. These checks do not verify application traffic, backups or etcd quorum independently.
- On failure, inspect the affected server before retrying. There is no automatic rollback. Ansible records restart intent in `/etc/rancher/k3s/.restart-pending` before changing managed configuration. If interrupted, the next K3s run reloads systemd and restarts the service even if the files now match. A failure during verification may cause a second restart.

Reruns leave host preparation, disk formatting, OS updates, reboots, Netplan, kubeconfigs and controller bootstrap alone. Argo CD reconciles the components it owns.

To preview just the two networking pins in `roles/cilium/defaults/main.yaml`, run the following from `ansible/`.

```sh
ansible-playbook provisioning.yaml --check --tags cilium_cli,gateway_api
```

The CLI is checked and installed per server. Argo CD continues to manage the Cilium chart. The first selected server compares the release annotations on all Gateway API CRDs and admission policies in the experimental bundle. If a resource is missing or behind, Ansible previews the patches before host changes and reconciles the bundle once after the servers. It waits for CRD establishment and verifies the versions. It leaves resources removed from upstream in place. Review Gateway API compatibility and any required stored-version migrations before applying. Remove `--check` to apply the reviewed pins.

### Fresh cluster only

`bootstrap.yaml` configures sudo and disables SSH password and root login. Verify key access first. Review the disk mapping carefully because initial provisioning can format configured disks, upgrade the OS, reboot hosts and merge a context into the control machine's kubeconfig.

```sh
# Only if SSH and sudo setup is needed
ansible-playbook bootstrap.yaml

# Only for a fresh installation across the entire inventory
ansible-playbook provisioning.yaml -e provision_bootstrap=true
```

A fresh bootstrap requires all servers to lack K3s state and previous bootstrap checkpoints. Check mode stops after preflight.

#### Resume an interrupted bootstrap

Inspect the failure and each server before retrying. Use the same Git commit, unchanged configuration and complete ordered inventory without tag filters. The first server must have a checkpoint. Preview the stages before applying.

```sh
ansible-playbook provisioning.yaml --check -e provision_bootstrap=true -e provision_resume=true
ansible-playbook provisioning.yaml -e provision_bootstrap=true -e provision_resume=true
```

Each server records its progress in `/var/lib/homelab-bootstrap`. A `prepared` server skips host preparation and retries installation. On the first server this includes fetching and merging the kubeconfig again when local `kubectl` is available. A failed merge leaves the existing local config intact. A `started` server must pass a local API check and skips server provisioning. Hosts without a checkpoint or K3s state still run full preparation, including any configured disk formatting and reboots. If preparation itself failed, inspect the partial host changes before retrying.

Once all servers have started, the playbook reapplies Gateway API and controller bootstrap, then removes checkpoints after handoff. If the root Argo CD Application already exists, investigate reconciliation there. Do not remove state to bypass these checks or use resume for node replacement or disaster recovery.

`reset.yaml` is not a documented recovery procedure: it references a `k3s` role and `reset` task that are absent from this repository. Do not rely on it without first resolving that dependency and understanding its effects.

## 🔧 Making a change

1. **Edit the component.** Update its `values.yaml`, Kustomization or resource manifests. Helm-based components declare their chart and pinned version in `kustomization.yaml`; Argo CD renders these with Helm enabled.
2. **Adding a component?** Create its Kustomization and an Application in `kubernetes/bootstrap/`, register the Application in that directory's `kustomization.yaml`, and choose an appropriate project and destination.
3. **Check dependencies.** Consider CRDs, namespaces, storage, DNS and Gateway routes before merging.
4. **Render locally.** Use the checks below, then review the change knowing Argo CD will reconcile `main`.

### Local checks

From the repository root:

```sh
# Argo CD projects and Applications
kustomize build kubernetes/bootstrap >/dev/null

# A component without Helm charts
kustomize build kubernetes/networking/external-dns >/dev/null

# A Helm-based component (requires Helm and chart access)
kustomize build --enable-helm kubernetes/networking/cilium >/dev/null
```

From `ansible/`, `ansible-playbook provisioning.yaml --syntax-check` checks playbook syntax when the required collections and vault access are available. Run `python3 tests/test_provisioning.py` for offline tests with simulated hosts. Rendering and syntax checks do not establish that a change will work on the live cluster.

## 🔐 Secrets and recovery

Kubernetes credentials use Sealed Secrets. Preserve the controller's sealing key and certificate for recovery; do not commit plaintext secrets or kubeconfigs. Ansible Vault protects the bootstrap key material, with its password retrieved through 1Password.
