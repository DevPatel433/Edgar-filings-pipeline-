variable "project_id" {
  type        = string
  description = "GCP project ID"
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "image" {
  type        = string
  description = "Container image built from the Dockerfile, e.g. us-central1-docker.pkg.dev/PROJECT/repo/edgar:tag"
}

variable "watchlist" {
  type    = string
  default = "AAPL,MSFT,NVDA,JPM,XOM"
}
