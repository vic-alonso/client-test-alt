resource "google_bigquery_dataset" "economic_data" {
  dataset_id  = "economic_indicators_${var.environment}"
  description = "Dataset para almacenar indicadores económicos extraídos de la World Bank API"
  location    = var.region

  labels = {
    client      = var.client_label
    environment = var.environment
  }
}

resource "google_bigquery_table" "world_bank_indicators" {
  dataset_id          = google_bigquery_dataset.economic_data.dataset_id
  table_id            = "world_bank_indicators"
  description         = "Tabla de indicadores económicos del Banco Mundial"
  deletion_protection = false

  labels = {
    client      = var.client_label
    environment = var.environment
  }

  schema = jsonencode([
    {
      name = "country"
      type = "STRING"
      mode = "REQUIRED"
      description = "Nombre del país"
    },
    {
      name = "country_code"
      type = "STRING"
      mode = "REQUIRED"
      description = "Código ISO del país"
    },
    {
      name = "indicator"
      type = "STRING"
      mode = "REQUIRED"
      description = "ID del indicador económico"
    },
    {
      name = "indicator_name"
      type = "STRING"
      mode = "REQUIRED"
      description = "Nombre legible del indicador"
    },
    {
      name = "year"
      type = "INTEGER"
      mode = "REQUIRED"
      description = "Año del dato"
    },
    {
      name = "value"
      type = "FLOAT"
      mode = "NULLABLE"
      description = "Valor del indicador (puede ser null)"
    },
    {
      name = "decimal"
      type = "INTEGER"
      mode = "REQUIRED"
      description = "Precisión decimal sugerida"
    },
    {
      name = "ingestion_timestamp"
      type = "TIMESTAMP"
      mode = "REQUIRED"
      description = "Marca de tiempo de la carga"
    }
  ])
}
