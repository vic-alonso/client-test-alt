"""Entry point de la Cloud Function para extracción de datos económicos."""

from cloud_function.extraction import fetch_indicator_data
from cloud_function.loading import load_to_bigquery
from cloud_function.transformation import parse_api_response


def extract_world_bank_data(request) -> str:
    """Entry point de la Cloud Function.

    Orquesta la extracción, transformación y carga de datos económicos
    desde la World Bank API hacia BigQuery.

    Args:
        request: Objeto HTTP request (trigger de Cloud Scheduler).

    Returns:
        str: Mensaje de éxito con conteo de registros.

    Raises:
        Exception: Si la inserción en BigQuery falla.
    """
    raise NotImplementedError("Implementación pendiente en Tarea 5")
