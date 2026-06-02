
resource "grafana_dashboard" "postgres_performance" {
  config_json = file("${path.module}/dashboard-postgres.json")
  overwrite   = true
}

output "dashboard_url" {
  description = "URL of the provisioned PostgreSQL dashboard"
  value       = "${var.grafana_url}${grafana_dashboard.postgres_performance.url}"
}
