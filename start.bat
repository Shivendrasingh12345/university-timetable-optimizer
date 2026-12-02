@echo off
setlocal enabledelayedexpansion

title Galgotias University - Timetable Optimizer Server
cd /d "%~dp0"

echo ============================================================
echo   University Timetable Optimizer - Local Startup Script
echo ============================================================
echo.

REM 1. Locate Python virtual environment
set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo [ERROR] Virtual environment not found at "%~dp0.venv\Scripts\python.exe".
    echo Please create it first:
    echo   python -m venv .venv
    echo   .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM 2. Verify core Python dependencies
"%PYTHON_EXE%" -c "import fastapi, uvicorn, pydantic, matplotlib" 2>nul
if errorlevel 1 (
    echo [ERROR] One or more required Python dependencies are missing in .venv.
    echo Run the following command to install them:
    echo   .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM 3. Check if port 8000 is already in use
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [WARNING] Port 8000 is already in use by another process.
    echo Close the existing server or free port 8000 before starting a new instance.
    echo.
    netstat -ano | findstr ":8000 " | findstr "LISTENING"
    echo.
    pause
    exit /b 1
)

REM 4. Verify CSV data directory exists (project uses CSV datasets; no PostgreSQL required)
if not exist "data\courses.csv" (
    echo [ERROR] Required dataset file data\courses.csv was not found.
    echo.
    pause
    exit /b 1
)

echo [OK] Python venv verified: %PYTHON_EXE%
echo [OK] Core dependencies verified (FastAPI, Uvicorn, Pydantic, Matplotlib)
echo [OK] Port 8000 is available
echo [OK] Auto-reload scoped to: backend/ and frontend/
echo.
echo   Dashboard URL : http://127.0.0.1:8000/static/index.html
echo   Health Check  : http://127.0.0.1:8000/health
echo   Swagger Docs  : http://127.0.0.1:8000/docs
echo.
echo Starting Uvicorn server (Press CTRL+C to stop)...
echo.

"%PYTHON_EXE%" -m uvicorn backend.app.main:app --reload --reload-dir backend --reload-dir frontend --host 127.0.0.1 --port 8000

if errorlevel 1 (
    echo.
    echo [ERROR] Uvicorn exited unexpectedly with code %errorlevel%.
    pause
    exit /b %errorlevel%
)

endlocal
