# Mealie

Mealie is served at https://mealie.brwn.network with Authentik OIDC. New Authentik users can create accounts at first login; restrict access using an Authentik application policy if needed. Password login remains available for initial administration and recovery. Follow Mealie's installation instructions to change the default administrator credentials immediately, and configure an administrator for OIDC users before disabling password login.

A single replica stores SQLite and uploaded files on a Longhorn PVC. Configure and test backups separately; Longhorn replication is not a backup. Restore the volume and preserve the OIDC client secret during recovery. The `mealie-oidc` SealedSecret and the `MEALIE_OIDC_CLIENT_SECRET` entry in Authentik’s `sso-client-credentials` SealedSecret contain the same client secret and must be rotated together.

Mealie does not provide a native Prometheus metrics endpoint. The existing kube-state-metrics and kubelet/cAdvisor monitoring collect Kubernetes workload and resource metrics; HTTP readiness and liveness are checked by Kubernetes. Verify targets and resource metrics after deployment.
