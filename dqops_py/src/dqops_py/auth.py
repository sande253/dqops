from __future__ import annotations

import os
import hmac
import hashlib
import secrets
import logging
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum

from flask import Flask, request, jsonify, g
import jwt

from .config import Config

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# User Roles & Permissions — mirrors Java DqoUserRole / DqoPermissionGrantedAuthorities
# ═══════════════════════════════════════════════════════════════════════════════

class DqoUserRole(str, Enum):
    """
    User roles in DQOps.
    Mirrors Java DqoUserRole enum.
    """
    ADMIN = "admin"           # Full access to everything
    EDITOR = "editor"         # Can edit checks, connections, rules
    OPERATOR = "operator"     # Can run checks, view results
    VIEWER = "viewer"         # Read-only access
    NONE = "none"             # No access (anonymous)


@dataclass
class DqoPermissionGrantedAuthorities:
    """
    Permission authorities granted to a user.
    Mirrors Java DqoPermissionGrantedAuthorities.
    """
    can_view: bool = False
    can_run_checks: bool = False
    can_edit_checks: bool = False
    can_edit_connections: bool = False
    can_manage_users: bool = False
    can_manage_settings: bool = False

    @classmethod
    def for_role(cls, role: DqoUserRole) -> "DqoPermissionGrantedAuthorities":
        """Get permissions for a role."""
        if role == DqoUserRole.ADMIN:
            return cls(True, True, True, True, True, True)
        elif role == DqoUserRole.EDITOR:
            return cls(True, True, True, True, False, False)
        elif role == DqoUserRole.OPERATOR:
            return cls(True, True, False, False, False, False)
        elif role == DqoUserRole.VIEWER:
            return cls(True, False, False, False, False, False)
        return cls()


@dataclass
class DqoUserPrincipal:
    """
    Represents an authenticated user.
    Mirrors Java DqoUserPrincipal.
    """
    user_id: str
    email: Optional[str] = None
    name: Optional[str] = None
    role: DqoUserRole = DqoUserRole.VIEWER
    permissions: DqoPermissionGrantedAuthorities = field(default_factory=DqoPermissionGrantedAuthorities)
    api_key: Optional[str] = None
    token_issued_at: Optional[datetime] = None
    token_expires_at: Optional[datetime] = None
    sso_provider: Optional[str] = None  # "local" | "google" | "azure" | "okta"

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "email": self.email,
            "name": self.name,
            "role": self.role.value,
            "permissions": {
                "can_view": self.permissions.can_view,
                "can_run_checks": self.permissions.can_run_checks,
                "can_edit_checks": self.permissions.can_edit_checks,
                "can_edit_connections": self.permissions.can_edit_connections,
                "can_manage_users": self.permissions.can_manage_users,
                "can_manage_settings": self.permissions.can_manage_settings,
            },
            "sso_provider": self.sso_provider,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# Signature Service — mirrors Java SignatureService / InstanceSignatureKeyProvider
# ═══════════════════════════════════════════════════════════════════════════════

class InstanceSignatureKeyProvider:
    """
    Provides signing keys for the instance.
    Mirrors Java InstanceSignatureKeyProvider.
    """

    _instance_key: Optional[str] = None

    @classmethod
    def get_signing_key(cls) -> str:
        """Get or generate the instance signing key."""
        if cls._instance_key:
            return cls._instance_key

        # Try to load from environment or config
        key = os.environ.get("DQOPS_JWT_SECRET")
        if not key:
            cfg = Config.from_env()
            key = getattr(cfg, "JWT_SECRET", None)

        if not key:
            # Generate a new key for this session
            key = secrets.token_hex(32)
            logger.warning("No JWT_SECRET configured, using ephemeral key")

        cls._instance_key = key
        return key

    @classmethod
    def set_signing_key(cls, key: str):
        """Set the signing key explicitly."""
        cls._instance_key = key


class SignatureService:
    """
    JWT token signing and verification service.
    Mirrors Java SignatureService.
    """

    ALGORITHM = "HS256"
    DEFAULT_EXPIRY_HOURS = 24

    def __init__(self):
        self._key_provider = InstanceSignatureKeyProvider()

    def create_token(
        self,
        user: DqoUserPrincipal,
        expiry_hours: int = None,
    ) -> str:
        """Create a signed JWT token for a user."""
        now = datetime.now(timezone.utc)
        expiry = now + timedelta(hours=expiry_hours or self.DEFAULT_EXPIRY_HOURS)

        payload = {
            "sub": user.user_id,
            "email": user.email,
            "name": user.name,
            "role": user.role.value,
            "iat": int(now.timestamp()),
            "exp": int(expiry.timestamp()),
            "sso_provider": user.sso_provider,
        }

        token = jwt.encode(
            payload,
            InstanceSignatureKeyProvider.get_signing_key(),
            algorithm=self.ALGORITHM,
        )
        return token

    def verify_token(self, token: str) -> Optional[DqoUserPrincipal]:
        """Verify a JWT token and return the user principal."""
        try:
            payload = jwt.decode(
                token,
                InstanceSignatureKeyProvider.get_signing_key(),
                algorithms=[self.ALGORITHM],
            )

            role = DqoUserRole(payload.get("role", "viewer"))
            return DqoUserPrincipal(
                user_id=payload["sub"],
                email=payload.get("email"),
                name=payload.get("name"),
                role=role,
                permissions=DqoPermissionGrantedAuthorities.for_role(role),
                token_issued_at=datetime.fromtimestamp(payload["iat"], tz=timezone.utc),
                token_expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
                sso_provider=payload.get("sso_provider"),
            )
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid token: %s", e)
            return None

    def create_api_key(self, user_id: str, prefix: str = "dqops") -> str:
        """Create an API key for programmatic access."""
        random_part = secrets.token_hex(16)
        key = f"{prefix}_{user_id}_{random_part}"
        return key

    def hash_api_key(self, api_key: str) -> str:
        """Hash an API key for storage."""
        return hashlib.sha256(api_key.encode()).hexdigest()


# ═══════════════════════════════════════════════════════════════════════════════
# Login Ticket Service — mirrors Java UserLoginTicketGrantingTicketPayload
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class UserLoginTicketPayload:
    """
    Login ticket for temporary authentication.
    Mirrors Java UserLoginTicketGrantingTicketPayload.
    """
    ticket_id: str
    user_id: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc) + timedelta(minutes=5))
    used: bool = False

    def is_valid(self) -> bool:
        return not self.used and datetime.now(timezone.utc) < self.expires_at


class LoginTicketService:
    """
    Manages temporary login tickets.
    """

    _tickets: Dict[str, UserLoginTicketPayload] = {}

    @classmethod
    def create_ticket(cls, user_id: str) -> UserLoginTicketPayload:
        """Create a new login ticket."""
        ticket = UserLoginTicketPayload(
            ticket_id=secrets.token_urlsafe(32),
            user_id=user_id,
        )
        cls._tickets[ticket.ticket_id] = ticket
        return ticket

    @classmethod
    def validate_ticket(cls, ticket_id: str) -> Optional[str]:
        """Validate a ticket and return user_id if valid."""
        ticket = cls._tickets.get(ticket_id)
        if ticket and ticket.is_valid():
            ticket.used = True
            return ticket.user_id
        return None

    @classmethod
    def cleanup_expired(cls):
        """Remove expired tickets."""
        now = datetime.now(timezone.utc)
        cls._tickets = {
            tid: t for tid, t in cls._tickets.items()
            if t.expires_at > now
        }


# ═══════════════════════════════════════════════════════════════════════════════
# SSO Providers — OAuth2/OIDC integration
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SSOProviderConfig:
    """Configuration for an SSO provider."""
    provider: str  # google | azure | okta | generic
    client_id: str
    client_secret: str
    authorization_url: str
    token_url: str
    userinfo_url: str
    scopes: List[str] = field(default_factory=lambda: ["openid", "email", "profile"])
    enabled: bool = True


class SSOService:
    """
    SSO/OAuth2 integration service.
    """

    PROVIDERS = {
        "google": SSOProviderConfig(
            provider="google",
            client_id="",
            client_secret="",
            authorization_url="https://accounts.google.com/o/oauth2/v2/auth",
            token_url="https://oauth2.googleapis.com/token",
            userinfo_url="https://openidconnect.googleapis.com/v1/userinfo",
        ),
        "azure": SSOProviderConfig(
            provider="azure",
            client_id="",
            client_secret="",
            authorization_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
            token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",
            userinfo_url="https://graph.microsoft.com/oidc/userinfo",
        ),
        "okta": SSOProviderConfig(
            provider="okta",
            client_id="",
            client_secret="",
            authorization_url="",  # Tenant-specific
            token_url="",
            userinfo_url="",
        ),
    }

    def __init__(self):
        self._load_config()

    def _load_config(self):
        """Load SSO config from environment."""
        # Google
        if os.environ.get("DQOPS_SSO_GOOGLE_CLIENT_ID"):
            self.PROVIDERS["google"].client_id = os.environ["DQOPS_SSO_GOOGLE_CLIENT_ID"]
            self.PROVIDERS["google"].client_secret = os.environ.get("DQOPS_SSO_GOOGLE_CLIENT_SECRET", "")
            self.PROVIDERS["google"].enabled = True

        # Azure AD
        if os.environ.get("DQOPS_SSO_AZURE_CLIENT_ID"):
            tenant = os.environ.get("DQOPS_SSO_AZURE_TENANT", "common")
            self.PROVIDERS["azure"].client_id = os.environ["DQOPS_SSO_AZURE_CLIENT_ID"]
            self.PROVIDERS["azure"].client_secret = os.environ.get("DQOPS_SSO_AZURE_CLIENT_SECRET", "")
            self.PROVIDERS["azure"].authorization_url = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
            self.PROVIDERS["azure"].token_url = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
            self.PROVIDERS["azure"].enabled = True

        # Okta
        if os.environ.get("DQOPS_SSO_OKTA_DOMAIN"):
            domain = os.environ["DQOPS_SSO_OKTA_DOMAIN"]
            self.PROVIDERS["okta"].client_id = os.environ.get("DQOPS_SSO_OKTA_CLIENT_ID", "")
            self.PROVIDERS["okta"].client_secret = os.environ.get("DQOPS_SSO_OKTA_CLIENT_SECRET", "")
            self.PROVIDERS["okta"].authorization_url = f"https://{domain}/oauth2/v1/authorize"
            self.PROVIDERS["okta"].token_url = f"https://{domain}/oauth2/v1/token"
            self.PROVIDERS["okta"].userinfo_url = f"https://{domain}/oauth2/v1/userinfo"
            self.PROVIDERS["okta"].enabled = True

    def get_enabled_providers(self) -> List[str]:
        """Get list of enabled SSO providers."""
        return [p for p, cfg in self.PROVIDERS.items() if cfg.enabled and cfg.client_id]

    def get_authorization_url(self, provider: str, redirect_uri: str, state: str) -> Optional[str]:
        """Build OAuth2 authorization URL."""
        cfg = self.PROVIDERS.get(provider)
        if not cfg or not cfg.enabled or not cfg.client_id:
            return None

        params = {
            "client_id": cfg.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(cfg.scopes),
            "state": state,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{cfg.authorization_url}?{query}"

    def exchange_code(self, provider: str, code: str, redirect_uri: str) -> Optional[Dict[str, Any]]:
        """Exchange authorization code for tokens."""
        import httpx

        cfg = self.PROVIDERS.get(provider)
        if not cfg:
            return None

        try:
            resp = httpx.post(
                cfg.token_url,
                data={
                    "client_id": cfg.client_id,
                    "client_secret": cfg.client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("Token exchange failed: %s", e)
            return None

    def get_user_info(self, provider: str, access_token: str) -> Optional[Dict[str, Any]]:
        """Get user info from SSO provider."""
        import httpx

        cfg = self.PROVIDERS.get(provider)
        if not cfg:
            return None

        try:
            resp = httpx.get(
                cfg.userinfo_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("User info fetch failed: %s", e)
            return None


# ═══════════════════════════════════════════════════════════════════════════════
# Flask Auth Integration
# ═══════════════════════════════════════════════════════════════════════════════

_signature_service = SignatureService()
_sso_service = SSOService()


def get_current_user() -> Optional[DqoUserPrincipal]:
    """Get the current authenticated user from Flask's g object."""
    return getattr(g, "user", None)


def require_permission(permission: str):
    """Decorator to require a specific permission."""
    def decorator(f):
        from functools import wraps
        @wraps(f)
        def decorated(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required"}), 401
            if not getattr(user.permissions, permission, False):
                return jsonify({"error": "Permission denied"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


def register_api_auth(app: Flask) -> None:
    """
    Registers authentication hooks for the Flask app.

    Supports:
    - API Key authentication (X-API-Key header or api_key query param)
    - JWT Bearer token authentication
    - SSO integration
    """

    @app.before_request
    def _authenticate():
        cfg = Config.from_env()

        # Skip auth for non-API routes
        if not request.path.startswith("/api/"):
            return None

        # Skip auth for health check
        if request.path == "/api/health":
            return None

        # Check for JWT token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            user = _signature_service.verify_token(token)
            if user:
                g.user = user
                return None

        # Check for API key
        api_key_expected = getattr(cfg, "API_KEY", None) or os.getenv("DQOPS_API_KEY")
        provided = request.headers.get("X-API-Key") or request.args.get("api_key")

        if api_key_expected:
            if provided == api_key_expected:
                # API key auth - grant operator role
                g.user = DqoUserPrincipal(
                    user_id="api_key_user",
                    role=DqoUserRole.OPERATOR,
                    permissions=DqoPermissionGrantedAuthorities.for_role(DqoUserRole.OPERATOR),
                    api_key=provided,
                )
                return None
            elif provided:
                return jsonify({"error": "Invalid API key"}), 401

        # No auth configured - allow anonymous with viewer role
        if not api_key_expected and not os.environ.get("DQOPS_JWT_SECRET"):
            g.user = DqoUserPrincipal(
                user_id="anonymous",
                role=DqoUserRole.VIEWER,
                permissions=DqoPermissionGrantedAuthorities.for_role(DqoUserRole.VIEWER),
            )
            return None

        # Auth required but not provided
        if api_key_expected or os.environ.get("DQOPS_JWT_SECRET"):
            return jsonify({"error": "Authentication required"}), 401

        return None


def _env_api_key() -> str | None:
    return os.getenv("DQOPS_API_KEY")
