resource "google_storage_bucket" "cloud_function_source" {
  name     = "${var.project}-cf-source-${var.environment}"
  location = var.region

  uniform_bucket_level_access = true

  labels = {
    client      = var.client_label
    environment = var.environment
  }
}

data "archive_file" "cloud_function_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../cloud_function"
  output_path = "${path.module}/.tmp/cloud_function_source.zip"
}

resource "google_storage_bucket_object" "cloud_function_source" {
  name   = "cloud_function_source_${data.archive_file.cloud_function_zip.output_md5}.zip"
  bucket = google_storage_bucket.cloud_function_source.name
  source = data.archive_file.cloud_function_zip.output_path
}

resource "google_cloudfunctions2_function" "extract_world_bank_data" {
  name        = "extract-world-bank-data-${var.environment}"
  location    = var.region
  description = "Cloud Function que extrae indicadores económicos de la World Bank API y los carga en BigQuery"

  build_config {
    runtime     = "python312"
    entry_point = "extract_world_bank_data"

    source {
      storage_source {
        bucket = google_storage_bucket.cloud_function_source.name
        object = google_storage_bucket_object.cloud_function_source.name
      }
    }
  }

  service_config {
    max_instance_count = 1
    available_memory   = "256M"
    timeout_seconds    = 540

    environment_variables = {
      GCP_PROJECT = var.project
      BQ_DATASET  = google_bigquery_dataset.economic_data.dataset_id
      BQ_TABLE    = google_bigquery_table.world_bank_indicators.table_id
    }
  }

  labels = {
    client      = var.client_label
    environment = var.environment
  }
}

# Allow unauthenticated invocations for Cloud Scheduler HTTP trigger
resource "google_cloud_run_v2_service_iam_member" "invoker" {
  project  = var.project
  location = var.region
  name     = google_cloudfunctions2_function.extract_world_bank_data.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_cloudfunctions2_function.extract_world_bank_data.service_config[0].service_account_email}"
}
