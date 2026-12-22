# Jellyfin

After Argo CD syncs, open [Jellyfin](https://jellyfin.brwn.network) on the internal network and complete the setup wizard. Add a media library after mounting the media source read-only in the deployment. The manifests provide the server and configuration volume. The media source still needs to be specified.

The Intel device plugin exposes `gpu.intel.com/i915` on `pve-k3s-01`. Jellyfin requests one device and seeds Quick Sync with `/dev/dri/renderD128` on a fresh configuration volume. The dashboard can change these settings later. Longhorn stores the database and configuration at `/config`. The pod uses node-local scratch space at `/cache`.

To verify GPU access after sync, run:

```sh
kubectl -n jellyfin exec deploy/jellyfin -- /usr/lib/jellyfin-ffmpeg/vainfo --display drm --device /dev/dri/renderD128
```

Play a compatible video at a lower bitrate to trigger transcoding. Check the FFmpeg log in the Jellyfin dashboard for a Quick Sync encoder such as `h264_qsv`.
