# Home Assistant

Home Assistant Container runs as a single replica with a 20 GiB Longhorn claim
at `/config`. The `Recreate` strategy stops the old pod before starting the new
one during a rollout. The namespace and claim require approval for Argo CD
pruning and are retained when Argo CD deletes the Application.

This setup assumes devices and companion services are reachable by IP. If an
integration needs multicast discovery or a local radio, check its networking
or device requirements before adding it.

## First start

On a fresh volume, the init container copies
[the initial configuration](initial-configuration.yaml) into writable
`/config` before Home Assistant starts. The seed trusts Cilium's configured
IPv4 pod pool, `172.16.0.0/14`. The ingress NetworkPolicy allows the Traefik
and Prometheus pods to reach port 8123. Keep the seed in step with the pod
pool if that range changes.

Open <https://hass.brwn.network> when the new pod is ready, create the owner
account, and confirm the HTTP server settings. Home Assistant 2026.12
imports the seed's `http:` block as a trial and reverts it after five minutes
unless an admin confirms it. After confirming, remove the migrated `http:`
block from the writable `/config/configuration.yaml`. Home Assistant
keeps the accepted settings in its persistent application state.
Check that first-boot YAML import is still supported when upgrading the
pinned Home Assistant image.
[Home Assistant HTTP settings](https://www.home-assistant.io/integrations/http/#migrating-from-yaml)

### Direct access and restore

The seed skips volumes with an existing configuration, Home Assistant
state, or restore marker. A Home Assistant backup taken after confirming the
proxy settings restores those settings with the rest of the configuration.

If the trial expires, or to upload a backup during onboarding, open a
local port forward.

```sh
kubectl -n home-assistant port-forward svc/home-assistant 8123:8123
```

Open <http://localhost:8123> to complete onboarding or restore your backup.
To set up Traefik manually, go to **Settings > System > Network > HTTP server
settings**. Enable **Trust X-Forwarded-For**, add `172.16.0.0/14` under
**Trusted proxies**, and save. Then open <https://hass.brwn.network> and
confirm the settings.
[Home Assistant reverse proxy settings](https://www.home-assistant.io/integrations/http/#reverse-proxies)

## Optional Prometheus scraping

Enable scraping after Home Assistant onboarding and token setup. Once enabled,
Prometheus scrapes the in-cluster Service every 60 seconds using a Home Assistant
bearer token. The bundled `TargetDown` alert excludes this scrape job.

1. Add this block to `/config/configuration.yaml` and restart Home Assistant.
   Set the entity IDs to the ones listed in your instance and add individual
   devices as needed.

   ```yaml
   prometheus:
     namespace: hass
     requires_auth: true
     filter:
       include_entities:
         - sensor.backup_last_successful_automatic_backup
         - sensor.backup_last_successful_automatic_backup_size
   ```

2. Create a dedicated local user for Prometheus without administrator access.
   Sign in as that user and create a long-lived access token from its profile.
   Store the token in a private file containing only the token, with no
   trailing newline. Seal it from the repository root.

   ```sh
   kubectl -n home-assistant create secret generic home-assistant-prometheus \
     --from-file=token=/path/to/private/token-file --dry-run=client -o yaml |
     kubeseal --controller-name sealed-secrets --controller-namespace sealed-secrets \
       --format yaml > kubernetes/services/home-assistant/prometheus-token-sealed-secret.yaml
   ```

3. Add both entries under `resources` in this component's `kustomization.yaml`
   and commit the generated SealedSecret alongside that change.

   ```yaml
     - prometheus-token-sealed-secret.yaml
     - service-monitor.yaml
   ```

   Argo CD applies the ServiceMonitor in sync wave 1, after the SealedSecret
   in wave 0 becomes healthy.

4. After sync, check that the `home-assistant` job is **UP** in Prometheus
   Targets and query `hass_sensor_timestamp_seconds` for the backup sensor
   after the first successful automatic backup.

[Home Assistant Prometheus integration](https://www.home-assistant.io/integrations/prometheus/)

## Optional Authentik OIDC

Finish onboarding with a native Home Assistant owner account. To add
Authentik sign-in, enable the
[Home Assistant OIDC blueprint](../../controllers/authentik/home-assistant-blueprint.yaml)
by adding `home-assistant-blueprint.yaml` to the existing Authentik
`configMapGenerator.files` list. After the blueprint applies, add the users
who should have access to Authentik's **Home Assistant Users** group.

Install the community **OpenID Connect/SSO Authentication** integration
(`hass-oidc-auth`) through HACS and add this block to
`/config/configuration.yaml`. The blueprint provisions a public PKCE client
with a strict callback at `https://hass.brwn.network/auth/oidc/callback`.

```yaml
auth_oidc:
  client_id: home-assistant
  discovery_url: https://auth.brwn.network/application/o/home-assistant/.well-known/openid-configuration
  display_name: Authentik
  features:
    include_groups_scope: false
    default_redirect: false
    automatic_user_linking: false
  roles:
    admin: Home Assistant OIDC Admins
```

Keep the `homeassistant` provider available if you already set
`homeassistant.auth_providers`. With the default provider configuration, leave
that list unset. Retain the native owner account for recovery. The OIDC
admin group in the example is separate from the access group and is optional.

Restart Home Assistant and test both sign-in methods in a private browser
window. Choose **Use an alternative login method** to reach the native
username/password prompt. Test the Companion App if you use it. If you
later move Home Assistant to a VM, native login remains available via the
VM's direct LAN address during an Authentik or K3s outage.
[Authentik's Home Assistant integration guide](https://integrations.goauthentik.io/miscellaneous/home-assistant/) ·
[hass-oidc-auth configuration](https://github.com/christiaangoossens/hass-oidc-auth/blob/main/docs/configuration.md)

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
4. If keeping `hass.brwn.network`, move the route and DNS to the chosen proxy
   setup and verify HTTPS. Update Home Assistant's trusted proxy settings
   for that path. Remove the old HTTPRoute if retiring cluster ingress.
   External DNS is configured `upsert-only`, so check the old DNS record as
   part of the cutover.
5. Confirm that new backups arrive from the VM. To roll back, stop the VM,
   restore the Git replica count to one, and restore the old route and
   DNS as needed.

[Home Assistant OS VM image](https://www.home-assistant.io/installation/linux/#install-home-assistant-operating-system) ·
[Restore during onboarding](https://www.home-assistant.io/common-tasks/general/backups/#restoring-a-backup-during-onboarding)
