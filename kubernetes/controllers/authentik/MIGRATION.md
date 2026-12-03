# Authentik PostgreSQL migration record

Authentik was migrated to CloudNativePG on 2026-12-03 using an offline logical
import. The legacy PostgreSQL StatefulSet and Service are no longer managed by
this component. Its StatefulSet was configured to retain PVCs on deletion; the
legacy PVC is stale and is not a backup of changes made after cutover.

The one-time import configuration has been removed from the CNPG Cluster. A new
Cluster created from the current `initdb` manifest starts with an empty
database. See `RECOVERY.md` for backup and recovery requirements; do not treat
recreation of the Cluster as a restore.

The database pods currently require `Unconfined` AppArmor to work around node
runtime signal denials. Revisit this when the runtime is fixed. The explicit
`fsGroup: 26` preserves volume permissions with the overridden pod context.
