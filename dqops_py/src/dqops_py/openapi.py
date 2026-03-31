"""
OpenAPI Specification Generator for DQOps Python Edition.

Generates OpenAPI 3.0 spec from Flask routes using apispec.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from apispec import APISpec
from apispec.ext.marshmallow import MarshmallowPlugin
from flask import Flask

logger = logging.getLogger(__name__)

# OpenAPI info
OPENAPI_INFO = {
    "title": "DQOps REST API",
    "version": "1.0.0",
    "description": """
# DQOps REST API

DQOps is a data quality operations platform for defining, running, and 
monitoring data quality checks across databases.

## Authentication

The API supports two authentication methods:

1. **API Key**: Pass `X-API-Key` header or `api_key` query parameter
2. **JWT Token**: Pass `Authorization: Bearer <token>` header

## Rate Limiting

No rate limiting is applied by default. Configure via environment variables.

## Response Codes

- `200 OK`: Successful request
- `201 Created`: Resource created successfully
- `400 Bad Request`: Invalid request parameters
- `401 Unauthorized`: Authentication required or failed
- `403 Forbidden`: Insufficient permissions
- `404 Not Found`: Resource not found
- `500 Internal Server Error`: Server error
""",
    "contact": {
        "name": "DQOps Support",
        "url": "https://dqops.com/",
        "email": "support@dqops.com",
    },
    "license": {
        "name": "BUSL-1.1",
        "url": "https://github.com/dqops/dqo/blob/develop/LICENSE",
    },
}

# Security schemes
SECURITY_SCHEMES = {
    "ApiKeyAuth": {
        "type": "apiKey",
        "in": "header",
        "name": "X-API-Key",
        "description": "API key for authentication",
    },
    "BearerAuth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "JWT token for authentication",
    },
}

# Common response schemas
COMMON_RESPONSES = {
    "Error": {
        "type": "object",
        "properties": {
            "error": {"type": "string", "description": "Error message"},
            "code": {"type": "integer", "description": "Error code"},
        },
    },
    "Success": {
        "type": "object",
        "properties": {
            "status": {"type": "string", "example": "ok"},
            "message": {"type": "string"},
        },
    },
}

# API endpoint definitions
API_ENDPOINTS = {
    # Health
    "/api/health": {
        "get": {
            "summary": "Health check",
            "tags": ["Health"],
            "responses": {
                "200": {"description": "Service is healthy"},
            },
        },
    },
    # Connections
    "/api/v1/connections": {
        "get": {
            "summary": "List all connections",
            "tags": ["Connections"],
            "responses": {
                "200": {"description": "List of connections"},
            },
        },
        "post": {
            "summary": "Create a new connection",
            "tags": ["Connections"],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/ConnectionConfig"},
                    },
                },
            },
            "responses": {
                "201": {"description": "Connection created"},
                "400": {"description": "Invalid request"},
            },
        },
    },
    "/api/v1/connections/{name}": {
        "get": {
            "summary": "Get connection by name",
            "tags": ["Connections"],
            "parameters": [
                {"name": "name", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "Connection details"},
                "404": {"description": "Connection not found"},
            },
        },
        "put": {
            "summary": "Update connection",
            "tags": ["Connections"],
            "parameters": [
                {"name": "name", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "Connection updated"},
            },
        },
        "delete": {
            "summary": "Delete connection",
            "tags": ["Connections"],
            "parameters": [
                {"name": "name", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "204": {"description": "Connection deleted"},
            },
        },
    },
    # Tables
    "/api/v1/connections/{connection}/schemas/{schema}/tables": {
        "get": {
            "summary": "List tables in schema",
            "tags": ["Tables"],
            "parameters": [
                {"name": "connection", "in": "path", "required": True, "schema": {"type": "string"}},
                {"name": "schema", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "List of tables"},
            },
        },
    },
    # Checks
    "/api/v1/checks/run": {
        "post": {
            "summary": "Run data quality checks",
            "tags": ["Checks"],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/RunChecksRequest"},
                    },
                },
            },
            "responses": {
                "200": {"description": "Check results"},
            },
        },
    },
    "/api/v1/checks/results": {
        "get": {
            "summary": "Get check results",
            "tags": ["Checks"],
            "parameters": [
                {"name": "connection", "in": "query", "schema": {"type": "string"}},
                {"name": "table", "in": "query", "schema": {"type": "string"}},
                {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 100}},
            ],
            "responses": {
                "200": {"description": "Check results"},
            },
        },
    },
    # Jobs
    "/api/v1/jobs": {
        "get": {
            "summary": "List jobs",
            "tags": ["Jobs"],
            "responses": {
                "200": {"description": "List of jobs"},
            },
        },
    },
    "/api/v1/jobs/{job_id}": {
        "get": {
            "summary": "Get job status",
            "tags": ["Jobs"],
            "parameters": [
                {"name": "job_id", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "Job status"},
                "404": {"description": "Job not found"},
            },
        },
    },
    "/api/v1/jobs/{job_id}/cancel": {
        "post": {
            "summary": "Cancel a job",
            "tags": ["Jobs"],
            "parameters": [
                {"name": "job_id", "in": "path", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "Job cancelled"},
            },
        },
    },
    # Incidents
    "/api/v1/incidents": {
        "get": {
            "summary": "List incidents",
            "tags": ["Incidents"],
            "parameters": [
                {"name": "status", "in": "query", "schema": {"type": "string"}},
                {"name": "severity", "in": "query", "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "List of incidents"},
            },
        },
    },
    "/api/v1/incidents/{id}": {
        "get": {
            "summary": "Get incident by ID",
            "tags": ["Incidents"],
            "parameters": [
                {"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}},
            ],
            "responses": {
                "200": {"description": "Incident details"},
            },
        },
    },
    "/api/v1/incidents/{id}/close": {
        "post": {
            "summary": "Close an incident",
            "tags": ["Incidents"],
            "parameters": [
                {"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}},
            ],
            "responses": {
                "200": {"description": "Incident closed"},
            },
        },
    },
    # Statistics
    "/api/v1/statistics": {
        "get": {
            "summary": "Get column statistics",
            "tags": ["Statistics"],
            "parameters": [
                {"name": "connection", "in": "query", "schema": {"type": "string"}},
                {"name": "table", "in": "query", "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "Statistics data"},
            },
        },
    },
    # Sensors
    "/api/v1/sensors": {
        "get": {
            "summary": "List sensors",
            "tags": ["Sensors"],
            "responses": {
                "200": {"description": "List of sensors"},
            },
        },
    },
    # Rules
    "/api/v1/rules": {
        "get": {
            "summary": "List rules",
            "tags": ["Rules"],
            "responses": {
                "200": {"description": "List of rules"},
            },
        },
    },
    # Auth
    "/api/v1/auth/login": {
        "post": {
            "summary": "Login and get JWT token",
            "tags": ["Authentication"],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "username": {"type": "string"},
                                "password": {"type": "string"},
                            },
                        },
                    },
                },
            },
            "responses": {
                "200": {"description": "Login successful"},
                "401": {"description": "Invalid credentials"},
            },
        },
    },
    "/api/v1/auth/refresh": {
        "post": {
            "summary": "Refresh JWT token",
            "tags": ["Authentication"],
            "responses": {
                "200": {"description": "Token refreshed"},
            },
        },
    },
}

# Component schemas
COMPONENT_SCHEMAS = {
    "ConnectionConfig": {
        "type": "object",
        "required": ["name", "type"],
        "properties": {
            "name": {"type": "string", "description": "Connection name"},
            "type": {
                "type": "string",
                "enum": ["postgres", "mysql", "mssql", "snowflake", "bigquery", "redshift", "databricks", "duckdb"],
            },
            "host": {"type": "string"},
            "port": {"type": "integer"},
            "database": {"type": "string"},
            "user": {"type": "string"},
            "password": {"type": "string", "format": "password"},
            "project": {"type": "string", "description": "GCP project for BigQuery"},
            "dataset": {"type": "string", "description": "Default dataset for BigQuery"},
        },
    },
    "RunChecksRequest": {
        "type": "object",
        "properties": {
            "check_search_filters": {
                "type": "object",
                "properties": {
                    "connection": {"type": "string"},
                    "full_table_name": {"type": "string"},
                    "column": {"type": "string"},
                    "enabled": {"type": "boolean"},
                },
            },
            "checks": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of check names to run",
            },
        },
    },
    "CheckResult": {
        "type": "object",
        "properties": {
            "check_name": {"type": "string"},
            "severity": {"type": "string", "enum": ["valid", "warning", "error", "fatal"]},
            "passed": {"type": "boolean"},
            "message": {"type": "string"},
            "metrics": {"type": "object"},
        },
    },
    "Job": {
        "type": "object",
        "properties": {
            "job_id": {"type": "string", "format": "uuid"},
            "job_type": {"type": "string"},
            "status": {"type": "string", "enum": ["queued", "running", "finished", "failed", "cancelled"]},
            "created_at": {"type": "string", "format": "date-time"},
            "finished_at": {"type": "string", "format": "date-time"},
        },
    },
    "Incident": {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "connection": {"type": "string"},
            "schema": {"type": "string"},
            "table": {"type": "string"},
            "check_name": {"type": "string"},
            "severity": {"type": "string"},
            "status": {"type": "string", "enum": ["open", "acknowledged", "resolved", "muted"]},
            "first_seen": {"type": "string", "format": "date-time"},
            "last_seen": {"type": "string", "format": "date-time"},
        },
    },
}


def generate_openapi_spec() -> Dict[str, Any]:
    """Generate the complete OpenAPI specification."""
    spec = {
        "openapi": "3.0.3",
        "info": OPENAPI_INFO,
        "servers": [
            {"url": "http://localhost:8080", "description": "Local development server"},
            {"url": "https://api.dqops.com", "description": "Production server"},
        ],
        "tags": [
            {"name": "Health", "description": "Health check endpoints"},
            {"name": "Connections", "description": "Database connection management"},
            {"name": "Tables", "description": "Table metadata management"},
            {"name": "Checks", "description": "Data quality check execution"},
            {"name": "Jobs", "description": "Background job management"},
            {"name": "Incidents", "description": "Data quality incident management"},
            {"name": "Statistics", "description": "Column statistics"},
            {"name": "Sensors", "description": "Sensor definitions"},
            {"name": "Rules", "description": "Rule definitions"},
            {"name": "Authentication", "description": "Authentication and authorization"},
        ],
        "paths": API_ENDPOINTS,
        "components": {
            "schemas": {**COMPONENT_SCHEMAS, **COMMON_RESPONSES},
            "securitySchemes": SECURITY_SCHEMES,
        },
        "security": [
            {"ApiKeyAuth": []},
            {"BearerAuth": []},
        ],
    }
    return spec


def save_openapi_spec(output_path: str = "openapi.json") -> str:
    """Generate and save OpenAPI spec to file."""
    spec = generate_openapi_spec()
    path = Path(output_path)
    path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    logger.info("OpenAPI spec saved to %s", output_path)
    return str(path.absolute())


def save_openapi_yaml(output_path: str = "openapi.yaml") -> str:
    """Generate and save OpenAPI spec as YAML."""
    import yaml

    spec = generate_openapi_spec()
    path = Path(output_path)
    path.write_text(yaml.dump(spec, default_flow_style=False, sort_keys=False), encoding="utf-8")
    logger.info("OpenAPI spec saved to %s", output_path)
    return str(path.absolute())


def register_openapi_routes(app: Flask) -> None:
    """Register OpenAPI spec endpoint on Flask app."""

    @app.route("/openapi.json")
    def openapi_json():
        """Return OpenAPI spec as JSON."""
        from flask import jsonify
        return jsonify(generate_openapi_spec())

    @app.route("/api/docs")
    def swagger_ui():
        """Render Swagger UI."""
        return """
<!DOCTYPE html>
<html>
<head>
    <title>DQOps API Documentation</title>
    <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
        SwaggerUIBundle({
            url: '/openapi.json',
            dom_id: '#swagger-ui',
            presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
            layout: "BaseLayout"
        });
    </script>
</body>
</html>
"""

    @app.route("/api/redoc")
    def redoc_ui():
        """Render ReDoc UI."""
        return """
<!DOCTYPE html>
<html>
<head>
    <title>DQOps API Documentation</title>
    <link href="https://fonts.googleapis.com/css?family=Montserrat:300,400,700|Roboto:300,400,700" rel="stylesheet">
    <style>body { margin: 0; padding: 0; }</style>
</head>
<body>
    <redoc spec-url='/openapi.json'></redoc>
    <script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
</body>
</html>
"""


# CLI integration
if __name__ == "__main__":
    import sys

    output = sys.argv[1] if len(sys.argv) > 1 else "openapi.json"
    if output.endswith(".yaml") or output.endswith(".yml"):
        save_openapi_yaml(output)
    else:
        save_openapi_spec(output)
    print(f"OpenAPI spec generated: {output}")

