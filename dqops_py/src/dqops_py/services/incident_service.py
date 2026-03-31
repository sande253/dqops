"""
Incident management service — Python equivalent of Java IncidentsController.
Handles mute, acknowledge, close, and policy-driven incident grouping.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from sqlmodel import select

from ..db import get_session
from ..models.persist import Incident, NotificationPolicy

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Incident Grouping Configuration — mirrors Java IncidentGroupingLevel
# ─────────────────────────────────────────────────────────────────────────────

class IncidentGroupingLevel(str, Enum):
    """
    Mirrors Java IncidentGroupingLevel.
    Defines how incidents are grouped when multiple checks fail.
    """
    NONE = "none"                # Each check failure is its own incident
    TABLE = "table"              # Group by table
    TABLE_DIMENSION = "table_dimension"  # Group by table + data grouping dimension
    CHECK_CATEGORY = "check_category"    # Group by check category (e.g., all nulls checks)
    CHECK_TYPE = "check_type"    # Group by specific check type
    CHECK_NAME = "check_name"    # Group by check name (most granular)


@dataclass
class EffectiveIncidentGroupingConfiguration:
    """
    Mirrors Java EffectiveIncidentGroupingConfiguration.
    Resolved incident grouping config for a connection/table.
    """
    grouping_level: IncidentGroupingLevel = IncidentGroupingLevel.TABLE
    minimum_severity: str = "warning"
    create_incidents_for_data_groups: bool = True
    max_incident_length_days: int = 60
    mute_for_days: int = 60

    def to_dict(self) -> dict:
        return {
            "grouping_level": self.grouping_level.value,
            "minimum_severity": self.minimum_severity,
            "create_incidents_for_data_groups": self.create_incidents_for_data_groups,
            "max_incident_length_days": self.max_incident_length_days,
            "mute_for_days": self.mute_for_days,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Filter/Parameter Classes — mirrors Java Incident*Parameters
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class IncidentStatusChangeParameters:
    """
    Mirrors Java IncidentStatusChangeParameters.
    Parameters for mute/acknowledge/close operations.
    """
    incident_id: int
    status: str  # "muted" | "acknowledged" | "closed" | "open"
    mute_hours: Optional[int] = None
    message: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "status": self.status,
            "mute_hours": self.mute_hours,
            "message": self.message,
        }


@dataclass
class IncidentIssueUrlChangeParameters:
    """
    Mirrors Java IncidentIssueUrlChangeParameters.
    Parameters for updating incident issue tracker URL.
    """
    incident_id: int
    issue_url: Optional[str] = None
    issue_key: Optional[str] = None  # e.g., JIRA-123

    def to_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "issue_url": self.issue_url,
            "issue_key": self.issue_key,
        }


@dataclass
class TableIncidentImportBatch:
    """
    Mirrors Java TableIncidentImportBatch.
    Batch of incidents to import for a single table.
    """
    connection: str
    schema: Optional[str]
    table: str
    incidents: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "connection": self.connection,
            "schema": self.schema,
            "table": self.table,
            "incidents": self.incidents,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Notification Message Formatting — mirrors Java IncidentNotification*Formatter
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class IncidentNotificationMessageAddressPair:
    """
    Mirrors Java IncidentNotificationMessageAddressPair.
    Notification target address (email, webhook URL, Slack channel).
    """
    channel_type: str  # "slack" | "email" | "webhook" | "pagerduty" | "teams"
    address: str       # email address, webhook URL, or channel name

    def to_dict(self) -> dict:
        return {"channel_type": self.channel_type, "address": self.address}


class IncidentNotificationHtmlMessageFormatter:
    """
    Mirrors Java IncidentNotificationHtmlMessageFormatter.
    Formats incident notification messages as HTML.
    """

    @staticmethod
    def format(incident: Incident, base_url: str = "") -> str:
        """Format incident as HTML message for email notifications."""
        severity_colors = {
            "warning": "#FFA500",
            "error": "#FF4444",
            "fatal": "#CC0000",
            "execution_error": "#880088",
        }
        color = severity_colors.get(incident.severity, "#333333")

        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px;">
            <h2 style="color: {color};">DQOps Incident Alert</h2>
            <table style="border-collapse: collapse; width: 100%;">
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Severity</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd; color: {color};"><strong>{incident.severity.upper()}</strong></td></tr>
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Connection</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd;">{incident.connection}</td></tr>
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Table</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd;">{incident.schema or ''}.{incident.table}</td></tr>
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Check</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd;">{incident.check_name}</td></tr>
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Message</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd;">{incident.last_message or 'N/A'}</td></tr>
                <tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>Opened At</strong></td>
                    <td style="padding: 8px; border: 1px solid #ddd;">{incident.opened_at.isoformat()}Z</td></tr>
            </table>
            <p style="margin-top: 16px;">
                <a href="{base_url}/incidents/{incident.id}" style="color: #0066cc;">View Incident Details</a>
            </p>
        </div>
        """
        return html.strip()


class IncidentNotificationMessageMarkdownFormatter:
    """
    Mirrors Java IncidentNotificationMessageMarkdownFormatter.
    Formats incident notification messages as Markdown (for Slack, Teams, etc.).
    """

    @staticmethod
    def format(incident: Incident, base_url: str = "") -> str:
        """Format incident as Markdown message for Slack/Teams."""
        severity_emoji = {
            "warning": ":warning:",
            "error": ":x:",
            "fatal": ":skull:",
            "execution_error": ":bug:",
        }
        emoji = severity_emoji.get(incident.severity, ":information_source:")

        md = f"""
{emoji} **DQOps Incident Alert** - {incident.severity.upper()}

| Field | Value |
|-------|-------|
| **Connection** | `{incident.connection}` |
| **Table** | `{incident.schema or ''}.{incident.table}` |
| **Check** | `{incident.check_name}` |
| **Message** | {incident.last_message or 'N/A'} |
| **Opened At** | {incident.opened_at.isoformat()}Z |

[View Incident Details]({base_url}/incidents/{incident.id})
        """
        return md.strip()

    @staticmethod
    def format_slack_blocks(incident: Incident, base_url: str = "") -> List[dict]:
        """Format incident as Slack Block Kit structure."""
        severity_emoji = {
            "warning": ":warning:",
            "error": ":x:",
            "fatal": ":skull:",
            "execution_error": ":bug:",
        }
        emoji = severity_emoji.get(incident.severity, ":information_source:")

        return [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"{emoji} DQOps Incident - {incident.severity.upper()}"}
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Connection:*\n`{incident.connection}`"},
                    {"type": "mrkdwn", "text": f"*Table:*\n`{incident.schema or ''}.{incident.table}`"},
                    {"type": "mrkdwn", "text": f"*Check:*\n`{incident.check_name}`"},
                    {"type": "mrkdwn", "text": f"*Opened:*\n{incident.opened_at.strftime('%Y-%m-%d %H:%M')} UTC"},
                ]
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Message:* {incident.last_message or 'N/A'}"}
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "View Details"},
                        "url": f"{base_url}/incidents/{incident.id}"
                    }
                ]
            }
        ]


# ─────────────────────────────────────────────────────────────────────────────
# Incident Service
# ─────────────────────────────────────────────────────────────────────────────

class IncidentService:
    """
    Mirrors Java IncidentsController + IncidentsDataService.
    Handles full incident lifecycle: list, get, mute, acknowledge, close, import.
    """

    def list_incidents(
        self,
        connection: Optional[str] = None,
        schema: Optional[str] = None,
        table: Optional[str] = None,
        open_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        with get_session() as s:
            stmt = select(Incident)
            if connection:
                stmt = stmt.where(Incident.connection == connection)
            if schema:
                stmt = stmt.where(Incident.schema == schema)
            if table:
                stmt = stmt.where(Incident.table == table)
            if open_only:
                stmt = stmt.where(Incident.open.is_(True))
            stmt = stmt.order_by(Incident.opened_at.desc()).offset(offset).limit(limit)
            rows = s.exec(stmt).all()
            return {"total": len(rows), "items": [self._to_dict(i) for i in rows]}

    def get_incident(self, incident_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            return self._to_dict(inc) if inc else None

    def acknowledge(self, incident_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            inc.acknowledged = True
            s.add(inc)
            s.commit()
            s.refresh(inc)
            logger.info("Incident %s acknowledged", incident_id)
            return self._to_dict(inc)

    def mute(self, incident_id: int, hours: int = 24) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            inc.muted_until = datetime.now(timezone.utc) + timedelta(hours=hours)
            s.add(inc)
            s.commit()
            s.refresh(inc)
            logger.info("Incident %s muted for %sh", incident_id, hours)
            return self._to_dict(inc)

    def close(self, incident_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            inc.open = False
            inc.closed_at = datetime.now(timezone.utc)
            s.add(inc)
            s.commit()
            s.refresh(inc)
            logger.info("Incident %s closed", incident_id)
            return self._to_dict(inc)

    def close_all(self, connection: str, table: Optional[str] = None) -> int:
        with get_session() as s:
            stmt = select(Incident).where(
                Incident.connection == connection,
                Incident.open.is_(True),
            )
            if table:
                stmt = stmt.where(Incident.table == table)
            rows = s.exec(stmt).all()
            now = datetime.now(timezone.utc)
            for inc in rows:
                inc.open = False
                inc.closed_at = now
                s.add(inc)
            s.commit()
            return len(rows)

    def change_status(self, params: IncidentStatusChangeParameters) -> Optional[Dict[str, Any]]:
        """
        Change incident status using parameters object.
        Mirrors Java IncidentStatusChangeParameters usage.
        """
        if params.status == "muted":
            return self.mute(params.incident_id, params.mute_hours or 24)
        elif params.status == "acknowledged":
            return self.acknowledge(params.incident_id)
        elif params.status == "closed":
            return self.close(params.incident_id)
        elif params.status == "open":
            return self.reopen(params.incident_id)
        return None

    def reopen(self, incident_id: int) -> Optional[Dict[str, Any]]:
        """Reopen a closed incident."""
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            inc.open = True
            inc.closed_at = None
            s.add(inc)
            s.commit()
            s.refresh(inc)
            logger.info("Incident %s reopened", incident_id)
            return self._to_dict(inc)

    def update_issue_url(self, params: IncidentIssueUrlChangeParameters) -> Optional[Dict[str, Any]]:
        """
        Update incident's issue tracker URL.
        Mirrors Java IncidentIssueUrlChangeParameters.
        """
        with get_session() as s:
            inc = s.get(Incident, params.incident_id)
            if not inc:
                return None
            # Store issue URL in last_message or add dedicated field
            if params.issue_url:
                inc.last_message = f"[Issue: {params.issue_key or 'link'}]({params.issue_url}) - {inc.last_message or ''}"
            s.add(inc)
            s.commit()
            s.refresh(inc)
            return self._to_dict(inc)

    def import_batch(self, batch: TableIncidentImportBatch) -> List[Incident]:
        """
        Import a batch of incidents for a table.
        Mirrors Java TableIncidentImportBatch processing.
        """
        imported = []
        for inc_data in batch.incidents:
            inc = self.open_or_update(
                connection=batch.connection,
                schema=batch.schema,
                table=batch.table,
                check_name=inc_data.get("check_name", "unknown"),
                severity=inc_data.get("severity", "error"),
                message=inc_data.get("message"),
            )
            imported.append(inc)
        return imported

    def get_counts_by_severity(
        self, connection: Optional[str] = None, open_only: bool = True
    ) -> Dict[str, int]:
        """
        Get incident counts grouped by severity.
        Mirrors Java IncidentSeverityLevelCountsModel.
        """
        with get_session() as s:
            stmt = select(Incident)
            if connection:
                stmt = stmt.where(Incident.connection == connection)
            if open_only:
                stmt = stmt.where(Incident.open.is_(True))
            rows = s.exec(stmt).all()

        counts: Dict[str, int] = {}
        for inc in rows:
            counts[inc.severity] = counts.get(inc.severity, 0) + 1
        return counts

    def get_counts_by_connection(self, open_only: bool = True) -> Dict[str, int]:
        """
        Get incident counts grouped by connection.
        Mirrors Java IncidentsPerConnectionModel.
        """
        with get_session() as s:
            stmt = select(Incident)
            if open_only:
                stmt = stmt.where(Incident.open.is_(True))
            rows = s.exec(stmt).all()

        counts: Dict[str, int] = {}
        for inc in rows:
            counts[inc.connection] = counts.get(inc.connection, 0) + 1
        return counts

    def get_top_incidents(
        self, limit: int = 10, open_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Get top incidents by severity and recency.
        Mirrors Java TopIncidentsModel.
        """
        SEV_ORDER = {"fatal": 4, "error": 3, "warning": 2, "execution_error": 1}
        with get_session() as s:
            stmt = select(Incident)
            if open_only:
                stmt = stmt.where(Incident.open.is_(True))
            rows = s.exec(stmt).all()

        # Sort by severity (desc) then opened_at (desc)
        sorted_rows = sorted(
            rows,
            key=lambda i: (SEV_ORDER.get(i.severity, 0), i.opened_at),
            reverse=True,
        )
        return [self._to_dict(i) for i in sorted_rows[:limit]]

    def get_effective_grouping(
        self, connection: str, table: Optional[str] = None
    ) -> EffectiveIncidentGroupingConfiguration:
        """
        Get effective incident grouping configuration for a connection/table.
        Mirrors Java EffectiveIncidentGroupingConfiguration.
        """
        # In a full implementation, this would read from YAML config
        # For now, return default configuration
        return EffectiveIncidentGroupingConfiguration()

    def open_or_update(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        check_name: str,
        severity: str,
        message: Optional[str] = None,
    ) -> Incident:
        """Open a new incident or update an existing open one."""
        with get_session() as s:
            stmt = select(Incident).where(
                Incident.connection == connection,
                Incident.table == table,
                Incident.check_name == check_name,
                Incident.open.is_(True),
            )
            existing = s.exec(stmt).first()
            if existing:
                existing.severity = severity
                existing.last_message = message
                s.add(existing)
                s.commit()
                s.refresh(existing)
                return existing
            inc = Incident(
                connection=connection,
                schema=schema,
                table=table,
                check_name=check_name,
                severity=severity,
                last_message=message,
            )
            s.add(inc)
            s.commit()
            s.refresh(inc)
            logger.info("Opened incident for %s.%s check=%s", connection, table, check_name)
            return inc

    def format_html(self, incident_id: int, base_url: str = "") -> Optional[str]:
        """Format incident as HTML for email notifications."""
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            return IncidentNotificationHtmlMessageFormatter.format(inc, base_url)

    def format_markdown(self, incident_id: int, base_url: str = "") -> Optional[str]:
        """Format incident as Markdown for Slack/Teams."""
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            return IncidentNotificationMessageMarkdownFormatter.format(inc, base_url)

    def format_slack_blocks(self, incident_id: int, base_url: str = "") -> Optional[List[dict]]:
        """Format incident as Slack Block Kit structure."""
        with get_session() as s:
            inc = s.get(Incident, incident_id)
            if not inc:
                return None
            return IncidentNotificationMessageMarkdownFormatter.format_slack_blocks(inc, base_url)

    @staticmethod
    def _to_dict(inc: Incident) -> Dict[str, Any]:
        return {
            "id": inc.id,
            "opened_at": inc.opened_at.isoformat() + "Z",
            "closed_at": inc.closed_at.isoformat() + "Z" if inc.closed_at else None,
            "connection": inc.connection,
            "schema": inc.schema,
            "table": inc.table,
            "check_name": inc.check_name,
            "severity": inc.severity,
            "open": inc.open,
            "last_message": inc.last_message,
            "acknowledged": inc.acknowledged,
            "muted_until": inc.muted_until.isoformat() + "Z" if inc.muted_until else None,
        }

