# Internal Gateway DNS

Technitium serves local overrides in the `brwn.network` conditional forwarder.
A local A record alone can still leave AAAA and HTTPS queries to the public
resolver. The internal Gateway gives each HTTPRoute a CNAME instead. Its target
lives in a private authoritative zone so missing types end there with NODATA.

```text
wiki.brwn.network.                      CNAME traefik-gateway.internal.brwn.network.
traefik-gateway.internal.brwn.network.  A     192.168.30.201
```

ExternalDNS follows the LoadBalancer status of Service `traefik/traefik`.
The address above is an example from the rollout. The Technitium controller
also watches other LoadBalancer Services cluster-wide. Review any new
ExternalDNS hostname annotations under `brwn.network` accordingly. Cloudflare
continues to watch only the public Gateway.

## Before merging

1. Freeze route additions during the migration. Export both servers' existing
   zone configuration and local records securely. Check for existing uses of
   `internal.brwn.network` since the entire subtree will become private.
2. On `192.168.10.11`, create a **Primary** zone named `internal.brwn.network`
   with normal SOA and NS records. Replicate it to `192.168.10.12` via your
   catalog or configure a Secondary with transfer and notify permissions.
   Keep the parent conditional forwarder and Cloudflare unchanged. No public
   delegation is required.
3. In both zones' options, allow signed zone transfers (AXFR over TCP 53)
   and dynamic updates (RFC 2136) from the controller using the existing
   `externaldns` HMAC-SHA256 TSIG key. Preserve secondary access. Check source
   IP restrictions and the update security policy. In the parent allow CNAME
   and A for route names and TXT for their `cname-` and `a-` ownership names.
   In the child allow A at `traefik-gateway` and TXT at `a-traefik-gateway`.
   For dual stack also grant AAAA and the corresponding `aaaa-` TXT.
   A failed transfer of either zone blocks reconciliation for both.
4. From an allowed host verify signed AXFR of **each** zone with a protected
   BIND key file outside Git. Check for opening and closing SOA and no TSIG
   errors. Keep the transfer private.
   ```sh
   for zone in brwn.network internal.brwn.network; do
     dig -k "$KEYFILE" @192.168.10.11 "$zone" AXFR +noall +answer |
       awk '$4 == "SOA" {print $1, $4, $7}'
   done
   ```
5. Confirm the current internal address with
   `kubectl -n traefik get service traefik`. For a staged cutover, seed these
   two records together on the primary using the verified IP and a short TTL.
   The TXT value allows ExternalDNS to adopt the A record. Stop on any ownership
   conflict. Leave all existing route records in place.
   ```text
   traefik-gateway.internal.brwn.network.   60 IN A   192.168.30.201
   a-traefik-gateway.internal.brwn.network. 60 IN TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=service/traefik/traefik"
   ```
6. Add a temporary CNAME at an unused name like `dns-canary.brwn.network`
   in the parent targeting `traefik-gateway.internal.brwn.network.`. Run
   the checks below on both resolvers. Remove the temporary alias after the
   test. Stop before merging if either resolver returns public records.

## After merging

Wait for both Argo CD applications to sync. Check the Service address,
Gateway annotation and `kubectl -n external-dns logs deploy/external-dns-technitium`.
Verify the shared A and its TXT owner on both servers before changing any route.
Existing aliases may see CNAME conflicts while their old A records exist.

Keep [upsert-only](https://github.com/kubernetes-sigs/external-dns/blob/v0.24.0/plan/policy.go).
It leaves old A records in place. Switching to sync risks unrelated deletions
and does not guarantee an atomic type change. Avoid deleting A records in
bulk or waiting for reconciliation with a name missing.

### Migrate one hostname at a time

Start with Wiki.js. Inspect the **local** parent zone in Technitium or by
signed transfer. Recursive lookups may include public records. Require a
single A matching the internal IP, no other local data or descendants at the
name, and the exact HTTPRoute ownership TXT below. Confirm the route is
still attached to the internal Gateway. Save the original records and TTLs.

Send one signed update to the primary from an allowed host. If ExternalDNS
already created the matching `cname-wiki` TXT, replace its `nxrrset` line
with the exact `yxrrset` TXT prerequisite from the rollback example and
omit its `update add` line. Stop for any other value.

```sh
nsupdate -v -k "$KEYFILE" <<'DNS'
server 192.168.10.11
zone brwn.network.
prereq yxrrset wiki.brwn.network. A 192.168.30.201
prereq yxrrset a-wiki.brwn.network. TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
prereq nxrrset wiki.brwn.network. CNAME
prereq nxrrset cname-wiki.brwn.network. TXT
update delete wiki.brwn.network. A 192.168.30.201
update delete a-wiki.brwn.network. TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
update add wiki.brwn.network. 60 CNAME traefik-gateway.internal.brwn.network.
update add cname-wiki.brwn.network. 60 TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
send
DNS
```

### Verify before continuing

```sh
host=wiki.brwn.network
for resolver in 192.168.10.11 192.168.10.12; do
  for name in "$host" traefik-gateway.internal.brwn.network; do
    for type in A AAAA TYPE65; do
      dig @"$resolver" "$name" "$type" +noall +comments +answer +authority
    done
  done
done
```

Expect NOERROR, a CNAME for the route and the internal LoadBalancer IP for A.
For AAAA and HTTPS (TYPE65), expect the alias with no terminal address or
HTTPS hints on this IPv4-only deployment. The target itself should return
NOERROR with an empty answer and the child SOA for those two types.

Verify the local A and `a-` TXT are gone, the CNAME and `cname-` TXT are
present and remain correct through another reconciliation and replication.
A successful update response alone is insufficient. Check Chrome using the
internal resolver after cached answers expire and test Authentik sign-in.
Stop on any mismatch. Repeat with each route's actual hostname and existing
TXT value, including its namespace and resource name. Test a dual-exposed
name such as OpenTodo from both networks before migrating the rest.
New routes should get CNAMEs automatically. Retired routes need manual cleanup
of the CNAME and matching TXT under upsert-only.

## Rollback

For a failed canary, inspect the primary first. If the CNAME and TXT are
present, reverse the change together using the verified current internal IP
and saved TTLs (example below). If the name is missing, restore the saved A
and ownership immediately after confirming no conflicting data. Never delete
unknown records. For a broader rollback, revert the internal Gateway target
annotation in Git first and wait for sync. If an identical A ownership TXT
has reappeared, require its exact value and omit its addition as above.

```sh
nsupdate -v -k "$KEYFILE" <<'DNS'
server 192.168.10.11
zone brwn.network.
prereq yxrrset wiki.brwn.network. CNAME traefik-gateway.internal.brwn.network.
prereq yxrrset cname-wiki.brwn.network. TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
prereq nxrrset wiki.brwn.network. A
prereq nxrrset a-wiki.brwn.network. TXT
update delete wiki.brwn.network. CNAME traefik-gateway.internal.brwn.network.
update delete cname-wiki.brwn.network. TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
update add wiki.brwn.network. 0 A 192.168.30.201
update add a-wiki.brwn.network. 0 TXT "heritage=external-dns,external-dns/owner=my-cluster,external-dns/resource=httproute/wiki/wiki"
send
DNS
```

Verify direct A answers and ownership on both servers after each reversal.
Keep the shared target available until every alias is gone and cached CNAMEs
have expired. Revert the remaining controller and Service changes before
removing the child zone. Check for stale ownership markers after the rollback.
