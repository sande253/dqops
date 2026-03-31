"""
JSON ingestion for DQOps.
Ingest data quality check results from JSON files.
"""

import json
from typing import List, Dict, Any
from pathlib import Path
import httpx

from . import BaseIngestion, IngestionResult


class JSONIngestion(BaseIngestion):
    """
    JSON file ingestion for DQOps check results.

    Expected JSON format:
    {
        "results": [
            {
                "connection": "...",
                "schema": "...",
                "table": "...",
                "check_name": "...",
                "severity": "...",
                ...
            }
        ]
    }
    """

    def ingest(self, source: str, **kwargs) -> IngestionResult:
        """
        Ingest check results from JSON file.

        Args:
            source: Path to JSON file
            **kwargs: Additional parameters (batch_size, etc.)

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
            # Read JSON file
            with open(source_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Extract records
            if isinstance(data, dict) and "results" in data:
                records = data["results"]
            elif isinstance(data, list):
                records = data
            else:
                return IngestionResult(
                    success=False,
                    records_failed=0,
                    errors=["Invalid JSON format. Expected 'results' array or root array"]
                )

            # Validate records
            if not self.validate(records):
                return IngestionResult(
                    success=False,
                    records_failed=len(records),
                    errors=["Validation failed"]
                )

            # Batch process records
            return self._batch_process(records, batch_size=kwargs.get('batch_size', 100))

        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON: {e}")
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[f"Invalid JSON: {str(e)}"]
            )
        except Exception as e:
            self.logger.error(f"Error ingesting JSON: {e}")
            return IngestionResult(
                success=False,
                records_failed=0,
                errors=[str(e)]
            )

    def validate(self, data: List[Dict[str, Any]]) -> bool:
        """
        Validate JSON data before ingestion.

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
            if not isinstance(record, dict):
                self.logger.error(f"Record {i}: Expected dictionary, got {type(record)}")
                return False

            # Check required fields
            for field in required_fields:
                if field not in record or not record[field]:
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

    def ingest_from_string(self, json_string: str, **kwargs) -> IngestionResult:
        """
        Ingest check results from JSON string.

        Args:
            json_string: JSON string containing results
            **kwargs: Additional parameters

        Returns:
            IngestionResult with ingestion statistics
        """
        try:
            data = json.loads(json_string)

            # Extract records
            if isinstance(data, dict) and "results" in data:
                records = data["results"]
            elif isinstance(data, list):
                records = data
            else:
                return IngestionResult(
                    success=False,
                    records_failed=0,
                    errors=["Invalid JSON format"]
                )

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

