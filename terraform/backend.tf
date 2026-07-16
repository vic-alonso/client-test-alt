terraform {
  backend "gcs" {
    bucket = "tfstate-gcp-sales-data-pipeline"
    prefix = "terraform/state"
  }
}
