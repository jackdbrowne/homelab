# Ansible-managed infrastructure upgrades

`upgrade.yaml` reconciles the repository's existing Ansible roles against a
running cluster. It uses the versions and configuration in the checkout, so
merging a change alone does not apply it. Run from `ansible/` with the configured
inventory, vault access and SSH privileges. Review the changes and upstream
upgrade or rollback guidance before running it.

The playbook runs the server roles (`k3s_prereq`, `helm` and `k3s_server`) on
one server at a time. It then reconciles monitoring CRDs and the cluster-level
`cilium`, `coredns`, `sealed_secrets` and `argocd` roles. These are the same roles
used during provisioning: their tasks can update packages, files, services,
networking, CRDs, secrets and Kubernetes resources. Argo CD may also reconcile
resources affected by the chart roles. Read the role changes and rendered
resources before applying them; this is not a version-only update.

The host `cluster` role is intentionally excluded: it includes disk formatting,
OS package upgrades and possible reboots. Provisioning and OS maintenance need
their own review and procedure. Likewise, GitOps applications are normally
managed by Argo CD, not this playbook. When adding a new Ansible role, decide
whether it is safe for a rolling server or cluster-level upgrade before adding
it to the relevant role list in `upgrade.yaml`; do not put provisioning-only
tasks in the routine path.

## Before running

1. Review the exact checkout, roles, inventory, release notes and upgrade paths.
   Confirm that cluster-level role reconciliation and any CRD changes are safe.
2. Verify API, etcd, nodes, storage and workloads are healthy. Confirm that the
   cluster can tolerate a server restart; decide how to handle its workloads.
   The playbook does not drain nodes or exercise application traffic.
3. Verify independent, restorable etcd and workload backups, console access and
   a recovery plan. An etcd snapshot does not back up application volumes.
4. Inspect the task list and syntax. Avoid `--diff` when secrets could appear
   in output. The role list is dynamic, so `--list-tasks` does not expand every
   role task; inspect those files separately.

```sh
ansible-playbook upgrade.yaml --syntax-check
ansible-playbook upgrade.yaml --list-tasks
```

## Reconcile

```sh
ansible-playbook upgrade.yaml -e upgrade_restore_plan_confirmed=true
```

That flag records the operator's confirmation of the recovery plan; the playbook
does not create or verify backups. Run against the full server inventory. Do
not use `--limit`, tags or `--start-at-task` to bypass health gates. Check mode
is rejected because it cannot safely simulate service restarts, static-pod
replacement or CRD reconciliation.

The server play checks health before and after every server and stops on failure.
The K3s role retains the existing provisioning behavior by default; in this
playbook's reconciliation mode, it restarts K3s when its binary, runtime
version, service, server config, registry or kubelet config changed. If a
kube-vip static-pod manifest changes, it waits for a replacement Ready pod and
checks health before continuing. Other role tasks may still make changes on a
repeat run; review their individual behavior rather than assuming a full no-op.

The health gates check the API through the VIP, all inventory servers' Ready and
EtcdIsVoter conditions, the participating kube-vip pods, and Cilium and CoreDNS
rollout status. They are not proof of etcd quorum, storage or end-to-end traffic
health. If a gate fails, stop and investigate before retrying. After the run,
check nodes, storage, Argo CD, Gateway/HTTPRoute conditions and representative
internal and external traffic. Downgrades or etcd restores require version-specific
procedures; do not blindly revert a PR or restart the remaining servers.

Test the local K3s service decision without touching a cluster:

```sh
ansible-playbook -i localhost, tests/upgrade-service-state.yaml
```
