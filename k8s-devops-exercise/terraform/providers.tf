terraform {
  required_version = ">= 1.3.0"
  required_providers {
    grafana = {
      source  = "grafana/grafana"
      version = "~> 3.0"
    }
  }
}

# The Grafana URL is reached through Traefik ingress.
# Run `terraform apply` after the stack is up and hosts entries are set.
provider "grafana" {
  url  = var.grafana_url
  auth = "${var.grafana_user}:${var.grafana_password}"
}
