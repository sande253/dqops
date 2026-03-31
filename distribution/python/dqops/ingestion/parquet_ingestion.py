"""
Parquet ingestion for DQOps.
Ingest data quality check results from Parquet files.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import httpx

from . import BaseIngestion, IngestionResult

try:
    import pyarrow.parquet as pq
    import pandas as pd
    PARQUET_AVAILABLE = True
except ImportError:
    PARQUET_AVAILABLE = False


class ParquetIngestion(BaseIngestion):
    """
    Parquet file ingestion for DQOps check results.

    Requires: pyarrow and pandas
    Install with: pip install pyarrow pandas
    """

    def __init__(self, base_url: str, api_key: Optional[str] = None):
        """Initialize Parquet ingestion."""
        if not PARQUET_AVAILABLE:
            raise ImportError(
                "Parquet ingestion requires pyarrow and pandas. "
                "Install with: pip install pyarrow pandas"
            )
        super().__init__(base_url, api_key)

    def ingest(self, source: str, **kwargs) -> IngestionResult:
        """
        Ingest check results from Parquet file.

        Args:
            source: Path to Parquet file
            **kwargs: Additional parameters (batch_size, columns, filters, etc.)

        Returns:
            IngestionResult with ingestion statistics
        """
        source_path = Path(source)

        if not source_path.exists():
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[f"File not found: {source}"]
            )

        try:
            # Read Parquet file
            df = self._read_parquet(source_path, **kwargs)

            # Convert to records
            records = df.to_dict('records')

            # Validate records
            if not self.validate(records):
                return IngestionResult(
                    success=False,
                    records_failed=len(records),
                    errors=["Validation failed"]
                )

            # Batch process records
            return self._batch_process(records, batch_size=kwargs.get('batch_size', 100))

        except Exception as e:
            self.logger.error(f"Error ingesting Parquet: {e}")
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[str(e)]
            )

    def _read_parquet(self, path: Path, **kwargs) -> pd.DataFrame:
        """
        Read and parse Parquet file.

        Args:
            path: Path to Parquet file
            **kwargs: Additional read options (columns, filters, etc.)

        Returns:
            DataFrame with records
        """
        # Read Parquet file
        columns = kwargs.get('columns')
        filters = kwargs.get('filters')

        df = pd.read_parquet(path, columns=columns, filters=filters)

        # Rename columns if needed
        column_mapping = kwargs.get('column_mapping', {})
        if column_mapping:
            df = df.rename(columns=column_mapping)

        # Handle null values
        df = df.fillna({
            'column': None,
            'message': None,
            'actual_value': None,
            'expected_value': None
        })

        return df

    def validate(self, data: List[Dict[str, Any]]) -> bool:
        """
        Validate Parquet data before ingestion.

        Args:
            data: List of records to validate

        Returns:
            True if all records are valid
        """
        if not data:
            self.logger.warning("No data to validate")
            return False

        required_fields = ["connection", "schema", "table", "check_name", "severity"]

        for i, record in enumerate(data):
            # Check required fields
            for field in required_fields:
                if field not in record or record[field] is None or record[field] == "":
                    self.logger.error(f"Record {i}: Missing required field '{field}'")
                    return False

            # Validate severity
            valid_severities = ["valid", "warning", "error", "fatal", "execution_error"]
            severity = str(record["severity"]).lower()
            if severity not in valid_severities:
                self.logger.error(
                    f"Record {i}: Invalid severity '{severity}'. "
                    f"Must be one of: {', '.join(valid_severities)}"
                )
                return False

        return True

    def _send_batch(self, batch: List[Dict[str, Any]]) -> bool:
        """
        Send batch of records to DQOps API.

        Args:
            batch: Batch of records

        Returns:
            True if successful
        """
        try:
            url = f"{self.base_url}/api/v1/results/ingest"
            headers = self._prepare_headers()

            # Convert NaN to None for JSON serialization
            clean_batch = []
            for record in batch:
                clean_record = {}
                for key, value in record.items():
                    if pd.isna(value):
                        clean_record[key] = None
                    else:
                        clean_record[key] = value
                clean_batch.append(clean_record)

            response = httpx.post(
                url,
                json={"results": clean_batch},
                headers=headers,
                timeout=30.0
            )

            if response.status_code == 200:
                return True
            else:
                self.logger.error(
                    f"API returned status {response.status_code}: {response.text}"
                )
                return False

        except Exception as e:
            self.logger.error(f"Error sending batch: {e}")
            return False

    def ingest_from_dataframe(self, df: pd.DataFrame, **kwargs) -> IngestionResult:
        """
        Ingest check results from pandas DataFrame.

        Args:
            df: DataFrame with check results
            **kwargs: Additional parameters (batch_size, etc.)

        Returns:
            IngestionResult with ingestion statistics
        """
        try:
            # Convert to records
            records = df.to_dict('records')

            # Validate and process
            if not self.validate(records):
                return IngestionResult(
                    success=False,
                    records_failed=len(records),
                    errors=["Validation failed"]
                )

            return self._batch_process(records, batch_size=kwargs.get('batch_size', 100))

        except Exception as e:
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[str(e)]
            )

