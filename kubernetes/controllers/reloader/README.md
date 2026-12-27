# Reloader

Reloader automatically reloads eligible workloads when their referenced Secrets
or ConfigMaps change. The Authentik worker watches `sso-client-credentials`;
Actual Budget and Grafana consume OIDC Secrets; External DNS uses Technitium
and Cloudflare credentials. Reloads restart single-replica workloads and can briefly
interrupt service.

The `kube-system` and `prometheus` namespaces are excluded: Cilium manages its
own configuration rollouts, CoreDNS uses its reload plugin, and Prometheus and
its operator reload their configuration and serving certificates in place. Jobs
and CronJobs are excluded so configuration changes cannot recreate a Job or
start a scheduled task early.
Other operator-managed and storage workloads remain eligible; validate their
rotation and availability behavior before relying on automatic reloads.

The chart creates a PodMonitor and exposes reload counts by namespace. Grafana
discovers the Reloader dashboard from the labeled ConfigMap. After deployment,
check that the Reloader target is up in Prometheus; reload metrics record
controller actions and do not confirm that applications consumed new settings.

Reloader uses a pod-template annotation for rollouts. Argo CD ignores that
annotation on Deployments, StatefulSets and DaemonSets centrally; server-side
apply is expected to preserve the marker owned by Reloader. After deployment,
verify that it survives an unrelated sync. Changes made while Reloader is
unavailable are not replayed on restart; check the affected workload and
restart it manually if necessary. Initial Secret creation does not
trigger a reload. Coordinate OIDC credentials on both the provider and client
sides when rotating them; restarting alone does not coordinate the change.

Credential rotation still needs application-specific handling: Gitea's OAuth
provider and bootstrap administrator credentials are persisted by its setup,
Paperless and Valkey share credentials that must stay coordinated, and database
and Authentik secret keys require coordinated rotation. A restart does not make
these rotations safe or synchronize their dependent services.
