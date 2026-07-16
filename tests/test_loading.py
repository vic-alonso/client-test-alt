"""Unit tests for the loading module with mocked BigQuery client."""

from unittest.mock import MagicMock, patch

import pytest

from cloud_function.loading import load_to_bigquery
from cloud_function.transformation import EconomicRecord


@pytest.fixture
def sample_records():
    """Create a list of sample EconomicRecord instances for testing."""
    return [
        EconomicRecord(
            country="Argentina",
            country_code="AR",
            indicator="NY.GDP.MKTP.CD",
            indicator_name="GDP (current US$)",
            year=2023,
            value=641131.0,
            decimal=0,
        ),
        EconomicRecord(
            country="Brazil",
            country_code="BR",
            indicator="NY.GDP.MKTP.CD",
            indicator_name="GDP (current US$)",
            year=2023,
            value=1920000.0,
            decimal=0,
        ),
    ]


@pytest.fixture
def single_record():
    """Create a single EconomicRecord with a null value field."""
    return [
        EconomicRecord(
            country="Chile",
            country_code="CL",
            indicator="SP.POP.TOTL",
            indicator_name="Population, total",
            year=2022,
            value=None,
            decimal=0,
        ),
    ]


class TestLoadToBigQuerySuccess:
    """Tests for successful BigQuery insertion scenarios."""

    @patch("cloud_function.loading.bigquery.Client")
    def test_inserts_records_and_returns_count(self, mock_client_cls, sample_records):
        """Successful insertion returns the number of records inserted."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []  # No errors

        result = load_to_bigquery(
            records=sample_records,
            project_id="my-project",
            dataset_id="my_dataset",
            table_id="my_table",
        )

        assert result == 2
        mock_client_cls.assert_called_once_with(project="my-project")
        mock_client.insert_rows_json.assert_called_once()

    @patch("cloud_function.loading.bigquery.Client")
    def test_inserts_correct_table_reference(self, mock_client_cls, sample_records):
        """The table reference is formatted as project.dataset.table."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []

        load_to_bigquery(
            records=sample_records,
            project_id="proj-123",
            dataset_id="ds_economic",
            table_id="indicators",
        )

        call_args = mock_client.insert_rows_json.call_args
        table_ref = call_args[0][0]
        assert table_ref == "proj-123.ds_economic.indicators"

    @patch("cloud_function.loading.bigquery.Client")
    def test_rows_contain_ingestion_timestamp(self, mock_client_cls, sample_records):
        """Each row sent to BigQuery includes an ingestion_timestamp field."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []

        load_to_bigquery(
            records=sample_records,
            project_id="my-project",
            dataset_id="my_dataset",
            table_id="my_table",
        )

        call_args = mock_client.insert_rows_json.call_args
        rows = call_args[0][1]
        assert len(rows) == 2
        for row in rows:
            assert "ingestion_timestamp" in row
            # Verify it looks like an ISO timestamp
            assert "T" in row["ingestion_timestamp"]

    @patch("cloud_function.loading.bigquery.Client")
    def test_rows_contain_correct_record_fields(self, mock_client_cls, sample_records):
        """Rows sent to BigQuery contain all expected fields from the record."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []

        load_to_bigquery(
            records=sample_records,
            project_id="my-project",
            dataset_id="my_dataset",
            table_id="my_table",
        )

        call_args = mock_client.insert_rows_json.call_args
        rows = call_args[0][1]
        first_row = rows[0]

        assert first_row["country"] == "Argentina"
        assert first_row["country_code"] == "AR"
        assert first_row["indicator"] == "NY.GDP.MKTP.CD"
        assert first_row["indicator_name"] == "GDP (current US$)"
        assert first_row["year"] == 2023
        assert first_row["value"] == 641131.0
        assert first_row["decimal"] == 0

    @patch("cloud_function.loading.bigquery.Client")
    def test_handles_null_value_field(self, mock_client_cls, single_record):
        """Records with value=None are inserted correctly."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []

        result = load_to_bigquery(
            records=single_record,
            project_id="my-project",
            dataset_id="my_dataset",
            table_id="my_table",
        )

        assert result == 1
        call_args = mock_client.insert_rows_json.call_args
        rows = call_args[0][1]
        assert rows[0]["value"] is None


class TestLoadToBigQueryEmptyInput:
    """Tests for empty input handling."""

    @patch("cloud_function.loading.bigquery.Client")
    def test_empty_list_returns_zero(self, mock_client_cls):
        """An empty record list returns 0 without calling BigQuery."""
        result = load_to_bigquery(
            records=[],
            project_id="my-project",
            dataset_id="my_dataset",
            table_id="my_table",
        )

        assert result == 0
        mock_client_cls.assert_not_called()


class TestLoadToBigQueryErrors:
    """Tests for BigQuery insertion error handling."""

    @patch("cloud_function.loading.bigquery.Client")
    def test_raises_runtime_error_on_insertion_failure(
        self, mock_client_cls, sample_records
    ):
        """A RuntimeError is raised when BigQuery returns insertion errors."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = [
            {"index": 0, "errors": [{"reason": "invalid", "message": "bad row"}]}
        ]

        with pytest.raises(RuntimeError, match="BigQuery insertion failed"):
            load_to_bigquery(
                records=sample_records,
                project_id="my-project",
                dataset_id="my_dataset",
                table_id="my_table",
            )

    @patch("cloud_function.loading.bigquery.Client")
    def test_error_message_contains_bigquery_errors(
        self, mock_client_cls, sample_records
    ):
        """The RuntimeError message includes the BigQuery error details."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        error_details = [
            {"index": 0, "errors": [{"reason": "stopped", "message": "quota exceeded"}]}
        ]
        mock_client.insert_rows_json.return_value = error_details

        with pytest.raises(RuntimeError) as exc_info:
            load_to_bigquery(
                records=sample_records,
                project_id="my-project",
                dataset_id="my_dataset",
                table_id="my_table",
            )

        assert "quota exceeded" in str(exc_info.value)


class TestLoadToBigQueryLogging:
    """Tests for logging behavior."""

    @patch("cloud_function.loading.bigquery.Client")
    def test_logs_success_with_count_and_timestamp(
        self, mock_client_cls, sample_records, caplog
    ):
        """Successful insertion logs the record count and timestamp."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = []

        import logging

        with caplog.at_level(logging.INFO, logger="cloud_function.loading"):
            load_to_bigquery(
                records=sample_records,
                project_id="my-project",
                dataset_id="my_dataset",
                table_id="my_table",
            )

        assert any("2 records" in msg for msg in caplog.messages)
        assert any("my-project.my_dataset.my_table" in msg for msg in caplog.messages)

    @patch("cloud_function.loading.bigquery.Client")
    def test_logs_error_on_insertion_failure(
        self, mock_client_cls, sample_records, caplog
    ):
        """Failed insertion logs the error before raising."""
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.insert_rows_json.return_value = [
            {"index": 0, "errors": [{"reason": "invalid", "message": "schema mismatch"}]}
        ]

        import logging

        with caplog.at_level(logging.ERROR, logger="cloud_function.loading"):
            with pytest.raises(RuntimeError):
                load_to_bigquery(
                    records=sample_records,
                    project_id="my-project",
                    dataset_id="my_dataset",
                    table_id="my_table",
                )

        assert any("BigQuery insertion failed" in msg for msg in caplog.messages)

    @patch("cloud_function.loading.bigquery.Client")
    def test_logs_info_for_empty_records(self, mock_client_cls, caplog):
        """Empty input logs an informational message."""
        import logging

        with caplog.at_level(logging.INFO, logger="cloud_function.loading"):
            load_to_bigquery(
                records=[],
                project_id="my-project",
                dataset_id="my_dataset",
                table_id="my_table",
            )

        assert any("No records" in msg for msg in caplog.messages)
