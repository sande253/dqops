#!/usr/bin/env python3
"""
Generate OpenAPI specification from the dqops_py FastAPI application.
This script exports the OpenAPI schema to openapi.json for client generation.
"""

import json
import sys
from pathlib import Path

# Add dqops_py to Python path
project_root = Path(__file__).parent.parent.parent.parent
dqops_py_src = project_root / "dqops_py" / "src"
sys.path.insert(0, str(dqops_py_src))


def generate_from_fastapi():
    """Generate OpenAPI spec from FastAPI app."""
    try:
        # Try importing FastAPI app from dqops_py
        from dqops_py.asgi import app as fastapi_app

        openapi_schema = fastapi_app.openapi()
        return openapi_schema
    except ImportError as e:
        print(f"Warning: Could not import FastAPI app: {e}")
        return None
    except Exception as e:
        print(f"Error generating OpenAPI from FastAPI: {e}")
        return None


def generate_from_flask():
    """Generate OpenAPI spec from Flask app (if using Flask-OpenAPI or similar)."""
    try:
        from dqops_py.app import create_app

        app = create_app()

        # Flask doesn't have built-in OpenAPI support
        # This is a placeholder - would need flask-openapi3 or apispec
        print("Flask app detected. OpenAPI generation requires additional setup.")
        print("Consider adding flask-openapi3 or apispec to the project.")
        return None
    except ImportError as e:
        print(f"Warning: Could not import Flask app: {e}")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None


def generate_openapi_spec():
    """Generate OpenAPI specification and save to file."""
    output_path = Path(__file__).parent.parent / "openapi.json"

    # Try FastAPI first
    spec = generate_from_fastapi()

    # Fallback to Flask
    if spec is None:
        spec = generate_from_flask()

    # If still no spec, create a minimal one
    if spec is None:
        print("Creating minimal OpenAPI spec as fallback...")
        spec = create_minimal_spec()

    # Save to file
    with open(output_path, 'w') as f:
        json.dump(spec, f, indent=2)

    print(f"✓ OpenAPI spec generated: {output_path}")
    print(f"  - Title: {spec.get('info', {}).get('title', 'N/A')}")
    print(f"  - Version: {spec.get('info', {}).get('version', 'N/A')}")
    print(f"  - Endpoints: {len(spec.get('paths', {}))}")


def create_minimal_spec():
    """Create a minimal OpenAPI spec for testing."""
    return {
        "openapi": "3.0.2",
        "info": {
            "title": "DQOps Python API",
            "description": "Data Quality Operations Platform - Python Backend",
            "version": "0.1.0"
        },
        "servers": [
            {
                "url": "http://localhost:8888",
                "description": "Local development server"
            }
        ],
        "paths": {
            "/api/v1/healthz": {
                "get": {
                    "summary": "Health Check",
                    "operationId": "healthz",
                    "responses": {
                        "200": {
                            "description": "Successful Response",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "status": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "/api/v1/run_checks": {
                "post": {
                    "summary": "Run Data Quality Checks",
                    "operationId": "run_checks",
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "check_search_filters": {
                                            "type": "object"
                                        }
                                    }
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {
                            "description": "Successful Response",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object"
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }


if __name__ == "__main__":
    try:
        generate_openapi_spec()
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

