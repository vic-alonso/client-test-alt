"""Property-based tests for the transformation module.

Uses Hypothesis to verify properties hold across all valid inputs.
"""

import string

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from cloud_function.transformation import (
    EconomicRecord,
    parse_api_response,
    record_to_dict,
    validate_record,
)


# --- Strategies ---

def non_empty_text():
    """Strategy for non-empty strings (printable, no whitespace-only)."""
    return st.text(
        alphabet=string.ascii_letters + string.digits + " _-.",
        min_size=1,
        max_size=50,
    ).filter(lambda s: s.strip() != "")


def economic_record_strategy():
    """Strategy for generating valid EconomicRecord instances."""
    return st.builds(
        EconomicRecord,
        country=non_empty_text(),
        country_code=non_empty_text(),
        indicator=non_empty_text(),
        indicator_name=non_empty_text(),
        year=st.integers(min_value=1900, max_value=2100),
        value=st.one_of(st.none(), st.floats(allow_nan=False, allow_infinity=False)),
        decimal=st.integers(min_value=0, max_value=10),
    )


def valid_record_dict_strategy():
    """Strategy for generating valid flat record dicts."""
    return st.fixed_dictionaries({
        "country": non_empty_text(),
        "country_code": non_empty_text(),
        "indicator": non_empty_text(),
        "indicator_name": non_empty_text(),
        "year": st.integers(min_value=1900, max_value=2100),
        "value": st.one_of(
            st.none(),
            st.integers(min_value=-1_000_000, max_value=1_000_000),
            st.floats(allow_nan=False, allow_infinity=False),
        ),
        "decimal": st.integers(min_value=0, max_value=10),
    })


# --- Property 1: Round-trip de serialización de registros ---


class TestProperty1RoundTrip:
    """Feature: gcp-sales-data-pipeline, Property 1: Round-trip de serialización de registros

    **Validates: Requirements 6.1, 6.2, 6.3**

    For any valid EconomicRecord (with country, country_code, indicator,
    indicator_name, year, value, decimal), serializing the record to dict
    via record_to_dict() and then constructing an EconomicRecord from that
    dict SHALL produce an equivalent object to the original.
    """

    @given(record=economic_record_strategy())
    @settings(max_examples=100)
    def test_round_trip_serialization(self, record: EconomicRecord):
        """Serializing to dict and reconstructing produces equivalent record."""
        serialized = record_to_dict(record)

        # Reconstruct from dict
        reconstructed = EconomicRecord(
            country=serialized["country"],
            country_code=serialized["country_code"],
            indicator=serialized["indicator"],
            indicator_name=serialized["indicator_name"],
            year=serialized["year"],
            value=serialized["value"],
            decimal=serialized["decimal"],
        )

        assert reconstructed == record


# --- Property 2: Validación de campos obligatorios ---


class TestProperty2Validation:
    """Feature: gcp-sales-data-pipeline, Property 2: Validación de campos obligatorios

    **Validates: Requirements 2.2, 2.3**

    For any dictionary of data, the validate_record() function SHALL accept
    the record if and only if it contains the required fields (country,
    country_code, indicator, indicator_name, year, value, decimal) with
    valid types.
    """

    @given(record=valid_record_dict_strategy())
    @settings(max_examples=100)
    def test_valid_records_are_accepted(self, record: dict):
        """Valid records with all required fields and correct types are accepted."""
        assert validate_record(record) is True

    @given(record=valid_record_dict_strategy(), key_to_remove=st.sampled_from(
        ["country", "country_code", "indicator", "indicator_name", "year", "value", "decimal"]
    ))
    @settings(max_examples=100)
    def test_missing_required_field_is_rejected(self, record: dict, key_to_remove: str):
        """Removing any required field causes rejection."""
        incomplete = {k: v for k, v in record.items() if k != key_to_remove}
        assert validate_record(incomplete) is False

    @given(record=valid_record_dict_strategy())
    @settings(max_examples=100)
    def test_invalid_string_fields_rejected(self, record: dict):
        """Empty string in string fields causes rejection."""
        # Test with empty country
        invalid = {**record, "country": ""}
        assert validate_record(invalid) is False

    @given(record=valid_record_dict_strategy())
    @settings(max_examples=100)
    def test_bool_year_rejected(self, record: dict):
        """Boolean value for year is rejected (bool is subclass of int)."""
        invalid = {**record, "year": True}
        assert validate_record(invalid) is False

    @given(record=valid_record_dict_strategy())
    @settings(max_examples=100)
    def test_bool_decimal_rejected(self, record: dict):
        """Boolean value for decimal is rejected."""
        invalid = {**record, "decimal": False}
        assert validate_record(invalid) is False

    @given(record=valid_record_dict_strategy())
    @settings(max_examples=100)
    def test_bool_value_rejected(self, record: dict):
        """Boolean value for the value field is rejected."""
        invalid = {**record, "value": True}
        assert validate_record(invalid) is False


# --- Property 4: Campos desconocidos son ignorados ---


class TestProperty4UnknownFieldsIgnored:
    """Feature: gcp-sales-data-pipeline, Property 4: Campos desconocidos son ignorados

    **Validates: Requirements 6.4**

    For any JSON response containing additional fields not defined in the
    schema, parse_api_response() SHALL extract only the defined fields
    (country, country_code, indicator, indicator_name, year, value, decimal)
    and ignore the rest.
    """

    @given(
        country_name=non_empty_text(),
        country_code=non_empty_text(),
        indicator_id=non_empty_text(),
        indicator_name=non_empty_text(),
        year=st.integers(min_value=1900, max_value=2100),
        value=st.one_of(st.none(), st.floats(allow_nan=False, allow_infinity=False)),
        decimal_val=st.integers(min_value=0, max_value=10),
        extra_fields=st.dictionaries(
            keys=st.text(
                alphabet=string.ascii_lowercase,
                min_size=1,
                max_size=20,
            ).filter(lambda k: k not in ("country", "indicator", "date", "value", "decimal")),
            values=st.one_of(
                st.text(max_size=50),
                st.integers(),
                st.floats(allow_nan=False, allow_infinity=False),
                st.none(),
            ),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=100)
    def test_extra_fields_in_api_response_are_ignored(
        self,
        country_name: str,
        country_code: str,
        indicator_id: str,
        indicator_name: str,
        year: int,
        value,
        decimal_val: int,
        extra_fields: dict,
    ):
        """Extra fields in the API response dict are not present in parsed records."""
        # Build a World Bank API-style dict with extra fields
        api_entry = {
            "country": {"id": country_code, "value": country_name},
            "indicator": {"id": indicator_id, "value": indicator_name},
            "date": str(year),
            "value": value,
            "decimal": decimal_val,
            **extra_fields,
        }

        results = parse_api_response([api_entry])

        assert len(results) == 1
        record = results[0]

        # Verify only defined fields are present
        expected_fields = {"country", "country_code", "indicator", "indicator_name", "year", "value", "decimal"}
        actual_fields = set(vars(record).keys())
        assert actual_fields == expected_fields

        # Verify correct values extracted
        assert record.country == country_name
        assert record.country_code == country_code
        assert record.indicator == indicator_id
        assert record.indicator_name == indicator_name
        assert record.year == year
        assert record.decimal == decimal_val

        # Value comparison (handle float precision)
        if value is None:
            assert record.value is None
        else:
            assert record.value == float(value)
