# Longhorn and multipath

Longhorn V1 volumes are iSCSI block devices. On the two storage servers,
`multipathd` is running and has claimed the new Mealie device, preventing
Longhorn from formatting and mounting it. Longhorn identifies this device as
vendor `IET`, product `VIRTUAL-DISK`. The playbook adds a managed blacklist
block for that identity and reloads the existing daemon one host at a time;
it does not disable multipath or replace the existing configuration.

Before running it, check the current multipath configuration and maps on both
hosts (`multipath -t` and `multipath -ll`). Confirm that no unrelated storage
uses this vendor/product identity and that blacklist exceptions do not override
the rule. Reloading multipath configuration can affect existing maps. Schedule
an appropriate maintenance window and ensure storage backups are recoverable.

From `ansible/`, preview and then run the targeted playbook:

```sh
ansible-playbook longhorn-multipath.yaml --check --diff
ansible-playbook longhorn-multipath.yaml
```

Confirm the effective configuration (`multipath -t`) and node conditions after
each host. Existing maps may still need to be removed before a volume can be
mounted. Identify the affected Longhorn volume's device by matching major/minor
numbers, inspect its holders and map with `lsblk`, `multipath -ll`, and `lsof`,
and verify it is unused before considering removal of that specific map. Do not
flush all maps or force-format a device. The playbook does not remove maps or
modify Longhorn volumes. Refer to the [Longhorn troubleshooting guide](https://longhorn.io/kb/troubleshooting-volume-with-multipath/).

After resolving the existing map, verify Mealie's PVC attaches, both replicas
are healthy, the pod is ready, and Authentik login works. Change Mealie's
default administrator password immediately after first startup.
