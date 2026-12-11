<p align="center">
  <img src=".github/assets/banner.svg" alt="Downly" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-f0444b?labelColor=0a0a0b&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/backend-FastAPI-f0444b?labelColor=0a0a0b&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/frontend-React%20%2B%20Vite-f0444b?labelColor=0a0a0b&logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/platform-Android%20%7C%20PC-f0444b?labelColor=0a0a0b" alt="Platform">
</p>

**Downly** is a simple web app: paste a video link, then download or stream the video right in your browser.

## Features

- Paste a link and get the video details
- Download or stream in the browser
- Runs on an Android phone (Termux) or a PC
- Clean React interface with a FastAPI backend

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## Installation Guide

### Phone Setup (Android - Termux)

1. Install the tools and clone the project:

~~~bash
# Update Termux and install requirements
pkg update && pkg upgrade -y
pkg install python git nodejs ffmpeg -y

# Get the project
git clone https://github.com/cyberboz69/downly.git
cd downly

# Create the environment and install packages
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
~~~

2. Start the backend:

~~~bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
~~~

3. In a second Termux session, start the frontend:

~~~bash
cd downly/frontend
npm install
npm run dev -- --host 0.0.0.0
~~~

### PC Setup (Windows / Linux / macOS)

1. Install Python 3.10+, Node.js, Git and ffmpeg, then clone:

~~~bash
git clone https://github.com/cyberboz69/downly.git
cd downly
python -m venv .venv
~~~

2. Activate the environment and install packages:

Windows (PowerShell):

~~~powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
~~~

Linux / macOS:

~~~bash
source .venv/bin/activate
pip install -r requirements.txt
~~~

3. Start the backend, then the frontend in another terminal:

~~~bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

cd frontend
npm install
npm run dev
~~~

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## Configuration

| Variable | Where | Purpose |
|----------|-------|---------|
| `ALLOWED_ORIGINS` | backend | Comma-separated frontend URLs allowed by CORS |
| `VITE_API_URL` | frontend | URL of the backend API |

Backend (`.env.example`):

~~~ini
# Frontend URLs that may call the API
ALLOWED_ORIGINS=http://localhost:5173
~~~

Frontend (`frontend/.env.example`):

~~~ini
# Where the backend is running
VITE_API_URL=http://127.0.0.1:8000
~~~

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## API

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/api/health` | Check that the API is running |
| POST | `/api/extract` | Get details for a video link |
| GET | `/api/stream` | Stream a video (`url`, `quality`) |
| POST | `/api/download` | Start a download job |
| GET | `/api/download/{job_id}` | Check or fetch a download job |

~~~bash
# Health check
curl http://127.0.0.1:8000/api/health

# Get video details
curl -X POST http://127.0.0.1:8000/api/extract \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/video"}'

# Start a download (480 is the default quality)
curl -X POST http://127.0.0.1:8000/api/download \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/video", "quality": 480}'
~~~

Example responses:

~~~json
{
  "status": "ok",
  "service": "Downly API"
}
~~~

~~~json
{
  "success": true,
  "job_id": "3f2b8c1e-0000-0000-0000-000000000000",
  "status": "processing"
}
~~~

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## System Architecture

| Layer | Path | Responsibility |
|-------|------|----------------|
| API | `backend/app/main.py` | FastAPI routes for extracting, streaming and downloading |
| Extras | `backend/app/terabox.py` | Extra link handling |
| Frontend | `frontend/` | React + Vite user interface |
| Deploy | `frontend/wrangler.jsonc` | Cloudflare static hosting config |
| Packages | `requirements.txt` | Python dependencies |

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## Project Structure

~~~text
downly/
├── backend/
│   └── app/
│       ├── main.py
│       └── terabox.py
├── frontend/
│   ├── src/
│   ├── index.html
│   ├── package.json
│   ├── wrangler.jsonc
│   └── .env.example
├── .github/
│   └── assets/banner.svg
├── .env.example
├── requirements.txt
└── README.md
~~~

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## Deploy

The frontend is hosted on Cloudflare (root `frontend`, build `npm run build`, deploy `npx wrangler deploy`). The backend runs on your own phone or PC.

~~~jsonc
// frontend/wrangler.jsonc
{
  "name": "downly",
  "compatibility_date": "2026-12-09",
  "assets": {
    "directory": "./dist",
    "not_found_handling": "single-page-application"
  }
}
~~~

<p align="center"><img src=".github/assets/divider.svg" alt="" width="100%"></p>

## Disclaimer

Downly is meant for personal use. Only download content you own or have permission to download, and follow each platform's terms of service.
