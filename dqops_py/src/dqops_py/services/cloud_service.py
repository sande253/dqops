"""
DQOps Cloud Integration Service — Python implementation of Java cloud/* services.

Provides sync between local DQOps instance and DQOps Cloud SaaS.
"""
from __future__ import annotations

import logging
import os
import json
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from pathlib import Path
import httpx

from ..config import Config

logger = logging.getLogger(__name__)


@dataclass
class CloudCredentials:
    """DQOps Cloud API credentials."""
    api_key: str
    api_url: str = "https://cloud.dqops.com/api/v1"
    instance_id: Optional[str] = None
    token: Optional[str] = None
    token_expires_at: Optional[datetime] = None

    def is_token_valid(self) -> bool:
        if not self.token or not self.token_expires_at:
            return False
        return datetime.now(timezone.utc) < self.token_expires_at - timedelta(minutes=5)


@dataclass
class CloudSyncStatus:
    """Status of cloud synchronization."""
    last_sync_at: Optional[datetime] = None
    sync_direction: str = "bidirectional"  # upload | download | bidirectional
    folders_synced: List[str] = field(default_factory=list)
    files_uploaded: int = 0
    files_downloaded: int = 0
    errors: List[str] = field(default_factory=list)
    in_progress: bool = False

    def to_dict(self) -> dict:
        return {
            "last_sync_at": self.last_sync_at.isoformat() + "Z" if self.last_sync_at else None,
            "sync_direction": self.sync_direction,
            "folders_synced": self.folders_synced,
            "files_uploaded": self.files_uploaded,
            "files_downloaded": self.files_downloaded,
            "errors": self.errors,
            "in_progress": self.in_progress,
        }


class CloudCredentialsProvider:
    """
    Manages DQOps Cloud credentials.
    Mirrors Java DqoCloudCredentialsProvider.
    """

    def __init__(self):
        self._credentials: Optional[CloudCredentials] = None

    def get_credentials(self) -> Optional[CloudCredentials]:
        """Get current cloud credentials from environment or config."""
        if self._credentials and self._credentials.is_token_valid():
            return self._credentials

        cfg = Config.from_env()
        api_key = os.environ.get("DQOPS_CLOUD_API_KEY") or getattr(cfg, "CLOUD_API_KEY", None)
        api_url = os.environ.get("DQOPS_CLOUD_API_URL", "https://cloud.dqops.com/api/v1")
        instance_id = os.environ.get("DQOPS_CLOUD_INSTANCE_ID")

        if not api_key:
            return None

        self._credentials = CloudCredentials(
            api_key=api_key,
            api_url=api_url,
            instance_id=instance_id,
        )
        return self._credentials

    def set_credentials(self, api_key: str, api_url: str = None, instance_id: str = None):
        """Set cloud credentials programmatically."""
        self._credentials = CloudCredentials(
            api_key=api_key,
            api_url=api_url or "https://cloud.dqops.com/api/v1",
            instance_id=instance_id,
        )

    def clear_credentials(self):
        """Clear stored credentials."""
        self._credentials = None


class CloudApiClient:
    """
    DQOps Cloud API client.
    Mirrors Java DqoCloudApiClientFactory.
    """

    def __init__(self, credentials: CloudCredentials):
        self.credentials = credentials
        self._client = httpx.Client(
            base_url=credentials.api_url,
            headers={"Authorization": f"Bearer {credentials.api_key}"},
            timeout=30.0,
        )

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def ping(self) -> Dict[str, Any]:
        """Check connectivity to DQOps Cloud."""
        try:
            resp = self._client.get("/ping")
            resp.raise_for_status()
            return {"status": "ok", "response": resp.json()}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def get_instance_info(self) -> Dict[str, Any]:
        """Get information about the registered instance."""
        try:
            resp = self._client.get("/instances/me")
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("Failed to get instance info: %s", e)
            return {}

    def register_instance(self, instance_name: str) -> Dict[str, Any]:
        """Register this instance with DQOps Cloud."""
        try:
            resp = self._client.post("/instances", json={"name": instance_name})
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error("Failed to register instance: %s", e)
            return {"error": str(e)}

    def upload_file(self, folder: str, path: str, content: bytes) -> bool:
        """Upload a file to DQOps Cloud storage."""
        try:
            checksum = hashlib.sha256(content).hexdigest()
            resp = self._client.put(
                f"/storage/{folder}/{path}",
                content=content,
                headers={"X-Checksum-SHA256": checksum},
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            logger.error("Failed to upload %s/%s: %s", folder, path, e)
            return False

    def download_file(self, folder: str, path: str) -> Optional[bytes]:
        """Download a file from DQOps Cloud storage."""
        try:
            resp = self._client.get(f"/storage/{folder}/{path}")
            resp.raise_for_status()
            return resp.content
        except Exception as e:
            logger.error("Failed to download %s/%s: %s", folder, path, e)
            return None

    def list_folder(self, folder: str) -> List[Dict[str, Any]]:
        """List files in a cloud storage folder."""
        try:
            resp = self._client.get(f"/storage/{folder}")
            resp.raise_for_status()
            return resp.json().get("files", [])
        except Exception as e:
            logger.error("Failed to list folder %s: %s", folder, e)
            return []

    def delete_file(self, folder: str, path: str) -> bool:
        """Delete a file from DQOps Cloud storage."""
        try:
            resp = self._client.delete(f"/storage/{folder}/{path}")
            resp.raise_for_status()
            return True
        except Exception as e:
            logger.error("Failed to delete %s/%s: %s", folder, path, e)
            return False


class CloudSynchronizationService:
    """
    Synchronization service between local and cloud storage.
    Mirrors Java DqoCloudSynchronizationService.
    """

    SYNC_FOLDERS = ["connections", "tables", "checks", "sensors", "rules", "results"]

    def __init__(self):
        self._credentials_provider = CloudCredentialsProvider()
        self._status = CloudSyncStatus()

    def get_status(self) -> CloudSyncStatus:
        """Get current sync status."""
        return self._status

    def is_cloud_enabled(self) -> bool:
        """Check if cloud integration is configured."""
        return self._credentials_provider.get_credentials() is not None

    def sync_all(self, direction: str = "bidirectional") -> CloudSyncStatus:
        """
        Synchronize all folders with DQOps Cloud.

        Parameters
        ----------
        direction : str
            One of: upload, download, bidirectional
        """
        credentials = self._credentials_provider.get_credentials()
        if not credentials:
            self._status.errors.append("Cloud credentials not configured")
            return self._status

        self._status.in_progress = True
        self._status.sync_direction = direction
        self._status.files_uploaded = 0
        self._status.files_downloaded = 0
        self._status.errors = []

        try:
            with CloudApiClient(credentials) as client:
                for folder in self.SYNC_FOLDERS:
                    self._sync_folder(client, folder, direction)
                    self._status.folders_synced.append(folder)

            self._status.last_sync_at = datetime.now(timezone.utc)
        except Exception as e:
            self._status.errors.append(str(e))
            logger.error("Sync failed: %s", e)
        finally:
            self._status.in_progress = False

        return self._status

    def sync_folder(self, folder: str, direction: str = "bidirectional") -> CloudSyncStatus:
        """Synchronize a specific folder."""
        credentials = self._credentials_provider.get_credentials()
        if not credentials:
            self._status.errors.append("Cloud credentials not configured")
            return self._status

        self._status.in_progress = True

        try:
            with CloudApiClient(credentials) as client:
                self._sync_folder(client, folder, direction)
                if folder not in self._status.folders_synced:
                    self._status.folders_synced.append(folder)
            self._status.last_sync_at = datetime.now(timezone.utc)
        except Exception as e:
            self._status.errors.append(str(e))
        finally:
            self._status.in_progress = False

        return self._status

    def _sync_folder(self, client: CloudApiClient, folder: str, direction: str):
        """Internal folder sync implementation."""
        cfg = Config.from_env()
        local_path = Path(cfg.USERHOME) / folder

        if direction in ("upload", "bidirectional"):
            self._upload_folder(client, folder, local_path)

        if direction in ("download", "bidirectional"):
            self._download_folder(client, folder, local_path)

    def _upload_folder(self, client: CloudApiClient, folder: str, local_path: Path):
        """Upload local files to cloud."""
        if not local_path.exists():
            return

        for file_path in local_path.rglob("*"):
            if file_path.is_file() and not file_path.name.startswith("."):
                relative_path = file_path.relative_to(local_path)
                content = file_path.read_bytes()
                if client.upload_file(folder, str(relative_path), content):
                    self._status.files_uploaded += 1

    def _download_folder(self, client: CloudApiClient, folder: str, local_path: Path):
        """Download cloud files to local."""
        cloud_files = client.list_folder(folder)
        local_path.mkdir(parents=True, exist_ok=True)

        for file_info in cloud_files:
            file_name = file_info.get("name", file_info.get("path", ""))
            if not file_name:
                continue

            content = client.download_file(folder, file_name)
            if content:
                target = local_path / file_name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                self._status.files_downloaded += 1


class InstanceCloudLoginService:
    """
    Handles instance login to DQOps Cloud.
    Mirrors Java InstanceCloudLoginService.
    """

    def __init__(self):
        self._credentials_provider = CloudCredentialsProvider()

    def login(self, api_key: str, api_url: str = None) -> Dict[str, Any]:
        """
        Login to DQOps Cloud with an API key.

        Returns instance info on success.
        """
        self._credentials_provider.set_credentials(api_key, api_url)
        credentials = self._credentials_provider.get_credentials()

        try:
            with CloudApiClient(credentials) as client:
                ping = client.ping()
                if ping.get("status") != "ok":
                    return {"success": False, "error": ping.get("error", "Connection failed")}

                info = client.get_instance_info()
                return {
                    "success": True,
                    "instance_id": info.get("id"),
                    "instance_name": info.get("name"),
                    "plan": info.get("plan", "free"),
                }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def logout(self):
        """Logout from DQOps Cloud."""
        self._credentials_provider.clear_credentials()

    def get_login_status(self) -> Dict[str, Any]:
        """Check current login status."""
        credentials = self._credentials_provider.get_credentials()
        if not credentials:
            return {"logged_in": False}

        try:
            with CloudApiClient(credentials) as client:
                info = client.get_instance_info()
                return {
                    "logged_in": True,
                    "instance_id": info.get("id"),
                    "instance_name": info.get("name"),
                }
        except:
            return {"logged_in": False}


# Singleton instances
_credentials_provider = CloudCredentialsProvider()
_sync_service = CloudSynchronizationService()
_login_service = InstanceCloudLoginService()


def get_cloud_credentials_provider() -> CloudCredentialsProvider:
    return _credentials_provider


def get_cloud_sync_service() -> CloudSynchronizationService:
    return _sync_service


def get_cloud_login_service() -> InstanceCloudLoginService:
    return _login_service

