#!/usr/bin/env bash
set -e

# Legal Knowledge Base — One-command launcher
# Usage: ./start.sh

# Ensure this script is a process-group leader so the API shutdown
# endpoint can send SIGTERM to the whole group via os.killpg().
if [ -z "$_LKB_PGID_SET" ]; then
    export _LKB_PGID_SET=1
    exec setsid "$0" "$@" 2>/dev/null || exec "$0" "$@"
fi

echo "========================================"
echo "  Legal Knowledge Base"
echo "  Starting up..."
echo "========================================"

# Check for .env file
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        echo ""
        echo "No .env file found. Creating from .env.example..."
        echo "IMPORTANT: Edit .env and add your ANTHROPIC_API_KEY before using the app."
        cp .env.example .env
    fi
fi

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed."
    echo "Please install Python 3.11+ from https://python.org"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies if needed
if ! python -c "import lkb_app" 2>/dev/null; then
    echo "Installing dependencies (this may take a few minutes on first run)..."
    pip install -e . --quiet
fi

# Function to clean up background processes on exit
cleanup() {
    echo ""
    echo "Shutting down..."
    kill $FRONTEND_PID 2>/dev/null || true
    kill $API_PID 2>/dev/null || true
    wait $FRONTEND_PID 2>/dev/null
    wait $API_PID 2>/dev/null
    echo "All services stopped."
    exit 0
}
trap cleanup SIGINT SIGTERM

# Start API server in background
echo "Starting API server on http://localhost:8000..."
uvicorn lkb_app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!

# Wait for API to be ready
echo "Waiting for API..."
for i in $(seq 1 30); do
    if curl -s http://localhost:8000/api/v1/health > /dev/null 2>&1; then
        echo "API is ready!"
        break
    fi
    sleep 1
done

# Start Streamlit frontend
echo "Starting frontend on http://localhost:8501..."
LKB_API_URL=http://localhost:8000 streamlit run lkb_frontend/app.py --server.port 8501 --server.headless true &
FRONTEND_PID=$!

# Open browser
sleep 2
if command -v open &> /dev/null; then
    open http://localhost:8501
elif command -v xdg-open &> /dev/null; then
    xdg-open http://localhost:8501
fi

echo ""
echo "========================================"
echo "  Legal Knowledge Base is running!"
echo "  Frontend: http://localhost:8501"
echo "  API Docs: http://localhost:8000/docs"
echo ""
echo "  Stop: Ctrl+C here, or use the"
echo "  Shutdown button in the sidebar"
echo "========================================"

# Wait for either process to exit
wait $API_PID $FRONTEND_PID
