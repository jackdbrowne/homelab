# Ansible-managed infrastructure upgrades

`upgrade.yaml` is an opt-in dispatcher for role-specific upgrade tasks. It uses
the versions and configuration in the checkout; merging a PR alone does not
apply them. Run it from `ansible/` with the configured inventory, vault access
and SSH privileges. Review the role tasks, changes, upstream release notes,
compatibility and supported upgrade path before running it.

The dispatcher does no upgrade work without an explicit selection. Select roles
with `upgrade_roles` as a JSON list. The registry in `vars/upgrade.yaml` defines
valid names and their execution order; unknown or duplicate names fail before
any upgrade tasks run. Server roles run on each server one at a time, followed
by selected cluster roles once. Health is checked after each selected role. Every registered role supplies `upgrade.yaml`
and `upgrade_preflight.yaml`; add both and register its scope when extending
the workflow. A preflight may be empty when its checks are documented as manual.

Currently available roles:

- `helm`: checks the installed version and reconciles the pinned Helm binary on
  servers. It requires an executable installed binary, refuses a downgrade and
  does not run the full Helm setup role.
- `kube_vip`: reuses the K3s server role's API VIP configuration tasks; it may
  apply Netplan and update or remove a static-pod manifest. It refuses image
  downgrades and waits for a changed participating pod to be replaced and Ready.
- `k3s_server`: reuses the K3s prerequisites and server role, including the API
  VIP tasks. It checks installed and running versions before making changes,
  rejects downgrades (including K3s build downgrades) and skips of more than one
  Kubernetes minor version. This is a guard, not a full compatibility check.
- `gateway_api`: applies the pinned experimental Gateway API bundle once,
  using the same task as Cilium provisioning. It refuses bundle downgrades and
  checks the CRD bundle version. Review compatibility and CRD changes first.

The host `cluster` role, OS package upgrades, disk provisioning, and
Argo-managed chart applications are excluded. The dispatcher does not support
agent-node upgrades; K3s server preflight fails if the inventory contains agents. A K3s server
upgrade also reconciles the server's kube-vip configuration, so review that
configuration even if `kube_vip` is not separately selected.

## Before running

1. Review the exact checkout and selected roles, rendered changes, inventory,
   upstream compatibility and upgrade/rollback paths. Each role may make
   changes beyond its version pin.
2. Check API, etcd, nodes, storage and workloads. Confirm the cluster can
   tolerate a server restart and plan workload handling. The playbook does not
   drain nodes or test application traffic.
3. Verify independent, restorable etcd and workload backups, console access and
   a recovery plan. An etcd snapshot does not contain volume data. The
   dispatcher does not create or verify backups.
4. Inspect syntax and the dispatcher task list. Dynamic role tasks are not
   expanded in `--list-tasks`; review each selected role separately. Avoid
   `--diff` where secrets could appear in output.

```sh
ansible-playbook upgrade.yaml --syntax-check
ansible-playbook upgrade.yaml --list-tasks
```

## Reconcile selected roles

```sh
ansible-playbook upgrade.yaml -e '{"upgrade_roles":["k3s_server"],"upgrade_restore_plan_confirmed":true}'
```

Choose the desired role names; more than one can be selected. The confirmation
records that the operator has verified backups and the recovery plan. Runs with
selected roles require the full server inventory and reject check mode: neither
service restarts nor CRD reconciliation can be safely simulated by this
workflow. Do not use `--limit`, tags or `--start-at-task` to bypass the gates.

Health gates check API readiness through the VIP, all inventory servers' Ready
and EtcdIsVoter conditions, participating kube-vip pods, and Cilium and CoreDNS
rollout status. They do not prove etcd quorum, storage health or end-to-end
traffic. A failure stops the play; investigate before retrying. After the run,
check nodes, storage, Argo CD, Gateway/HTTPRoute conditions and representative
internal and external traffic. Downgrades or etcd restores require
version-specific recovery procedures; do not blindly revert a PR or restart
the remaining servers.

The K3s role preserves the provisioning restart behavior by default. In this
upgrade workflow it restarts only when its binary, running version, service,
server config, registry or kubelet config differs. Other role tasks may still
make changes on a repeat run; review their behavior individually.

To run the isolated dispatcher and role-version tests from `ansible/`:

```sh
python3 -m unittest discover -s tests -p 'test_upgrade_dispatcher.py'
ansible-playbook -i localhost, tests/upgrade-service-state.yaml
ansible-playbook -i localhost, tests/upgrade-role-syntax.yaml --syntax-check
```
