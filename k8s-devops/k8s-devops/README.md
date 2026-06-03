# DevOps Exercise — K8s + Jenkins + PostgreSQL + Grafana via Traefik

Everything is exposed through **Traefik ingress** — no port-forwarding. An
**optional NGINX ingress controller** is included as an alternative.

## Layout
```
helm-values/   postgres, jenkins (HA), grafana chart values
manifests/     postgres Secret (bonus: secured DB connection)
jenkins-dsl/   Job DSL — dynamic worker pod writes timestamp to Postgres every 5 min
ingress/       traefik-ingressroutes.yaml (Traefik-native CRDs)
               portable-ingress.yaml      (switch traefik<->nginx via ingressClassName)
terraform/     Grafana dashboard for Postgres CPU/memory/throughput
scripts/       deploy.sh install|uninstall
```

## Run
```bash
./scripts/deploy.sh install                 # Traefik (default)
./scripts/deploy.sh install --ingress nginx # use optional NGINX controller
./scripts/deploy.sh uninstall
```
Then add to `/etc/hosts`: `127.0.0.1 jenkins.local grafana.local traefik.local`

## Access
| Service | URL | Ingress |
|---|---|---|
| Jenkins | http://jenkins.local | Traefik (or NGINX) |
| Grafana | http://grafana.local | Traefik (or NGINX) |
| Traefik dashboard | http://traefik.local | Traefik |

## Notes on Jenkins ingress (your request)
- `ingress/traefik-ingressroutes.yaml` → Traefik `IngressRoute` CRD routing
  `Host(jenkins.local)` to the `jenkins` service on port 8080.
- `ingress/portable-ingress.yaml` → standard `Ingress` with
  `ingressClassName: traefik` (flip to `nginx` for the optional controller).
- The Jenkins Helm chart's own ingress is **disabled** so routing is fully
  controlled here, and `serviceType: ClusterIP` ensures access only via ingress.

> Replace the placeholder passwords in `manifests/postgres-secret.yaml` and the
> Grafana values before any real use.
