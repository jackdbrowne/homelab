# Kustomize pull request diffs

Pull requests changing Kubernetes manifests trigger the Kustomize diff workflow. It renders every Kustomization under `kubernetes/` at the PR base and simulated merge, using Helm for chart-based components. Each changed component has its own expandable section in the job summary and, when the workflow has permission, in an updated PR comment. Fork and Dependabot PRs use the summary because their tokens can be read-only.

Kubernetes Secret `data` and `stringData` are redacted before comparison, so changes to those values do not appear in the diff. The full redacted diff is in the Actions run logs under the **Show full diff** step. When a comment is truncated, it links to that run; viewing the logs requires access to the workflow run. Rendering requires network access to the pinned Helm charts and any remote Kustomize resources. A rendering failure fails the job. The workflow compares Git revisions; it does not inspect or modify the live cluster.
