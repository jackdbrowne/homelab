# Technitium monitoring

The probes check internal and public A records, router-backed reverse DNS,
blocking, and each node's TLS endpoint and certificate expiry. The native
metrics endpoint supplies query and response counters to Prometheus.

Before deploying, create a dedicated Technitium API token with Dashboard: View
permission and no write permissions. Seal it as the `token` key of the
`technitium-metrics-token` Secret in the `prometheus` namespace, and include
the resulting SealedSecret in the Kustomization. Never commit the plaintext
token. Verify that the cluster-synchronized token works on both nodes.

Prometheus currently has no Alertmanager receiver configured. Rules appear in
Prometheus but do not send notifications until a receiver is added. Certificate
expiry indicates a renewal problem, but these probes do not inspect Certbot's
renewal job or directly report application cluster synchronization status.
