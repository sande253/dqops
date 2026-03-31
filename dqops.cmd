@echo off
REM DQOps Python Server Startup Script (Windows)
REM Usage: dqops.cmd [--host HOST] [--port PORT] [--debug]

SET DQOPS_DIR=%~dp0dqops_py
SET PYTHONPATH=%DQOPS_DIR%\src

IF "%1"=="" (
    SET HOST=0.0.0.0
    SET PORT=8888
) ELSE (
    SET HOST=%1
    SET PORT=%2
)

IF "%PORT%"=="" SET PORT=8888
IF "%HOST%"=="" SET HOST=0.0.0.0

echo Starting DQOps Python Server on %HOST%:%PORT% ...
echo.

REM Try uvicorn (FastAPI/ASGI) first, fall back to flask dev server
where uvicorn >nul 2>&1
IF %ERRORLEVEL%==0 (
    uvicorn dqops_py.src.dqops_py.asgi:app --host %HOST% --port %PORT% --reload
) ELSE (
    python -m flask --app dqops_py.src.dqops_py.app:create_app run --host %HOST% --port %PORT%
)

