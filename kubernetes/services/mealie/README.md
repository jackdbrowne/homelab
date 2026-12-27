# Mealie

Mealie is served at https://mealie.brwn.network with Authentik OIDC. New Authentik users can create accounts at first login; restrict access using an Authentik application policy if needed. Password login remains available for initial administration and recovery. Follow Mealie's installation instructions to change the default administrator credentials immediately, and configure an administrator for OIDC users before disabling password login.

Authentik's default email scope marks addresses as unverified. Mealie and OpenTodo share an email scope mapping that reports verification only when the user's `email_verified_address` attribute exactly matches their current email. An Authentik administrator must set that attribute after independently verifying the address. Clear and re-verify it whenever the email changes, including if a previous address is restored. Sign-in fails without a match.

A single replica stores SQLite and uploaded files on a Longhorn PVC. Configure and test backups separately; Longhorn replication is not a backup. Restore the volume and preserve the OIDC client secret during recovery. The `mealie-oidc` SealedSecret and the `MEALIE_OIDC_CLIENT_SECRET` entry in Authentik’s `sso-client-credentials` SealedSecret contain the same client secret and must be rotated together.

Mealie does not provide a native Prometheus metrics endpoint. The existing kube-state-metrics and kubelet/cAdvisor monitoring collect Kubernetes workload and resource metrics; HTTP readiness and liveness are checked by Kubernetes. Verify targets and resource metrics after deployment.
