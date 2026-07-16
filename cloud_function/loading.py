"""Módulo de carga: inserción de registros en BigQuery."""

import logging
from datetime import datetime, timezone

from google.cloud import bigquery

try:
    from cloud_function.transformation import EconomicRecord, record_to_dict
except ImportError:
    from transformation import EconomicRecord, record_to_dict

logger = logging.getLogger(__name__)


def load_to_bigquery(
    records: list[EconomicRecord],
    project_id: str,
    dataset_id: str,
    table_id: str,
) -> int:
    """Inserta registros en BigQuery.

    Convierte cada EconomicRecord a un diccionario, agrega el campo
    ingestion_timestamp y realiza la inserción usando el cliente de BigQuery.

    Args:
        records: Lista de EconomicRecord a insertar.
        project_id: ID del proyecto de GCP.
        dataset_id: ID del dataset de BigQuery.
        table_id: ID de la tabla de BigQuery.

    Returns:
        Número de registros insertados exitosamente.

    Raises:
        RuntimeError: Si la inserción en BigQuery falla.
    """
    if not records:
        logger.info("No records to insert into BigQuery.")
        return 0

    client = bigquery.Client(project=project_id)
    table_ref = f"{project_id}.{dataset_id}.{table_id}"

    ingestion_timestamp = datetime.now(timezone.utc).isoformat()

    rows_to_insert = []
    for record in records:
        row = record_to_dict(record)
        row["ingestion_timestamp"] = ingestion_timestamp
        rows_to_insert.append(row)

    errors = client.insert_rows_json(table_ref, rows_to_insert)

    if errors:
        error_msg = f"BigQuery insertion failed: {errors}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)

    inserted_count = len(rows_to_insert)
    logger.info(
        "Successfully inserted %d records into %s at %s",
        inserted_count,
        table_ref,
        ingestion_timestamp,
    )
    return inserted_count
