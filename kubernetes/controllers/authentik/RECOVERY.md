# Authentik operations and recovery

This deployment uses a single CloudNativePG PostgreSQL instance. Longhorn
replicas do not replace an off-cluster backup. Configure recurring encrypted
off-cluster backups and test a restore in isolation. No recurring database
backup is configured by this component. No email recovery is configured.

The `authentik-db` Cluster's `initdb` configuration creates an empty database
when a cluster is created from scratch; Git alone cannot restore Authentik
data. If the Cluster or its data volume is lost, stop Authentik and follow a
tested recovery procedure using a database backup and the original secret key.
Do not recreate the Cluster from this manifest and treat an empty database as
a successful restore.

## Initial setup

After an approved deployment, open `https://auth.brwn.network/if/flow/initial-setup/`
and complete the initial administrator setup. Create a named administrator,
enroll MFA, and store recovery credentials securely outside the cluster. Test
both the named account and the emergency account. Do not put credentials in Git.

## Backup

1. Record the chart version, PostgreSQL major version and backup date. Take a
   consistent PostgreSQL logical dump from the `authentik-db` CNPG primary.
   Stream the dump directly into an encryption tool; do not write an
   unencrypted dump to the repository or a shared filesystem.
2. Back up the authentik secret key separately in an encrypted, access-controlled
   location. It must remain the same when restoring the database. Also retain
   the Sealed Secrets controller private key using the existing vault procedure;
   a SealedSecret alone cannot be decrypted without that controller key.
   Preserve or be prepared to regenerate the CNPG application credentials used
   by Authentik during recovery.
3. Store encrypted backup copies outside the cluster and verify their integrity.
   Record the destination, encryption recovery method and operator access in a
   secure location outside the cluster. Never store encryption passwords in Git.
4. If uploaded media, custom templates or other persistent files are added later,
   include them in the backup. The initial deployment does not persist uploads.

## Restore rehearsal

1. Provision an isolated PostgreSQL instance with the same major version and an
   authentik instance using the recorded chart version. Do not connect the test
   instance to production routes or the production database.
2. Restore the decrypted database dump directly into the isolated database and
   provide the backed-up authentik secret key through a Kubernetes Secret.
3. Start the isolated instance, verify migrations and logs, and test login with
   an existing administrator and MFA. Remove the isolated resources only after
   confirming that no production resources are targeted.
4. Record the result, date, versions and any recovery gaps. Repeat the rehearsal
   after material configuration or version changes.

Follow the version-specific [authentik backup and restore documentation](https://docs.goauthentik.io/sys-mgmt/ops/backup-restore/)
when performing these steps. Never upgrade PostgreSQL as part of a restore test
without a separate backup and an upgrade plan.
