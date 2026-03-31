"""User management service — mirrors Java UsersController (RBAC)."""
from __future__ import annotations
import hashlib, secrets, logging
from typing import Any, Dict, List, Optional
from sqlmodel import select
from ..db import get_session
from ..models.persist import UserAccount

logger = logging.getLogger(__name__)


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}:{h}"


def _verify_password(password: str, hashed: str) -> bool:
    try:
        salt, h = hashed.split(":", 1)
        return hashlib.sha256(f"{salt}{password}".encode()).hexdigest() == h
    except Exception:
        return False


class UserService:
    def list_users(self) -> List[Dict[str, Any]]:
        with get_session() as s:
            return [self._to_dict(u) for u in s.exec(select(UserAccount)).all()]

    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            u = s.get(UserAccount, user_id)
            return self._to_dict(u) if u else None

    def create_user(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_session() as s:
            u = UserAccount(
                username=data["username"],
                email=data.get("email"),
                hashed_password=_hash_password(data.get("password", secrets.token_hex(16))),
                role=data.get("role", "viewer"),
                api_key=secrets.token_hex(32),
            )
            s.add(u)
            s.commit()
            s.refresh(u)
            return self._to_dict(u)

    def update_user(self, user_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            u = s.get(UserAccount, user_id)
            if not u:
                return None
            if "password" in data:
                u.hashed_password = _hash_password(data.pop("password"))
            for k, v in data.items():
                if hasattr(u, k):
                    setattr(u, k, v)
            s.add(u)
            s.commit()
            s.refresh(u)
            return self._to_dict(u)

    def delete_user(self, user_id: int) -> bool:
        with get_session() as s:
            u = s.get(UserAccount, user_id)
            if not u:
                return False
            s.delete(u)
            s.commit()
            return True

    def rotate_api_key(self, user_id: int) -> Optional[str]:
        with get_session() as s:
            u = s.get(UserAccount, user_id)
            if not u:
                return None
            u.api_key = secrets.token_hex(32)
            s.add(u)
            s.commit()
            s.refresh(u)
            return u.api_key

    @staticmethod
    def _to_dict(u: UserAccount) -> Dict[str, Any]:
        return {"id": u.id, "username": u.username, "email": u.email,
                "role": u.role, "is_active": u.is_active,
                "created_at": u.created_at.isoformat() + "Z",
                "last_login_at": u.last_login_at.isoformat() + "Z" if u.last_login_at else None}

