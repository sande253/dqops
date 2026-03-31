from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from flask import Blueprint, current_app, jsonify, request
from sqlmodel import select

from ..config import Config
from ..db import get_session
from ..models.persist import UserAccount
from ..services.jwt_utils import issue_token, issue_refresh_token, verify_token


auth_bp = Blueprint("auth_bp", __name__)


def _hash_password(pw: str) -> str:
    import hashlib

    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


@auth_bp.post("/auth/login")
def login():  # noqa: ANN001
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "username and password required"}), 400

    with get_session() as s:
        row: Optional[UserAccount] = s.exec(select(UserAccount).where(UserAccount.username == username)).first()
        if not row:
            return jsonify({"error": "invalid credentials"}), 401
        if not row.is_active:
            return jsonify({"error": "account disabled"}), 403
        if row.hashed_password != _hash_password(password):
            return jsonify({"error": "invalid credentials"}), 401
        # Update last login
        row.last_login_at = datetime.now(timezone.utc)
        s.add(row)
    cfg = Config.from_env()
    access = issue_token(cfg.SECRET_KEY, username=row.username, role=row.role, expires_minutes=cfg.JWT_EXPIRES_MINUTES)
    refresh = issue_refresh_token(cfg.SECRET_KEY, username=row.username, role=row.role, refresh_days=cfg.JWT_REFRESH_DAYS)
    return jsonify({
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": cfg.JWT_EXPIRES_MINUTES * 60,
        "role": row.role,
        "username": row.username,
    })


@auth_bp.post("/auth/refresh")
def refresh():  # noqa: ANN001
    data = request.get_json(silent=True) or {}
    token = data.get("refresh_token") or data.get("token")
    if not token:
        return jsonify({"error": "refresh_token required"}), 400
    cfg = Config.from_env()
    try:
        payload = verify_token(cfg.SECRET_KEY, token)
        if payload.get("typ") != "refresh":
            return jsonify({"error": "invalid token type"}), 400
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": "invalid token", "detail": str(exc)}), 401
    username = payload.get("sub") or ""
    role = payload.get("role") or "viewer"
    access = issue_token(cfg.SECRET_KEY, username=username, role=role, expires_minutes=cfg.JWT_EXPIRES_MINUTES)
    return jsonify({
        "access_token": access,
        "token_type": "bearer",
        "expires_in": cfg.JWT_EXPIRES_MINUTES * 60,
    })


@auth_bp.get("/auth/me")
def me():  # noqa: ANN001
    # Accept either Bearer token or API key (backward-compat)
    cfg = Config.from_env()
    authz = request.headers.get("Authorization", "")
    if authz.lower().startswith("bearer "):
        token = authz.split(" ", 1)[1].strip()
        try:
            payload = verify_token(cfg.SECRET_KEY, token)
        except Exception as exc:  # noqa: BLE001
            return jsonify({"authenticated": False, "error": str(exc)}), 401
        return jsonify({
            "authenticated": True,
            "username": payload.get("sub"),
            "role": payload.get("role"),
            "token_type": payload.get("typ"),
        })
    # API key fallback
    from ..auth import _env_api_key  # local import to avoid cycle

    api_key_expected = cfg.API_KEY or _env_api_key()
    provided = request.headers.get("X-API-Key")
    if api_key_expected and provided == api_key_expected:
        return jsonify({"authenticated": True, "username": "api_key", "role": "admin", "token_type": "api_key"})
    return jsonify({"authenticated": False}), 401


@auth_bp.post("/auth/logout")
def logout():  # noqa: ANN001
    # Stateless JWT — logout is a no-op; clients should discard tokens
    return jsonify({"status": "ok"})
