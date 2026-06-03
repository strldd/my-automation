terraform {
  required_providers {
    grafana = {
      source  = "grafana/grafana"
      version = "~> 3.0"
    }
  }
}

variable "grafana_url" {
  type    = string
  default = "http://grafana.local"
}

variable "grafana_auth" {
  type    = string
  default = "admin:ChangeMeGrafana123!"
}

provider "grafana" {
  url  = var.grafana_url
  auth = var.grafana_auth
}

# Dashboard visualizing PostgreSQL CPU, memory and throughput metrics
resource "grafana_dashboard" "postgres" {
  config_json = jsonencode({
    title = "PostgreSQL Performance"
    uid   = "postgres-perf"
    panels = [
      {
        title   = "CPU Usage"
        type    = "timeseries"
        gridPos = { h = 8, w = 12, x = 0, y = 0 }
        targets = [{
          expr         = "rate(container_cpu_usage_seconds_total{pod=~\"postgresql.*\"}[5m])"
          legendFormat = "cpu"
        }]
      },
      {
        title   = "Memory Usage"
        type    = "timeseries"
        gridPos = { h = 8, w = 12, x = 12, y = 0 }
        targets = [{
          expr         = "container_memory_working_set_bytes{pod=~\"postgresql.*\"}"
          legendFormat = "memory"
        }]
      },
      {
        title   = "Throughput (tuples/sec)"
        type    = "timeseries"
        gridPos = { h = 8, w = 24, x = 0, y = 8 }
        targets = [{
          expr         = "rate(pg_stat_database_tup_fetched{datname=\"jenkinsdb\"}[5m])"
          legendFormat = "fetched"
        }]
      }
    ]
    schemaVersion = 39
    time          = { from = "now-1h", to = "now" }
  })
}
