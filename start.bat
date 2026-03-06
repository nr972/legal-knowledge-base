@echo off
REM Legal Knowledge Base — One-command launcher for Windows
REM Usage: start.bat

echo ========================================
echo   Legal Knowledge Base
echo   Starting up...
echo ========================================

REM Check for .env file
if not exist .env (
    if exist .env.example (
        echo.
        echo No .env file found. Creating from .env.example...
        echo IMPORTANT: Edit .env and add your ANTHROPIC_API_KEY before using the app.
        copy .env.example .env
    )
)

REM Check for Python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed.
    echo Please install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

REM Create virtual environment if it doesn't exist
if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv
)

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Install dependencies if needed
python -c "import lkb_app" 2>nul
if %errorlevel% neq 0 (
    echo Installing dependencies (this may take a few minutes on first run^)...
    pip install -e . --quiet
)

REM Start API server in background
echo Starting API server on http://localhost:8000...
start /B uvicorn lkb_app.main:app --host 0.0.0.0 --port 8000

REM Wait for API
echo Waiting for API...
timeout /t 5 /nobreak >nul

REM Start Streamlit frontend
echo Starting frontend on http://localhost:8501...
set LKB_API_URL=http://localhost:8000
start /B streamlit run lkb_frontend/app.py --server.port 8501 --server.headless true

REM Open browser
timeout /t 3 /nobreak >nul
start http://localhost:8501

echo.
echo ========================================
echo   Legal Knowledge Base is running!
echo   Frontend: http://localhost:8501
echo   API Docs: http://localhost:8000/docs
echo.
echo   Stop: Close this window, or use the
echo   Shutdown button in the sidebar
echo ========================================

pause
