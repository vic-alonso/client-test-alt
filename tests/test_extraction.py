"""Tests for the extraction module.

Includes unit tests for pagination and retries, and a property-based test
verifying pagination completeness.
"""

import string

import pytest
import requests
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from unittest.mock import patch, MagicMock

from cloud_function.extraction import fetch_indicator_data, _request_page, MAX_RETRIES, TIMEOUT_SECONDS


# --- Helpers ---


def _make_api_response(page: int, total_pages: int, records: list[dict]) -> list:
    """Build a World Bank API-style response with metadata + records."""
    return [
        {"page": page, "pages": total_pages, "per_page": 50, "total": total_pages * len(records)},
        records,
    ]


def _make_mock_response(json_data, status_code=200, ok=True):
    """Create a mock requests.Response."""
    mock = MagicMock(spec=requests.Response)
    mock.json.return_value = json_data
    mock.status_code = status_code
    mock.ok = ok
    mock.text = "" if ok else f"Error {status_code}"
    if not ok:
        mock.raise_for_status.side_effect = requests.exceptions.HTTPError(
            f"{status_code} Server Error"
        )
    return mock


# --- 3.3.1 Test de paginación con respuestas mockeadas ---


class TestPagination:
    """Unit tests for pagination logic in fetch_indicator_data."""

    @patch("cloud_function.extraction.requests.get")
    def test_single_page_response(self, mock_get):
        """Single-page API response returns all records correctly."""
        records = [
            {"country": {"id": "AR", "value": "Argentina"}, "indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"}, "date": "2023", "value": 641131, "decimal": 0},
            {"country": {"id": "BR", "value": "Brazil"}, "indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP"}, "date": "2023", "value": 1920000, "decimal": 0},
        ]
        mock_get.return_value = _make_mock_response(_make_api_response(1, 1, records))

        result = fetch_indicator_data("NY.GDP.MKTP.CD")

        assert len(result) == 2
        assert result[0]["country"]["value"] == "Argentina"
        assert result[1]["country"]["value"] == "Brazil"
        mock_get.assert_called_once()

    @patch("cloud_function.extraction.requests.get")
    def test_multi_page_response(self, mock_get):
        """Multi-page API response iterates all pages and collects all records."""
        page1_records = [{"country": {"id": "AR", "value": "Argentina"}, "indicator": {"id": "X", "value": "X"}, "date": "2023", "value": 1, "decimal": 0}]
        page2_records = [{"country": {"id": "BR", "value": "Brazil"}, "indicator": {"id": "X", "value": "X"}, "date": "2023", "value": 2, "decimal": 0}]
        page3_records = [{"country": {"id": "CL", "value": "Chile"}, "indicator": {"id": "X", "value": "X"}, "date": "2023", "value": 3, "decimal": 0}]

        mock_get.side_effect = [
            _make_mock_response(_make_api_response(1, 3, page1_records)),
            _make_mock_response(_make_api_response(2, 3, page2_records)),
            _make_mock_response(_make_api_response(3, 3, page3_records)),
        ]

        result = fetch_indicator_data("TEST.IND")

        assert len(result) == 3
        assert result[0]["country"]["value"] == "Argentina"
        assert result[1]["country"]["value"] == "Brazil"
        assert result[2]["country"]["value"] == "Chile"
        assert mock_get.call_count == 3

    @patch("cloud_function.extraction.requests.get")
    def test_pagination_params_sent_correctly(self, mock_get):
        """Each page request includes correct page number and format params."""
        records = [{"country": {"id": "AR", "value": "Argentina"}, "indicator": {"id": "X", "value": "X"}, "date": "2023", "value": 1, "decimal": 0}]
        mock_get.side_effect = [
            _make_mock_response(_make_api_response(1, 2, records)),
            _make_mock_response(_make_api_response(2, 2, records)),
        ]

        fetch_indicator_data("NY.GDP.MKTP.CD")

        # Verify page params for first call
        first_call_params = mock_get.call_args_list[0][1]["params"]
        assert first_call_params["page"] == 1
        assert first_call_params["format"] == "json"
        assert first_call_params["per_page"] == 50

        # Verify page params for second call
        second_call_params = mock_get.call_args_list[1][1]["params"]
        assert second_call_params["page"] == 2

    @patch("cloud_function.extraction.requests.get")
    def test_empty_response_records_none(self, mock_get):
        """Handles API response where records list is None (no data)."""
        mock_get.return_value = _make_mock_response([
            {"page": 1, "pages": 1, "per_page": 50, "total": 0},
            None,
        ])

        result = fetch_indicator_data("EMPTY.IND")

        assert result == []

    @patch("cloud_function.extraction.requests.get")
    def test_unexpected_response_format(self, mock_get):
        """Handles unexpected response format gracefully (not a 2-element list)."""
        mock_get.return_value = _make_mock_response({"error": "invalid indicator"})

        result = fetch_indicator_data("BAD.IND")

        assert result == []

    @patch("cloud_function.extraction.requests.get")
    def test_custom_base_url(self, mock_get):
        """Custom base_url is used in the request."""
        records = [{"country": {"id": "AR", "value": "Argentina"}, "indicator": {"id": "X", "value": "X"}, "date": "2023", "value": 1, "decimal": 0}]
        mock_get.return_value = _make_mock_response(_make_api_response(1, 1, records))

        fetch_indicator_data("TEST.IND", base_url="https://custom.api.org/v2/")

        called_url = mock_get.call_args[0][0]
        assert called_url.startswith("https://custom.api.org/v2/")


# --- 3.3.2 Test de reintentos y backoff ---


class TestRetriesAndBackoff:
    """Unit tests for retry logic with exponential backoff in _request_page."""

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_retries_on_timeout(self, mock_get, mock_sleep):
        """Retries up to MAX_RETRIES times on timeout, then raises."""
        mock_get.side_effect = requests.exceptions.Timeout("Connection timed out")

        with pytest.raises(requests.exceptions.Timeout):
            _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        assert mock_get.call_count == MAX_RETRIES

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_backoff_timing(self, mock_get, mock_sleep):
        """Backoff waits 2s after first failure, 4s after second."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Network error")

        with pytest.raises(requests.exceptions.ConnectionError):
            _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        # Verify exponential backoff: 2^1=2, 2^2=4
        assert mock_sleep.call_count == MAX_RETRIES - 1
        mock_sleep.assert_any_call(2)  # 2^1 after first failure
        mock_sleep.assert_any_call(4)  # 2^2 after second failure

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_succeeds_after_transient_failure(self, mock_get, mock_sleep):
        """Returns response after a transient failure followed by success."""
        success_response = _make_mock_response(
            _make_api_response(1, 1, [{"test": "data"}])
        )
        mock_get.side_effect = [
            requests.exceptions.Timeout("timeout"),
            success_response,
        ]

        result = _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        assert result == success_response
        assert mock_get.call_count == 2
        mock_sleep.assert_called_once_with(2)  # 2^1 after first failure

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_retries_on_http_5xx(self, mock_get, mock_sleep):
        """Retries on HTTP 5xx server errors."""
        mock_get.return_value = _make_mock_response(
            None, status_code=503, ok=False
        )

        with pytest.raises(requests.exceptions.HTTPError):
            _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        assert mock_get.call_count == MAX_RETRIES

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_retries_on_http_4xx(self, mock_get, mock_sleep):
        """Retries on HTTP 4xx client errors (API may be temporarily rate-limited)."""
        mock_get.return_value = _make_mock_response(
            None, status_code=429, ok=False
        )

        with pytest.raises(requests.exceptions.HTTPError):
            _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        assert mock_get.call_count == MAX_RETRIES

    @patch("cloud_function.extraction.requests.get")
    def test_timeout_parameter_passed(self, mock_get):
        """Requests are made with the configured timeout."""
        mock_get.return_value = _make_mock_response(
            _make_api_response(1, 1, [{"test": "data"}])
        )

        _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        _, kwargs = mock_get.call_args
        assert kwargs["timeout"] == TIMEOUT_SECONDS

    @patch("cloud_function.extraction.time.sleep")
    @patch("cloud_function.extraction.requests.get")
    def test_no_sleep_on_first_attempt(self, mock_get, mock_sleep):
        """First attempt is immediate, no sleep before it."""
        mock_get.return_value = _make_mock_response(
            _make_api_response(1, 1, [{"test": "data"}])
        )

        _request_page("https://api.worldbank.org/v2/test", {"format": "json"})

        mock_sleep.assert_not_called()


# --- 3.3.3 [PBT] Propiedad 3: Completitud de paginación ---


class TestProperty3PaginationCompleteness:
    """Feature: gcp-sales-data-pipeline, Property 3: Completitud de paginación

    **Validates: Requirements 1.3, 1.6**

    For any API response with N pages and a total of M records, the extraction
    function SHALL collect exactly M records without loss or duplication.
    """

    @given(
        num_pages=st.integers(min_value=1, max_value=10),
        records_per_page=st.integers(min_value=1, max_value=20),
    )
    @settings(max_examples=100)
    @patch("cloud_function.extraction.requests.get")
    def test_collects_all_records_across_pages(
        self, mock_get, num_pages: int, records_per_page: int
    ):
        """All records across all pages are collected without loss or duplication."""
        total_records = num_pages * records_per_page

        # Generate unique records for each page
        pages = []
        for page_num in range(1, num_pages + 1):
            page_records = [
                {
                    "country": {"id": f"C{i}", "value": f"Country{i}"},
                    "indicator": {"id": "TEST", "value": "Test Indicator"},
                    "date": str(2000 + i),
                    "value": float(i),
                    "decimal": 0,
                }
                for i in range((page_num - 1) * records_per_page, page_num * records_per_page)
            ]
            response = _make_mock_response(
                _make_api_response(page_num, num_pages, page_records)
            )
            pages.append(response)

        mock_get.side_effect = pages

        result = fetch_indicator_data("TEST.IND")

        # Property: no loss — total count matches expected
        assert len(result) == total_records

        # Property: no duplication — all records are unique (by country id)
        country_ids = [r["country"]["id"] for r in result]
        assert len(set(country_ids)) == total_records

    @given(
        num_pages=st.integers(min_value=1, max_value=5),
    )
    @settings(max_examples=50)
    @patch("cloud_function.extraction.requests.get")
    def test_requests_exactly_n_pages(self, mock_get, num_pages: int):
        """The function makes exactly N requests for an N-page response."""
        record = {
            "country": {"id": "AR", "value": "Argentina"},
            "indicator": {"id": "TEST", "value": "Test"},
            "date": "2023",
            "value": 1.0,
            "decimal": 0,
        }

        pages = [
            _make_mock_response(_make_api_response(p, num_pages, [record]))
            for p in range(1, num_pages + 1)
        ]
        mock_get.side_effect = pages

        fetch_indicator_data("TEST.IND")

        assert mock_get.call_count == num_pages
