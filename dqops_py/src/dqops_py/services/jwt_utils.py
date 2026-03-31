from __future__ import annotations

"""
Minimal JWT (HS256) utilities without external dependencies.

This module provides enough functionality to issue and verify compact JWTs
using the app's SECRET_KEY. It supports `exp` (expiration) claim and embeds
basic user identity and roles.
"""

import base64
import hmac
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = '=' * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def _json(obj: Any) -> bytes:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def issue_token(secret: str, username: str, role: str, expires_minutes: int = 60,
                token_type: str = "access") -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": role,
        "typ": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    signing_input = f"{_b64url(_json(header))}.{_b64url(_json(payload))}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{signing_input.decode('ascii')}.{_b64url(sig)}"


def parse_token(token: str) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")
    header = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
    payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    signature = parts[2]
    return header, payload, signature


def verify_token(secret: str, token: str) -> Dict[str, Any]:
    header, payload, signature = parse_token(token)
    if header.get("alg") != "HS256":
        raise ValueError("Unsupported alg")
    signing_input = f"{_b64url(_json(header))}.{_b64url(_json(payload))}".encode("ascii")
    expected = _b64url(hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(signature, expected):
        raise ValueError("Invalid signature")
    exp = payload.get("exp")
    if exp is not None and int(datetime.now(timezone.utc).timestamp()) >= int(exp):
        raise ValueError("Token expired")
    return payload


def issue_refresh_token(secret: str, username: str, role: str, refresh_days: int = 7) -> str:
    minutes = max(1, int(refresh_days) * 24 * 60)
    return issue_token(secret, username, role, expires_minutes=minutes, token_type="refresh")
