#!/usr/bin/env bash
set -e

source .venv/bin/activate

# Start FastAPI in background
uvicorn fastapi_app:app --reload --port 8000 &
FASTAPI_PID=$!

# Start Flask in background
python3 flask_app.py &
FLASK_PID=$!

echo "FastAPI PID: $FASTAPI_PID (http://127.0.0.1:8000)"
echo "Flask  PID: $FLASK_PID  (http://127.0.0.1:5000)"

# Stop both when you press Ctrl+C
trap "kill $FASTAPI_PID $FLASK_PID" INT
wait
