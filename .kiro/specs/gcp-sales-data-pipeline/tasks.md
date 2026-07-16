# Tareas de Implementación: GCP Sales Data Pipeline

## Tarea 1: Estructura del proyecto y dependencias

- [x] 1.1 Crear estructura de directorios: `cloud_function/`, `terraform/`, `tests/`
- [x] 1.2 Crear `cloud_function/requirements.txt` con dependencias (google-cloud-bigquery, requests)
- [x] 1.3 Crear `cloud_function/__init__.py` y archivos base de los módulos
- [x] 1.4 Actualizar `pyproject.toml` con dependencias de desarrollo (pytest, hypothesis)

## Tarea 2: Módulo de transformación (parseo y validación)

- [x] 2.1 Implementar dataclass `EconomicRecord` en `cloud_function/transformation.py`
- [x] 2.2 Implementar `parse_api_response()` que parsea la respuesta JSON de World Bank API a registros internos
- [x] 2.3 Implementar `validate_record()` que valida campos obligatorios (country, country_code, indicator, indicator_name, year, value, decimal)
- [x] 2.4 Implementar `record_to_dict()` para serialización de registros a JSON
- [x] 2.5 Escribir pruebas de propiedades para round-trip y validación (`tests/test_transformation_properties.py`)
  - [x] 2.5.1 [PBT] Propiedad 1: Round-trip de serialización de registros
  - [x] 2.5.2 [PBT] Propiedad 2: Validación de campos obligatorios
  - [x] 2.5.3 [PBT] Propiedad 4: Campos desconocidos son ignorados

## Tarea 3: Módulo de extracción (World Bank API)

- [ ] 3.1 Implementar `fetch_indicator_data()` en `cloud_function/extraction.py` con paginación
- [ ] 3.2 Implementar lógica de reintentos con backoff exponencial (3 reintentos, timeout 30s)
- [ ] 3.3 Escribir pruebas unitarias para extracción (`tests/test_extraction.py`)
  - [ ] 3.3.1 Test de paginación con respuestas mockeadas
  - [ ] 3.3.2 Test de reintentos y backoff
  - [ ] 3.3.3 [PBT] Propiedad 3: Completitud de paginación

## Tarea 4: Módulo de carga (BigQuery)

- [ ] 4.1 Implementar `load_to_bigquery()` en `cloud_function/loading.py`
- [ ] 4.2 Implementar logging de éxito (count + timestamp) y errores
- [ ] 4.3 Escribir prueba unitaria con mock de BigQuery client (`tests/test_loading.py`)

## Tarea 5: Entry point de la Cloud Function

- [ ] 5.1 Implementar `extract_world_bank_data()` en `cloud_function/main.py` que orquesta extracción → transformación → carga
- [ ] 5.2 Probar manualmente la función localmente con una llamada directa a la World Bank API

## Tarea 6: Infraestructura Terraform

- [ ] 6.1 Crear `terraform/variables.tf` con variables (project, region, environment, label client)
- [ ] 6.2 Crear `terraform/backend.tf` con backend remoto en GCS
- [ ] 6.3 Crear `terraform/main.tf` con provider de GCP
- [ ] 6.4 Crear `terraform/bigquery.tf` con dataset y tabla (esquema: country, country_code, indicator, indicator_name, year, value, decimal, ingestion_timestamp)
- [ ] 6.5 Crear `terraform/cloud_function.tf` con la Cloud Function (Python, trigger HTTP)
- [ ] 6.6 Crear `terraform/cloud_scheduler.tf` con job semanal (expresión cron configurable)
- [ ] 6.7 Crear `terraform/outputs.tf` con URLs y nombres de recursos
- [ ] 6.8 Verificar `terraform plan` sin errores

## Tarea 7: CI/CD con Cloud Build

- [ ] 7.1 Crear `cloudbuild.yaml` en la raíz con pasos: test → terraform init → plan → apply
- [ ] 7.2 Verificar que el pipeline ejecuta pruebas antes del despliegue

## Tarea 8: Verificación end-to-end

- [ ] 8.1 Desplegar con `terraform apply` y verificar recursos creados con label `client=test`
- [ ] 8.2 Ejecutar la Cloud Function manualmente y verificar datos en BigQuery
- [ ] 8.3 Verificar que Cloud Scheduler está configurado y dispara la función
