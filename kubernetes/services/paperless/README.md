# Paperless-ngx

Paperless is available at https://paperless.brwn.network through the internal
Gateway. Sign in with Authentik; newly created social accounts need permissions
assigned by a Paperless administrator. The local `admin` account is retained
for recovery. Authentik is manually synced during its database migration; sync
the updated Authentik Application when that migration permits it, then restart
the Authentik worker after the SSO Secret is reconciled so it reads the new
environment variable. Verify the Paperless blueprint was applied. The local
administrator initial password is in the `paperless-credentials` Secret; store
recovery credentials securely outside the cluster. Paperless only uses the
bootstrap password when creating the account, so changing the Secret does not
change the password of an existing user.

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
