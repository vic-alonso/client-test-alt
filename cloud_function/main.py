"""Entry point de la Cloud Function para extracción de datos económicos."""

import logging
import os

try:
    from cloud_function.extraction import fetch_indicator_data
    from cloud_function.loading import load_to_bigquery
    from cloud_function.transformation import (
        EconomicRecord,
        parse_api_response,
        validate_record,
        record_to_dict,
    )
except ImportError:
    from extraction import fetch_indicator_data
    from loading import load_to_bigquery
    from transformation import (
        EconomicRecord,
        parse_api_response,
        validate_record,
        record_to_dict,
    )

logger = logging.getLogger(__name__)

# Configuración por defecto (puede sobreescribirse con variables de entorno)
DEFAULT_INDICATOR_ID = "NY.GDP.MKTP.CD"
DEFAULT_PROJECT_ID = os.environ.get("GCP_PROJECT", "")
DEFAULT_DATASET_ID = os.environ.get("BQ_DATASET", "economic_data")
DEFAULT_TABLE_ID = os.environ.get("BQ_TABLE", "world_bank_indicators")


def extract_world_bank_data(request) -> str:
    """Entry point de la Cloud Function.

    Orquesta la extracción, transformación y carga de datos económicos
    desde la World Bank API hacia BigQuery.

    Flujo:
        1. Extrae datos crudos de la World Bank API (con paginación y reintentos)
        2. Parsea la respuesta JSON a registros internos (EconomicRecord)
        3. Valida cada registro y descarta los inválidos (con logging)
        4. Carga los registros válidos en BigQuery

    Args:
        request: Objeto HTTP request (trigger de Cloud Scheduler).

    Returns:
        str: Mensaje de éxito con conteo de registros.

    Raises:
        Exception: Si la inserción en BigQuery falla.
    """
    indicator_id = os.environ.get("INDICATOR_ID", DEFAULT_INDICATOR_ID)
    project_id = os.environ.get("GCP_PROJECT", DEFAULT_PROJECT_ID)
    dataset_id = os.environ.get("BQ_DATASET", DEFAULT_DATASET_ID)
    table_id = os.environ.get("BQ_TABLE", DEFAULT_TABLE_ID)

    logger.info("Iniciando extracción para indicador: %s", indicator_id)

    # 1. Extracción: obtener datos crudos de la World Bank API
    raw_data = fetch_indicator_data(indicator_id)
    logger.info("Datos crudos obtenidos: %d registros", len(raw_data))

    # 2. Transformación: parsear respuesta JSON a registros internos
    parsed_records = parse_api_response(raw_data)
    logger.info("Registros parseados: %d", len(parsed_records))

    # 3. Validación: filtrar registros inválidos
    valid_records: list[EconomicRecord] = []
    invalid_count = 0

    for record in parsed_records:
        record_dict = record_to_dict(record)
        if validate_record(record_dict):
            valid_records.append(record)
        else:
            invalid_count += 1
            logger.warning(
                "Registro inválido descartado: %s", record_dict
            )

    logger.info(
        "Validación completada: %d válidos, %d inválidos",
        len(valid_records),
        invalid_count,
    )

    # 4. Carga: insertar registros válidos en BigQuery
    inserted_count = load_to_bigquery(
        records=valid_records,
        project_id=project_id,
        dataset_id=dataset_id,
        table_id=table_id,
    )

    success_msg = (
        f"Extracción completada: {inserted_count} registros insertados "
        f"para indicador {indicator_id}"
    )
    logger.info(success_msg)

    return success_msg
