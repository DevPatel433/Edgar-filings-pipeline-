output "api_url" {
  value = google_cloud_run_v2_service.api.uri
}

output "raw_bucket" {
  value = google_storage_bucket.raw.name
}
