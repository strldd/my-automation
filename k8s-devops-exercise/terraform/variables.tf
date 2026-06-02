variable "grafana_url" {
  description = "Grafana base URL (via Traefik ingress)"
  type        = string
  default     = "http://grafana.localhost"
}

variable "grafana_user" {
  description = "Grafana admin user"
  type        = string
  default     = "admin"
}

variable "grafana_password" {
  description = "Grafana admin password"
  type        = string
  default     = "GrafanaAdmin!2024"
  sensitive   = true
}

variable "prometheus_datasource_uid" {
  description = "UID of the Prometheus datasource provisioned in Grafana"
  type        = string
  default     = "prometheus"
}
