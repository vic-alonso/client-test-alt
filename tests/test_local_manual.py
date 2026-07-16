"""Test manual local: verifica conectividad con World Bank API y pipeline de transformación.

Este script realiza una prueba end-to-end (sin BigQuery) para validar:
1. Extracción de datos reales de la World Bank API
2. Parseo de la respuesta a registros internos
3. Validación de registros

Uso:
    uv run python -m tests.test_local_manual
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path for direct script execution
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from cloud_function.transformation import (
    parse_api_response,
    validate_record,
    record_to_dict,
)


def fetch_small_dataset(indicator_id: str, per_page: int = 10) -> list[dict]:
    """Extrae un dataset pequeño de la World Bank API para pruebas locales.

    A diferencia de fetch_indicator_data (que extrae TODAS las páginas),
    esta función solo obtiene una página con un número limitado de registros.

    Args:
        indicator_id: ID del indicador económico (e.g. "NY.GDP.MKTP.CD").
        per_page: Número máximo de registros por página.

    Returns:
        Lista de diccionarios crudos de la API.
    """
    url = f"https://api.worldbank.org/v2/country/all/indicator/{indicator_id}"
    params = {
        "format": "json",
        "page": 1,
        "per_page": per_page,
    }

    print(f"[Extracción] Llamando a World Bank API...")
    print(f"  URL: {url}")
    print(f"  Params: {params}")

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()

    data = response.json()

    if not isinstance(data, list) or len(data) < 2:
        print("  ERROR: Respuesta inesperada de la API")
        return []

    metadata = data[0]
    records = data[1] or []

    print(f"  Metadata: total={metadata.get('total')}, pages={metadata.get('pages')}, per_page={metadata.get('per_page')}")
    print(f"  Registros obtenidos en esta página: {len(records)}")

    return records


def main():
    """Ejecuta la prueba manual del pipeline local."""
    indicator_id = "NY.GDP.MKTP.CD"  # GDP (current US$)

    print("=" * 60)
    print("TEST MANUAL LOCAL - Pipeline de datos World Bank")
    print("=" * 60)
    print()

    # 1. Extracción: llamar a la API con dataset pequeño
    print("--- PASO 1: Extracción ---")
    raw_data = fetch_small_dataset(indicator_id, per_page=10)

    if not raw_data:
        print("ERROR: No se obtuvieron datos de la API. Abortando.")
        sys.exit(1)

    print()

    # 2. Transformación: parsear respuesta a registros internos
    print("--- PASO 2: Transformación (parseo) ---")
    parsed_records = parse_api_response(raw_data)
    print(f"  Registros parseados: {len(parsed_records)}")

    if parsed_records:
        sample = parsed_records[0]
        print(f"  Ejemplo de registro parseado:")
        print(f"    country: {sample.country}")
        print(f"    country_code: {sample.country_code}")
        print(f"    indicator: {sample.indicator}")
        print(f"    indicator_name: {sample.indicator_name}")
        print(f"    year: {sample.year}")
        print(f"    value: {sample.value}")
        print(f"    decimal: {sample.decimal}")

    print()

    # 3. Validación: validar cada registro
    print("--- PASO 3: Validación ---")
    valid_count = 0
    invalid_count = 0

    for record in parsed_records:
        record_dict = record_to_dict(record)
        if validate_record(record_dict):
            valid_count += 1
        else:
            invalid_count += 1
            print(f"  Registro inválido: {record_dict}")

    print(f"  Registros válidos: {valid_count}")
    print(f"  Registros inválidos: {invalid_count}")

    print()

    # 4. Resumen
    print("--- RESUMEN ---")
    print(f"  Indicador: {indicator_id}")
    print(f"  Registros extraídos (raw): {len(raw_data)}")
    print(f"  Registros parseados: {len(parsed_records)}")
    print(f"  Registros válidos: {valid_count}")
    print(f"  Registros inválidos: {invalid_count}")
    print(f"  Tasa de validación: {valid_count / len(parsed_records) * 100:.1f}%" if parsed_records else "  N/A")
    print()

    # Nota: BigQuery loading se omite (sin credenciales locales)
    print("--- NOTA ---")
    print("  La carga a BigQuery se omite (sin credenciales GCP locales).")
    print()

    if valid_count > 0:
        print("✓ Pipeline ejecutado exitosamente (extracción → transformación → validación)")
        sys.exit(0)
    else:
        print("✗ ERROR: No se obtuvieron registros válidos")
        sys.exit(1)


if __name__ == "__main__":
    main()
