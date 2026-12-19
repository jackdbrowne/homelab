# Mindwtr

Argo CD deploys the web app, Cloud sync server and standalone MCP server in the
`mindwtr` namespace using the bjw-s app-template chart. A single Cloud replica
stores sync data and attachments on the `mindwtr` Longhorn PVC.

| Client | URL | Credential |
| --- | --- | --- |
| Web app | [mindwtr.brwn.network](https://mindwtr.brwn.network/) | Cloud token for sync |
| Mindwtr Cloud sync | `https://mindwtr.brwn.network/v1/data` | Cloud token |
| Streamable HTTP MCP | `https://mindwtr-mcp.brwn.network/mcp` | MCP token |

Both hostnames use the existing public Traefik Gateway and Cloudflare Tunnel. The
web app detects its same-origin sync server. On native clients, choose Cloud
(Self-Hosted) in Mindwtr's sync settings and enter the sync URL and Cloud token.
For remote MCP clients, send the MCP token as a bearer token on every request.
The MCP deployment uses the same dataset as the sync clients and runs in
read-only mode. See the [upstream MCP guide](https://docs.mindwtr.app/power-users/mcp).

After Argo CD syncs, a cluster administrator can copy the Cloud token directly
to the macOS clipboard with this command. Substitute `mcp-token` for
`cloud-token` when configuring a remote MCP client.

```sh
kubectl -n mindwtr get secret mindwtr-credentials -o jsonpath='{.data.cloud-token}' |
  base64 --decode | pbcopy
```

Keep both tokens in a password manager. Mindwtr associates each Cloud token
with its own dataset, so changing that token requires migrating or resyncing
the existing data. The MCP token can be rotated independently. Restart workloads
that consume a changed token through an environment variable after Argo CD syncs
the new SealedSecret.

## Monitoring

Prometheus scrapes Blackbox Exporter itself and probes the web app and the
public Cloud and MCP health endpoints over HTTPS. Check the three endpoints with
`probe_success{namespace="mindwtr"}`. The upstream Cloud and MCP versions in
this deployment expose health endpoints. Prometheus also collects Traefik
request metrics and Kubernetes workload metrics through the existing scrapes.

```sh
curl -fsS https://mindwtr.brwn.network/health
curl -fsS https://mindwtr-mcp.brwn.network/healthz
```
