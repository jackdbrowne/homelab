# Wiki.js

The [official Wiki.js chart](https://github.com/requarks/wiki/tree/3.13.0/dev/chart)
serves https://wiki.brwn.network through the internal Traefik Gateway. Argo CD
waits for CloudNativePG, Wiki.js and the one-time `wiki-setup-v3` Job before
creating the route. The Job uses the Wiki.js 3 API to configure proxy trust,
OIDC and metrics. Wiki.js persists these settings in PostgreSQL.

## Sign-in and recovery

Check that the Authentik worker applied the Wiki.js SSO blueprint and
`wiki-setup-v3` completed. Sign out of Wiki.js and sign in through Authentik
again. On an empty wiki, an administrator can create the home page. Readers
see a 403 until it exists.

An Authentik administrator must independently verify the address and set the
user's `email_verified_address` attribute to the exact current email. Clear
and reverify it on any address change.

Manage membership in Authentik. The blueprint creates missing groups and
preserves existing members. The Wiki.js provider requests a dedicated
`wiki_groups` scope so unrelated Authentik group names cannot grant access.

| Authentik membership | Wiki.js group | Access |
| --- | --- | --- |
| All verified sign-ins | Users | Default reader and comment permissions |
| `wiki-editors` | Editors | Create and edit pages, upload assets and assign tags on this site |
| `wiki-admins` | Administrators | Full Wiki.js administration |

Wiki.js syncs groups at each OIDC login, including removals. Manual group
assignments for OIDC accounts can be lost at login. For urgent revocation,
also end existing Wiki.js sessions. When rebuilding Authentik, restore
memberships or add a verified administrator to `wiki-admins` again.

Use local login as `admin@wiki.brwn.network` for recovery. Store the initial
password from `wiki-credentials` (key `password`) securely. Changing that
Secret alone cannot change an existing password. Keep it in sync with the
local account if the setup Job needs to run again.

Rotate `wiki-credentials/client-secret` and Authentik's
`sso-client-credentials/WIKI_OIDC_CLIENT_SECRET` together by sealing the same
new value for each namespace and Secret name. Verify the worker reloaded the
blueprint, then recreate the completed Job through Argo CD. It updates the
existing Authentik strategy by name and retains its generated callback UUID.
Changes to the setup ConfigMap alone do not rerun the Job. When upgrading
the chart, check the API against the new version. To rerun setup through
GitOps, bump the Job name and the matching NetworkPolicy selector together.
The setup script runs on a pinned Node.js image, independently of the Wiki.js
chart. Node image updates require the same Job rename and selector update:
completed Job pod templates are immutable. Renovate may propose an image update,
but the PR check rejects an in-place template change until both are updated.
Renaming the Job reruns setup and changes Wiki.js settings; check API
compatibility and the local admin credentials before merging. The script must
remain compatible with the pinned Node.js version, including `fetch` and
`Headers.getSetCookie()`.

## Monitoring and backups

Verify that the `wiki` ServiceMonitor and `wiki-db` PodMonitor targets are up
in Prometheus. Check `wiki_pages_total` and `wiki_scheduler_healthy` alongside
Node.js runtime and PostgreSQL metrics. Prometheus scrapes the Service
directly. The Gateway redirects `/metrics` to the site root.

Back up and test restoring the single-instance `wiki-db` database, including
uploads and authentication settings. The 8 GiB Longhorn volume does not
provide an independent backup. Restore PostgreSQL and matching credentials
before starting Wiki.js. The chart uses ephemeral storage for caches.
Configure persistent storage and backups before enabling local disk exports
or a Git target without a remote.
