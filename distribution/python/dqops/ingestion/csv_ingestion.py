"""
CSV ingestion for DQOps.
Ingest data quality check results from CSV files.
"""

import csv
from typing import List, Dict, Any, Optional
from pathlib import Path
import httpx

from . import BaseIngestion, IngestionResult


class CSVIngestion(BaseIngestion):
    """
    CSV file ingestion for DQOps check results.

    Expected CSV format:
    connection,schema,table,column,check_name,severity,executed_at,actual_value,expected_value,message
    """

    def ingest(self, source: str, delimiter: str = ',',
               skip_header: bool = True, **kwargs) -> IngestionResult:
        """
        Ingest check results from CSV file.

        Args:
            source: Path to CSV file
            delimiter: CSV delimiter (default: ',')
            skip_header: Skip first row as header (default: True)
            **kwargs: Additional parameters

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
            # Read CSV file
            records = self._read_csv(source_path, delimiter, skip_header)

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
            self.logger.error(f"Error ingesting CSV: {e}")
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[str(e)]
            )

    def _read_csv(self, path: Path, delimiter: str,
                  skip_header: bool) -> List[Dict[str, Any]]:
        """Read and parse CSV file."""
        records = []

        with open(path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=delimiter)

            if skip_header and reader.fieldnames:
                # DictReader automatically handles headers
                pass

            for row in reader:
                # Convert row to proper types
                record = self._parse_row(row)
                if record:
                    records.append(record)

        return records

    def _parse_row(self, row: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Parse and convert CSV row to proper types."""
        try:
            record = {
                "connection": row.get("connection", "").strip(),
                "schema": row.get("schema", "").strip(),
                "table": row.get("table", "").strip(),
                "column": row.get("column", "").strip() or None,
                "check_name": row.get("check_name", "").strip(),
                "severity": row.get("severity", "").strip().lower(),
                "executed_at": row.get("executed_at", "").strip(),
                "message": row.get("message", "").strip() or None
            }

            # Parse numeric values — always set key, use None for empty/unparseable
            actual_raw = row.get("actual_value", "").strip()
            if actual_raw:
                try:
                    record["actual_value"] = float(actual_raw)
                except ValueError:
                    record["actual_value"] = None
            else:
                record["actual_value"] = None

            expected_raw = row.get("expected_value", "").strip()
            if expected_raw:
                try:
                    record["expected_value"] = float(expected_raw)
                except ValueError:
                    record["expected_value"] = None
            else:
                record["expected_value"] = None

            return record
        except Exception as e:
            self.logger.warning(f"Error parsing row: {e}")
            return None

    def validate(self, data: List[Dict[str, Any]]) -> bool:
        """
        Validate CSV data before ingestion.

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
                if not record.get(field):
                    self.logger.error(f"Record {i}: Missing required field '{field}'")
                    return False

            # Validate severity
            valid_severities = ["valid", "warning", "error", "fatal", "execution_error"]
            if record["severity"] not in valid_severities:
                self.logger.error(
                    f"Record {i}: Invalid severity '{record['severity']}'. "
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

            response = httpx.post(
                url,
                json={"results": batch},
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

