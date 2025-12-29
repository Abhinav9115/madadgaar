@echo off
echo Starting Backend...
start cmd /k "uvicorn server:app --reload --host 0.0.0.0 --port 8000"

echo Starting Frontend...
cd client
start cmd /k "npm run dev"

echo App started! Open http://localhost:5173 in your browser.
