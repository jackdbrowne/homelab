# Obsidian Sync MCP

The internal gateway serves the authenticated MCP endpoint at `https://obsidian-mcp.brwn.network/mcp`. The MCP server connects to the `obsidiannotes` CouchDB database using the server administrator account in the `obsidian-livesync-credentials` Secret. Its `obsidian-sync-mcp-auth` SealedSecret contains the password for OAuth login and direct bearer-token authentication. An authorized MCP client can create, edit, move, and delete vault notes.

Before starting the MCP server, finish configuring the existing Obsidian vault to synchronize with `obsidiannotes` and wait for the initial sync to complete. The server's first connection to an empty database can initialize LiveSync metadata; letting the Obsidian plugin initialize it first avoids mismatched encryption or path settings.

The `obsidian-vault-config` SealedSecret provides the vault name, LiveSync passphrase and ID recovery code. The sealed values are bound to the `obsidian-livesync` namespace and the cluster sealing keys; retain the sealing keys and keep separate backups of the passphrase and recovery code for disaster recovery. To change these values, reseal the Secret for the same name and namespace without putting plaintext values in Git or shell history. After changing the vault configuration or CouchDB administrator credentials, restart the MCP Deployment to load the updated environment.

The server persists OAuth tokens and its encrypted search metadata on a 1 GiB Longhorn volume, uses one replica, and is reachable through the internal gateway only. Protect and back up the volume as appropriate; client credentials persist there. The upstream server does not expose native Prometheus metrics. Kubernetes workload and container metrics remain available through the cluster monitoring stack.
