# Downly

Paste a video link, then download or stream it.

## Structure

    backend/app/     FastAPI backend
    frontend/        Vite + React app
    requirements.txt Python packages
    .env.example     Backend settings
    _archive/        Old backups (not in git)

## Run locally

Backend (from the project root):

    source .venv/bin/activate
    pip install -r requirements.txt
    uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

Frontend:

    cd frontend
    npm install
    npm run dev -- --host 0.0.0.0

ffmpeg must be installed for streaming.
