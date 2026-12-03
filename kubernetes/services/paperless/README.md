# Paperless-ngx

Paperless is available at https://paperless.brwn.network through the internal
Gateway. Sign in with Authentik. The local `admin` account is retained for
recovery. Its initial password is in the `paperless-credentials` Secret; store
recovery credentials securely outside the cluster. Paperless only uses the
bootstrap password when creating the account, so changing the Secret does not
change the password of an existing user.

## Authentik groups and permissions

Authentik's Paperless blueprint creates a `Paperless Users` group without
changing its membership. After Paperless is healthy, an Argo CD PostSync job
creates the matching Paperless group and reconciles its global permissions for
UI settings, saved views, documents and related metadata. It also grants view
and change permissions for tasks. It does not grant user, group, workflow,
mail or application-configuration administration. The exact list is in
`scripts/sync-group.py`; the job replaces the group's global permissions with
that list on each full sync. Object-level permissions still control access to
individual documents and metadata.

After the PR is deployed, add intended users to `Paperless Users` in
Authentik. Once both the blueprint and PostSync job have succeeded, sign out
and back in via Authentik. Confirm the account belongs to the Paperless group
and the UI and document access work. Selective Argo CD syncs do not run hooks;
use a full sync when the group setup job needs to run again.

Paperless syncs group membership from Authentik at each social login. Groups
must already exist in Paperless and have matching names; global permissions are
managed by the setup job. This replaces the user's Paperless group memberships
with matching groups from Authentik, including removing locally assigned groups
that are absent from the claim. The provider's existing `profile` scope supplies
the groups claim. Keep the local admin account outside this sync for recovery.

The exporter uses this local admin account to access the Paperless API and
exposes metrics to the cluster Prometheus through a ServiceMonitor. If the
admin password is changed in Paperless, update and reseal the Secret to match.
The exporter has administrative access to documents and should not be exposed
outside the cluster. Verify the `paperless-exporter` target and its scrape
errors after deployment.

## Data and recovery

The 10 GiB media and 2 GiB data volumes and the 8 GiB CloudNativePG
PostgreSQL volume use Longhorn. The database runs as a single instance;
CloudNativePG creates and manages the `paperless-db-app` login Secret.
Replication is not a backup. Configure encrypted off-cluster backups of the
database and media, retain the Paperless secret key and the Sealed
Secrets controller key, and rehearse a restore before relying on this system
for important documents. Include the data volume or rebuild its search index
as part of recovery. Paperless offers `document_exporter` for consistent
application-level exports; its temporary export directory is not persistent.
The consume directory is also temporary and is not a shared scanner folder.

Removing the Application, namespace, or PVCs can delete data; check Argo CD
pruning and Longhorn retention before making those changes. The HelmForge
chart is marked experimental upstream. Pin and review chart, Paperless,
PostgreSQL and Valkey changes, including migration and restore plans.
The CloudNativePG Cluster requires confirmation before Argo CD prunes or deletes
it; retain and protect its PVCs and backups during application removal.
