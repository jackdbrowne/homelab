# Jellyfin

After Argo CD syncs, open [Jellyfin](https://jellyfin.brwn.network) on the
internal network and complete the setup wizard if needed. Add libraries using
folders under `/media`.

The NAS exports `nas.brwn.network:/volume1/JellyfinMedia` read-only over NFS
to both Proxmox K3s VMs. Put media on the NAS and keep it readable through
that export. Jellyfin mounts the share at `/media` and stores its own
configuration and metadata on Longhorn. The media claim's size is used for
Kubernetes binding and does not reserve space or set a quota on the NAS.

The Intel device plugin exposes `gpu.intel.com/i915` on `pve-k3s-01` and
`pve-k3s-02`. Jellyfin requests one device and can run on either VM with an
available Intel GPU. Both guests use `/dev/dri/renderD128` with render group
ID 991.
On a fresh configuration volume, Jellyfin enables Quick Sync, **Throttle
Transcodes**, and **Delete Segments**. Throttling keeps transcodes from running
too far ahead of playback. Segment deletion removes older segments after clients
download them. For an existing configuration volume, manage these settings
under Dashboard → Playback → Transcoding.

Longhorn stores the database and configuration at `/config` and reattaches the
volume when Jellyfin starts on the other node. The pod uses node-local scratch
space at `/cache`. The cache has a 4 GiB limit. Jellyfin reserves 5 GiB of
ephemeral storage and can use the remaining 1 GiB for container logs and its
writable layer. Kubelet can evict the pod if it exceeds either storage limit.
Recheck free space and kubelet eviction thresholds on both nodes before
increasing the budget. A move interrupts active streams. The same NAS share
is available from either VM.

To verify GPU access after sync, run:

```sh
kubectl -n jellyfin exec deploy/jellyfin -- /usr/lib/jellyfin-ffmpeg/vainfo --display drm --device /dev/dri/renderD128
```

Play a compatible video at a lower bitrate to trigger transcoding. Check the FFmpeg log in the Jellyfin dashboard for a Quick Sync encoder such as `h264_qsv`.

## Sign in with Authentik

The Authentik blueprint creates the Jellyfin application, the `Jellyfin Users`
group, and a confidential OIDC provider. After Authentik syncs, add the people who
should have access to that group.

Before enabling SSO, create or rename a local Jellyfin administrator with a
username reserved for recovery (for example, `jellyfin-recovery`). Use a name
that differs from every Authentik username, including case-insensitive matches.
The SSO plugin can reuse a Jellyfin user with a matching name and apply the
OIDC user's permissions to it. Keep the recovery account unlinked from
Authentik and verify in a private window that its password opens the Jellyfin
admin dashboard.

1. In Jellyfin's plugin repositories, add the
   [SSO Authentication plugin catalog](https://raw.githubusercontent.com/danbro96/jellyfin-plugin-sso/manifest-release/manifest.json).
   Install **SSO Authentication 5.1.0.0** from the catalog and restart Jellyfin.
2. In the plugin settings, add and enable an OpenID provider named `authentik`.
   Set the OpenID endpoint to `https://auth.brwn.network/application/o/jellyfin/`
   and the client ID to `jellyfin`. Copy the client secret from **Jellyfin OIDC**
   in the Authentik admin UI into the plugin's client secret field. Set
   **Scheme Override** to `https` because Traefik terminates TLS before
   forwarding requests to Jellyfin. Leave **Port Override** blank and keep
   HTTPS, issuer and endpoint validation enabled.
3. Request the additional scope `groups`. Set the role claim to `groups`,
   enable authorization, and set the allowed roles to `Jellyfin Users`. Leave
   admin roles empty. Enable access to all libraries if everyone in this group
   should see the same media, or select specific libraries after creating them.
4. In Dashboard → General → Branding, add this form to **Login disclaimer**.

   ```html
   <form action="/sso/OID/start/authentik" method="get">
     <button type="submit" class="raised block emby-button button-submit">Sign in with Authentik</button>
   </form>
   ```

5. In a private browser window, select **Sign in with Authentik**. Confirm
   that the Authentik authorization request uses
   `https://jellyfin.brwn.network/sso/OID/redirect/authentik` as its decoded
   `redirect_uri`. Test with a group member and an account outside the group.
   Then sign in with the recovery account in a separate private session and
   verify it can still open the admin dashboard. To test a TV, enable Quick
   Connect in Jellyfin, get a code from the TV app, then open
   [the TV sign-in flow](https://jellyfin.brwn.network/sso/OID/start/authentik?quickConnect=true)
   on your phone and enter the code after signing in to Authentik.

## Prometheus exporter

The exporter starts at zero replicas so Jellyfin can complete its initial
sync while you set up an API key. After completing the setup wizard, create a
dedicated API key under Dashboard → API Keys.

From the repository root, use Bash or Zsh to seal the key without recording it
in shell history or saving it to a plaintext file.

```sh
set -o pipefail
printf 'Jellyfin exporter API key: ' >&2
read -rs jellyfin_exporter_token
printf '\n' >&2
printf '%s' "$jellyfin_exporter_token" |
  kubectl -n jellyfin create secret generic jellyfin-exporter-credentials \
    --from-file=token=/dev/stdin --dry-run=client -o yaml |
  kubeseal --controller-name sealed-secrets --controller-namespace sealed-secrets \
    --format yaml > kubernetes/services/jellyfin/exporter-credentials-secret.yaml
unset jellyfin_exporter_token
```

Add the sealed file to this component's `kustomization.yaml` and set
`replicas: 1` on the exporter Deployment in `exporter.yaml` in the same commit.
After Argo CD syncs, the exporter starts once the controller creates
`jellyfin-exporter-credentials`. For rotation, seal a new key, verify the
scrape with it, then revoke the old key in Jellyfin.

The ServiceMonitor scrapes the cluster-internal service every 60 seconds. In
Prometheus, check that the target is up and that `jellyfin_up` is 1. During a
forced transcode, `jellyfin_transcoding_sessions` should become positive.
Prometheus keeps server status and aggregate transcode metrics. It discards the
exporter's per-session series at scrape time.
