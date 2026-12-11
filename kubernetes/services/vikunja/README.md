# Vikunja

Vikunja is available at https://vikunja.brwn.network through the internal gateway and uses Authentik OIDC. Restrict access with an Authentik application policy if needed: Vikunja creates accounts when users first sign in. The `VIKUNJA_OIDC_CLIENT_SECRET` entry in Authentik’s `sso-client-credentials` SealedSecret and Vikunja’s `vikunja-credentials` SealedSecret contain the same client secret; rotate them together.

The official Helm chart is pinned at version 2.6.0 (Vikunja 2.8.0) in the Kustomization and fetched from its OCI registry. Rendering requires access to that registry.

One replica uses separate Longhorn PVCs for SQLite and uploaded files. Back up both consistently and test restores; replication is not a backup. Preserve the `vikunja-credentials` SealedSecret and the cluster sealing keys for recovery: changing its service secret invalidates existing sessions. PVC deletion and pruning require confirmation. Prometheus discovers the ServiceMonitor and scrapes `/api/v1/metrics` at the cluster's default interval. The metrics endpoint is unauthenticated and reachable through the internal gateway; avoid exposing this route publicly without protecting it.

After sync, verify the Authentik blueprint, OIDC login, persistent storage and the Prometheus target. Changes here do not themselves deploy the application.
