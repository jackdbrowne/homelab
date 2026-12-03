# Authentik PostgreSQL migration

This component performs a **one-time offline import** from the existing
`authentik-postgresql` database into CloudNativePG. It must not be synced while
Authentik is accepting writes: changes after the source snapshot starts will not
be imported. The source database remains deployed for the rollback window.

This migration must only be merged after the separate change disabling the
Authentik Application's automated sync has been merged and reconciled by the
bootstrap Application. Verify the live Application is in manual sync mode
before merging this change. Authentik will then be OutOfSync until the cutover
is deliberately started. Do not turn on auto-sync at this stage.

## Prerequisites

- Before merging this migration, verify the bootstrap Application has
  reconciled the separate auto-sync-disabling change. In the live Authentik
  Application, check that the source path is `kubernetes/controllers/authentik`
  and automated sync is disabled. Record the pre-migration Git revision for
  rollback. After merge, check the Authentik Application's desired revision.
  Confirm `authentik-db` does not already exist: bootstrap import is one-shot.
- Confirm the CNPG operator, Prometheus and Longhorn are healthy, the existing
  PostgreSQL Service and `authentik-credentials` Secret exist, and both source
  and destination use PostgreSQL 17. Ensure sufficient Longhorn capacity for
  the destination, the temporary import dump and the retained source volume.
- Make and test an encrypted off-cluster database backup, and securely preserve
  the Authentik secret key and Sealed Secrets recovery material as described in
  `kubernetes/controllers/authentik/RECOVERY.md`. Verify restoration, not just
  archive readability. Arrange ongoing off-cluster CNPG backups and alerts;
  this change does not configure a backup destination.
- Verify Kubernetes and Argo CD break-glass access independently of Authentik.
  Confirm the maintenance window and expected SSO outage. The existing
  `authentik` database role is used to read the source; verify its credentials
  and required import privileges without exposing them.

## Cutover

1. Confirm Authentik auto-sync is still disabled. Scale both the server and
   worker Deployments to zero and wait for all their pods to terminate. Stop
   any other database writers as well. Do not stop the source PostgreSQL pod.
2. Take a fresh consistent, encrypted PostgreSQL backup with writes stopped,
   retain it off-cluster and verify it is readable. Keep the secret key and
   encryption recovery material separately protected. Record the backup and
   cutover time.
3. Manually sync the Authentik Application in Argo CD, with pruning disabled.
   This creates the CNPG cluster and switches the Authentik deployments to
   its `authentik-db-rw` Service and generated `authentik-db-app` Secret. The
   chart still manages the original PostgreSQL StatefulSet and Service.
4. Wait for CNPG import to complete and `authentik-db` to become healthy.
   If import fails, leave Authentik stopped, preserve the source and investigate;
   do not delete or recreate the destination without reviewing the cause.
5. Check Authentik server and worker readiness and logs; verify administrator
   login and MFA, Argo CD and Grafana SSO, and the CNPG Prometheus target.
   Confirm the original database and its PVC remain present. Check the final
   backup and keep the source volume until the rollback window has ended.
6. In a follow-up Git change, restore the Authentik Application's automated
   sync, prune and self-heal after validation. Remove the legacy PostgreSQL
   chart only in a separate reviewed cleanup, after backups and rollback needs
   have been addressed.

## Rollback

Before any writes reach CNPG, stop the new Authentik server and worker. Pause
automatic sync on the parent `bootstrap` Application before changing the child
Application's target revision, otherwise the parent can revert that change.
Point the Authentik Application at the recorded pre-migration Git revision,
manually sync without pruning, and verify it reconnects to the retained source
database. Reconcile the intended rollback in Git before re-enabling automation.

After writes reach CNPG, the old database is stale. Switching back without a
reverse migration loses those changes; explicitly decide how to reconcile or
accept that loss. Do not delete either database or its PVC during rollback.

CNPG import was rehearsed while production was online, and the restored copy
served an isolated Authentik login page. A real login and MFA were not tested.
The PostgreSQL pods currently require `Unconfined` AppArmor to work around node
runtime signal denials; revisit this when the runtime is fixed. CNPG's explicit
`fsGroup: 26` preserves volume permissions with the overridden pod context.
