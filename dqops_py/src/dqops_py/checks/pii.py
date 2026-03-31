"""
PII Detection Checks — Python implementation of Java pii/* checks.

Detects Personally Identifiable Information (PII) in text columns using
pattern matching for common PII types.
"""
from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


class PIIType(str, Enum):
    """Types of PII that can be detected."""
    EMAIL = "email"
    PHONE_US = "phone_us"
    PHONE_INTL = "phone_international"
    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    IP_ADDRESS = "ip_address"
    DATE_OF_BIRTH = "date_of_birth"
    PASSPORT = "passport"
    DRIVERS_LICENSE = "drivers_license"
    BANK_ACCOUNT = "bank_account"
    IBAN = "iban"
    NATIONAL_ID = "national_id"


# PII detection patterns
PII_PATTERNS: Dict[PIIType, re.Pattern] = {
    PIIType.EMAIL: re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        re.IGNORECASE
    ),
    PIIType.PHONE_US: re.compile(
        r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    ),
    PIIType.PHONE_INTL: re.compile(
        r'\b\+?\d{1,3}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,9}\b'
    ),
    PIIType.SSN: re.compile(
        r'\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b'
    ),
    PIIType.CREDIT_CARD: re.compile(
        r'\b(?:4[0-9]{12}(?:[0-9]{3})?|'  # Visa
        r'5[1-5][0-9]{14}|'  # MasterCard
        r'3[47][0-9]{13}|'  # AmEx
        r'3(?:0[0-5]|[68][0-9])[0-9]{11}|'  # Diners Club
        r'6(?:011|5[0-9]{2})[0-9]{12}|'  # Discover
        r'(?:2131|1800|35\d{3})\d{11})\b'  # JCB
    ),
    PIIType.IP_ADDRESS: re.compile(
        r'\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}'
        r'(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b'
    ),
    PIIType.DATE_OF_BIRTH: re.compile(
        r'\b(?:0?[1-9]|1[0-2])[/\-.](?:0?[1-9]|[12][0-9]|3[01])[/\-.]'
        r'(?:19|20)\d{2}\b'
    ),
    PIIType.IBAN: re.compile(
        r'\b[A-Z]{2}\d{2}[A-Z0-9]{4,30}\b',
        re.IGNORECASE
    ),
}


@dataclass
class PIIDetectionResult:
    """Result of a PII detection check."""
    check_name: str
    passed: bool
    severity: str
    pii_types_found: List[str]
    total_rows_scanned: int
    rows_with_pii: int
    pii_percent: float
    samples: List[Dict[str, Any]]  # Sample rows with PII (redacted)
    message: str
    metrics: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "severity": self.severity,
            "pii_types_found": self.pii_types_found,
            "total_rows_scanned": self.total_rows_scanned,
            "rows_with_pii": self.rows_with_pii,
            "pii_percent": self.pii_percent,
            "samples": self.samples,
            "message": self.message,
            "metrics": self.metrics,
        }


class PIIDetectionService:
    """
    PII detection service for text columns.

    Mirrors Java pii check categories:
    - contains_email_percent
    - contains_usa_phone_percent
    - contains_usa_zipcode_percent
    - contains_ip4_percent
    - contains_ip6_percent
    """

    def __init__(self, sample_size: int = 1000, max_pii_percent: float = 0.0):
        """
        Parameters
        ----------
        sample_size : int
            Number of rows to sample for PII detection
        max_pii_percent : float
            Maximum allowed percentage of rows containing PII (0 = no PII allowed)
        """
        self.sample_size = sample_size
        self.max_pii_percent = max_pii_percent

    def detect_email(
        self,
        values: List[str],
    ) -> PIIDetectionResult:
        """
        Detect email addresses in column values.
        Mirrors Java ContainsEmailPercentCheckSpec.
        """
        return self._detect_pii_type(
            values=values,
            pii_type=PIIType.EMAIL,
            check_name="pii.contains_email_percent",
        )

    def detect_phone(
        self,
        values: List[str],
        international: bool = False,
    ) -> PIIDetectionResult:
        """
        Detect phone numbers in column values.
        Mirrors Java ContainsUsaPhonePercentCheckSpec.
        """
        pii_type = PIIType.PHONE_INTL if international else PIIType.PHONE_US
        return self._detect_pii_type(
            values=values,
            pii_type=pii_type,
            check_name="pii.contains_phone_percent",
        )

    def detect_ssn(
        self,
        values: List[str],
    ) -> PIIDetectionResult:
        """
        Detect Social Security Numbers in column values.
        """
        return self._detect_pii_type(
            values=values,
            pii_type=PIIType.SSN,
            check_name="pii.contains_ssn_percent",
        )

    def detect_credit_card(
        self,
        values: List[str],
    ) -> PIIDetectionResult:
        """
        Detect credit card numbers in column values.
        """
        return self._detect_pii_type(
            values=values,
            pii_type=PIIType.CREDIT_CARD,
            check_name="pii.contains_credit_card_percent",
        )

    def detect_ip_address(
        self,
        values: List[str],
    ) -> PIIDetectionResult:
        """
        Detect IP addresses in column values.
        Mirrors Java ContainsIp4PercentCheckSpec.
        """
        return self._detect_pii_type(
            values=values,
            pii_type=PIIType.IP_ADDRESS,
            check_name="pii.contains_ip_percent",
        )

    def detect_all_pii(
        self,
        values: List[str],
        pii_types: Optional[List[PIIType]] = None,
    ) -> PIIDetectionResult:
        """
        Detect all types of PII in column values.

        Parameters
        ----------
        values : List[str]
            Column values to scan
        pii_types : List[PIIType], optional
            Specific PII types to check. If None, checks all types.
        """
        if pii_types is None:
            pii_types = list(PIIType)

        total_rows = len(values)
        rows_with_pii = 0
        pii_types_found: Set[str] = set()
        samples: List[Dict[str, Any]] = []

        for i, value in enumerate(values[:self.sample_size]):
            if value is None:
                continue

            str_value = str(value)
            found_in_row: List[str] = []

            for pii_type in pii_types:
                pattern = PII_PATTERNS.get(pii_type)
                if pattern and pattern.search(str_value):
                    found_in_row.append(pii_type.value)
                    pii_types_found.add(pii_type.value)

            if found_in_row:
                rows_with_pii += 1
                if len(samples) < 5:  # Keep max 5 samples
                    samples.append({
                        "row_index": i,
                        "pii_types": found_in_row,
                        "value_redacted": self._redact_value(str_value),
                    })

        pii_percent = (rows_with_pii / total_rows * 100) if total_rows > 0 else 0.0
        passed = pii_percent <= self.max_pii_percent

        if pii_percent > 10:
            severity = "error"
        elif pii_percent > 0:
            severity = "warning"
        else:
            severity = "valid"

        return PIIDetectionResult(
            check_name="pii.contains_pii_percent",
            passed=passed,
            severity=severity,
            pii_types_found=list(pii_types_found),
            total_rows_scanned=min(total_rows, self.sample_size),
            rows_with_pii=rows_with_pii,
            pii_percent=pii_percent,
            samples=samples,
            message=f"Found {len(pii_types_found)} PII types in {pii_percent:.2f}% of rows",
            metrics={
                "total_rows": total_rows,
                "sample_size": self.sample_size,
                "rows_with_pii": rows_with_pii,
                "pii_percent": pii_percent,
                "pii_types_count": len(pii_types_found),
            },
        )

    def _detect_pii_type(
        self,
        values: List[str],
        pii_type: PIIType,
        check_name: str,
    ) -> PIIDetectionResult:
        """Detect a specific PII type in values."""
        pattern = PII_PATTERNS.get(pii_type)
        if not pattern:
            return PIIDetectionResult(
                check_name=check_name,
                passed=True,
                severity="valid",
                pii_types_found=[],
                total_rows_scanned=len(values),
                rows_with_pii=0,
                pii_percent=0.0,
                samples=[],
                message=f"No pattern defined for {pii_type.value}",
                metrics={},
            )

        total_rows = len(values)
        rows_with_pii = 0
        samples: List[Dict[str, Any]] = []

        for i, value in enumerate(values[:self.sample_size]):
            if value is None:
                continue

            str_value = str(value)
            if pattern.search(str_value):
                rows_with_pii += 1
                if len(samples) < 5:
                    samples.append({
                        "row_index": i,
                        "pii_type": pii_type.value,
                        "value_redacted": self._redact_value(str_value),
                    })

        pii_percent = (rows_with_pii / total_rows * 100) if total_rows > 0 else 0.0
        passed = pii_percent <= self.max_pii_percent

        if pii_percent > 10:
            severity = "error"
        elif pii_percent > 0:
            severity = "warning"
        else:
            severity = "valid"

        return PIIDetectionResult(
            check_name=check_name,
            passed=passed,
            severity=severity,
            pii_types_found=[pii_type.value] if rows_with_pii > 0 else [],
            total_rows_scanned=min(total_rows, self.sample_size),
            rows_with_pii=rows_with_pii,
            pii_percent=pii_percent,
            samples=samples,
            message=f"Found {pii_type.value} in {pii_percent:.2f}% of rows",
            metrics={
                "pii_type": pii_type.value,
                "rows_with_pii": rows_with_pii,
                "pii_percent": pii_percent,
            },
        )

    @staticmethod
    def _redact_value(value: str, visible_chars: int = 4) -> str:
        """Redact sensitive value, keeping only first few characters."""
        if len(value) <= visible_chars:
            return "*" * len(value)
        return value[:visible_chars] + "*" * (len(value) - visible_chars)


# Convenience function for checks_engine integration
def run_pii_check(
    check_type: str,
    values: List[str],
    **kwargs,
) -> PIIDetectionResult:
    """
    Run a PII detection check.

    Parameters
    ----------
    check_type : str
        One of: email, phone, ssn, credit_card, ip_address, all
    values : List[str]
        Column values to scan
    """
    service = PIIDetectionService(
        sample_size=kwargs.get("sample_size", 1000),
        max_pii_percent=kwargs.get("max_pii_percent", 0.0),
    )

    if check_type == "email":
        return service.detect_email(values)
    elif check_type == "phone":
        return service.detect_phone(values, kwargs.get("international", False))
    elif check_type == "ssn":
        return service.detect_ssn(values)
    elif check_type == "credit_card":
        return service.detect_credit_card(values)
    elif check_type == "ip_address":
        return service.detect_ip_address(values)
    elif check_type == "all":
        return service.detect_all_pii(values)
    else:
        raise ValueError(f"Unknown PII check type: {check_type}")

