"""Módulo de extracción: llamadas HTTP a la World Bank API con paginación y reintentos."""

import logging
import time

import requests

logger = logging.getLogger(__name__)

# Configuración de reintentos y timeout
MAX_RETRIES = 3
TIMEOUT_SECONDS = 30


def _request_page(url: str, params: dict) -> requests.Response:
    """Realiza una solicitud HTTP GET a la World Bank API con reintentos y backoff exponencial.

    Estrategia de reintentos:
        - Intento 1: inmediato
        - Intento 2: esperar 2 segundos (2^1)
        - Intento 3: esperar 4 segundos (2^2)

    Args:
        url: URL completa del endpoint.
        params: Parámetros de query string.

    Returns:
        Objeto Response de requests.

    Raises:
        requests.exceptions.HTTPError: Si la API retorna un código de error HTTP (4xx/5xx)
            después de agotar todos los reintentos.
        requests.exceptions.RequestException: Si la solicitud falla después de agotar
            todos los reintentos.
    """
    last_exception: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)

            # Si la API retorna un error HTTP (4xx/5xx), loguear y reintentar
            if not response.ok:
                logger.error(
                    "HTTP error %d en intento %d/%d: %s",
                    response.status_code,
                    attempt,
                    MAX_RETRIES,
                    response.text,
                )
                response.raise_for_status()

            return response

        except requests.exceptions.RequestException as exc:
            last_exception = exc

            if attempt < MAX_RETRIES:
                wait_time = 2**attempt  # 2^1=2s, 2^2=4s
                logger.warning(
                    "Intento %d/%d fallido. Reintentando en %ds. Error: %s",
                    attempt,
                    MAX_RETRIES,
                    wait_time,
                    str(exc),
                )
                time.sleep(wait_time)
            else:
                logger.error(
                    "Todos los reintentos agotados (%d/%d). Error final: %s",
                    attempt,
                    MAX_RETRIES,
                    str(exc),
                )

    # Si llegamos aquí, todos los reintentos fallaron
    raise last_exception  # type: ignore[misc]


def fetch_indicator_data(
    indicator_id: str,
    base_url: str = "https://api.worldbank.org/v2/",
) -> list[dict]:
    """Extrae todos los registros de un indicador, manejando paginación y reintentos.

    Realiza solicitudes HTTP GET a la World Bank API iterando por todas las páginas
    disponibles hasta recolectar la totalidad de los registros.

    Args:
        indicator_id: ID del indicador económico (e.g. "NY.GDP.MKTP.CD").
        base_url: URL base de la World Bank API.

    Returns:
        Lista de diccionarios con los registros crudos de la API.

    Raises:
        requests.exceptions.HTTPError: Si la API retorna un código de error HTTP (4xx/5xx).
        requests.exceptions.RequestException: Si todos los reintentos fallan.
    """
    url = f"{base_url}country/all/indicator/{indicator_id}"
    all_records: list[dict] = []
    current_page = 1
    total_pages = 1  # Se actualiza con la primera respuesta

    while current_page <= total_pages:
        params = {
            "format": "json",
            "page": current_page,
            "per_page": 50,
        }

        response = _request_page(url, params)
        data = response.json()

        # La World Bank API retorna un array de 2 elementos:
        # [0] = metadata de paginación, [1] = lista de registros
        if not isinstance(data, list) or len(data) < 2:
            logger.warning(
                "Respuesta inesperada de la API para indicador %s, página %d",
                indicator_id,
                current_page,
            )
            break

        metadata = data[0]
        records = data[1]

        # Actualizar total de páginas desde metadata
        total_pages = metadata.get("pages", 1)

        # Acumular registros (puede ser None si no hay datos)
        if records is not None:
            all_records.extend(records)

        logger.info(
            "Indicador %s: página %d/%d obtenida (%d registros en esta página)",
            indicator_id,
            current_page,
            total_pages,
            len(records) if records else 0,
        )

        current_page += 1

    logger.info(
        "Extracción completa para indicador %s: %d registros totales",
        indicator_id,
        len(all_records),
    )

    return all_records
