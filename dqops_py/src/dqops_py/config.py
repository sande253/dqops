from __future__ import annotations

import os
from dataclasses import dataclass, asdict, field
from typing import Dict, Any, Optional


def _default_dqo_home() -> str:
    """Determine default DQO_HOME path (built-in sensors, rules, templates)."""
    env_home = os.getenv("DQOPS_HOME") or os.getenv("DQO_HOME")
    if env_home:
        return os.path.abspath(env_home)
    # Look for home/ relative to project root
    candidates = [
        os.path.abspath("./home"),
        os.path.abspath("../home"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "home"),
    ]
    for path in candidates:
        if os.path.isdir(path) and os.path.exists(os.path.join(path, "sensors")):
            return path
    return os.path.abspath("./home")


@dataclass
class Config:
    ENV: str = field(default_factory=lambda: os.getenv("FLASK_ENV", "production"))
    DEBUG: bool = field(default_factory=lambda: os.getenv("FLASK_DEBUG", "0") == "1")
    SECRET_KEY: str = field(default_factory=lambda: os.getenv("DQOPS_SECRET_KEY", "change-me"))
    DB_URL: str = field(default_factory=lambda: os.getenv("DQOPS_DB_URL", "sqlite:///./dqops.db"))
    USERHOME: str = field(default_factory=lambda: os.getenv("DQOPS_USERHOME", os.path.abspath("./userhome")))
    # DQO_HOME: Built-in sensors, rules, and SQL templates
    DQO_HOME: str = field(default_factory=_default_dqo_home)
    # Auth / Security
    AUTH_ENABLED: bool = field(default_factory=lambda: os.getenv("DQOPS_AUTH_ENABLED", "0") == "1")
    JWT_EXPIRES_MINUTES: int = field(default_factory=lambda: int(os.getenv("DQOPS_JWT_EXPIRES_MINUTES", "60")))
    JWT_REFRESH_DAYS: int = field(default_factory=lambda: int(os.getenv("DQOPS_JWT_REFRESH_DAYS", "7")))
    # Notifications
    SLACK_WEBHOOK_URL: Optional[str] = field(default_factory=lambda: os.getenv("DQOPS_SLACK_WEBHOOK_URL"))
    TEAMS_WEBHOOK_URL: Optional[str] = field(default_factory=lambda: os.getenv("DQOPS_TEAMS_WEBHOOK_URL"))
    PAGERDUTY_ROUTING_KEY: Optional[str] = field(default_factory=lambda: os.getenv("DQOPS_PAGERDUTY_ROUTING_KEY"))
    WEBHOOK_URL: Optional[str] = field(default_factory=lambda: os.getenv("DQOPS_WEBHOOK_URL"))
    API_KEY: Optional[str] = field(default_factory=lambda: os.getenv("DQOPS_API_KEY"))
    # Parallel execution
    MAX_WORKERS: int = field(default_factory=lambda: int(os.getenv("DQOPS_MAX_WORKERS", "8")))
    JOB_QUEUE_WORKERS: int = field(default_factory=lambda: int(os.getenv("DQOPS_JOB_QUEUE_WORKERS", "4")))

    # Lowercase aliases (set via __post_init__ for IDE compatibility)
    database_url: str = field(init=False, default="")
    userhome: str = field(init=False, default="")
    dqo_home: str = field(init=False, default="")

    def __post_init__(self) -> None:
        # Keep lowercase aliases in sync
        object.__setattr__(self, "database_url", self.DB_URL)
        object.__setattr__(self, "userhome", self.USERHOME)
        object.__setattr__(self, "dqo_home", self.DQO_HOME)

    @classmethod
    def from_env(cls) -> "Config":
        return cls()

    def as_flask_mapping(self) -> Dict[str, Any]:
        raw: Dict[str, Any] = asdict(self)
        m: Dict[str, Any] = {k: v for k, v in raw.items() if k not in ("database_url", "userhome")}
        m["SQLALCHEMY_DATABASE_URI"] = m.pop("DB_URL")
        m["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
        return m
