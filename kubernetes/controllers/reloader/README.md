# Reloader

Reloader watches Secret and ConfigMap changes cluster-wide, but only restarts
workloads with an opt-in annotation. The Authentik worker watches
`sso-client-credentials`; Actual Budget, Grafana and External DNS watch their
respective OIDC or Pi-hole Secrets. The existing Sealed Secrets controller
annotation also opts it in for changes to its referenced resources. Reloads
restart single-replica workloads and can briefly interrupt service.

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

Other candidates need application-specific handling: Gitea's OAuth provider and
bootstrap administrator credentials are persisted by its setup, Paperless and
Valkey share credentials that must stay coordinated, and database and Authentik
secret keys require coordinated rotation. Argo CD and cert-manager have their
own Secret handling. Avoid blanket restarts of these or of generated database
workloads without a tested rotation procedure. Authentik's mounted blueprint
ConfigMap is managed by its blueprint watcher, so it is not included here.
