"""Módulo de carga: inserción de registros en BigQuery."""

from cloud_function.transformation import EconomicRecord


def load_to_bigquery(
    records: list[EconomicRecord],
    project_id: str,
    dataset_id: str,
    table_id: str,
) -> int:
    """Inserta registros en BigQuery.

    Args:
        records: Lista de EconomicRecord a insertar.
        project_id: ID del proyecto de GCP.
        dataset_id: ID del dataset de BigQuery.
        table_id: ID de la tabla de BigQuery.

    Returns:
        Número de registros insertados exitosamente.

    Raises:
        Exception: Si la inserción en BigQuery falla.
    """
    raise NotImplementedError("Implementación pendiente en Tarea 4")
