<p align="center">
  <img src=".github/assets/banner.svg" alt="Downly" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-f0444b?labelColor=14151a&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/backend-FastAPI-f0444b?labelColor=14151a&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/frontend-React%20%2B%20Vite-f0444b?labelColor=14151a&logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/platform-Android%20%7C%20PC-f0444b?labelColor=14151a" alt="Platform">
</p>

**Downly** is a simple web app: paste a video link, then download or stream the video right in your browser.

## Features

- Paste a link and get the video details
- Download or stream in the browser
- Runs on an Android phone (Termux) or a PC
- Clean React interface with a FastAPI backend

## Installation Guide

### Phone Setup (Android - Termux)

1. Install the tools and clone the project:

~~~bash
pkg update && pkg upgrade -y
pkg install python git nodejs ffmpeg -y
git clone https://github.com/cyberboz69/downly.git
cd downly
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

- Windows (PowerShell): `.\.venv\Scripts\Activate.ps1`
- Linux / macOS: `source .venv/bin/activate`

~~~bash
pip install -r requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
~~~

3. In another terminal:

~~~bash
cd frontend
npm install
npm run dev
~~~

## Configuration

| Variable | Where | Purpose |
|----------|-------|---------|
| `ALLOWED_ORIGINS` | backend | Comma-separated frontend URLs allowed by CORS |
| `VITE_API_URL` | frontend | URL of the backend API |

See `.env.example` and `frontend/.env.example`.

## System Architecture

| Layer | Path | Responsibility |
|-------|------|----------------|
| API | `backend/app/main.py` | FastAPI routes for extracting, streaming and downloading |
| Extras | `backend/app/terabox.py` | Extra link handling |
| Frontend | `frontend/` | React + Vite user interface |
| Deploy | `frontend/wrangler.jsonc` | Cloudflare static hosting config |
| Packages | `requirements.txt` | Python dependencies |

## Deploy

The frontend is hosted on Cloudflare (root `frontend`, build `npm run build`, deploy `npx wrangler deploy`). The backend runs on your own phone or PC.

## Disclaimer

Downly is meant for personal use. Only download content you own or have permission to download, and follow each platform's terms of service.
