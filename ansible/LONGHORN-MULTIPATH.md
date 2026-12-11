# Longhorn and multipath

On the two K3s storage VMs, `multipathd` is running and has claimed the new
Mealie Longhorn device, preventing it from being formatted and mounted. These
VMs use QEMU virtual disks; at investigation time neither VM had an intended
multipath map. The only observed map, `mpatha` on `pve-k3s-01`, held Mealie's
Longhorn device. The Proxmox hosts have their own storage configuration and
are not targeted by this playbook.

Before applying, inspect the current maps, storage and dependencies on each VM
with `multipath -ll`, `lsblk`, and `lsof`. Confirm that multipath is not needed,
that backups are recoverable, and schedule a maintenance window. Stopping the
daemon or removing a map that is in use can disrupt storage. The `cluster` role disables multipath only on inventory hosts with
`disable_multipath: true`; the two K3s storage VMs are opted in. The targeted
playbook uses those same role tasks, running serially on the two named VMs,
and stops, disables and masks both the service and its activation socket.
Absent units are skipped. It does not remove packages, maps or volumes, or
change configuration on Proxmox.

From `ansible/`, preview and then run the targeted playbook:

```sh
ansible-playbook longhorn-multipath.yaml --check --diff
ansible-playbook longhorn-multipath.yaml
```

The playbook refuses to proceed on a host with existing multipath maps. After
checking every map and confirming it is safe to stop the daemon, the operator
can explicitly acknowledge the maps for the affected host with `--limit` and
`-e multipath_allow_existing_maps=true` on both the preview and the run. This
does not remove a map or prove it is unused. Review and run on each host
separately, checking storage health before proceeding to the next host.

An existing map can remain after the daemon stops. For Mealie, match the
Longhorn device's major/minor number to its underlying device and map; inspect
holders and open users and verify the map is unused before considering removal
of that specific map. Do not flush all maps or force-format a device. Refer to
the [Longhorn troubleshooting guide](https://longhorn.io/kb/troubleshooting-volume-with-multipath/).

After resolving the existing map, verify Mealie's PVC attaches, both replicas
are healthy, the pod is ready, and Authentik login works. Change Mealie's
default administrator password immediately after first startup.
