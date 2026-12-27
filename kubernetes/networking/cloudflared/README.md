# Cloudflare Tunnel

This component runs a `cloudflared` connector for a remotely managed Cloudflare
Tunnel. It uses a single replica and authenticates with the `token` key in the
`cloudflared-tunnel` Secret. The Secret is managed as a SealedSecret; never
commit the plaintext token. The Sealed Secrets controller's private key is
needed to recover it.

Prometheus scrapes connector metrics using a PodMonitor. Grafana discovers the
Cloudflare Tunnel dashboard from a labeled ConfigMap. The dashboard is based on
[Grafana dashboard 24874, revision 4](https://grafana.com/grafana/dashboards/24874-cloudflare-tunnel/),
with its datasource configured for provisioning.

## Routing

The tunnel can publish selected applications through the public Traefik
Gateway. The Gateway and its LoadBalancer Service are managed by the Traefik
application. Its HTTPS listener uses the existing wildcard certificate and
accepts explicitly attached HTTPRoutes from any namespace. The internal and
public Gateways share the same Traefik deployment.

Configure a wildcard published application route in Cloudflare to use:

- Hostname: `*.brwn.network`
- Service URL: `https://traefik-public.traefik.svc.cluster.local:443`
- Match SNI to host: enabled
- TLS certificate verification: enabled
- HTTP Host header: the original public hostname

Matching SNI to the request hostname verifies the wildcard certificate for each
application without using the Kubernetes Service name as the certificate name.
The Cloudflare ExternalDNS instance manages proxied DNS records for HTTPRoutes
attached to the public Gateway. The Technitium ExternalDNS instance manages
internal DNS separately. The Cloudflare instance requires the
`cloudflare-external-dns` Secret in the `external-dns` namespace with an
`api-token` key. Both instances use an upsert-only policy, so removing a route
does not automatically delete its DNS record.

Cloudflare may create a wildcard DNS record when the wildcard tunnel route is
added. If retained, it can resolve matching hostnames even without individual
ExternalDNS records; the public Gateway's routes determine which services
receive traffic.

The connector's network policy permits DNS, Cloudflare egress and the public
Traefik entrypoint. Cloudflare connectivity uses outbound port 7844 over TCP or
UDP and can use TCP 443. The tunnel does not require inbound router port
forwarding.
