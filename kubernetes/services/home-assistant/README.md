# Home Assistant

Home Assistant Container runs as a single replica with a 20 GiB Longhorn claim
at `/config`. The `Recreate` strategy stops the old pod before starting the new
one during a rollout. The namespace and claim require approval for Argo CD
pruning and are retained when Argo CD deletes the Application.

This setup assumes devices and companion services are reachable by IP. If an
integration needs multicast discovery or a local radio, check its networking
or device requirements before adding it.

## First start

After the Application syncs, open a local port forward for onboarding.

```sh
kubectl -n home-assistant port-forward svc/home-assistant 8123:8123
```

Open <http://localhost:8123> and complete onboarding. Go to **Settings >
System > Network**, then **HTTP server settings**. Enable **Trust
X-Forwarded-For** and set **Trusted proxies** to the range used by Traefik's
pods. This repo configures Cilium's IPv4 pod pool as `172.16.0.0/14`. The ingress
NetworkPolicy restricts pod traffic on port 8123 to the Traefik Deployment.
Check that Traefik still uses that pool and the policy still matches its
Deployment before using the range. Save, then open <https://ha.brwn.network>
and confirm the settings in Home Assistant.
[Home Assistant reverse proxy settings](https://www.home-assistant.io/integrations/http/#reverse-proxies)

## Portable backups

1. Under **Settings > Devices & services**, add a backup destination that you
   can reach from outside K3s. For example, use the built-in
   [WebDAV integration](https://www.home-assistant.io/integrations/webdav/)
   with a dedicated backup folder on a NAS outside the cluster. Enter the
   destination credentials in Home Assistant.
2. Under **Settings > System > Backups**, choose **Set up backups** and save
   the emergency kit somewhere secure outside the cluster. Select **Custom**.
   Choose daily backups, keep seven, include Home Assistant settings and
   history, and enable the off-cluster location with encryption.
3. Select **Save and create backup**. Check that the destination contains
   the resulting archive and that you can download it independently of K3s.
   Check for another successful upload after the first scheduled run.

A local Container backup resides on `/config`. Use the off-cluster archive
and its emergency kit for a VM restore. Back up any external database or
separately deployed MQTT, Zigbee, Z-Wave, or Matter service independently if
you also intend to move it.
[Backup settings and contents](https://www.home-assistant.io/common-tasks/general/backups/)

## Move to a Proxmox VM

1. Prepare a Home Assistant OS VM and leave it at the welcome screen. Take a
   final Home Assistant backup and retrieve the archive from the off-cluster
   destination.
2. Set `replicas: 0` in `deployment.yaml` through Git and wait for Argo CD to
   stop the K3s instance. Keep the claim for rollback.
3. In the VM's onboarding screen, select **Upload backup**, choose the
   archive, and supply the encryption key from the emergency kit. Sign in
   with the source instance's credentials. Verify history, integrations,
   and a representative automation at the VM's LAN address.
4. If keeping `ha.brwn.network`, move the route and DNS to the chosen proxy
   setup and verify HTTPS. Update Home Assistant's trusted proxy settings
   for that path. Remove the old HTTPRoute if retiring cluster ingress.
   External DNS is configured `upsert-only`, so check the old DNS record as
   part of the cutover.
5. Confirm that new backups arrive from the VM. To roll back, stop the VM,
   restore the Git replica count to one, and restore the old route and
   DNS as needed.

[Home Assistant OS VM image](https://www.home-assistant.io/installation/linux/#install-home-assistant-operating-system) ·
[Restore during onboarding](https://www.home-assistant.io/common-tasks/general/backups/#restoring-a-backup-during-onboarding)
