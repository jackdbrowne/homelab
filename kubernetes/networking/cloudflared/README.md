# Vikunja public tunnel

The connector is intentionally scaled to zero until its tunnel token and
public routes have been reviewed. The Traefik application manages a separate
public Traefik deployment, GatewayClass, Gateway and HTTPRoutes. Its Service is
ClusterIP. Public routes block Vikunja metrics and only permit selected
Authentik login paths. Network policies restrict the connector to the public
Traefik deployment, DNS and Cloudflare egress, and restrict ingress to public
Traefik to cloudflared pods. ReferenceGrants allow the public routes to reach
only the named Vikunja and Authentik Services across namespaces.

The existing internal Gateway and its routes are unchanged. Its Traefik
controller and GatewayClass are labeled and filtered separately from the
public controller and class; deploy and verify the internal Traefik change
before depending on either gateway. Selector and class-label updates can cause
a short interruption of existing ingress during reconciliation.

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
| `vikunja.brwn.network` | `http://public-traefik.traefik.svc.cluster.local:80` |
| `auth.brwn.network` | `http://public-traefik.traefik.svc.cluster.local:80` |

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
bypasses fail. Check that each Traefik controller claims only its own Gateway
and that internal monitoring and admin access still work. Authentik's public
route intentionally permits only the default
authentication and implicit-consent flow paths; custom flows, recovery, logout,
and future Authentik versions may require deliberate changes and retesting.

The public entrypoint sanitizes paths and rejects encoded reserved characters;
query string encoding is allowed. Do not assume successful Kustomize builds
prove that the login flow, policies, Cloudflare configuration or network
isolation work in the live cluster.
