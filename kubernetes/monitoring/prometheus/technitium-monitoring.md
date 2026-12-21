# Technitium monitoring

The deployment runs the guycalledseven Technitium DNS Prometheus exporter at
v2.2.0 in cluster mode. It queries both nodes through the primary's HTTPS API;
if the primary is unavailable, its per-node metrics are unavailable. The
blackbox exporter independently checks DNS and TLS on each node. The dashboard
is taken from the exporter's v2.2.0 release (Apache-2.0).

Before deploying, create a dedicated Technitium API token with read-only
Dashboard, DNS Client, Zones, and DHCP access; grant Zone: View on the zones
to be reported. Technitium's DHCP is unused here, but the exporter still calls
its lease API. Do not grant modify or delete permissions. Seal the token as the
`token` key of the `technitium-metrics-token` Secret in the `prometheus`
namespace and include the resulting SealedSecret in the Kustomization. Never
commit the plaintext token. Verify the exporter reports both nodes.

The upstream exporter v2.2.0 passes its token in API query parameters. HTTPS
protects it in transit, but request URLs can disclose it in access logs or
other request-observability systems. It redacts the token from its own request
exception messages. Avoid logging those URLs; rotate the token if exposed.

Prometheus currently has no Alertmanager receiver configured. Rules appear in
Prometheus but do not send notifications until a receiver is added. Certificate
expiry indicates a renewal problem, but these probes do not inspect Certbot's
renewal job or directly report application-cluster synchronization status.
