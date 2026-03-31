@echo off
REM Regenerate Python client SDK from OpenAPI specification
REM This script generates the client library from the dqops_py FastAPI backend

setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
set "PROJECT_DIR=%SCRIPT_DIR%.."
set "CLIENT_DIR=%PROJECT_DIR%\dqops\client"

echo ==================================================
echo DQOps Python Client SDK Regeneration
echo ==================================================

REM Step 1: Generate OpenAPI spec
echo.
echo Step 1: Generating OpenAPI specification...
python "%SCRIPT_DIR%generate_openapi_spec.py"

if not exist "%PROJECT_DIR%\openapi.json" (
    echo Error: OpenAPI spec not generated!
    exit /b 1
)

REM Step 2: Install openapi-python-client if not available
echo.
echo Step 2: Checking for openapi-python-client...
where openapi-python-client >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installing openapi-python-client...
    pip install openapi-python-client
)

REM Step 3: Backup existing client
echo.
echo Step 3: Backing up existing client...
if exist "%CLIENT_DIR%" (
    for /f "tokens=2-4 delims=/ " %%a in ('date /t') do (set mydate=%%c%%a%%b)
    for /f "tokens=1-2 delims=/:" %%a in ('time /t') do (set mytime=%%a%%b)
    set "BACKUP_DIR=%PROJECT_DIR%\client_backup_!mydate!_!mytime!"
    move "%CLIENT_DIR%" "!BACKUP_DIR!"
    echo Existing client backed up to: !BACKUP_DIR!
)

REM Step 4: Generate new client
echo.
echo Step 4: Generating Python client SDK...
cd /d "%PROJECT_DIR%"

openapi-python-client generate ^
    --path openapi.json ^
    --config client_generate_config.yaml ^
    --meta none

echo.
echo Step 5: Post-processing...

REM Check if client was generated
if exist "%PROJECT_DIR%\dqops\client" (
    echo Client generated successfully
) else (
    echo Warning: Client directory structure unexpected
)

echo.
echo ==================================================
echo Client SDK regeneration complete!
echo ==================================================
echo.
echo Next steps:
echo 1. Review the generated client in: %CLIENT_DIR%
echo 2. Run tests: pytest tests/
echo 3. Update version in pyproject.toml if needed
echo 4. Build package: python -m build
echo.

endlocal

