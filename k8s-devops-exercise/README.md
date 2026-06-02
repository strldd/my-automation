# Kubernetes DevOps Exercise — Jenkins, PostgreSQL & Grafana via Traefik

A complete, locally-deployable Kubernetes solution running **Jenkins** (with
dynamic worker pods), **PostgreSQL** (persistent + secured via Secrets), and
**Grafana** (Prometheus-backed dashboards), all exposed through **Traefik**
ingress. A single bash script installs or uninstalls the whole stack.

**Bonus included:** GitOps with **ArgoCD** managed via **Kustomize**.

> No port-forwarding is used anywhere — every service is reached through Traefik
> ingress.

## Architecture

```
                 ┌──────────────────── MiniKube / K3d Cluster ────────────────────┐
                 │                                                                 │
  Incoming  ───► │   Traefik LB / Ingress ──┬──► Jenkins Server ──► Worker Pod ──┐ │
  requests       │                          │                                   │ │
                 │                          ├──► Grafana                        ▼ │
                 │                          │                              Postgres DB
                 │                          └──► (ArgoCD - bonus)                 │
                 └─────────────────────────────────────────────────────────────┘
```

## Repository layout

```
.
├── scripts/deploy.sh              # install / uninstall the entire solution
├── manifests/
│   ├── namespace/namespaces.yaml  # devops, jenkins-workers, monitoring, argocd
│   ├── secrets/postgres-secret.yaml   # Bonus: DB creds in K8s Secrets
│   ├── jenkins-worker-rbac.yaml   # RBAC for dynamic worker pods
│   └── ingress/ingress.yaml       # Traefik routes for Jenkins/Grafana/Traefik
├── helm/
│   ├── traefik-values.yaml        # Traefik LB + ingress controller
│   ├── postgresql/values.yaml     # Postgres, persistent storage, exporter
│   ├── jenkins/values.yaml        # Jenkins HA-style + K8s cloud + JCasC seed
│   └── grafana/
│       ├── values.yaml            # Grafana + Prometheus datasource
│       └── prometheus-values.yaml # kube-prometheus-stack (Prometheus only)
├── jenkins/
│   ├── jobs/record-timestamp-job.groovy   # Job DSL: every 5 min -> Postgres
│   └── pod-templates/worker-pod.yaml      # standalone worker pod reference
├── terraform/                     # Grafana dashboard (CPU/mem/throughput)
└── argocd/                        # Bonus: Kustomize base + dev overlay + apps
```

## Prerequisites

`kubectl`, `helm`, `docker`, and either `k3d` (default) or `minikube`.
Optional: `terraform` (for dashboard provisioning).

## Quick start

```bash
# Install everything (k3d + ArgoCD bonus)
./scripts/deploy.sh install --cluster k3d --with-argocd

# or with minikube, without ArgoCD
./scripts/deploy.sh install --cluster minikube
```

Add to `/etc/hosts`:

```
127.0.0.1  jenkins.localhost grafana.localhost traefik.localhost argocd.localhost
```

Access:

| Service | URL | Credentials |
|---------|-----|-------------|
| Jenkins | http://jenkins.localhost | from chart (`kubectl get secret -n devops jenkins -o jsonpath='{.data.jenkins-admin-password}' \| base64 -d`) |
| Grafana | http://grafana.localhost | admin / GrafanaAdmin!2024 |
| Traefik | http://traefik.localhost | — |
| ArgoCD  | http://argocd.localhost  | admin / `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d` |

Uninstall:

```bash
./scripts/deploy.sh uninstall                  # remove releases
./scripts/deploy.sh uninstall --destroy-cluster # also delete the cluster
```

## How each requirement is met

**Part 1 — Setup & Deployment.** `deploy.sh` provisions a k3d/minikube cluster
and installs all components via Helm.

**Postgres.** Bitnami chart with `persistence.enabled: true`. *Bonus:* connection
is secured via the `postgres-credentials` Kubernetes Secret (`existingSecret`),
no plaintext passwords in chart values.

**Jenkins.** Deployed via Helm with persistent storage. HA semantics come from
persistence + PodDisruptionBudget + probes (the OSS controller is a singleton;
true active/active isn't supported, so we document the approach). Configured
with a Kubernetes cloud pointing at the shared `jenkins-workers` namespace.

**DSL Jobs.** `jenkins/jobs/record-timestamp-job.groovy` defines a pipeline job
triggered by cron `H/5 * * * *` (every 5 minutes). Each run launches a dynamic
`postgres:16-alpine` worker pod that `INSERT`s `now()` into the `run_log` table.

**Part 3 — Load Balancer.** Traefik is deployed as a `LoadBalancer` service and
ingress controller, exposing Jenkins, Grafana, and its own dashboard.

**Part 4 — Monitoring.** Grafana via Helm; Prometheus scrapes the PostgreSQL
exporter; Terraform (`terraform/`) provisions a dashboard for CPU, memory, and
throughput metrics.

**Part 5 — Deployment script.** `scripts/deploy.sh install|uninstall`.

**Bonus — ArgoCD + Kustomize.** `argocd/base` + `argocd/overlays/dev` install
ArgoCD via Kustomize; `argocd/apps/applications.yaml` defines GitOps Applications
that sync Postgres, Jenkins, Grafana, and platform manifests from Git.

## Notes & before-you-run

- Replace `CHANGE-ME` in `helm/jenkins/values.yaml` (seed job) and
  `argocd/apps/applications.yaml` with your repo URL.
- Demo passwords are inline for the exercise. In production use Sealed Secrets,
  External Secrets, or Vault.
