# GCP Sales Data Pipeline

A Google Cloud Platform data pipeline that extracts economic indicators from the [World Bank API](https://api.worldbank.org/v2/) on a weekly basis, transforms them, and loads them into BigQuery. Infrastructure is managed with Terraform and deployment is automated via Cloud Build.

---

## Architecture

```mermaid
graph LR
    subgraph GCP["Google Cloud Platform (project: lineage-alt-test)"]
        CS[Cloud Scheduler<br/>Weekly cron] -->|HTTP POST + OIDC| CF[Cloud Function Gen2<br/>Python 3.12]
        CF -->|INSERT rows| BQ[BigQuery<br/>Dataset + Table]
        CF -->|Logs| CL[Cloud Logging]
        CB[Cloud Build<br/>CI/CD] -->|terraform apply| TF[Terraform]
        TF -->|Provisions| CS
        TF -->|Provisions| CF
        TF -->|Provisions| BQ
    end

    WB[World Bank API<br/>api.worldbank.org/v2/] -->|JSON response| CF
    CF -->|HTTP GET + pagination| WB
    GH[Git Repository<br/>Push to main] -->|Trigger| CB
```

### Data Flow

1. **Cloud Scheduler** triggers the Cloud Function weekly (Sundays at 02:00 UTC)
2. **Cloud Function** extracts data from the World Bank API with pagination and retries
3. Data is parsed and validated (required fields check)
4. Valid records are inserted into **BigQuery**
5. Success/error logs are recorded in **Cloud Logging**

---

## Deployed Resources

All resources carry the label `client = "test"` for cost tracking and monitoring.

| Resource | Name | Type |
|----------|------|------|
| Cloud Function (Gen2) | `extract-world-bank-data-dev` | `google_cloudfunctions2_function` |
| Cloud Scheduler Job | `extract-world-bank-data-weekly-dev` | `google_cloud_scheduler_job` |
| BigQuery Dataset | `economic_indicators_dev` | `google_bigquery_dataset` |
| BigQuery Table | `world_bank_indicators` | `google_bigquery_table` |
| GCS Bucket (source code) | `lineage-alt-test-cf-source-dev` | `google_storage_bucket` |
| Service Account (scheduler) | `scheduler-invoker-dev@lineage-alt-test.iam.gserviceaccount.com` | `google_service_account` |
| Terraform State Bucket | `tfstate-gcp-sales-data-pipeline` | GCS Bucket (created manually) |

---

## Service Accounts

| Service Account | Purpose | Assigned Roles |
|-----------------|---------|----------------|
| `finops-agent@lineage-alt-test.iam.gserviceaccount.com` | Impersonated account for deployment (Terraform) | `roles/cloudfunctions.developer`, `roles/iam.serviceAccountAdmin`, `roles/iam.serviceAccountUser`, `roles/cloudscheduler.admin`, `roles/run.admin`, `roles/bigquery.admin`, `roles/storage.admin` |
| `scheduler-invoker-dev@lineage-alt-test.iam.gserviceaccount.com` | Cloud Function invocation from Cloud Scheduler | `roles/run.invoker` (on the Cloud Run service of the function) |
| `313639274779-compute@developer.gserviceaccount.com` | Compute Engine default (Cloud Function runtime) | `roles/run.invoker` (on the Cloud Run service of the function) |

---

## IAM Policy Bindings

| Resource | Principal | Role |
|----------|-----------|------|
| Cloud Run service `extract-world-bank-data-dev` | `serviceAccount:scheduler-invoker-dev@...` | `roles/run.invoker` |
| Cloud Run service `extract-world-bank-data-dev` | `serviceAccount:313639274779-compute@developer.gserviceaccount.com` | `roles/run.invoker` |
| Project `lineage-alt-test` | `serviceAccount:finops-agent@...` | `roles/cloudfunctions.developer` |
| Project `lineage-alt-test` | `serviceAccount:finops-agent@...` | `roles/iam.serviceAccountAdmin` |
| Project `lineage-alt-test` | `serviceAccount:finops-agent@...` | `roles/iam.serviceAccountUser` |
| Project `lineage-alt-test` | `serviceAccount:finops-agent@...` | `roles/cloudscheduler.admin` |
| Project `lineage-alt-test` | `serviceAccount:finops-agent@...` | `roles/run.admin` |

---

## BigQuery Schema

**Dataset:** `economic_indicators_dev`  
**Table:** `world_bank_indicators`

| Field | Type | Mode | Description |
|-------|------|------|-------------|
| `country` | STRING | REQUIRED | Country name |
| `country_code` | STRING | REQUIRED | ISO country code |
| `indicator` | STRING | REQUIRED | Economic indicator ID |
| `indicator_name` | STRING | REQUIRED | Human-readable indicator name |
| `year` | INTEGER | REQUIRED | Data year |
| `value` | FLOAT | NULLABLE | Indicator value |
| `decimal` | INTEGER | REQUIRED | Suggested decimal precision |
| `ingestion_timestamp` | TIMESTAMP | REQUIRED | Ingestion timestamp |

---

## Project Structure

```
.
├── cloud_function/
│   ├── __init__.py
│   ├── main.py                 # Cloud Function entry point
│   ├── extraction.py           # Data extraction (World Bank API)
│   ├── transformation.py       # Parsing, validation, serialization
│   ├── loading.py              # BigQuery loading
│   └── requirements.txt        # Cloud Function dependencies
├── terraform/
│   ├── main.tf                 # GCP provider + default labels
│   ├── variables.tf            # Project variables
│   ├── backend.tf              # Remote backend on GCS
│   ├── bigquery.tf             # Dataset and table
│   ├── cloud_function.tf       # Cloud Function Gen2
│   ├── cloud_scheduler.tf      # Scheduler + Service Account
│   └── outputs.tf              # Resource URLs and names
├── tests/
│   ├── test_transformation_properties.py  # PBT (hypothesis)
│   ├── test_extraction.py                 # Extraction tests
│   └── test_loading.py                    # Loading tests (BigQuery mock)
├── cloudbuild.yaml             # CI/CD pipeline
├── pyproject.toml              # Python project configuration
└── README.md
```

---

## Prerequisites

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- [Terraform](https://developer.hashicorp.com/terraform/install) >= 1.5.0
- [gcloud CLI](https://cloud.google.com/sdk/docs/install) authenticated
- GCP project with the following APIs enabled:
  - Cloud Functions API (`cloudfunctions.googleapis.com`)
  - Cloud Scheduler API (`cloudscheduler.googleapis.com`)
  - Cloud Run API (`run.googleapis.com`)
  - BigQuery API (`bigquery.googleapis.com`)
  - Cloud Build API (`cloudbuild.googleapis.com`)
  - IAM API (`iam.googleapis.com`)

---

## Installation and Local Development

```bash
# Clone the repository
git clone <repo-url>
cd client-test-alt

# Install development dependencies
uv sync --extra dev
```

---

## Tests

### Run all tests

```bash
uv run --extra dev pytest tests/ -v
```

### Property-Based Tests (Hypothesis)

```bash
uv run --extra dev pytest tests/test_transformation_properties.py -v
```

### Extraction tests (API mocks)

```bash
uv run --extra dev pytest tests/test_extraction.py -v
```

### Loading tests (BigQuery mock)

```bash
uv run --extra dev pytest tests/test_loading.py -v
```

---

## Terraform Deployment

### Terraform Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `project` | GCP project ID | *(required)* |
| `region` | GCP region | `us-central1` |
| `environment` | Environment name | `dev` |
| `client_label` | Value of `client` label | `test` |
| `scheduler_cron` | Scheduler cron expression | `0 2 * * 0` (Sundays 02:00 UTC) |
| `scheduler_timezone` | Cron timezone | `Etc/UTC` |
| `scheduler_retry_count` | Retries if the function fails | `3` |

### Commands

```bash
# Initialize Terraform (requires GCS bucket for state)
cd terraform
terraform init

# Preview changes
terraform plan -var="project=lineage-alt-test"

# Apply changes
terraform apply -var="project=lineage-alt-test"

# Destroy resources
terraform destroy -var="project=lineage-alt-test"
```

### Remote Backend

Terraform state is stored in:
- **Bucket:** `gs://tfstate-gcp-sales-data-pipeline`
- **Prefix:** `terraform/state`

> The bucket must exist before running `terraform init`. Create it with:
> ```bash
> gcloud storage buckets create gs://tfstate-gcp-sales-data-pipeline \
>   --project=lineage-alt-test \
>   --location=us-central1 \
>   --uniform-bucket-level-access
> ```

---

## CI/CD with Cloud Build

The pipeline (`cloudbuild.yaml`) runs the following steps on push to the main branch:

1. **Test** — Installs dependencies and runs `pytest tests/ -v`
2. **Terraform init** — Initializes the remote backend
3. **Terraform plan** — Shows planned changes
4. **Terraform apply** — Applies changes automatically

### Cloud Build Substitutions

| Variable | Default | Description |
|----------|---------|-------------|
| `_ENVIRONMENT` | `dev` | Deployment environment |
| `_CLIENT_LABEL` | `test` | Client label value |

---

## Environment Variables (Cloud Function)

| Variable | Value | Description |
|----------|-------|-------------|
| `GCP_PROJECT` | `lineage-alt-test` | GCP project ID |
| `BQ_DATASET` | `economic_indicators_dev` | BigQuery dataset |
| `BQ_TABLE` | `world_bank_indicators` | BigQuery table |
| `INDICATOR_ID` | `NY.GDP.MKTP.CD` (code default) | Economic indicator to extract |

---

## Manual Cloud Function Invocation

```bash
# Invoke the function directly
curl -X POST \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  https://us-central1-lineage-alt-test.cloudfunctions.net/extract-world-bank-data-dev

# Force execution from Cloud Scheduler
gcloud scheduler jobs run extract-world-bank-data-weekly-dev \
  --location=us-central1
```

---

## Query Data in BigQuery

```sql
-- Check loaded data
SELECT country, indicator_name, year, value, ingestion_timestamp
FROM `lineage-alt-test.economic_indicators_dev.world_bank_indicators`
ORDER BY ingestion_timestamp DESC
LIMIT 20;

-- Count records per indicator
SELECT indicator, indicator_name, COUNT(*) as records
FROM `lineage-alt-test.economic_indicators_dev.world_bank_indicators`
GROUP BY indicator, indicator_name;
```

---

## Monitoring and Logs

```bash
# View Cloud Function logs
gcloud functions logs read extract-world-bank-data-dev \
  --region=us-central1 \
  --gen2 \
  --limit=50

# View Cloud Scheduler job details
gcloud scheduler jobs describe extract-world-bank-data-weekly-dev \
  --location=us-central1
```

---

## Resource Cleanup

```bash
# Destroy all infrastructure
cd terraform
terraform destroy -var="project=lineage-alt-test"

# Delete state bucket (optional)
gcloud storage rm --recursive gs://tfstate-gcp-sales-data-pipeline
```
