"""Módulo de transformación: parseo de JSON a registros internos y validación."""

from dataclasses import dataclass


@dataclass
class EconomicRecord:
    """Registro económico normalizado."""

    country: str
    country_code: str
    indicator: str
    indicator_name: str
    year: int
    value: float | None
    decimal: int


def parse_api_response(raw_data: list[dict]) -> list[EconomicRecord]:
    """Parsea la respuesta de la API a registros internos.

    Cada elemento de raw_data es un diccionario con la estructura de la
    World Bank API:
        {
            "country": {"id": "AR", "value": "Argentina"},
            "indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"},
            "date": "2023",
            "value": 641131,
            "decimal": 0,
            ...
        }

    Solo se extraen los campos definidos en el esquema (country, country_code,
    indicator, indicator_name, year, value, decimal). Campos adicionales son
    ignorados.

    Args:
        raw_data: Lista de diccionarios crudos de la World Bank API.

    Returns:
        Lista de EconomicRecord parseados.
    """
    records: list[EconomicRecord] = []

    for entry in raw_data:
        try:
            country_obj = entry.get("country")
            country = country_obj.get("value", "") if isinstance(country_obj, dict) else str(country_obj) if country_obj is not None else ""
            country_code = country_obj.get("id", "") if isinstance(country_obj, dict) else ""

            indicator_obj = entry.get("indicator")
            indicator = indicator_obj.get("id", "") if isinstance(indicator_obj, dict) else str(indicator_obj) if indicator_obj is not None else ""
            indicator_name = indicator_obj.get("value", "") if isinstance(indicator_obj, dict) else ""

            date_raw = entry.get("date")
            year = int(date_raw) if date_raw is not None else 0

            value_raw = entry.get("value")
            value = float(value_raw) if value_raw is not None else None

            decimal_raw = entry.get("decimal")
            decimal = int(decimal_raw) if decimal_raw is not None else 0

            records.append(
                EconomicRecord(
                    country=country,
                    country_code=country_code,
                    indicator=indicator,
                    indicator_name=indicator_name,
                    year=year,
                    value=value,
                    decimal=decimal,
                )
            )
        except (ValueError, TypeError, AttributeError):
            # Skip entries that cannot be parsed (e.g. non-numeric date)
            continue

    return records


def validate_record(record: dict) -> bool:
    """Valida que un registro contenga los campos obligatorios con tipos válidos.

    Campos obligatorios:
        - country: debe ser un string no vacío
        - country_code: debe ser un string no vacío
        - indicator: debe ser un string no vacío
        - indicator_name: debe ser un string no vacío
        - year: debe ser un entero
        - value: debe ser un número (int o float) o None
        - decimal: debe ser un entero

    Args:
        record: Diccionario con datos crudos de un registro.

    Returns:
        True si el registro es válido, False en caso contrario.
    """
    if not isinstance(record, dict):
        return False

    # Check all required keys are present
    required_keys = ("country", "country_code", "indicator", "indicator_name", "year", "value", "decimal")
    for key in required_keys:
        if key not in record:
            return False

    # Validate country: non-empty string
    country = record["country"]
    if not isinstance(country, str) or not country:
        return False

    # Validate country_code: non-empty string
    country_code = record["country_code"]
    if not isinstance(country_code, str) or not country_code:
        return False

    # Validate indicator: non-empty string
    indicator = record["indicator"]
    if not isinstance(indicator, str) or not indicator:
        return False

    # Validate indicator_name: non-empty string
    indicator_name = record["indicator_name"]
    if not isinstance(indicator_name, str) or not indicator_name:
        return False

    # Validate year: must be an integer (not bool, which is a subclass of int)
    year = record["year"]
    if isinstance(year, bool) or not isinstance(year, int):
        return False

    # Validate value: must be a number (int or float) or None
    value = record["value"]
    if value is not None:
        if isinstance(value, bool):
            return False
        if not isinstance(value, (int, float)):
            return False

    # Validate decimal: must be an integer (not bool)
    decimal = record["decimal"]
    if isinstance(decimal, bool) or not isinstance(decimal, int):
        return False

    return True


def record_to_dict(record: EconomicRecord) -> dict:
    """Convierte un registro a diccionario para serialización JSON.

    Args:
        record: Instancia de EconomicRecord.

    Returns:
        Diccionario con los campos del registro:
        country, country_code, indicator, indicator_name, year, value, decimal.
    """
    return {
        "country": record.country,
        "country_code": record.country_code,
        "indicator": record.indicator,
        "indicator_name": record.indicator_name,
        "year": record.year,
        "value": record.value,
        "decimal": record.decimal,
    }
