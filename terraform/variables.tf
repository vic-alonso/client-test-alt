variable "project" {
  description = "ID del proyecto de GCP donde se desplegarán los recursos"
  type        = string
}

variable "region" {
  description = "Región de GCP para el despliegue de recursos"
  type        = string
  default     = "europe-west1"
}

variable "environment" {
  description = "Nombre del entorno (e.g., dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "client_label" {
  description = "Valor de la etiqueta 'client' para tracking y monitoreo de costos"
  type        = string
  default     = "test"
}
