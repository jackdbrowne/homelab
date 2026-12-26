# Infrastructure upgrades

`upgrade.yaml` reconciles the K3s version, kube-vip static-pod template, and
Gateway API bundle declared in the checkout. A merged PR does not deploy changes.
Run from `ansible/` with the normal inventory, vault access and SSH privileges.
Review release notes, the upgrade path, compatibility and the versions in the
checkout first. This playbook does not provision hosts or upgrade OS packages.

Before a maintenance window, check cluster and storage health, ensure console
access and a tested recovery plan, and preserve a restorable etcd snapshot
outside the cluster. Back up workload data separately: an etcd snapshot does
not contain volume data. Confirm the cluster can tolerate a server restart and
plan workload handling. The playbook does not drain nodes or test application
traffic. Do not use `--limit`, tags, or `--start-at-task` to bypass its gates.

Preview the tasks and check syntax without changing hosts:

```sh
ansible-playbook upgrade.yaml --syntax-check
ansible-playbook upgrade.yaml --list-tasks
```

To reconcile the checkout:

```sh
ansible-playbook upgrade.yaml -e upgrade_restore_plan_confirmed=true
```

The confirmation means the operator has verified independent backups and the
restore plan. It is required only if K3s needs reconciliation. The playbook
intentionally rejects check mode: service restarts, static-pod replacement and
CRD reconciliation cannot be safely simulated by this workflow.

The playbook checks all server versions and requires the restore-plan confirmation
before making any changes if a K3s version differs. It then checks health and
processes servers one at a time. It compares the
installed binary and running node version with the pinned K3s version; if either
differs, it saves a local etcd snapshot on that server, downloads the pinned
binary and restarts K3s. Local snapshots are not independently verified backups.
A matching version does not trigger a K3s restart. Review the upgrade path yourself;
the playbook does not determine whether a version change or downgrade is safe.

On servers with `k3s_server_vip_enabled`, it renders the kube-vip static-pod
manifest. When the manifest changes it waits for a new, Ready mirror pod with
the desired image. It does not install the separate DaemonSet template or manage
static pods on non-participating servers. The Gateway API experimental bundle
is applied once, using the same mechanism as the Cilium provisioning role. Its
version is checked after application; reverting CRDs may not reverse stored
schema changes safely.

Health gates check the API through the VIP, all inventory servers' Ready and
EtcdIsVoter conditions, the participating kube-vip pods, and Cilium and CoreDNS
rollout status. They are not proof of etcd quorum, storage or end-to-end traffic
health. A failure stops the play: investigate before retrying. After the run,
check nodes, storage, Argo CD, Gateway/HTTPRoute conditions and representative
internal and external traffic. K3s downgrade or etcd restore requires a
version-specific recovery procedure; don't blindly revert a PR or restart the
remaining servers.

The isolated K3s no-op and restore-plan tests can be run with:

```sh
python3 -m unittest discover -s ansible/tests -p "test_upgrade_k3s.py"
```
