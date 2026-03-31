"""
Base ingestion module for DQOps.
Provides interfaces for ingesting data quality check results into DQOps.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


class IngestionResult:
    """Result of an ingestion operation."""

    def __init__(self, success: bool, records_processed: int = 0,
                 records_failed: int = 0, errors: Optional[List[str]] = None):
        self.success = success
        self.records_processed = records_processed
        self.records_failed = records_failed
        self.errors = errors or []
        self.timestamp = datetime.now(timezone.utc)

    def __repr__(self):
        return (f"IngestionResult(success={self.success}, "
                f"processed={self.records_processed}, "
                f"failed={self.records_failed})")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "records_processed": self.records_processed,
            "records_failed": self.records_failed,
            "errors": self.errors,
            "timestamp": self.timestamp.isoformat()
        }


class BaseIngestion(ABC):
    """
    Base class for data ingestion into DQOps.

    Subclasses should implement specific ingestion methods for different
    data sources (CSV, Parquet, JSON, databases, etc.)
    """

    def __init__(self, base_url: str, api_key: Optional[str] = None):
        """
        Initialize ingestion handler.

        Args:
            base_url: DQOps server base URL
            api_key: Optional API key for authentication
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def ingest(self, source: str, **kwargs) -> IngestionResult:
        """
        Ingest data from source into DQOps.

        Args:
            source: Path or identifier of data source
            **kwargs: Additional parameters specific to ingestion type

        Returns:
            IngestionResult with ingestion statistics
        """
        pass

    @abstractmethod
    def validate(self, data: List[Dict[str, Any]]) -> bool:
        """
        Validate data before ingestion.

        Args:
            data: List of records to validate

        Returns:
            True if data is valid, False otherwise
        """
        pass

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare HTTP headers for API calls."""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _batch_process(self, records: List[Dict[str, Any]],
                       batch_size: int = 100) -> IngestionResult:
        """
        Process records in batches.

        Args:
            records: Records to process
            batch_size: Number of records per batch

        Returns:
            IngestionResult with statistics
        """
        total = len(records)
        processed = 0
        failed = 0
        errors = []

        for i in range(0, total, batch_size):
            batch = records[i:i + batch_size]
            try:
                if self._send_batch(batch):
                    processed += len(batch)
                else:
                    failed += len(batch)
                    errors.append(f"Batch {i//batch_size + 1} failed")
            except Exception as e:
                failed += len(batch)
                errors.append(f"Batch {i//batch_size + 1}: {str(e)}")
                self.logger.error(f"Error processing batch: {e}")

        return IngestionResult(
            success=(failed == 0),
            records_processed=processed,
            records_failed=failed,
            errors=errors
        )

    @abstractmethod
    def _send_batch(self, batch: List[Dict[str, Any]]) -> bool:
        """
        Send a batch of records to DQOps.

        Args:
            batch: Batch of records to send

        Returns:
            True if successful, False otherwise
        """
        pass

    def get_schema(self) -> Dict[str, Any]:
        """
        Get expected data schema for ingestion.

        Returns:
            Dictionary describing expected schema
        """
        return {
            "connection": {"type": "string", "required": True},
            "schema": {"type": "string", "required": True},
            "table": {"type": "string", "required": True},
            "column": {"type": "string", "required": False},
            "check_name": {"type": "string", "required": True},
            "severity": {"type": "string", "required": True},
            "executed_at": {"type": "datetime", "required": True},
            "actual_value": {"type": "number", "required": False},
            "expected_value": {"type": "number", "required": False},
            "message": {"type": "string", "required": False}
        }

