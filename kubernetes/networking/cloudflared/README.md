# Vikunja public tunnel

The connector is intentionally scaled to zero until its tunnel token and
public routes have been reviewed. The existing Traefik deployment serves the
internal Gateway and a separate public Gateway on distinct entrypoints. A
chart-managed ClusterIP Service exposes only the public entrypoint to the tunnel. Vikunja's
existing HTTPRoute attaches to both Gateways and blocks its metrics path on
both; Prometheus continues to scrape its Service inside the cluster. A separate
public Authentik route permits only selected login paths. The connector's
network policy permits the public entrypoint, DNS and Cloudflare egress.

The public Gateway accepts routes only from namespaces labeled for public
routes; the routes must also explicitly reference it. Both Gateways share a
Traefik controller and pods, so they are not separate fault or security domains.
The new public entrypoint requires a Traefik rollout, which may briefly
interrupt internal ingress during reconciliation.

Vikunja uses its existing Authentik OIDC login; Cloudflare Access is not
required. Vikunja creates an account on a user's first OIDC login: configure an
Authentik application policy for the intended users and require MFA before
publishing. Public authentication endpoints remain internet-facing.

## Install the tunnel token

Create a SealedSecret locally using the remotely managed tunnel token, without
writing the plaintext to disk. In zsh, from the repository root, run:

```zsh
setopt local_options pipe_fail
read -rs 'tunnel_token?Tunnel token: '
printf '%s' "$tunnel_token" | kubectl create secret generic cloudflared-tunnel \
  --namespace cloudflared --dry-run=client --from-file=token=/dev/stdin -o json |
  kubeseal --controller-name sealed-secrets --controller-namespace sealed-secrets \
    --format yaml > kubernetes/networking/cloudflared/tunnel-secret.yaml
unset tunnel_token
```

Do not paste the token into chat or commit the plaintext. Check that the output
is a SealedSecret, add `tunnel-secret.yaml` to this component's Kustomization,
and change the connector's `replicas` to `2` in a reviewed GitOps change. The
controller's private sealing key is required to recover the encrypted secret.

## Configure Cloudflare

Once the origin is deployed and ready, add exactly these two published
application routes to the remotely managed tunnel:

| Public hostname | Service URL |
| --- | --- |
| `vikunja.brwn.network` | `http://traefik-public.traefik.svc.cluster.local:8082` |
| `auth.brwn.network` | `http://traefik-public.traefik.svc.cluster.local:8082` |

These service URLs use HTTP inside the cluster; the tunnel and public edge use
TLS. Configure HTTPS redirection at Cloudflare. Do not point the tunnel at the
internal Traefik Service. Cloudflare manages public DNS separately from the
existing Pi-hole records. The tunnel requires outbound TCP or UDP port 7844
and may use TCP 443; it does not require router port forwarding.

## Verify before relying on public access

From outside the LAN, confirm the full Authentik login and Vikunja callback,
MFA, logout, the intended-user policy, and any required native clients. Verify
that `/api/v1/metrics` on Vikunja, `/if/admin/` and administrative API paths on
Authentik, encoded-path variants, unrelated hostnames, and direct origin
bypasses fail. Check that only explicitly public routes attach to the public
Gateway and that internal monitoring and admin access still work. Authentik's public
route intentionally permits only the default
authentication and implicit-consent flow paths; custom flows, recovery, logout,
and future Authentik versions may require deliberate changes and retesting.

The public entrypoint sanitizes paths and rejects encoded reserved characters;
query string encoding is allowed. Do not assume successful Kustomize builds
prove that the login flow, policies, Cloudflare configuration or network
isolation work in the live cluster.
