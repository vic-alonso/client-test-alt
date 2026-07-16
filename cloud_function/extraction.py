"""Módulo de extracción: llamadas HTTP a la World Bank API con paginación y reintentos."""

import requests


def fetch_indicator_data(
    indicator_id: str,
    base_url: str = "https://api.worldbank.org/v2/",
) -> list[dict]:
    """Extrae todos los registros de un indicador, manejando paginación y reintentos.

    Args:
        indicator_id: ID del indicador económico (e.g. "NY.GDP.MKTP.CD").
        base_url: URL base de la World Bank API.

    Returns:
        Lista de diccionarios con los registros crudos de la API.

    Raises:
        requests.exceptions.RequestException: Si todos los reintentos fallan.
    """
    raise NotImplementedError("Implementación pendiente en Tarea 3")
