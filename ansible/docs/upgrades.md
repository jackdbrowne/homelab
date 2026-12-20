# Focused infrastructure upgrades

These playbooks apply the versions and templates in the checkout being run. A
merged PR does not deploy anything by itself. Run from `ansible/`, with the
normal inventory, vault access and SSH privileges. Review the version, rendered
changes, release notes and upgrade path first; do not use these playbooks for
initial cluster provisioning. Do not use `--limit`, tags, or `--start-at-task`
to bypass their checks.

Before a maintenance window, confirm all servers and etcd members are healthy,
check storage and application health, and ensure console access and a tested
recovery plan are available. Take a restorable etcd snapshot and preserve it
outside the cluster; also back up workload data separately. An etcd snapshot is
not a workload-volume backup. Check that the cluster can tolerate a control
plane node being restarted and decide how to handle workloads on that node.
The playbooks do not drain nodes or test application traffic.

Preview the task list and syntax without changing hosts:

```sh
ansible-playbook upgrade-k3s.yaml --syntax-check
ansible-playbook upgrade-k3s.yaml --list-tasks
```

Substitute the relevant playbook name. Check mode is not an end-to-end rehearsal:
it cannot simulate service restarts, CRD reconciliation or network failover.
Avoid `--diff` when secrets could appear in task output.

## Gateway API

```sh
ansible-playbook upgrade-gateway-api.yaml
```

This applies the pinned experimental Gateway API bundle once, using the same
mechanism as the Cilium provisioning role; it does not rerun that role or the
other charts. It checks the Gateway CRD bundle version and basic cluster health.
Inspect Gateway and HTTPRoute conditions and exercise public and internal routes
afterwards. Review the CRD upgrade and rollback guidance separately; reverting
CRDs may not safely reverse stored schema changes.

## kube-vip

```sh
ansible-playbook upgrade-kube-vip.yaml
```

This renders the K3s static-pod template on one server at a time and waits for
the mirror pod to report the template's image and readiness, then checks cluster
health. Static-pod replacement can interrupt the API VIP. The separate kube-vip
DaemonSet template is not installed by this playbook. Verify API access through
the VIP, leader election and traffic after the run.

## K3s

```sh
ansible-playbook upgrade-k3s.yaml -e upgrade_restore_plan_confirmed=true
```

The confirmation means the operator has checked the restore plan and independent
backups. The playbook also saves a local etcd snapshot on the first server before
changing its binary; this is not an independently verified off-cluster backup.
It downloads the architecture-specific pinned binary and restarts each server in
turn, verifies its reported version and waits for cluster health before moving on.
A restart is performed even when the binary is already at the requested version.

All three playbooks check API readiness through the VIP, all inventory servers'
Ready and EtcdIsVoter conditions, kube-vip static-pod readiness, and Cilium and
CoreDNS rollout status. These are gates, not proof of etcd quorum health, storage
health, or end-to-end traffic. A failure stops the play; investigate and restore
health before retrying. K3s downgrade or etcd restore can be disruptive and
requires the version-specific recovery procedure; do not blindly revert a PR or
restart the remaining servers. Verify nodes, storage, Argo CD and representative
internal and external traffic after the maintenance window.
