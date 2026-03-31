from __future__ import annotations

"""
Local stub implementation of DQOps Cloud services.

This module provides a minimal, file-based stand-in for cloud services so
that CLI commands (cloud-login, cloud-sync, cloud-status) are functional.

Storage layout under USERHOME:
- settings/.cloud_token           # stores API key (simulated token)
- cloud_remote/                   # acts as the remote storage

Synchronized folders (bidirectional in a basic way):
- connections.yaml
- schedules.yaml
- catalogs/
- sources/
- policies/
- settings/
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List
import shutil

from ..config import Config


def _userhome() -> Path:
    return Path(Config.from_env().USERHOME)


def _cloud_root() -> Path:
    p = _userhome() / "cloud_remote"
    p.mkdir(parents=True, exist_ok=True)
    return p


class DqoCloudAccessTokenCache:
    def __init__(self) -> None:
        self.path = _userhome() / "settings" / ".cloud_token"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, token: str) -> None:
        self.path.write_text(token or "", encoding="utf-8")

    def get(self) -> str | None:
        try:
            t = self.path.read_text(encoding="utf-8").strip()
            return t or None
        except FileNotFoundError:
            return None

    def clear(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


class InstanceCloudLoginService:
    def __init__(self) -> None:
        self._cache = DqoCloudAccessTokenCache()

    def login_with_api_key(self, api_key: str) -> None:
        # In the stub, we just persist the key
        self._cache.save(api_key)

    def logout(self) -> None:
        self._cache.clear()

    def is_logged_in(self) -> bool:
        return self._cache.get() is not None


@dataclass
class CloudSynchronizationFoldersStatusModel:
    files_uploaded: int = 0
    files_downloaded: int = 0

    def __str__(self) -> str:  # pretty output for CLI
        return f"uploaded={self.files_uploaded} downloaded={self.files_downloaded}"


class DqoCloudSynchronizationService:
    def __init__(self) -> None:
        self.root = _userhome()
        self.remote = _cloud_root()
        self._folders = [
            (self.root / "connections.yaml", self.remote / "connections.yaml"),
            (self.root / "schedules.yaml", self.remote / "schedules.yaml"),
            (self.root / "catalogs", self.remote / "catalogs"),
            (self.root / "sources", self.remote / "sources"),
            (self.root / "policies", self.remote / "policies"),
            (self.root / "settings", self.remote / "settings"),
        ]

    def sync_up(self) -> int:
        """Copy local files to remote; returns number of files copied."""
        return self._copy_pairs(direction="up").files_uploaded

    def sync_down(self) -> int:
        """Copy remote files to local; returns number of files copied."""
        return self._copy_pairs(direction="down").files_downloaded

    def status(self) -> CloudSynchronizationFoldersStatusModel:
        """Return a simple status (no diffing; only exposure of counts if a real sync was done)."""
        # In this stub, we cannot compute last sync without history; return zeros
        return CloudSynchronizationFoldersStatusModel()

    # --- internals ---
    def _copy_pairs(self, direction: str) -> CloudSynchronizationFoldersStatusModel:
        stat = CloudSynchronizationFoldersStatusModel()
        for local, remote in self._folders:
            if direction == "up":
                stat.files_uploaded += self._copy_any(local, remote)
            else:
                stat.files_downloaded += self._copy_any(remote, local)
        return stat

    @staticmethod
    def _copy_any(src: Path, dst: Path) -> int:
        if not src.exists():
            return 0
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            return 1
        # directory
        count = 0
        for p in src.rglob("*"):
            if p.is_file():
                rel = p.relative_to(src)
                out = dst / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, out)
                count += 1
        return count
