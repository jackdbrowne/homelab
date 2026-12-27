# Homepage

Homepage is available on the internal gateway at https://homepage.brwn.network. Its dashboard links and settings are managed in `configmap.yaml`; Reloader restarts the workload when the ConfigMap changes. Kubernetes discovery is disabled, so the dashboard does not need Kubernetes API permissions. The links do not expose credentials or provide authentication to the linked services.

The dashboard itself has no login and is intended only for the trusted internal network. Do not expose it to untrusted networks without adding authentication and restricting access. Configuration is stored in Git; no persistent volume is required.
