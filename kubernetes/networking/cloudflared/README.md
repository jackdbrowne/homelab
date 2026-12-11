# Cloudflare Tunnel

This component runs a `cloudflared` connector for a remotely managed Cloudflare
Tunnel. It uses a single replica and authenticates with the `token` key in the
`cloudflared-tunnel` Secret. The Secret is managed as a SealedSecret; never
commit the plaintext token. The Sealed Secrets controller's private key is
needed to recover it.

## Routing

The tunnel can publish selected applications through the public Traefik
Gateway. The Gateway and its LoadBalancer Service are managed by the Traefik
application. Its HTTPS listener uses the existing wildcard certificate and
accepts explicitly attached HTTPRoutes from any namespace. The internal and
public Gateways share the same Traefik deployment.

Configure published application routes in Cloudflare to use:

- Service URL: `https://traefik-public.traefik.svc.cluster.local:443`
- Origin Server Name: the public hostname of the application
- TLS certificate verification: enabled
- HTTP Host header: the original public hostname

The Origin Server Name must match the wildcard certificate, rather than the
Kubernetes Service name. Cloudflare manages public DNS for published routes;
the existing Pi-hole ExternalDNS instance manages internal DNS separately.

The connector's network policy permits DNS, Cloudflare egress and the public
Traefik entrypoint. Cloudflare connectivity uses outbound port 7844 over TCP or
UDP and can use TCP 443. The tunnel does not require inbound router port
forwarding.
