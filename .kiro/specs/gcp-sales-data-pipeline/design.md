# Documento de Diseño: GCP Sales Data Pipeline

## Resumen (Overview)

Este documento describe la arquitectura y diseño técnico de un pipeline de datos en GCP que extrae indicadores económicos de la World Bank API semanalmente y los carga en BigQuery. El sistema utiliza una Cloud Function (Python) como motor de procesamiento, Cloud Scheduler para la programación semanal, y Terraform para gestionar toda la infraestructura. Cloud Build proporciona el pipeline de CI/CD.

### Decisiones de diseño clave

- **Python** como lenguaje de la Cloud Function por su ecosistema de librerías para manejo de datos y APIs HTTP.
- **Terraform** para IaC, permitiendo reproducibilidad y control de versiones de la infraestructura.
- **Cloud Build** como CI/CD nativo de GCP, simplificando la integración con los servicios de la plataforma.
- **Reintentos con backoff exponencial** para manejar la inestabilidad de la World Bank API.

---

## Arquitectura

### Diagrama de Arquitectura

```mermaid
graph LR
    subgraph GCP["Google Cloud Platform"]
        CS[Cloud Scheduler<br/>Cron semanal] -->|HTTP trigger| CF[Cloud Function<br/>Python]
        CF -->|INSERT| BQ[BigQuery<br/>Dataset + Tabla]
        CF -->|Logs| CL[Cloud Logging]
        CB[Cloud Build<br/>CI/CD] -->|terraform apply| TF[Terraform]
        TF -->|Provisiona| CS
        TF -->|Provisiona| CF
        TF -->|Provisiona| BQ
    end

    WB[World Bank API<br/>api.worldbank.org/v2/] -->|JSON response| CF
    CF -->|HTTP GET + paginación| WB
    GH[Repositorio Git<br/>Push a main] -->|Trigger| CB
```

### Flujo de datos

```mermaid
sequenceDiagram
    participant CS as Cloud Scheduler
    participant CF as Cloud Function
    participant WB as World Bank API
    participant BQ as BigQuery
    participant CL as Cloud Logging

    CS->>CF: Trigger semanal (HTTP)
    CF->>WB: GET /v2/country/all/indicator/{id}?format=json&page=1
    WB-->>CF: JSON response (page 1 + metadata paginación)
    
    loop Mientras haya más páginas
        CF->>WB: GET ...&page=N
        WB-->>CF: JSON response (page N)
    end

    CF->>CF: Parsear y validar registros
    CF->>CL: Log registros inválidos (si los hay)
    CF->>BQ: Insertar registros válidos
    CF->>CL: Log éxito (count + timestamp)
```

---

## Componentes e Interfaces

### 1. Cloud Function (`main.py`)

**Responsabilidad:** Orquestar la extracción, transformación y carga de datos.

**Interfaz pública:**
```python
def extract_world_bank_data(request) -> str:
    """Entry point de la Cloud Function.
    
    Args:
        request: Objeto HTTP request (trigger de Cloud Scheduler)
    
    Returns:
        str: Mensaje de éxito con conteo de registros
    
    Raises:
        Exception: Si la inserción en BigQuery falla
    """
```

**Módulos internos:**

| Módulo | Responsabilidad |
|--------|----------------|
| `extraction.py` | Llamadas HTTP a la World Bank API con paginación y reintentos |
| `transformation.py` | Parseo de JSON a registros internos, validación de campos |
| `loading.py` | Inserción de registros en BigQuery |

### 2. Módulo de Extracción (`extraction.py`)

```python
def fetch_indicator_data(indicator_id: str, base_url: str = "https://api.worldbank.org/v2/") -> list[dict]:
    """Extrae todos los registros de un indicador, manejando paginación y reintentos.
    
    - Timeout: 30 segundos por request
    - Reintentos: 3 con backoff exponencial
    - Paginación: Itera todas las páginas automáticamente
    """
```

### 3. Módulo de Transformación (`transformation.py`)

```python
@dataclass
class EconomicRecord:
    country: str
    country_code: str
    indicator: str
    indicator_name: str
    year: int
    value: float | None
    decimal: int

def parse_api_response(raw_data: list[dict]) -> list[EconomicRecord]:
    """Parsea la respuesta de la API a registros internos (country, country_code, indicator, indicator_name, year, value, decimal)."""

def validate_record(record: dict) -> bool:
    """Valida que un registro contenga los campos obligatorios (country, country_code, indicator, indicator_name, year, value, decimal)."""

def record_to_dict(record: EconomicRecord) -> dict:
    """Convierte un registro a diccionario para serialización JSON."""
```

### 4. Módulo de Carga (`loading.py`)

```python
def load_to_bigquery(records: list[EconomicRecord], project_id: str, dataset_id: str, table_id: str) -> int:
    """Inserta registros en BigQuery. Retorna el número de registros insertados."""
```

### 5. Infraestructura Terraform (`terraform/`)

| Archivo | Contenido |
|---------|-----------|
| `main.tf` | Provider GCP, recursos principales |
| `variables.tf` | Variables: project, region, environment, label |
| `cloud_function.tf` | Definición de la Cloud Function |
| `cloud_scheduler.tf` | Job de Cloud Scheduler con cron semanal |
| `bigquery.tf` | Dataset y tabla de BigQuery |
| `backend.tf` | Backend remoto en GCS |
| `outputs.tf` | URLs y nombres de recursos creados |

### 6. CI/CD (`cloudbuild.yaml`)

Pipeline con los pasos:
1. Instalar dependencias y ejecutar pruebas
2. `terraform init`
3. `terraform plan`
4. `terraform apply -auto-approve`

---

## Modelos de Datos

### Esquema de la tabla BigQuery

| Campo | Tipo | Modo | Descripción |
|-------|------|------|-------------|
| `country` | STRING | REQUIRED | Nombre del país |
| `country_code` | STRING | REQUIRED | Código ISO del país |
| `indicator` | STRING | REQUIRED | ID del indicador económico |
| `indicator_name` | STRING | REQUIRED | Nombre legible del indicador |
| `year` | INTEGER | REQUIRED | Año del dato |
| `value` | FLOAT | NULLABLE | Valor del indicador (puede ser null) |
| `decimal` | INTEGER | REQUIRED | Precisión decimal sugerida |
| `ingestion_timestamp` | TIMESTAMP | REQUIRED | Marca de tiempo de la carga |

### Estructura de respuesta World Bank API

```json
[
  {
    "page": 1,
    "pages": 3,
    "per_page": 50,
    "total": 150
  },
  [
    {
      "country": {"id": "AR", "value": "Argentina"},
      "indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"},
      "date": "2023",
      "value": 641131,
      "decimal": 0
    }
  ]
]
```

### Mapeo API → BigQuery

| Campo API | Campo interno | Transformación |
|-----------|---------------|----------------|
| `country.value` | `country` | Extraer valor del objeto anidado |
| `country.id` | `country_code` | Extraer ID (código ISO) del objeto anidado |
| `indicator.id` | `indicator` | Extraer ID del objeto anidado |
| `indicator.value` | `indicator_name` | Extraer nombre legible del objeto anidado |
| `date` | `year` | Convertir string a integer |
| `value` | `value` | Mantener como float (nullable) |
| `decimal` | `decimal` | Convertir a integer (precisión decimal sugerida) |

---

## Propiedades de Correctitud (Correctness Properties)

*Una propiedad es una característica o comportamiento que debe mantenerse verdadero en todas las ejecuciones válidas de un sistema — esencialmente, una declaración formal sobre lo que el sistema debe hacer. Las propiedades sirven como puente entre especificaciones legibles por humanos y garantías de correctitud verificables por máquina.*

### Propiedad 1: Round-trip de serialización de registros

*Para cualquier* registro económico válido (con country, country_code, indicator, indicator_name, year, value, decimal), serializar el registro a JSON y luego parsearlo de vuelta SHALL producir un objeto equivalente al original.

**Valida: Requisitos 6.1, 6.2, 6.3**

### Propiedad 2: Validación de campos obligatorios

*Para cualquier* diccionario de datos, la función de validación SHALL aceptar el registro si y solo si contiene los campos obligatorios (country, country_code, indicator, indicator_name, year, value, decimal) con tipos válidos.

**Valida: Requisitos 2.2, 2.3**

### Propiedad 3: Completitud de paginación

*Para cualquier* respuesta de API con N páginas y un total de M registros, la función de extracción SHALL recolectar exactamente M registros sin pérdida ni duplicación.

**Valida: Requisitos 1.3, 1.6**

### Propiedad 4: Campos desconocidos son ignorados

*Para cualquier* respuesta JSON que contenga campos adicionales no definidos en el esquema, el parseo SHALL extraer únicamente los campos definidos (country, country_code, indicator, indicator_name, year, value, decimal) e ignorar el resto.

**Valida: Requisitos 6.4**

---

## Manejo de Errores

| Escenario | Comportamiento | Logging |
|-----------|---------------|---------|
| World Bank API retorna 4xx/5xx | Log error + propagar excepción | Código HTTP + mensaje |
| World Bank API timeout (>30s) | Reintentar hasta 3 veces con backoff exponencial | Log cada reintento |
| Registro sin campos obligatorios | Descartar registro, continuar procesando | Warning con detalles del registro |
| Inserción BigQuery falla | Log error + propagar excepción | Error de BigQuery + registros afectados |
| Todas las reintentos fallidos | Propagar excepción final | Log todos los intentos fallidos |

### Estrategia de reintentos

```
Intento 1: inmediato
Intento 2: esperar 2 segundos
Intento 3: esperar 4 segundos
(backoff exponencial: 2^n segundos)
```

---

## Estrategia de Testing

### Enfoque dual

Este proyecto utiliza dos tipos de pruebas complementarias:

1. **Pruebas unitarias (pytest):** Verifican comportamientos específicos con ejemplos concretos
2. **Pruebas de propiedades (hypothesis):** Verifican propiedades universales con inputs generados aleatoriamente

### Pruebas de propiedades (Property-Based Testing)

**Librería:** [Hypothesis](https://hypothesis.readthedocs.io/) para Python

**Configuración:**
- Mínimo 100 iteraciones por propiedad
- Cada test referencia su propiedad del documento de diseño
- Formato de tag: `Feature: gcp-sales-data-pipeline, Property {N}: {texto}`

**Propiedades a implementar:**

| # | Propiedad | Módulo bajo prueba |
|---|-----------|-------------------|
| 1 | Round-trip serialización | `transformation.py` |
| 2 | Validación de campos | `transformation.py` |
| 3 | Completitud de paginación | `extraction.py` |
| 4 | Campos desconocidos ignorados | `transformation.py` |

### Pruebas unitarias (ejemplo)

| Test | Módulo | Qué verifica |
|------|--------|--------------|
| HTTP error logging | `extraction.py` | Que errores 4xx/5xx se loguean correctamente |
| Retry con backoff | `extraction.py` | Que se reintenta 3 veces con intervalos correctos |
| BigQuery insert error | `loading.py` | Que la excepción se propaga y se loguea |
| Success logging | `main.py` | Que se loguea count + timestamp al completar |

### Verificación incremental

El usuario verificará manualmente en cada paso:
1. Terraform plan/apply sin errores
2. Cloud Function desplegada y accesible
3. Ejecución manual de la function con datos reales
4. Cloud Scheduler dispara correctamente
5. Datos visibles en BigQuery
