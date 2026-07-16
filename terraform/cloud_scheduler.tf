variable "scheduler_cron" {
  description = "Expresión cron para la ejecución semanal del pipeline (por defecto: domingos a las 02:00 UTC)"
  type        = string
  default     = "0 2 * * 0"
}

variable "scheduler_timezone" {
  description = "Zona horaria para la expresión cron del scheduler"
  type        = string
  default     = "Etc/UTC"
}

variable "scheduler_retry_count" {
  description = "Número de reintentos del scheduler si la Cloud Function falla"
  type        = number
  default     = 3
}

resource "google_service_account" "scheduler_invoker" {
  account_id   = "scheduler-invoker-${var.environment}"
  display_name = "Cloud Scheduler Service Account for invoking Cloud Function"
  project      = var.project
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_invoker" {
  project  = var.project
  location = var.region
  name     = google_cloudfunctions2_function.extract_world_bank_data.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler_invoker.email}"
}

resource "google_cloud_scheduler_job" "weekly_extraction" {
  name        = "extract-world-bank-data-weekly-${var.environment}"
  description = "Job semanal que dispara la extracción de datos de la World Bank API"
  schedule    = var.scheduler_cron
  time_zone   = var.scheduler_timezone
  region      = var.region
  project     = var.project

  retry_config {
    retry_count = var.scheduler_retry_count
  }

  http_target {
    http_method = "POST"
    uri         = google_cloudfunctions2_function.extract_world_bank_data.url

    oidc_token {
      service_account_email = google_service_account.scheduler_invoker.email
      audience              = google_cloudfunctions2_function.extract_world_bank_data.url
    }
  }
}
