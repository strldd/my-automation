#!/usr/bin/env bash

set -euo pipefail

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
CLUSTER_NAME="devops-cluster"
CLUSTER_TYPE="k3d"
WITH_ARGOCD="false"

NS_DEVOPS="devops"
NS_MONITORING="monitoring"
NS_TRAEFIK="traefik"
NS_ARGOCD="argocd"

# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
log()  { printf "\033[1;34m[INFO]\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m[WARN]\033[0m %s\n" "$*"; }
err()  { printf "\033[1;31m[ERR ]\033[0m %s\n" "$*" >&2; }

need() {
  command -v "$1" >/dev/null 2>&1 || { err "'$1' is required but not installed."; exit 1; }
}

check_prereqs() {
  log "Checking prerequisites..."
  need kubectl
  need helm
  need docker
  if [[ "$CLUSTER_TYPE" == "k3d" ]]; then need k3d; else need minikube; fi
  [[ "$WITH_ARGOCD" == "true" ]] && need kubectl
  log "All prerequisites present."
}

add_helm_repos() {
  log "Adding/updating Helm repositories..."
  helm repo add bitnami https://charts.bitnami.com/bitnami >/dev/null 2>&1 || true
  helm repo add jenkins https://charts.jenkins.io >/dev/null 2>&1 || true
  helm repo add grafana https://grafana.github.io/helm-charts >/dev/null 2>&1 || true
  helm repo add traefik https://traefik.github.io/charts >/dev/null 2>&1 || true
  helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
  helm repo update >/dev/null
}

# ----------------------------------------------------------------------------
# Cluster lifecycle
# ----------------------------------------------------------------------------
create_cluster() {
  if [[ "$CLUSTER_TYPE" == "k3d" ]]; then
    if k3d cluster list 2>/dev/null | grep -q "$CLUSTER_NAME"; then
      log "k3d cluster '$CLUSTER_NAME' already exists."
    else
      log "Creating k3d cluster '$CLUSTER_NAME' (disabling built-in Traefik so we deploy our own)..."
      k3d cluster create "$CLUSTER_NAME" \
        --api-port 6550 \
        -p "80:80@loadbalancer" \
        -p "443:443@loadbalancer" \
        --k3s-arg "--disable=traefik@server:0" \
        --agents 1
    fi
  else
    if minikube status -p "$CLUSTER_NAME" >/dev/null 2>&1; then
      log "minikube cluster '$CLUSTER_NAME' already running."
    else
      log "Creating minikube cluster '$CLUSTER_NAME'..."
      minikube start -p "$CLUSTER_NAME" --driver=docker
      minikube addons disable ingress -p "$CLUSTER_NAME" >/dev/null 2>&1 || true
    fi
  fi
  kubectl cluster-info >/dev/null
}

delete_cluster() {
  if [[ "$CLUSTER_TYPE" == "k3d" ]]; then
    k3d cluster delete "$CLUSTER_NAME" 2>/dev/null || warn "k3d cluster not found."
  else
    minikube delete -p "$CLUSTER_NAME" 2>/dev/null || warn "minikube cluster not found."
  fi
}

# ----------------------------------------------------------------------------
# Install
# ----------------------------------------------------------------------------
apply_base() {
  log "Creating namespaces..."
  kubectl apply -f "$ROOT_DIR/manifests/namespace/namespaces.yaml"

  log "Creating PostgreSQL secrets..."
  kubectl apply -f "$ROOT_DIR/manifests/secrets/postgres-secret.yaml"

  log "Applying Jenkins worker RBAC..."
  kubectl apply -f "$ROOT_DIR/manifests/jenkins-worker-rbac.yaml"
}

install_traefik() {
  log "Installing Traefik (LoadBalancer + Ingress controller)..."
  helm upgrade --install traefik traefik/traefik \
    -n "$NS_TRAEFIK" --create-namespace \
    -f "$ROOT_DIR/helm/traefik-values.yaml" --wait --timeout 5m
}

install_postgres() {
  log "Installing PostgreSQL with persistent storage..."
  helm upgrade --install postgresql bitnami/postgresql \
    -n "$NS_DEVOPS" \
    -f "$ROOT_DIR/helm/postgresql/values.yaml" --wait --timeout 5m
}

install_jenkins() {
  log "Installing Jenkins (HA-style, persistent, dynamic agents)..."
  helm upgrade --install jenkins jenkins/jenkins \
    -n "$NS_DEVOPS" \
    -f "$ROOT_DIR/helm/jenkins/values.yaml" --wait --timeout 8m
}

install_monitoring() {
  log "Installing Prometheus stack..."
  helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
    -n "$NS_MONITORING" \
    -f "$ROOT_DIR/helm/grafana/prometheus-values.yaml" --wait --timeout 8m

  log "Installing Grafana..."
  helm upgrade --install grafana grafana/grafana \
    -n "$NS_MONITORING" \
    -f "$ROOT_DIR/helm/grafana/values.yaml" --wait --timeout 5m
}

install_ingress() {
  log "Applying Traefik ingress routes..."
  kubectl apply -f "$ROOT_DIR/manifests/ingress/ingress.yaml"
}

install_argocd() {
  log "Installing ArgoCD via Kustomize (bonus)..."
  kubectl apply -k "$ROOT_DIR/argocd/overlays/dev"
  log "Waiting for ArgoCD server..."
  kubectl rollout status deploy/argocd-server -n "$NS_ARGOCD" --timeout 300s || true
  log "Applying ArgoCD Applications..."
  kubectl apply -f "$ROOT_DIR/argocd/apps/applications.yaml" || \
    warn "Update repoURL in argocd/apps/applications.yaml before syncing."
}

apply_terraform() {
  if command -v terraform >/dev/null 2>&1; then
    log "Applying Terraform Grafana dashboard..."
    ( cd "$ROOT_DIR/terraform" && terraform init -input=false >/dev/null && \
      terraform apply -auto-approve ) || \
      warn "Terraform apply failed — ensure grafana.localhost is reachable, then run manually."
  else
    warn "terraform not installed — skipping dashboard provisioning. Run 'terraform apply' in ./terraform later."
  fi
}

print_hosts_hint() {
  cat <<'EOF'

------------------------------------------------------------------
Add these entries to /etc/hosts (point at your Traefik LB / 127.0.0.1):

  127.0.0.1  jenkins.localhost grafana.localhost traefik.localhost argocd.localhost

Then access (NO port-forwarding):
  Jenkins  -> http://jenkins.localhost
  Grafana  -> http://grafana.localhost   (admin / GrafanaAdmin!2024)
  Traefik  -> http://traefik.localhost
  ArgoCD   -> http://argocd.localhost
------------------------------------------------------------------
EOF
}

do_install() {
  check_prereqs
  create_cluster
  add_helm_repos
  apply_base
  install_traefik
  install_postgres
  install_jenkins
  install_monitoring
  install_ingress
  [[ "$WITH_ARGOCD" == "true" ]] && install_argocd
  apply_terraform
  log "Installation complete."
  print_hosts_hint
}

# ----------------------------------------------------------------------------
# Uninstall
# ----------------------------------------------------------------------------
do_uninstall() {
  log "Uninstalling solution..."
  if [[ "$WITH_ARGOCD" == "true" ]]; then
    kubectl delete -f "$ROOT_DIR/argocd/apps/applications.yaml" --ignore-not-found || true
    kubectl delete -k "$ROOT_DIR/argocd/overlays/dev" --ignore-not-found || true
  fi
  ( cd "$ROOT_DIR/terraform" && terraform destroy -auto-approve 2>/dev/null ) || true
  kubectl delete -f "$ROOT_DIR/manifests/ingress/ingress.yaml" --ignore-not-found || true
  helm uninstall grafana -n "$NS_MONITORING" 2>/dev/null || true
  helm uninstall kube-prometheus-stack -n "$NS_MONITORING" 2>/dev/null || true
  helm uninstall jenkins -n "$NS_DEVOPS" 2>/dev/null || true
  helm uninstall postgresql -n "$NS_DEVOPS" 2>/dev/null || true
  helm uninstall traefik -n "$NS_TRAEFIK" 2>/dev/null || true
  kubectl delete -f "$ROOT_DIR/manifests/jenkins-worker-rbac.yaml" --ignore-not-found || true
  kubectl delete -f "$ROOT_DIR/manifests/secrets/postgres-secret.yaml" --ignore-not-found || true
  kubectl delete -f "$ROOT_DIR/manifests/namespace/namespaces.yaml" --ignore-not-found || true
  warn "Helm releases removed. To fully tear down the cluster, run with --destroy-cluster."
  if [[ "${DESTROY_CLUSTER:-false}" == "true" ]]; then
    delete_cluster
  fi
  log "Uninstall complete."
}

# ----------------------------------------------------------------------------
# Arg parsing
# ----------------------------------------------------------------------------
ACTION="${1:-}"
shift || true

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cluster)        CLUSTER_TYPE="$2"; shift 2 ;;
    --with-argocd)    WITH_ARGOCD="true"; shift ;;
    --destroy-cluster) DESTROY_CLUSTER="true"; shift ;;
    *) err "Unknown option: $1"; exit 1 ;;
  esac
done

case "$ACTION" in
  install)   do_install ;;
  uninstall) do_uninstall ;;
  *)
    cat <<EOF
Usage: $0 {install|uninstall} [options]

Options:
  --cluster {minikube|k3d}   Cluster type (default: k3d)
  --with-argocd              Also deploy ArgoCD via Kustomize (bonus)
  --destroy-cluster          (uninstall only) also delete the local cluster

Examples:
  $0 install --cluster k3d --with-argocd
  $0 uninstall --destroy-cluster
EOF
    exit 1
    ;;
esac
