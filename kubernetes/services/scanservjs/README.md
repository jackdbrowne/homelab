# Scanservjs

The internal Gateway serves `https://scanner.brwn.network` through Authentik
forward authentication. Add authorized users to the `Scanservjs Users` group in
Authentik. The embedded outpost's provider list is managed in the shared outpost
blueprint alongside this application.

After reconciliation, check that the `Longhorn SSO`, `Scanservjs SSO`, and
`Embedded Outpost Providers` blueprints all applied successfully, then verify
both applications' access policies. The shared blueprint requires both provider
blueprint instances and rejects outpost updates unless the scanner's group
binding exists. A failed update does not remove providers already attached to
the outpost. Authentik may discover the shared blueprint before its dependencies;
if it reports an error, apply it again after both dependencies have succeeded.
Check the outpost's provider list and test access with an authorized user and a
user outside `Scanservjs Users` before relying on the scanner route.

The HP ENVY 6000 uses eSCL at `192.168.1.207`. Reserve that address in DHCP,
or update `airscan.conf` if the printer's address changes. Multicast discovery
is disabled, so scanning does not depend on mDNS across Kubernetes networks.

After scanning, use the **Send to Paperless** file action. It posts the selected
file to the Paperless API using the `paperless-api-token` SealedSecret. The
Paperless account associated with the token controls document ownership and
permissions. A successful upload means Paperless accepted the file for
processing; check Paperless for processing errors. Scans stored by scanservjs
are ephemeral and disappear when its pod is replaced, so download or upload
files you wish to keep.

To rotate the token, seal a Secret named `paperless-api-token` in namespace
`scanservjs`, with a `token` key, using the cluster's Sealed Secrets public
certificate. Commit only the resulting SealedSecret. Reloader normally restarts
the pod when the Secret changes because environment variables are loaded at
startup. Verify the restart; if Reloader was unavailable during the change,
restart the pod manually. A restart removes any scans still stored in the pod.
