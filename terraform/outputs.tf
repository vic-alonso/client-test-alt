output "cloud_function_name" {
  description = "Nombre de la Cloud Function desplegada"
  value       = google_cloudfunctions2_function.extract_world_bank_data.name
}

output "cloud_function_url" {
  description = "URL HTTP de la Cloud Function"
  value       = google_cloudfunctions2_function.extract_world_bank_data.url
}

output "cloud_scheduler_job_name" {
  description = "Nombre del job de Cloud Scheduler"
  value       = google_cloud_scheduler_job.weekly_extraction.name
}

output "cloud_scheduler_schedule" {
  description = "Expresión cron configurada en Cloud Scheduler"
  value       = google_cloud_scheduler_job.weekly_extraction.schedule
}

output "bigquery_dataset_id" {
  description = "ID del dataset de BigQuery"
  value       = google_bigquery_dataset.economic_data.dataset_id
}

output "bigquery_table_id" {
  description = "ID completo de la tabla de BigQuery (project:dataset.table)"
  value       = "${var.project}:${google_bigquery_dataset.economic_data.dataset_id}.${google_bigquery_table.world_bank_indicators.table_id}"
}

output "source_bucket_name" {
  description = "Nombre del bucket GCS con el código fuente de la Cloud Function"
  value       = google_storage_bucket.cloud_function_source.name
}

output "scheduler_service_account_email" {
  description = "Email de la service account usada por Cloud Scheduler para invocar la Cloud Function"
  value       = google_service_account.scheduler_invoker.email
}
