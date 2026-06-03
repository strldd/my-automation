#!/usr/bin/env bash
# =====================================================================
# Deploys the full stack locally on k3d (Traefik built-in) or Minikube.
# Usage:  ./deploy.sh install [--ingress traefik|nginx]
#         ./deploy.sh uninstall
# All services are reachable via Traefik ingress. NO port-forwarding.
# =====================================================================
set -euo pipefail

ACTION="${1:-}"
INGRESS="traefik"
[[ "${2:-}" == "--ingress" ]] && INGRESS="${3:-traefik}"

CLUSTER="devops-exercise"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

add_repos() {
  helm repo add bitnami https://charts.bitnami.com/bitnami >/dev/null 2>&1 || true
  helm repo add jenkins https://charts.jenkins.io >/dev/null 2>&1 || true
  helm repo add grafana https://grafana.github.io/helm-charts >/dev/null 2>&1 || true
  helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx >/dev/null 2>&1 || true
  helm repo update >/dev/null
}

install() {
  echo ">> Creating k3d cluster (Traefik ships built-in)..."
  k3d cluster create "$CLUSTER" \
    --port "80:80@loadbalancer" \
    --port "443:443@loadbalancer" \
    --agents 2 || true

  add_repos

  for ns in data ci monitoring; do kubectl create namespace "$ns" 2>/dev/null || true; done

  echo ">> Optional NGINX ingress controller..."
  if [[ "$INGRESS" == "nginx" ]]; then
    helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
      -n ingress-nginx --create-namespace --wait
  fi

  echo ">> PostgreSQL..."
  kubectl apply -f "$ROOT/manifests/postgres-secret.yaml"
  helm upgrade --install postgresql bitnami/postgresql \
    -n data -f "$ROOT/helm-values/postgres-values.yaml" --wait

  echo ">> Jenkins (HA, dynamic agents in ns 'ci')..."
  helm upgrade --install jenkins jenkins/jenkins \
    -n ci -f "$ROOT/helm-values/jenkins-values.yaml" --wait
  # Replicate the postgres secret into ci so worker pods can read it
  kubectl get secret postgres-secret -n data -o yaml \
    | sed 's/namespace: data/namespace: ci/' | kubectl apply -f -

  echo ">> Grafana..."
  helm upgrade --install grafana grafana/grafana \
    -n monitoring -f "$ROOT/helm-values/grafana-values.yaml" --wait

  echo ">> Ingress (controller: $INGRESS)..."
  if [[ "$INGRESS" == "traefik" ]]; then
    kubectl apply -f "$ROOT/ingress/traefik-ingressroutes.yaml"
  else
    sed "s/ingressClassName: traefik/ingressClassName: $INGRESS/" \
      "$ROOT/ingress/portable-ingress.yaml" | kubectl apply -f -
  fi

  echo ">> Terraform (Grafana dashboard)..."
  ( cd "$ROOT/terraform" && terraform init -input=false && terraform apply -auto-approve ) || \
    echo "   (terraform skipped/failed — run manually once Grafana is reachable)"

  cat <<EOF

==============================================================
Done. Add these to /etc/hosts (pointing at 127.0.0.1):
  127.0.0.1 jenkins.local grafana.local traefik.local
Access (via $INGRESS ingress, no port-forward):
  Jenkins  -> http://jenkins.local
  Grafana  -> http://grafana.local
  Traefik  -> http://traefik.local   (dashboard)
==============================================================
EOF
}

uninstall() {
  echo ">> Tearing down..."
  ( cd "$ROOT/terraform" && terraform destroy -auto-approve ) 2>/dev/null || true
  k3d cluster delete "$CLUSTER" 2>/dev/null || true
  echo ">> Done."
}

case "$ACTION" in
  install)   install ;;
  uninstall) uninstall ;;
  *) echo "Usage: $0 install [--ingress traefik|nginx] | uninstall"; exit 1 ;;
esac
