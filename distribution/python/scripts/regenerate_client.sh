#!/bin/bash
# Regenerate Python client SDK from OpenAPI specification
# This script generates the client library from the dqops_py FastAPI backend

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$SCRIPT_DIR/.."
CLIENT_DIR="$PROJECT_DIR/dqops/client"

echo "=================================================="
echo "DQOps Python Client SDK Regeneration"
echo "=================================================="

# Step 1: Generate OpenAPI spec
echo ""
echo "Step 1: Generating OpenAPI specification..."
python "$SCRIPT_DIR/generate_openapi_spec.py"

if [ ! -f "$PROJECT_DIR/openapi.json" ]; then
    echo "Error: OpenAPI spec not generated!"
    exit 1
fi

# Step 2: Install openapi-python-client if not available
echo ""
echo "Step 2: Checking for openapi-python-client..."
if ! command -v openapi-python-client &> /dev/null; then
    echo "Installing openapi-python-client..."
    pip install openapi-python-client
fi

# Step 3: Backup existing client
echo ""
echo "Step 3: Backing up existing client..."
if [ -d "$CLIENT_DIR" ]; then
    BACKUP_DIR="$PROJECT_DIR/client_backup_$(date +%Y%m%d_%H%M%S)"
    mv "$CLIENT_DIR" "$BACKUP_DIR"
    echo "Existing client backed up to: $BACKUP_DIR"
fi

# Step 4: Generate new client
echo ""
echo "Step 4: Generating Python client SDK..."
cd "$PROJECT_DIR"

openapi-python-client generate \
    --path openapi.json \
    --config client_generate_config.yaml \
    --meta none

echo ""
echo "Step 5: Post-processing..."

# The generator creates a directory with the project name, move contents
if [ -d "$PROJECT_DIR/dqops" ]; then
    # Client was generated in dqops/ folder
    if [ ! -d "$PROJECT_DIR/dqops/client" ]; then
        echo "Warning: Expected client directory not found!"
    else
        echo "✓ Client generated successfully"
    fi
else
    echo "Warning: Client directory structure unexpected"
fi

echo ""
echo "=================================================="
echo "✓ Client SDK regeneration complete!"
echo "=================================================="
echo ""
echo "Next steps:"
echo "1. Review the generated client in: $CLIENT_DIR"
echo "2. Run tests: pytest tests/"
echo "3. Update version in pyproject.toml if needed"
echo "4. Build package: python -m build"
echo ""

