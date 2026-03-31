"""
Notification service — Python equivalent of Java FilteredNotificationsController.
Routes incidents to Slack, webhook, PagerDuty, Teams, email based on policies.
"""
from __future__ import annotations

import json
import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, Optional
from sqlmodel import select

from ..db import get_session
from ..models.persist import NotificationPolicy, Incident

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {"valid": 0, "warning": 1, "error": 2, "fatal": 3}


class NotificationService:

    def list_policies(self) -> list:
        with get_session() as s:
            return [self._to_dict(p) for p in s.exec(select(NotificationPolicy)).all()]

    def create_policy(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_session() as s:
            policy = NotificationPolicy(
                name=data["name"],
                enabled=data.get("enabled", True),
                min_severity=data.get("min_severity", "warning"),
                channel_type=data["channel_type"],
                channel_config_json=data.get("channel_config", {}),
                connection_filter=data.get("connection_filter"),
                table_filter=data.get("table_filter"),
                check_filter=data.get("check_filter"),
            )
            s.add(policy)
            s.commit()
            s.refresh(policy)
            return self._to_dict(policy)

    def update_policy(self, policy_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            policy = s.get(NotificationPolicy, policy_id)
            if not policy:
                return None
            for k, v in data.items():
                if k == "channel_config":
                    policy.channel_config_json = v
                elif hasattr(policy, k):
                    setattr(policy, k, v)
            s.add(policy)
            s.commit()
            s.refresh(policy)
            return self._to_dict(policy)

    def delete_policy(self, policy_id: int) -> bool:
        with get_session() as s:
            policy = s.get(NotificationPolicy, policy_id)
            if not policy:
                return False
            s.delete(policy)
            s.commit()
            return True

    def dispatch_incident(self, incident: Incident) -> int:
        """Send notifications for an incident to all matching policies. Returns dispatch count."""
        with get_session() as s:
            policies = s.exec(
                select(NotificationPolicy).where(NotificationPolicy.enabled.is_(True))
            ).all()

        dispatched = 0
        for policy in policies:
            if not self._matches(policy, incident):
                continue
            try:
                self._send(policy, incident)
                dispatched += 1
            except Exception as exc:
                logger.error("Notification dispatch failed for policy %s: %s", policy.name, exc)
        return dispatched

    # ── Private ────────────────────────────────────────────────────────────────

    def _matches(self, policy: NotificationPolicy, incident: Incident) -> bool:
        inc_sev = SEVERITY_ORDER.get(incident.severity, 0)
        min_sev = SEVERITY_ORDER.get(policy.min_severity, 1)
        if inc_sev < min_sev:
            return False
        if policy.connection_filter and policy.connection_filter != incident.connection:
            return False
        if policy.table_filter and policy.table_filter not in incident.table:
            return False
        if policy.check_filter and policy.check_filter not in incident.check_name:
            return False
        return True

    def _send(self, policy: NotificationPolicy, incident: Incident):
        cfg = policy.channel_config_json
        payload = {
            "incident_id": incident.id,
            "connection": incident.connection,
            "table": incident.table,
            "check": incident.check_name,
            "severity": incident.severity,
            "message": incident.last_message,
            "opened_at": incident.opened_at.isoformat() + "Z",
        }
        channel = policy.channel_type

        if channel == "slack":
            self._send_slack(cfg.get("webhook_url", ""), payload)
        elif channel == "webhook":
            self._send_webhook(cfg.get("url", ""), payload)
        elif channel == "pagerduty":
            self._send_pagerduty(cfg.get("routing_key", ""), payload)
        elif channel == "teams":
            self._send_teams(cfg.get("webhook_url", ""), payload)
        elif channel == "email":
            self._send_email(cfg, payload)
        else:
            logger.warning("Unknown channel type: %s", channel)

    @staticmethod
    def _send_slack(webhook_url: str, payload: Dict):
        import urllib.request
        text = (
            f":warning: *DQOps Alert*\n"
            f"*{payload['severity'].upper()}* on `{payload['connection']}.{payload['table']}`\n"
            f"Check: `{payload['check']}`\n"
            f"Message: {payload.get('message', 'N/A')}"
        )
        data = json.dumps({"text": text}).encode()
        req = urllib.request.Request(webhook_url, data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)

    @staticmethod
    def _send_webhook(url: str, payload: Dict):
        import urllib.request
        data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)

    @staticmethod
    def _send_pagerduty(routing_key: str, payload: Dict):
        import urllib.request
        pd_payload = {
            "routing_key": routing_key,
            "event_action": "trigger",
            "payload": {
                "summary": f"DQOps {payload['severity']} on {payload['connection']}.{payload['table']}",
                "source": payload["connection"],
                "severity": "critical" if payload["severity"] == "fatal" else "warning",
                "custom_details": payload,
            },
        }
        data = json.dumps(pd_payload).encode()
        req = urllib.request.Request(
            "https://events.pagerduty.com/v2/enqueue",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10)

    @staticmethod
    def _send_teams(webhook_url: str, payload: Dict):
        import urllib.request
        teams_payload = {
            "@type": "MessageCard",
            "@context": "http://schema.org/extensions",
            "themeColor": "FF0000" if payload["severity"] == "fatal" else "FFA500",
            "summary": "DQOps Alert",
            "sections": [{"activityTitle": f"DQOps {payload['severity'].upper()} Alert",
                          "facts": [{"name": k, "value": str(v)} for k, v in payload.items()]}],
        }
        data = json.dumps(teams_payload).encode()
        req = urllib.request.Request(webhook_url, data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)

    @staticmethod
    def _send_email(cfg: Dict, payload: Dict):
        msg = EmailMessage()
        msg["Subject"] = f"DQOps {payload['severity'].upper()} - {payload['connection']}.{payload['table']}"
        msg["From"] = cfg.get("from", "dqops@localhost")
        msg["To"] = cfg.get("to", "admin@localhost")
        msg.set_content(json.dumps(payload, indent=2))
        with smtplib.SMTP(cfg.get("smtp_host", "localhost"), int(cfg.get("smtp_port", 25))) as smtp:
            smtp.send_message(msg)

    @staticmethod
    def _to_dict(p: NotificationPolicy) -> Dict[str, Any]:
        return {
            "id": p.id, "name": p.name, "enabled": p.enabled,
            "min_severity": p.min_severity, "channel_type": p.channel_type,
            "channel_config": p.channel_config_json,
            "connection_filter": p.connection_filter,
            "table_filter": p.table_filter,
            "check_filter": p.check_filter,
        }

