# Actual Budget

Actual is available at https://actual.brwn.network using Authentik OIDC. The first OIDC user to sign in becomes the server owner; sign in with the intended owner account first. Subsequent Authentik users are created on first login. Restrict access with an Authentik application policy if needed.

Budget data and the server database are stored on the Longhorn PVC. Configure and test Longhorn backups separately; PVC replication is not a backup. Restore the PVC and preserve the OIDC client secret when recovering the service.

Prometheus discovers the Probe for HTTP availability. Actual does not expose a native Prometheus endpoint; Kubernetes workload metrics are collected by the existing monitoring stack. The probe does not test an authenticated login or budget synchronisation.

The chart gates its built-in OIDC configuration on Ingress. The values mount the sealed secret and configure OIDC directly while using the cluster Gateway API. The Actual Budget sealed secret and the `ACTUAL_BUDGET_OIDC_CLIENT_SECRET` entry in Authentik’s existing SSO sealed secret contain the same client secret and must be rotated together.
