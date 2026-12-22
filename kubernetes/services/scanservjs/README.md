# Scanservjs

The internal Gateway serves `https://scanner.brwn.network` without application
authentication. Anyone who can reach the route can operate the scanner, view
scans stored in the pod, and send them to Paperless using the configured token.
Access relies on the internal network's controls.

The HP ENVY 6000 uses eSCL at `192.168.1.207`. Reserve that address in DHCP,
or update `airscan.conf` if the printer's address changes. Multicast discovery
is disabled, so scanning does not depend on mDNS across Kubernetes networks.

After scanning, use the **Send to Paperless** file action. It posts the selected
file to the Paperless API using the `paperless-api-token` SealedSecret. The
Paperless account associated with the token controls document ownership and
permissions. A successful upload means Paperless accepted the file for
processing; check Paperless for processing errors. Scans stored by scanservjs
are ephemeral and disappear when its pod is replaced, so download or upload
files you wish to keep. Updates replace the pod without running two scanner
instances at once, causing a brief interruption.

To rotate the token, seal a Secret named `paperless-api-token` in namespace
`scanservjs`, with a `token` key, using the cluster's Sealed Secrets public
certificate. Commit only the resulting SealedSecret. Reloader normally restarts
the pod when the Secret changes because environment variables are loaded at
startup. Verify the restart; if Reloader was unavailable during the change,
restart the pod manually. A restart removes any scans still stored in the pod.
