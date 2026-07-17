# Cloud Build 2nd Gen - Conexión GitHub y Repositorio
#
# IMPORTANTE: Después de ejecutar `terraform apply` para la conexión,
# deberás completar la autorización OAuth de GitHub manualmente:
#   1. Ejecuta: terraform apply -target=google_cloudbuildv2_connection.github
#   2. Ve a la consola de GCP: Cloud Build > Repositories > Connections
#   3. Haz clic en la conexión "github-connection-dev" y completa la autorización OAuth
#   4. Una vez autorizada, ejecuta: terraform apply (para crear el repositorio enlazado)

variable "github_app_installation_id" {
  description = "ID de instalación de la GitHub App de Cloud Build. Se obtiene de la URL de la app instalada en GitHub (Settings > Applications > Google Cloud Build)"
  type        = number
  default     = 0 # Reemplazar con el ID real tras instalar la GitHub App
}

variable "repository_name" {
  description = "Nombre del repositorio en GitHub (sin el owner)"
  type        = string
  default     = "client-test-alt"
}

variable "github_owner" {
  description = "Propietario del repositorio en GitHub (usuario u organización)"
  type        = string
  default     = "vic-alonso"
}

# Conexión de Cloud Build con GitHub (2nd gen)
resource "google_cloudbuildv2_connection" "github" {
  project  = var.project
  location = var.region
  name     = "github-connection-${var.environment}"

  github_config {
    app_installation_id = var.github_app_installation_id
  }
}

# Repositorio enlazado a la conexión
resource "google_cloudbuildv2_repository" "main" {
  project           = var.project
  location          = var.region
  name              = "${var.github_owner}-${var.repository_name}"
  parent_connection = google_cloudbuildv2_connection.github.name
  remote_uri        = "https://github.com/${var.github_owner}/${var.repository_name}.git"
}

# Trigger de Cloud Build que se ejecuta en push a main
resource "google_cloudbuild_trigger" "push_to_main" {
  project  = var.project
  location = var.region
  name     = "deploy-pipeline-${var.environment}"

  description = "Trigger que ejecuta el pipeline CI/CD al hacer push a la rama main"

  repository_event_config {
    repository = google_cloudbuildv2_repository.main.id
    push {
      branch = "^main$"
    }
  }

  filename = "cloudbuild.yaml"

  included_files = [
    "cloud_function/**",
    "terraform/**",
    "cloudbuild.yaml",
    "pyproject.toml",
  ]
}

output "cloudbuild_connection_name" {
  description = "Nombre de la conexión de Cloud Build con GitHub"
  value       = google_cloudbuildv2_connection.github.name
}

output "cloudbuild_repository_name" {
  description = "Nombre del repositorio enlazado en Cloud Build"
  value       = google_cloudbuildv2_repository.main.name
}

output "cloudbuild_trigger_name" {
  description = "Nombre del trigger de Cloud Build"
  value       = google_cloudbuild_trigger.push_to_main.name
}
