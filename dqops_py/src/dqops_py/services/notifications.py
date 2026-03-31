from __future__ import annotations

import json
import logging
from typing import Optional, List, Dict, Any

import requests

from ..config import Config
from ..models.core import CheckResultSummary, CheckSearchFilters

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Slack
# ─────────────────────────────────────────────

def notify_slack_if_configured(
    cfg: Config,
    summary: CheckResultSummary,
    filters: CheckSearchFilters,
    schema: Optional[str],
    table: str,
) -> None:
    if not cfg.SLACK_WEBHOOK_URL:
        return
    title = f"DQOps Checks: {filters.connection}.{schema + '.' if schema else ''}{table}"
    text = (
        f"Highest severity: *{summary.highest_severity}*\n"
        f"Executed: {summary.executed_checks}, Valid: {summary.valid_results}, "
        f"Warnings: {summary.warnings}, Errors: {summary.errors}, Fatals: {summary.fatals}"
    )
    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*{title}*\n{text}"}},
    ]
    payload = {"text": title, "blocks": blocks}
    _post_json(cfg.SLACK_WEBHOOK_URL, payload, "Slack")


# ─────────────────────────────────────────────
# Microsoft Teams (Incoming Webhook)
# ─────────────────────────────────────────────

def notify_teams_if_configured(
    cfg: Config,
    summary: CheckResultSummary,
    filters: CheckSearchFilters,
    schema: Optional[str],
    table: str,
) -> None:
    webhook_url = getattr(cfg, "TEAMS_WEBHOOK_URL", None)
    if not webhook_url:
        return
    title = f"DQOps: {filters.connection}.{schema + '.' if schema else ''}{table}"
    text = (
        f"Highest severity: **{summary.highest_severity}**  \n"
        f"Executed: {summary.executed_checks} | Valid: {summary.valid_results} | "
        f"Warnings: {summary.warnings} | Errors: {summary.errors} | Fatals: {summary.fatals}"
    )
    payload = {
        "@type": "MessageCard",
        "@context": "https://schema.org/extensions",
        "summary": title,
        "themeColor": _severity_color(summary.highest_severity),
        "title": title,
        "text": text,
    }
    _post_json(webhook_url, payload, "Teams")


# ─────────────────────────────────────────────
# PagerDuty (Events API v2)
# ─────────────────────────────────────────────

def notify_pagerduty_if_configured(
    cfg: Config,
    summary: CheckResultSummary,
    filters: CheckSearchFilters,
    schema: Optional[str],
    table: str,
) -> None:
    routing_key = getattr(cfg, "PAGERDUTY_ROUTING_KEY", None)
    if not routing_key:
        return
    severity_map = {"valid": "info", "warning": "warning", "error": "error",
                    "fatal": "critical", "execution_error": "critical"}
    pd_sev = severity_map.get(summary.highest_severity, "warning")
    dedup_key = f"dqops-{filters.connection}-{schema or ''}-{table}"
    payload = {
        "routing_key": routing_key,
        "event_action": "trigger",
        "dedup_key": dedup_key,
        "payload": {
            "summary": (
                f"DQOps data quality issue on "
                f"{filters.connection}.{schema + '.' if schema else ''}{table}"
            ),
            "severity": pd_sev,
            "source": "dqops-python",
            "custom_details": {
                "highest_severity": summary.highest_severity,
                "executed_checks": summary.executed_checks,
                "warnings": summary.warnings,
                "errors": summary.errors,
                "fatals": summary.fatals,
            },
        },
    }
    _post_json("https://events.pagerduty.com/v2/enqueue", payload, "PagerDuty")


# ─────────────────────────────────────────────
# Generic Webhook
# ─────────────────────────────────────────────

def notify_webhook_if_configured(
    cfg: Config,
    summary: CheckResultSummary,
    filters: CheckSearchFilters,
    schema: Optional[str],
    table: str,
) -> None:
    webhook_url = getattr(cfg, "WEBHOOK_URL", None)
    if not webhook_url:
        return
    payload = {
        "event": "dqops.checks_completed",
        "connection": filters.connection,
        "schema": schema,
        "table": table,
        "highest_severity": summary.highest_severity,
        "executed_checks": summary.executed_checks,
        "valid_results": summary.valid_results,
        "warnings": summary.warnings,
        "errors": summary.errors,
        "fatals": summary.fatals,
        "execution_errors": summary.execution_errors,
    }
    _post_json(webhook_url, payload, "Webhook")


# ─────────────────────────────────────────────
# Notification Policies (rule-based routing)
# ─────────────────────────────────────────────

class NotificationPolicy:
    """
    A single notification policy rule.

    A policy fires when *all* specified conditions match:
    - connection (glob-style: exact or 'prefix*', '*suffix')
    - table (same)
    - min_severity (trigger when severity >= this level)
    - channels: list of channels to notify (slack, teams, pagerduty, webhook)
    """

    SEVERITY_ORDER = ["valid", "warning", "error", "fatal", "execution_error"]

    def __init__(self, policy_dict: Dict[str, Any]):
        self.name: str = policy_dict.get("name", "unnamed")
        self.connection: Optional[str] = policy_dict.get("connection")
        self.table: Optional[str] = policy_dict.get("table")
        self.min_severity: str = policy_dict.get("min_severity", "warning")
        self.channels: List[str] = policy_dict.get("channels", [])

    def matches(self, connection: Optional[str], table: str,
                highest_severity: str) -> bool:
        if self.connection and not _glob_match(connection or "", self.connection):
            return False
        if self.table and not _glob_match(table, self.table):
            return False
        sev_idx = self.SEVERITY_ORDER.index(highest_severity) if highest_severity in self.SEVERITY_ORDER else 0
        min_idx = self.SEVERITY_ORDER.index(self.min_severity) if self.min_severity in self.SEVERITY_ORDER else 1
        return sev_idx >= min_idx


class NotificationPolicyEngine:
    """
    Evaluates configured notification policies and dispatches notifications
    to the appropriate channels.
    """

    def __init__(self, policies: Optional[List[Dict[str, Any]]] = None):
        self._policies: List[NotificationPolicy] = [
            NotificationPolicy(p) for p in (policies or [])
        ]

    @classmethod
    def from_yaml(cls, userhome_path: str) -> "NotificationPolicyEngine":
        """Load policies from ``USERHOME/notifications.yaml`` if it exists."""
        import yaml
        from pathlib import Path
        path = Path(userhome_path) / "notifications.yaml"
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            policies = data.get("policies", [])
        else:
            policies = []
        return cls(policies)

    def dispatch(
        self,
        cfg: Config,
        summary: CheckResultSummary,
        filters: CheckSearchFilters,
        schema: Optional[str],
        table: str,
    ) -> None:
        """
        Dispatch notifications for all matching policies.
        Also fires the global channel methods (Slack, Teams, PagerDuty, Webhook)
        when their env vars are configured regardless of policies.
        """
        # Always fire global channel hooks if configured
        if summary.highest_severity in ("error", "fatal", "execution_error"):
            try:
                notify_slack_if_configured(cfg, summary, filters, schema, table)
            except Exception as exc:
                logger.debug("Slack notify failed: %s", exc)
            try:
                notify_teams_if_configured(cfg, summary, filters, schema, table)
            except Exception as exc:
                logger.debug("Teams notify failed: %s", exc)
            try:
                notify_pagerduty_if_configured(cfg, summary, filters, schema, table)
            except Exception as exc:
                logger.debug("PagerDuty notify failed: %s", exc)
            try:
                notify_webhook_if_configured(cfg, summary, filters, schema, table)
            except Exception as exc:
                logger.debug("Webhook notify failed: %s", exc)

        # Policy-driven dispatch
        for policy in self._policies:
            if not policy.matches(filters.connection, table, summary.highest_severity):
                continue
            for channel in policy.channels:
                try:
                    _dispatch_channel(channel, cfg, summary, filters, schema, table)
                except Exception as exc:
                    logger.debug("Policy '%s' channel '%s' failed: %s",
                                 policy.name, channel, exc)


# ─────────────────────────────────────────────
# Incident policy engine
# ─────────────────────────────────────────────

class IncidentPolicy:
    """
    Controls when incidents are opened, muted, or auto-closed.

    Policy attributes (loaded from notifications.yaml under 'incident_policies'):
    - connection, table, check_name: glob filters
    - action: 'mute' | 'auto_close' | 'group_by_table'
    - min_severity: only apply when severity >= this
    - mute_hours: how long to mute (for 'mute' action)
    """

    def __init__(self, d: Dict[str, Any]):
        self.name: str = d.get("name", "unnamed")
        self.connection: Optional[str] = d.get("connection")
        self.table: Optional[str] = d.get("table")
        self.check_name: Optional[str] = d.get("check_name")
        self.action: str = d.get("action", "mute")
        self.min_severity: str = d.get("min_severity", "warning")
        self.mute_hours: int = int(d.get("mute_hours", 24))

    def matches(self, connection: str, table: str, check_name: str) -> bool:
        if self.connection and not _glob_match(connection, self.connection):
            return False
        if self.table and not _glob_match(table, self.table):
            return False
        if self.check_name and not _glob_match(check_name, self.check_name):
            return False
        return True


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _post_json(url: str, payload: dict, channel_name: str) -> None:
    try:
        resp = requests.post(url, data=json.dumps(payload),
                             headers={"Content-Type": "application/json"}, timeout=5)
        if resp.status_code >= 400:
            logger.warning("%s notification returned HTTP %s", channel_name, resp.status_code)
    except Exception as exc:
        logger.debug("%s notification error: %s", channel_name, exc)


def _severity_color(severity: str) -> str:
    return {"valid": "00AA00", "warning": "FFA500", "error": "FF4500",
            "fatal": "CC0000", "execution_error": "888888"}.get(severity, "888888")


def _glob_match(value: str, pattern: str) -> bool:
    """Simple glob: exact match, prefix*, *suffix, or *."""
    if pattern == "*":
        return True
    if pattern.startswith("*") and pattern.endswith("*"):
        return pattern[1:-1] in value
    if pattern.startswith("*"):
        return value.endswith(pattern[1:])
    if pattern.endswith("*"):
        return value.startswith(pattern[:-1])
    return value == pattern


def _dispatch_channel(channel: str, cfg: Config,
                      summary: CheckResultSummary, filters: CheckSearchFilters,
                      schema: Optional[str], table: str) -> None:
    ch = channel.lower()
    if ch == "slack":
        notify_slack_if_configured(cfg, summary, filters, schema, table)
    elif ch == "teams":
        notify_teams_if_configured(cfg, summary, filters, schema, table)
    elif ch == "pagerduty":
        notify_pagerduty_if_configured(cfg, summary, filters, schema, table)
    elif ch == "webhook":
        notify_webhook_if_configured(cfg, summary, filters, schema, table)
    else:
        logger.warning("Unknown notification channel: %s", channel)
