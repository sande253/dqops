"""
Backend version detector for DQOps.
Detects whether the DQOps server is running Java or Python backend.
"""

from typing import Dict, Literal

import httpx

from dqops.client import Client

BackendType = Literal["java", "python", "unknown"]


def _get_base_url(client: Client) -> str:
    """Safely extract base URL from a Client instance."""
    # Client stores base_url as public or private attribute depending on version
    for attr in ("base_url", "_base_url"):
        value = getattr(client, attr, None)
        if value is not None:
            # httpx stores URLs as httpx.URL objects; convert to str
            return str(value).rstrip("/")
    return ""


def detect_backend_version(client: Client) -> BackendType:
    """
    Detect whether the DQOps server is running a Java or Python backend.

    Parameters
    ----------
    client : Client
        An initialised DQOps client instance.

    Returns
    -------
    BackendType
        One of ``"java"``, ``"python"``, or ``"unknown"``.
    """
    base_url = _get_base_url(client)
    if not base_url:
        return "unknown"

    # Check for Python-specific health endpoint
    try:
        response = httpx.get(f"{base_url}/api/v1/healthz", timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and "status" in data:
                return "python"
    except Exception:
        pass

    # Check for Java-specific version endpoint
    try:
        response = httpx.get(f"{base_url}/api/version", timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and "dqoVersion" in data:
                return "java"
    except Exception:
        pass

    # Generic health endpoint fallback
    try:
        response = httpx.get(f"{base_url}/health", timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, dict) and "backend" in data:
                backend = data["backend"]
                if backend in ("java", "python"):
                    return backend  # type: ignore[return-value]
    except Exception:
        pass

    return "unknown"


def is_python_backend(client: Client) -> bool:
    """
    Return True if the connected DQOps server is running the Python backend.

    Parameters
    ----------
    client : Client
        An initialised DQOps client instance.
    """
    return detect_backend_version(client) == "python"


def is_java_backend(client: Client) -> bool:
    """
    Return True if the connected DQOps server is running the Java backend.

    Parameters
    ----------
    client : Client
        An initialised DQOps client instance.
    """
    return detect_backend_version(client) == "java"


def get_backend_info(client: Client) -> Dict[str, object]:
    """
    Return a dictionary with detailed backend information.

    Parameters
    ----------
    client : Client
        An initialised DQOps client instance.

    Returns
    -------
    dict
        Keys: ``backend``, ``base_url``, ``compatible``, and optionally
        ``health`` (Python) or ``version`` (Java).
    """
    backend_type = detect_backend_version(client)
    base_url = _get_base_url(client)

    info: Dict[str, object] = {
        "backend": backend_type,
        "base_url": base_url,
        "compatible": backend_type in ("java", "python"),
    }

    try:
        if backend_type == "python":
            response = httpx.get(f"{base_url}/api/v1/healthz", timeout=5.0)
            if response.status_code == 200:
                info["health"] = response.json()
        elif backend_type == "java":
            response = httpx.get(f"{base_url}/api/version", timeout=5.0)
            if response.status_code == 200:
                info["version"] = response.json()
    except Exception:
        pass

    return info

