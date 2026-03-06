#!/usr/bin/env bash
set -e

# Start API server in background
uvicorn lkb_app.main:app --host 0.0.0.0 --port 8000 &

# Wait for API to be ready
for i in $(seq 1 30); do
    if curl -s http://localhost:8000/api/v1/health > /dev/null 2>&1; then
        break
    fi
    sleep 1
done

# Start Streamlit frontend (foreground)
LKB_API_URL=http://localhost:8000 streamlit run lkb_frontend/app.py \
    --server.port 8501 \
    --server.headless true \
    --server.address 0.0.0.0
