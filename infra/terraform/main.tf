resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-edgar-raw"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = false
}

resource "google_bigquery_dataset" "edgar" {
  dataset_id = "edgar"
  location   = "US"
}

resource "google_service_account" "pipeline" {
  account_id   = "edgar-pipeline"
  display_name = "EDGAR pipeline"
}

resource "google_project_iam_member" "bq_editor" {
  project = var.project_id
  role    = "roles/bigquery.dataEditor"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_storage_bucket_iam_member" "raw_writer" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_cloud_run_v2_service" "api" {
  name     = "edgar-rag-api"
  location = var.region

  template {
    service_account = google_service_account.pipeline.email
    containers {
      image = var.image
      env {
        name  = "WATCHLIST"
        value = var.watchlist
      }
    }
  }
}

resource "google_cloud_run_v2_job" "poll" {
  name     = "edgar-poll"
  location = var.region

  template {
    template {
      service_account = google_service_account.pipeline.email
      containers {
        image   = var.image
        command = ["python", "-m", "edgar_pipeline.cli", "poll"]
        env {
          name  = "WATCHLIST"
          value = var.watchlist
        }
      }
    }
  }
}

resource "google_cloud_scheduler_job" "poll" {
  name      = "edgar-poll-every-15m"
  region    = var.region
  schedule  = "*/15 * * * *"
  time_zone = "Etc/UTC"

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.poll.name}:run"
    oauth_token {
      service_account_email = google_service_account.pipeline.email
    }
  }
}
