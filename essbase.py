import requests
from requests.auth import HTTPBasicAuth
from typing import Any
import logging
import urllib3
from urllib3.exceptions import InsecureRequestWarning

logger = logging.getLogger(__name__)

# Suppress warnings for self-signed certificates when verify_ssl=False
urllib3.disable_warnings(InsecureRequestWarning)

class Essbase21cClient:
    """Client for Oracle Essbase 21c REST API on OCI."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        port: int = 443,
        use_ssl: bool = True,
        verify_ssl: bool = False,  # Set to False for self-signed certs
    ) -> None:
        """
        Initialize Essbase 21c API client.

        Args:
            host: Essbase server hostname
            username: Essbase username
            password: Essbase password
            port: REST API port (443 for OCI)
            use_ssl: Use HTTPS (True for OCI)
        """
        protocol = "https" if use_ssl else "http"
        self.base_url = f"{protocol}://{host}:{port}/essbase/rest/v1"
        self.auth = HTTPBasicAuth(username, password)
        self.session = requests.Session()
        self.session.auth = self.auth
        # Headers required by Essbase 21c REST for POST requests
        self.session.headers.update({
            "Content-Type": "application/json",
            # Some Essbase setups may respond with text/plain for errors; be lenient to avoid 406
            "Accept": "application/json, text/plain, */*",
            # Anti-CSRF header commonly required by Oracle REST endpoints
            "X-Requested-By": "dqo",
        })
        self.session.verify = verify_ssl
        # Avoid environment proxy interference (can cause HTML responses / 406)
        self.session.trust_env = False

    def _request(
        self,
        method: str,
        endpoint: str,
        data: dict | None = None,
        params: dict | None = None,
    ) -> dict[str, Any]:
        """Execute API request."""
        url = f"{self.base_url}{endpoint}"
        response = self.session.request(
            method, url, json=data, params=params
        )
        response.raise_for_status()
        return response.json() if response.content else {}

    def get_about(self) -> dict:
        """Get Essbase version info."""
        return self._request("GET", "/about")

    def list_applications(self) -> list[dict]:
        """List all applications."""
        return self._request("GET", "/applications").get("items", [])

    def list_cubes(self, application: str) -> list[dict]:
        """List cubes in an application."""
        return self._request(
            "GET", f"/applications/{application}/databases"
        ).get("items", [])

    def execute_mdx(
        self,
        application: str,
        cube: str,
        mdx_query: str,
    ) -> dict[str, Any]:
        """Execute an MDX query on the specified cube.

        Essbase 21c REST API expects MDX to be posted to the cube's
        `/mdx` endpoint with a JSON body containing the `mdx` field.
        """
        return self._request(
            "POST",
            f"/applications/{application}/databases/{cube}/mdx",
            data={"mdx": mdx_query},
        )

    def execute_report(
        self,
        application: str,
        cube: str,
        report_script: str,
    ) -> dict[str, Any]:
        """Execute report script."""
        return self._request(
            "POST",
            f"/applications/{application}/databases/{cube}/report",
            data={"script": report_script},
        )

    def list_dimensions(self, application: str, cube: str) -> list[dict]:
        """List dimensions in a cube."""
        return self._request(
            "GET",
            f"/applications/{application}/databases/{cube}/dimensions",
        ).get("items", [])

client = Essbase21cClient(
    host="10.42.253.8",
    username="arbor",
    password="Essbaseocina2026",
    verify_ssl=False,  # Bypass self-signed cert error
)

# Check version
info = client.get_about()  # Returns 21.7.3.0.0

# Run MDX
try:
    result = client.execute_mdx(
        "CHRYSINV",
        "CHRYSINV",
        "SELECT {[Measures].Members} ON AXIS(0) FROM [CHRYSINV]"
    )
    print(result)
except requests.HTTPError as e:
    r = e.response
    print("Status Code:", r.status_code)
    e.response.raise_for_status()  # Will print detailed error if 406 or other HTTP error occurs
